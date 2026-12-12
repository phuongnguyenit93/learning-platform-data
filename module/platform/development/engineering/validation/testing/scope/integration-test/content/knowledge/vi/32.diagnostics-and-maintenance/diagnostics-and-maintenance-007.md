# Nâng cấp dependency hạ tầng, image và framework có kiểm chứng

> **Chương:** Chẩn đoán và bảo trì  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để bộ test chạy ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Lập **bản kiểm kê có bằng chứng** cho các lớp dependency: JDK, Gradle, Spring Boot, Spring Framework, Spring Data/JPA/Hibernate, JDBC driver, JUnit, Testcontainers, Docker runtime và image của PostgreSQL, Kafka, Redis hoặc HTTP stub.
2. Thiết kế **ma trận tương thích** theo version và hợp đồng giữa các dịch vụ, tránh chỉ nhìn build compile thành công rồi khẳng định nâng cấp an toàn.
3. Xác định phạm vi thay đổi và nguy cơ của việc nâng thư viện client, framework, database image, broker image, migration hoặc đồng thời nhiều thành phần.
4. Chọn các **integration test có tính phân biệt** để phát hiện regressions về transaction, mapping, serialization, message ack, retries, timeouts, connection pool, schema migration và dữ liệu đã commit.
5. Chạy kiểm chứng theo từng cổng: baseline → thay đổi nhỏ → compile/unit → container smoke → contract/integration → resilience/CI → rollout.
6. Ghi evidence đầy đủ gồm trước/sau, image digest, dependency graph, SQLSTATE, broker metadata, log redacted, benchmark/flaky rate và lệnh tái hiện.
7. Thiết kế rollback/roll-forward thực tế, đặc biệt khi nâng cấp database schema, dữ liệu hoặc Kafka protocol mà không thể đơn giản quay về image cũ.
8. Phân biệt **lỗi do nâng cấp** với flakiness do môi trường, Docker, fixture, resource contention hoặc drift trong dependency resolution.

**Kết luận dự kiến:** nâng cấp thành công không có nghĩa “tất cả package mới và pipeline xanh một lần”. Thành công nghĩa là **những contract quan trọng vẫn đúng trên tổ hợp runtime mới, có bằng chứng, có khả năng tái chạy và có kế hoạch xử lý khi triển khai gặp vấn đề**.

## 2. Tình huống mở đầu: build xanh, consumer ghi sai dữ liệu

Một đội nâng Spring Boot, JDBC driver và Kafka image trong cùng một pull request. Build compile, unit tests PASS. Nhưng staging phát hiện một số OrderCreated event có tiền tệ được deserialize sai, một số integration tests Kafka timeout khi rebalance, còn PostgreSQL trả lỗi unique constraint muộn hơn dự kiến khi transaction commit.

Có thể nguyên nhân nằm ở:

- Thay đổi Jackson serializer/deserializer hoặc type mapping.
- Spring Kafka listener/error-handler defaults, acknowledgement mode hay retry configuration.
- Thay đổi client/broker protocol behavior hoặc startup/advertised listeners.
- JDBC driver, Hibernate mapping, JDBC timestamp precision hoặc flush timing.
- Flyway/Liquibase migration và schema thực tế khác với môi trường local.
- Spring TestContext cache tạo/đóng Testcontainers với vòng đời không còn tương thích.
- CI runner thiếu Docker resources, image pull chậm hoặc container healthcheck chưa sẵn sàng.

Một PR nâng nhiều lớp làm khó xác định nguyên nhân. Nếu chỉ rerun cho xanh, có thể giữ regression cho production.

~~~mermaid
flowchart TD
    A[Nâng version/image] --> B[Build + unit PASS]
    B --> C[Container thật: DB / Kafka / Redis]
    C --> D[Contract + integration scenarios]
    D --> E{Tất cả invariants đạt?}
    E -->|Không| F[Khoanh vùng layer + so baseline]
    F --> G[Giảm change set hoặc sửa tương thích]
    G --> C
    E -->|Có| H[CI matrix + migration + resilience]
    H --> I{Evidence và rollout đạt?}
    I -->|Không| F
    I -->|Có| J[Canary/rollout có monitoring và rollback plan]
~~~

**Vấn đề kỹ thuật:** cùng tên API, cùng schema object hoặc cùng Docker image tag không đảm bảo tương thích về hành vi. Integration test cần kiểm chứng đúng **ranh giới giao tiếp thật**.

## 3. Phân biệt các loại nâng cấp trước khi thay phiên bản

| Loại thay đổi | Ví dụ | Hợp đồng có thể ảnh hưởng | Bằng chứng tối thiểu |
|---|---|---|---|
| JDK/Gradle wrapper | JDK LTS mới, Gradle plugin mới | Bytecode, toolchain, test discovery, JVM defaults | Compile, unit, integration test tasks, toolchain report |
| Spring Boot/Framework | Spring Boot release line | Auto-configuration, TestContext, bean lifecycle, MVC/WebFlux | Application startup, HTTP contract, context cache, profile overrides |
| Spring Data/JPA/Hibernate | ORM hoặc transaction manager | SQL generation, identifier strategy, flush/commit, dirty checking | Repository + DB constraint + transaction tests |
| JDBC/DB client | PostgreSQL JDBC driver, connection pool | TLS, type mapping, prepared statements, connection behavior | Connect, CRUD, timestamp/JSON/UUID, pool/timeout |
| Spring Kafka/client | Kafka listener/serializer | Headers, group, ack, retry, DLT, poll/rebalance | Produce/consume, idempotency, DLT, offset oracle |
| Testcontainers/JUnit | Java test library + Docker integration | Container lifecycle, wait strategy, JUnit extensions | Test discovery, readiness, lifecycle across classes |
| Database image | PostgreSQL major/minor | Engine semantics, extensions, collation, migration | Migration from existing data, SQL integrity, rollback plan |
| Broker/cache image | Kafka, Redis | Protocol/version, persistence, ACL, TTL, retry | Round trip/consumer group/TTL/failure recovery |
| HTTP stub/service | MockWebServer, WireMock hoặc API provider | Response matching, timeout, TLS, body/header contract | Client integration + negative cases |
| Docker/CI runtime | Docker Engine, runner base image | Networking, CPU/memory, architecture, pull/auth | Fresh-run CI, readiness/health, resource telemetry |

### 3.1. Ba tầng version khác nhau

**Build-time version**: dependencies và toolchain Gradle đã resolve khi compile.

**Test-runtime version**: JAR trên test classpath, Docker image thực được kéo/chạy, PostgreSQL `server_version`, Kafka broker version và container networking.

**Production/runtime version**: phiên bản sẽ chạy ở môi trường triển khai, có thể khác test vì config, extensions, cluster topology và rolling upgrades.

Chỉ báo cáo `spring-boot=...` từ build file là chưa đủ; phải biết runtime đã resolve gì và integration tests kết nối tới dịch vụ phiên bản nào. Không tự suy số version từ artifact name hay tag khi cần chứng minh digest thực.

### 3.2. Upgrade dependency không giống upgrade schema/data

