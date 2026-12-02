# Kiểm thử tích hợp bằng kho thực hoặc Testcontainers phù hợp

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập các kho NoSQL theo mô hình document (**MongoDB**), key-value (**Redis**), wide-column (**Cassandra**) và graph (**Neo4j**). Việc dùng Mockito giả lập repository có ích cho unit test, nhưng **không đủ** để xác minh câu truy vấn, kiểu BSON/CQL/Cypher, tính nhất quán, timeout, TTL, chỉ mục, transaction, khóa/constraint, cách driver báo lỗi và hành vi dưới concurrency. Những điều này phụ thuộc database server thật.

Chủ đề của chương **Kiểm thử** là:

> **Kiểm thử tích hợp bằng kho thực hoặc Testcontainers phù hợp:** chạy các đường truy cập Java thật trên một phiên bản database phù hợp với môi trường vận hành, kiểm tra bằng chứng ghi/đọc, cô lập dữ liệu, mô phỏng sự cố và phân biệt những điều một container đơn lẻ *không thể* chứng minh.

Mục tiêu không phải dùng Docker cho mọi test. Mục tiêu là chọn **mức kiểm chứng nhỏ nhất nhưng đủ đáng tin** cho hành vi cần xác minh. Một bài test có thể pass trên MongoDB một node và fail trên replica set vì transaction/session; có thể pass với Redis không có ACL và fail khi deploy; hoặc pass với Neo4j không constraint nhưng tạo duplicate relationship dưới nhiều workers.

**Kết quả học tập**:

1. Chọn đúng lớp kiểm thử: unit, integration với container, multi-node/topology, staging/contract, benchmark và chaos.
2. Dùng JUnit 5/Testcontainers chạy MongoDB, Redis, Cassandra, Neo4j phiên bản được kiểm soát; cấu hình Java drivers/Spring Data đúng địa chỉ đã map.
3. Viết tests kiểm chứng **hành vi thực**: mapping, CRUD, query, index/constraint, TTL, LWT, transaction, graph traversal, error classification và pagination.
4. Cô lập namespace/fixture giữa tests, làm sạch theo ownership, tránh phụ thuộc thứ tự thực thi và tránh test flakiness do thời gian/tải.
5. Kiểm chứng race, retry, commit mơ hồ và eventual consistency bằng bằng chứng source, không suy rằng timeout = rollback.
6. Vận hành trong CI có Docker runtime, tài nguyên, image cache, security, chẩn đoán khi fail và thứ tự test suites hợp lý.

Bài sử dụng các ví dụ **Java 17+, JUnit Jupiter 5, Testcontainers dòng 1.20.x, MongoDB Java Sync Driver, Lettuce, Cassandra Java Driver 4.x và Neo4j Java Driver 5.x** để minh họa. Những API/package có thể đổi ở các dòng thư viện lớn hơn (đặc biệt Testcontainers 2.x); hãy dùng một BOM/lockfile nhất quán và xác minh code theo phiên bản thực của project. Dùng images và dependencies từ kho đáng tin, ghim tag/patch hoặc digest đã kiểm thử trong CI. **Không chạy thử nghiệm phá dữ liệu trên production.**

## 1. Integration test cần chứng minh điều gì?

Một unit test tốt trả lời: “Khi repository trả NotFound, service xử lý đúng chưa?” Một integration test cần trả lời những câu khác:

- Java driver có serialize `Instant`/`UUID`/`BigDecimal`/`Decimal128` đúng không?
- BSON/CQL/Cypher query có thực sự tìm được bản ghi bằng partition/business key và tenant filter không?
- Unique index hoặc constraint có ngăn hai writers cùng tạo một logical record không?
- Redis `SET NX EX`/Lua/TTL có semantics như application giả định không?
- Cassandra `IF NOT EXISTS` trả `[applied]` thế nào và timeout làm kết quả mơ hồ ra sao?
- Neo4j `MERGE`/transaction có bảo vệ node identity và relationship cardinality đúng không?
- Driver session, pool, cursor, prepared statement và reactive Publisher được dùng đúng lifecycle không?
- Khi một store không sẵn sàng, code trả infrastructure error hay lặng lẽ biến thành NotFound?

### 1.1. Ví dụ mock pass nhưng production sai

~~~java
when(orderRepository.findById("O-101"))
    .thenReturn(Optional.of(order));

assertEquals("READY",
    service.findById("O-101").status());
~~~

Đoạn mock không phát hiện được repository thật quên `tenantId`, MongoDB mapping sai kiểu `_id`, Cassandra truy vấn thiếu partition key hoặc Neo4j query nhân bản rows khi MATCH nhiều edges. Cần giữ unit test cho logic thuần, **bổ sung integration test tại mỗi ranh giới driver/database**.

### 1.2. Những rủi ro không được phủ chỉ bằng integration test một node

Một MongoDB container dạng replica set một node có thể giúp test transaction, nhưng không mô phỏng đủ election/lag của nhiều replicas. Redis một node không chứng minh failover/replication; Cassandra một node không thể kiểm chứng consistency quorum khi nodes mất mạng; Neo4j Community đơn node không thể kiểm chứng cluster routing/causal consistency của Enterprise. Phải **ghi rõ giới hạn topology** cho mỗi suite.

## 2. Ma trận kiểm thử: từ nhanh đến gần production

| Loại test | Tài nguyên | Trách nhiệm chính | Không chứng minh |
| --- | --- | --- | --- |
| Unit + mocks/fakes | Trong JVM | Domain rules, mapping thuần, validation, branching | CQL/Cypher/BSON/Redis thật, lock/TTL |
| Component integration | Một database container + Java adapter | Driver semantics, schema, index, query, per-store errors | Multi-node failover hoặc multi-store workflow |
| Contract integration | App/module + một hay nhiều containers | Repository/service-to-DB contracts và cross-store composition | Độ trễ replication giống production |
| Multi-node/topology test | Replica set/Redis Cluster/Cassandra cluster/Neo4j cluster phù hợp | Failover, quorum, routing, lag, partition behavior | Toàn bộ tải thực mà không benchmark |
| Staging với service managed | Môi trường gần production, tài khoản hạn chế | IAM/TLS, quotas, managed features, version compat | An toàn nếu dùng dữ liệu production thật |
| Load/performance test | Dataset và workload đại diện | Throughput, p95/p99, pool/CPU/IO, index cost | Correctness tự động nếu không assert |
| Fault/chaos test | Proxy, kill/restart, network impairment | Retry, timeout, unknown commit, recovery | Exactly-once end-to-end chỉ từ một testcase |

**Đơn vị kiểm thử phải đúng với câu hỏi.** Muốn biết `findById` map đúng document thì một MongoDB container có thể đủ. Muốn biết một MongoDB transaction có chịu secondary step-down và commit ambiguity không, cần topology hỗ trợ những failure modes đó. Muốn biết Redis cache mất dữ liệu có làm business command fail-open không, cần kết hợp ứng dụng và source-of-truth trong test.

### 2.1. Test pyramid cho NoSQL

~~~text
                   Few topology / chaos
                  /-------------------\
                 /  Staging & load     \
                /-----------------------\
               /  Real-store integration \
              /---------------------------\
             /       Unit/property tests  \
            /-------------------------------\
~~~

Nên có nhiều unit tests nhanh và một tập integration tests có mục tiêu; không biến mọi getter/setter test thành khởi động bốn databases. Nhưng đừng ngược lại, chỉ chạy mocks và tin rằng drivers “sẽ tự hoạt động”.

### 2.2. Chọn kho thực hay Testcontainers?

- **Testcontainers**: phù hợp khi cần chạy chính image database, dữ liệu ephemeral, CI có Docker-compatible runtime, reproducibility và startup/cleanup tự động.
- **Kho test dùng chung**: phù hợp khi cần topology/capabilities chỉ có ở dịch vụ managed; bắt buộc có isolation, quyền hẹp, TTL/cleanup và kiểm soát tác động tới nhóm khác.
- **Local Docker Compose**: hữu ích cho developer workflow/manual exploration; test harness vẫn cần biết readiness, lifecycle và không phụ thuộc localhost cố định khi chạy CI.
- **Embedded fake/in-memory imitation**: không dùng làm bằng chứng cho storage semantics nếu implementation khác server thật.

Mỗi test suite nên chỉ rõ **backend version, feature set, replication/cluster topology, authentication mode và consistency/write concern**; cụm từ “đã test với Redis” mà không có cấu hình nào là chưa đủ.

## 3. Lập test contract trước khi tạo container

Giả sử Order source-of-truth là MongoDB, Redis cache, Cassandra giữ event history và Neo4j giữ graph relationships:

~~~text
                     Order API / Java service
                               |
                          MongoDB Order
                        (authoritative)
                               |
                        Durable outbox
                               |
          +--------------------+-------------------+
          |                    |                   |
       Redis cache       Cassandra history      Neo4j graph
       (projection)         (projection)        (projection)
~~~

Mỗi đường cần một hợp đồng quan sát được:

| Kho và tính năng | Input | Assertion có giá trị |
| --- | --- | --- |
| MongoDB lookup | `tenantId,orderId` | Trả đúng một Order hoặc NotFound; không lộ tenant khác |
| MongoDB conditional update | Expected version và status | Một writer thắng; version tăng đúng một lần |
| MongoDB transaction | Order change + outbox | Commit cả hai hoặc rollback cả hai khi có lỗi trước commit |
| Redis cache | Scoped key, value, TTL | `GET` đúng; nil khác lỗi; expired key không còn theo thời gian |
| Redis idempotency | Operation ID + payload hash | Cùng ID/hash không tăng effect lần hai |
| Cassandra event insert | Full partition key, event ID | Row đúng primary key; conditional insert có `[applied]` |
| Cassandra paging | N events lớn hơn page size | Tất cả rows được đọc đúng, không mất/trùng do client logic |
| Neo4j node identity | Tenant + business ID | Unique constraint ngăn duplicate node |
| Neo4j traversal | Order → Courier | Optional relationship khác root missing; tenant scope đúng |
| Cross-store projection | Source event và retry/redelivery | Source đúng dù projection lỗi; eventual convergence/idempotency |

### 3.1. Giao diện nghiệp vụ không được đồng nhất với driver result

Ví dụ:

~~~text
MongoDB: matchedCount=0
  Could be NotFound, version mismatch or status conflict.

Redis: GET returns nil
  Could be key missing/expired; not necessarily Order missing.

Cassandra: [applied]=false
  Could mean conditional row already exists, not infrastructure failure.

Neo4j: no relationship row
  Could mean optional Courier missing, not Order missing.
~~~

Integration tests phải phân biệt các khả năng ấy qua **đọc source/receipt** và domain rules, không assert chung “exception xảy ra”.

### 3.2. Định nghĩa test fixture

~~~json
{
  "tenantId": "tenant-test-A",
  "orderId": "O-101",
  "customerId": "C-17",
  "status": "NEW",
  "version": 0,
  "totalMinor": 1599000,
  "createdAt": "2026-11-01T10:00:00Z"
}
~~~

Tạo thêm Order `O-101` ở tenant B nếu business ID chỉ unique trong tenant; dữ liệu cùng timestamp để kiểm tra sort tie-break, và một Order không tồn tại để kiểm tra NotFound. Dùng IDs **riêng mỗi test** nếu có thể, không dựa vào thứ tự chạy. Fixture phải phản ánh invariant và read/write schema dự kiến, không chỉ “insert rồi read bằng cùng adapter” vì cả hai có thể cùng che một bug mapping.

## 4. Testcontainers: vòng đời, dependencies và cấu hình chung

Testcontainers chạy database images dưới container runtime từ test JVM; mapped ports **không cố định** nên phải lấy host/port qua APIs của container. Không hardcode `localhost:27017`, `localhost:6379`, `localhost:9042` hay `localhost:7687` vì ports trong CI có thể khác.

### 4.1. Dependencies Gradle minh họa

~~~groovy
dependencies {
    testImplementation platform(
        "org.junit:junit-bom:5.11.4")
    testImplementation "org.junit.jupiter:junit-jupiter"

    // Version ở đây cố định cho ví dụ Testcontainers 1.x;
    // dự án thật dùng một BOM / dependency lock đã kiểm chứng.
    testImplementation platform(
        "org.testcontainers:testcontainers-bom:1.20.4")
    testImplementation "org.testcontainers:junit-jupiter"
    testImplementation "org.testcontainers:mongodb"
    testImplementation "org.testcontainers:cassandra"
    testImplementation "org.testcontainers:neo4j"

    testImplementation "org.awaitility:awaitility:4.2.2"
    // MongoDB Java Driver, Lettuce, Cassandra Java Driver,
    // Neo4j Java Driver được khai báo theo stack ứng dụng.
}

test {
    useJUnitPlatform()
}
~~~

Ví dụ dùng Testcontainers **1.20.x** để tên classes/packages trong phần sau nhất quán; Testcontainers **2.x có cấu trúc modules/packages khác**, nên nếu project dùng 2.x hãy đối chiếu tài liệu và cập nhật toàn bộ imports/dependencies, không trộn hai dòng API. Không tự chọn version driver/server chỉ vì snippet có thể biên dịch. Test source code phải gắn với BOM của project và CI.

### 4.2. JUnit Jupiter integration

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.utility.DockerImageName;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class RedisSmokeIT {

    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @Test
    void portIsDynamicallyMapped() {
        assertTrue(REDIS.isRunning());
        assertTrue(REDIS.getMappedPort(6379) > 0);
        assertNotNull(REDIS.getHost());
    }
}
~~~

`@Container static` chia sẻ một instance trong test class theo JUnit Testcontainers extension; instance vẫn là **ephemeral** và thường bị dừng khi class kết thúc. Nếu test cần isolation tuyệt đối, reset dữ liệu giữa tests hoặc dùng instance per test với chi phí startup lớn hơn. Đừng sử dụng static shared DB rồi để tests mặc định chạy song song và cùng `FLUSHDB`/`DROP COLLECTION`.

