# Giới hạn của giả lập dịch vụ so với môi trường triển khai thực

## 1. Đặt vấn đề: một bài kiểm thử xanh chứng minh điều gì?

Trong chương **Kiểm thử** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java sử dụng nhiều mô hình lưu trữ NoSQL: **MongoDB** cho document, **Redis** cho key-value/cache/stream, **Cassandra** cho wide-column và **Neo4j** cho graph. Khi kiểm thử, đội phát triển thường thay kho lưu trữ thật bằng một mock repository, fake in-memory, emulator hoặc dịch vụ đơn node khởi chạy bằng Docker. Những giải pháp đó giảm chi phí, làm test chạy nhanh và dễ tái lập; nhưng mỗi cách chỉ có thể xác nhận **một phần** các hành vi cần thiết.

Giả sử Java gọi:

```java
repository.save(order);
assertEquals("CREATED", repository.findById(order.id()).status());
```

Test với `Map<String, Order>` giả lập có thể pass. Nhưng nó chưa kiểm tra:

- MongoDB có ghi đúng **BSON types**, index, uniqueness và write concern không?
- Kết nối thật có xác thực TLS/SCRAM hay gặp timeout, pool exhaustion không?
- MongoDB transaction có hỗ trợ trên topology triển khai không?
- Redis cache có thể hết hạn/evict hoặc bị failover mất dữ liệu chưa được duy trì bền vững không?
- Cassandra replicas có thể trả dữ liệu cũ theo consistency level không?
- Neo4j cluster có routing, causal consistency và transaction retry đúng không?
- Khi network bị chia cắt, timeout sau commit có được phân loại là **unknown outcome** thay vì failed write không?
- Khi snapshot/CDC consumer mất kết nối quá retention window, dữ liệu được rebuild ra sao?

**Luận điểm cốt lõi:** *“Test xanh” chỉ có giá trị trong phạm vi mô hình, cấu hình và các tình huống mà bài test thực sự thực thi.* Không được suy từ một mock unit test rằng production cluster có hành vi giao dịch, nhất quán, failover, bảo mật hoặc hiệu năng tương đương.

### 1.1. Tình huống xuyên suốt

Một Order service:

```text
Java Order API
    ├─ MongoDB: Order authoritative source + Outbox
    ├─ Redis: Order summary cache và idempotency lease
    ├─ Cassandra: audit events theo partition
    └─ Neo4j: User-PLACED->Order graph projection
```

Khi nhận `POST /orders`, service cần tạo Order một lần, xuất event, cập nhật các read models và xử lý retries. Unit test có thể đảm bảo một command gọi `save` một lần. Integration test với MongoDB replica set một node có thể đảm bảo transaction commit. Nhưng thử nghiệm đó **chưa đủ** để chứng minh ứng dụng sẽ phục hồi khi replica set nhiều node thay primary, khi Redis Cluster reshard hoặc khi Cassandra một replica trả timeout.

### 1.2. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **stub, mock, fake, emulator, service virtualization, embedded server, containerized real service, staging, chaos test và production verification**.
2. Xác định **hợp đồng hành vi** mà từng cấp kiểm thử có thể và **không thể** chứng minh.
3. Thiết kế Java tests có tính tái lập với **JUnit 5, Testcontainers, Spring Boot test slices, StepVerifier** và các contract tests phù hợp.
4. Lập ma trận khoảng cách giữa môi trường test và production về **phiên bản, topology, cấu hình, driver, nhất quán, transaction, bảo mật, tải và dữ liệu**.
5. Kiểm thử những đặc điểm cụ thể của MongoDB, Redis, Cassandra và Neo4j, không coi bốn kho là cùng một “in-memory repository”.
6. Chọn failure-injection đúng: timeout, mất kết nối, failover, duplicate delivery, partition, disk pressure, stale read và commit ACK loss.
7. Phân biệt lỗi do **ứng dụng**, lỗi do **giả lập thiếu fidelity**, lỗi do **môi trường test flaky** và lỗi chỉ bộc lộ ở **deployment thực**.
8. Đặt tiêu chí **go/no-go** cho rollout, xác minh quan sát vận hành và bảo vệ dữ liệu thực khi testing.

### 1.3. Phạm vi phiên bản

Ví dụ sử dụng **Java 17+**, JUnit Jupiter, Testcontainers, MongoDB Java Driver, Lettuce/Spring Data Redis, Cassandra Java Driver, Neo4j Java Driver và Reactor ở các phiên bản tương thích. Cú pháp/API, image tags, server features và license của sản phẩm có thể đổi theo phiên bản. Luôn pin BOM/images cho dự án và xác minh khả năng hỗ trợ tính năng thật của topology đang triển khai. Đoạn mã minh họa test phải được ghép với dependencies/fixtures của dự án; không được coi là báo cáo đã chạy kiểm thử.

## 2. Những thuật ngữ dễ bị gọi chung là “mock”

### 2.1. Phân biệt các dạng test double

| Hình thức | Bản chất | Phù hợp kiểm tra | Không đủ chứng minh |
|---|---|---|---|
| **Stub** | Trả dữ liệu/phản hồi định sẵn | Nhánh xử lý success/not-found/error | Serialization, network, server semantics |
| **Mock** | Kiểm tra interaction/arguments/call counts | Service orchestration, retry decisions | Dữ liệu thật đã commit hay chưa |
| **Fake** | Triển khai giản lược (Map/in-memory) | Domain contract nhỏ, state transitions | DB index, consistency, concurrency thực |
| **Emulator** | Mô phỏng API/giao thức của dịch vụ | Client request/response format, một phần error cases | Mọi feature/version/performance/failover |
| **Service virtualization** | Mô phỏng phản hồi endpoint/broker | Kịch bản lỗi deterministic, third-party contract | Topology và data semantics nguồn |
| **Embedded server** | Chạy engine/lib tại cùng process hoặc môi trường nội bộ | Integration giới hạn nếu engine tương thích | Production host, network, clustering, resource constraints |
| **Container real datastore** | Chạy binary/server thực trong Docker | CRUD, drivers, indexes, encoding, một phần transaction | Multi-node/failover production nếu chỉ một node |
| **Ephemeral multi-node environment** | Nhiều nodes/replicas/cluster đúng topology | Replication, routing, failover, availability | Managed cloud control plane, traffic/data thật |
| **Staging/pre-production** | Môi trường gần production cả app, secrets và config | Deployment/config, integrations, rollout rehearsal | Traffic volume, skew, production incidents chưa mô phỏng |
| **Production verification** | Canary, shadow traffic, probes có kiểm soát | Tương tác với điều kiện thực tế | Không thay exploratory/destructive fault tests |

**Một database “chạy trong Docker” không phải emulator** nếu đó là binary MongoDB/Redis/Cassandra/Neo4j thật. Tuy nhiên chỉ chạy binary thật **cũng không làm topology/cấu hình/dữ liệu/tải tự giống production**.

### 2.2. Cần phân biệt bằng chứng theo lớp

```mermaid
flowchart TB
    A[Domain/unit tests: fast & deterministic] --> B[Repository contract tests]
    B --> C[Real single-node datastore integration]
    C --> D[Multi-node, failure, consistency tests]
    D --> E[Staging end-to-end + migration]
    E --> F[Production canary + monitoring]
```

Các tầng **bổ sung**, không loại trừ nhau. Không cần mọi unit test mở bốn database; cũng không được thay mọi integration/failover tests bằng fake Map cho nhanh.

### 2.3. Test double có thể làm lỗi “biến mất”

Fake repository:

```java
final class FakeOrderRepository {
    private final Map<String, Order> data = new ConcurrentHashMap<>();

    void save(Order order) {
        data.put(order.id(), order);
    }

    Optional<Order> findById(String id) {
        return Optional.ofNullable(data.get(id));
    }
}
```

Fake này **không** có MongoDB BSON encoding, unique indexes, write concern, network failures, partial writes, transactions hay contention thực. Thậm chí việc dùng `ConcurrentHashMap` cũng không khiến toàn bộ các thao tác kiểm tra rồi ghi trở nên atomic.

Nếu dự án có business rule “chỉ tạo Order nếu id chưa tồn tại”, một fake `if (!containsKey) put` có thể vô tình cho kết quả khác lệnh MongoDB với unique index hoặc Redis SET NX. Cần contract test áp dụng cho cả fake và adapter thật để phát hiện mô hình giả không nhất quán.

### 2.4. Mọi assertion phải chỉ ra “đúng trong phạm vi nào?”

Ví dụ:

```text
Test: createOrder_shouldPersistExactlyOnce
Environment: fake in-memory
Evidence: service does not invoke fake.save twice in one path
Not proven: distributed idempotency, timeout-after-commit,
            concurrent inserts, replica failover
```

Khi đưa test vào review, hãy mô tả **hợp đồng và giới hạn** ngay trong tên/test documentation. “Cảm giác đã test” không phải evidence cho rollout.

## 3. Năm chiều fidelity quyết định kết quả

Một giả lập có thể giống **API** nhưng khác **ngữ nghĩa**; giống dữ liệu nhưng khác **quy mô**; giống topology nhưng khác **managed features**.

| Chiều | Câu hỏi bắt buộc |
|---|---|
| **API/protocol fidelity** | Request/response, errors, BSON/CQL/Cypher/RESP, codec có giống không? |
| **Semantic fidelity** | Null/not-found, unique constraint, transaction, TTL, ordering, consistency đúng không? |
| **Topology fidelity** | Single node, replica set, sharded cluster, multi-DC, routing, failover có tương đồng không? |
| **Operational fidelity** | TLS/ACL, pool, disk, CPU, memory, retention, backup, deploy/upgrade, monitoring ra sao? |
| **Workload/data fidelity** | Cardinality, index selectivity, hot partitions, skew, query plan, concurrency, data volumes có đại diện không? |

### 3.1. API fidelity không kéo theo semantic fidelity

Emulator có thể chấp nhận cú pháp “insert row” nhưng bỏ qua CQL consistency level. Fake có thể trả success cho MongoDB transaction dù application thực chạy trên MongoDB standalone không hỗ trợ multi-document transactions. Dịch vụ ảo có thể trả Neo4j `MERGE` result nhưng không thực thi graph uniqueness constraint.

### 3.2. Version parity là điều kiện cần, chưa đủ

Staging chạy cùng major version MongoDB với production vẫn có thể khác:

- FCV/feature flags, storage engine và indexes.
- Replica set vs sharded cluster.
- Write concern/read preference.
- TLS, authentication roles và driver options.
- Oplog size/retention.
- Resource sizing/load.

Không kiểm tra một version number duy nhất rồi ghi “environment parity: PASS”. Cần **manifest cấu hình quan trọng** và cảnh báo drift.

### 3.3. Test data nhỏ có thể che lỗi thiết kế

Trên 50 Orders, truy vấn MongoDB thiếu index vẫn chạy nhanh; trên 50 triệu Orders, p99 có thể vượt SLA. Neo4j 100 nodes không tạo supernode fan-out. Cassandra 1 partition nhỏ không mô phỏng hot partition vài triệu rows. Redis 1.000 keys không gây eviction, resharding hay memory fragmentation.

Không dùng một test performance với 100 rows rồi kết luận production chịu được 100.000 requests/s. Cần workload có phân bố, skew, size, update/delete/TTL ratio và concurrency thực tế.

### 3.4. Managed service khác container mặc định

MongoDB Atlas, Redis managed, Cassandra-compatible cloud services và Neo4j Aura có thể bổ sung giới hạn, auth, control-plane, backup, autoscaling hoặc API feature khác self-hosted binaries. Một container community edition chạy local có thể **thiếu các feature/limits** production đang dùng (ví dụ Neo4j CDC edition-specific). Với dịch vụ cloud, cần kiểm tra **chính xác sản phẩm và deployment mode**, không suy tương đương vì dùng cùng tên thương hiệu.

### 3.5. Giả lập thời gian không phải hệ thống thời gian thực

Test giả `Clock.fixed` hữu ích cho business expiration; nhưng Redis server TTL, MongoDB oplog retention, Cassandra TTL/tombstone và Neo4j transaction log được quyết định bởi **server clock/lifecycle**, có độ trễ/race riêng. Không chỉnh Java Clock rồi khẳng định Redis `expired` notification hoặc Cassandra compaction đã xảy ra chính xác.

## 4. Chọn cấp test từ rủi ro, không từ sở thích công cụ

### 4.1. Risk-driven matrix

| Rủi ro | Unit fake/mock | Real single node | Multi-node/staging |
|---|---|---|---|
| Mapping DTO ↔ domain | Mạnh | Bổ sung | Không cần cho mọi case |
| BSON/CQL/Cypher serialization | Yếu | **Cần** | Cần khi version/config khác |
| Query syntax, indexes, uniqueness | Yếu | **Cần** | Cần với topology/large data |
| Transaction commit/rollback | Fake kiểm logic | **Cần đúng topology** | Cần failover/unknown commit |
| Replication/consistency | Không | Rất hạn chế | **Bắt buộc** khi yêu cầu distributed guarantee |
| Cache TTL/eviction | Fake clock phần domain | Cần Redis thật | Cần memory/cluster conditions |
| Failure retry logic | Mạnh nếu fake inject đúng | Cần driver integration | Cần network/failover faults |
| Security/TLS/ACL | Mock không đủ | Cần test config | **Staging gần production** |
| CDC/change streams | Mock parsing tốt | Cần source feature thật | Cần retention/failover/lag |
| Performance/hot keys | Không | Hạn chế | **Production-like data/workload** |
| End-to-end eventual consistency | Fake kiểm state machine | Cần vài services | Cần broker + full topology |

### 4.2. Tập trung test theo giả thuyết thất bại

Thay vì hỏi “có nên dùng Testcontainers không?”, đặt câu hỏi:

> Hành vi nào nếu sai sẽ làm mất dữ liệu, lộ thông tin, tạo duplicate payment hoặc khiến SLO không đạt? Lớp mô phỏng hiện tại có thực thi đúng cơ chế đó hay chỉ trả một response đã định nghĩa?

Ví dụ cần kiểm chứng **MongoDB unique index dưới concurrent requests** thì mock save() không đủ; cần MongoDB thật. Cần kiểm chứng **Redis connection failover** thì một Redis container đơn node không đủ. Cần chứng minh **Cassandra LOCAL_QUORUM khi một replica chết** thì mock CqlSession không đủ và single-node test cũng không đủ.

### 4.3. Chiến lược test portfolio

Trong pipeline phát triển:

1. **Unit/domain tests** thường xuyên, milliseconds/seconds, deterministic.
2. **Repository contract/integration** với database thật, chạy trong CI theo PR.
3. **Topology/security/failure suites** chạy theo lịch, release gate hoặc thay đổi hạ tầng quan trọng.
4. **Staging E2E/load/upgrade/migration** trước release rủi ro cao.
5. **Canary và production monitoring** khi triển khai có guardrail và rollback.

Không vì test multi-node đắt mà loại bỏ hoàn toàn; cũng không bắt hàng nghìn unit tests khởi động cluster bốn kho trên mỗi method.

## 5. MongoDB: giả lập document API không chứng minh index, transaction hoặc failover

### 5.1. Những gì một fake Mongo repository không có

Một fake dạng `Map<String, Order>` có thể trả đúng Order sau save, nhưng:

- Không encode/decode `ObjectId`, `Decimal128`, binary UUID, dates và custom converters như MongoDB driver.
- Không mô phỏng unique/compound/partial/TTL indexes, collation và query planner.
- Không có read preference, write concern, server selection timeout hoặc retryable writes.
- Không có multi-document transaction/session và commit unknown result.
- Không có oplog, Change Streams, resume token và history retention.
- Không mô phỏng sharding/resharding, primary election hoặc transient errors.
- Có thể không phân biệt `update`, `replace`, `upsert`, `matchedCount` và `modifiedCount`.

**Ví dụ bẫy:** Fake có thể cho hai records có cùng normalized email vì không có unique index. Test service `findByEmail` vẫn pass, nhưng production insert thất bại. Ngược lại, fake “check rồi insert” đơn giản có thể ngăn duplicate trong test một luồng nhưng **không bảo đảm atomic** khi hai writers cạnh tranh.