Nâng client library thường có thể revert source/dependency và build lại. Nhưng khi migration đã biến đổi dữ liệu hoặc PostgreSQL major upgrade thay data directory, **quay lại image cũ không nhất thiết đọc được dữ liệu mới**. Rollback plan phải tách code, image, database schema, database storage, event schema và side effects.

## 4. Bắt đầu từ baseline có thể tái hiện

Trước khi sửa một version, chụp baseline của branch đang ổn định.

| Nhóm | Dữ kiện cần ghi | Mục đích so sánh |
|---|---|---|
| Source/build | Commit SHA, Gradle wrapper, plugin versions, Java toolchain, dependency lock | Biết chính xác code và bộ thư viện |
| Test tasks | `test`/`integrationTest` được gọi, số test tìm thấy, skip flags | Không nhầm pipeline xanh do không chạy test |
| Containers | Image reference, immutable digest nếu có, host architecture, version query | Bảo đảm DB/broker/cache đúng |
| Database | Migration history, schema checksum, encoding, collation, extension versions | Phát hiện schema drift |
| Messaging | Topics, partitions, serializer, consumer groups, retry/DLT config | So sánh semantics |
| Runtime config | Active profiles, nonsecret feature flags, timeouts, pool sizes | Phân biệt lỗi config với lỗi code |
| Kết quả | Test pass/fail, duration, flaky reruns, log đã redacted | Đánh giá regression |
| Infra | Docker availability, CPU/RAM, network, parallel forks/shards | Xử lý CI resource contention |

### 4.1. Những điều không được làm khi chụp baseline

- Không sửa code/config ngay khi chưa lưu bằng chứng trạng thái cũ.
- Không đưa credential/secret, raw PII, JDBC URL có password hoặc toàn bộ `env` vào artifacts.
- Không coi một test bị skip là PASS.
- Không tự thay version bằng “latest” mà không ghi commit/manifest/digest.
- Không đặt tên bản baseline bằng ngày duy nhất rồi bỏ SHA/image digest.

### 4.2. Baseline đặc biệt cho integration tests

Ngoài tổng số test, ghi số **boundary thực sự được kiểm**:

- HTTP → service → DB transaction/commit.
- JPA mapping → PostgreSQL type/constraint.
- Outbox → Kafka producer acknowledgement.
- Kafka → consumer → DB projection.
- Redis cache/TTL/lock.
- HTTP client → external stub: 2xx, 4xx, 5xx, timeout.
- Migration từ schema cũ sang schema mới.

Ví dụ một suite có 500 unit tests và 0 broker test không đủ để bảo đảm nâng Kafka client an toàn.

## 5. Dependency graph, BOM, version catalogs và lockfiles

Một phiên bản có thể được chỉ định trực tiếp hoặc đến qua transitive dependency. Khi nâng Spring Boot, nhiều transitive modules (Jackson, Hibernate, Micrometer, Netty, Spring Data...) có thể cùng đổi.

### 5.1. Ưu tiên quản lý version tập trung

Ví dụ Gradle Groovy DSL khi project dùng Spring Boot plugin và dependency management tương thích:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version 'X.Y.Z'
    id 'io.spring.dependency-management' version 'A.B.C'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:postgresql'
    testRuntimeOnly 'org.postgresql:postgresql'
}
~~~

**Đây là mẫu cấu hình**, không phải lệnh dùng được ngay: `X.Y.Z` và `A.B.C` là placeholder, không chọn version thật nếu chưa đọc compatibility/release notes của đúng target. Trong project dùng Gradle native BOM hoặc version catalog, giữ một cơ chế quản lý version nhất quán, không chồng nhiều BOM/`force` tùy tiện.

### 5.2. Không ghi đè transitive version theo suy đoán

Ví dụ ép một Jackson/Netty/Hibernate version mới bên ngoài BOM có thể phá ABI hoặc behavior mà Spring Boot release line chưa kiểm chứng. Khi có yêu cầu vá CVE khẩn cấp, cần:

1. Xác định artifact thật trên runtime/test classpath và đường transitive dependency.
2. Kiểm tra release notes/compatibility của framework.
3. Chỉ override module tối thiểu theo policy, ghi lý do và issue.
4. Chạy test đúng boundary có liên quan.
5. Sau khi BOM upstream đã hỗ trợ, bỏ override nếu không còn cần.

### 5.3. Dependency lock + image digest

- Dependency lockfile bảo đảm Gradle resolution có thể tái hiện trong phạm vi configuration được lock.
- Container image digest giữ bytes image đã chọn (ví dụ `image@sha256:<digest-thực>`).
- Nhưng build vẫn phụ thuộc JDK/toolchain, architecture, plugin repository, network, migration data và runtime configuration.
- Không ghi một chuỗi sha256 giả rồi gọi nó là “pin”; phải lấy digest thật từ registry/runtime.

### 5.4. Khảo sát thay đổi ở cấp dependency graph

Có thể dùng lệnh read-only/diagnostic của Gradle trong workflow thực, ví dụ:

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight \
  --configuration testRuntimeClasspath \
  --dependency org.postgresql
~~~

Tên configuration phụ thuộc Gradle project và task setup. Những lệnh này được giới thiệu như **hướng dẫn cho người học**, không phải lệnh đã chạy trong bài hoặc đã xác nhận khả dụng với repository hiện tại.

## 6. Ma trận tương thích thay vì suy từ semver

Version SemVer có ích, nhưng không đủ cho runtime có nhiều lớp. Cần xem release notes, upgrade guide, compatibility requirements và integration contracts của từng target.

| Thành phần | Kiểm tra tương thích | Dấu hiệu sai |
|---|---|---|
| JDK ↔ Spring Boot/Gradle | Java baseline, toolchain support, bytecode, plugin | Class version error, reflective access error |
| Spring Boot ↔ Spring Framework | Auto-config, bean setup, TestContext, servlet/reactive | Context fails, missing bean, wrong test slice |
| Boot ↔ Hibernate/Jakarta | Entity mapping, API namespace, transaction | Mapping failures, flush semantics đổi |
| Testcontainers ↔ Docker runtime | Supported engine/API, image wait strategy, architecture | Container không start, readiness timeout |
| JDBC ↔ PostgreSQL | TLS/auth, encoding, data types, server version | Connection error, type conversion drift |
| Spring Kafka ↔ Kafka broker | Protocol, topic creation, SASL/TLS, transactions, listener | Consumer không poll, rebalance, DLT fail |
| Redis client ↔ Redis server | RESP/protocol, ACL/auth, serialization, TTL/cluster | Cache miss, timeout, key prefix |
| Migration tool ↔ DB engine | Parser/dialect, extension/collation, migration order | Startup migration fail, schema drift |
| CI runner ↔ container images | CPU architecture, Docker availability, network/ports | Local PASS, CI FAIL |

Ma trận phải được điền theo **hệ thống đang nâng**, không suy ra cụ thể một cặp version là được hỗ trợ nếu chưa kiểm release notes tại thời điểm thực hiện. Trong thực hành, nên lưu link changelog, target version và compatibility decision ngay trong PR/change ticket, ngoài file source.