### 4.3. Image tags, readiness và tài nguyên

Ví dụ `redis:7.4-alpine` là một tag minh họa cho nhánh Redis; **CI production-like nên pin bản vá/digest đã qua kiểm tra**, và ghi lại image digest trong artifact của test run. Redis GenericContainer cần được cấu hình readiness phù hợp nếu image start chậm, MongoDB transaction cần replica set ready, Cassandra thường mất nhiều thời gian hơn Redis để bootstrap. Dùng **wait strategy/safe health probe** và timeout theo service; không lạm dụng `Thread.sleep(20_000)` như “readiness”.

### 4.4. Điều kiện môi trường

- Có Docker Engine, Podman tương thích hoặc Testcontainers Cloud/runtime được hỗ trợ; không tự giả định CI luôn có privileged Docker.
- CI runner đủ RAM/disk/CPU, nhất là khi khởi động đồng thời Cassandra + Neo4j + MongoDB.
- Registry access và image provenance được kiểm soát; caching giúp giảm thời gian tải images.
- Testcontainers cần quyền tạo/đóng containers và xử lý cleanup; không tắt cleanup mặc định chỉ vì muốn xem log.
- Không dùng `withReuse(true)` trên shared CI nếu không có isolation/lifecycle policy rõ; reusable containers là convenience cho local development.

## 5. Xác thực và quan sát trước khi chạy test

Mỗi integration suite cần ba nhóm xác minh:

1. **Container/driver ready**: có kết nối thành công với đúng instance/version, không chỉ “port TCP mở”.
2. **Schema/fixture ready**: index, table, key, constraint, data seed tồn tại; không có race test chạy trước migration.
3. **Hành vi under test**: assertion về kết quả nghiệp vụ và/hoặc DB state với meaningful failure message.

Một test `assertTrue(container.isRunning())` chỉ là smoke của infrastructure, **không chứng minh CRUD query đã đúng**. Ngược lại, một test fails vì Docker daemon không sẵn sàng không nên được tính là bằng chứng ứng dụng bị regression logic. Gắn environment prerequisite/diagnostics rõ cho CI.

### 5.1. Test logs tối thiểu

~~~text
testClass=MongoOrderRepositoryIT
engine=mongodb
serverVersion=7.x
driverVersion=recorded-at-runtime
containerImageDigest=recorded-in-CI
testCase=duplicate-order-id-denied
elapsedMillis=...
result=PASS/FAIL
reasonClass=ASSERTION/DB_ERROR/ENVIRONMENT
~~~

Không log passwords, tokens, raw documents chứa PII, nguyên connection strings có auth hoặc mọi query parameter. Khi test fail, lưu exception class/error code, redacted SQL/CQL/Cypher, container logs theo policy và timestamp để tái lập.

## 6. MongoDBContainer: dùng server thật và replica set cho transaction

MongoDB Java Driver thao tác với server theo BSON/document, codec, write concern và session. Để test basic CRUD, một MongoDB container có thể đủ; để test **multi-document transaction**, MongoDB cần một topology hỗ trợ transactions (thường replica set hoặc sharded cluster). Trong Testcontainers 1.x, `MongoDBContainer` có cách thiết lập replica set và `getReplicaSetUrl()` phục vụ kết nối test.

### 6.1. JUnit 5 với MongoDB Java Sync Driver

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.AfterAll;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import static org.junit.jupiter.api.Assertions.*;
import static com.mongodb.client.model.Filters.*;

@Testcontainers
class MongoOrderRepositoryIT {
    @Container
    static final MongoDBContainer MONGO =
        new MongoDBContainer(
            DockerImageName.parse("mongo:7.0"));

    @Test
    void persistsAndFindsOnlyWithinTenant() {
        try (MongoClient client =
                 MongoClients.create(MONGO.getReplicaSetUrl())) {
            MongoCollection<Document> orders =
                client.getDatabase("commerce_test")
                      .getCollection("orders_tenant_lookup");

            orders.insertOne(new Document("tenantId", "t-A")
                .append("orderId", "O-101")
                .append("status", "NEW")
                .append("version", 0L));

            Document found = orders.find(and(
                eq("tenantId", "t-A"),
                eq("orderId", "O-101")
            )).first();
            assertNotNull(found);
            assertEquals("NEW", found.getString("status"));

            assertNull(orders.find(and(
                eq("tenantId", "t-B"),
                eq("orderId", "O-101")
            )).first());
        }
    }
}
~~~

Test này chỉ minh họa **đường nối và query scoped**. Để chạy trong suite thật, thường nên inject adapter/`MongoClient` mà application dùng thay vì viết lại chính query logic ngay trong test; nếu test tự viết một query đúng nhưng adapter production dùng query khác, test vẫn pass. Fixture cần cleanup/collection riêng, còn tests nên seed schema/unique index theo migration đang dùng thật.

### 6.2. Spring Boot `@DynamicPropertySource` cho MongoDB

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@Testcontainers
class MongoSpringRepositoryIT {
    @Container
    static final MongoDBContainer MONGO =
        new MongoDBContainer("mongo:7.0");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.mongodb.uri",
            MONGO::getReplicaSetUrl);
    }

    @Test
    void applicationContextBootsWithRealMongo() {
        assertTrue(MONGO.isRunning());
        // Inject repository/service thực và assert nghiệp vụ.
    }
}
~~~

Code dùng properties của Spring Boot 3.x/Spring Data MongoDB tương thích; nếu application có config URI tự định nghĩa, thay bằng property key thực tế. Cần để Spring context nhận **đúng replica set URL** trước khi tạo MongoClient. Nếu app còn phụ thuộc Redis/Cassandra/Neo4j, tách test slices hoặc cấp những dependencies phù hợp, tránh một test Mongo bất ngờ khởi động cả bốn stores.

### 6.3. Dùng `@ServiceConnection` có điều kiện

Một số phiên bản Spring Boot 3.x hỗ trợ Spring Boot Testcontainers `@ServiceConnection` để tạo `ConnectionDetails` từ container (kèm module `spring-boot-testcontainers`). Đây là tiện ích giảm cấu hình properties, **không thay** Testcontainers lifecycle, database schema, authentication hoặc bản chất kiểm thử. Khi có nhiều cùng loại connections (read/write clients), kiểm tra cách naming/connection details được map; không giả định một auto-connection sẽ biết client nào là reader.

## 7. MongoDB integration test: unique index, filter và optimistic locking

### 7.1. Tạo index trước test và assert uniqueness

~~~java
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.IndexOptions;
import org.bson.Document;
import static org.junit.jupiter.api.Assertions.*;
import static com.mongodb.client.model.Indexes.*;

MongoCollection<Document> orders =
    client.getDatabase("commerce_test")
          .getCollection("orders_unique_it");

orders.createIndex(
    ascending("tenantId", "orderId"),
    new IndexOptions().unique(true)
);

orders.insertOne(new Document("tenantId", "t-A")
    .append("orderId", "O-101"));

MongoWriteException error = assertThrows(
    MongoWriteException.class,
    () -> orders.insertOne(new Document("tenantId", "t-A")
        .append("orderId", "O-101"))
);
assertEquals(11000, error.getCode());
~~~

MongoDB duplicate key code `11000` là một expected storage error. Test nên bổ sung trường hợp **cùng `orderId` nhưng tenant khác được phép** nếu index là composite, và kiểm tra business conflict mapping: app không nên đưa raw exception text/connection metadata ra HTTP. Dùng collection riêng; nếu unique index tạo trên dữ liệu đã trùng thì test fixture/setup phải fail rõ ràng.

**Lưu ý:** một unique index là một ràng buộc dữ liệu, không phải quyền truy cập. Test “t-B không đọc được O-101 của t-A” phải kiểm tra **application tenant query/auth**, không chỉ composite uniqueness.

### 7.2. Conditional update không được ghi đè version

~~~java
import com.mongodb.client.result.UpdateResult;
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

UpdateResult first = orders.updateOne(
    and(
        eq("tenantId", "t-A"),
        eq("orderId", "O-101"),
        eq("version", 0L),
        eq("status", "NEW")
    ),
    combine(set("status", "RESERVED"), inc("version", 1L))
);

UpdateResult stale = orders.updateOne(
    and(
        eq("tenantId", "t-A"),
        eq("orderId", "O-101"),
        eq("version", 0L),
        eq("status", "NEW")
    ),
    combine(set("status", "RESERVED"), inc("version", 1L))
);

assertEquals(1L, first.getMatchedCount());
assertEquals(0L, stale.getMatchedCount());
~~~

Đoạn này cần fixture Order có `version=0L` và `status=NEW` trong cùng collection. Mục tiêu là bảo đảm **truy vấn thực có compare-and-set conditions**, chứ không test method mock trả true/false. Với actual service, khi `matchedCount=0` phải phân biệt NotFound, VersionConflict và InvalidTransition; một test khác nên kiểm chứng mapping domain outcome.

### 7.3. Điều cần test với mapping POJO/BSON

- Java `Instant`/`Date` được đọc lại đúng timezone/precision; không nhầm BSON Date milliseconds với nanoseconds.
- `BigDecimal` được lưu dưới `Decimal128` hoặc representation đã thiết kế, không tự động chuyển sang double gây sai tiền.
- `UUID` dùng representation/codec được cấu hình nhất quán khi đọc/ghi; test với legacy records nếu migration.
- Nested arrays/documents, `null` vs missing fields, schemaVersion cũ/mới.
- Partial update `$set("customer.name",...)` khác thay toàn bộ `customer`.
- Query collation, partial/multikey indexes và `explain` trên fixture đủ lớn nếu cần.

Một vòng round-trip `writeJavaPOJO → readSamePOJO` có thể che việc dùng cả hai phía cùng một codec sai. Để tăng tin cậy, inspect raw `Document` hoặc seed **literal expected BSON** độc lập với mapper khi cần kiểm tra contract định dạng.

## 8. MongoDB transaction test: Order + outbox trong cùng boundary

Một use case quan trọng: khi Order chuyển trạng thái, phải ghi event vào outbox trong **cùng MongoDB transaction** (nếu topology/driver/write concern hỗ trợ). Test phải tạo lỗi **sau bước đầu tiên nhưng trước commit**, rồi kiểm chứng cả hai không tồn tại/không đổi.

### 8.1. Java transaction integration

~~~java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import java.util.UUID;
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

MongoCollection<Document> orders =
    client.getDatabase("commerce_test")
          .getCollection("tx_orders_it");
MongoCollection<Document> outbox =
    client.getDatabase("commerce_test")
          .getCollection("tx_outbox_it");

String orderId = "O-tx-" + UUID.randomUUID();
orders.insertOne(new Document("orderId", orderId)
    .append("tenantId", "t-A")
    .append("status", "NEW")
    .append("version", 0L));

try (ClientSession session = client.startSession()) {
    session.startTransaction();
    try {
        orders.updateOne(session,
            and(eq("tenantId", "t-A"), eq("orderId", orderId)),
            combine(set("status", "PAID"),
                    inc("version", 1L)));

        outbox.insertOne(session,
            new Document("operationId", "op-" + orderId)
                .append("tenantId", "t-A")
                .append("orderId", orderId));

        // Bài kiểm thử rollback: giả lập lỗi trước commit.
        throw new IllegalStateException("INJECT_ROLLBACK");
    } catch (IllegalStateException expected) {
        session.abortTransaction();
    }
}

Document persisted = orders.find(eq("orderId", orderId)).first();
assertNotNull(persisted);
assertEquals("NEW", persisted.getString("status"));
assertEquals(0L, persisted.getLong("version"));
assertEquals(0L, outbox.countDocuments(
    eq("operationId", "op-" + orderId)));
~~~

Đây là **khung test rollback** chỉ minh họa phương thức driver; production test cần thử cả **commit thành công** với đúng transaction manager/session được ứng dụng dùng, và phải assert `matchedCount==1` trước khi insert outbox. Mỗi operation sử dụng cùng `ClientSession`. Nếu application gọi repository không truyền session/reactive transaction context, test này tự viết bằng driver vẫn pass nhưng code thật **chưa được kiểm chứng**.

### 8.2. Lỗi sau commit là trường hợp khác

~~~text
T1: client sends transaction commit
T2: server commits
T3: network drops before ACK
T4: client sees timeout / unknown commit outcome
~~~

Integration test rollback ở trên **không chứng minh** xử lý được T2–T4. Với unknown commit, phải có stable `operationId`/decision record, exact source reconciliation, idempotent retry và topology phù hợp để inject lỗi tại đúng thời điểm. Không coi `MongoSocketException` bất kỳ là bằng chứng transaction đã abort.

### 8.3. Transaction test cần đúng deployment topology

Một replica set một node giúp kiểm tra API/session/rollback. Muốn test election/replication lag/write concern majority, phải có nhiều replicas và fault injection với secondary/primary failure. Cần ghi rõ deployment có phải managed MongoDB, topology replica set/sharded, retryable writes, driver options và transaction timeouts không; không suy từ container một node sang production tất cả trường hợp.

## 9. Spring Data MongoDB integration: repository và mapping thật

Khi dùng Spring Data, integration test nên chạy **đúng repository implementation**:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.repository.MongoRepository;
import java.util.Optional;

@Document("orders")
record OrderEntity(
    @Id String id,
    String tenantId,
    String orderId,
    String status,
    long version
) {}

interface OrderMongoRepository
    extends MongoRepository<OrderEntity, String> {
    Optional<OrderEntity> findByTenantIdAndOrderId(
        String tenantId, String orderId);
}
~~~

Trong Spring Boot test:

~~~java
import org.springframework.beans.factory.annotation.Autowired;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

@Autowired
OrderMongoRepository repository;