### 5.2. Dùng MongoDB real server cho query/codec

Những cases nên có **real MongoDB integration tests**:

| Case | Assertion ở server |
|---|---|
| Custom value converter | BSON representation và round-trip đúng |
| Compound unique index | Concurrent duplicate bị chặn |
| Partial index | Tập documents nào thuộc index đúng |
| `Decimal128` vs String/Double | Precision và type phù hợp |
| Query/collation | Case sensitivity, sort/null semantics |
| `replaceOne` vs `updateOne` | Fields bị giữ/mất như mong đợi |
| Upsert + $setOnInsert | Concurrent insert và idempotency |
| Transaction | Commit/abort atomic trên topology hỗ trợ |
| Change Stream | Events/operationType/token sau committed changes |
| TTL index | Cấu hình đúng và eventual deletion sau server sweep |

**Lưu ý:** Một MongoDB single-node replica set được khởi chạy bằng Testcontainers có thể hỗ trợ nhiều transaction/change stream APIs, nhưng nó **không** tương đương replica set ba node có elections/replication lag.

### 5.3. MongoDBContainer với JUnit 5

Ví dụ dùng Testcontainers module dành cho MongoDB và JUnit Jupiter; pin image tag/BOM theo phiên bản dự án:

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
class MongoRepositoryIntegrationTest {
    @Container
    static final MongoDBContainer mongo = new MongoDBContainer(
        DockerImageName.parse("mongo:7.0"));

    @Test
    void readsBsonFromRealServer() {
        try (MongoClient client = MongoClients.create(
                mongo.getReplicaSetUrl())) {
            MongoCollection<Document> orders = client
                .getDatabase("test_commerce")
                .getCollection("orders");

            orders.insertOne(new Document("_id", "o-42")
                .append("tenantId", "t-7")
                .append("revision", 1L));

            Document saved = orders.find(
                new Document("_id", "o-42")).first();

            assertEquals("t-7", saved.getString("tenantId"));
            assertEquals(1L, saved.getLong("revision"));
        }
    }
}
```

Testcontainers API/image compatibility và container startup timeout cần cấu hình theo version. Trong ví dụ này collection tên `orders` và ID cố định được dùng bởi **một test**; nếu nhiều tests dùng chung container/schema, cần tạo namespace riêng hoặc cleanup có kiểm soát để tránh rò trạng thái giữa tests.

### 5.4. Test transaction phải chứng minh rollback

Một kịch bản:

```text
Begin MongoDB transaction.
Insert Order o-42.
Insert Outbox evt-42.
Force error before commit.
Abort transaction.
Read both collections outside session.
Assert neither Order nor Outbox became visible as committed.
```

Phải chạy trên deployment hỗ trợ transaction; nếu test thấy lỗi “transactions not supported” do dùng standalone MongoDB, đó là **invalid test topology**, không phải bằng chứng code nghiệp vụ sai.

Sau rollback test, cần thêm **successful commit**, **concurrent unique constraint**, **transient transaction retries**, **unknown commit result** và **side effects ngoài transaction**. Một single-node replica set có thể kiểm tra commit/rollback cơ bản nhưng **không chứng minh failover/rollback across replica elections**.

### 5.5. Không dùng mock để khẳng định read concern/write concern

```text
Write concern acknowledged / majority
Read preference primary / secondary
Read concern local / majority / snapshot
```

đều liên quan replication history, visibility và cluster topology. Một fake thường chỉ giữ một bản sao trạng thái, trả dữ liệu ngay tức thì. Để kiểm thử semantics read-your-writes, stale secondary reads hoặc failover continuity, cần topology nhiều nodes, workload và options tương ứng. Đừng tuyên bố “read concern majority đã được test” chỉ vì in-memory fake trả đúng kết quả.

### 5.6. TTL index và Change Streams cần test server-time behavior

Một test đặt document TTL 1 giây, ngủ 1 giây rồi assert document đã bị xóa **có thể flaky**, vì TTL cleanup diễn ra theo chu kỳ của server, không phải deadline hard real-time. Dùng bounded eventual assertion và ghi rõ khoảng chờ; không coi độ trễ deletion là sai nếu còn trong semantics. Tương tự, `fullDocument=updateLookup` có race; test fake “event + snapshot tại đúng T” không chứng minh server trả ảnh chính xác của từng update.

### 5.7. Sharding và replica election

Để kiểm tra:

- Shard key distribution/hot shards.
- Cross-shard transaction limitations/performance.
- Mongos routing/server selection.
- Primary election, retryable writes và unknown commit.
- Secondary lag và read preference.

cần dựng **replica set nhiều node hoặc sharded topology** phù hợp, hoặc staging gần production. Một Testcontainers MongoDBContainer đơn lẻ không đủ dù client kết nối bằng chuỗi replica set.

### 5.8. Khi MongoDB Atlas khác self-hosted MongoDB

Managed deployment có private endpoints, credential rotation, feature controls, backup/restore, tier quotas và autoscaling khác container local. Với features quan trọng, thực hiện configuration parity tests và staging smoke tests trên dịch vụ tương tự production; tránh dùng production credentials/data cho local tests.

## 6. Redis: fake key-value không kiểm tra TTL, eviction, cluster và persistence

### 6.1. Những điều Map không thể hiện đúng

```java
Map<String, String> fakeRedis = new ConcurrentHashMap<>();
fakeRedis.put("cache:order:o-42", "PAID");
```

Không đủ để mô phỏng:

- TTL expiration, lazy/active expiry và key eviction.
- Data structures: hash, sorted set, list, stream, geospatial.
- Atomic commands như `SET NX EX`, Lua scripts và conditional updates.
- Pub/Sub subscriber disconnect (no durable replay).
- Redis Streams consumer groups, pending entries và `XACK/XAUTOCLAIM`.
- Replication, AOF/RDB persistence, restart và failover.
- Redis Cluster hash slots/MOVED/ASK redirects.
- ACL/TLS, command/script restrictions.
- Client command queue, pooling, event-loop stalls và OOM/eviction policies.

Fake không có expiry đôi khi làm cache behavior trông ổn định giả tạo. Fake có expiry quá chính xác lại làm test khẳng định một **hard real-time guarantee** mà Redis không hứa cho keyspace events.

### 6.2. Redis real container cho contract tests

Với một Redis server thật (ví dụ Testcontainers GenericContainer), kiểm tra:

| Case | Assert |
|---|---|
| `GET` không có key | Nil/empty được map thành cache miss, không timeout |
| `SET` with expiration | Key có TTL và eventually unavailable khi expired |
| `SET NX EX` | Chỉ một contender giữ lease trong phạm vi atomic command |
| Lua compare-and-delete | Wrong owner không xóa lease worker mới |
| `HGET` nonexistent field | Phân biệt missing field với wrong type |
| `XADD` + `XREADGROUP` | Consumer group nhận entries đúng |
| Crash trước `XACK` | Entry pending được recover/reclaim theo policy |
| ACL | Role không có quyền destructive command bị từ chối |
| Serialization | Bytes/String/JSON/TTL/key namespace round-trip |

### 6.3. Testcontainers Redis GenericContainer

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

import static org.junit.jupiter.api.Assertions.assertNull;

@Testcontainers
class RedisCacheIntegrationTest {
    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>(DockerImageName.parse("redis:7.2"))
            .withExposedPorts(6379);

    @Test
    void missingKeyIsNotConnectionFailure() {
        String url = "redis://" + redis.getHost() + ":"
            + redis.getMappedPort(6379);
        RedisClient client = RedisClient.create(url);
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            assertNull(connection.sync().get("missing:key"));
        } finally {
            client.shutdown();
        }
    }
}
```

Trong production, còn cần test Redis ACL, TLS, username/password, timeout và cluster topology riêng. Client shutdown ở test này khác lifecycle client singleton trong app; dùng `try-with-resources`/teardown cho scope test để không rò connections.

### 6.4. TTL không phải timer chắc chắn phát event đúng giây

Test đúng:

```text
SET key value EX 2
Eventually GET key -> nil (trong bounded allowance)
```

Test sai:

```text
Sleep exactly 2000ms
Assert subscriber got keyevent:expired at exactly 2000ms
```

Redis expired notifications phụ thuộc cấu hình và active/lazy expiration, đồng thời Pub/Sub không có replay nếu subscriber offline. Java `Clock.fixed` chỉ điều khiển application clock, không tự điều khiển Redis server clock.

### 6.5. Redis Streams: cần test cả pending recovery

Luồng:

```text
Producer XADD event E42
Consumer A XREADGROUP E42
Sink applies E42
Consumer A crashes before XACK
Consumer B claims pending E42
Sink must not apply effect twice
Consumer B XACK after confirmed idempotent result
```

Không chỉ assert Redis `XADD`/`XREADGROUP` chạy được; chính crash **giữa sink commit và XACK** làm xuất hiện duplicate. Một fake queue tự xóa khi dequeue sẽ che lỗi pending/retry semantics.

### 6.6. Redis Cluster: một Redis container không thử được hash-slot routing

Production Redis Cluster có keys phân bố qua slots, MOVED/ASK responses, failover/resharding và hạn chế script/multi-key atomicity theo slot. Để kiểm thử **cross-slot errors, cluster-aware client topology refresh, routing và primary changes**, cần dựng real Redis Cluster với nhiều nodes hoặc staging tương đương.

Một Redis single node có thể chạy các commands bình thường nhưng không chứng minh `MULTI/EXEC`, Lua script đa key hay pipeline sẽ hoạt động trên keys khác slots trong Cluster.

### 6.7. Persistence và failover là câu chuyện khác TTL

Nếu dự án dùng Redis làm **nguồn dữ liệu quan trọng**, phải kiểm tra chế độ AOF/RDB, fsync, replication và failover durability. Local Redis mặc định có thể khác hoàn toàn managed Redis production. Các test sau restart/failover phải đo **điều được server xác nhận** và dữ liệu thực còn giữ, không chỉ SET/GET khi một node đang khỏe.

### 6.8. Không biến cache hit test thành kiểm thử nhất quán nguồn

Một test Redis fake có thể đặt `Order.status=PAID` và trả ngay, nhưng không chứng minh cache invalidation từ MongoDB outbox thành công hoặc không có stale overwrite sau retry. Dùng end-to-end integration pipeline để kiểm chứng nguồn commit, event, Redis invalidation, re-read và TTL policy; Redis GET đơn lẻ không thể chứng minh cross-store consistency.

## 7. Cassandra: single-node không đại diện replication, consistency hay CDC

### 7.1. Những gì một fake CQL client dễ bỏ qua

Một fake có thể tạo `Map<PrimaryKey, Row>`, nhưng Cassandra có những đặc điểm khác:

- **Partition key, clustering key**, restrictions của CQL và data modeling theo query.
- **Last-write-wins** và timestamp semantics trong các tình huống phù hợp, không đơn giản “lệnh tới sau thắng” theo Java thread.
- **Consistency levels** như `ONE`, `LOCAL_QUORUM` và tương tác với số replicas đang sẵn sàng.
- **Lightweight Transactions (LWT)**/conditional writes, giá trị `[applied]`.
- Replica repair, hints, tombstones, TTL và compaction lifecycle.
- Driver token-aware routing, local datacenter, paging/continuous querying theo khả năng.
- Node bootstrap/decommission, rolling upgrade, network partitions.
- CDC commitlog/cdc_raw, connector lag và disk backpressure.

Một fake lưu toàn bộ rows trong một Map có tính nhất quán mạnh ngay tức thì; không thể thay thế một cluster có nhiều replicas và consistency policy khác nhau.

### 7.2. Test schema CQL với engine thật

Ví dụ:

```cql
CREATE TABLE orders_by_tenant (
    tenant_id text,
    order_id text,
    status text,
    revision bigint,
    PRIMARY KEY ((tenant_id), order_id)
);
```

Contract tests cần kiểm tra:

1. CQL `PreparedStatement` bind đúng types và marker order.
2. Query có đầy đủ partition key và clustering restrictions phù hợp.
3. Dữ liệu được serialize/deserialize đúng (UUID, decimal, collections, timestamp).
4. CQL INSERT/UPDATE có đúng semantics upsert dự kiến.
5. TTL/tombstone behavior khi đọc về sau.
6. LWT `IF NOT EXISTS`/`IF revision = ?` trả `applied=true/false` theo điều kiện.
7. Paging fetch các pages tiếp theo, không chỉ page đầu.
8. Các indexes/secondary-access patterns được đánh giá với dữ liệu đại diện.

### 7.3. Một Cassandra container có ích nhưng chưa đủ

Testcontainers có module cho Cassandra phù hợp các phiên bản được hỗ trợ. Với một container, có thể:

- Test kết nối CqlSession với local datacenter.
- Tạo schema/keyspace và validate types.
- Execute prepared statements và LWT cơ bản.
- Thử một số error cases và paging.

Nhưng không thể từ đó kết luận:

- `LOCAL_QUORUM` khi có ba replicas hoạt động đúng.
- Read repair/replica divergence đã được kiểm tra.
- Node failure không làm mất availability.
- Coordinator routing/load balancing đúng ở nhiều DC.
- Rolling upgrade không gây semantic incompatibility.

Một cluster **1 node, replication factor 1** không mô phỏng được “một trong ba replicas bị down”.

### 7.4. Java Testcontainers Cassandra ví dụ

Ví dụ khởi động server thật:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

import static org.junit.jupiter.api.Assertions.assertNotNull;

@Testcontainers
class CassandraCqlIntegrationTest {
    @Container
    static final CassandraContainer<?> cassandra =
        new CassandraContainer<>(
            DockerImageName.parse("cassandra:4.1"));

    @Test
    void realCqlDriverCanQuerySystemSchema() {
        try (CqlSession session = CqlSession.builder()
            .addContactPoint(new InetSocketAddress(
                cassandra.getHost(),
                cassandra.getMappedPort(9042)))
            .withLocalDatacenter(cassandra.getLocalDatacenter())
            .build()) {
            var row = session.execute(
                "SELECT release_version FROM system.local")
                .one();
            assertNotNull(row);
        }
    }
}
```

Testcontainers/Cassandra driver constructor và datacenter APIs phải khớp bộ dependency. Trong một số môi trường image startup chậm, cần cấu hình timeouts/resource limits; đừng sửa test bằng cách `Thread.sleep(60000)` tùy tiện rồi cho rằng service healthy.

### 7.5. Test LWT cần phân biệt `false` với exception

```text
INSERT ... IF NOT EXISTS (first attempt)  -> applied=true
INSERT same PK ... IF NOT EXISTS (replay)  -> applied=false
Network error while INSERT may commit    -> outcome unknown
```

Một fake implementation:

```java
boolean insertIfAbsent(Key key, Row value) {
    return map.putIfAbsent(key, value) == null;
}
```

có thể kiểm tra phần nào logic duplicate/idempotency, nhưng không kiểm chứng driver response, Paxos/LWT contention, timeout và consistency under load. Cần test cùng operation ID/payload hash để phân biệt idempotent replay với conflict thật.

### 7.6. Multi-node consistency/failure tests

Để kiểm thử distributed guarantees, dựng cluster có **replication factor > 1** và số nodes/data centers tương ứng:

| Kịch bản | Câu hỏi |
|---|---|
| Stop một replica | `QUORUM/LOCAL_QUORUM` còn đáp ứng được không? |
| One vs quorum reads | Khi nào read có thể stale trong workload thực? |
| Concurrent writes | Resolver/timestamp/LWT ra trạng thái nào? |
| Coordinator failover | Driver có retry/failover theo policy không? |
| Network partition | Lệnh write có bị timeout, unknown hay unavailable? |
| Hinted handoff/repair | Dữ liệu có hội tụ sau sự cố không? |
| Tombstone/TTL | Compaction/grace period có ảnh hưởng kết quả và disk không? |
| Multi-DC | Local DC routing và consistency semantics ra sao? |

Test phải pin consistency, replication config, deterministic event IDs và timeouts. **Không thiết kế một test dự đoán thứ tự last-write-wins bằng wall clock Java nếu Cassandra dùng timestamps/replicas riêng.**

### 7.7. Cassandra CDC cần pipeline riêng

Bật `WITH cdc = true` trên bảng không tự tạo Kafka topic hoặc Java Flux. Test CDC đầy đủ cần:

```text
CQL write
 -> Cassandra commitlog/CDC raw (per node)
 -> CDC agent/connector
 -> durable broker
 -> Java consumer
 -> sink apply
 -> checkpoint/ack