### 6.1. Chọn một “đơn vị thay đổi” nhỏ

Thay đổi tốt để phân tích:

- PR A: nâng dependency BOM/framework, giữ image versions.
- PR B: nâng PostgreSQL image và chạy migration test, giữ framework đã xác minh.
- PR C: nâng Kafka/Redis images và kiểm tra protocol/consumer.
- PR D: dọn deprecated APIs, bỏ temporary overrides.

Không có nghĩa mọi lần nâng bắt buộc bốn PR; các dependency có coupling phải nâng cùng nhau. Nhưng nếu nâng cùng lúc, cần **matrix before/after** và kiểm chứng riêng từng layer để biết lỗi xuất hiện do phần nào.

## 7. Lập kế hoạch upgrade: phạm vi, gate, owner và rollback

Một thay đổi cần ghi:

~~~yaml
changeId: it-upgrade-example
reason: security-and-support-policy
sourceCommit: <actual-commit-sha>
target:
  springBoot: <approved-version>
  postgresqlImage: <approved-immutable-reference>
  kafkaImage: <approved-image-reference>
scope:
  - http-api-and-db
  - kafka-consumer
  - jdbc-and-jpa
requiredGates:
  - unit-and-compile
  - database-migration
  - api-db-integrity
  - kafka-roundtrip-and-dlt
  - ci-clean-run
rollback:
  application: redeploy-previous-artifact
  database: forward-compatible-migration-or-restore-plan
  broker: protocol-and-storage-compatible-recovery-plan
~~~

Đây là **ví dụ cấu trúc ticket**, không ghi các placeholder trên vào file cấu hình thực. Owner ứng dụng, database và SRE/CI cần thống nhất ai theo dõi và ai có quyền rollback.

### 7.1. Acceptance criteria phải đo được

Ví dụ:

- Full integration task tìm thấy số bài test như baseline (có giải thích nếu tăng/giảm).
- HTTP/DB tests xác minh positive/negative cùng transaction behavior.
- Kafka publish → consume → commit đúng một side effect theo event ID.
- Retry/DLT và consumer offset semantics không thay ngoài contract.
- PostgreSQL migration từ dữ liệu phiên bản cũ chạy thành công; invalid row vẫn bị constraint từ chối.
- Timeouts có deadline hữu hạn; flaky rate và p95 duration không suy giảm vượt ngân sách team đã chọn.
- Image/JDK/dependency versions được xác minh trên runner sạch, không chỉ máy developer.
- Có plan rollback/recovery khả thi với trạng thái data đã được nâng cấp.

## 8. Kiểm chứng khi nâng Spring Boot, Spring Framework và Spring TestContext

Framework upgrade có thể thay đổi auto-configuration, cách tạo beans, API error mapping, Jackson serialization, Spring Data/JPA flush, TestContext cache, bean overrides, lifecycle của listeners và các cấu hình mặc định.

### 8.1. Context startup là gate đầu tiên

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class ApplicationContextSmokeIT {
    @Autowired JdbcTemplate jdbc;

    @Test
    void loadsContextAndConnectsToDatasource() {
        Integer answer = jdbc.queryForObject(
            "select 1", Integer.class);
        assertThat(answer).isEqualTo(1);
    }
}
~~~

`select 1` chỉ chứng minh context/database connection cơ bản, **không chứng minh** schema migration, transaction rollback, JSON payload hay consumer behavior. Bước tiếp theo phải verify application đang dùng đúng database/container và đúng configuration.

### 8.2. Đừng coi cùng annotation là cùng bean graph

- `@SpringBootTest` có thể nạp nhiều context khác nhau theo profile, test properties hoặc bean overrides.
- `@DataJpaTest` có thể thay DataSource bằng embedded database tùy environment nếu không yêu cầu giữ datasource thật.
- `@DynamicPropertySource` chỉ cấp properties; container lifecycle phải được quản lý nhất quán với context cache.
- Mock/bean override annotations có thể thay API và semantics qua release lines; kiểm release notes và test đúng component được thay.
- Migration từ `javax.*` sang `jakarta.*` ở các framework major thích hợp phải bao phủ cả entities, validators và servlet/test dependencies.

Với service connection test khi framework hỗ trợ, kiểm dependency `spring-boot-testcontainers` và connection-details wiring. Không đổi một annotation theo tên mới rồi mặc định context caching/mocks giữ nguyên.

### 8.3. Contract tests cho framework mới

1. Controller nhận request hợp lệ và trả đúng HTTP status/body/headers.
2. Validation trả stable error code, không rò exception nội bộ.
3. Service transaction commit hoặc rollback như trước.
4. Entity mapping, timezone/precision, UUID/JSON/enum hoạt động trên PostgreSQL thật.
5. HTTP client timeout/retry và error classification đúng contract.
6. Kafka listener/error handler, DLT và outbox semantics đúng.
7. Spring TestContext chạy song song không chia sẻ mutable singleton/fixture trái phép.

**Không** dùng một smoke test PASS thay toàn bộ contract này.

## 9. Nâng PostgreSQL image, JDBC driver và migration

PostgreSQL image upgrade có thể ảnh hưởng engine semantics, extensions, collation/encoding, client auth/TLS, JDBC data type mapping và query plans. Database **có dữ liệu lâu dài**, nên rollback phức tạp hơn revert một thư viện.

### 9.1. Bốn scenario database riêng biệt

| Scenario | Setup | Oracle |
|---|---|---|
| Fresh install | Container target mới, migrations từ đầu | Schema đủ, constraints tồn tại |
| Upgrade | Schema/version cũ và synthetic legacy rows | Migration success, backfill đúng |
| Application compatibility | Ứng dụng trước/sau cùng schema theo rollout plan | Rolling deploy không phá contract |
| Major engine upgrade | Backup/restore, dump/reload hoặc supported upgrade path | Data đúng, extensions/collation được kiểm |

**Không tự lấy data directory của PostgreSQL major mới và chạy image major cũ để “rollback”**. Phải có phương án restore/recovery được diễn tập hoặc migration forward-compatible.

### 9.2. PostgreSQL Testcontainers smoke

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class PostgresUpgradeITConfig {
    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

~~~java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PostgresUpgradeITConfig.class)
class PostgresImageSmokeIT {
    @Autowired JdbcTemplate jdbc;

    @Test
    void connectsToTargetPostgres() {
        String version = jdbc.queryForObject(
            "select current_setting('server_version')",
            String.class);
        assertThat(version).isNotBlank();
    }
}
~~~

Đây là **skeleton minh họa** cho Spring Boot release hỗ trợ `@ServiceConnection` và dependency phù hợp; cần imports/dependencies/application migrations thật trong repo. Image tag `postgres:16-alpine` chỉ là ví dụ, không phải bản target được khuyên chọn khi chưa khảo sát stack hiện tại.

### 9.3. Invariants cần kiểm sau image/driver upgrade