@Test
void persistsThroughSpringDataMapping() {
    OrderEntity saved = repository.save(
        new OrderEntity(null, "t-A", "O-101", "NEW", 0L));

    OrderEntity found = repository
        .findByTenantIdAndOrderId("t-A", "O-101")
        .orElseThrow();
    assertEquals(saved.id(), found.id());
    assertEquals("NEW", found.status());

    assertTrue(repository
        .findByTenantIdAndOrderId("t-B", "O-101")
        .isEmpty());
}
~~~

Hai snippets trên được đặt **trong files/classes test phù hợp** khi triển khai; đoạn thứ hai là method/field trong test class đã khai báo `@SpringBootTest` và container. Trong code dự án, `@DataMongoTest` có thể phù hợp cho test slice, nhưng nó không tự mang toàn bộ business service/security code; chọn test slice/full context theo contract. Đừng để Spring Data auto-index-creation tùy tiện dưới principal đọc/ghi production: DDL thuộc migration riêng.

### 9.1. Reactive MongoDB phải được subscribe để thực thi

~~~java
import reactor.test.StepVerifier;
import reactor.core.publisher.Mono;

Mono<OrderEntity> read =
    reactiveRepository.findByTenantIdAndOrderId("t-A", "O-101");

StepVerifier.create(read)
    .expectNextMatches(entity ->
        "O-101".equals(entity.orderId()))
    .verifyComplete();
~~~

Nếu chưa có fixture Order, test sẽ fail đúng lý do data missing. **Tạo `Mono` không đồng nghĩa network request đã chạy**, nên assertion chỉ kiểm tra publisher object không chứng minh database. Với transaction reactive, dùng `ReactiveMongoTransactionManager`/`TransactionalOperator` đúng context; đừng gọi `.block()` trong WebFlux event loop hoặc tự `subscribe()` bên trong service làm tác vụ chạy ngoài transaction boundary.

## 10. Redis GenericContainer: GET/SET/TTL trên server thật

Redis Testcontainers phổ biến với `GenericContainer` chạy image Redis phù hợp. Vì Redis có thể vận hành theo standalone, Sentinel, Cluster, ACL và persistence khác nhau, **một standalone container chỉ chứng minh hành vi của standalone**. Để kiểm tra `GET`, `SET NX`, `EXPIRE`, TTL và simple Lua thì standalone thường đủ; để kiểm tra failover/cluster slots cần topology riêng.

### 10.1. Java Lettuce cùng mapped port

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import static org.junit.jupiter.api.Assertions.*;
import java.util.UUID;

@Testcontainers
class RedisCacheIT {
    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @Test
    void keyIsReadableAndScopedToOneTenant() {
        RedisURI uri = RedisURI.Builder
            .redis(REDIS.getHost(), REDIS.getMappedPort(6379))
            .build();

        try (RedisClient client = RedisClient.create(uri);
             StatefulRedisConnection<String, String> conn =
                 client.connect()) {
            RedisCommands<String, String> redis = conn.sync();

            String suffix = UUID.randomUUID().toString();
            String keyA = "test:t-A:order:" + suffix;
            String keyB = "test:t-B:order:" + suffix;

            assertEquals("OK", redis.set(keyA, "READY"));
            assertEquals("READY", redis.get(keyA));
            assertNull(redis.get(keyB));
        }
    }
}
~~~

Lettuce `RedisClient` và connection ở đây được đóng sau test; production thường giữ RedisClient/connection theo application lifecycle. Dùng unique keys cho từng test để tránh ghi đè dữ liệu test khác. `redis.get(keyB)==null` chứng minh **key B không có** trong Redis này; nó chưa chứng minh nguồn MongoDB không có Order B, và chưa kiểm tra principal người dùng có được phép truy cập tenant B.

### 10.2. Key hết hạn không nên test bằng sleep cố định

~~~java
import java.time.Duration;
import java.util.UUID;
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

String key = "test:ttl:" + UUID.randomUUID();
assertEquals("OK", redis.setex(key, 2, "cached"));
assertEquals("cached", redis.get(key));
assertTrue(redis.ttl(key) >= 0);

await()
    .atMost(Duration.ofSeconds(6))
    .pollInterval(Duration.ofMillis(100))
    .until(() -> redis.get(key) == null);
~~~

Đoạn trên thuộc một method có `redis` đã mở, chỉ minh họa thời gian TTL. `Awaitility` chờ điều kiện xảy ra trong giới hạn và tránh một `Thread.sleep(2500)` vừa chậm vừa dễ flaky. Redis TTL dùng đồng hồ server; CI chịu scheduling/network jitter. Không assert key phải biến mất **đúng** giây thứ hai trên laptop hoặc CI; kiểm tra hợp đồng “sau một khoảng đủ, key không còn”.

### 10.3. `SET NX` và retry cùng key

~~~java
import io.lettuce.core.SetArgs;
import static org.junit.jupiter.api.Assertions.*;

String key = "test:dedup:operation-123";
String first = redis.set(
    key, "sha256:AAA", SetArgs.Builder.nx().ex(60));
String second = redis.set(
    key, "sha256:AAA", SetArgs.Builder.nx().ex(60));

assertEquals("OK", first);
assertNull(second);  // NX không gán lại giá trị đã tồn tại.
assertEquals("sha256:AAA", redis.get(key));
~~~

**Chỉ một `SET NX`** không bảo đảm source-of-truth MongoDB Order đã commit: nếu ghi marker Redis xong process crash trước MongoDB write, lần retry sẽ nghĩ “đã áp dụng” dù source chưa được ghi. Test đúng cho **idempotency nghiệp vụ** cần marker/decision record và mutation trong atomicity boundary phù hợp hoặc thiết kế recovery, không chỉ Redis SET NX.

### 10.4. Redis nil khác error

Test phải riêng:

- `GET` key chưa có → trả null/nil theo Lettuce API; có thể fallback source theo cache policy.
- `GET` khi Redis tắt/network timeout → driver exception hoặc publisher error; **không phải cache miss** nếu policy không quy định.
- `GET` với ACL không cho phép → `NOPERM`; không tự đọc bằng admin.
- `SET` với invalid data hoặc type conflict → command error; không nên retry vô hạn.

Với cache thuần, có thể fallback MongoDB khi Redis timeout; nhưng khi Redis giữ authorization/rate limit/quota critical thì cần threat model fail-open/fail-closed riêng.

## 11. Redis Lua, pipeline, Streams và concurrency tests

### 11.1. Pipeline không bảo đảm all-or-nothing

Một integration test có thể gửi nhiều commands qua Lettuce pipeline, thu từng `RedisFuture` và assert mỗi reply. Nhưng nếu connection mất sau flush, một số commands có thể đã chạy trên Redis dù futures không trả về. Đừng viết:

~~~java
try {
    sendRedisPipeline(commands);
} catch (Exception timeout) {
    sendRedisPipeline(commands); // Không an toàn cho INCR.
}
~~~

Nếu pipeline chỉ `SET` cùng deterministic key/value, replay có thể giữ giá trị cuối; nếu có `INCR` hoặc `XADD *`, replay có thể tạo side effects trùng. Integration test phải xác minh **đúng số lần tăng counter/stream entries**, không chỉ số futures hoàn tất.

### 11.2. Atomic Lua dedupe + effect trong một Redis instance

Một script minh họa atomic decision bên trong Redis:

~~~lua
-- KEYS[1]: marker hash, KEYS[2]: counter
-- ARGV[1]: operationId, ARGV[2]: payloadHash
-- ARGV[3]: integer delta trong range nhỏ hợp lệ
local old = redis.call('HGET', KEYS[1], ARGV[1])
if old then
    if old == ARGV[2] then return 'ALREADY' end
    return 'CONFLICT'
end

local delta = tonumber(ARGV[3])
if not delta or delta ~= math.floor(delta) or
   delta < 1 or delta > 100 then
    return 'INVALID'
end

local current = tonumber(redis.call('GET', KEYS[2]) or '0')
if not current or current < 0 or current > 1000000000 then
    return 'INVALID_COUNTER'
end

redis.call('HSET', KEYS[1], ARGV[1], ARGV[2])
redis.call('INCRBY', KEYS[2], delta)
return 'APPLIED'
~~~

Test nên chạy script hai lần **cùng operation ID/hash** và assert counter chỉ tăng một lần, chạy lần ba với hash khác và assert `CONFLICT`. Chạy hai Java workers cùng ID để kiểm tra atomicity khi requests đua nhau. Script này chỉ mô tả một invariant **trong một Redis server/shard**, không có atomic commit với MongoDB. Với Lua, lỗi sau mutation **không tự rollback** các changes trước đó, nên cần validate kiểu keys/delta và các preconditions đủ để thao tác sau không lỗi. Ví dụ còn phải bảo đảm counter key có kiểu string chứa integer hợp lệ (không phải list), marker key đúng kiểu hash, overflow và durability/TTL/replication theo thiết kế.

### 11.3. Đối chiếu state sau khi replay

~~~text
attempt #1: op-123, digest=AAA -> APPLIED, counter = 5
attempt #2: op-123, digest=AAA -> ALREADY, counter = 5
attempt #3: op-123, digest=BBB -> CONFLICT, counter = 5
~~~

Đây là **expected outcomes** cho một test nếu counter khởi đầu bằng 0 và delta=5. Không được coi `ALREADY` là success nếu payloadHash khác; cùng ID nhưng nội dung mới là conflict. TTL của marker phải vượt replay window hoặc source có receipt bền khác.

### 11.4. Redis Streams: redelivery sau ACK chưa tới

Trong test:

1. `XADD` event có stable `operationId`.
2. Worker đọc từ consumer group.
3. Worker ghi MongoDB/order history theo operation ID.
4. Test cố ý **không XACK** sau khi target write thành công.
5. Consumer khác claim/replay pending entry theo cơ chế Streams phù hợp.
6. Assert target không có bản ghi hoặc business effect thứ hai.
7. ACK sau khi đã có evidence target applied.

Tránh nhầm **Redis stream entry ID** với **business operation ID**. Gửi lại `XADD *` có thể tạo stream entry ID mới; consumer idempotency cần stable ID trong payload, không dựa duy nhất vào entry ID nếu producer gửi lại logical event.

### 11.5. Redis Cluster và ACL không được mặc định từ standalone

Thêm những suites chuyên biệt khi production sử dụng:

- Redis Cluster: multi-key Lua/transaction với hash slots, redirections, failover, hot keys.
- Redis Sentinel/replication: reconnect/replica lag, lost ACK/durability behavior.
- ACL: reader `GET` được phép; `SET`/`FLUSHALL` và key khác namespace bị `NOPERM`.
- TLS/auth: client thực xác thực server, credential rotation không bị fallback default admin.

Generic RedisContainer không bật các chính sách này tự động. Nếu test chạy dưới default user không password và pass, nó **không chứng minh** role read-only hoặc TLS của production đúng.

## 12. Spring Data Redis integration: codec, TTL và key namespace

Khi ứng dụng dùng `RedisTemplate`/`ReactiveRedisTemplate`, integration test nên **gọi đúng bean/configuration** (serializer cho String/JSON/bytes, TTL, prefix) thay vì tạo riêng Lettuce connection chỉ để test một lệnh GET.

~~~java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import java.time.Duration;
import java.util.UUID;
import static org.junit.jupiter.api.Assertions.*;

@Autowired
StringRedisTemplate template;

@Test
void serializesOrderCacheKeyConsistently() {
    String key = "it:t-A:orders:" + UUID.randomUUID();
    template.opsForValue().set(
        key, "READY", Duration.ofMinutes(5));

    assertEquals("READY",
        template.opsForValue().get(key));
    assertTrue(Boolean.TRUE.equals(template.hasKey(key)));

    template.delete(key); // chỉ dọn key test này.
}
~~~

Trong Spring Boot 3.x, mapping cho Redis thường là `spring.data.redis.host` và `spring.data.redis.port`. Với static `GenericContainer`:

~~~java
@DynamicPropertySource
static void redisProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.data.redis.host", REDIS::getHost);
    registry.add("spring.data.redis.port",
        () -> REDIS.getMappedPort(6379));
}
~~~

Đây là **các đoạn đặt trong test class có annotations/imports tương ứng**. Nếu Redis service được cấu hình ACL/password, TLS hoặc Redis Cluster, dùng properties phù hợp để Testcontainers phản ánh đúng settings; không chỉ sửa host/port rồi coi đã test production config.

### 12.1. Serializer mismatch thường chỉ lộ trong integration

Một `RedisTemplate<String, Object>` sử dụng JDK serialization có thể tạo bytes/key khác một service dùng JSON/String serializer. Hai services cùng nói key `orders:t-A:O-101` nhưng không đọc được giá trị của nhau. Test cross-adapter: writer dùng chính serializer production, reader dùng chính adapter production; inspect key type và payload schemaVersion nếu cần, không chỉ round-trip cùng một template.

### 12.2. Cache miss không được ghi đè quyền

Nếu Redis entry `OrderSummary` chứa tenantId t-A nhưng HTTP actor thuộc t-B, cache hit không được bypass authorization. Integration test nên có **same orderId, different tenant keys**, Redis hit cũ với ACL đã đổi và fallback MongoDB bị lỗi; policy phải quyết định fail closed khi không có nguồn quyền đáng tin.

## 13. CassandraContainer: thiết lập keyspace, table và CqlSession thật

Apache Cassandra có startup/cluster initialization tương đối nặng. Khi test chỉ driver mapping và CQL trong một data center đơn node, `CassandraContainer` là một lựa chọn thực tế; khi test quorum, node loss, multi-DC consistency, repair hoặc partition failure, **một container không đủ**. Chọn topology dựa trên yêu cầu chính xác.