```

Một integration test chỉ chạy CQL insert rồi assert row tồn tại **không chứng minh** CDC event được phát, dedup replicas đúng hoặc disk pressure được xử lý. Cần test schema evolution, tombstone, connector restart, broker failure, CDC raw quota và reprocessing.

### 7.8. Hiệu năng Cassandra phụ thuộc partition skew

Load test với keys đều nhau có thể cho latency tốt, nhưng production có một tenant rất lớn, hot partition hoặc wide partitions hàng triệu rows. Test representative workloads phải mô phỏng **khác biệt kích thước partitions, TTL/delete ratio, access patterns và scan/paging behavior**; không chỉ tăng số requests trên một bảng nhỏ.

## 8. Neo4j: fake graph không mô phỏng Cypher planner, constraints hay routing

### 8.1. In-memory adjacency map khác graph database

Một fake graph có thể lưu:

```java
Map<String, Set<String>> userOrders = new HashMap<>();
```

và trả đúng neighbors, nhưng chưa kiểm chứng:

- Cypher `MATCH/MERGE/CREATE/DELETE` semantics, null propagation và result mapping.
- Labels, relationship types, patterns/variable-length traversals.
- Indexes và uniqueness/relationship constraints được hỗ trợ theo phiên bản.
- Transaction isolation, concurrent MERGE/lock contention.
- Driver sessions, routing URI, read/write modes, bookmarks.
- Cluster leader changes, transaction retries và causal consistency.
- Neo4j CDC/transaction log retention (nếu edition/version hỗ trợ).
- Supernodes/fan-out, memory, query planner và GC/resource behavior.

Một fake "đồ thị vô hạn nhưng search tức thì" sẽ làm ứng dụng trông nhanh và ổn định, dù production graph query có thể rất chậm.

### 8.2. Cypher parameterization cần server thật

Ví dụ:

```cypher
MATCH (u:User {tenantId:$tenantId, uid:$uid})
OPTIONAL MATCH (u)-[:PLACED]->(o:Order)
RETURN u.uid AS uid, collect(o.orderId) AS orderIds
```

Cần test:

1. Tham số `$tenantId/$uid` bind đúng, không nối raw Cypher.
2. `OPTIONAL MATCH` không có relationships trả shape/null đúng.
3. `collect` có semantics đúng với null/duplicates.
4. Projection result mapping về Java đúng types.
5. Tenant ownership predicates có ở tất cả query paths.
6. Index/constraint phù hợp với query plan và data distribution.

Một mocked `Record` do test author tự tạo có thể che lỗi mapping của Java Driver/Neo4j server ở `null`, temporal, spatial, list hoặc node/relationship values.

### 8.3. Neo4j Testcontainers real server

Ví dụ dùng Neo4jContainer và Driver, với Community image cho các chức năng được edition đó hỗ trợ:

```java
import org.junit.jupiter.api.Test;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.testcontainers.containers.Neo4jContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
class Neo4jCypherIntegrationTest {
    @Container
    static final Neo4jContainer<?> neo4j =
        new Neo4jContainer<>("neo4j:5.26")
            .withAdminPassword("test-only-password");

    @Test
    void cypherValueIsBoundToParameter() {
        try (Driver driver = GraphDatabase.driver(
                neo4j.getBoltUrl(),
                AuthTokens.basic("neo4j", "test-only-password"))) {
            try (var session = driver.session()) {
                long count = session.executeWrite(tx -> {
                    tx.run("""
                        CREATE (:User {
                          tenantId: $tenantId,
                          uid: $uid
                        })
                        """, org.neo4j.driver.Values.parameters(
                            "tenantId", "t-7", "uid", "u-42"))
                        .consume();
                    return tx.run("""
                        MATCH (u:User {
                          tenantId: $tenantId, uid: $uid
                        })
                        RETURN count(u) AS n
                        """, org.neo4j.driver.Values.parameters(
                            "tenantId", "t-7", "uid", "u-42"))
                        .single().get("n").asLong();
                });
                assertEquals(1L, count);
            }
        }
    }
}
```

Test nên có fixture isolation (unique UID/test database hoặc cleanup) khi suite chạy nhiều lần hoặc song song. Example image/version là tham chiếu minh họa, không tự xác nhận compatibility hay licensing. Với Neo4j Enterprise features phải dùng image/edition hợp lệ, cấu hình license/EULA tương ứng và tuân thủ điều kiện sử dụng.

### 8.4. MERGE cần test under concurrent writers

```text
Worker A: MERGE (u)-[:PLACED]->(o)
Worker B: MERGE (u)-[:PLACED]->(o)
```

Fake adjacency set thường tự dedup cạnh trong một process, nên test pass dù database có race constraints/transaction retry khác. Real Neo4j integration test phải tạo indexes/constraints phù hợp, chạy concurrent transactions, quan sát lock/constraint handling và verify graph invariants cuối cùng.

**Không chỉ assert số lần repository MERGE được gọi**; assert quan hệ đúng, không bị tạo duplicate hoặc không bị thiếu sau commit/retry.

### 8.5. Session và transaction retry

Neo4j Driver có managed transaction APIs với retry theo contract. Nếu callback retry có side effect Redis/HTTP ngoài graph, một fake driver luôn gọi callback đúng một lần sẽ không bắt được duplicate side effects. Test có thể inject transient exception để kiểm tra logic orchestration, nhưng cần thêm **driver/cluster test** để kiểm chứng error classification và failover behavior thực tế.

### 8.6. Causal consistency và routing topology

Một Neo4jContainer đơn node không chứng minh:

- `neo4j://` routing qua nhiều server.
- Read replicas có thể lag.
- Bookmarks được truyền đúng giữa sessions.
- Leader/follower switch và transaction retry không mất dữ liệu.
- Managed cloud routing/network/config behavior.

Nếu ứng dụng đòi **read-your-writes qua các sessions/replicas**, cần topology thật, bookmarks và bài kiểm tra đọc đúng sau write; không giả định từ một fake graph nhất quán tuyệt đối.

### 8.7. CDC/trigger khác nhau theo phiên bản/edition

Neo4j CDC procedures/transaction log và APOC triggers không phải cùng một cơ chế. Một Neo4j Community single-node container có thể **không có feature** production dùng. Test suite phải đánh dấu `SKIPPED_UNSUPPORTED_FEATURE` minh bạch hoặc chạy đúng edition/staging, không mock procedure response rồi tuyên bố đã kiểm chứng CDC retention/replay.

### 8.8. Representative graph data

Để đánh giá traversal performance:

- Tạo graph có degree distribution/communities/isolated nodes gần thật.
- Có supernodes với rất nhiều edges.
- Có nhiều labels/types/tenants và rich properties.
- Có concurrent mutations, deletes và reparenting.
- Dùng `PROFILE/EXPLAIN` với database/test data đại diện.

Một graph tạo ngẫu nhiên đều (uniform random) với 1.000 nodes có thể không bộc lộ worst-case fan-out của truy vấn recommendation production.

## 9. Contract testing: kiểm tra hành vi của adapter thay vì chi tiết mock

### 9.1. Một repository interface chưa xác định đầy đủ semantics

Ví dụ:

```java
interface OrderRepository {
    Optional<Order> find(String tenantId, String orderId);
    SaveResult saveIfAbsent(Order order);
    boolean replaceIfRevision(Order order, long expectedRevision);
}
```

Chỉ nhìn chữ ký này chưa thể biết:

- Nếu không tìm thấy, trả `Optional.empty` hay ném exception?
- `saveIfAbsent` có atomic dưới concurrent calls không?
- `replaceIfRevision` trả false khi not-found, stale revision hay technical error?
- Một timeout sau write có được coi `UNKNOWN` không?
- Key `tenantId+orderId` có unique constraint thật không?
- Java object có serializer round-trip đúng không?

**Repository contract** cần mô tả input/output, isolation, consistency, retry/idempotency và error taxonomy, không chỉ Java method signatures.

### 9.2. Chạy cùng một bộ hợp đồng trên fake và real adapter

Một bộ tests abstract:

```java
abstract class OrderRepositoryContract {
    protected abstract OrderRepository repository();

    @org.junit.jupiter.api.Test
    void missingOrderReturnsEmpty() {
        var missing = repository().find("t-7", uniqueOrderId());
        org.junit.jupiter.api.Assertions.assertTrue(missing.isEmpty());
    }

    @org.junit.jupiter.api.Test
    void sameBusinessKeyCannotBeInsertedTwice() {
        Order first = sampleOrder(uniqueOrderId());
        SaveResult one = repository().saveIfAbsent(first);
        SaveResult two = repository().saveIfAbsent(first);
        org.junit.jupiter.api.Assertions.assertEquals(
            SaveResult.CREATED, one);
        org.junit.jupiter.api.Assertions.assertEquals(
            SaveResult.ALREADY_EXISTS, two);
    }

    // uniqueOrderId, sampleOrder, Order, SaveResult:
    // fixtures/domain types do ứng dụng cung cấp.
}
```

Chạy suite cho:

1. Fake in-memory (tốc độ nhanh).
2. MongoDB real adapter.
3. Bất kỳ adapter khác thực sự có contract tương đương (cân nhắc eventual consistency).

Nếu fake pass nhưng real adapter fail, **fake thiếu fidelity hoặc adapter có bug**; cần điều tra. Không ép Cassandra/Redis/Neo4j phải thỏa một hợp đồng ACID mà engine đó không cung cấp; các contract phải mô tả khả năng của từng kho.

### 9.3. Invariants tốt hơn interaction counts

Phản mẫu:

```java
verify(repository, times(1)).save(order);
```

Đây có thể là unit test phù hợp cho orchestration, nhưng không chứng minh Order được lưu một lần trong source. Test business invariant mạnh hơn:

```text
Given same operation ID submitted concurrently N times,
then exactly one logical Order exists,
all valid retries observe compatible receipts,
no conflicting payload silently overwrites source,
and no duplicate audit/outbox effect is applied.
```

Những assertions này cần real datastore/unique constraints, concurrent clients và fault tests ở đúng transaction boundary.

### 9.4. Không trộn trách nhiệm các loại test

| Test | Cần quan sát |
|---|---|
| Unit service | Chọn branch, authorization, validation, retry policy |
| Repository contract | Mapping semantics và precondition behavior |
| Real DB integration | Cú pháp, serialization, indexes, schema, transaction cơ bản |
| Distributed fault test | Availability/consistency/failover/recovery |
| End-to-end workflow | Outbox, consumer, multi-store eventual convergence |
| Staging performance | Query plan, partition skew, throughput và saturation |
| Production canary | Tương thích với deployment và dữ liệu/traffic thực |

Không dùng `@MockBean` hay fake để chứng minh compatibility của driver, schema migrations hoặc server feature. Nhưng cũng không cần mong mọi lỗi business validation phải được test bằng cluster nhiều node.

### 9.5. Một contract có thể chứa thời gian chờ hội tụ

Với read model eventual:

```text
After Order authoritative commit,
Neo4j projection eventually contains relationship
within declared SLO, barring explicitly recorded DLQ/continuity gap.
```

Đừng assert graph có relationship **ngay trong cùng millisecond** sau commit MongoDB. Nhưng cũng đừng dùng `Thread.sleep(30_000)` rồi coi mọi failure là “chờ chưa đủ”; cần bounded polling, event progress observability và deadline để test kết luận rõ.

## 10. Testcontainers trong Java: dùng đúng chỗ và hiểu giới hạn

### 10.1. Vì sao Testcontainers thường tốt hơn DB giả?

Testcontainers tạo môi trường tạm chứa **server binary thật**, cho phép Java driver dùng giao thức thực qua cổng đã map và có teardown. Nó giúp:

- Phát hiện serializer/query incompatibility.
- Kiểm tra schema/index và DB-specific errors.
- Cô lập datasets giữa suites nếu namespace thiết kế đúng.
- Pin server image tags theo version cần hỗ trợ.
- Chạy cùng pattern local/CI nếu có container runtime.

Nhưng Testcontainers **không tự tạo topology nhiều node** chỉ vì class có tên container, không tự mô phỏng managed cloud IAM, không kiểm tra production load và không thay staging rollout.

### 10.2. Pin versions và tương thích driver/server

Không dùng:

```java
new GenericContainer<>("redis:latest")
```

trong test quan trọng cần reproducibility. Tags như `latest` làm test behavior thay đổi theo thời gian mà source code không đổi. Có thể pin tag + digest trong quy trình supply chain, kèm driver BOM:

```text
Testcontainers version: pinned by build BOM
MongoDB image: pinned major/minor or digest
Redis image: pinned major/minor or digest
Cassandra image: pinned major/minor or digest
Neo4j image: pinned version + edition/license
Java runtime: pinned distribution/version
```

Ngay cả tag cụ thể vẫn có thể bị republish tùy registry; digest và artifact provenance giúp tăng reproducibility ở môi trường bảo mật cao.

### 10.3. Khởi tạo container theo lớp test

Với JUnit Jupiter:

```java
@Testcontainers
class ExampleIntegrationTest {
    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.2"))
            .withExposedPorts(6379);
}
```

Static container thường sống qua lớp test, giảm overhead so với mỗi method. Nhưng static container còn nghĩa **state có thể bị chia sẻ giữa methods**: mỗi test phải dùng key prefix riêng hoặc cleanup/cơ chế isolation đáng tin cậy. Không dựa vào thứ tự chạy của các `@Test` khi CI chạy song song.

### 10.4. Chờ readiness, không ngủ cố định

Một anti-pattern:

```java
container.start();
Thread.sleep(20_000);
client.connect();
```

Máy nhanh lãng phí thời gian, máy chậm vẫn fail. Dùng wait strategy/readiness phù hợp:

- Health endpoint/driver ping.
- Log marker được server đảm bảo sau startup (nếu thích hợp).
- Port open **cộng** service-ready check; port mở không luôn nghĩa DB sẵn sàng nhận transaction.
- Timeout hợp lý, log startup khi lỗi.

Không dùng “container process alive” thay cho “database ready/cluster healthy”. Cassandra có thể lắng nghe port trước khi topology và schema metadata ổn định; MongoDB replica set cần initialize/elect primary; Neo4j cần sẵn sàng Bolt/schema.

### 10.5. Dynamic connection properties trong Spring Boot test

Khi Testcontainers map host ports ngẫu nhiên, không hard-code localhost:27017 hay 6379. Có thể dùng `@DynamicPropertySource`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
class MongoSpringIntegrationTest {
    @Container
    static final MongoDBContainer mongo = new MongoDBContainer(
        DockerImageName.parse("mongo:7.0"));