- NOT NULL, UNIQUE, FK, CHECK, partial/functional indexes còn enforce đúng.
- Hibernate/JPA: save, flush, commit, optimistic lock, native queries.
- JDBC type: UUID, JSON, timestamp/timestamptz, numeric precision, bytea và nulls nếu dùng.
- Transaction isolation, retry cho `40001`/`40P01`, constraint SQLSTATE `23505`/`23503`.
- Migrations từ legacy schema và dữ liệu đại diện, không chỉ database trống.
- Indexes, execution plans và latency cho truy vấn trọng yếu.
- PostgreSQL extensions, collation/encoding, timezone và security nếu liên quan.

Query metadata minh họa:

~~~sql
select current_setting('server_version');
select current_setting('server_encoding');
select current_setting('TimeZone');
select current_setting('transaction_isolation');
~~~

Thử invalid INSERT/UPDATE/DELETE để xác minh DB constraint **thật**, không dừng ở Bean Validation hoặc H2 behavior.

### 9.4. Schema evolution: expand rồi contract

Khi phải rename/drop cột hoặc đổi constraint:

1. **Expand:** thêm cột mới nullable/compatible, version mới có thể đọc cả hai format.
2. **Migrate/backfill:** chuyển dữ liệu có kiểm tra, ghi marker và chạy trong transaction/batches phù hợp.
3. **Dual-read/dual-write hoặc bridge:** nếu rollout cùng lúc nhiều app versions, định nghĩa rõ behavior tạm.
4. **Switch:** dịch chuyển consumers/readers đã xác minh.
5. **Contract:** chỉ drop legacy columns/constraints khi không còn version cũ cần chúng.

Không phải mọi migration đều rollback được; chuẩn bị restoration plan trước khi rollout, nhất là khi có dữ liệu không thể tái tạo.

## 10. Nâng Kafka broker/image, client và Spring Kafka

Kafka upgrade phải kiểm đúng **protocol và eventual side effect**, không chỉ kết nối thành công.

| Test | Invariant | Oracle |
|---|---|---|
| Producer | Event key/headers/schema/serialization | Broker record + metadata |
| Consumer | Deserialize đúng payload/version | Typed event + consumer observation |
| Business effect | Consumer commit projection/ledger | Query DB theo eventId |
| Duplicate delivery | Một event logic chỉ một effect | Dedup marker và row count scoped |
| Retry/DLT | Retry bounded, poison event vào DLT | DLT record theo eventId/reason |
| Offset/ack | Group offset theo policy | Consumer offset query |
| Rebalance | Không mất hoặc duplicate side effect | Terminal state + idempotency |
| Security | SASL/TLS/ACL vẫn hoạt động | Broker/client integration |

### 10.1. Broker ack không phải consumer completion

~~~java
UUID eventId = UUID.randomUUID();
OrderCreatedV1 event = fixtureEvent(eventId);

kafkaTemplate.send(topic, event.orderId().toString(), event)
    .get(5, TimeUnit.SECONDS);  // Broker acknowledgement.

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        ProjectionRow row = projectionProbe.findByEventId(eventId)
            .orElseThrow();
        assertThat(row.status()).isEqualTo("APPLIED");
    });
~~~

`fixtureEvent` và `projectionProbe` là domain helpers cần định nghĩa; syntax producer phụ thuộc Spring Kafka version của project. Bài test phải có topic/group/fixtures cô lập để không lẫn side effects. Nếu consumer bị retry, chờ terminal outcome, không suy fail chỉ vì chưa có row ngay sau producer send.

### 10.2. Broker image compatibility

Tùy Testcontainers module/version, Kafka container class chỉ hỗ trợ một số image families/advertised listener strategies. Trước khi đổi từ image vendor này sang vendor khác, xác minh đúng class constructor, bootstrap servers và wait strategy. Đừng hard-code `localhost:9092` trong CI có mapped ports.

Cần đánh giá **version skew** nếu production thực hiện rolling broker upgrades; single-broker Testcontainer thường không mô phỏng toàn bộ cluster upgrade/ACL/network-failure behavior. Dùng nhiều broker/staging khi yêu cầu đó là acceptance gate.

## 11. Nâng Redis image/client và kiểm cache contract

Thay Redis image hoặc client có thể ảnh hưởng RESP protocol, auth/ACL, serialization, key prefix, TTL expiration, distributed lock và Redis Streams consumer group.

Test phân biệt:

- Cache miss → truy vấn DB → cache hit trả đúng dữ liệu.
- Cached serialization cũ còn đọc được trong giai đoạn đổi client codec nếu cần backward compatibility.
- TTL được thiết lập và key hết hạn theo **Redis server time** trong giới hạn hợp lý.
- Hai workers không cùng giữ distributed lock khi contract yêu cầu exclusivity.
- Redis Streams ack/pending/retry semantics không đổi ngoài ý muốn.
- Cache invalidation sau update/rollback không lộ stale data.

Freeze Java `Clock` không tự freeze Redis TTL. Dùng polling bounded, không `Thread.sleep(TTL + margin)` như correctness oracle. Không `FLUSHALL` trên Redis instance dùng chung trong CI; dùng key namespace chính xác hoặc container riêng.

## 12. Nâng Testcontainers, Docker runtime và image dependencies

Testcontainers upgrade có thể đổi Java API, module artifacts, wait strategy, container lifecycle, Docker detection, network setup hoặc cách framework tạo connection details.

### 12.1. So sánh vòng đời

| Lifecycle | Reuse | Nguy cơ khi framework đổi |
|---|---|---|
| Per-method `@Container` | Một method | Startup chậm |
| Per-class `static @Container` | Một test class | Container dừng sau class trong khi cached context còn dùng |
| Spring context-managed bean | Spring context cache | Phải có version hỗ trợ và owner rõ |
| Suite/JVM shared container | Nhiều classes trong JVM | Mutable state và static cleanup |
| Reusable container cross-session | Developer sessions | Data residue; thường không chọn cho CI correctness |

Ví dụ static `@Container` trong JUnit extension + `@DynamicPropertySource` có thể hoạt động trong một class. Nhưng nếu cached `ApplicationContext` giữ `DataSource` trỏ tới container đã bị JUnit extension stop ở `@AfterAll`, class sau có thể fail connection refused. Khi nâng, kiểm cả **Spring context cache hit/miss** và container lifecycle; không chỉ sửa retry count.

### 12.2. Docker CI khác Docker local

- Container image architecture (`amd64`/`arm64`), daemon API, rootless/remote/DinD.
- CPU/memory/IO, image pull/auth, network/DNS/port mapping.
- Container readiness vs application listener readiness.
- Testcontainers cleanup permissions và runtime policy.
- Gradle test forks và parallelism gây container startup amplification.

Image tag có thể thay đổi bytes; khi cần reproducibility, ghi digest thật (không bịa) và nền tảng CPU. Pin digest không tự giải quyết tất cả drift về DB volume, schema hay external services.

## 13. Nâng JUnit, test assertions và mocking libraries

JUnit/Mockito/AssertJ upgrades có thể thay đổi discovery, extension order, mock lifecycle, test output, parallel behavior hoặc cách exception được assert.

### 13.1. Cổng test discovery