### 13.1. CqlSession kết nối qua mapped contact point

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class CassandraHistoryIT {
    @Container
    static final CassandraContainer<?> CASSANDRA =
        new CassandraContainer<>(
            DockerImageName.parse("cassandra:4.1"));

    @Test
    void createsSchemaAndExecutesCql() {
        try (CqlSession session = CqlSession.builder()
            .addContactPoint(CASSANDRA.getContactPoint())
            .withLocalDatacenter(
                CASSANDRA.getLocalDatacenter())
            .build()) {

            session.execute("""
                CREATE KEYSPACE IF NOT EXISTS commerce_it
                WITH replication = {
                  'class': 'SimpleStrategy',
                  'replication_factor': 1
                }
                """);

            session.execute("""
                CREATE TABLE IF NOT EXISTS
                    commerce_it.order_events (
                  tenant_id text,
                  order_id text,
                  event_id text,
                  payload_hash text,
                  created_at timestamp,
                  PRIMARY KEY (
                    (tenant_id, order_id),
                    event_id
                  )
                )
                """);

            // Metadata có thể được refresh bất đồng bộ
            // sau CQL DDL; đợi rõ keyspace có trong metadata.
            org.awaitility.Awaitility.await()
                .atMost(java.time.Duration.ofSeconds(10))
                .until(() -> session.getMetadata()
                    .getKeyspace("commerce_it")
                    .isPresent());
        }
    }
}
~~~

`SimpleStrategy/replication_factor=1` chỉ dành cho **test một node**, không phải khuyến nghị production multi-DC. Khi setup schema CQL, **metadata có thể chưa cập nhật tức thì** ở mọi node/driver cache; test robust có thể dùng `await` cho metadata hoặc thực hiện một query xác nhận table ready sau schema agreement. Không đặt authentication/authorization disabled của default image làm bằng chứng rằng production Cassandra RBAC đúng.

### 13.2. Schema phục vụ đúng truy vấn

Fixture:

~~~sql
CREATE TABLE IF NOT EXISTS commerce_it.order_events (
    tenant_id text,
    order_id text,
    event_id text,
    payload_hash text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id), event_id)
);
~~~

Ví dụ truy vấn có full partition key:

~~~sql
SELECT event_id, payload_hash, created_at
FROM commerce_it.order_events
WHERE tenant_id = ?
  AND order_id = ?;
~~~

CQL `WHERE event_id=?` không có `tenant_id/order_id` không là query phục vụ table này theo mặc định; thêm `ALLOW FILTERING` để test “pass” có thể che vấn đề data model. Tạo một **negative test** cho query không được hỗ trợ và một positive test cho query có full partition key. Test query với tenant B phải không trả data tenant A, kể cả có cùng `order_id`.

### 13.3. Prepared statement và binding thật

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;

PreparedStatement insert = session.prepare("""
    INSERT INTO commerce_it.order_events (
      tenant_id, order_id, event_id, payload_hash,
      created_at
    ) VALUES (?, ?, ?, ?, ?)
    """);

BoundStatement write = insert.bind(
    "t-A", "O-101", "event-001", "sha256:AAA",
    Instant.parse("2026-11-01T10:00:00Z"));
session.execute(write);

PreparedStatement select = session.prepare("""
    SELECT event_id, payload_hash
    FROM commerce_it.order_events
    WHERE tenant_id=? AND order_id=?
    """);

Row row = session.execute(
    select.bind("t-A", "O-101")).one();
assertNotNull(row);
assertEquals("event-001", row.getString("event_id"));
assertEquals("sha256:AAA", row.getString("payload_hash"));
~~~

Đoạn này thuộc một test method có `session` đang sống và schema đã chuẩn bị. Test thêm `null`/missing fields, compatibility codec, Java `Instant` precision và serialization của collection/map/UDT nếu ứng dụng dùng. Với Cassandra, upsert vào cùng primary key có thể thay giá trị columns, **không tự là unique insert-if-absent**, nên cần LWT nếu hợp đồng yêu cầu ngăn overwrite.

## 14. Cassandra LWT: kiểm tra `IF NOT EXISTS` và failure cases

Khi dùng conditional insert, CQL trả một row chứa `[applied]`. Test hai attempts cùng full key:

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import static org.junit.jupiter.api.Assertions.*;

PreparedStatement conditional = session.prepare("""
    INSERT INTO commerce_it.order_events (
      tenant_id, order_id, event_id,
      payload_hash, created_at
    ) VALUES (?, ?, ?, ?, ?)
    IF NOT EXISTS
    """);

var stableTime =
    Instant.parse("2026-11-01T10:00:00Z");

Row first = session.execute(conditional.bind(
    "t-A", "O-101", "event-lwt-001",
    "sha256:AAA", stableTime)).one();
assertNotNull(first);
assertTrue(first.getBoolean("[applied]"));

Row second = session.execute(conditional.bind(
    "t-A", "O-101", "event-lwt-001",
    "sha256:AAA", stableTime)).one();
assertNotNull(second);
assertFalse(second.getBoolean("[applied]"));
~~~

Ở attempt thứ hai, `[applied]=false` có thể là **idempotent replay** nếu row đã tồn tại với payload hash tương ứng. Đọc theo full primary key (và consistency phù hợp với protocol) rồi so hash. Nếu cùng `eventId` nhưng payload hash khác, trả **ID_REUSE_CONFLICT**, không coi như success. Đừng test “second false” rồi bỏ qua payload.

### 14.1. LWT và concurrency

~~~text
Worker A                 Worker B
  INSERT IF NOT EXISTS     INSERT IF NOT EXISTS
           \              /
             same full PK
                  |
       one applies, other sees existing
~~~

Trong một cluster ổn định, hai LWT operations cạnh tranh trên cùng primary key được điều phối theo cơ chế conditional write. Test nên dùng barrier/latch cho hai workers, assert chỉ một value hiện tại và các outcomes có thể được đối soát. Một attempt có thể timeout hoặc trả lỗi transient do contention; nếu vậy **không tự assert đó là rollback** mà đọc source theo consistency phù hợp.

### 14.2. Multi-node consistency không thể suy từ một node

Với một node và replication factor 1, `ONE`, `QUORUM` hoặc `LOCAL_QUORUM` không cho bạn sự khác biệt meaningful về replica failures. Để test quorum semantics, phải dùng cluster nhiều nodes/replicas và tiêm sự cố. Cần hiểu cả `serial consistency` của LWT và regular consistency của đọc; `QUORUM` không là một chức năng security.

### 14.3. Cassandra counter không được retry mù

~~~sql
UPDATE commerce.order_counters
SET event_count = event_count + 1
WHERE tenant_id='t-A' AND order_id='O-101';
~~~

Counter mutations không idempotent theo mặc định. Một timeout sau commit có thể dẫn tới tăng lần thứ hai khi retry. Integration test nên cố ý gửi lại và chứng minh nguy cơ; nếu cần “đếm event đúng một lần”, dùng event ID/immutable rows và aggregation hoặc một decision protocol phù hợp, không chỉ bật driver retry trên counter.

### 14.4. Cassandra timestamps, TTL và tombstones

Test:

- CQL `USING TTL` và reads sau expiry với thời gian chờ bounded.
- Update cùng PK nhưng timestamp khác: field overwrite semantics theo Cassandra, không giống MongoDB `$setOnInsert`.
- Delete tạo tombstones; một query có thể chậm dù chỉ trả ít rows.
- Mixed schema versions có field mới optional, đọc không lỗi.
- Đúng row partition key khi hàng triệu events cùng tenant/hot order.

Chỉ có một test “INSERT rồi SELECT được” là chưa đủ để kết luận Cassandra data model bền dưới TTL/tombstone/write skew.

## 15. Cassandra paging và asynchronous execution

Cassandra driver có page fetching; application không được giả định một query trả hết mọi rows trong page đầu. Test phải tạo nhiều hơn page size và kiểm tra **đủ, không mất/trùng, không làm vô hạn**.

### 15.1. Đồng bộ, nhiều pages

~~~java
import java.util.HashSet;
import java.util.Set;
import com.datastax.oss.driver.api.core.cql.Row;

var statement = select.bind("t-A", "O-many-events")
    .setPageSize(2);

Set<String> eventIds = new HashSet<>();
for (Row row : session.execute(statement)) {
    assertTrue(eventIds.add(row.getString("event_id")),
        "Duplicate event in iterator");
}
assertEquals(8, eventIds.size()); // fixture seed 8 events.
~~~

Sync `ResultSet` iterator có thể fetch page sau khi cần; nếu test chỉ gọi `result.currentPage()` trên async result hoặc `one()` với nhiều rows, nó không chứng minh pagination đúng. Test data phải được seeded đúng 8 unique events **trước** assertion và không bị thay đổi giữa pages.

### 15.2. AsyncResultSet: page đầu không là toàn bộ kết quả

~~~java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletionStage;

CompletionStage<AsyncResultSet> stage =
    session.executeAsync(statement);

// Ví dụ đặt trong test method "throws Exception":
List<String> received = stage
    .thenCompose(firstPage ->
        collectPages(firstPage, new ArrayList<>()))
    .toCompletableFuture()
    .get(10, java.util.concurrent.TimeUnit.SECONDS);

assertEquals(8, received.size());
assertEquals(8, new java.util.HashSet<>(received).size());

static CompletionStage<List<String>> collectPages(
        AsyncResultSet page, List<String> acc) {

    for (Row row : page.currentPage()) {
        acc.add(row.getString("event_id"));
    }
    if (!page.hasMorePages()) {
        return java.util.concurrent.CompletableFuture
            .completedFuture(acc);
    }
    return page.fetchNextPage()
        .thenCompose(next -> collectPages(next, acc));
}
~~~

Đây là ví dụ **sử dụng async API** của Cassandra Java Driver 4.x; code test thực phải await `CompletionStage` với **deadline rõ** rồi assert size/unique values, không bỏ stage rồi cho rằng đã đọc xong. Với hàng triệu rows, không thu vào `ArrayList` vô hạn: xử lý từng page theo stream/sink bounded. Đừng chạy blocking `get()`/`join()` ngay trên WebFlux event loop.

### 15.3. Thứ tự paging và dữ liệu biến đổi

Khi dữ liệu thay đổi giữa các pages, kết quả có thể phụ thuộc consistency, query và paging state. Test để xác minh hợp đồng cần seed dữ liệu ổn định hoặc thiết kế snapshot/event version. Không dùng Cassandra paging state như một cursor có thể áp bừa cho query parameters khác; paging state có thể chứa metadata cần bảo vệ và chịu hạn chế version/driver.

### 15.4. Test scale và tracing

Cassandra một node container sẽ cho thấy query correctness và paging cơ bản, nhưng không phản ánh network fan-out, repair, compaction, disk saturation, multi-DC/tombstones ở scale production. Dùng load/staging topology khi cần chứng minh partition width/index/selectivity; ghi rõ hạn chế môi trường đơn node.

## 16. Neo4jContainer: driver, Cypher và constraint trên graph thật

Neo4j graph tests cần kiểm tra query traversal, cardinality, uniqueness, transaction rollback và mapping object/relationships. Một in-memory graph fake khó mô phỏng đầy đủ Cypher planner, node uniqueness, relationship behavior và transaction retry. Testcontainers có module `Neo4jContainer` cho tests dùng server thật.

### 16.1. Kết nối Neo4j Java Driver

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import org.testcontainers.containers.Neo4jContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class Neo4jGraphIT {
    @Container
    static final Neo4jContainer<?> NEO4J =
        new Neo4jContainer<>(
            DockerImageName.parse("neo4j:5.26"))
            .withAdminPassword("test-only-strong-password");

    @Test
    void matchesAnOrderByTenantAndId() {
        try (Driver driver = GraphDatabase.driver(
                 NEO4J.getBoltUrl(),
                 AuthTokens.basic(
                     "neo4j", NEO4J.getAdminPassword()));
             Session session = driver.session(
                 SessionConfig.forDatabase("neo4j"))) {

            session.executeWrite(tx -> {
                tx.run("""
                    MERGE (o:Order {
                      tenantId: $tenantId, orderId: $orderId
                    })
                    ON CREATE SET o.status = 'NEW'
                    """,
                    Map.of("tenantId", "t-A",
                           "orderId", "O-101")).consume();
                return null;
            });

            String status = session.executeRead(tx ->
                tx.run("""
                    MATCH (o:Order {
                      tenantId: $tenantId, orderId: $orderId
                    })
                    RETURN o.status AS status
                    """,
                    Map.of("tenantId", "t-A",
                           "orderId", "O-101"))
                .single().get("status").asString());

            assertEquals("NEW", status);
        }
    }
}
~~~

Password trong ví dụ là **credential lab ephemeral**, không dùng trong source code production hay shared clusters. Neo4j image/driver phiên bản cần tương thích; Neo4j 5.x syntax/edition khác 4.x/6.x. Nếu test instance có dữ liệu cũ do reusable containers, `MERGE` có thể mask setup lỗi; dùng ephemeral instance hoặc unique fixture IDs.

### 16.2. Cấu hình Spring Boot Neo4j

~~~java
@DynamicPropertySource
static void neo4jProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.neo4j.uri", NEO4J::getBoltUrl);
    registry.add("spring.neo4j.authentication.username",
        () -> "neo4j");
    registry.add("spring.neo4j.authentication.password",
        NEO4J::getAdminPassword);
}
~~~

Đây là method thuộc Spring Boot `@SpringBootTest` class dùng `Neo4jContainer`, với imports Spring `DynamicPropertyRegistry`/`DynamicPropertySource` tương ứng. Không publish test database password vào build output/trace; một principal admin lab có thể phù hợp cho **schema bootstrap**, nhưng cần chạy thêm suite dùng **restricted reader/writer roles** nếu production dựa vào RBAC.

## 17. Neo4j: unique node identity, MERGE và concurrency

### 17.1. Constraint phải được tạo trước khi kiểm tra uniqueness

~~~cypher
CREATE CONSTRAINT order_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
~~~

Những assertions cần có:

1. Chạy migration tạo constraint thành công trên clean test graph.
2. `MERGE` cùng tuple hai lần không tạo node thứ hai.
3. `CREATE` node thứ hai với cùng tuple bị lỗi uniqueness.
4. Tuple cùng `orderId` nhưng khác tenant vẫn được phép nếu composite constraint là business invariant.
5. Hai writers đồng thời không tạo hai nodes dưới cùng identity.

### 17.2. Dùng Java driver để kiểm tra kết quả

~~~java
import org.neo4j.driver.exceptions.ClientException;
import static org.junit.jupiter.api.Assertions.*;

session.executeWrite(tx -> {
    tx.run("""
        CREATE CONSTRAINT order_unique IF NOT EXISTS
        FOR (o:Order)
        REQUIRE (o.tenantId, o.orderId) IS UNIQUE
        """).consume();
    return null;
});

session.executeWrite(tx -> {
    tx.run("""
        CREATE (:Order {
          tenantId: 't-A', orderId: 'O-unique'
        })
        """).consume();
    return null;
});

assertThrows(ClientException.class, () ->
    session.executeWrite(tx -> {
        tx.run("""
            CREATE (:Order {
              tenantId: 't-A', orderId: 'O-unique'
            })
            """).consume();
        return null;
    })
);
~~~

Đây là snippet đặt **trong integration method với `session` được tạo**, dùng fixture ID riêng. `ClientException` có nhiều trường hợp lỗi; test robust nên xác minh **mã/nhóm Neo4j constraint violation** phù hợp với driver/server, không chỉ assert mọi ClientException đều đúng. Transaction callback phải không có side effects ngoài DB vì `executeWrite` có thể retry callback đối với transient errors.

### 17.3. Unique node chưa chắc ngăn duplicate relationships

~~~cypher
MATCH (o:Order {tenantId: 't-A', orderId: 'O-101'})
MATCH (c:Courier {tenantId: 't-A', courierId: 'C-3'})
CREATE (o)-[:ASSIGNED_TO]->(c);
~~~

Nếu chạy `CREATE` hai lần, graph có thể xuất hiện hai relationships cùng type/endpoints nếu không có cơ chế khác. Cần test graph count, constraints/domain rules, và dùng `MERGE` theo đúng pattern khi yêu cầu reuse; với invariant “mỗi Order chỉ có một Courier hiện tại” còn phải xử lý **đổi Courier và concurrent assignment**, không chỉ MERGE cùng một cặp nodes.

### 17.4. `MERGE` không sửa dữ liệu sai tenant

Test seed một Courier t-B và Order t-A, sau đó gọi service assignment t-A. Service phải từ chối liên kết cross-tenant. Một graph query chỉ lọc tenant ở Order rồi MATCH Courier theo ID có thể lộ/ghi sai. Neo4j role read/write có thể cấp quyền trên labels/graph nhưng **không tự hiểu business tenant** khi tenants cùng graph.

## 18. Neo4j: optional relationship khác root missing

Một lỗi thực tế: dùng `MATCH (Order)-[:ASSIGNED_TO]->(Courier)` khiến một Order không có Courier bị mất khỏi kết quả.

Query đúng khi Courier là optional:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[:ASSIGNED_TO]->(c:Courier {
  tenantId: $tenantId
})
RETURN o.orderId AS orderId,
       o.status AS status,
       c.courierId AS courierId;
~~~

### 18.1. Ba tình huống phải phân biệt

| Fixture | Kết quả dự kiến |
| --- | --- |
| Không có Order | Zero rows / domain NotFound |
| Có Order, chưa có Courier | Có Order với Courier nullable |
| Có Order, một Courier hợp lệ | Có Order và Courier ID |
| Có Order, hai Courier edges bất hợp lệ | Test phát hiện cardinality/invariant violation |
| Có Order t-A, edge tới Courier t-B | Không trả Courier t-B; log integrity issue |

### 18.2. Không chọn `single()` để che duplicate paths

Nếu một Order có hai `ASSIGNED_TO` relationships, Cypher có thể trả **hai rows**. Driver `Result.single()` thường báo lỗi khi có nhiều hơn một row, điều này có thể giúp phát hiện invariant violation. Đừng đổi thành `list().get(0)` trong production để bỏ qua lỗi cardinality; sửa graph state/constraints/query. Với optional list of Couriers hợp lệ theo domain, hãy map sang collection và test distinct/order semantics rõ.

### 18.3. Graph traversal phải được kiểm tra bằng graph thực

Ví dụ:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})-[:HAS_ITEM]->(i:Item)
RETURN i.sku
ORDER BY i.sku
LIMIT 20;
~~~

Integration tests cần seed 0,1,N edges, duplicate edges, nodes missing và tenant mismatch, rồi assert số rows, order và mapping. Với graph traversal sâu/super-node, bổ sung performance suite dùng `EXPLAIN`/`PROFILE`/DB Hits; một graph test vài nodes không chứng minh traversal scale.

## 19. Neo4j transactions, retry callback và error classification

### 19.1. Transaction commit/rollback

~~~java
import static org.junit.jupiter.api.Assertions.*;

assertThrows(IllegalStateException.class, () ->
    session.executeWrite(tx -> {
        tx.run("""
            CREATE (:ImportedEvent {
              tenantId: 't-A', eventId: 'evt-rollback'
            })
            """).consume();
        throw new IllegalStateException("INJECT_ROLLBACK");
    })
);

long count = session.executeRead(tx ->
    tx.run("""
        MATCH (e:ImportedEvent {
          tenantId: 't-A', eventId: 'evt-rollback'
        })
        RETURN count(e) AS n
        """).single().get("n").asLong());
assertEquals(0L, count);
~~~

Test này nên dùng **một fixture ID không tồn tại trước test**, sau đó gọi chính repository/service transaction manager của ứng dụng để tránh “test một lời gọi driver khác code production”. Neo4j managed transaction với callback ném lỗi trước commit phải rollback các changes thuộc transaction; nếu error xảy ra **sau commit nhưng trước ACK**, outcome có thể không xác định và cần reconcile.

### 19.2. `executeWrite` callback có thể được retry

Nếu driver tự retry transaction callback sau transient error, callback phải không phát email, gọi payment API, tăng Redis counter hoặc tạo record ngoài Neo4j bằng ID mới mà không có idempotency. Đặt side effects trong outbox/transaction protocol hoặc thao tác idempotent có ledger tại destination. Integration test có thể inject lỗi transient ở network/proxy; không giả định driver luôn retry được mọi lỗi.

### 19.3. Production cluster requirements

Một Neo4j Community container đủ cho CRUD/Cypher/constraint/transaction cơ bản. Nó **không chứng minh** cluster routing, causal chaining/bookmarks, read replica lag, Enterprise security fine-grained roles hoặc multi-db behavior nếu image/edition không hỗ trợ. Với những yêu cầu ấy, dùng topology test hoặc managed staging có quyền hạn chế, và kiểm tra version/edition rõ.

### 19.4. PROFILE không nên nằm trong mọi integration test

`PROFILE` chạy query thật; trên mutations nó có thể ghi dữ liệu. Dùng `EXPLAIN` cho plan không thực thi, `PROFILE` có chọn lọc với query chỉ đọc trên fixture kiểm soát. Đừng dùng kết quả 3 nodes để khẳng định performance graph 30 triệu relationships; đưa vào performance/load suite riêng.

## 20. Integration test liên kho: authority, outbox và projections

Khi một business operation chạm tới nhiều kho, integration test phải phân biệt **transaction nội bộ một kho** với **workflow phân tán không có transaction chung**.

~~~text
POST /orders/O-101/confirm
     |
     v
 MongoDB authoritative Order + outbox commit
     |
     +-- Redis OrderSummary cache
     +-- Cassandra OrderEvents history
     +-- Neo4j Order graph projection
     |
     v
 per-target durable receipts / checkpoints
~~~

Một thành công ở MongoDB không có nghĩa cả ba projections đã xong. Test phải có trạng thái riêng như `DECISION_APPLIED` và `PROJECTIONS_PENDING`, rồi assert eventual convergence nếu đó là hợp đồng.

### 20.1. Bài test có hai giai đoạn

**Giai đoạn 1 — decision**:

1. Gửi Order command với `tenantId,orderId,operationId` cố định.
2. Assert Order source đã chuyển state đúng version.
3. Assert outbox event cùng `operationId` được ghi trong transaction.
4. Chưa bắt buộc Redis/Cassandra/Neo4j trả dữ liệu mới nếu consumers chưa chạy.

**Giai đoạn 2 — projection**:

1. Chạy consumers qua outbox/event stream thật hoặc một test-driven dispatcher dùng cùng adapter thực.
2. Assert Redis cache đúng source version.
3. Assert Cassandra event history có đúng một row theo primary key.
4. Assert Neo4j event/Order graph không trùng node hoặc relationship.
5. Redeliver cùng event và assert **business effects không tăng lần thứ hai**.

### 20.2. Dùng Awaitility cho eventual consistency có deadline

~~~java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.UUID;

String operationId = "it-" + UUID.randomUUID();

// commandService / projections / dispatcher được inject
// từ application và dùng real-store clients.
commandService.confirm(
    "t-A", "O-101", operationId, 0L);

assertEquals("CONFIRMED",
    mongoAuthority.getStatus("t-A", "O-101"));
assertTrue(mongoOutbox.exists(operationId));

dispatcher.startOrTriggerPendingEvents();

await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        assertEquals("CONFIRMED",
            redisProjection.getStatus("t-A", "O-101"));
        assertEquals(1L,
            cassandraHistory.countEvent(operationId));
        assertEquals(1L,
            neo4jGraph.countImportedEvent(operationId));
    });
~~~

Đây là **khung kiểm thử ứng dụng**: các biến `commandService`, `mongoAuthority`, `dispatcher`, `redisProjection`, `cassandraHistory` và `neo4jGraph` là adapters thực do test harness triển khai/inject; không phải APIs của Testcontainers. `countEvent` trên Cassandra nên query bằng đúng partition key và event ID, **không phải scan toàn cluster**. `dispatcher` phải có cơ chế lifecycle/stop và thread cleanup để test không rò workers sang test khác.

Nếu test không thỏa điều kiện trong 20 giây, Awaitility báo failure; không tự biến điều đó thành kết luận “source write rollback”. Đọc logs/receipts, source version và target errors để phân loại pending, dead letter hoặc mismatched projection.

### 20.3. Phải test khi một đích thất bại

Tắt riêng Redis test instance hoặc inject Redis adapter lỗi, nhưng giữ MongoDB source hoạt động:

~~~text
MongoDB decision/outbox: APPLIED
Redis projection:          RETRYABLE_FAILED
Cassandra history:         APPLIED
Neo4j graph:               APPLIED
~~~

Sau khi Redis phục hồi, projector phải xử lý lại cùng `operationId`/source version, không tạo Order source mới và không làm Cassandra/Neo4j có duplicate. **Không thực hiện hard-coded “gọi lại command API” để sửa cache miss**.

### 20.4. At-least-once không có nghĩa business effects lặp

Ngay sau target write, giả lập worker crash **trước khi ACK/checkpoint**. Khi event được replay:

- MongoDB `operation_receipts` nhận ra cùng operation ID.
- Redis cập nhật idempotent theo key/version hoặc atomic dedupe.
- Cassandra history ghi theo stable event key, đối soát khi LWT `[applied]=false`.
- Neo4j `MERGE` + constraint reuse node; relationship invariant vẫn được kiểm tra.

Đo **số lần request được gửi** và **số lần business effect được áp dụng** riêng. Một test có 3 attempts và 1 effect là hợp lệ nếu policy cho phép at-least-once delivery và idempotency đúng.

## 21. Concurrency integration: không chỉ là mock hai threads

Race conditions thường không xuất hiện trong test chỉ chạy một request. Test phải tạo concurrent execution **chạm database thật**, với key/version contention, và assert postconditions sau khi toàn bộ futures hoàn tất.

### 21.1. Hai writers cùng phiên bản Order

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

CountDownLatch start = new CountDownLatch(1);
ExecutorService pool = Executors.newFixedThreadPool(2);

try {
    Future<Boolean> a = pool.submit(() -> {
        start.await();
        return orderWriter.transition(
            "t-A", "O-101", 0L, "RESERVED");
    });
    Future<Boolean> b = pool.submit(() -> {
        start.await();
        return orderWriter.transition(
            "t-A", "O-101", 0L, "RESERVED");
    });

    start.countDown();
    boolean firstWon = a.get(15, TimeUnit.SECONDS);
    boolean secondWon = b.get(15, TimeUnit.SECONDS);

    assertEquals(1,
        (firstWon ? 1 : 0) + (secondWon ? 1 : 0));
    assertEquals(1L,
        mongoAuthority.getVersion("t-A", "O-101"));
} finally {
    pool.shutdownNow();
}
~~~

**Điều kiện:** fixture Order ban đầu có `version=0` và `status=NEW`; `orderWriter.transition` là adapter thật dùng atomic filter `tenantId + orderId + expectedVersion + expectedStatus`; chỉ tăng version khi matched. Test dùng `CountDownLatch` để bắt đầu gần nhau nhưng **không đảm bảo commit đồng thời**; lặp nhiều lần, dùng fixture IDs khác nhau và fault hooks để tăng khả năng tìm race.

Nếu một future ném exception do connection/timeout, test không nên cứ assert “winner = 0” và gọi đó là CAS đúng. Cần phân loại transient failure, đọc source và điều tra. Không biến infrastructure error thành false/NotFound để che race.

### 21.2. Những race khác đáng thử

| Race | Expected invariant |
| --- | --- |
| Hai Mongo upserts cùng `(tenantId,eventId)` | Một immutable event; duplicate-key race được đối soát |
| Hai Redis Lua scripts cùng op ID | Counter tăng một lần, marker/hash nhất quán |
| Hai Cassandra LWT `IF NOT EXISTS` cùng key | Một logical row, payloadHash không bị overwrite |
| Hai Neo4j MERGE node identity | Một node dưới unique constraint |
| Hai workers claim cùng outbox item | Lease/fencing + target idempotency ngăn double effect |
| Hai writers assign Courier khác nhau | Domain cardinality/version conflict không cho hai current assignments |
| Retry event cũ sau event mới | Source/projection version không bị lùi |
| Read tenant A song song tenant B | Không shared mutable tenant state làm cross-tenant leak |