    @DynamicPropertySource
    static void mongoProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.mongodb.uri",
            mongo::getReplicaSetUrl);
    }

    @Test
    void applicationContextConnectsToMongo() {
        // Assert repository/transaction behavior using injected beans.
    }
}
```

Ví dụ chọn property theo Spring Boot version tương thích. **Đừng để một application context test vô tình đọc production connection URI** nếu dynamic property không được áp hoặc test profile bị cấu hình sai. Có thể thêm fail-fast guard xác minh host/container namespace trong integration test.

### 10.6. Spring Boot 3.1+ service connections

Một số Spring Boot/Testcontainers versions hỗ trợ `@ServiceConnection` để tự cấu hình connection details. Nếu dùng feature đó, vẫn phải xác minh:

- Connection tới **test container thật**, không fallback production config.
- Credentials/TLS/driver mapping đúng.
- Multiple containers/connections được phân biệt tên phù hợp.
- Test lifecycle khớp application context cache.

Service connections giúp giảm boilerplate, **không làm server giả lập thành production topology**.

### 10.7. Parallel tests và resource exhaustion

Chạy bốn images (MongoDB, Cassandra, Neo4j, Redis) nhiều lần trên cùng một CI runner có thể gây:

- OOM/cpu starvation, false timeouts.
- Port/test namespace conflicts nếu hard-code cổng.
- Container startup races.
- Dữ liệu rò giữa methods dùng chung DB.
- Docker Desktop/daemon network issues.
- Flaky tests do runner đang tải cao.

Cần phân nhóm suites, giới hạn parallelism, cấu hình memory/CPU và dùng independent namespaces. Không tăng test timeout vô hạn để che capacity problem.

### 10.8. Container reuse trong local và CI

Testcontainers reuse có thể giảm chi phí local, nhưng nếu state không được xóa thì test không còn cô lập. Không bật reuse vô tội vạ trên CI có dữ liệu chéo giữa pull requests. Phải chọn chính sách:

```text
Local fast feedback: optional reuse with explicit reset policy.
CI PR integration: isolated containers and deterministic cleanup.
Release staging: persistent environment with migration/reconciliation.
```

Nếu test không thể lặp lại hai lần độc lập với cùng đầu vào, phải điều tra fixture/state isolation trước khi kết luận DB lỗi.

### 10.9. Container runtime là một phụ thuộc của CI

Testcontainers cần môi trường container runtime phù hợp. Trên runners không có Docker/Podman compatible endpoint hoặc permissions, integration suite có thể fail **trước khi test application**. Phân loại đó là **test infrastructure failure**, không phải bug MongoDB/Redis/Cassandra/Neo4j; CI nên báo rõ và không silently skip release-gate tests.

### 10.10. Log/error diagnostics của container

Khi test fail startup, thu log server, exit code, image digest, hostname, port mappings và driver exceptions đã redaction. Không in passwords/connection URIs có secrets. Nếu error do test container không ready, sửa readiness/test infra; nếu error do schema migration, sửa application; không đánh đồng mọi exit code là “flaky”.

## 11. Spring Boot, slices và integration boundaries

### 11.1. Dùng test slice theo mục đích

Một số test slices/autoconfiguration giúp chỉ khởi tạo phần cần test:

- `@DataMongoTest` phù hợp kiểm tra mapping/repository/query cho Spring Data MongoDB trong phiên bản Spring Boot tương ứng.
- Redis không nhất thiết có sẵn một test slice chuẩn tương đương `@DataMongoTest` trong mọi bộ Spring Boot; cần kiểm tra annotation/autoconfiguration thực có trong dependency và chọn test context hoặc `@SpringBootTest` phù hợp.
- Với Cassandra/Neo4j, chọn các test slices hoặc cấu hình context có thật theo Spring Boot version đang dùng; tránh đoán tên annotation.
- `@SpringBootTest` cho integration xuyên service/persistence beans khi cần.

Không coi slice test tự động cung cấp database server thật. Nó có thể tạo beans/repository nhưng vẫn cần **connection tới test datastore**, hoặc theo phiên bản có/không có embedded support. Nếu test vô tình dùng fake repository, phải ghi rõ đó là slice/mock test, không gọi database integration.

### 11.2. Repository test không thay controller/security test

Một MongoDB repository test chứng minh:

```java
Filters.eq("tenantId", "t-7")
```

được encode/execute đúng; nhưng không chứng minh HTTP controller luôn lấy `tenantId` từ authenticated principal. Cần controller/security integration test cho authorization/tenant isolation, query validation, error mapping và response redaction.

### 11.3. Transaction boundaries của Spring

`@Transactional` trên một Spring service không tự tạo transaction xuyên MongoDB, Redis, Cassandra và Neo4j. Test dùng fake repos có thể rollback tất cả Map changes bằng một helper giả nhưng production là **multiple independent stores**. Cần explicit MongoDB/Neo4j transaction manager trong phạm vi hỗ trợ, outbox hoặc saga để phối hợp các stores, và end-to-end failure tests cho partial successes.

### 11.4. Reactive tests phải được subscribe

Một đoạn:

```java
Mono<Order> publisher = service.saveOrder(order);
// Không subscribe: với cold Publisher, write có thể chưa chạy.
```

Test đúng dùng StepVerifier/await và assert source state:

```java
import reactor.test.StepVerifier;

StepVerifier.create(service.saveOrder(order))
    .assertNext(saved ->
        org.junit.jupiter.api.Assertions.assertEquals(
            order.id(), saved.id()))
    .verifyComplete();
```

Nhưng **verifyComplete không tự chứng minh transaction commit** nếu reactive pipeline emit item trước khi commit hoặc side effect bên ngoài chưa hoàn tất. Tùy contract, sau Publisher terminal cần đọc lại ở client/session độc lập để kiểm chứng durable state; với eventual projection cần bounded convergence assertion.

### 11.5. Không dùng `block()` tùy tiện trong production code để test dễ

Việc test gọi `Mono.block()` ở test thread có thể hợp lệ khi muốn assertion đồng bộ, nhưng không dùng điều đó làm cớ để chuyển WebFlux non-blocking service thành blocking trên event loop. Kiểm tra boundedElastic, driver resource lifecycle, backpressure và cancellation ở các tests riêng.

### 11.6. Test slices có thể dùng bean khác production

Test profile có thể tạo `MongoTemplate` với converter khác production, tắt authentication, đổi serializer Redis, dùng in-memory fake hoặc bypass transaction manager. Bất kỳ khác biệt nào làm assertions **không đại diện production** phải được ghi vào parity manifest; ưu tiên reusing production configuration và chỉ override endpoints/credentials/dataset.

### 11.7. “Test passed” không tự là “migrations succeeded”

Một integration test tạo schema từ đầu có thể pass nhưng production nâng cấp từ schema cũ vẫn lỗi. Cần **migration tests** từ snapshot/schema version trước, kiểm tra mixed old/new data, rolling deployment compatibility, index builds và rollback/recovery. Không reset database trên production như test fixture.

## 12. Failure injection: lỗi giả và lỗi mạng thật khác nhau thế nào?

### 12.1. Mock exception không bằng failover

Unit test có thể:

```java
when(repository.save(any()))
    .thenThrow(new TransientStorageException("temporary"));
```

và xác minh application retry ba lần. Điều đó **chứng minh nhánh retry trong logic**, không chứng minh:

- Driver thực sự phân loại lỗi failover là transient.
- Request đầu tiên đã gửi đến server hay chưa.
- Server đã commit trước khi client nhận exception hay chưa.
- Driver pool/retryable writes tự retry trước application.
- Primary election làm thay đổi read/write visibility ra sao.
- Backoff behavior dưới 1.000 requests cạnh tranh.

Để kiểm chứng thực, cần các test môi trường có kiểm soát ở lớp network/topology/driver.

### 12.2. Các điểm ngắt trên dòng thời gian

```text
T0: client tạo request.
T1: client queue/pool.
T2: socket gửi bytes.
T3: server nhận request.
T4: server thực thi.
T5: server commit/ack persistence.
T6: server gửi response.
T7: client nhận response.
T8: Java classifier/domain trả result.
```

**Ngắt ở T0/T1** có thể làm write chắc chắn chưa đến server. **Ngắt giữa T4 và T7** có thể làm response mất dù write đã commit. Một mock ném exception tại Java method entry chỉ mô phỏng gần T0, không tái tạo unknown commit result ở T5/T6.

### 12.3. Fault matrix theo ranh giới

| Fault | Test double có thể mô phỏng gì? | Cần thực nghiệm thật để biết gì? |
|---|---|---|
| Service returns timeout | Retry decision | Socket state, unknown commit, driver classification |
| Connection refused | Error handling | Pool behavior, DNS/TLS, reconnect timing |
| Packet loss/delay | Có thể trả error giả | RTT, deadline, partial responses, backlog |
| Primary election | Mock retry flag | MongoDB/Neo4j topology, read/write routing |
| Redis failover/reshard | Mock MOVED event | Cluster slot refresh, pending commands |
| Cassandra replica down | Mock unavailable response | CL/replica availability, coordinator behavior |
| Disk full/quota | Mock write error | Source writes, CDC raw pressure, partial persistence |
| Process kill after sink commit | Simulate exception | External effect committed, ack lost, replay |
| Partitioned broker | Mock consumer error | Backlog, offset/PEL, retention catch-up |
| Slow database | Artificial delay | Real resource saturation, pool wait, query plan |

### 12.4. Network fault tooling không nên là test duy nhất

Các công cụ như **Toxiproxy**, network emulation/traffic control hoặc orchestrator faults có thể đưa latency, reset, packet loss vào đường client→database. Chúng hữu ích để kiểm tra drivers, timeouts, retries và circuit breakers, nhưng vẫn có giới hạn:

- Network proxy có thể không phản ánh đầy đủ kernel/TLS/managed routing.
- Một network reset không tự tạo leader election.
- Một server process kill khác power loss/disk corruption.
- Mocked clock không tạo replication lag thật.
- Test chạy một client không phản ánh retry storm nhiều instances.

**Cần gắn mỗi fault với một giả thuyết** và biết nó tiêm ở tầng nào.

### 12.5. Một thí nghiệm unknown commit đúng nghĩa

Kịch bản MongoDB/Neo4j hoặc một write có ack qua network:

1. Client gửi command có `operationId` ổn định.
2. Server áp dụng/commit theo contract.
3. Cố tình làm mất response trước khi client nhận được.
4. Java quan sát exception/timeout.
5. Classify `UNKNOWN_OUTCOME`, **không mặc định not applied**.
6. Đọc authoritative receipt/unique business key.
7. Nếu đã commit, xác nhận không tạo duplicate.
8. Ghi rõ initial outcome, resolution result và metrics.

Trong unit test có thể mô hình hóa trạng thái T5, nhưng **không tuyên bố đã chứng minh network/driver behavior** khi chưa thực sự thử ở topology tương ứng. Fault injection phải được tách khỏi production traffic.

### 12.6. Không retry không giới hạn trong fault tests

Nếu test cắt mạng 20 giây và worker retry vô hạn, test suite có thể treo. Đặt:

- Overall test deadline.
- Per-attempt timeout.
- Maximum attempts/retry budget.
- Bounded backoff/jitter.
- Cleanup trong `finally`/teardown.
- Lấy logs/metrics khi fail.

Nếu giả lập luôn ném lỗi, retry policy phải kết thúc theo điều kiện xác định; không cần để test chạy hàng giờ để chứng minh “nó tiếp tục retry”.

### 12.7. Idempotency là điều kiện cho retry writes

Lệnh:

```text
Redis INCR orderCount
Cassandra counter += 1
Neo4j CREATE new relationship with random ID
MongoDB INSERT with new random _id on each retry
```

có thể tạo nhiều effects nếu ACK lost. Test cần sử dụng stable operation ID, deterministic key/unique receipt, conditional write hoặc idempotent state replacement. **Một mock lưu calls=1 không chứng minh end-to-end exactly-once**.

### 12.8. Shutdown và cancellation

Khi container/app bị dừng giữa event processing:

- Subscription/cursor có được đóng và checkpoint hay không?
- Event đã apply nhưng chưa ack có được replay?
- Kafka/Redis Streams pending có recover?
- MongoDB ClientSession/Neo4j Session có leak?
- Reactive `usingWhen` cleanup xảy ra thế nào khi cancel/error?

Mock Publisher có thể dùng `StepVerifier` để kiểm tra cancellation logic, nhưng test real driver vẫn cần nếu muốn chứng minh resource lifecycle và server-side cursor cleanup.

## 13. Testing thời gian, TTL và eventual consistency không được dựa vào sleep

### 13.1. Deterministic domain clock

Một business rule:

```java
boolean isExpired(Instant expiresAt, Clock clock) {
    return !clock.instant().isBefore(expiresAt);
}
```

có thể kiểm tra bằng `Clock.fixed` hoặc `Clock.offset`, không cần Redis. Đây là **điều tốt**: domain rule độc lập với database, unit test deterministic. Nhưng nó không thay test TTL ở Redis/Cassandra/MongoDB.

### 13.2. Server clock và background maintenance

| Cơ chế | Giới hạn giả lập |
|---|---|
| Redis TTL | Key expiration/lazy-active cleanup khác fake Clock |
| Redis keyspace notifications | Không durable và không bắt buộc đúng deadline |
| MongoDB TTL indexes | TTL monitor chạy theo chu kỳ, deletion eventual |
| Cassandra TTL/tombstones | Expired cells, read semantics, compaction khác scheduler Java |
| Neo4j CDC log retention | Transaction log lifecycle, không phải business timer |
| Broker retention | Offset/history expiry phụ thuộc broker config/load |

Test giả “chạy scheduler đúng T” không chứng minh server DB đã xóa key/record **ngay tại T**.

### 13.3. Bounded eventual assertion

Thay vì:

```java
Thread.sleep(5000);
assertTrue(redis.get(key) == null);
```

có thể dùng công cụ polling như Awaitility (thư viện test được cấu hình):

```java
import static org.awaitility.Awaitility.await;
import java.time.Duration;

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .until(() -> redis.sync().get(key) == null);
```

Ở đây `redis` là connection do fixture quản lý. **Khoảng chờ là test budget**, không phải Redis SLA mặc định. Eventual assertion phải có timeout, diagnostics, và predicate không tạo side effect. Tránh lặp poll quá dày làm quá tải DB hoặc thay đổi timing của hệ đang kiểm thử.

### 13.4. “Eventually true” cũng có thể là assertion yếu

Giả sử projection Neo4j có relationship đúng trong một khoảnh khắc nhưng sau đó event cũ ghi đè state. Test `until(() -> edgeExists())` có thể pass dù data correctness sau đó sai. Cần:

- Chờ đến watermark/source revision cần thiết.
- Assert revision cuối và tombstone/invariant.
- Đối chiếu trạng thái ổn định sau khi các events được apply.
- Bơm out-of-order/duplicate events để chứng minh không resurrect.

Không chỉ chờ “có record” mà bỏ qua “record đúng phiên bản và có giữ đúng qua replay không”.

### 13.5. Không lấy wall-clock để kết luận ordering

Một integration test tạo:

```text
T1 write A
T2 write B
Assert A luôn có timestamp nhỏ hơn B
```

có thể fail hoặc pass sai nếu client/server clocks khác, timestamp precision thấp hoặc writes concurrent. Sử dụng **business revision/sequence** và source-provided commit position/offset theo contract khi cần ordering. Với Cassandra timestamps, MongoDB change tokens hoặc Redis Stream IDs, phải hiểu scope và semantics riêng.

### 13.6. Dùng virtual time đúng mục đích

Reactor `StepVerifier.withVirtualTime` hữu ích cho operators như delay/retry/backoff trong **Java scheduler-controlled logic**, ví dụ kiểm tra retry policy không ngủ thật.

```java
StepVerifier.withVirtualTime(() ->
    Mono.error(new TransientFailure())
        .retryWhen(
            Retry.fixedDelay(2, Duration.ofSeconds(5))))
    .thenAwait(Duration.ofSeconds(10))
    .expectError(TransientFailure.class)
    .verify();
```

Các imports/types là ví dụ cần khai báo trong test fixture; test trên đây giả định publisher cold và operator dùng scheduler mà virtual time có thể điều khiển. Nếu driver thực đang dùng **server-side timeouts hoặc network clocks**, virtual time Java không thể ép MongoDB/Redis/Cassandra/Neo4j hoạt động nhanh 10 giây chỉ bằng `thenAwait`.

### 13.7. Timeouts có nhiều tầng

```text
HTTP request deadline
  -> service timeout
     -> driver server selection/pool/acquire timeout
        -> network socket timeout
           -> database query/transaction timeout