Một pipeline exit 0 nhưng không chạy `integrationTest` là false confidence. Ghi số classes/methods discovered, executed, skipped, failed và aborted; xác nhận integration tasks không silently disabled khi Docker unavailable. Nếu test filtering, `@Tag` hoặc source set đổi, so baseline test count.

### 13.2. Mock API mới không đồng nghĩa contract giữ nguyên

Khi đổi mock bean annotation hoặc Mockito version, xác minh Spring bean override có áp dụng đúng context, reset behavior không leak và consumer/controller thật vẫn được test qua boundary cần thiết. Một mock ở tầng đang cần kiểm có thể khiến test xanh giả.

JUnit `@ResourceLock`/`@Isolated` có thể giảm conflict trong cùng engine, nhưng **không bảo vệ tài nguyên giữa Gradle worker JVM hoặc CI shards**. Nếu parallel test fail sau upgrade, kiểm cả fixtures/namespace/schema/topic group và container lifecycle trước khi kết luận version mới có bug.

## 14. Thiết kế các cổng kiểm chứng theo rủi ro

Không cần chạy mọi phép thử ở mỗi thao tác chỉnh version, nhưng **trước merge/release** phải có bằng chứng đủ với các ranh giới bị ảnh hưởng.

~~~mermaid
flowchart TD
    A[Baseline: commit + lock + images] --> B[Đổi ít thành phần nhất có thể]
    B --> C[Resolve + compile + test discovery]
    C --> D[Unit + framework startup smoke]
    D --> E[PostgreSQL migrations và integrity]
    E --> F[HTTP / service / transaction integration]
    F --> G[Broker / Redis / HTTP stub contracts]
    G --> H[Concurrency / retry / failure paths]
    H --> I[CI clean-run + compatibility matrix]
    I --> J{Evidence đủ?}
    J -->|Không| K[Khoanh vùng cause / fix / revert]
    K --> B
    J -->|Có| L[Canary / rollout có quan sát]
~~~

### 14.1. Gate 0 — biết chính xác đã đổi gì

Trước khi chạy tests, lưu dependency graph trước/sau, Gradle wrapper/plugin/JDK, Docker image references/digests thực, migration version/checksum, active profiles và link changelog. Nếu không biết artifact nào đã đổi, chưa nên đổ một failure cho JDBC driver hay Kafka.

### 14.2. Gate 1 — build, unit, context startup

Kiểm compile/ABI, imports, test discovery, auto-configuration, missing class, bean graph. PASS ở đây **không phải** full upgrade verification.

### 14.3. Gate 2 — database migrations và integrity

Chạy fresh schema lẫn upgrade từ legacy dataset với PostgreSQL target, kiểm invalid writes, transaction rollback, SQLSTATE và data compatibility. Nếu chỉ migrate DB rỗng, chưa chứng minh migration của production an toàn.

### 14.4. Gate 3 — integration boundaries

Chạy HTTP contract positive/negative, JPA → PostgreSQL, service transaction, outbox publish, Kafka listener → DB projection, Redis cache/TTL, external HTTP timeout/5xx classification. Mỗi test phải chờ **đúng side effect cuối**.

### 14.5. Gate 4 — resilience, performance và clean CI

Chạy concurrency/duplicate delivery, retry/DLT, connection recovery và migration rehearsal khi phù hợp; xác minh trên CI runner sạch, có Docker, image, schema và Testcontainers lifecycle thật. Chỉ tiến tới rollout khi acceptance gates đạt.

## 15. Giữ integration tests thực sự được chạy trong Gradle

Ví dụ dành cho project dùng chung `src/test` và đánh dấu integration tests bằng `@Tag("integration")`:

~~~groovy
tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'integration'
    }
}

tasks.register('integrationTest', Test) {
    description = 'Run tagged integration tests'
    group = 'verification'
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform {
        includeTags 'integration'
    }
    shouldRunAfter tasks.test
}

tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
~~~

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class OrderDatabaseIT {
    @Test
    void validatesRealPostgresBoundary() {
        // Test body thực dùng Spring Boot + Testcontainers.
    }
}
~~~

Đây là **skeleton cho test discovery/task wiring**, không phải integration test chạy độc lập. Nếu dự án dùng source set `src/integrationTest`, phải cấu hình classpath/task phù hợp thay vì copy nguyên mẫu.

Lệnh minh họa:

~~~bash
./gradlew --no-daemon clean test integrationTest
./gradlew integrationTest --tests 'com.example.order.OrderDatabaseIT'
~~~

Để một pipeline exit 0 có giá trị, phải xác minh số test classes/methods executed, skipped, aborted, failed; kiểm tra Docker-dependent tests không bị silently skipped. Trên Windows sử dụng `gradlew.bat` phù hợp shell. Các lệnh trên **chưa được thực thi trong bài học**.

### 15.1. Đừng thay test bằng mock ngay khi khó chạy

Nếu chuyển Kafka/Testcontainers integration test thành mock producer do CI khó có Docker, test mất khả năng kiểm serializer, listener/ack, retry/DLT và broker protocol. Có thể tách mock unit suite, nhưng release gate liên quan messaging vẫn cần broker thật ở môi trường được chuẩn bị.

### 15.2. Chạy theo tầng

- PR: compile/unit, context startup, DB/Kafka critical integration.
- Merge/release: full integration, migrations upgrade, negative scenarios.
- Nightly: concurrency stress, compatibility matrix rộng, chaos/failover khi cần.
- Staging/canary: mixed-version và telemetry ngoài phạm vi single-container test.

## 16. Ma trận phiên bản trước/sau và boundary coverage

| Cấu hình | Framework/app | PostgreSQL | Kafka | Kết luận dự kiến |
|---|---|---|---|---|
| Baseline | Current | Current | Current | Mốc so sánh |
| Framework candidate | Target | Current | Current | Khoanh vùng app/runtime |
| DB candidate | Target đã verify | Target | Current | Data/DDL/transaction |
| Broker candidate | Target đã verify | Target | Target | Messaging semantics |
| Mixed-version (nếu rollout cần) | Old + new app | Expanded schema | Cluster được hỗ trợ | Rolling compatibility |
| Approved final | Approved | Approved | Approved | Evidence release |

Đừng xây Cartesian product khổng lồ không có lý do; chọn tổ hợp sát release plan, security/support requirements và hướng nâng cấp thật. Nếu cần rolling broker cluster, single Kafka Testcontainer không đủ mô phỏng mọi cluster-level behavior.

### 16.1. Ma trận hợp đồng cần giữ

| Boundary | Happy path | Failure path | Dữ liệu/oracle |
|---|---|---|---|
| HTTP API | 2xx JSON body đúng | Validation/409/5xx mapping | Committed order/outbox |
| JPA → DB | Save/query | Unique/FK/check | SQLSTATE, không partial rows |
| Transaction | Commit | Rollback/optimistic conflict | Query state sau transaction |
| Outbox → Kafka | Publish ack | Retry publish fail | Event ID ổn định |
| Kafka consumer → DB | APPLIED | Retry/DLT/duplicate | Projection count theo event ID |
| Redis | Cache hit/miss | TTL/connection error | Key/value/expiry |
| External HTTP | Provider 2xx | Timeout/503/contract reject | Request count, no invalid DB rows |
| Migration | Install fresh | Upgrade legacy schema | Constraints và data integrity |