### 21.3. Idempotency test phải có payload mismatch

~~~text
Attempt 1: operationId=op-123, payloadHash=AAA -> APPLIED
Attempt 2: operationId=op-123, payloadHash=AAA -> ALREADY_APPLIED
Attempt 3: operationId=op-123, payloadHash=BBB -> CONFLICT
~~~

Nếu code chỉ kiểm tra operation ID tồn tại rồi coi payload mới là success, test phải fail. Đây là **semantic idempotency**, không thể chứng minh bằng mock `repository.exists=true` mà không xác minh hash/decision record tại source.

## 22. Fault injection: kiểm tra đúng thời điểm bị hỏng

“Stop database rồi mong request ném exception” chỉ test **database chưa tiếp nhận write**. Trường hợp khó hơn là write **đã commit** nhưng client **mất ACK**. Một thiết kế integration test cần mô tả timeline:

~~~text
T0 build request and operationId
T1 send request
T2 server receives request
T3 source applies/commits change
T4 server sends response
T5 client receives ACK
T6 app persists progress receipt/checkpoint
T7 broker ACK
~~~

### 22.1. Bảng kiểm chứng theo điểm lỗi

| Điểm lỗi | Điều cần xác minh | Sai lầm thường gặp |
| --- | --- | --- |
| Trước T1 | Request chưa gửi; có thể retry lần đầu | Gọi đó là commit ambiguity |
| T1–T3 | Outcome có thể unknown khi transport đứt | Khẳng định toàn batch chưa ghi |
| T3–T5 | **Commit có thể thành công, ACK mất** | Retry lệnh không idempotent mù |
| T5–T6 | Source đã ACK, checkpoint chưa ghi | Replay phải không tạo effect thứ hai |
| T6–T7 | Job DONE, broker chưa ACK | Consumer redelivery vẫn phải safe |
| Trong transaction trước commit | Rollback nếu transaction manager abort đúng | So sánh với lỗi sau commit |
| Replica/leader failover | Stale reads/unknown commit cần reconcile | Một replica trả missing = write failed |
| Một projection unavailable | Source vẫn authority, target pending | Gọi lại business command nguồn |

### 22.2. Toxiproxy và lỗi mạng

Testcontainers có hỗ trợ tích hợp với **Toxiproxy** để làm chậm, ngắt và khôi phục đường TCP. Một topology test:

~~~text
Java application/test
       |
       v
   Toxiproxy
       |
       v
   Testcontainer database
~~~

Khi cấu hình phải phân biệt **địa chỉ từ JVM host tới proxy**, **tên container trên shared Docker network**, và **địa chỉ database từ proxy**; không dùng `localhost` bên trong một container để trỏ tới container khác. Toxiproxy không tự bảo đảm ngắt ACK chính xác *sau commit*: cần thêm server-side failpoint hoặc một test hook tại ranh giới application để dựng tình huống deterministically, sau đó kiểm chứng bằng source read/operation receipt.

### 22.3. Test hook có thể tạo mất checkpoint xác định

Trong một integration-only test adapter:

~~~text
1. Call real MongoDB transaction:
   update Order + insert outbox.
2. Wait for transaction commit ACK.
3. Inject exception before progress ledger ACK.
4. Restart worker (new instance, same DB state).
5. Replay same operationId.
6. Assert exactly one Order decision and one outbox event.
~~~

Test này **không mô phỏng mất MongoDB commit ACK**, nhưng mô phỏng thực tế crash ở **giữa source commit và app checkpoint**, một failure mode quan trọng. Tách hai tests: (a) checkpoint crash đã commit chắc chắn, (b) unknown commit do network/failover, nếu có topology cho phép.

### 22.4. Timeout không chứng minh rollback

~~~java
assertThrows(TimeoutException.class,
    () -> runWriteWithVeryShortDeadline());

// Không được viết tiếp:
// assertNull(readOrder()); // giả định quá mạnh
~~~

Với một write bị timeout, sau đó đọc source theo stable operation ID và consistency policy; kết quả có thể applied, not applied hoặc chưa đủ bằng chứng. Test nên kiểm tra application trả `INDETERMINATE`/reconcile thay vì tự động xóa progress hoặc retry `INCR` lần hai.

### 22.5. Thử ngắt client trong reactive flows

Một WebFlux client cancel `Mono/Flux` trong lúc MongoDB query/Redis command/Neo4j transaction:

- Assert Publisher nhận cancellation/cleanup theo contract.
- Kiểm tra server cursor/connection/session được đóng hoặc reuse đúng.
- Không khẳng định cancel có thể undo write đã commit.
- Test subscription lại **không** tạo business effect thứ hai nếu operation phải idempotent.
- Với Cassandra pages/streaming, xác nhận app không fetch/unbounded-buffer toàn bộ rows sau khi downstream ngừng nhận.

Một test `StepVerifier.create(Mono.just(...))` không chứng minh driver non-blocking hay cleanup của database; phải test **source Publisher thực** ở tầng integration.

## 23. Isolation và fixture cleanup: tránh flaky tests do dùng chung dữ liệu

Lợi ích của containers là tạo được instance/namespace ngắn hạn, nhưng nếu tests chạy song song trên **cùng static container** thì dữ liệu và timing vẫn có thể va chạm. Những chiến lược:

| Chiến lược | Ưu điểm | Rủi ro/cần cân nhắc |
| --- | --- | --- |
| Container per test | Cô lập mạnh | Startup cost lớn, đặc biệt Cassandra |
| Container per class + unique keys | Nhanh và đủ cho nhiều tests | Shared schema/state trong class, cleanup |
| Shared container per suite | Giảm startup overhead | Phải cô lập namespace và quản lý Spring context cache |
| Database/keyspace riêng theo suite | Dễ xóa/quan sát | Schema migration, privileges/resource cost |
| Tenant/ID UUID riêng mỗi test | Ít collision | Có thể để lại data nếu cleanup lỗi |
| Snapshot/seed fixture | Reproducible dữ liệu | Drift giữa migrations, dễ che state leakage |

### 23.1. Unique IDs theo test

~~~java
String runId = UUID.randomUUID().toString();
String tenantId = "it-" + runId;
String orderId = "O-" + runId;
String redisKey = "it:orders:" + runId;
~~~

Ghi những IDs vào test report/trace ở mức được phép để điều tra, nhưng không dùng IDs thực của khách hàng. Nếu test cần same business ID cross-tenants, giữ orderId giống nhau nhưng tenant prefix khác và xác minh isolation.

### 23.2. Cleanup theo ownership

- MongoDB: xóa documents/collection chỉ thuộc fixture suite; không `dropDatabase` khi có suite khác dùng chung.
- Redis: `DEL` những keys test tạo; tránh `FLUSHALL`/`FLUSHDB` trên shared Redis.
- Cassandra: `TRUNCATE` table chuyên biệt khi suite sở hữu độc quyền; nếu shared keyspace, dùng unique partition keys/cleanup hiểu tombstones.
- Neo4j: `MATCH (n:TestLabel {runId:$id}) DETACH DELETE n` chỉ trên graph fixture; không `MATCH(n) DETACH DELETE n` trong shared database.

Để cleanup mạnh, dùng `try/finally`/JUnit `@AfterEach`; nếu cleanup fail phải báo, không nuốt exception rồi để test sau nhiễm dữ liệu. Khi container bị hủy sau class, vẫn tránh test depends-on-order trong một class.

### 23.3. Thận trọng với Spring context caching

Một `@SpringBootTest` context có thể được cache giữa test classes. Nếu context giữ `MongoClient` trỏ tới mapped port của container **đã dừng**, lớp test sau có thể kết nối nhầm port cũ. Chọn container lifecycle thống nhất với context lifecycle: một shared container cho context sống dài, hoặc tách contexts theo cấu hình/test slice; chỉ dùng `@DirtiesContext` khi thật sự cần, vì nó tăng thời gian suite.

### 23.4. Migration/setup phải deterministic

Một test không nên dựa vào test trước đã chạy `CREATE INDEX` hay seed node Customer. Dùng setup rõ:

~~~text
start container
    -> verify ready
    -> apply schema/index/constraint migration
    -> insert fixture
    -> execute system-under-test
    -> assert state
    -> cleanup fixture
~~~

Nếu migration chạy một lần/shared schema, ghi rõ test suite owner; không để thứ tự JUnit quyết định schema đã tồn tại hay chưa. Test idempotence của migration nên chạy riêng: apply hai lần có kết quả chấp nhận được, không mutate dữ liệu trái phép.

## 24. CI pipeline: phân tầng thời gian, tài nguyên và fail-fast

Một suite khởi động MongoDB + Redis + Cassandra + Neo4j có thể tốn CPU/RAM/IO và thời gian. Không nên đưa mọi topology/chaos tests vào mỗi lần chạy unit test; cũng không nên bỏ integration tests vì startup chậm. Thiết kế pipeline theo rủi ro và chi phí:

~~~text
Commit/PR:
  -> unit/property tests (fast)
  -> targeted integration tests (affected adapters)
  -> smoke contract tests for all 4 backends
  -> static/security checks

Merge/main:
  -> full integration suites with schema migrations
  -> concurrency & idempotency tests
  -> compatibility/version matrix as needed

Release/nightly:
  -> multi-node/topology tests
  -> failure injection & recovery
  -> representative load/performance baseline
  -> managed-service staging validations
~~~

### 24.1. Tag tests rõ ràng

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class MongoOrderRepositoryIT {
    @Test
    void readsFromRealMongoDB() {
        // Gọi adapter dùng container thật.
    }
}

@Tag("topology")
class CassandraMultiNodeIT {
    @Test
    void handlesReplicaLoss() {
        // Chỉ chạy trong cluster test đã provision.
    }
}
~~~

`@Tag` giúp build tool lọc loại test. Trong project lớn, một `integrationTest` source set/task riêng có thể rõ ràng hơn. Không cấu hình Gradle “include all” rồi lại coi một bài test đã skip vì thiếu Docker là PASS. Nếu môi trường CI bắt buộc phải có container runtime, thiếu Docker phải là **environment failure** để người vận hành nhận biết.

### 24.2. Pipeline điều kiện tiên quyết

Trước suite:

1. Kiểm tra Docker-compatible runtime được Testcontainers hỗ trợ.
2. Kiểm tra image registry, network policy, CPU/RAM/disk, quyền tạo container.
3. Ghi version/digest của database images và Java drivers.
4. Đảm bảo credentials là **test secrets**, không phải production passwords.
5. Khởi tạo schema qua migration version tương thích application code.
6. Seed deterministic fixtures, không tải nguyên production snapshot chứa PII.

Sau suite:

1. Xuất JUnit XML/test reports và logs đã redacted.
2. Dừng background projectors/threads/connection pools; để Testcontainers cleanup containers.
3. Thu metrics latency/pool/resource cho suite có mục tiêu performance.
4. Giữ thông tin seed/version/operation IDs để tái lập failures, không giữ raw sensitive records.
5. Fail pipeline nếu test contract thất bại; phân loại timeout do host thiếu tài nguyên riêng khỏi logic assertion.

### 24.3. Không chạy bốn database nặng đồng thời vô hạn

Cassandra và Neo4j có thể cần nhiều bộ nhớ. Nếu mỗi JUnit class tự khởi động bốn containers và CI chạy song song hàng chục forks, node CI sẽ CPU-starve/timeout không ổn định. Cân bằng:

- Chia suites theo backend.
- Giới hạn fork/concurrency cho integration tasks.
- Reuse container trong **một suite** với fixture namespace tách biệt.
- Cache image download nhưng không reuse data/credentials giữa unrelated jobs.
- Đặt resource requests/limits phù hợp với database runtime; đừng điều chỉnh xuống quá thấp rồi benchmark kết luận server chậm.

**Không dùng “thêm sleep” để chữa một CI bị starvation.** Điều tra waiting for health, pool, CPU, disk và test fixture isolation trước.

### 24.4. Matrix version và compatibility

Một test pass với MongoDB 7.x/Redis 7.x/Cassandra 4.x/Neo4j 5.x không tự chứng minh mọi version khác. Nếu application hỗ trợ nhiều versions, dùng compatibility matrix theo policy:

| Trường hợp | Matrix cần thiết |
| --- | --- |
| Driver patch upgrade | Current server + new driver, rollback driver |
| MongoDB server upgrade | Current & target versions, index/transactions/change streams |
| Redis 7 → Redis 8 | ACL/commands/serialization/Query Engine behavior theo deployment |
| Cassandra 4.x → 5.x | CQL schema, driver consistency/idempotency, optional SAI |
| Neo4j 5.x → 6.x | Cypher syntax, constraints, RBAC, protocol/driver compatibility |
| Spring Boot upgrades | Property binding, ServiceConnection, Data module/autoconfig |

Version names chỉ là ví dụ các **nhánh cần cân nhắc**, không khẳng định deployment cụ thể đang hỗ trợ một ma trận như vậy. Test theo hỗ trợ chính thức của vendor và khả năng build thực của dự án, không mở rộng vô hạn.

## 25. Kiểm thử quyền, TLS, network policy và dữ liệu tenant

Testcontainers mặc định thường dùng đường nối thuận tiện cho developer. Nhưng production có database ACL/RBAC, TLS, user roles, network restrictions và secret rotation. Một read-only Java service kết nối được vào một Redis/Mongo test container với tài khoản admin **không chứng minh security config production hoạt động**.

### 25.1. Positive và negative permission tests