```

Một fake `Mono.delay` có thể test HTTP fallback timeout nhưng không chứng minh driver pool waits hoặc server failover behavior. Khi test lỗi timeout, ghi **điểm chèn trễ**, deadline nào thắng, exception class cuối và write outcome certainty.

## 14. Test data: schema, phân bố và quyền riêng tư

### 14.1. Data fixture không được quá sạch

Production NoSQL thường chứa:

- Optional/missing fields, null vs absent.
- Nhiều schema versions do rolling deployments.
- Unicode, emojis, dấu nháy, ký tự đặc biệt.
- Dữ liệu lớn, nested documents/maps/lists.
- Rows với TTL/tombstones và historical events.
- High-cardinality tenant IDs, hot accounts và skew.
- Dangling graph relationships/late events nếu eventual projection.
- Inconsistent/stale caches sau failover.

Test chỉ tạo một JSON document đầy đủ và đồng nhất không chứng minh consumer xử lý dữ liệu nhiều phiên bản.

### 14.2. Dataset “nhỏ nhưng sắc”

Một fixture chất lượng nên có những trường hợp cạnh:

| Store | Edge cases |
|---|---|
| MongoDB | Field absent vs null, BSON Decimal128, ObjectId/String ID, array/nested query, duplicate unique key |
| Redis | Nil, expired, wrong type, high-cardinality keys, same tenant/id encoded differently |
| Cassandra | Wide partitions, TTL, tombstones, LWT conflicts, different clustering order, empty page |
| Neo4j | Orphan nodes, zero relationship, duplicate business key attempts, supernode, cycles |

Để test performance, ngoài dataset sắc cần có **statistical representative distribution**, tránh chỉ một vài records được tạo bằng unit fixtures.

### 14.3. Ẩn danh không chỉ là thay tên người dùng

Nếu dùng snapshot production cho staging/performance:

- Cần phê duyệt về privacy/data governance.
- Xóa/giả danh PII, secrets, token, địa chỉ, payment data.
- Bảo toàn các thuộc tính **phân bố** quan trọng: cardinality, skew, kích thước, null ratios.
- Không để hash reversible hoặc join keys kết hợp làm tái nhận diện.
- Xác định retention, quyền truy cập, backup của test data.

Một dữ liệu được “anonymize” bằng cách thay tên thành `User1` nhưng giữ email/phone/address vẫn **không an toàn**.

### 14.4. Test data generation có seed và schema version

```text
dataset_id: orders-skewed-v3
random_seed: 424242
schema_versions: v1,v2,v3
tenants: 1,000
hot_tenant_percent: 2
null_status_ratio: configurable
deleted_events_ratio: configurable
payload_size_distribution: documented
```

Đây là manifest minh họa. Cùng seed giúp tái tạo lỗi, nhưng trong distributed tests **network scheduling/leader election không nhất thiết deterministic**; cần log run ID, image/config versions và fault timings.

### 14.5. Migrations trên dữ liệu cũ

Không chỉ test “fresh install”:

1. Khởi tạo schema version trước.
2. Nạp dataset cũ có optional/missing fields.
3. Chạy migration/index builds/backfill.
4. Cho cả old và new application versions hoạt động khi rollout (nếu deployment dùng rolling upgrade).
5. Thực hiện writes trong migration.
6. Kiểm tra compatibility/readback/rollback behavior.
7. Đo lock/CPU/disk/latency của migration.

Mock repository thường không bộc lộ lỗi của index creation, collection validator, Cassandra schema agreement, Neo4j constraints hoặc Redis serializer key migrations.

### 14.6. Cleanup phải an toàn

Trong test container tạm, có thể xóa schema/database test. Nhưng trong staging dùng chung hoặc cloud environment, đừng gọi `FLUSHALL`, `DROP KEYSPACE` hay `DROP DATABASE` nếu không chắc identity/scope. Dùng namespace/test-run ID riêng, credentials tối thiểu và kiểm tra điểm đích trước cleanup; cleanup cần idempotent và có audit nếu xóa dữ liệu.

### 14.7. Không đồng nhất dataset consistency với cluster consistency

Một snapshot dữ liệu đã được chụp trong trạng thái nhất quán không chứng minh reads luôn consistent khi replicas có lag hoặc writes concurrent. Dataset properties và runtime consistency là hai dimensions khác nhau; cần test cả hai khi use case yêu cầu.

## 15. Security parity: local test không được làm mất kiểm chứng xác thực/phân quyền

### 15.1. Một local container không có auth thường là một môi trường khác

Rất nhiều bài test dùng:

```text
mongodb://localhost:27017
redis://localhost:6379
cassandra without authentication
bolt://localhost:7687 with test password
```

trong khi production có:

- TLS/mTLS, CA và hostname verification.
- MongoDB users/roles, SCRAM/x.509 hoặc managed identity.
- Redis ACL/key-pattern restrictions, user/password, TLS và managed policy.
- Cassandra auth/role permissions và encryption.
- Neo4j database/graph privileges, managed cloud network routing.
- Secrets rotation, network policies, firewall/private endpoints.

Một unit fake hoặc container mở hoàn toàn **không chứng minh** application đang dùng đúng quyền hoặc sẽ kết nối được production.

### 15.2. Tách test hành vi và test security configuration

| Bài test | Môi trường cần |
|---|---|
| Service không đọc Order ngoài tenant | Unit + repository/HTTP integration |
| MongoDB user read-only không update được | Real MongoDB với role tương ứng |
| Redis ACL không cho FLUSH/CONFIG | Redis thật có ACL config |
| Cassandra role không có quyền DDL | Cassandra thật với auth enabled |
| Neo4j không gọi được admin procedures | Neo4j đúng edition/roles |
| Kết nối từ service qua TLS xác thực CA | Environment có certificates/hostname tương ứng |
| Secret rotation khi app đang hoạt động | Staging/controlled environment |
| Network policy private endpoint | Deployment-like infrastructure |

Một mock authorization service có thể kiểm tra `403` branch, nhưng không chứng minh DB credential bị hạn chế đúng.

### 15.3. Không chuyển production secrets vào unit tests

Sử dụng test credentials ngắn hạn và môi trường được cấp riêng. Không hard-code production URI hoặc password trong:

- Repository source.
- Java test annotations.
- CI logs.
- Docker image layers.
- Snapshot fixtures hoặc generated reports.

Một example password như `test-only-password` trong tài liệu minh họa chỉ được dùng ở test environment cô lập. Production credential rotation phải có runbook/observability riêng, không kiểm tra bằng cách vô tình dùng mật khẩu thật trong CI.

### 15.4. Cần test negative permissions

Đừng chỉ assert app credential **đọc được**. Còn cần assert:

```text
Reader cannot DROP collections/keyspaces.
Reader cannot write unauthorized tables/graphs.
Redis app role cannot FLUSHALL or CONFIG.
CDC reader cannot modify unrelated business data.
Tenant scoped API cannot fetch other tenant data.
```

Đây là security contract thực thi ở cả application và datastore. Với multi-tenant shared collections, DB role có thể không tách được từng tenant; cần query-level tenant guards, tests cross-tenant và output redaction.

### 15.5. Một test DB context có thể bypass security layer

Nếu Spring integration test gọi repository trực tiếp mà không qua HTTP auth filter, nó không thể xác nhận controller lấy tenantId từ principal thay vì request body. Kết hợp:

1. Repository tests cho typed queries và serialization.
2. HTTP/controller security tests cho claims/permissions.
3. End-to-end tests trên configured test service accounts.
4. Authorization regression khi read model/cache stale.

Không cho test “chỉ giả auth luôn true” được quảng bá là đã kiểm chứng tenant isolation.

### 15.6. Audit và test artifacts cũng có thể rò dữ liệu

Trong một incident, tests/logs có thể in:

```text
MongoDB fullDocument with personal data
Redis key containing user email
Cassandra row with token
Neo4j property map with address
Connection URI with password
```

Kiểm tra log redaction, CI artifact retention, permissions và trace sampling. Khi đưa production-like data vào staging, thiết lập data governance giống một môi trường chứa dữ liệu nhạy cảm thực, không coi “chỉ để test” là ngoại lệ.

## 16. Performance testing: môi trường nhỏ thường trả lời câu hỏi sai

### 16.1. Latency nhỏ trên một container không phải production SLO

Trong local:

```text
Java application -> 127.0.0.1 -> Redis/MongoDB container
RTT rất thấp do gần nhau
CPU, disk, network có thể dùng chung host
```

Production có thể:

```text
Java pods -> service mesh / NAT / TLS
          -> AZ/VPC hop
          -> sharded/replicated managed datastore
          -> storage/network queues
```

Do đó latency, retry pressure, GC, pool wait, timeout risk khác. Không lấy `GET p99=2ms` local làm cam kết p99 trong production.

### 16.2. Benchmark phải đo đúng đơn vị

| Chỉ số | Đơn vị | Bẫy |
|---|---|---|
| Throughput | logical ops/s và driver attempts/s | Retry làm số attempts lớn hơn requests |
| Latency | p50/p95/p99 theo loại operation | Không trộn point read với graph traversal |
| Error rates | technical terminal vs attempt failures | Không trộn business rejection |
| Queue/pool | active, pending, connection acquisition time | DB có thể nhàn nhưng client pool cạn |
| Resource | CPU, RSS/heap, disk IO, network | Container host tranh chấp CPU |
| Data | cardinality, partition size, graph degree | Dataset nhỏ không bộc lộ scan/hotspot |
| Consistency | chosen read/write CL/concern | Hạ consistency làm benchmark xanh hơn nhưng semantics khác |

### 16.3. Workload shape quan trọng hơn số lượng requests thuần

Hai workloads có cùng 10.000 requests/s nhưng khác:

```text
Workload A:
  95% Redis GET hot keys
   5% MongoDB indexed findOne

Workload B:
  40% MongoDB aggregation
  30% Cassandra wide partition range
  20% Neo4j multi-hop traversal
  10% Redis Stream consumer work
```

Không có lý do để kỳ vọng throughput/latency tương đương. Test data distribution, read/write mix, transaction duration, payload size, cache warmness, TTL/eviction, query concurrency phải đại diện cho workload.

### 16.4. Redis hit ratio có thể che load nguồn

Một fake cache luôn hit 100% khiến app không chạy MongoDB path. Ở production, khi Redis failover hoặc cache cold, phần lớn reads chuyển sang MongoDB. Cần benchmark:

- Warm cache, cold cache.
- 50%/10% hit-rate scenarios.
- Redis unavailable + fallback.
- Thundering herd và cache stampede.
- Source admission control/rate limiting.

Đừng load test chỉ hot cache rồi kết luận toàn hệ chịu được QPS.

### 16.5. Cassandra hot partition và coordinator distribution

Test uniform keys có thể cho nhiều coordinators chia tải đều, trong khi production một partition nhận quá nhiều writes/reads. Cần mô hình:

- Partition size distribution (long-tail).
- Small vs wide partitions.
- TTL/delete/tombstone ratio.
- LWT contention.
- Consistency level theo operation.
- Multi-DC latency và degraded replica scenarios.

Không tạo cluster giả “3 replicas” trong Map rồi kết luận query p99 đã đại diện Paxos/LWT behavior.

### 16.6. MongoDB query planner/index selectivity

Một query thiếu index có thể chạy nhanh trên 1.000 documents. Test nên:

- Có index và data skew representative.
- Kiểm tra `explain`, keys/docs examined và actual latency.
- Đo compound index/collation/sort.
- Test deletes/updates tạo fragmentation.
- Đo long-running cursor/aggregation memory.
- Xem read/write concern latency cost.

Đừng dùng assertion `result.size()==10` thay cho query performance evidence.

### 16.7. Neo4j graph supernode và path explosion

Một graph ngẫu nhiên đồng đều che trường hợp hot user có hàng triệu edges. Performance test cần:

- Degree distribution representative.
- Traversal depth và relationship type filters.
- Hạn mức result count/timeouts.
- Query plan/PROFILE.
- Transaction contention khi cập nhật cùng nodes.
- Cluster routing/read replica behavior nếu có.

Không khẳng định “graph query luôn 15ms” chỉ từ graph toy.

### 16.8. Sizing và throttling

Một Testcontainers CI runner 8GB RAM có thể làm Cassandra startup chậm, nhưng không mô phỏng chính xác managed Cassandra tier 64GB. Ngược lại, local dev SSD quá nhanh có thể che disk IO throttling. Khi benchmark cần ghi rõ:

```text
CPU limit, memory limit, storage type/IOPS,
network latency/bandwidth, node count,
replication factor, index count, dataset size,
JVM heap/GC, connection pool, test generator location.
```

Kết quả benchmark **không có environment manifest** rất khó tái lập và ít đáng tin.

### 16.9. Load test không nên gây hại production

Không tiến hành destructive load/failover tests trên production khi chưa có approvals, isolation, rollback và blast-radius controls. Sử dụng staging hoặc controlled canary. Shadow traffic cần loại bỏ writes hoặc cách ly side effects, không phát payment/order/email thật chỉ để benchmark.

## 17. Cross-store eventual consistency: fake đồng bộ lập tức có thể gây ảo tưởng

### 17.1. Test đơn luồng dễ che dual-write failure

Phản mẫu:

```java
orderRepository.save(order);
cache.put(order.id(), order.summary());
graph.addRelationship(order.customerId(), order.id());
assertEquals("CREATED", cache.get(order.id()).status());
```

Test này cho thấy một **happy-path sequential flow**, không chứng minh gì khi process crash giữa MongoDB commit và Redis/Neo4j writes, hoặc khi broker unavailable.

### 17.2. Outbox integration flow

```mermaid
flowchart LR
    A[MongoDB transaction] --> B[(Order + Outbox)]
    B --> C[Outbox relay / Change Stream]
    C --> D[Broker / Redis Stream]
    D --> E[Java consumers]
    E --> F[(Redis cache)]
    E --> G[(Neo4j graph)]
    E --> H[(Cassandra audit)]
    E --> I[Checkpoint / receipts]
```

Test cần kiểm tra:

1. Order + Outbox commit cùng transaction nguồn, rollback cùng nhau.
2. Relay có thể bị dừng/restart trước/sau broker ACK.
3. Consumers có thể nhận duplicate/out-of-order events.
4. Sink apply idempotent theo eventId/revision.
5. Checkpoint chỉ tiến sau apply hoặc durable alternate recovery.
6. Khi history hết retention, hệ không silently watch from now.
7. Source-to-sink lag và repair được đo.

Một fake in-memory pub/sub thường giao event synchronously và không có disconnection/retention; nó **rất dễ làm toàn bộ pipeline trông atomic giả**.

### 17.3. Failure matrix

| Điểm lỗi | Expected outcome |
|---|---|
| Before source commit | Không có committed Order/event |
| After source commit before relay | Outbox còn để relay sau restart |
| After broker ACK before outbox marked sent | Có thể publish duplicate, sink dedup |
| After sink commit before XACK/offset | Redelivery hợp lệ, effect không nhân đôi |
| CDC token expired/stream trimmed | Continuity gap và rebuild/reconcile |
| Snapshot vs late Delete | Tombstone/revision không cho resurrect |
| Neo4j projection unavailable | Source success vẫn giữ; lag/DLQ metrics tăng |
| Redis cache unavailable | Fallback/degraded path theo contract |
| Cassandra audit temporarily down | Retry/queue không mất event |
| Shutdown mid-batch | Items đã apply vs pending được phân biệt rõ |

### 17.4. Đọc thành công không có nghĩa projection đã cập nhật

Giả sử MongoDB authoritative Order ở revision 21 nhưng Neo4j đang revision 19. Query Neo4j trả node vẫn có thể là `SUCCESS` ở tầng driver, nhưng business condition **stale projection**. Cần assert **revision hoặc watermark**, không chỉ HTTP 200, và tách technical availability khỏi data correctness.

### 17.5. Snapshot + catch-up test

Khi tạo search/graph projection mới:

```text
T0 start CDC capture
T1 start snapshot scan
T2 source update/delete
T3 apply CDC changes
T4 snapshot writer finishes a stale row
T5 catch up and verify target source revision/tombstone
```

Test nên chủ động tạo race T3/T4, kiểm tra version guard/tombstone. Một fake snapshot đọc toàn bộ Map tại một thời điểm không mô phỏng production scan nhiều giờ.

### 17.6. Không dùng “eventually” để che missing event

Nếu sau timeout projection chưa đạt revision cần, test phải báo failure có:

- Source revision và timestamp.
- Last applied revision/checkpoint.
- Pending/DLQ count.
- Sink error classes.
- Retention horizon.
- Fault condition đang bật.

Không viết `await().forever()` hoặc tự tăng chờ lên hàng phút sau mỗi flaky failure mà không điều tra.

### 17.7. Saga/external services khác outbox local transaction

Nếu workflow còn gọi payment provider/external APIs, một fake HTTP server có thể trả success/decline/timeout đã định và kiểm tra state machine. Nhưng cần contract tests với sandbox của provider và fault tests cho idempotency/unknown charge outcome; không giả định mock `charge() returns 200` chứng minh không thu tiền hai lần khi request bị retry.

## 18. Environment parity: xác định sai khác trước khi diễn giải kết quả

### 18.1. Lập manifest thay vì nói “staging gần production”

Một manifest tối thiểu cho từng kho:

```yaml
environment: preprod
application:
  java: "17"
  driver_bom: "version pinned in build"
  deployment_mode: "kubernetes"