### 16.2. Công bố expected behavior trước khi chạy

Ví dụ duplicate consumer: cùng `eventId` được deliver hai lần thì dedup marker có một row và business projection chỉ có một effect cuối. Nếu test chỉ chờ producer future hoàn tất, nó **không** chứng minh invariant này. Ghi acceptance criteria trước khi test để tránh sửa assertion theo output của phiên bản mới.

## 17. Chẩn đoán: phân biệt incompatibility thật và hạ tầng flaky

| Triệu chứng | Giả thuyết | Evidence |
|---|---|---|
| `NoSuchMethodError` | Dependency/ABI conflict | Resolved classpath và stack class |
| Context init fail | Auto-config/bean override đổi | Root exception + active profiles |
| Connection refused | Container dừng, port/datasource sai | Testcontainers lifecycle, mapped port |
| Migration fail | DDL/data/engine incompatibility | Migration name, SQLSTATE, legacy fixture |
| SQLSTATE bất ngờ | Constraint/ORM/JDBC behavior khác | SQL, transaction/flush boundary |
| JSON field/type sai | Serializer/format đổi | Wire payload before/after |
| Consumer không poll | Group/assignment/serializer | Broker ack, consumer readiness, group state |
| Duplicate effect | Offset/redelivery/idempotency | Event ID + DB dedup marker |
| DLT trống | Retry/error handler config đổi | Attempts, exception/DLT topic |
| Redis TTL flaky | Server time hoặc CI load | TTL probe và observed elapsed |
| CI-only timeout | CPU/IO/Docker pull/network | Runner metrics và container logs |
| Full suite fail, solo PASS | Shared fixture/cache/context leak | Owner IDs, cleanup and shard |
| TLS/Auth fail | Protocol/ACL/cert compatibility | Handshake type và redacted config |

### 17.1. Điều tra “first divergence”

1. So baseline outcome và candidate outcome của cùng scenario.
2. Lấy **first failure artifact** (không chỉ rerun xanh).
3. Xác định mốc đầu khác: app startup, HTTP wire payload, SQL, broker ack, consumer commit hay Redis key.
4. Ghi đúng version/image/config tại boundary đó.
5. Nếu nghi upgrade một layer, chạy A/B với layer cũ/mới trong môi trường tương đương khi an toàn.
6. Bổ sung targeted regression test thay vì chỉ tăng timeout.
7. Giữ rollback/roll-forward plan rõ khi đã có dữ liệu production mới.

Không nhầm một exception bất kỳ với expected DB constraint: SQLSTATE `23505` khác `23503`. HTTP 503 có thể là controller mapping timeout, không phải remote provider trả 503. Một test `@DataJpaTest` rollback sau method không chứng minh app service đã commit.

## 18. Failure evidence bundle và khả năng tái hiện

Một upgrade có kiểm chứng phải để lại dấu vết đủ cho người khác xác minh, không phụ thuộc lời kể “local đã chạy xanh”.

### 18.1. Artifact manifest tối thiểu

~~~json
{
  "schemaVersion": "integration-upgrade-evidence/v1",
  "changeId": "upgrade-example",
  "commit": "<actual-git-sha>",
  "testId": "OrderConsumerIT.appliesOrderCreated",
  "runId": "<ci-run-id>",
  "attempt": 1,
  "observedAtUtc": "<runtime-utc-instant>",
  "expected": "APPLIED + one projection row",
  "actual": "RETRYING + zero rows",
  "versions": {
    "jdk": "<runtime-version>",
    "springBoot": "<resolved-version>",
    "testcontainers": "<resolved-version>",
    "postgres": "<postgres-server-version>",
    "kafkaImage": "<actual-image-or-digest>"
  },
  "correlation": {
    "requestKey": "<synthetic-request-key>",
    "eventId": "<synthetic-event-id>"
  },
  "observations": {
    "producerAck": "yes",
    "consumerTerminal": "no",
    "dbTransaction": "unknown",
    "lastExceptionType": "<exception-type>",
    "migrationVersion": "<actual-migration-version>"
  }
}
~~~

Các giá trị `<...>` là placeholder cho ví dụ; runtime phải điền dữ kiện thật hoặc ghi `unknown/unavailable`. Không tự ghi `COMMITTED` nếu chưa chứng minh transaction đã commit.

### 18.2. Evidence bundle cần có gì?

- Manifest: before/after dependency graph, Git SHA, JDK/framework versions.
- Image metadata: registry, tag, immutable digest thật, architecture, server version.
- JUnit XML/số executed/skipped/failed; first failing exception/root type.
- Correlation: synthetic request key, event ID, Kafka topic/partition/offset, SQLSTATE.
- Migration history/checksum và test result trên legacy dataset.
- Container readiness logs được redacted khi startup fail.
- Replay command, seed/fixed Clock nếu test có randomness/time boundary.
- Gate approval, residual risks và recovery/rollback decision.

### 18.3. Phân biệt các loại timestamp

`observedAtUtc` là lúc harness ghi nhận failure; `businessClockInstant` là mốc Clock nghiệp vụ đã inject; `event.occurredAt` thuộc event payload; `processedAt` là consumer processing/commit marker; `elapsed` đo bằng monotonic timer. Chúng không thay thế nhau. Với lỗi transaction/lag, ghi cả timeline và offset/transaction outcome.

### 18.4. Bảo vệ dữ liệu nhạy cảm

Không dump toàn bộ `env`, `System.getProperties()`, raw `application.yml`, Authorization headers, JDBC password, customer PII hay payment data. Dùng allowlist, synthetic fixtures và retention/access policy. Khi thiếu thông tin, ghi “not observed” trung thực thay vì tạo log giả.

## 19. Performance, flaky rate và resource contention

Upgrade có thể giữ correctness nhưng gây regression do connection pool, wait strategy, serialization, migration hoặc Docker image size.

| Metric | So sánh với baseline | Bẫy cần tránh |
|---|---|---|
| Spring context startup | Cùng profile/runner class | Cache miss làm sai lệch |
| Container startup | Cùng architecture/network | Warm local vs cold CI |
| Migration duration | Cùng legacy dataset | Chỉ đo fresh database |
| API latency | Cùng request/fixture/timeout | So hai host khác CPU |
| Kafka processing | Producer ack → terminal DB effect | Chỉ đo send future |
| JDBC pool wait | Pending/active connections | Tăng pool mà không xét DB capacity |
| CI suite duration | Cùng tasks/forks/shards | Bỏ test để “tăng tốc” |
| Flaky rate | First attempt failures qua nhiều runs | Rerun xanh che failure cũ |

### 19.1. Tối ưu mà không giảm giá trị kiểm chứng

- Reuse Spring context có cấu hình tương đương; namespace các singleton mutable states.
- Share containers khi fixture/key/consumer group/topic/data được cô lập.
- Dùng Awaitility theo terminal condition, không `Thread.sleep` cố định.
- Tuning JUnit parallelism/Gradle forks theo DB pool, CPU, memory và broker capacity.
- Giữ negative/rollback/serialization tests có tính phân biệt.
- Phân PR/full/nightly suites, nhưng không silently skip critical release boundary.