| Principal | Positive test | Negative test |
| --- | --- | --- |
| MongoDB reader | `find` đúng collection | `insert/update/drop/createUser` bị Unauthorized |
| MongoDB writer | `find/insert/update` cần thiết | DDL và collection khác bị deny |
| Redis reader | `GET` namespace cho phép | `SET/FLUSHALL` hoặc key namespace khác bị NOPERM |
| Cassandra history writer | `SELECT/MODIFY` đúng table | `ALTER/DROP` hoặc table khác bị Unauthorized |
| Neo4j graph reader | MATCH đúng label/edge/property scope | SET/CREATE/DELETE và admin commands bị chặn |
| Migration account | DDL/backfill scoped theo job | DDL ngoài scope, credential bị revoke sau job |

Phải kiểm tra **lỗi thuộc authorization**, không phải query syntax error, connection refused hay object missing. Với MongoDB code `13 Unauthorized` và Redis `NOPERM`, phân loại theo driver/version; negative test không được chứa lệnh có khả năng phá dữ liệu thật nếu policy cấu hình sai.

### 25.2. Không kiểm thử thao tác phá hủy trên shared production

Một test cố gọi `DROP DATABASE` với reader rồi “mong bị từ chối” có thể xóa database thật nếu role sai. Chỉ làm trên database/container cô lập có dữ liệu giả, và guard môi trường. Dùng đúng principal test, kể cả khi setup/admin principal mạnh hơn chỉ được giữ trong fixture/migration setup.

### 25.3. TLS và identity phải được test theo topology tương ứng

Nếu production MongoDB/Redis/Cassandra/Neo4j yêu cầu TLS, tạo một suite có TLS và certificate verification phù hợp. **Đừng tắt hostname verification** chỉ để có test pass. Một client chạy không TLS trong Testcontainers không chứng minh production handshake thành công, nhất là khi có mTLS, CA rotation hoặc managed cloud endpoints.

### 25.4. Cross-tenant negative tests

~~~text
Seed:
  tenant A -> orderId O-101 -> total=100
  tenant B -> orderId O-101 -> total=900

Request:
  principal authorized for tenant A
  query orderId=O-101

Expect:
  returns tenant A value only
  never reveals tenant B amount or graph edges
~~~

Tạo fixture tương tự ở Redis keys, Cassandra composite partition key và Neo4j nodes/edges. Database service role trên collection/table **không tự là row-level tenant isolation**; kiểm thử cả service authorization và query scope.

### 25.5. Revoke/rotate credentials

Với test container/provisioned staging:

1. Tạo principal được hạn chế.
2. Kết nối và đọc/ghi trong phạm vi cho phép.
3. Rotate/revoke credentials.
4. Tạo **connection mới** bằng secret cũ: phải thất bại theo contract.
5. Kết nối mới bằng secret mới: chạy positive/negative tests.
6. Xem session/pool cũ có cần bị đóng/invalidated theo backend hay không.

Đổi secret trong secret manager không tự có nghĩa mọi TCP connections cũ đã hết quyền; test phải xem lifecycle thực.

## 26. Những phép đo đáng lưu lại khi integration test thất bại

Integration tests thất bại trên database thật thường khó chẩn đoán nếu chỉ biết “expected true but was false”. Nên lưu đủ bằng chứng:

| Nhóm | Bằng chứng |
| --- | --- |
| Môi trường | DB image/version, driver version, CI job, resource limits, topology |
| Container | Startup logs, readiness failures, mapped host/port (không kèm secret) |
| Query | Shape/operation name, selected CQL/Cypher type, execution plan khi phù hợp |
| Driver | Error class/code, retry count, pool wait, timeout/cancellation |
| Domain | Stable operation ID, expected version, tenant scope, state transition |
| Consistency | Write/read concerns, LWT `[applied]`, source version, projection lag |
| Concurrency | Seed, worker count, winning/losing outcomes, timestamps |
| Result | Exact postconditions từ source, không chỉ HTTP response |

### 26.1. Một failure report tốt

~~~text
Test: OrderConcurrencyIT.sameVersionOnlyOneWins
Database: MongoDB 7.x (single replica-set Testcontainer)
Driver: Java Sync Driver (version pinned by build)
Seed: tenant=t-A, order=it-abc, version=0
Concurrency: 2 writers, barrier release
Observed: both reported APPLIED
Source read: version=2
Expected: exactly one APPLIED, version=1
Suspected area: update filter omitted expectedVersion
Next action: inspect query + run isolated reproduction
~~~

Đây là **báo cáo lỗi giả định**. Nó nêu rõ backend state và probable cause, khác một stack trace “AssertionError” không có bối cảnh.

### 26.2. Tránh tạo báo cáo sai từ clock/scheduling

Một test TTL/CDC/eventual consistency có thể fail do CI quá tải hoặc timeout budget không hợp lý. Đừng tự tăng timeout vô hạn hay skip test; ghi p95 startup, queue wait, resource usage và failure classification. Với contract eventual consistency, dùng polling có giới hạn và định nghĩa SLA; nếu timeout vượt budget thật thì failure vẫn có ý nghĩa.

### 26.3. Metrics của performance suite khác correctness suite

Kiểm thử tích hợp ưu tiên **tính đúng, điều kiện cạnh tranh, error semantics**. Nó thường dùng dữ liệu nhỏ và môi trường container đơn node, nên thời gian từ các tests này **không phải benchmark production throughput/p99**. Khi đánh giá index, hot partitions, tombstones, graph expansion hoặc GC, dùng workload/dataset và topology lớn hơn, warmup và tài nguyên có kiểm soát.

## 27. Khi nào nên khởi động cả bốn containers trong một test?

Một test riêng `MongoOrderRepositoryIT` không cần chạy Redis/Cassandra/Neo4j; nhưng một workflow test **Order source → outbox → ba projections** có thể cần cả bốn databases. Tạo full topology **chỉ cho test có ranh giới nhiều kho**, không biến mỗi unit test thành full-stack boot.

### 27.1. Khởi tạo kết hợp bằng JUnit 5

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.containers.Neo4jContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class OrderProjectionTopologyIT {
    @Container
    static final MongoDBContainer MONGO =
        new MongoDBContainer("mongo:7.0");

    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @Container
    static final CassandraContainer<?> CASSANDRA =
        new CassandraContainer<>(
            DockerImageName.parse("cassandra:4.1"));

    @Container
    static final Neo4jContainer<?> NEO4J =
        new Neo4jContainer<>(
            DockerImageName.parse("neo4j:5.26"))
            .withAdminPassword("test-only-strong-password");

    @Test
    void storageTopologyIsStarted() {
        assertTrue(MONGO.isRunning());
        assertTrue(REDIS.isRunning());
        assertTrue(CASSANDRA.isRunning());
        assertTrue(NEO4J.isRunning());
    }
}
~~~

Đây chỉ là **test bootstrap topology**, chưa là application integration test hoàn chỉnh. Bước tiếp theo: cấp các mapped endpoints vào Spring/java clients, chạy schema migrations, seed Order + outbox, trigger consumers thật, assert target states và cleanup. Một test khởi động cả bốn containers chỉ để gọi `isRunning()` là quá đắt và gần như không kiểm chứng hành vi.

### 27.2. Spring Boot 3.x kết nối bốn backends

~~~java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@DynamicPropertySource
static void realStoreProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.data.mongodb.uri",
        MONGO::getReplicaSetUrl);

    registry.add("spring.data.redis.host", REDIS::getHost);
    registry.add("spring.data.redis.port",
        () -> REDIS.getMappedPort(6379));

    registry.add("spring.cassandra.contact-points",
        () -> CASSANDRA.getHost() + ":"
              + CASSANDRA.getMappedPort(9042));
    registry.add("spring.cassandra.local-datacenter",
        CASSANDRA::getLocalDatacenter);

    registry.add("spring.neo4j.uri", NEO4J::getBoltUrl);
    registry.add("spring.neo4j.authentication.username",
        () -> "neo4j");
    registry.add("spring.neo4j.authentication.password",
        NEO4J::getAdminPassword);
}
~~~

Đặt method trong một class `@SpringBootTest` có đúng bốn static `@Container`. Property names ở trên theo convention Spring Boot 3.x, có thể khác nếu project dùng config custom hoặc adapter độc lập; driver vẫn cần **keyspace/DB đã bootstrap**, TLS/credential policy và mapping đúng beans. Cassandra Spring session có thể đòi keyspace tồn tại **trước** ApplicationContext startup, vì vậy tổ chức schema provisioning/container init hoặc separate migration phase rõ, không giả định `@BeforeEach` chạy kịp trước context.

### 27.3. Chia sẻ network không thay mapped endpoints

Khi Java test process chạy trên host Docker, nối bằng `container.getHost()/getMappedPort()` thường phù hợp. Khi một **worker container** (ví dụ event dispatcher trong Docker) phải nói chuyện với database container khác, cần shared Docker network và network aliases; nó không thể dùng một mapped host port/`localhost` giống JVM host một cách tùy tiện. Thiết kế hai connection paths rõ, không truyền Docker internal name vào application chạy trên host mà không có DNS tương ứng.

### 27.4. Nếu dùng Kafka/broker còn phải tạo thêm container phù hợp

Workflow thật có thể gồm Kafka/RabbitMQ/Redis Streams. Khi test outbox publisher, để chứng minh **delivery/ACK/redelivery semantics**, cần nguồn message thật hoặc một test adapter có hợp đồng cụ thể; không thay broker bằng một `List<Event>` rồi tuyên bố đã test consumer group/partition ordering. Đổi lại, các tests business mapper có thể dùng fake broker để chạy nhanh. Nêu rõ lớp nào được test.

### 27.5. Không “mô phỏng production” chỉ vì có cùng bốn tên sản phẩm

Sự khác biệt có thể rất lớn:

~~~text
Local:
  MongoDB replica set 1 node
  Redis standalone no ACL
  Cassandra RF=1
  Neo4j Community single node

Production:
  MongoDB sharded/replica set 3+
  Redis Cluster/Sentinel with ACL/TLS
  Cassandra multi-DC with quorum policies
  Neo4j cluster with RBAC, routing
~~~

Local integration có thể hoàn toàn hợp lệ để kiểm tra **repository contracts và data mappings**. Nhưng muốn kết luận consistency, failover, encryption, network policy hoặc cloud-managed feature thì phải có test phù hợp **đúng topology**.

## 28. Những anti-pattern làm integration tests có vẻ xanh nhưng thiếu giá trị

### 28.1. “Mock repository đã pass nên không cần database”

Mocks kiểm tra interaction/logic, không xác minh syntax/query/index/transaction. Một query sai partition key vẫn pass nếu mock trả row. **Giải pháp:** ít nhất một test per access pattern với driver/server thật.

### 28.2. “Container chạy tức là adapter đúng”

`assertTrue(container.isRunning())` chỉ xác minh infrastructure startup. **Giải pháp:** gọi đúng application repository/DAO, assert returned value và actual database state, cùng negative/edge cases.

### 28.3. “Dùng Redis giả nên TTL chắc giống Redis thật”

In-memory map có thể khác TTL eviction, Lua, Streams, ACL và Redis type semantics. **Giải pháp:** Redis integration test với image tương ứng, còn fake dùng cho domain unit tests.

### 28.4. “Cassandra INSERT hai lần không có hai rows, vậy đúng once”

Cassandra INSERT cùng PK có thể upsert/overwrite payload, không phải chống duplicate event identity bằng LWT. **Giải pháp:** test `[applied]`, immutable hash, timeout ambiguity và source reconciliation.

### 28.5. “Neo4j MERGE ngăn mọi duplicate graph edges”

`MERGE` trên một pattern cụ thể không tự ngăn nhiều current assignments tới hai Courier khác nhau. **Giải pháp:** test graph cardinality/state machine/concurrency, constraints và version/locking protocol.

### 28.6. “Timeout nghĩa là write thất bại chắc chắn”

Server có thể commit rồi mới mất ACK. **Giải pháp:** giữ operation ID, read source/decision ledger, phân loại `INDETERMINATE`, không retry non-idempotent effects mù.

### 28.7. “Cứ Thread.sleep đủ lâu, eventual tests sẽ ổn”

Sleep có thể gây flaky/chậm, không có bounded SLA và không cung cấp lý do khi fail. **Giải pháp:** Awaitility/condition polling có timeout rõ, metrics, và test cả no-convergence case.

### 28.8. “Dọn toàn database giữa mỗi test là đơn giản”

Nếu container/test DB dùng chung, `FLUSHALL`/`DROP DATABASE`/`MATCH(n) DETACH DELETE n` có thể xóa fixture của test khác hoặc production nếu cấu hình sai. **Giải pháp:** unique namespace/ownership, schema per suite và safe cleanup.

### 28.9. “Test dưới admin principal thì sản phẩm cũng sẽ chạy”

Production thường dùng restricted roles. **Giải pháp:** positive/negative permission integration trên principal giống deployment thật, TLS/ACL topology phù hợp.

### 28.10. “Một node chứng minh quorum hoặc replica lag”

Không có đủ replicas để mô phỏng mạng phân tách, election hay read consistency multi-node. **Giải pháp:** topology-specific tests hoặc managed staging phù hợp.

### 28.11. “Mỗi class tự tạo đủ bốn databases”

Startup/resource cost và CI timeout cao, đặc biệt khi classes chạy song song. **Giải pháp:** component tests theo kho, full-stack tests chỉ cho workflows xuyên kho, có worker/resource budget.

### 28.12. “Chỉ so response API, không đọc source”

Một HTTP 200 có thể được trả trước khi write commit, hoặc từ cache stale. **Giải pháp:** assert source authoritative state/receipt, projection states theo freshness contract và business effects.

### 28.13. “Một test chạy được trên MongoDB 7 thì MongoDB 8 chắc đúng”

Server/driver/query planner/feature behavior có thể đổi. **Giải pháp:** version matrix theo compatibility policy, migration tests và release gates.