mongo:
  server_version: "pinned"
  topology: "replica-set-or-sharded-as-tested"
  read_write_concern: "explicit policy"
redis:
  server_version: "pinned"
  mode: "standalone-or-cluster"
  persistence: "AOF/RDB configuration"
cassandra:
  server_version: "pinned"
  nodes_and_datacenters: "as tested"
  replication_and_cl: "explicit per operation"
neo4j:
  server_version_and_edition: "pinned"
  mode: "single-or-cluster"
  routing_and_features: "explicit"
security:
  tls_and_roles: "explicitly reviewed"
workload:
  dataset_id: "orders-skewed-v3"
  concurrency_and_rate: "documented"
```

Đây là **mẫu manifest**, không phải cấu hình khai báo của một sản phẩm. Giá trị placeholder phải được thay bằng dữ liệu thật khi ghi test evidence; không dùng chữ “as tested” để báo PASS khi chưa ghi topology/version/config cụ thể.

### 18.2. So sánh parity trên những feature có rủi ro

| Feature | Local/CI | Staging | Production | Yêu cầu |
|---|---|---|---|---|
| MongoDB multi-document transactions | One-node RS test | Same concern/topology | Replica/sharded | Verify rollback + unknown commit |
| MongoDB Change Streams | Basic change events | Resume/failover/retention | Oplog production | Test continuity |
| Redis SET NX/TTL | Single node | Cluster/ACL | Cluster | Test atomicity/expiry and slots |
| Redis Stream consumer groups | Group + PEL | Multi-worker failover | Multiple consumers | Test replay/ack |
| Cassandra LWT | Basic one-node semantics | Multi-replica RF/CL | Multi-DC | Test contention/availability |
| Cassandra CDC | May be disabled | Connector + broker | Full pipeline | Test disk/lag/resume |
| Neo4j MERGE | Single instance | Constraints+routing | Graph cluster | Test concurrency/read-your-writes |
| Neo4j CDC | Possibly unavailable | Correct edition | Feature-enabled | Test API/retention |
| TLS/ACL | May be off | Production-like | Required | Negative permission tests |
| Data scale | Small fixture | Skewed representative | Real | Load/plan extrapolation with caveats |

Nếu một feature trong production không được staging tái tạo, đừng đánh dấu “tested”. Ghi **coverage gap**, owner, risk acceptance và planned mitigation.

### 18.3. Configuration drift gây lỗi âm thầm

Một số drift thường gặp:

- Test có index nhưng production chưa migrate.
- Java driver connection pool local lớn hơn production limits.
- Staging Redis không bật eviction nhưng production bật `allkeys-lru`.
- Cassandra keyspace RF=1 ở test, RF=3 ở production.
- Neo4j local dùng `bolt://` single node, production dùng `neo4j://` routing.
- MongoDB read preference khác.
- CDC log retention ở staging lớn hơn production vì write rate thấp.
- Development credentials là admin, production app role thiếu permission cần thiết.

Nên kiểm tra drift tự động theo các settings có thể thu thập an toàn, đồng thời có manual review cho managed service limitations.

### 18.4. Môi trường được tái tạo cũng có thể lệch do thời điểm

Test pass khi database đang khỏe không chứng minh behavior lúc:

- Cluster đang rolling upgrade.
- Replica đang compaction/repair.
- Cache vừa cold restart.
- Index build/migration chưa hoàn thành.
- Network jitter và application autoscaling.
- Secrets/credentials đang rotate.
- CDC backlog đã gần vượt retention.

Cần đưa **lifecycle scenarios** vào release tests, không chỉ “service started and SELECT 1”.

### 18.5. Managed API version parity

Với các dịch vụ quản lý hoặc database API compatible, backend có thể không thực hiện mọi tính năng của open-source engine tương ứng. Ví dụ một Cassandra-compatible API có thể hỗ trợ CQL subset, một Redis-compatible service có giới hạn commands/scripts, hoặc graph managed edition có feature flags khác. **Tên giao thức tương thích không đồng nghĩa mọi semantic/operational guarantee giống nhau.**

Kiểm tra supported commands, auth, routing, consistency và throttling trên chính provider/tier được dùng; không áp kết quả Testcontainers self-hosted một cách máy móc.

## 19. CI/CD và release gates: biến phạm vi kiểm thử thành bằng chứng minh bạch

### 19.1. Một cấu trúc pipeline phù hợp

```mermaid
flowchart TD
    A[Commit / Pull request] --> B[Unit + contract fake tests]
    B --> C[Real DB Testcontainers integration]
    C --> D[Security/schema/migration tests]
    D --> E[Scheduled topology + fault suite]
    E --> F[Staging load and E2E]
    F --> G[Go/no-go risk review]
    G --> H[Canary rollout]
    H --> I[Production SLO/data correctness monitoring]
    I --> J[Promote / rollback]
```

Không phải mọi PR phải chạy full multi-region cluster test, nhưng những thay đổi vào transaction, retry, persistence, schema, driver hoặc topology cần kích hoạt suites tương ứng. Bộ release gate phải nêu rõ suite nào bắt buộc vs scheduled, và hậu quả khi nó không chạy.

### 19.2. Phân tầng thời gian kiểm thử

| Tầng | Kích hoạt | Nội dung |
|---|---|---|
| Fast checks | Mỗi commit/PR | Domain invariants, mapping logic, validators |
| DB integration | PR của persistence modules | Real server CRUD/query/schema/transaction |
| Contract compatibility | Version/driver/schema changes | Old/new schema, codec/driver matrix |
| Failure suites | Nightly/on change | Network faults, retries, restart, pending recovery |
| Topology suites | Pre-release/infra change | Multi-node, replica loss, routing, CL |
| Performance suite | Release/staging | Data skew, load, p95/p99, resource |
| Canary verification | Production rollout | Dependency health, SLO and correctness |

Đây là ví dụ. Với hệ cần tính đúng nghiêm ngặt (payment/audit/security), một số fault/transaction suites có thể là PR gate; với hệ nhỏ, coverage được đặt dựa vào risk acceptance minh bạch.

### 19.3. Không silently skip critical integration suite

Một CI runner thiếu container runtime có thể làm Testcontainers tests “skipped” nếu có custom assumptions; pipeline vẫn xanh. Nếu các tests là release gate:

```text
Required suite unavailable -> BLOCKED/INFRA_FAILURE,
not PASS with zero tests executed.
```

Nên thu test count, skipped reasons, server image versions và report artifact. Một suite chạy zero tests không phải bằng chứng ứng dụng đã thông qua.

### 19.4. Test reliability không phải retry toàn bộ suite tới khi xanh

Nếu một test fail ngẫu nhiên, chạy lại ba lần rồi chỉ nhìn lượt thành công có thể che race thật. Nên:

1. Ghi failure rate và pattern theo seed/run ID.
2. Thu logs, traces, topology state và fault timing.
3. Phân biệt environmental flakiness và nondeterministic product bug.
4. Quarantine nếu cần, nhưng phải có owner, deadline và coverage compensation.
5. Không dùng infinite retries hoặc bỏ assertions quan trọng.

Một race condition giữa MongoDB save và Redis invalidation có thể xuất hiện 1/100 lần; **flaky test là tín hiệu cần điều tra**, không đơn giản là “CI không ổn định”.

### 19.5. Version compatibility matrix

Ứng dụng có thể cần tương thích:

```text
MongoDB server V_current / V_previous
Redis server supported versions
Cassandra driver + server supported combinations
Neo4j server + Java driver/edition matrix
Spring Boot and Spring Data BOM
Java runtime version
```

Không cần cross-product tất cả tổ hợp nếu số lượng quá lớn; chọn **risk-based supported matrix** và pin. Khi upgrade driver, chạy migration/schema contract tests trước; không suy rằng minor upgrade không đổi codec/error behavior.

### 19.6. Schema migration là một release gate riêng

Thay đổi:

- MongoDB unique/TTL/partial index hoặc validator.
- Redis serialization/key namespace.
- Cassandra keyspace/table/index/UDT.
- Neo4j uniqueness constraint, labels, relationship schema.

có thể qua tất cả unit tests nhưng fail khi production data cũ. Test:

1. Version cũ đang lưu dữ liệu.
2. Migration apply trên snapshot/test data đại diện.
3. Old+new service trong thời gian rolling deployment.
4. Backfill/reindex và error recovery.
5. Rollback/forward-only migration strategy.

Không dùng `drop-and-recreate` test schema như bằng chứng zero-downtime upgrade.

### 19.7. Canary không thay rollback

Canary dùng ít traffic và theo dõi:

- Logical technical failures vs driver attempt failures.
- Retry/timeout/pool saturation.
- Business conflicts, duplicate receipts.
- Projection lag/DLQ/outbox pending.
- Version conflicts, stale reads và data drift.
- p95/p99 latency, resource saturation.

Nếu signal vượt guardrail, cần rollback/cut traffic **và đánh giá dữ liệu đã ghi**. Rollback code không tự rollback mọi MongoDB/Cassandra/Neo4j writes hoặc Redis cache changes đã commit.

### 19.8. Production smoke tests phải an toàn

Canary/production probes có thể:

- Đọc một known test tenant/resource.
- Ghi vào namespace cô lập với TTL/cleanup có kiểm soát nếu được phép.
- Verify permissions/driver connectivity.
- Kiểm tra outbox lag và read model watermark.

Không dùng destructive commands (FLUSHALL, DROP KEYSPACE, DROP DATABASE) hoặc tạo payment/email thật. Cần kiểm soát tenant/scope và đánh giá blast radius trước khi bật probes.

## 20. Đánh giá kết quả test: xác định loại lỗi thay vì đổ hết cho database

### 20.1. Bốn lớp thất bại chính

| Loại | Ví dụ | Hướng xử lý |
|---|---|---|
| **Product bug** | Sai BSON mapping, bỏ tenant guard, không idempotent | Sửa code/contract |
| **Fake/model gap** | Mock cho success nơi real DB reject duplicate | Sửa fake hoặc đổi mức test |
| **Test infrastructure fault** | Docker daemon unavailable, disk full runner, cổng không mở | Sửa CI env/readiness |
| **Deployment/environment mismatch** | Production Redis Cluster, CI standalone; TLS/roles khác | Thu hẹp drift/tăng topology coverage |

Thực tế có thể kết hợp: CI runner quá tải làm timeout thật nhưng ứng dụng retry policy lại thiếu deadline; một test infra issue có thể làm lộ product bug. Không phân loại chỉ dựa vào message chứa chữ `timeout`.

### 20.2. Nếu fake pass còn real DB fail

Checklist:

1. Query/command semantics nào fake bỏ qua?
2. Codec/serialization có đúng types không?
3. Server version/feature có hỗ trợ không?
4. Schema/index/constraints có giống không?
5. Transaction scope/consistency khác không?
6. Validation/auth/tenant context bị mock away không?
7. Network/deadline/pool có xuất hiện không?
8. Failure là deterministic hay phụ thuộc concurrency?

Không mặc định “real DB khó tính quá nên bỏ test”. Kết quả real engine có giá trị nếu test setup hợp lệ và đúng contract.

### 20.3. Nếu real single-node pass còn staging fail

Điều tra:

- Replica set/cluster topology và routing.
- Authentication/TLS/ACL/roles.
- Load/data skew/connection pool.
- Version/FCV/feature flags.
- CDC/log retention/connector.
- Read/write consistency options.
- Deployment env vars/secrets/network policies.
- Migration/index state.

Chỉ đổi timeout để pass có thể che root cause; cần thu config parity manifest và server-side evidence.

### 20.4. Nếu staging pass còn production fail

Những sai khác phổ biến:

- Traffic peak/tenant skew chưa được mô phỏng.
- Dataset nhiều năm và index selectivity khác.
- Real network latency, cross-AZ failures.
- Managed service quotas/rate limits.
- Secrets rotation/rolling upgrade.
- Hot partitions/supernodes.
- Oplog/CDС retention co lại lúc write rate cao.

Staging parity phải được cập nhật, test mới được thêm và rollback có thể cần data reconciliation.

### 20.5. Tránh thay đổi kỳ vọng cho khớp hành vi sai

Khi test fail vì Redis Pub/Sub mất event lúc subscriber offline, không sửa assertion thành “thông điệp nào cũng có thể mất” nếu business requirement **không được mất OrderPaid**. Lỗi nằm ở lựa chọn mechanism: cần outbox/durable stream/broker. Test không chỉ là khớp code hiện tại; nó phải bảo vệ **hợp đồng nghiệp vụ được chấp thuận**.

### 20.6. Error taxonomy giúp triage nhanh

Một report hữu ích:

```json
{
  "suite": "redis-stream-recovery",
  "environment": "staging-cluster",
  "testCase": "reclaim-after-consumer-crash",
  "expected": "one idempotent sink effect",
  "observed": "duplicate sink effect",
  "failureCategory": "PRODUCT_BUG",
  "serverVersion": "from manifest",
  "traceReference": "redacted",
  "reproductionSeed": 424242
}
```

Không log raw keys, payment IDs hoặc secrets. Một test fail report cần nêu test oracle và evidence, không chỉ stack trace từ driver.

## 21. Những giả định và phản mẫu dễ dẫn đến “false confidence”

### 21.1. Ngộ nhận về test doubles

| Giả định sai | Vì sao sai | Hướng đúng |
|---|---|---|
| “Mock đã pass thì MongoDB sẽ ghi được” | Mock không encode BSON/execute schema | Real DB integration test |
| “Fake Map có concurrency nên transaction đúng” | ConcurrentHashMap không có multi-document atomicity | Transaction/constraint tests trên engine thật |
| “Một local Redis container bằng Redis Cluster” | Không có hash slot routing/failover | Multi-node cluster test |
| “Cassandra one-node đủ test QUORUM” | RF=1 không có replica divergence | Multi-node RF/CL tests |
| “Neo4j community test đủ cho mọi enterprise feature” | Edition/version có khác biệt | Test correct edition/staging |
| “Embedded server luôn chính xác như production” | Build/config/topology khác | Verify engine, version và features |
| “Tất cả fake lỗi đều giống error driver” | Typed exceptions, error labels/metadata khác | Adapter integration/fault tests |
| “Testcontainers tự test security/TLS” | Image mặc định có thể không auth | Configured security tests |
| “Dùng `latest` đảm bảo cập nhật mới nhất” | Test behavior drift không kiểm soát | Pin images/BOM |
| “Test ở localhost chứng minh latency p99 production” | Network/topology/data khác | Representative load/staging |
| “Test một document là đủ cho query performance” | Không có selectivity/size/plan pressure | Representative dataset |
| “Docker container có thể thay mọi managed cloud API” | Quotas/control plane/feature flags khác | Staging/cloud compatibility |

### 21.2. Ngộ nhận về tính đúng dữ liệu