### 19.2. Rerun PASS không xóa first failure

Nếu một test fail khi chạy full suite rồi PASS khi chạy đơn lẻ, kiểm shared fixture, context lifecycle, Kafka group, Redis keyspace, CI contention. Cùng seed không điều khiển thread scheduling/lock order/rebalance. Lưu artifacts cho attempt đầu và dùng controlled interleaving/fault injection nếu cần.

## 20. Security, SBOM và provenance

Upgrade thường nhằm vá advisory/CVE hoặc đáp ứng chính sách hỗ trợ. Tuy nhiên **version mới hơn không tự chứng minh an toàn**.

### 20.1. Câu hỏi security cần trả lời

1. Artifact bị ảnh hưởng có thật sự được resolve và load trong runtime/test runtime?
2. Advisory áp dụng module/version/config/code path nào?
3. Version target có fix theo upstream/vendor announcement không?
4. Thay version có thêm transitive dependency nguy hiểm hoặc bỏ protocol cũ không?
5. Docker image lấy từ nguồn được phê duyệt, có digest/provenance nào?
6. SBOM/dependency lock phản ánh artifact deploy thực không?
7. Các test TLS, auth, ACL, serialization hoặc timeout có cần mở rộng không?

### 20.2. Scan không thay integration tests

SBOM/scanner giúp inventory và phát hiện vulnerabilities đã biết. Chúng **không chứng minh** API/DB/Kafka/Redis contracts còn đúng. Ngược lại, integration tests PASS không chứng minh image không có CVE. Cần cả security evidence lẫn behavior evidence.

### 20.3. Override tạm thời phải có kế hoạch gỡ

Nếu vá gấp một transitive dependency bằng override, ghi module/affected version, nguyên nhân BOM chưa giải quyết, compatibility decision, targeted integration tests và điều kiện bỏ override khi upstream BOM được cập nhật. Không để một `force` không rõ lý do thành cấu hình vĩnh viễn.

## 21. Rollout, rollback và roll-forward theo tài nguyên

**Một thay đổi có thể gồm application binary, database schema/data, broker/event contracts và runtime images.** Không có một lệnh rollback chung an toàn cho tất cả.

### 21.1. Application rollback

Redeploy artifact cũ có thể phù hợp nếu schema, event formats và external services còn compatible. Nếu app mới đã drop cột hoặc publish event V2 mà app cũ không đọc được, rollback binary đơn thuần sẽ thất bại.

### 21.2. Database rollback

- Add nullable column/expand schema: có thể giữ backward compatibility khi được thiết kế.
- Drop/rename column: app cũ có thể bị phá.
- Backfill biến đổi dữ liệu: cần snapshot/backup/restore hoặc forward fix.
- PostgreSQL major upgrade: data directory/storage version không mặc định đọc được bởi engine major cũ.
- Index/collation/constraint changes: business semantics có thể thay đổi.

Diễn tập recovery hoặc thiết kế migration **expand → backfill → switch → contract** trước khi production rollout. Không yêu cầu mọi migration đều down-script; cần một recovery plan **khả thi**.

### 21.3. Broker/event schema rollback

Event V2 đã publish không biến mất khi app rollback. Producer và consumer cũ/mới cần compatibility policy rõ cho giai đoạn overlap. Kiểm serialization/schema version, idempotency và topic/group semantics; nếu cần rolling broker upgrade, xác minh protocol/version skew trên topology đại diện.

### 21.4. Image rollback

Pin digest giúp chọn lại image bytes cũ nhưng **không** hoàn tác schema/data, volume, offsets, cache state hoặc external side effects. Rollback plan phải xét trạng thái persistent, không chỉ tag.

### 21.5. Canary và stop conditions

Theo dõi HTTP error rate/latency, DB constraint failures và pool waits, Kafka consumer lag/DLT, Redis cache errors, transaction rollback rate. Định nghĩa threshold theo baseline/SLO thật và owner có quyền stop/rollback; không tự bịa số ngưỡng chưa được phê duyệt.

## 22. Case study: PostgreSQL image upgrade trong Order API + Kafka outbox

### 22.1. Hệ thống ban đầu

Order API ghi `orders` và `event_outbox` trong một PostgreSQL transaction. Kafka publisher đọc outbox; consumer ghi `payment_projection`. Invariants:

- `UNIQUE(customer_id, external_ref)` ngăn order trùng.
- `CHECK(total_minor_units >= 0)` ngăn giá trị âm.
- FK ngăn order orphan.
- Order và outbox commit atomic.
- Consumer eventId idempotent khi duplicate delivery.

### 22.2. Thay đổi và phạm vi

Đội nâng PostgreSQL image và JDBC driver trong một lượt; Spring Boot/Kafka client được giữ ở baseline để khoanh vùng. Nếu một compatibility dependency buộc nâng đồng thời, phải ghi rõ trong change plan và chạy matrix hỗ trợ.

### 22.3. Các bước thực hiện có bằng chứng

1. Chụp baseline Git SHA, JDK, resolved JDBC, PG image/digest, migration history và test counts.
2. Dựng PostgreSQL target Testcontainer, chạy fresh migrations.
3. Dựng schema phiên bản cũ với synthetic legacy data, nâng migration.
4. Test positive: tạo order qua API, query order/outbox đã commit theo requestKey.
5. Test negative: duplicate ref → API conflict; DB chỉ có một order/outbox.
6. JDBC thử invalid total/FK → đúng SQLSTATE, không partial rows sau rollback.
7. Hai transaction riêng insert cùng key → một commit, một conflict, một row cuối.
8. Publish event qua Kafka thật; chờ consumer projection theo eventId.
9. So performance/pool metrics và chạy trên clean CI runner.
10. Lưu evidence, rollback/forward-fix plan và canary criteria.

### 22.4. Khi nào chưa thể nói PASS?

Nếu chỉ có `select 1` hoặc context startup PASS, DB vẫn có thể thiếu unique index, timestamp mapping khác, migration trên data cũ fail hoặc consumer tạo duplicate side effect. Không gán “verified” khi chưa có business oracles quan trọng.

## 23. Bài tập thực hành và hướng giải

### Bài tập A — Lập inventory

Ứng dụng dùng Spring Boot, PostgreSQL, Kafka, Redis, JUnit. Hãy phân loại build-time/test-runtime/production-runtime và chỉ ra nơi lấy resolved version cùng server version thực.

**Hướng giải:** dependency graph/JDK/Gradle, image/digest + server metadata, deployment manifest, migration versions. Không chỉ chép từ build file.

### Bài tập B — Chọn gate khi nâng JDBC

Một PR chỉ nâng PostgreSQL JDBC driver. Chọn ít nhất sáu kiểm chứng ngoài context startup.

**Gợi ý:** TLS/auth, UUID/JSON/timestamp/decimal mapping, commit/rollback, constraints/SQLSTATE, isolation/locking, prepared statements, pool timeout.