### 28.14. “Đặt retry vô hạn khi Docker startup chậm”

Retry vô hạn có thể biến CI treo và che infra problem. **Giải pháp:** health/readiness có timeout, proper resources, error-classification và reproducible logs.

### 28.15. “Chạy PROFILE/chaos trên production để test nhanh”

`PROFILE` có thể chạy mutation; chaos/drop/ACL tests có thể phá dữ liệu thật. **Giải pháp:** isolated test topology, approval, backup, scoped permissions và rollback.

## 29. Bài tập thực hành: xây test suite Java với bốn kho thật

### 29.1. Đề bài tổng hợp

Xây một module Java/Spring Boot thực hiện:

~~~text
POST  /orders
PATCH /orders/{id}/reserve
GET   /orders/{id}
GET   /orders/{id}/history
GET   /orders/{id}/courier

MongoDB: authoritative Order + outbox + receipt
Redis: OrderSummary cache with TTL
Cassandra: append-only OrderEvent history
Neo4j: Order -[:ASSIGNED_TO]-> Courier graph
~~~

Một event/command chứa:

~~~json
{
  "tenantId": "t-A",
  "operationId": "op-123",
  "orderId": "O-101",
  "expectedVersion": 0,
  "action": "RESERVE",
  "payloadHash": "sha256:canonical-value"
}
~~~

Đây là fixture minh họa; hash thực phải được tính từ canonical payload/semantics theo hợp đồng. **Không hardcode `payloadHash` giả như đây là digest của dữ liệu thật** khi đưa vào production. Người học phải thiết kế mapping Java, transaction boundary, per-store identities và tests phù hợp.

### 29.2. Nhiệm vụ A — setup Testcontainers

1. Cấu hình JUnit 5 + Testcontainers BOM/versions nhất quán.
2. Chạy `MongoDBContainer`, `GenericContainer` Redis, `CassandraContainer` và `Neo4jContainer` trong từng test suite hợp lý.
3. Lấy host/port qua APIs, không hardcode fixed localhost port.
4. Ghim image versions/digests được phê duyệt trong CI và ghi môi trường thử.
5. Tạo schema bằng migration: MongoDB unique index, Cassandra primary key table, Neo4j uniqueness constraint.
6. Chuẩn bị keys/test fixtures theo namespace cô lập; không dùng production data.
7. Xác minh readiness bằng query có ý nghĩa, không chỉ `isRunning()`.

**Tiêu chí:** test class chạy độc lập, không phụ thuộc class khác hoặc thứ tự JUnit.

### 29.3. Nhiệm vụ B — MongoDB

1. Test save/load Order qua repository thật với nested fields/Instant/Decimal128.
2. Test `tenantId + orderId` lookup và cross-tenant negative.
3. Test unique index từ chối duplicate tuple cùng tenant.
4. Test optimistic locking: hai updates cùng expectedVersion, chỉ một thắng.
5. Test transaction Order+outbox commit; inject exception trước commit và assert cả hai rollback.
6. Test retry cùng operation ID/payload hash là already applied.
7. Test cùng ID nhưng altered payload bị conflict.
8. Test unknown commit/lost checkpoint theo source decision record.

**Tiêu chí:** không có duplicate authoritative Order hoặc event, version không tăng hai lần và timeout không tự trở thành NotFound.

### 29.4. Nhiệm vụ C — Redis

1. Test `GET/SET` đúng scoped key namespace.
2. Test cache miss khác lỗi Redis unavailable.
3. Test TTL bằng Awaitility, không dùng sleep cứng một khoảng.
4. Test `SET NX`, cùng ID/hash và ID/hash mismatch.
5. Test atomic Lua operation cập nhật marker + counter đúng một lần.
6. Test pipeline write với failure, không replay `INCR` mù.
7. Test Streams redelivery sau target write nhưng trước `XACK`.
8. Nếu production có ACL, thêm reader/writer restricted user tests và `NOPERM`.

**Tiêu chí:** Redis outage không khiến Order source bị ghi thêm; cache stale được repair/invalidated theo policy.

### 29.5. Nhiệm vụ D — Cassandra

1. Tạo keyspace/table với partition key từ truy vấn cần hỗ trợ.
2. Test prepared CQL insert/query và type mapping.
3. Test `INSERT ... IF NOT EXISTS`: first `[applied]=true`, repeat false.
4. Test payload mismatch cùng full primary key bị phát hiện.
5. Test query sai partition key không được “sửa” bằng `ALLOW FILTERING`.
6. Seed 8 events, page size 2, đọc đủ 8 IDs unique qua Sync/Async APIs.
7. Test TTL/schema evolution/partition size với fixture phù hợp.
8. Thiết kế riêng multi-node test nếu cần quorum/replica failure.

**Tiêu chí:** không mất rows do chỉ đọc page đầu, không dùng counter retry như idempotent event insert.

### 29.6. Nhiệm vụ E — Neo4j

1. Seed Order/Courier nodes với tenant scope.
2. Tạo uniqueness constraint và xác minh duplicate node bị chặn.
3. Test `MERGE` cùng ID và so payload hash.
4. Test Order có/không có Courier, phân biệt root missing.
5. Test duplicate relationships và two-Courier assignment invariant.
6. Test transaction rollback trước commit.
7. Test callback retry không phát side effects ngoài graph.
8. Dùng `EXPLAIN/PROFILE` có kiểm soát cho read traversal trên fixture đủ lớn.

**Tiêu chí:** graph không có duplicate logical nodes và không bị lộ edge cross-tenant.

### 29.7. Nhiệm vụ F — workflow xuyên kho

Thực hiện ít nhất tám failure cases:

~~~text
F1 MongoDB Order committed; outbox event not yet dispatched.
F2 Redis projector down after source commit.
F3 Cassandra LWT applied; driver loses ACK.
F4 Neo4j graph transaction committed; worker loses ACK.
F5 Worker crashed after target write before ACK/checkpoint.
F6 Two workers claimed same event after lease timeout.
F7 Same operation ID replayed with different payload hash.
F8 Old event arrives after newer source version.
~~~

Với mỗi case, nộp bảng:

| Nội dung | Bằng chứng yêu cầu |
| --- | --- |
| Source decision | Order version/status/outbox receipt |
| Store-specific outcome | Target data, error class/code hoặc `INDETERMINATE` |
| Retry behavior | Stable ID, attempts, bounded backoff |
| Duplication | Count logical rows/nodes/effects |
| Recovery | Checkpoint/consumer replay và eventual convergence |
| Security | Tenant scope, quyền service không bị vượt |

**Không** chỉ assert “đợi 2 giây thấy Redis có key”. Cần chỉ ra nguồn đã commit khi nào, target có thể lag, và khi retry có giữ uniqueness/version hay không.

### 29.8. Nhiệm vụ G — CI và reproducibility

1. Phân tách `unit`, `integration`, `topology` và `performance` tests.
2. Chạy targeted integrations trên PR; full suites trên merge; chaos/topology theo release/nightly cadence phù hợp.
3. Pin images/drivers, log versions/seed/test case.
4. Đặt timeouts có căn cứ, quản lý parallel forks và RAM/CPU.
5. Không dùng reusable database chứa data state từ job CI khác.
6. Ghi JUnit XML, logs redacted, failure evidence và cleanup results.
7. Mô phỏng Docker daemon unavailable để phân biệt environment failure với regression logic.

### 29.9. Rubric chấm bài

| Tiêu chí | Đạt khi |
| --- | --- |
| Real backend | Mỗi adapter có test trên database thật, không chỉ mocks |
| Reproducibility | Image/driver versions, schema migration và fixture xác định |
| Correctness | CRUD/mapping/query/tenant/constraints được assert |
| Retry/transaction | Không coi timeout = rollback; có source reconciliation |
| MongoDB | Replica set transaction, unique index, CAS |
| Redis | TTL, NX, Lua/Streams, nil vs errors |
| Cassandra | Full partition key, LWT, paging, row mapping |
| Neo4j | Constraint, MERGE, optional edge, transaction |
| Cross-store | Source authority vs projections, idempotent redelivery |
| Isolation | Unique IDs/cleanup, không phụ thuộc thứ tự tests |
| CI safety | No production credentials/data, bounded resources |
| Observability | Error code, operationId, source state, diagnostics |
| Limits acknowledged | Biết một-node test chưa chứng minh multi-node SLO |

## 30. Checklist kiểm tra trước khi đánh dấu integration suite đạt

- [ ] Test khởi chạy database **server thật**, đúng phiên bản/feature dự kiến.
- [ ] Container health/readiness được xác nhận qua chức năng database, không chỉ mở TCP.
- [ ] App/driver lấy đúng mapped host/port từ container, không hardcode localhost cố định.
- [ ] Schema/index/constraint được provision độc lập với thứ tự JUnit classes.
- [ ] Test **gọi repository/DAO thực**, không viết một query hoàn toàn khác adapter production.
- [ ] Có contract cho found/not found/permission denied/timeout/version conflict/indeterminate.
- [ ] Tests dùng business IDs/tenant keys riêng, không rò state giữa cases.
- [ ] MongoDB BSON/POJO mapping, unique index, CAS và transaction rollback được kiểm.
- [ ] MongoDB transaction suite có replica-set topology hỗ trợ và phân biệt lỗi trước/sau commit.
- [ ] Redis nil/cache miss khác timeout/NOPERM, TTL được test bằng bounded polling.
- [ ] Redis Lua/pipeline/Streams test replay đúng operationId, không double effects.
- [ ] Cassandra schema từ access patterns, LWT `[applied]` và paging nhiều trang được kiểm.
- [ ] Cassandra counter/TTL/consistency có cảnh báo phạm vi single-node.
- [ ] Neo4j constraint, MERGE, optional relationships, tenant scope, rollback được kiểm.
- [ ] Có ít nhất một concurrency test hai workers trên **cùng target thực**.
- [ ] Có test “commit rồi mất checkpoint” và thiết kế cho unknown commit.
- [ ] Cross-store outbox/projection dùng source version và idempotent redelivery.
- [ ] Eventual consistency có bounded Awaitility và logs/receipts khi timeout.
- [ ] Phân biệt environment/test-infra failure với business assertion failure.
- [ ] Không thực hiện destructive negative tests trên DB production/shared.
- [ ] Credentials, TLS, ACL/RBAC được test nếu là một phần production contract.
- [ ] Client/session/cursor/background workers được đóng đúng vòng đời.
- [ ] Test logs không ghi raw secrets, tokens hoặc dữ liệu PII.
- [ ] CI pin image versions, đủ resource và có cleanup/reproducibility strategy.
- [ ] Multi-node/failover/performance claims chỉ đưa ra khi đã có test topology/tải phù hợp.

## 31. Tổng kết và tài liệu tham khảo

**Integration test có giá trị khi nó kiểm chứng đúng phần sự thật mà mock không thể biết.** Với Java và các kho NoSQL:

1. **MongoDB:** kiểm tra driver/BSON, compound business keys, unique index, optimistic locking, replica-set transaction và outbox semantics.
2. **Redis:** kiểm tra GET/SET/TTL, nil vs timeout, atomic Lua, Streams redelivery, ACL và cluster behavior *khi môi trường hỗ trợ*.
3. **Cassandra:** kiểm tra CQL schema, full partition key, LWT `[applied]`, paging, consistency/TTL; multi-node tests là một lớp khác.
4. **Neo4j:** kiểm tra Cypher, unique constraints, `MERGE`, optional relationships, graph cardinality và managed transaction rollback.
5. **Cross-store:** kiểm tra authoritative source, projection lag, idempotent replay, per-target receipts và recovery; không suy mọi writes có một distributed transaction.
6. **Quy trình:** Testcontainers giúp reproducibility và lifecycle, nhưng không thay test contracts, fixture isolation, security, test topology hoặc operational evidence.

### Tài liệu chính thức để đối chiếu theo phiên bản

- [Testcontainers for Java](https://java.testcontainers.org/): container lifecycle, JUnit 5, modules, networking và CI.
- [Testcontainers — MongoDB Module](https://java.testcontainers.org/modules/databases/mongodb/): MongoDBContainer và replica set URL.
- [Testcontainers — Cassandra Module](https://java.testcontainers.org/modules/databases/cassandra/): CassandraContainer và Java Driver connection.
- [Testcontainers — Neo4j Module](https://java.testcontainers.org/modules/databases/neo4j/): Neo4jContainer và driver connection.
- [Testcontainers — Toxiproxy Module](https://java.testcontainers.org/modules/toxiproxy/): fault injection qua network proxy.
- [JUnit 5 User Guide](https://docs.junit.org/current/user-guide/): Jupiter annotations, extensions, tags và assertions.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection` và dynamic connections.
- [Spring Framework — DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html): inject dynamic properties vào test ApplicationContext.
- [MongoDB Java Sync Driver](https://www.mongodb.com/docs/drivers/java/sync/current/): CRUD, transactions, indexes và error semantics.
- [Spring Data MongoDB Reference](https://docs.spring.io/spring-data/mongodb/reference/): repositories, mapping và reactive support.
- [Redis Lettuce Reference](https://redis.github.io/lettuce/): Redis client API và lifecycle.
- [Redis Documentation](https://redis.io/docs/latest/): TTL, ACL, Lua, Streams, Cluster.
- [Apache Cassandra Java Driver](https://apache.github.io/cassandra-java-driver/4.19.0/): prepared queries, idempotence, LWT và paging.
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/): sessions, transactions, query results.
- [Awaitility](https://github.com/awaitility/awaitility): bounded polling cho asynchronous assertions.

**Thông điệp cuối:** *Một bài kiểm thử tích hợp tốt không chỉ chứng minh database có thể khởi động; nó chứng minh ứng dụng đọc/ghi đúng bằng driver thật, xử lý đúng ranh giới giao dịch và lỗi, không lộ dữ liệu giữa tenants, và có cách khôi phục khi kết quả của một thao tác chưa xác định.*