| Giả định sai | Rủi ro | Bằng chứng cần |
|---|---|---|
| “save() trả true nghĩa đã commit” | Transaction ngoài chưa commit/ACK lost | Readback + transaction boundary |
| “Timeout nghĩa write không áp dụng” | Duplicate write/payment khi retry | Unknown outcome/receipt tests |
| “CQL INSERT giống SQL INSERT unique” | Cassandra upsert semantics bị hiểu sai | Real CQL/LWT tests |
| “LWT false nghĩa Cassandra đang lỗi” | Business conflict báo technical outage | WasApplied test |
| “Redis GET nil nghĩa cache server lỗi” | Alert và fallback sai | Real Redis nil vs timeout |
| “Redis expired event đúng tại TTL deadline” | Flaky test, sai business timer | Eventual expiry semantics |
| “Neo4j MERGE luôn tạo một relationship mới” | Replay/no-op bị coi failure | Graph invariant test |
| “MongoDB update modified=0 nghĩa lỗi” | No-op hợp lệ bị retry | Match/modified contract tests |
| “XACK nghĩa effect xử lý đúng một lần” | Crash sau sink commit dẫn duplicate | Pending/reclaim + idempotency |
| “Graph/source/cache ghi tuần tự là atomic” | Dual-write failure | Outbox/saga end-to-end |
| “Snapshot xong là projection đúng” | Lost changes trong backfill | Capture→snapshot→catch-up |
| “Change Stream có lịch sử vĩnh viễn” | Token expiry/rebuild | Retention/continuity tests |
| “No exception nghĩa dữ liệu đúng” | Stale overwrite, missing edge | Reconciliation/revision tests |

### 21.3. Ngộ nhận về test framework và CI

| Giả định sai | Vì sao nguy hiểm | Thực hành tốt |
|---|---|---|
| “Một container mở port tức DB ready” | Startup race/flaky suite | Health/ready strategy |
| “Sleep 30s sẽ sửa mọi flaky test” | Không giải quyết race/state | Bounded polling và diagnostics |
| “Test skipped vẫn pass release gate” | Không có evidence | Fail-closed CI gate |
| “Retry test tới khi xanh” | Che nondeterministic product bug | Root cause/flaky tracking |
| “Reuse container không ảnh hưởng test isolation” | Data leak giữa tests | Per-test namespace/cleanup |
| “@SpringBootTest luôn dùng production beans” | Profiles/mocks/autoconfig có thể khác | Verify context/connection |
| “Reactive Publisher tạo rồi là write chạy” | Cold Publisher chưa subscribe | StepVerifier/subscribe đúng |
| “doOnNext là commit” | Transaction có thể fail sau emit | Observe terminal commit |
| “Một test chạy xanh trên máy dev đủ release” | CI topology/resources khác | Tiered pipeline |
| “Migrations tạo DB mới pass thì DB cũ cũng pass” | Schema/version legacy bị bỏ | Upgrade/mixed-schema tests |
| “Test data giả không cần privacy policy” | Snapshot/CI logs có thể chứa PII | Sanitization/ACL/retention |
| “Canary rollback code xóa mọi dữ liệu sai” | Writes đã commit còn tồn tại | Reconciliation/compensation |

### 21.4. Dấu hiệu test thiếu fidelity trong code review

Khi review PR persistence, tìm:

```text
Tests:
  when(repo.save(...)).thenReturn(...), nhưng không có real DB test.
  Thread.sleep(...) để chờ TTL/CDC.
  @MockBean thay thế repository trong "integration" suite.
  Mockito verify(times(1)) được dùng để tuyên bố exactly-once.
  Testcontainers image :latest.
  Localhost hard-coded port cho Redis/Mongo/Cassandra/Neo4j.
  Static container reuse mà không reset state.
  All-success fixtures, không có duplicate/missing/old schema.
  Fault test ném error trước write và tuyên bố unknown commit covered.
  Retry/timeout tests không có deadline.
  No negative ACL/TLS tests.
  No multi-node tests dù production cần QUORUM/cluster routing.
```

Đây là **review heuristics**, không phải bằng chứng mọi chỗ dùng mock hoặc sleep đều sai. Một mock đúng vị trí là thiết kế tốt; lỗi xuất hiện khi **kết luận vượt khỏi phạm vi mà mock kiểm chứng**.

### 21.5. Anti-pattern: test fixture quá quyền

Một test dùng MongoDB/Neo4j admin credentials để đọc/ghi bất kỳ dữ liệu nào có thể pass, nhưng production service user thiếu quyền phù hợp hoặc bị chặn bởi security policy. Dùng app-role test credentials cho các security/contract suites và assert permission failures đúng; admin chỉ dùng ở fixture setup/teardown cô lập.

### 21.6. Anti-pattern: sửa production để chạy được test giả

Một số code paths bị điều chỉnh để thỏa hạn chế fake, ví dụ tránh MongoDB transaction vì in-memory fake không hỗ trợ hoặc bỏ CQL LWT vì mocked session khó mô phỏng. **Đổi test strategy**, không hy sinh business consistency/invariant chỉ để suite xanh.

### 21.7. Anti-pattern: gọi database container là test end-to-end

Một test chỉ có Java + MongoDBContainer kiểm tra repository integration; không có Redis/Cassandra/Neo4j/relay/HTTP/auth. Đừng ghi “Full E2E PASS”. Đặt tên/report scope chính xác để prime/release engineer biết còn những risk gaps nào.

## 22. Bài tập thực hành theo từng cấp fidelity

### Bài tập 1 — Phân loại test doubles

Với bốn tình huống:

```text
A: Mockito repository trả Order giả.
B: Map-based FakeRedisCache tự mô phỏng TTL.
C: Redis 7.2 chạy bằng Testcontainers.
D: Redis Cluster 6 nodes trong staging.
```

1. Phân loại mock, fake, real single node, cluster.
2. Liệt kê điều mỗi tầng có thể chứng minh.
3. Chỉ ra giả định nào sẽ sai khi chuyển từ B sang D.
4. Đề xuất thêm case kiểm thử SET NX/TTL/Cluster/ACL.
5. Nêu khi nào A/B vẫn là lựa chọn tốt cho feedback nhanh.
6. Thiết kế một bảng test evidence scope cho release review.

### Bài tập 2 — Repository contract chạy trên fake và MongoDB thật

Một interface:

```java
interface OrderRepository {
    Optional<Order> find(String tenant, String id);
    SaveResult insertIfAbsent(Order order);
    boolean updateIfRevision(Order order, long expected);
}
```

1. Viết fake Map adapter có `putIfAbsent` và compare-and-update atomic trong scope fake.
2. Viết MongoDB adapter dùng unique index và conditional update.
3. Chạy shared contract suite: not-found, insert-if-absent, version conflict, idempotent replay.
4. Tạo hai concurrent writers cùng business key, assert chỉ một logical record.
5. Thử MongoDB network timeout sau write; fake không cover phần nào?
6. Bảo vệ tenant isolation ở cả hai adapters.
7. Ghi rõ contract nào MongoDB thật không thể đại diện cho sharded failover.

### Bài tập 3 — MongoDB transaction và change stream

1. Khởi chạy MongoDB replica set có hỗ trợ transaction bằng container.
2. Ghi Order + Outbox trong cùng session/transaction.
3. Inject exception trước commit; assert cả hai bị rollback.
4. Commit thành công; xác minh cả hai đã được ghi.
5. Watch outbox Change Stream, kiểm tra resume token là metadata opaque.
6. Restart subscriber từ token trong history.
7. Giả lập oplog/history expiry; thiết kế rebuild.
8. Nêu lý do single-node replica set test chưa chứng minh primary election failover.

### Bài tập 4 — MongoDB index và BSON

1. Định nghĩa Money value object dùng Decimal128 hoặc minor units.
2. Viết Spring Data/MongoDB codec/converter.
3. Test BSON raw representation và round-trip chính xác.
4. Tạo compound unique index theo tenant + business ID.
5. Gửi hai concurrent inserts cùng ID, assert unique constraint.
6. Test null vs absent, partial index/collation nếu use case cần.
7. Dùng explain với dataset đủ lớn để đánh giá index.
8. So kết quả với fake Map; ghi fidelity gap.

### Bài tập 5 — Redis TTL và Pub/Sub

1. Viết fake Redis cache có domain Clock.
2. Test domain expiration bằng fixed Clock.
3. Khởi chạy Redis container, SET EX/PX và bounded await GET nil.
4. Bật keyspace expired notifications trên test instance phù hợp.
5. Disconnect subscriber trong lúc key hết hạn; quan sát không có replay.
6. Giải thích vì sao notification không phải business timer.
7. Thử eviction với policy/quota phù hợp test; phân biệt với TTL.
8. Liệt kê behavior fake vẫn chưa mô phỏng.

### Bài tập 6 — Redis Streams và crash recovery

1. Tạo Redis Stream, XADD event E42 với stable eventId.
2. Tạo consumer group từ 0, XREADGROUP E42.
3. Apply sink effect rồi dừng consumer trước XACK.
4. Consumer khác claim pending và nhận E42.
5. Verify sink idempotency: effect chỉ một lần.
6. XACK sau confirmed apply, inspect pending state.
7. Trim stream rồi thử replay pending, xác định handling.
8. Giải thích vì sao fake queue auto-delete khi dequeue che bug.

### Bài tập 7 — Redis Cluster và permission tests

1. Khởi tạo environment có nhiều Redis nodes/slots.
2. Test multi-key commands/scripts khi keys cùng slot và khác slot.
3. Test client xử lý MOVED/ASK theo version/driver.
4. Dừng một primary trong môi trường test và quan sát failover.
5. Dùng Redis ACL chỉ cho phép cache namespace/commands.
6. Verify app role không được gọi FLUSHALL/CONFIG.
7. Test TLS/credential rotation nếu production có.
8. Ghi kết quả nào không thể thực hiện trên single-node GenericContainer.

### Bài tập 8 — Cassandra LWT và consistency

1. Chạy Cassandra one-node container với CqlSession.
2. Tạo table có partition key; prepared SELECT/INSERT.
3. Test LWT IF NOT EXISTS first applied rồi false.
4. Đối chiếu payload khi nhận false để phân biệt duplicate/conflict.
5. Dựng multi-node cluster RF=3 trong staging.
6. Thử LOCAL_QUORUM khi một replica down.
7. Bơm network partition/write timeout, xử lý unknown outcome.
8. Đo driver retry/pool/lag, không coi mọi LWT false là server lỗi.

### Bài tập 9 — Cassandra CDC và wide partition

1. Bật CDC ở bảng có schema phù hợp.
2. Chạy CDC connector/agent thật đến broker.
3. Ghi mutation, đọc event và kiểm tra mapping.
4. Ngắt agent rồi khởi động lại, theo dõi backlog/CDC raw.
5. Test tombstones/TTL/schema evolution.
6. Thiết kế dataset có một hot partition rất lớn và các partitions nhỏ.
7. So latency/query plan của dataset uniform và skewed.
8. Khi CDC raw gần đầy, ghi runbook cho source availability.

### Bài tập 10 — Neo4j Cypher và constraints

1. Khởi tạo Neo4j Testcontainers với Driver thật.
2. Tạo uniqueness constraint trên `(tenantId,uid)`.
3. Chạy MATCH/OPTIONAL MATCH/MERGE với parameters.
4. Test no-node/no-relationship và result mapping.
5. Concurrent MERGE cùng relationship, kiểm tra invariant.
6. Tạo supernode nhiều edges, benchmark một traversal.
7. So với fake adjacency map, ghi khác biệt semantic/performance.
8. Nếu production dùng Neo4j CDC, chỉ rõ edition/version test nào thực sự hỗ trợ.

### Bài tập 11 — Fault injection lost ACK

Một `POST /orders` đã gửi write:

1. Mô tả T0–T8 từ client enqueue tới receive response.
2. Trong unit test, mô phỏng `timeout before send`.
3. Trong integration fault environment, mô phỏng ACK mất sau server commit.
4. Đặt `UNKNOWN_OUTCOME` và durable resolution task.
5. Đọc source receipt với stable operation ID.
6. Retry có kiểm soát mà không tạo Order/outbox trùng.
7. Đo logical vs attempt errors và unknown resolution.
8. Nêu chính xác test double nào không thể chứng minh network semantics.

### Bài tập 12 — Spring Boot Testcontainers và context isolation

1. Viết `@DataMongoTest` hoặc `@SpringBootTest` kết nối tới MongoDB container.
2. Truyền URI bằng `@DynamicPropertySource`.
3. Assert container host/port được dùng, không đọc production URI.
4. Seed test data unique theo run ID.
5. Chạy tests song song để tìm state leakage.
6. Chạy hai lần trên cùng CI runner; kiểm tra reproducibility.
7. Đo số contexts/containers startup, tối ưu mà không hy sinh isolation.
8. Khi Docker daemon unavailable, đảm bảo CI gate không báo PASS với zero tests.

### Bài tập 13 — Reactive timing và cancellation

1. Viết business expiration theo injected Clock, test bằng fixed Clock.
2. Dùng `StepVerifier.withVirtualTime` cho retry backoff.
3. Dùng real Redis/MongoDB test xác minh server-side timeout không bị điều khiển bởi virtual time.
4. Test `Mono.defer` bảo đảm write chỉ chạy khi subscribe.
5. Test cancel sau request được gửi; xác định outcome certainty.
6. Test `usingWhen` cleanup khi cancel/error với driver lifecycle.
7. So `verifyComplete` với actual committed state từ session độc lập.
8. Tránh dùng `Thread.sleep` để che race.

### Bài tập 14 — Migration và dữ liệu nhiều phiên bản

1. Tạo MongoDB collection có v1/v2 documents.
2. Tạo Redis keys ở hai serialization formats.
3. Tạo Cassandra rows thiếu optional fields và tombstones.
4. Tạo Neo4j graph có legacy label/type.
5. Chạy migration/backfill khi service vẫn ghi dữ liệu.
6. Test rolling deployment old/new readers.
7. Kiểm tra uniqueness/index/schema changes không mất dữ liệu.
8. Định nghĩa rollback hoặc forward-fix/reconciliation plan.

### Bài tập 15 — Load test có data skew

1. Tạo dataset 100.000 Orders, có một số hot tenants.
2. Đo p95/p99 MongoDB indexed query vs scan.
3. Dùng Cassandra wide partitions/tombstones để đánh giá hot partition.
4. Dùng Neo4j supernodes và 1–3 hop traversals.
5. Redis warm/cold cache và forced outage fallback.
6. Giới hạn QPS, concurrency, retry budget.
7. Thu CPU/memory/pool/latency/errors cùng environment manifest.
8. Giải thích tại sao test này vẫn chưa chứng minh production exact SLO nếu topology/network/data khác.

### Bài tập 16 — Test evidence và release gate

Một release đổi MongoDB driver, Redis serializer và Neo4j constraints:

1. Chọn unit/real DB/migration/topology tests cần kích hoạt.
2. Lập manifest về server/driver/image/BOM versions.
3. Đánh dấu test nào bắt buộc và test nào scheduled.
4. Khi test critical bị skip do thiếu Docker, chọn trạng thái pipeline.
5. Thiết kế canary metrics: technical error, conflicts, projection lag, correctness.
6. Định nghĩa rollback/forward-fix nếu production data đã thay đổi.
7. Liệt kê security tests: ACL/TLS/tenant isolation.
8. Viết sign-off ghi rõ untested risks và owner.

### Bài tập 17 — Cross-store outbox/CDC

Với MongoDB authoritative, Redis cache, Cassandra audit và Neo4j graph:

1. Ghi Order + Outbox cùng MongoDB transaction.
2. Relay event tới broker/Stream; consumers apply độc lập.
3. Crash sau broker publish trước relay checkpoint.
4. Crash sau Neo4j sink commit trước ACK.
5. Reprocess duplicate event; verify không nhân business effect.
6. Cho Cassandra audit outage, theo dõi retry/DLQ.
7. Trong backfill, delete Order trước khi snapshot writer finish; kiểm tra tombstone/revision guard.
8. Tính source-to-sink lag và reconcile mismatch.
9. So với fake synchronous pipeline và nêu những bugs fake che.

### Bài tập 18 — Đánh giá một test suite “100% pass”

Suite hiện có:

```text
500 unit tests use mocked repositories.
100 Spring tests use mocked data source.
10 Redis tests use an in-memory Map.
No Testcontainers, no staging, no failure injection.
No security roles in test environment.
Production: MongoDB sharded, Redis Cluster,
            Cassandra 3 nodes, Neo4j routed cluster.
```

1. Đánh giá scope của con số “100% pass”.
2. Lập ma trận missing guarantees theo từng store.
3. Đề xuất năm integration tests ưu tiên cao nhất.
4. Đề xuất ba topology/failover tests.
5. Thiết kế CI implementation phases không làm PR feedback quá chậm.
6. Liệt kê security/configuration parity gaps.
7. Định nghĩa risk acceptance/owner cho phần chưa cover.
8. Viết review ngắn giải thích vì sao “pass rate cao” không thể thay evidence.