### Bài tập C — Local PASS, CI Docker fail

Sau nâng image, local PASS nhưng CI container readiness timeout. Liệt kê năm nhóm nguyên nhân và evidence.

**Gợi ý:** image architecture, Docker engine API, network/mapped ports, image pull/auth, CPU/memory/wait strategy. Lấy container logs/health/CI architecture; không chữa bằng sleep dài.

### Bài tập D — Producer ack nhưng không có projection

Producer future success, consumer không commit row. Test hiện chỉ assert `send().get()`.

**Hướng giải:** producer ack không chứng minh consumer completion; phải có consumer thật, Awaitility chờ terminal DB state theo eventId, kiểm retry/DLT/offset nếu relevant.

### Bài tập E — Migration chỉ chạy trên DB rỗng

Staging fail khi thêm `NOT NULL` vào cột legacy chứa null.

**Hướng giải:** upgrade migration test từ schema cũ với legacy fixture; bổ sung backfill/expand-contract, verify post-migration constraint và app compatibility.

### Bài tập F — Bean override sau nâng framework

Unit test vẫn PASS nhưng service bị mock trong test HTTP cần verify real service.

**Hướng giải:** kiểm Spring bean graph/overrides và context cache; tách unit mock test với real integration path; không kết luận behavior thật từ mock.

### Bài tập G — Docker tag drift

Hai jobs dùng cùng tag image nhưng khác bytes.

**Hướng giải:** ghi digest/platform/server version từ runtime, pin khi cần reproducibility và có quy trình update pin. Cùng digest vẫn không bảo đảm same data/migration state.

### Bài tập H — Rollback sau event V2

App mới publish event V2, rollback app cũ chỉ hiểu V1.

**Hướng giải:** versioned event contract, backward/forward compatibility, staged producer/consumer rollout; event đã publish không tự hoàn tác.

### Bài tập I — Advisory transitive dependency

Scanner thấy HTTP client module lỗi; BOM upgrade vá được nhưng Testcontainers CI fail.

**Hướng giải:** so dependency graph, release notes, Docker/Testcontainers compatibility, targeted HTTP tests; không dùng random force override khi chưa rõ nguyên nhân.

### Bài tập J — Zero tests là green?

Trước nâng Gradle task chạy 180 integration tests, sau nâng task exit 0 nhưng executed = 0.

**Hướng giải:** gate phải FAIL/incomplete. Kiểm JUnit engine, useJUnitPlatform, tags, source set, test discovery/filter. Không tính zero tests là verification.

### Bài tập K — Unique lỗi ở commit

Sau nâng Hibernate, `repository.save` không throw nhưng transaction commit báo `23505`.

**Hướng giải:** save không đảm bảo flush; test immediate constraint dùng saveAndFlush/JDBC, test deferred/commit dùng transaction thật; đọc SQLSTATE ở cause chain.

### Bài tập L — Canaries và stop condition

Chọn bốn metrics có thể phản ánh compatibility và nêu cách chốt stop condition.

**Hướng giải:** HTTP error/latency, DB constraint failures, Kafka lag/DLT, Redis errors, transaction rollback. Threshold theo SLO/baseline thực, không bịa.

## 24. Checklist trước khi chấp nhận upgrade

### 24.1. Inventory, risk và version compatibility

- [ ] Có source Git SHA, change scope, dependency graph before/after.
- [ ] JDK/Gradle/Spring Boot/JPA/JDBC/Testcontainers/JUnit versions đã được ghi.
- [ ] Docker images, registry, digest/platform (khi cần) và server version thực đã xác minh.
- [ ] Có release notes/upgrade guide/support matrix cho target; chưa rõ thì ghi unknown.
- [ ] BOM/lockfile/version catalog nhất quán; override có lý do và expiry plan.
- [ ] Security advisory/SBOM/provenance evidence đầy đủ nếu mục tiêu là vá CVE.

### 24.2. Behavioral test gates

- [ ] Compile/unit/Spring context startup đạt.
- [ ] Test discovery/executed/skipped counts đúng, không silently skip Docker tests.
- [ ] PostgreSQL Testcontainers dùng đúng engine với migrations thật.
- [ ] Fresh install và legacy upgrade path được kiểm khi applicable.
- [ ] NOT NULL/UNIQUE/FK/CHECK, transaction commit/rollback, optimistic conflicts đạt.
- [ ] JPA save/flush/commit test đúng boundary, không đọc dữ liệu chưa commit.
- [ ] HTTP contracts positive/negative giữ stable status, payload, headers, error code.
- [ ] Kafka producer/consumer/idempotency/retry/DLT và offset policy được kiểm nếu affected.
- [ ] Redis cache/TTL/lock/serialization được kiểm nếu affected.
- [ ] HTTP client timeout, TLS/auth và provider error classification được kiểm nếu affected.
- [ ] CI runner sạch có Docker image/platform, không chỉ local PASS.
- [ ] Parallel execution/fixtures/container lifecycle không gây false positives.
- [ ] Performance/flaky rates được so với baseline thích hợp.

### 24.3. Evidence và release safety

- [ ] Evidence bundle có Git SHA, versions/digests, CI run/attempt ID, test result.
- [ ] Có correlation/eventId, SQLSTATE, exception type, observed state khi fail.
- [ ] Không bịa commit/consumer completion nếu chưa quan sát.
- [ ] First failure được giữ dù rerun PASS.
- [ ] Logs đã redacted; không leak token, passwords, PII.
- [ ] Đã review rollout/canary và stop conditions theo SLO.
- [ ] Binary rollback được kiểm với schema và event formats mới.
- [ ] Database storage/migration recovery có phương án thực tế.
- [ ] Broker rolling/client schema compatibility có test/staging khi cần.
- [ ] Không gọi upgrade “đã kiểm chứng” cho bất kỳ critical gate nào chưa chạy.

## 25. Tổng kết

**Nâng cấp dependency hạ tầng, image và framework có kiểm chứng là quản lý hợp đồng, dữ liệu và bằng chứng**, không đơn giản là thay version rồi xem build xanh. BOM/dependency graph và release notes cho biết phạm vi đổi; Spring TestContext, JUnit và Testcontainers giúp kiểm tương tác thật; JDBC/JPA, Kafka, Redis, HTTP clients và migration tests xác nhận invariant nghiệp vụ.

Quy trình đáng tin là: **baseline tái hiện được → nâng các lớp có chủ đích → compile/unit/test discovery → schema/data migration → API/DB/messaging/cache oracles → CI sạch và rủi ro concurrency → lưu evidence → canary/rollout cùng rollback hoặc forward-fix plan**. Không đồng nhất producer acknowledgement với consumer completion, `save` với DB commit, ORM annotation với database constraint, hay container ready với application behavior đúng.

Một thay đổi chỉ được xem là kiểm chứng đến mức **những contract đã thực sự được kiểm**, với khoảng trống coverage được nêu rõ. Biết chính xác đã đổi gì, thử gì, điều gì đúng, điều gì chưa biết và cách phục hồi khi production khác với test chính là cơ sở bảo trì integration tests ổn định trong CI.