## 23. Câu hỏi tự kiểm tra

1. Vì sao một test fake repository trả đúng Order sau save không chứng minh MongoDB transaction sẽ commit đúng?
2. Stub, mock, fake, emulator và containerized real service khác nhau về bản chất thế nào?
3. Khi nào dùng mock là quyết định tốt thay vì dùng Testcontainers cho mọi unit test?
4. Testcontainers có mô phỏng một database thật bằng giả lập không, hay chạy server binary thực?
5. Vì sao chạy MongoDB binary thật trong một container đơn node chưa chứng minh replica election?
6. Các chiều API fidelity, semantic fidelity, topology fidelity, operational fidelity và workload fidelity khác nhau thế nào?
7. Khi test và production cùng major version nhưng khác read concern hoặc topology, có thể nói parity đạt không?
8. Một emulator API-compatible có mặc định hỗ trợ mọi server-specific feature không?
9. Vì sao test data nhỏ có thể che MongoDB missing index?
10. Vì sao Redis Map fake không phản ánh TTL, eviction, Streams và persistence?
11. Vì sao Java Clock.fixed không điều khiển Redis TTL server clock?
12. Vì sao keyspace expired notification không phải timer đảm bảo chính xác?
13. Redis Pub/Sub subscriber offline có được replay message sau reconnect không?
14. Redis Stream `XACK` có đảm bảo business effect được áp dụng đúng một lần không?
15. Khi consumer chết sau sink commit trước XACK, cần test điều gì?
16. Redis Cluster khác standalone về hash slots, scripts và routing thế nào?
17. Một RedisContainer không có ACL có chứng minh app production credentials đúng quyền không?
18. Redis AOF/RDB/restart tests có thể thay bằng SET/GET thông thường không?
19. Vì sao MongoDB fake thường thiếu BSON type/Decimal128/ObjectId conversion?
20. MongoDB unique index cần test concurrency gì?
21. MongoDB `matchedCount=0` và `modifiedCount=0` có ý nghĩa gì khác nhau?
22. MongoDB transaction cần topology nào và test rollback nên assert những gì?
23. Vì sao transaction callback retry có thể gây side effects ngoài DB bị nhân đôi?
24. `fullDocument=updateLookup` của MongoDB có thể khác snapshot tại event T thế nào?
25. Resume token của Change Stream có thể dùng mãi không?
26. Khi MongoDB TTL index xóa document chậm hơn TTL, test nên viết ra sao?
27. Cần topology nào để test MongoDB shard key routing/resharding?
28. Vì sao một CassandraContainer single node không thể chứng minh LOCAL_QUORUM với RF=3?
29. Cassandra CQL INSERT/upsert khác SQL insert-unique ở điểm nào?
30. Cassandra LWT `[applied]=false` là lỗi kỹ thuật hay một conditional result?
31. WriteTimeout trong Cassandra có thể khiến outcome chưa xác định không?
32. Cassandra repair/hinted handoff/replica divergence đòi test level nào?
33. Vì sao Cassandra CDC không tự hoạt động chỉ bằng `WITH cdc=true`?
34. Một fake CqlSession có thể mô phỏng Paxos/LWT contention thật không?
35. Dữ liệu Cassandra có hot partitions khác test keys uniform thế nào?
36. Một Neo4j adjacency Map có chứng minh Cypher OPTIONAL MATCH/null semantics không?
37. Cypher MERGE có luôn tạo relationship mới khi gọi lại không?
38. Neo4j uniqueness constraints và concurrent MERGE cần test thế nào?
39. Neo4j `neo4j://` routing khác `bolt://` single endpoint trong những môi trường nào?
40. Vì sao Neo4j bookmark/causal consistency cần test nhiều sessions/replicas?
41. Neo4j Community container có tự chứng minh Enterprise CDC behavior không?
42. Graph supernode ảnh hưởng p99 traversal khác graph toy thế nào?
43. Dấu hiệu nào cho thấy test suite có mock quá nhiều và thiếu real DB tests?
44. Những assertions nào là business invariant mạnh hơn `verify(save, times(1))`?
45. Vì sao một contract test nên chạy trên cả fake và real adapter?
46. Nếu fake và real adapter khác kết quả, cần điều tra những nhóm nguyên nhân nào?
47. Vì sao dùng Testcontainers image tag `latest` làm kết quả khó tái lập?
48. Container open port có đồng nghĩa DB/cluster ready không?
49. Tại sao một `Thread.sleep(5000)` trong integration test dễ flaky?
50. Bounded eventual assertion cần deadline/diagnostics gì?
51. Một assertion “eventually record exists” có đủ bảo vệ delete tombstone khỏi resurrection không?
52. Vì sao virtual time của Reactor không điều khiển server-side timeouts?
53. Nếu cold Mono chưa được subscribe, write đã chắc chạy chưa?
54. `StepVerifier.verifyComplete` có chứng minh transaction commit tại source không?
55. Khi một HTTP timeout xảy ra **sau server commit**, điều gì phải khác với timeout trước khi gửi request?
56. Vì sao mock ném TimeoutException ở đầu method không chứng minh lost commit ACK?
57. Toxiproxy/network delay có thể mô phỏng những failure modes nào, và không mô phỏng được gì?
58. Vì sao retry một Redis INCR sau unknown outcome có thể nhân business effect?
59. Multi-node chaos test có cần một giả thuyết và success criteria rõ không?
60. Phân biệt flaky test do CI runner quá tải với race condition của ứng dụng như thế nào?
61. Vì sao integration suite có 0 tests executed không được tính PASS release gate?
62. Khi CI dùng container reuse, cần tránh state leakage bằng cách nào?
63. Vì sao staging “gần production” cần manifest version/topology/auth/workload?
64. Một MongoDB index đã có trong CI nhưng thiếu ở production gây rủi ro gì?
65. Test schema migration fresh database có chứng minh upgrade legacy dataset không?
66. Vì sao dữ liệu production copy vào staging cần anonymization và access controls?
67. Dataset random uniform có thể che Cassandra hot partitions và Neo4j supernodes ra sao?
68. Khi production khác local về TLS/ACL, cần negative permission tests nào?
69. Một app-level security mock có thể chứng minh database role least-privilege không?
70. Tại sao query đếm record đúng vẫn có thể không đạt performance SLO?
71. Vì sao hit ratio 100% trong fake cache không đại diện tình trạng Redis outage fallback?
72. Tại sao benchmark local p99 2ms không tự thành SLO production?
73. Performance test cần ghi CPU/memory/disk/network/connection pool config ra sao?
74. Một MongoDB source commit success còn Neo4j projection lỗi có làm Order rollback không?
75. Kiểm thử outbox cần đặt fault ở những điểm nào?
76. Khi CDC history hết hạn, hệ cần khôi phục bằng cách gì thay vì watch-from-now?
77. Trong snapshot + CDC, làm sao test một stale snapshot không resurrect deleted entity?
78. Source revision lag và event time lag khác nhau thế nào?
79. Canary production verification có thay cho staging destructive failover test không?
80. Khi rollback code sau data migration, liệu dữ liệu đã commit có tự rollback không?
81. Làm sao phân biệt product bug, fake model gap, test infra failure và environment mismatch?
82. Một test chạy xanh sau retry ba lần có cần ghi nhận flaky failure rate không?
83. Tại sao test evidence phải nêu server version, topology và feature flag?
84. Nếu dịch vụ managed compatible protocol nhưng giới hạn feature, test container open-source có đủ không?
85. Một CI gate có thể chấp nhận coverage gap không, và nếu có cần ghi trách nhiệm gì?
86. Những số liệu/quan sát nào cần kiểm tra trước khi tuyên bố rollout thành công?
87. Khi nào nên kiểm thử với real driver nhưng dùng mock external payment provider?
88. Vì sao mock payment success không chứng minh provider không thu tiền hai lần?
89. Một test fail do missing driver auth có thể là product bug hay environment mismatch?
90. Nêu một cách ghi kết quả test trung thực khi chỉ mới xác minh CRUD trên single node.

## 24. Checklist thực thi và kết luận

### 24.1. Luồng xây kiểm thử từ yêu cầu đến bằng chứng

```mermaid
flowchart TD
    A[Business invariants and reliability goals] --> B[Identify risky datastore semantics]
    B --> C[Choose test layer and oracle]
    C --> D[Build deterministic unit/contract tests]
    D --> E[Real server integration and schema tests]
    E --> F[Topology/chaos/security tests]
    F --> G[Staging data and workload validation]
    G --> H[Record evidence + known gaps]
    H --> I[CI release gates]
    I --> J[Canary + production SLO/correctness checks]
    J --> K[Rollback / reconciliation if needed]
```

### 24.2. Checklist kiểm tra phạm vi của fake/emulator

| Câu hỏi | Bằng chứng mong muốn |
|---|---|
| Test double loại gì: stub/mock/fake/emulator? | Tên và implementation/reference rõ |
| Có mô phỏng typed errors chính xác? | Contract/error mapping tests |
| Có serialization/codec thật? | Real server round-trip test |
| Có unique/conditional writes đúng? | Concurrent real DB tests |
| Có transaction commit/rollback? | Real transaction tests |
| Có replication/failover semantics? | Multi-node environment |
| Có TTL/server clock/eviction? | Redis/Mongo/Cassandra real behavior tests |
| Có auth/TLS/ACL? | Security-configured environment |
| Có CDC/log retention? | Source+connector/stream pipeline tests |
| Có dữ liệu đủ lớn và lệch? | Representative dataset/load report |
| Mức nào chưa test? | Coverage gap, owner, risk mitigation |

### 24.3. Checklist riêng từng datastore

| Store | Không được suy từ fake/single node | Nên kiểm chứng bổ sung |
|---|---|---|
| **MongoDB** | BSON/index/unique/transaction/replica election/Change Streams | Real replica set, multi-node failover, schema/index/retention |
| **Redis** | TTL/eviction/atomic scripts/PEL/Cluster/AOF/ACL | Real Redis, consumer recovery, Cluster/permissions/persistence |
| **Cassandra** | Partition/LWT/QUORUM/replica failure/CDC | Real CQL, RF>1/CL tests, CDC agent/disk pressure |
| **Neo4j** | Cypher null/constraints/transaction retry/routing/CDC | Real graph queries, concurrency, routing, correct edition |
| **Cross-store** | Atomic multi-store writes, no duplicate delivery, immediate consistency | Outbox/saga, fault injection, reconciliation |

### 24.4. Checklist Spring Boot/Testcontainers/CI

1. Image versions và Java dependencies được pin, không dùng `latest` tùy tiện.
2. Testcontainers kết nối đúng mapped endpoint/test namespace, không production URI.
3. Readiness kiểm tra server thật ready, không chỉ port open.
4. Fixtures độc lập giữa tests, có cleanup an toàn.
5. CI runner có Docker/container runtime, memory/CPU đủ.
6. Required suites không bị silently skipped.
7. Repository contract tests chạy trên fake và engine thật khi có ý nghĩa.
8. Unit test không được dùng để khẳng định clustering/failover đã được xác minh.
9. Error/fault test có timeout, cleanup và diagnostics.
10. Spring test profiles không vô tình thay production beans/serializers/security.
11. Legacy schema migration được test, không chỉ fresh DB.
12. Staging config/topology/workload được ghi vào manifest.

### 24.5. Checklist reliability/failure

| Failure mode | Kết quả cần chứng minh |
|---|---|
| Connection timeout before send | Không coi application đã gửi write |
| Lost ACK after commit | UNKNOWN outcome và idempotent resolution |
| Primary/leader failover | Driver reconnect/retry đúng, không mất/increment effect |
| Cassandra replica unavailable | CL response đúng theo contract |
| Redis Cluster move/reshard | Client routing và script slot assumptions đúng |
| Crash after sink apply before ack | Redelivery không nhân effect |
| CDC resume history expired | Continuity gap được phát hiện và rebuild |
| Stale snapshot races delete | Tombstone/revision guard |
| Auth/ACL denial | Fail closed; không tự cấp admin |
| DB disk pressure | Alert/backpressure/recovery phù hợp |
| High skew/hot partitions | p95/p99/SLO không bị che bởi dataset nhỏ |
| Migration rollback | Schema/data compatibility và reconciliation |

### 24.6. Mẫu test evidence để báo cáo

```yaml
feature: "Order transactional outbox"
claim: "Order + Outbox commit or rollback together"
test_level: "real MongoDB replica-set integration"
server_driver_versions: "pinned in build/environment manifest"
topology: "one-node replica set"
dataset: "isolated test dataset"
faults_exercised:
  - "abort before commit"
  - "successful commit"
observed:
  - "both absent after abort"
  - "both present after commit"
not_proven:
  - "multi-node primary election"
  - "sharded transaction failover"
  - "lost commit acknowledgement on real network"
next_evidence:
  - "staging multi-node chaos test"
```

Mẫu trên cố ý mô tả **những gì chưa chứng minh**. Nó hữu ích hơn báo cáo “100% pass” mà không rõ test chạy trên đâu. Những values placeholder cần được thay bằng version/image/tag/commit cụ thể trong báo cáo thật.

### 24.7. Nguyên tắc cần nhớ

1. **Test double kiểm tra logic, không tự kiểm tra cơ chế của database.** Mock/fake rất hữu ích nhưng không thể thay BSON/CQL/Cypher/RESP behavior, transaction hoặc replication.
2. **Server thật trong container là một tầng trung gian, không tự là production.** Topology, authentication, dữ liệu, workload, retention và managed services có thể khác xa.
3. **Kiểm thử theo rủi ro thay vì theo số lượng tests.** Những invariants về không mất tiền/dữ liệu, tenant isolation, idempotency và correctness cần evidence mạnh hơn method-call counts.
4. **Lỗi mạng có nhiều thời điểm.** Timeout trước send khác lost ACK sau commit; unit mock không tự chứng minh unknown outcome.
5. **Không đo timing bằng sleep cứng.** Dùng fake clock cho domain logic, bounded eventual assertions cho server behavior, virtual time cho reactive scheduler logic.
6. **Dữ liệu thực tế có độ lệch và lịch sử.** Schema cũ, TTL/tombstones, hot partitions, graph supernodes và cache cold/failover phải có trong test portfolio.
7. **Tính bảo mật là một phần của parity.** ACL/TLS/roles/tenant isolation cần test, không chỉ CRUD không auth ở localhost.
8. **CI phải báo đúng coverage.** Test bị skip, container không khởi động hoặc feature không hỗ trợ không thể được tính là đã xác minh.
9. **Cross-store correctness không tự là distributed transaction.** Cần outbox/saga, dedup/replay/reconciliation và source authoritative.
10. **Production rollout vẫn cần canary/observability và rollback.** Test xanh không thay evidence trên deployment đang chạy; khi có writes đã commit, rollback code có thể cần repair dữ liệu.

**Kết luận:** Trong ứng dụng Java truy cập MongoDB, Redis, Cassandra và Neo4j, giả lập dịch vụ là công cụ quan trọng để kiểm tra logic nhanh, lặp lại và cô lập lỗi, nhưng **không phải bản sao đầy đủ của hệ lưu trữ triển khai thực**. Mock, fake và emulator thường bỏ qua chi tiết serialization, transaction, network, replication, consistency, TLS/ACL, resource limits và failure recovery. Một chương trình kiểm thử có giá trị cần phối hợp **unit/contract tests, database server thật trong container, multi-node/fault tests, staging có dữ liệu và cấu hình đại diện, cùng canary production có giám sát**. Mỗi kết quả kiểm thử phải nêu chính xác *đã chứng minh điều gì, trên topology nào, với phiên bản/dữ liệu/tải nào và còn giới hạn nào*. Nhờ vậy, nhóm phát triển không nhầm “test xanh” với “mọi tình huống production đã an toàn”, đồng thời vẫn giữ tốc độ phản hồi nhanh và tập trung chi phí kiểm thử vào những rủi ro ảnh hưởng trực tiếp đến tính đúng, nhất quán và an toàn dữ liệu.
