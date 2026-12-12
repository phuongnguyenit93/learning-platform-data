# Phân loại thất bại theo context, cấu hình, dữ liệu, kết nối và hành vi

Một integration test khởi động Spring Boot, kết nối PostgreSQL Testcontainer, gọi HTTP endpoint và chờ Kafka consumer cập nhật trạng thái đơn hàng. Trên máy lập trình viên test chạy xanh; CI báo lỗi. Stack trace cuối cùng chỉ có `AssertionFailedError: expected COMPLETED but was PENDING`. Nếu sửa timeout ngay, test có thể vẫn đỏ vì migration chưa chạy. Nếu reset database, test có thể vẫn đỏ vì Spring context đang giữ datasource trỏ tới mapped port cũ. Nếu retry toàn bộ suite, lỗi có thể biến mất nhưng nguyên nhân chưa được xác định.

**Phân loại thất bại theo context, cấu hình, dữ liệu, kết nối và hành vi** là kỹ năng chẩn đoán cốt lõi của chương **Chẩn đoán và bảo trì**. Trong mô-đun `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, ta xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI. Khi một test thất bại, nhiệm vụ đầu tiên là xác định **ranh giới nào không hoạt động và loại bằng chứng nào phân biệt các giả thuyết**, rồi mới sửa.

Một test failure không đồng nghĩa production behavior sai. Nó có thể là lỗi khởi tạo ApplicationContext, property/profile sai, fixture/schema lệch, network/container không sẵn sàng, hoặc ứng dụng thực sự vi phạm business contract. Ngược lại, test xanh cũng không tự chứng minh mọi dependency đã hoạt động đúng: test có thể vô tình gọi stub, đọc dữ liệu cũ, không đợi async effect hoặc chỉ kiểm response status.

**Sau bài học, người học có thể:**

- Phân biệt test assertion failure, test setup failure, infrastructure failure, timeout, flaky failure và test harness defect.
- Phân loại triệu chứng theo năm nhóm chính: **context, configuration, data, connectivity, behavior**.
- Thu thập evidence theo thời gian: test JVM, Spring context, container, database, HTTP client/server, broker và consumer.
- Đọc stack trace, root cause chain, SQLState, HTTP status, broker error và container state đúng ranh giới.
- Dùng Spring TestContext, JUnit, Testcontainers, PostgreSQL, MockMvc/WebTestClient và messaging test support để khoanh vùng.
- Phân biệt context load failure với bean wiring/property mismatch; DB schema/data error với network failure; broker publish với consumer processing.
- Xác minh transaction commit/rollback, async completion, retries, idempotency và resource ownership.
- Viết failure report có test ID, phase, correlation, environment, safe diagnostics và reproduction command.
- Quản lý flaky tests, quarantine, retry policy, dependency upgrades, CI health và runbooks.
- Thực hiện maintenance có kiểm soát mà không che lỗi bằng tăng timeout, sleep hoặc reset toàn bộ state.

## 1. Năm nhóm thất bại chính

| Nhóm | Câu hỏi chẩn đoán | Dấu hiệu thường gặp |
|---|---|---|
| **Context** | ApplicationContext/TestContext có tạo đúng và sống đủ lâu không? | Bean creation failure, context cache, stale bean/container |
| **Configuration** | Test có chạy đúng profile, property, credentials và endpoint không? | Missing property, wrong URL, wrong active profile |
| **Data** | Schema, migration, fixture và transaction state có đúng không? | Missing table, constraint violation, stale rows, uncommitted fixture |
| **Connectivity** | Process có kết nối được dependency và protocol không? | Connection refused, DNS/TLS timeout, broker unavailable |
| **Behavior** | Các thành phần kết nối được nhưng có thực hiện đúng contract không? | Wrong status, incorrect state transition, duplicate event |

Năm nhóm này là **điểm bắt đầu phân loại**, không phải các hộp loại trừ nhau. Ví dụ Spring context có thể load thành công nhưng DataSource configuration sai, sau đó test gặp connectivity failure. Một HTTP request có thể nhận `500` do behavior bug, nhưng root cause lại là data constraint. Hãy ghi **failure category chính** và các yếu tố góp phần thay vì ép một lỗi phức tạp vào một nhãn duy nhất.

### 1.1. Failure taxonomy mở rộng

| Nhóm bổ sung | Ví dụ | Cách xem |
|---|---|---|
| Lifecycle | Container dừng trước context | So sánh context/container lifetime |
| Concurrency/isolation | Chỉ fail khi parallel | Order, shared resources, lock/worker |
| Time/determinism | Flaky gần deadline | Clock, scheduler, polling, seed |
| Resource capacity | Pool exhausted, OOM | CPU, memory, DB connections, thread pool |
| Test harness | Assertion chạy quá sớm/sai fixture | Review test logic và observation boundary |

### 1.2. Phân biệt symptom, cause và contributing factor

- **Symptom:** test nhận `Connection refused`.
- **Immediate cause:** không có process lắng nghe ở host/port đang được dùng.
- **Root cause có thể:** container chưa start, container đã stop, mapped port cũ, service binding sai hoặc context cache stale.
- **Contributing factor:** parallel tests dùng container lifecycle khác nhau; log không ghi JDBC endpoint alias.
- **Corrective action:** sửa lifetime/property binding, thêm test chẩn đoán container readiness và context reuse.

Không gọi “Docker lỗi” là root cause khi chưa biết test đang kết nối tới địa chỉ nào và container state ra sao.

## 2. Quy trình triage: đi từ failure phase tới dependency boundary

```mermaid
flowchart TD
    A["Test failed"] --> B{"Failure phase?"}
    B --> C["Context bootstrap"]
    B --> D["Before / fixture setup"]
    B --> E["Request / operation"]
    B --> F["Async wait / assertion"]
    C --> G["Inspect bean graph, profiles, properties"]
    D --> H["Inspect schema, migrations, fixture, transaction"]
    E --> I["Inspect HTTP, DB, broker and dependency boundary"]
    F --> J["Inspect completion signal, retries, clocks, consumers"]
    G --> K{"Evidence identifies cause?"}
    H --> K
    I --> K
    J --> K
    K -- Yes --> L["Fix root cause + focused regression"]
    K -- No --> M["Capture safe diagnostics / reproduce"]
    M --> K
```

Thực hiện theo thứ tự:

1. Xác định **test method/class, phase, attempt, CI shard và failure time**.
2. Đọc assertion đầu tiên và toàn bộ root cause chain; đừng chỉ nhìn dòng cuối.
3. Kiểm test setup đã hoàn thành chưa: context, container, migrations, fixture.
4. Kiểm dependency boundary gần nhất: endpoint/port, DB transaction, broker metadata, HTTP response.
5. So sánh với một lần chạy xanh gần nhất: code revision, environment, seed, config, container image, test order.
6. Thu hẹp bằng cách chạy riêng test hoặc một scenario nhỏ; giữ nguyên điều kiện có thể gây lỗi.
7. Sửa nguyên nhân, thêm regression assertion/diagnostics rồi chạy lại test mục tiêu và suite liên quan.

### 2.1. Không retry trước khi ghi lại evidence

Retry có thể tạo một lần chạy mới với container port, fixture IDs, random seed, broker offset hoặc thread scheduling khác. Nếu failure chỉ xuất hiện một lần, lần chạy thứ hai xanh không chứng minh lỗi đã biến mất. Trước retry, lưu tối thiểu:

- Git revision và test selector.
- Test ID, phase, attempt, shard/fork.
- Seed/case index nếu có random fixtures.
- Active profiles và tên các property sources (không values secrets).
- Container image/tag, lifecycle state và safe endpoint alias.
- DB migration/schema version và owned row counts.
- HTTP status/error code, broker topic/group aliases, event stage.
- CI resource limits và timing/timeout values.
- Sanitized logs/traces gắn correlation ID.

### 2.2. Một failure report ngắn nhưng có ích

```text
testId        = OrderFlowIT.publishesAfterCommit
phase         = ASYNC_ASSERTION
category      = BEHAVIOR / EVENT_NOT_OBSERVED
attempt       = 1
gitRevision   = 4b8f... (example)
profile       = integration-test
dbImage       = postgres:16-alpine
dbState       = READY
migration     = V042
httpStatus    = 201
outboxRows    = 1 (committed)
producerAck   = CONFIRMED
consumerState = NOT_OBSERVED
elapsedMs     = 15000
scenarioAlias = order-flow-17
```

Đây là report minh họa. Nó giúp phân biệt service đã commit outbox và producer đã nhận ack nhưng consumer chưa được quan sát. Không kết luận “Kafka không publish” chỉ từ consumer state.

## 3. Failure phase: test thất bại ở bước nào?

| Phase | Việc test đang làm | Nhóm cần kiểm đầu tiên |
|---|---|---|
| Discovery | JUnit không tìm thấy test/engine | Build/test configuration |
| JVM bootstrap | Class loading, static initialization | Classpath, JDK, static initializer |
| Context bootstrap | Tạo Spring beans | Context/configuration |
| Container startup | Khởi động Postgres/Kafka | Docker/runtime/connectivity |
| Schema setup | Chạy Flyway/Liquibase/DDL | Data/schema |
| Fixture setup | Insert seed data, mock/stub | Data/transaction |
| Action | HTTP/service/message operation | Behavior/connectivity |
| Observation | Query DB/receive message | Transaction/async/connectivity |
| Assertion | So actual với expected | Behavior/oracle |
| Teardown | Stop worker, delete fixtures | Lifecycle/cleanup |
| Report/upload | Tạo JUnit XML/artifacts | Test harness/CI permissions |

Nếu test fail trong `@BeforeAll`, business method chưa hề chạy. Nếu fail ở `@AfterEach`, assertion nghiệp vụ có thể đã pass nhưng test vẫn được báo failed vì cleanup. Report nên chỉ rõ **failure phase** để tránh debug nhầm application code.

## 4. Chẩn đoán lỗi Spring TestContext và ApplicationContext

Nếu lỗi xảy ra trước test method, bắt đầu từ **root cause của context bootstrap**:

- Bean nào thất bại khi tạo? Đọc nguyên nhân sâu nhất trong `Caused by` chain.
- Có constructor dependency không tồn tại hoặc circular dependency không?
- Active profile nào đang được bật? `@ActiveProfiles` và runtime property có trùng ý định không?
- Conditional bean có bị disable do thiếu property/class/bean khác?
- Một test dùng `@MockBean`/`@MockitoBean` hoặc test configuration có làm thay đổi context cache key không?
- Context có đang được reuse sau khi dependency/container cũ đã dừng không?
- Test listener/initializer có chạy trước khi bean được tạo không?

### 4.1. Ví dụ một context load failure

```text
Failed to load ApplicationContext
  ...
Caused by: BeanCreationException:
  Error creating bean with name 'orderService'
  ...
Caused by: UnsatisfiedDependencyException:
  No qualifying bean of type 'PaymentGateway'
```

**Phân loại ban đầu:** context/wiring. Đây không phải HTTP connectivity failure vì test chưa tạo request. Kiểm component scan, configuration class, profile, conditional annotations và bean override. Đừng thêm một mock global vội vàng nếu mục tiêu là kiểm real integration giữa service và payment adapter.

### 4.2. Dùng context diagnostics có mục tiêu

```java
@SpringBootTest
@ActiveProfiles("integration-test")
class OrderFlowIT {

    @Autowired ApplicationContext context;

    @Test
    void expectedAdaptersAreLoaded() {
        assertThat(context.containsBean("orderService"))
            .isTrue();

        assertThat(context.getBeanNamesForType(
            PaymentGateway.class
        )).isNotEmpty();
    }
}
```

Đây là kiểm wiring hữu ích nếu bean presence thuộc contract của test configuration; nó không thay kiểm gateway thực. Khi cần xem condition evaluation, dùng Spring Boot condition evaluation report/logging ở mức phù hợp và chỉ attach phần safe; tránh dump toàn bộ environment chứa secrets.

### 4.3. Context cache: cache hit hay stale reference?

Spring TestContext cache tái sử dụng context khi các configuration metadata tương thích. Khi test class B fail nhưng A pass, so:

- Context ID hoặc safe context alias.
- Active profiles và configuration classes.
- Property source names/overrides (không log secret values).
- Bean overrides/mocks và dynamic property registrations.
- Container lifecycle/mapped port mà bean đã capture.
- Context close events và executor/listener shutdown.

Một context cache hit tự thân không phải bug. Nếu bean mutable giữ test-specific data, cần sửa ownership/cleanup; nếu context reuse trỏ tới container đã dừng, phải sửa lifecycle alignment.

### 4.4. Khi nào dùng `@DirtiesContext` trong chẩn đoán?

Dùng có chủ đích để xác minh một giả thuyết: “lỗi biến mất khi context được tạo mới”. Nếu có khác biệt, đó là evidence context-level state/lifecycle có liên quan, chưa phải root cause hoàn chỉnh. `@DirtiesContext` không xóa static fields, external DB rows, Redis keys, Kafka offsets hay system properties. Đừng giữ annotation như workaround vĩnh viễn khi chưa biết bean nào làm bẩn context.

## 5. Phân loại lỗi configuration

Configuration quyết định **test kết nối tới đâu, bằng credentials nào, bật adapter nào và áp dụng contract nào**. Các lỗi thường gặp:

| Symptom | Nguyên nhân khả dĩ | Evidence cần xem |
|---|---|---|
| Placeholder unresolved | Thiếu property/profile | Property key/source name |
| Kết nối nhầm database | URL/active profile sai | Host alias, database name alias |
| Bean production bị thay bởi fake | Conditional/profile/mock config | Bean type/source |
| Container port hardcoded | Dùng port mặc định thay mapped port | Mapped endpoint |
| TLS handshake fail | Truststore/cert/protocol config | TLS error category, cert alias |
| Auth 401/403 | Token audience/scope/issuer | Auth mode, claim presence, safe error |
| Migration chạy nhầm schema | Schema/search_path config | Schema alias, migration target |
| Test chỉ fail trên CI | Env vars/secret injection khác | Config source precedence |

### 5.1. Property precedence và profile

Một ứng dụng có thể nhận properties từ defaults, profile-specific files, environment variables, system properties, command line, test annotations và dynamic properties. Thứ tự chính xác phụ thuộc framework/version/context; không đoán rằng file `application-test.yml` luôn thắng mọi nguồn.

Ví dụ cấu hình test:

```java
@SpringBootTest(properties = {
    "feature.order-events=true",
    "spring.jpa.hibernate.ddl-auto=validate"
})
@ActiveProfiles("integration-test")
class OrderFlowIT {
}
```

Khi test cần endpoint container động, dùng `@DynamicPropertySource` hoặc integration mechanism tương ứng để đưa URL runtime vào context. Không hardcode `localhost:5432` trong khi Testcontainers map port khác.

### 5.2. Kiểm property source mà không in secret

Có thể log/attach **tên nguồn** và tên key đã tồn tại, nhưng không dump toàn `Environment` hoặc `System.getenv()`:

```java
@Test
void requiredIntegrationPropertiesArePresent() {
    assertThat(environment.containsProperty(
        "spring.datasource.url"
    )).isTrue();

    assertThat(environment.containsProperty(
        "spring.datasource.username"
    )).isTrue();

    assertThat(environment.containsProperty(
        "spring.datasource.password"
    )).isTrue();
}
```

Presence checks không xác minh endpoint/credential hợp lệ. Dùng connection health/readiness để kiểm tiếp; không in password hoặc full JDBC URL nếu có userinfo/query secrets. Nếu cần so config, compare secret values trong memory rồi ghi boolean.

### 5.3. Tránh test profile vô tình bỏ qua integration path

`@Profile("!integration-test")`, conditional properties và fake adapters có thể khiến test chạy nhầm implementation. Xác minh bean type/qualifier và dependency graph ở test bootstrap. Nếu test có ý định kiểm real PostgreSQL/Kafka, phải xác nhận datasource/broker đang trỏ đúng Testcontainer thay vì embedded DB hoặc mock.

## 6. Chẩn đoán dữ liệu, schema và migration

Một database reachable vẫn có thể làm test fail do schema hoặc fixture. Phân biệt:

- **Schema mismatch:** thiếu table/column/index/constraint hoặc type khác.
- **Migration failure:** version checksum, ordering, lock, permissions.
- **Fixture failure:** insert sai FK, duplicate business key, invalid domain state.
- **Transaction visibility:** data chưa commit hoặc rollback ngoài dự kiến.
- **Stale state:** rows/cache/outbox từ test trước.
- **Query/oracle defect:** thiếu ORDER BY, assertion sai scope hoặc tính expected sai.

### 6.1. Đọc SQLState và constraint name

PostgreSQL SQLState giúp phân loại lỗi mà không cần dump full SQL values:

| SQLState | Nhóm thường gặp | Kiểm tra |
|---|---|---|
| `23502` | NOT NULL violation | Field required/fixture |
| `23503` | Foreign key violation | Insert order/parent fixture |
| `23505` | Unique violation | Duplicate key/isolation |
| `23514` | Check constraint violation | Domain bounds |
| `42P01` | Undefined table | Migration/schema/search_path |
| `42703` | Undefined column | Migration/version mismatch |
| `40001` | Serialization failure | Transaction retry/isolation |
| `40P01` | Deadlock detected | Lock order/concurrent transactions |
| `08001` / `08006` | Connection exception class | Connectivity/session |

SQLState là nhóm mã; kiểm vendor error/constraint name và context để xác định chính xác. Không đưa SQL bind values vào CI logs.

### 6.2. Migration diagnostics

Kiểm tra:

1. Database/container image và version.
2. Migration tool version/configuration.
3. Current schema/history table version.
4. Checksum mismatch hoặc migration chưa apply.
5. Search path/current schema và role permissions.
6. Lock đang giữ migration table/schema.
7. Test có vô tình bật `ddl-auto=create`/`create-drop` và che migration thật không?

Một test integration nên dùng schema setup gần production (Flyway/Liquibase migrations) nếu mục tiêu là xác minh tương thích. `ddl-auto=update` có thể tạo schema khác migrations production; test pass không bảo đảm deploy sẽ pass.

### 6.3. Fixture và transaction visibility

```java
@Test
void workerCanReadCommittedFixture() throws Exception {
    UUID tenantId = createTenantAndCommit();
    UUID orderId = createOrderAndCommit(tenantId);

    Future<?> future = executor.submit(
        () -> orderService.process(orderId)
    );

    future.get(10, TimeUnit.SECONDS);

    assertThat(readCommittedStatus(orderId))
        .isEqualTo("PROCESSED");
}
```

Helpers ở ví dụ phải commit trong transaction riêng trước khi submit worker. `@Transactional` trên JUnit thread không tự truyền transaction sang executor worker. Nếu fixture vẫn uncommitted, worker có thể không nhìn thấy row; nếu test rollback cuối method, worker writes đã commit vẫn còn. Query sau worker completion phải đọc từ committed transaction/connection mới.

### 6.4. Kiểm tra data contamination theo owner

Không chỉ query `COUNT(*)` toàn bảng. Dùng `tenantId`/`scenarioId`/business key thuộc test để kiểm exact records. Nếu có duplicate unique constraint, phân biệt deliberate idempotency test với namespace collision giữa CI shards. Cleanup theo owner và FK order; không truncate shared DB.

### 6.5. Time-dependent data

Rows có `created_at DEFAULT now()` hoặc expiry dựa DB clock không bị điều khiển bởi Java `Clock.fixed`. Kiểm app clock, DB clock, timezone và transaction timestamp semantics riêng. Không assert exact timestamps nếu contract chỉ yêu cầu một khoảng hoặc thứ tự; nếu time là subject, inject/kiểm soát đúng clock boundary.

## 7. Connectivity: xác định process nào không kết nối được tới đâu

Một thông báo `Connection refused` hoặc timeout chưa nói rõ dependency nào. Cần xác định **client process, destination alias, port/protocol, thời điểm và readiness state**.

### 7.1. Phân loại lỗi kết nối

| Triệu chứng | Nghĩa thường gặp | Kiểm tra kế tiếp |
|---|---|---|
| Connection refused | Host reachable nhưng không có listener/port bị reject | Service/container state, port binding |
| DNS resolution failure | Hostname không resolve | Network alias, resolver |
| Connect timeout | Không hoàn tất TCP handshake trong deadline | Route, firewall, overload |
| Read timeout | TCP connect xong nhưng response chậm | Server processing, pool, dependency |
| TLS handshake failure | TCP có nhưng TLS negotiation thất bại | Truststore, hostname, cert, protocol |
| Authentication failure | Kết nối tới service nhưng credentials/policy sai | User/role/scope |
| Connection reset | Peer/proxy đóng connection | Server logs, idle timeout, restart |
| Pool timeout | Client không lấy được connection từ pool | Leaked/long-held connections, pool capacity |

**Connect timeout** và **read timeout** khác nhau; tăng cùng một timeout có thể che việc server treo hoặc pool cạn. Ghi rõ timeout layer (DNS, TCP, TLS, pool acquisition, response) trong failure report.

### 7.2. Testcontainers readiness và mapped ports

```java
@Testcontainers
@SpringBootTest
class DatabaseConnectivityIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("integration_test");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {

        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }
}
```

Testcontainers thường map container port sang host port runtime; `getJdbcUrl()` là nguồn địa chỉ phù hợp. Không hardcode host port. Container “running” chưa chắc database **ready to accept connections**; dùng wait strategy/health check và JDBC connection probe phù hợp. Đảm bảo Spring context không reuse DataSource trỏ tới container đã dừng.

### 7.3. Xác minh readiness ở đúng protocol layer

- Docker container running: process/container còn tồn tại.
- TCP port open: listener nhận kết nối.
- PostgreSQL ready: server accept connection và hoàn tất startup.
- Application query ready: credentials, schema và permission đủ cho test.
- Broker ready: broker metadata/cluster state sẵn sàng.
- Consumer ready: group/member/subscription đã ổn định và có thể nhận records.

Một health endpoint có thể chỉ xác nhận process sống; nó không chứng minh schema migrations xong hoặc consumer subscribed.

### 7.4. Không in secrets khi chẩn đoán connection

Giữ host/service alias, port, database name alias, connection attempt count và exception category. Không log JDBC URL có password, SASL JAAS string, bearer token, private key, truststore password hay full environment variables. Nếu cần xác minh password đúng, thử connection và log success/failure boolean.

## 8. Chẩn đoán HTTP và phụ thuộc bên ngoài

Khi HTTP integration test fail, phân biệt client không kết nối được, server từ chối request, upstream lỗi và assertion sai:

| HTTP/network result | Cách diễn giải | Evidence |
|---|---|---|
| DNS/TCP/TLS exception | Request chưa tới application handler | Client exception category, destination alias |
| `401 Unauthorized` | Authentication thiếu/không hợp lệ | Auth scheme/presence, safe error code |
| `403 Forbidden` | Identity được nhận nhưng thiếu quyền theo policy | Principal/tenant alias, authorization outcome |
| `404 Not Found` | Route hoặc resource không tồn tại | Route template, operation key alias |
| `409 Conflict` | Business version/idempotency conflict | Stable error code, current state version |
| `422 Unprocessable Entity` | Validation/domain input rejected | Field path/error category |
| `429 Too Many Requests` | Rate limit/quota | Retry-After category, attempt |
| `5xx` | Server/upstream failure | Request ID, server error category |
| Read timeout | Request gửi được nhưng response không về kịp | Connect vs response duration |
| Connection reset | Peer/proxy đóng socket | Server restart/proxy logs |

Không coi mọi `500` là bug trong controller; có thể exception đến từ DB pool, migration/schema, downstream HTTP hoặc serializer. Cần trace từ request ID qua server logs, DB transaction và downstream calls.

### 8.1. MockMvc và RANDOM_PORT trả lời câu hỏi khác nhau

- `MockMvc` chạy qua Spring MVC test infrastructure trong cùng process; hữu ích cho routing, filters, serialization và controller/service integration mà không cần real TCP socket.
- `webEnvironment=RANDOM_PORT` khởi động web server thật trên port động; hữu ích để kiểm HTTP stack, server/client codecs, network binding, TLS/filter behavior và request concurrency.
- `WebTestClient` có thể dùng với WebFlux hoặc bind vào application context/server; xác định mode thực tế trước khi suy luận network.

Nếu MockMvc pass nhưng RANDOM_PORT fail, nghi server startup, port binding, client networking, TLS/filter behavior khác hoặc real thread/transaction boundaries. Không tự kết luận controller code sai.

### 8.2. External HTTP service: stub hay provider thật?

Một stub test xác minh mapping, timeout, retry, error translation và request contract theo scenario đã định. Nó không chứng minh provider thật đang healthy hoặc response production không thay đổi. Dùng sandbox/smoke tests riêng khi cần; không làm full CI suite phụ thuộc public API không ổn định.

### 8.3. DNS, proxy và TLS

Khi CI khác local, kiểm:

- Hostname dùng từ **test runner/container network**; `localhost` trong application container chỉ trỏ chính container đó.
- Docker network aliases/service names và network attachment.
- Proxy env/config, `NO_PROXY` và certificate chain.
- Hostname verification/SAN, expiry, intermediate CA, truststore.
- TLS protocol/cipher compatibility giữa JDK và server.
- Clock skew nếu certificate validity/token expiry phụ thuộc thời gian.

Không tắt TLS hostname verification hoặc dùng trust-all manager để “sửa test”; nếu test dùng cert self-signed, cài trust anchor test-only đúng cách.

## 9. PostgreSQL: chẩn đoán pool, transaction và lock

Một connection thành công không chứng minh transaction path đúng. Hãy phân biệt:

- Pool acquisition timeout: client chờ connection từ Hikari.
- TCP/DB connect error: chưa tạo session.
- Authentication/permission error: session/login hoặc query bị từ chối.
- SQL execution error: query/schema/constraint.
- Lock wait/deadlock: nhiều transactions tranh tài nguyên.
- Serialization failure: transaction isolation yêu cầu retry.
- Commit failure: lỗi xảy ra ở transaction completion, có thể sau statement cuối.
- Visibility issue: query ở transaction khác chưa thấy committed state.

### 9.1. Hikari diagnostics

Các tín hiệu hữu ích (nếu metrics được bật):

| Metric | Dấu hiệu |
|---|---|
| Active connections | Connections đang được mượn |
| Idle connections | Connections sẵn sàng |
| Pending threads | Threads chờ connection |
| Connection acquisition time | Thời gian lấy connection |
| Usage duration | Thời gian connection được giữ |
| Timeout count | Pool không cấp connection trong deadline |

Nếu active luôn chạm max và pending tăng, kiểm connection leaks, transaction dài, test parallelism và pool sizing. Tăng `maximumPoolSize` có thể chuyển nghẽn sang PostgreSQL max connections hoặc che một transaction không được đóng.

### 9.2. Transaction rollback và commit

```java
@Transactional
public void createOrder(CreateOrderCommand command) {
    Order order = repository.save(map(command));
    outboxRepository.save(OrderCreated.from(order));
}
```

Nếu test chỉ kiểm repository trong cùng transaction của caller, nó có thể thấy uncommitted state. Để chứng minh commit, thực hiện business call qua proxy/transaction boundary rồi query bằng transaction độc lập. Nếu test method cũng `@Transactional`, nhớ rằng transaction test-managed có thể rollback ở cuối; thiết kế assertion phải phản ánh transaction nào đã commit.

### 9.3. Lock và deadlock diagnostics

Khi test treo ở update:

- Kiểm query/transaction đang giữ lock và transaction đang chờ.
- Ghi table/constraint/operation alias; tránh log bind values.
- Xác minh test không mở transaction rồi chờ worker cần cùng row/connection.
- Xem lock order có nhất quán giữa service paths không.
- Dùng bounded timeout để test thoát và report lock category.
- Đừng thêm sleep trước query như cách “cho lock tự hết”.

`SELECT ... FOR UPDATE` có thể đúng nếu transaction ngắn và lock order ổn định. Integration test cần tạo hai operations có điều phối rõ để xác minh behavior; không phụ thuộc scheduling ngẫu nhiên.

### 9.4. SQLState là clue, không phải toàn bộ diagnosis

Một `23505` có thể là bug duplicate, fixture collision hoặc retry không idempotent; cần đọc constraint name và test-owned business key. Một `40001` có thể là expected under serializable isolation nếu ứng dụng retry đúng contract. Phân loại **expected concurrency outcome** với unexpected failure trước khi sửa code.

## 10. Kafka và messaging: tách broker, producer, consumer và business effect

Một luồng event có nhiều boundary:

```mermaid
flowchart LR
    APP["Application transaction"] --> OUT["Committed outbox"]
    OUT --> RELAY["Outbox relay"]
    RELAY --> PROD["Producer send"]
    PROD --> BROKER["Broker append/ack"]
    BROKER --> CONS["Consumer poll"]
    CONS --> HANDLER["Handler transaction"]
    HANDLER --> EFFECT["Committed business effect"]
```

Test cần xác định đang kiểm boundary nào. `outboxRows=1` chứng minh intent được commit; producer future success chứng minh mức ack theo config; consumer poll chứng minh record được nhận; processed ledger/business row chứng minh effect đã commit.

### 10.1. Một số lỗi Kafka thường gặp

| Symptom | Nhóm | Kiểm tra |
|---|---|---|
| Bootstrap server unreachable | Connectivity/config | Container readiness, advertised listeners |
| Metadata timeout | Broker/advertised address | Listener mapping và network |
| Serialization exception | Configuration/data/behavior | Serializer/schema compatibility |
| Authorization failure | Configuration/security | ACL, SASL, principal |
| Consumer không nhận | Subscription/group/offset | Group ID, assignment, start offset |
| Duplicate event | Behavior/delivery semantics | Retry, idempotency, event ID |
| Partition khác dự kiến | Key/partitioner | Key contract, partition count |
| Rebalance liên tục | Lifecycle/timeout | Session/poll interval, worker health |
| Commit offset thất bại | Consumer lifecycle/transaction | Ack mode, group generation |
| DLQ tăng | Consumer behavior/schema | Error category, retry policy |

### 10.2. Advertised listeners và Docker network

Trong Testcontainers, host-side test JVM và container-side application có thể cần **địa chỉ broker khác nhau**. `localhost` từ bên trong container không trỏ tới host test JVM; broker có thể advertise một listener mà client không resolve được. Dùng Testcontainers Kafka module/version tương thích và wiring endpoint theo nơi client chạy. Log endpoint alias/port (không credentials) và client location.

### 10.3. Consumer group và offsets

Test không nhận event có thể do offset đã ở cuối, consumer group dùng chung, `auto.offset.reset` không phù hợp, hoặc consumer chưa join group. Chỉ tạo group ID mới khi mục tiêu là một consumer test độc lập; nếu đang kiểm replay semantics, dùng group có chủ ý và ghi offset state. Không reset shared topic/group của test khác.

### 10.4. Retry và idempotency

Producer retry có thể dẫn đến duplicate delivery tùy delivery semantics/config. Consumer cần idempotency/deduplication theo event/business key. Test nên kiểm **logical business effect** và durable inbox/processed ledger, không chỉ số lần handler được gọi. Ghi attempt, event alias và terminal state để phân biệt retry thành công với duplicate effect.

### 10.5. RabbitMQ và các broker khác

RabbitMQ diagnostics thêm exchange/queue/binding, routing key, consumer ack/nack, redelivery flag và DLQ. Không gộp mọi broker error vào “Kafka-style timeout”; dùng protocol-specific evidence. Queue có thể được auto-delete/exclusive theo connection lifecycle, nên kiểm consumer connection và queue declaration đúng thứ tự.

## 11. Chẩn đoán behavior: dependency hoạt động nhưng contract sai

Khi context, configuration, data và connectivity đều được xác minh, chuyển trọng tâm sang business behavior:

- HTTP status/body/error mapping có khớp contract?
- Service có dùng đúng tenant, authorization và idempotency key?
- Transaction có commit các records cần thiết trong cùng atomic boundary?
- Outbox event có đúng type/schema/version và được phát sau commit?
- Consumer có xử lý event theo thứ tự/duplicate policy?
- Retry có lặp side effect hoặc bỏ qua lỗi?
- Cache invalidation có cập nhật đúng tenant/version?
- Response có trả state trước khi async job hoàn tất theo contract?

### 11.1. Đừng dừng ở HTTP status

```java
mockMvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content(requestJson))
    .andExpect(status().isCreated());
```

Status 201 là một assertion cần thiết nhưng chưa chứng minh DB row đã commit, outbox đã ghi hay message đã được consumer áp dụng. Bổ sung query committed state và event-specific completion markers theo phạm vi test.

### 11.2. Assertion phải phản ánh contract và đúng thời điểm

- `202 Accepted` thường xác nhận request được nhận để xử lý, không nhất thiết effect hoàn tất.
- `201 Created` thường cần xác minh resource được tạo theo contract; nếu persistence là synchronous, query committed row.
- HTTP timeout không cho biết server chưa commit hay đã commit mà response thất lạc.
- Message poll không cho biết handler transaction đã commit.
- Outbox row không cho biết broker đã nhận.
- DB count không có `WHERE scenario_id` có thể chứa rows cũ.

Viết assertion theo trạng thái được định nghĩa, không suy ra nhiều hơn bằng chứng quan sát.

### 11.3. So sánh expected/actual mà không mất diagnostic value

Failure message nên ghi test ID, operation alias, status, stable error code, tenant alias, row count và expected/actual predicate. Tránh in full DTO, token, SQL bind values hoặc message body. Khi cần exact payload replay, dùng synthetic fixture artifact có access/retention policy.

## 12. Async processing, timeout và eventual consistency

Một test đợi consumer hoặc background worker có thể fail vì:

- Worker chưa chạy hoặc chưa subscribe.
- Message chưa được broker append/ack.
- Consumer đã poll nhưng handler chưa commit.
- Event bị retry hoặc gửi vào DLQ.
- Test quan sát sai tenant/event ID.
- Deadline của test ngắn hơn SLA thực tế.
- Async worker chết nhưng exception không được propagate tới test.
- Test cleanup trước khi worker hoàn tất.

### 12.1. Xác định timeout layer

| Timeout | Chờ điều gì? | Triệu chứng khi hết hạn |
|---|---|---|
| Test method timeout | Toàn bộ method | Test bị interrupt/timeout |
| Future timeout | Worker result | Task chưa terminal hoặc blocked |
| Pool acquisition timeout | Connection từ pool | Pending threads |
| TCP connect timeout | Socket connect | Network/listener issue |
| HTTP response timeout | Server response | Slow handler/upstream |
| Kafka delivery timeout | Producer delivery | Broker/metadata/ack |
| Consumer poll/processing timeout | Consumer progress | Group/handler/DB |
| Awaitility deadline | Business condition | Condition chưa đúng trước deadline |

Đừng tăng tất cả timeout cùng lúc. Tìm layer hết hạn đầu tiên, đo elapsed time của các stages và kiểm resource saturation. Một test timeout 30 giây có thể bị gây bởi Hikari chờ 30 giây, không phải Kafka.

### 12.2. Awaitility theo business condition

```java
await()
    .alias("order event applied")
    .pollInterval(Duration.ofMillis(100))
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        assertThat(readCommittedProcessedCount(
            scenarioId, expectedEventId
        )).isEqualTo(1);
    });
```

Query phải lọc theo test-owned scenario/event IDs và đọc trạng thái đã commit. Awaitility polling không thay cho điều kiện terminal; nếu consumer có thể retry sau khi count=1, test deduplication còn phải đợi retry attempts kết thúc hoặc dùng processed ledger/worker completion marker.

### 12.3. Ghi timeline theo stage

```text
t+000 ms  request submitted
t+024 ms  HTTP 202 received
t+041 ms  outbox transaction committed
t+116 ms  relay picked event
t+173 ms  producer ack confirmed
t+240 ms  consumer poll observed
t+312 ms  handler transaction committed
```

Timeline trên minh họa. Trong test thật, ghi monotonic elapsed time trong process cho duration; timestamp wall-clock chỉ để đối chiếu logs giữa services, cần đồng bộ timezone/clock và correlation. Đừng suy causal order chỉ từ timestamps có clock skew.

## 13. Flaky tests: phân biệt lỗi không ổn định với lỗi tái hiện được

**Flaky test** là test có cùng code/test intent nhưng pass/fail không ổn định do một điều kiện không được kiểm soát hoặc quan sát. Không phải mọi intermittent failure đều vô hại: có thể nó phản ánh race/production defect thực.

### 13.1. Dấu hiệu và giả thuyết

| Dấu hiệu | Giả thuyết | Cách kiểm |
|---|---|---|
| Chỉ fail khi chạy parallel | Shared state/cleanup race | Same-JVM A/B, resource ownership |
| Chỉ fail trên CI | Resource limits/config/network | Compare environment, pool metrics |
| Retry lần hai pass | Timing/state/seed khác | Preserve exact first-attempt evidence |
| Fail gần fixed deadline | Timeout too tight hoặc slow dependency | Stage timing and capacity |
| Fail sau một test cụ thể | Contamination/order dependency | Run A→B, B→A |
| Fail ngẫu nhiên với same seed | Thread scheduling/external state | Operation trace, worker state |
| Chỉ fail sau upgrade | Compatibility/regression | Dependency diff, minimal reproducer |
| Assertion order thay đổi | SQL/collection ordering | Explicit ORDER BY/canonical set |

### 13.2. Phân biệt flaky harness với real concurrency bug

Nếu production có thể nhận hai requests đồng thời, một failure chỉ xuất hiện khi test parallel có thể là **lỗi thật**. Đừng gắn nhãn flaky rồi quarantine vô thời hạn. Tạo một reproduction có synchronization đúng, kiểm committed effects, idempotency và tenant boundaries. Nếu test harness tự dùng global fixture/reset gây race, sửa harness.

### 13.3. Không chữa bằng sleep hoặc retry vô hạn

`Thread.sleep(1000)` chỉ làm thay đổi xác suất scheduling; nó không chứng minh điều kiện hoàn tất. Retry test không giới hạn che failure và kéo dài CI. Nếu có retry policy cho hạ tầng transient, ghi từng attempt, giới hạn số lần, giữ kết quả attempt đầu và không retry business assertion deterministic như wrong total/authorization.

### 13.4. Random seed và replay

Với randomized fixtures, ghi master seed, case seed, case index và generator revision. Cùng seed chỉ tái tạo input khi algorithm/call order/config tương ứng giống; nó không tái tạo thread interleaving, broker offset, DB sequence hoặc provider response. Lưu minimized counterexample/request synthetic khi cần replay lâu dài.

## 14. Thu thập diagnostics an toàn và có cấu trúc

Một failure bundle có thể gồm:

```text
failure.json
  testId, phase, category, attempt
  gitRevision, JDK, build tool version
  active profile, safe config source names
  container image/tag, state, startup duration
  schema/migration version
  request/response status and safe error code
  DB committed counts for scenario
  broker topic/group aliases and stage
  elapsed timeline, timeout layer
  seed/case/reproduction selector
  sanitized exception category

logs/
  application-sanitized.log
  container-sanitized.log
  broker-sanitized.log
  junit-report.xml

NOT included:
  passwords, tokens, private keys, PII,
  raw SQL bind values, full message bodies,
  complete environment dumps
```

### 14.1. Structured log fields

Dùng fields có schema ổn định như `test_id`, `scenario_alias`, `phase`, `dependency`, `attempt`, `duration_ms`, `outcome`, `error_category`. Tránh đưa raw URL/query, Authorization, request body, SQL parameters hoặc exception message từ untrusted input.

### 14.2. Correlation IDs xuyên boundary

Một scenario ID test-owned có thể được truyền qua HTTP header, outbox metadata và message header để liên kết logs. Validate format/length và không đưa PII/secret vào ID. Nếu service tạo trace ID riêng, ghi mapping safe alias. Đảm bảo async tasks propagate context đúng và cleanup sau khi hoàn tất.

### 14.3. Exception chain và suppressed exceptions

Đọc cả:

- Exception test framework ở ngoài cùng.
- Cause chain (bean, SQL, socket, serializer).
- Suppressed exceptions từ cleanup/close.
- Worker future cause (exception bị wrap trong ExecutionException/CompletionException).
- Teardown failure xảy ra sau assertion.

Một test có thể fail ở assertion ban đầu, sau đó cleanup cũng fail; report nên giữ cả hai categories, không để cleanup exception che mất root failure đầu tiên.

### 14.4. Redaction là một phần của diagnostics

Không attach raw `Environment`, full JDBC URL, JWT, Kafka headers hoặc HTTP payload chỉ để debug. Dùng allowlisted projection, presence flags, safe error codes và owner aliases. Nếu sanitizer/collector fail, bỏ artifact nhạy cảm thay vì fallback raw. Failure report tốt phải **đủ phân biệt giả thuyết nhưng không phát tán dữ liệu**.

## 15. Testcontainers: diagnostics và lifecycle

Khi container-based integration test fail, xác minh:

1. Docker daemon/engine có sẵn trên runner không?
2. Container đã tạo/start chưa, exit code/state là gì?
3. Startup log cho biết service process ready hay crash?
4. Wait strategy đang đợi đúng readiness condition chưa?
5. Host mapped port/advertised listener mà client dùng là gì?
6. Spring context có giữ endpoint của container cũ không?
7. Container image tag/version có pin không?
8. Resource limits, disk, memory và parallel containers có đủ không?

### 15.1. Log container có ích nhưng cần giới hạn

```java
@Container
static final PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");

@Test
void databaseIsReady() throws SQLException {
    try (Connection connection =
             DriverManager.getConnection(
                 postgres.getJdbcUrl(),
                 postgres.getUsername(),
                 postgres.getPassword()
             )) {

        assertThat(connection.isValid(2)).isTrue();
    }
}
```

Ví dụ kiểm kết nối trực tiếp container; trong application integration test, thường để Spring DataSource wiring đi qua `@DynamicPropertySource`/`@ServiceConnection`. Không in credentials. Log PostgreSQL có thể chứa SQL errors hoặc statement values tùy config; chỉ attach theo safe policy.

### 15.2. Pin image version, tránh tag thay đổi ngoài ý muốn

`postgres:16-alpine` cố định major/minor family chưa nhất thiết pin digest bất biến. Với reproducibility cao, dùng version/tag/digest được tổ chức quản lý; nâng cấp có chủ đích và kiểm tương thích. Tránh `latest` trong CI vì behavior có thể đổi mà không có source diff của ứng dụng.

### 15.3. Container reuse và test contamination

Testcontainers reuse (nếu được bật/cấu hình) có thể giữ data giữa runs; static containers có thể dùng chung trong class/suite. Không assume fresh DB chỉ vì annotation `@Container` tồn tại. Tạo schema/database/tenant riêng hoặc reset đúng owner. Đảm bảo test context không sống lâu hơn backend mà nó tham chiếu.

### 15.4. Khi nào không cần Testcontainers?

- Unit tests cho mapping/business logic thuần: không cần database thật.
- Repository SQL/constraint/transaction behavior: Testcontainers phù hợp.
- HTTP adapter mapping: stub server có thể đủ.
- Kafka serialization/partition/retry semantics: broker test phù hợp.
- Provider uptime/credentials thực: smoke test riêng trong môi trường kiểm soát.
- Full application workflow: chỉ dùng full stack khi ranh giới tích hợp đó mang giá trị rõ.

Chọn dependency thật cho câu hỏi cần xác minh; đừng biến tất cả test thành full-stack vì chi phí, flakiness và diagnostics sẽ tăng.


## 16. Bảo trì integration test suite như một hệ thống

Một suite có thể xanh hôm nay nhưng xuống cấp dần: thời gian chạy tăng, tests flaky, container images lỗi thời, fixtures phụ thuộc thứ tự, mocks không còn phản ánh contract và failure reports không đủ thông tin. Maintenance cần **lịch, ownership, chỉ số và hành động** thay vì đợi CI đỏ hàng loạt.

### 16.1. Các chỉ số sức khỏe nên theo dõi

| Metric | Ý nghĩa | Cách dùng |
|---|---|---|
| Pass rate theo test và suite | Tần suất pass/fail | Tìm tests intermittent |
| First-attempt failure rate | Lỗi trước retry | Không để retry che instability |
| Flake rate | Fail rồi pass khi cùng revision/điều kiện | Ưu tiên triage |
| Median/p95 duration | Thời gian chạy điển hình/đuôi | Phát hiện suite chậm |
| Setup vs action vs assertion time | Thời gian theo phase | Xác định bottleneck |
| Context cache hit/miss | Chi phí Spring bootstrap | Tìm context churn |
| Container startup duration | Hạ tầng test | Pin image/readiness/resources |
| DB pool pending/timeouts | Saturation/leak | Pool/transaction diagnostics |
| Quarantined tests count/age | Nợ kỹ thuật | Owner và deadline |
| Failure category distribution | Context/config/data/connectivity/behavior | Chọn đầu tư sửa |
| Test retries per build | Mức bất ổn | Theo dõi trend |
| Cleanup failures/resource leaks | Chất lượng lifecycle | Ngăn contamination |
| Dependency upgrade lead time | Độ trễ cập nhật | Lập lịch maintenance |
| Artifact size/retention | Chi phí và privacy | Giới hạn evidence |

Không tối ưu chỉ theo pass rate. Một test bị disable hoặc retry 5 lần có thể làm pass rate cuối cùng trông tốt nhưng che regression. Theo dõi **first-attempt result**, retry count và quarantine age.

### 16.2. Không dùng một ngưỡng flake cho mọi loại test

Một property-based stress test có xác suất/coverage khác smoke test deterministic; ngưỡng và cách diễn giải phải theo mục tiêu. Regression test deterministic fail một lần cần được xử lý như signal nghiêm túc. Một load/stress test có thể cần thống kê lặp lại, nhưng không nên gộp với correctness suite.

## 17. Failure ownership và quy trình triage

Mỗi test hoặc nhóm test cần có owner chịu trách nhiệm khi failure xuất hiện:

- Owner của application behavior (service/API).
- Owner của test fixture/harness.
- Owner của infrastructure/dependency.
- Owner của CI workflow/artifact.
- Owner của schema/migration và contract version.

### 17.1. Một workflow triage có trạng thái rõ

```mermaid
stateDiagram-v2
    [*] --> NewFailure
    NewFailure --> Classified
    Classified --> Reproducible
    Classified --> FlakySuspected
    Classified --> InfrastructureIncident
    Reproducible --> RootCauseFound
    FlakySuspected --> Reproduced
    FlakySuspected --> Quarantined
    Reproduced --> RootCauseFound
    InfrastructureIncident --> Mitigated
    RootCauseFound --> Fixed
    Mitigated --> Fixed
    Fixed --> RegressionAdded
    RegressionAdded --> Monitored
    Monitored --> [*]
```

Quarantine không phải trạng thái kết thúc. Một test quarantine cần owner, issue/reference, lý do, thời hạn review, risk note và tiêu chí quay lại CI. Không để quarantine vô thời hạn hoặc xóa test mà không ghi coverage gap.

### 17.2. Quarantine chỉ khi có lý do cụ thể

Có thể tạm quarantine một test gây block release trong khi root cause chưa sửa, nhưng cần:

- Giữ failure report và reproduction steps.
- Ghi behavior/risk mà test bảo vệ.
- Giao owner và due date.
- Chạy test trong job riêng nếu có thể để vẫn quan sát.
- Không quarantine các tests khác chỉ vì cùng suite chậm.
- Gỡ quarantine sau regression fix và xác minh stability trên môi trường liên quan.

Không retry một test fail do assertion deterministic rồi coi lần pass sau là bằng chứng xanh.

## 18. Bảo trì dependency, container image và test harness

Integration test phụ thuộc nhiều version: JDK, Gradle/Maven, Spring Boot/TestContext, JUnit, Testcontainers, PostgreSQL/Kafka image, JDBC driver, broker client, migrations, Awaitility và test stubs.

### 18.1. Upgrade theo ma trận tương thích

| Thành phần | Cần kiểm |
|---|---|
| JDK | Runtime/bytecode, TLS defaults, classloading |
| JUnit Jupiter/platform | Extension lifecycle, parallel behavior, engine discovery |
| Spring Boot/Framework | TestContext cache, bean overrides, transaction behavior |
| Testcontainers | Docker API, module/image support, wait strategy |
| PostgreSQL image/driver | SQL semantics, authentication, defaults, JDBC |
| Kafka client/broker | Protocol, advertised listeners, group/rebalance |
| Flyway/Liquibase | Migration discovery, checksum, locking |
| Gradle/Maven | Test forks, system properties, report formats |
| JSON/HTTP libraries | Serialization, exception diagnostics, client timeouts |

Đổi một dependency mỗi lần khi có thể; ghi versions và run targeted tests trước suite rộng. Khi phải upgrade nhiều thành phần, chia thành bước có commit/review riêng để xác định regression source.

### 18.2. Pin image và version có ý thức

Dùng container tags được quản lý, tránh `latest`. Khi cập nhật image, kiểm startup/readiness, migrations, SQLState, timezone/locale, default auth và resource requirements. Nếu dùng digest pin, quy trình refresh digest phải có owner và cadence; pin không có nghĩa bỏ maintenance.

### 18.3. Contract tests và real integration tests bổ sung nhau

Mock/stub tests nhanh để kiểm consumer/provider contract, nhưng có thể drift khỏi behavior thật. Integration tests với PostgreSQL/Kafka xác minh engine/protocol cụ thể, nhưng tốn thời gian hơn. Duy trì cả hai: contract tests phát hiện mismatch sớm, real dependency tests kiểm semantics mà mock không mô phỏng được.

### 18.4. Test fixtures cũng là code cần versioning

- Schema migrations và test data builders phải evolve cùng domain model.
- Factory không tự sinh invalid records cho happy-path tests.
- Golden fixtures cần review khi serializer/schema thay.
- Seeded generators cần ghi revision và replay cases.
- Synthetic datasets không chứa dữ liệu production.
- Cleanup/reset helpers phải được kiểm khi thêm bảng/outbox/side effects.

## 19. Refactor suite mà không làm mất coverage

Khi suite quá chậm, không xóa hàng loạt integration tests. Bắt đầu từ duration breakdown và failure value:

1. Loại duplicate setup/test cases chỉ khi có bằng chứng cùng contract được kiểm ở nơi khác.
2. Dùng một Spring context được cache khi cấu hình và lifecycle thực sự giống nhau.
3. Tách unit/adapter tests nhanh khỏi full end-to-end scenarios.
4. Dùng Testcontainers shared theo class/suite nếu data namespace và lifecycle an toàn.
5. Giảm fixture size không cần thiết nhưng giữ boundary cases.
6. Parallelize tests độc lập sau khi ownership/cleanup đúng.
7. Giữ một số tests end-to-end cho transaction/outbox/consumer path có rủi ro cao.
8. Đo lại p50/p95 và first-attempt failure sau refactor.

### 19.1. Chọn đúng layer cho failure

Nếu bug ở SQL constraint, repository integration test có thể cho signal nhanh hơn full HTTP+Kafka test. Nếu bug là HTTP auth/filter mapping, MockMvc hoặc RANDOM_PORT phù hợp hơn. Nếu bug là outbox-to-consumer delivery, cần broker và committed DB effects. Đặt test ở **tầng nhỏ nhất vẫn kiểm được contract liên quan**; giữ E2E khi cần chứng minh chuỗi thực.

### 19.2. Không gom quá nhiều assertions vào một test mơ hồ

Một workflow test có thể kiểm nhiều stages, nhưng khi fail phải biết stage nào sai. Dùng assertion messages/step labels và evidence theo boundary; tránh một assertion duy nhất so cả object lớn hoặc một test 500 dòng không có phase diagnostics. Ngược lại, đừng tách một business transaction thành các tests độc lập phụ thuộc state của nhau.

## 20. CI pipeline và báo cáo test

Một CI job nên tách các pha để failure được phân loại:

```text
1. Checkout / dependency resolution
2. Compile / test discovery
3. Start external test dependencies
4. Spring context bootstrap
5. Database migrations / fixture setup
6. Unit + integration test execution
7. Async completion / committed state assertions
8. Teardown / resource cleanup
9. JUnit XML and sanitized diagnostics
10. Artifact upload with explicit paths and retention
```

### 20.1. JUnit XML không phải chỉ để lưu số đỏ

Báo cáo nên giữ test name, class, duration, failure type và safe stack trace. Nếu assertion message chứa raw DTO/credentials, JUnit XML cũng có thể chứa dữ liệu nhạy cảm. Kiểm report file như một output channel; không chỉ kiểm console.

### 20.2. Tách test result và infrastructure result

Một pipeline có thể phân biệt:

- **FAILED:** assertion/behavior contract fail.
- **ERROR:** test setup/teardown/exception không nằm trong assertion path.
- **SKIPPED/QUARANTINED:** không chạy trong job chính theo policy.
- **INFRASTRUCTURE FAILURE:** Docker daemon, runner network, dependency unavailable.
- **CANCELLED/TIMEOUT:** deadline/hard cancellation, cần xác định layer.

Cách mapping phụ thuộc CI platform; quan trọng là không chuyển mọi failure thành “test flaky” và không retry application regression như một infrastructure blip.

### 20.3. Artifact paths explicit và safe

Upload đúng thư mục đã sanitize, giới hạn kích thước/retention/ACL. Không zip toàn workspace, raw database dump, environment files, HAR/PCAP hoặc Testcontainers logs chưa phân loại. Nếu artifact creation fail, giữ test failure và safe diagnostic metadata; không fallback raw logs.

## 21. Runbook: từ lỗi đầu tiên tới regression fix

Một runbook có thể dùng cho mọi integration test failure:

### 21.1. Bước 1 — Ghi lại failure identity

```text
test selector:
git revision:
build/job ID:
shard/fork:
attempt:
failure phase:
first exception:
root cause:
seed/case (if applicable):
```

### 21.2. Bước 2 — Chọn category chính

```text
[ ] CONTEXT
[ ] CONFIGURATION
[ ] DATA / SCHEMA / TRANSACTION
[ ] CONNECTIVITY / INFRASTRUCTURE
[ ] BEHAVIOR / CONTRACT
[ ] LIFECYCLE / CONCURRENCY
[ ] TEST HARNESS / ASSERTION
```

Có thể đánh dấu contributing categories, nhưng chọn một category chính để owner và dashboard không bị mơ hồ.

### 21.3. Bước 3 — Chụp evidence trước retry

- Spring context ID/profile/config source names.
- Container state/image/readiness/mapped endpoint alias.
- DB migration version, SQLState/constraint alias, committed row counts.
- HTTP status/error code, connect/response durations.
- Broker topic/group alias, producer/consumer stage and attempts.
- Worker/pool/resource metrics, phase timing.
- Sanitized logs/traces và test-owned scenario alias.

### 21.4. Bước 4 — Thu hẹp reproduction

Chạy test selector riêng, rồi nhóm test liên quan; giữ code revision, seed/case, profile, container images và fixture. Nếu nghi contamination, chạy A→B/B→A và parallel. Nếu nghi network, probe đúng từ process/container nơi client chạy. Nếu nghi transaction, đọc committed state từ connection độc lập.

### 21.5. Bước 5 — Sửa và xác minh

- Fix root cause.
- Thêm focused regression test.
- Chạy test mục tiêu và dependency boundary.
- Chạy suite liên quan và parallel nếu lỗi thuộc isolation.
- Xác minh cleanup/resources sau success và failure.
- Theo dõi first-attempt stability qua CI runs.
- Đóng/quarantine issue với owner và evidence.

## 22. Ví dụ chẩn đoán hoàn chỉnh: HTTP 201 nhưng consumer không cập nhật

**Triệu chứng:** `OrderFlowIT` gửi request, nhận `201`, nhưng đợi 10 giây vẫn thấy order ở trạng thái `PENDING`.

### 22.1. Đừng bắt đầu bằng tăng Awaitility timeout

Phân loại ban đầu là behavior/async observation. Cần tách stages:

```text
HTTP request accepted?
Order transaction committed?
Outbox row committed?
Relay selected row?
Producer received broker ack?
Consumer group subscribed/polled?
Handler completed?
Handler DB transaction committed?
```

### 22.2. Một bảng bằng chứng minh họa

| Stage | Observation | Kết luận tạm |
|---|---|---|
| HTTP | 201 | API nhận request và trả success |
| DB order | 1 committed row | Order transaction có commit |
| DB outbox | 1 pending row | Event intent đã commit |
| Relay | No attempt | Relay không xử lý row |
| Broker | No producer ack | Chưa có bằng chứng broker nhận |
| Consumer | No record | Chưa tới consumer |
| Business state | PENDING | Phù hợp nếu event chưa xử lý |

Root cause có thể là relay scheduler disabled trong profile test, query filter sai, relay thread chưa start hoặc lease bị giữ. Nếu tăng timeout nhưng relay không chạy, test chỉ chậm hơn.

### 22.3. Một trường hợp khác: broker đã nhận, consumer chưa apply

```text
HTTP = 201
Order row = COMMITTED
Outbox = PUBLISHED
Producer ack = CONFIRMED
Consumer poll = OBSERVED
Handler = RETRYING
Processed ledger = absent
Business state = PENDING
```

Lúc này connectivity tới broker không còn là giả thuyết chính. Kiểm handler exception, schema compatibility, DB transaction/permissions, retry policy và DLQ. Test cần attach error category và attempts, không dump raw event.

### 22.4. Chọn assertion terminal

Nếu contract yêu cầu eventual processing trong 5 giây, test phải chờ processed ledger/business state theo event ID với deadline 5 giây, và khi timeout attach stage timeline. Nếu contract chỉ yêu cầu outbox intent sau HTTP response, không assert consumer effect trong cùng test. Phạm vi assertion phải theo contract.

## 23. Ví dụ: phân biệt context/config/data/connectivity trong một DB failure

Triệu chứng đều có thể xuất hiện như “không query được orders”:

| Bằng chứng | Phân loại | Hướng xử lý |
|---|---|---|
| ApplicationContext không load do missing DataSource bean | Context | Wiring/conditional bean |
| DataSource URL property absent | Configuration | Profile/property source |
| `Connection refused` tới mapped port | Connectivity/lifecycle | Container/port/readiness |
| Login role lacks SELECT | Configuration/authorization | DB role grants |
| `relation "orders" does not exist` | Data/schema | Migration/schema/search_path |
| `duplicate key violates unique constraint` | Data/behavior | Fixture/idempotency |
| Query sees no uncommitted worker row | Transaction/data visibility | Commit boundary |
| Query waits then times out | Lock/pool/connectivity | DB lock/pool evidence |

Cùng một symptom cuối (“query fail”) có nhiều root causes. Error category phải dựa vào **exception + boundary evidence**, không chỉ tên test.

## 24. Xây một diagnostic probe có giới hạn

Một diagnostic probe là thao tác kiểm tra nhanh một dependency ở đúng boundary. Nó nên **nhỏ, có timeout, không ghi side effect nghiệp vụ và trả category rõ**. Ví dụ probe PostgreSQL:

```java
record DependencyProbe(
    String dependency,
    String outcome,
    long elapsedMillis
) {}

DependencyProbe probeDatabase(
        DataSource dataSource) {

    long start = System.nanoTime();

    try (Connection connection =
             dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement("SELECT 1");
         ResultSet result = statement.executeQuery()) {

        boolean valid = result.next()
            && result.getInt(1) == 1;

        return new DependencyProbe(
            "postgresql",
            valid ? "READY" : "UNEXPECTED_RESULT",
            TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - start
            )
        );
    } catch (SQLException e) {
        return new DependencyProbe(
            "postgresql",
            classifySqlException(e),
            TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - start
            )
        );
    }
}
```

`classifySqlException` là helper cần implement theo SQLState/category và không serialize raw exception message. Connection acquisition/query phải được giới hạn bởi pool/driver/network timeouts; method trên minh họa probe, không tự đặt timeout portable cho mọi driver.

### 24.1. Probe không chứng minh business readiness

`SELECT 1` chứng minh connection/query cơ bản hoạt động, không chứng minh migration đủ, role có quyền trên bảng cần thiết, transaction commit được hoặc application repository hoạt động. Probe có thể bổ sung schema version/permission query test-only, nhưng phải nói rõ mỗi probe xác minh điều gì.

### 24.2. Health check không nên tạo dữ liệu thật

Không dùng probe gửi payment, publish production-like event hoặc tạo order chỉ để biết dependency sống. Nếu cần kiểm end-to-end readiness, dùng test-owned tenant/resources và cleanup có kiểm soát; thường đó là smoke test riêng, không phải health probe chạy liên tục.

## 25. Failure category và evidence map

Bảng này liên kết mỗi nhóm failure với bằng chứng ưu tiên:

| Category | Evidence tối thiểu | Regression phù hợp |
|---|---|---|
| Context | Root cause bean, context alias, active profile | Context bootstrap/wiring test |
| Configuration | Property source names, safe endpoint alias, bean type | Config binding/condition test |
| Data/schema | Migration version, SQLState, constraint alias | Repository/schema integration |
| Connectivity | Destination alias, protocol stage, timeout layer | Dependency readiness/adapter test |
| Behavior | Expected/actual predicate, committed state, error code | Business integration regression |
| Lifecycle | Container/context/worker start-stop sequence | Lifecycle test |
| Concurrency | Scenario IDs, operation trace, lock/worker outcomes | Controlled concurrent scenario |
| Test harness | Test phase, assertion setup, fixture ownership | Harness unit test |
| Resource capacity | Pool/thread/container metrics and duration | Capacity-focused test/CI tuning |
| Time/determinism | Clock/zone/seed, polling timeline | Fixed-clock/replay test |

Không thu thập mọi loại diagnostics cho mọi failure. Chọn **category trước**, rồi attach các fields cần để phân biệt giả thuyết. Điều này giữ report ngắn và tránh log nhạy cảm.

## 26. Bảo trì runbook và dependency readiness theo lịch

Một nhịp maintenance có thể chia:

| Cadence | Việc cần làm | Output |
|---|---|---|
| Mỗi PR | Chạy focused integration tests và safe diagnostics | JUnit report |
| Mỗi ngày/đêm | Rotating seeds, parallel/order campaign, quarantine tests | Flake trend |
| Hàng tuần | Review first-attempt failures, duration p95, cleanup errors | Triage actions |
| Hàng tháng | Review JDK/framework/Testcontainers/container image updates | Upgrade plan |
| Theo schema change | Migration + rollback/compatibility test | Schema evidence |
| Trước release | Critical E2E, provider sandbox smoke, runbook check | Release readiness |
| Sau incident | Root cause, regression, evidence gaps, owner | Post-incident actions |

Cadence là ví dụ; chọn theo tần suất deploy, rủi ro domain và thời gian CI. Điều quan trọng là test failures không biến thành noise bị bỏ qua.

### 26.1. Owner và service-level expectation cho test suite

Mỗi suite nên có owner, thời gian chạy mục tiêu, reliability target, escalation route và policy quarantine. Nếu integration test là release gate, một test flaky có thể làm mất trust vào cả gate; phải xử lý reliability như một phần chất lượng sản phẩm.

### 26.2. Không để retry che first-attempt failures

Nếu policy retry infrastructure transient, report vẫn phải ghi attempt đầu. Dashboard nên hiển thị first-attempt pass rate và retry recovery rate riêng. Không biến “pass sau 3 lần” thành green tương đương pass lần đầu.

## 27. Bài thực hành: phân loại một lỗi CI từ đầu đến cuối

**Bối cảnh:** `OrderFlowIT.publishesOrderEvent` pass local, fail CI với `ConditionTimeoutException`. HTTP response là `201`, database có order row, nhưng test không thấy consumer effect trước deadline.

### 27.1. Thu thập failure identity

```text
testId          = OrderFlowIT.publishesOrderEvent
phase           = async-observation
attempt         = 1
profile         = integration-test
dbContainer     = postgres:16-alpine
brokerContainer = kafka-test-image-pinned
httpStatus      = 201
orderRows       = 1 committed
outboxRows      = 1 committed
consumerApplied = 0 observed
deadlineMs      = 10000
```

Đây là fixture data minh họa. Không attach raw request/token/message.

### 27.2. Phân loại giả thuyết

| Giả thuyết | Bằng chứng cần có | Kết quả ví dụ |
|---|---|---|
| Context relay bean không tồn tại | Bean presence/context report | Bean exists |
| Profile disable relay | Effective condition/property | `relay.enabled=false` |
| Outbox chưa commit | Committed DB query | 1 committed row |
| Broker unreachable | Producer metadata/send error | Chưa thử do relay disabled |
| Consumer group không join | Group membership/assignment | Không liên quan ở bước hiện tại |
| Handler lỗi | Consumer error/DLQ | Chưa nhận event |

**Root cause ví dụ:** profile integration-test đã tắt outbox relay, nhưng test kỳ vọng event publish. Đây là configuration/behavior contract mismatch, không phải Kafka connectivity failure.

### 27.3. Sửa và xác minh

1. Quyết định test có mục tiêu kiểm outbox intent hay full publish-to-consumer flow.
2. Nếu full flow, bật relay test-owned trong profile hoặc khởi chạy relay fixture rõ ràng.
3. Nếu chỉ kiểm transaction/outbox, đổi test expectation để không đợi consumer.
4. Thêm config assertion/probe xác minh relay mode theo đúng test intent.
5. Chạy lại test mục tiêu, suite cùng Spring context và parallel execution.
6. Ghi stage timeline mới; không tăng timeout để che relay disabled.

### 27.4. Một root cause khác có cùng symptom

Nếu relay enabled nhưng producer ack fail do advertised listener trỏ hostname container-only, category chuyển sang connectivity/configuration. Nếu producer ack confirmed nhưng consumer không join group, kiểm group/offset/lifecycle. Nếu consumer poll rồi handler rollback vì FK missing, category chuyển sang data/behavior. **Giữ category gắn với bằng chứng mới**, không cố bảo vệ nhãn ban đầu.

## 28. Bài tập thực hành mở rộng

### 28.1. Lab A — Context bootstrap failure

Tạo test configuration thiếu một adapter bean; ghi failure phase và root cause bean. Sửa bằng đúng profile/configuration hoặc bean registration. Tiêu chí: test chỉ kiểm context/wiring, không mock toàn bộ application khiến integration path biến mất.

### 28.2. Lab B — Property precedence

Tạo hai property sources với giá trị endpoint khác nhau, kiểm nguồn nào thắng theo cấu hình Spring version đang dùng. Ghi source names, không in secrets. Tiêu chí: test không hardcode assumption sai về precedence; endpoint runtime được bind qua dynamic properties khi dùng container.

### 28.3. Lab C — Migration/schema mismatch

Cố ý bỏ migration thêm cột hoặc chạy migration version cũ. Phân loại SQLState/undefined column và history version. Tiêu chí: test fail ở schema setup/repository phase với evidence đủ, không sửa bằng `ddl-auto=update` nếu production dùng Flyway/Liquibase.

### 28.4. Lab D — Connection refused vs pool timeout

Dừng PostgreSQL container trong một test và tạo một test khác giữ connection quá lâu. So sánh error categories và Hikari metrics. Tiêu chí: report phân biệt TCP connect với pool acquisition; timeout có bounds và resources được cleanup.

### 28.5. Lab E — Kafka producer/consumer stages

Tạo tình huống outbox commit, broker unavailable, rồi broker available nhưng consumer group chưa subscribe. Tiêu chí: report tách outbox intent, producer ack, consumer poll và committed handler effect; không gộp thành `messageSent`.

### 28.6. Lab F — Flaky test reproduction

Chạy test tuần tự, A→B/B→A, parallel và repeated với cùng seed. Tiêu chí: lưu first-attempt evidence, xác định shared state/timing source, không thêm sleep hay retry vô hạn.

### 28.7. Lab G — CI maintenance dashboard

Tạo bảng tổng hợp duration p50/p95, first-attempt failure, retry count, failure category và quarantine age. Tiêu chí: report phân biệt flaky/infrastructure/behavior; có owner và hành động cho từng quarantine.

### 28.8. Lab H — Safe diagnostics

Đưa synthetic canary vào JDBC URL, HTTP header/body và Kafka message; kiểm console/JUnit XML/artifact. Tiêu chí: diagnostics chỉ có safe aliases/category, không chứa canary raw hoặc secrets; artifact write failure không fallback raw.

## 29. Câu hỏi tự đánh giá

1. Vì sao một integration test failure không tự động chứng minh production behavior sai?
2. Năm nhóm failure chính của bài là gì?
3. Context bootstrap failure khác connectivity failure như thế nào?
4. Tại sao cần ghi failure phase trước khi sửa code?
5. Một root cause chain có ích hơn dòng exception cuối cùng ở điểm nào?
6. Spring TestContext cache có thể làm context stale trong trường hợp nào?
7. Vì sao context load pass không chứng minh mọi configuration đúng?
8. Property precedence và active profiles ảnh hưởng integration tests ra sao?
9. Vì sao không nên dump toàn bộ Spring Environment vào CI log?
10. `@DynamicPropertySource` giải quyết vấn đề nào khi Testcontainers dùng mapped ports?
11. Một SQLState `23505` có thể biểu thị fixture collision hay behavior bug thế nào?
12. `42P01` và `42703` gợi ý lỗi schema nào?
13. Vì sao `ddl-auto=update` có thể che migration defect?
14. Transaction test-managed trên JUnit thread có tự commit fixture cho worker thread không?
15. Tại sao query cùng transaction có thể nhìn thấy state mà transaction khác chưa thấy?
16. Sự khác nhau giữa connection refused, connect timeout và pool timeout là gì?
17. Container running có đủ chứng minh PostgreSQL ready không?
18. Health check process sống khác schema/application readiness ra sao?
19. Vì sao không nên tắt TLS hostname verification để làm test pass?
20. MockMvc và RANDOM_PORT kiểm các boundary khác nhau thế nào?
21. HTTP `202` chứng minh điều gì và không chứng minh điều gì?
22. Outbox committed, producer ack và consumer applied khác nhau ra sao?
23. Kafka advertised listeners gây lỗi trong Docker network thế nào?
24. Consumer group offsets có thể khiến test không nhận event ra sao?
25. Vì sao một event poll chưa chứng minh handler commit?
26. Khi nào SQLState `40001` là expected concurrency outcome?
27. Timeout nào có thể xảy ra trước: pool, TCP, HTTP hay test method?
28. Vì sao tăng mọi timeout cùng lúc làm diagnosis kém đi?
29. Awaitility nên chờ business condition nào thay vì chỉ chờ elapsed time?
30. Làm sao phân biệt flaky harness với real concurrency bug?
31. Vì sao retry lần hai pass không xóa ý nghĩa của first-attempt failure?
32. Seed cố định có tái hiện thread interleaving hoặc Kafka offsets không?
33. Những fields nào nên có trong safe failure bundle?
34. Vì sao exception message có thể chứa credentials hoặc payload?
35. Khi nào dùng Testcontainers, khi nào dùng stub/smoke test?
36. Container image `latest` tạo rủi ro maintenance nào?
37. Quarantine test cần owner, deadline và tiêu chí gì?
38. Tại sao dashboard cần first-attempt pass rate riêng?
39. Khi nào refactor suite bằng context reuse có thể làm nhiễm state?
40. Làm thế nào giữ coverage trong khi giảm thời gian full-stack tests?
41. Vì sao CI JUnit XML cũng là một kênh rò dữ liệu?
42. Một DB failure cần phân biệt context/config/data/connectivity ra sao?
43. Làm sao chứng minh test fail ở cleanup chứ không phải business assertion?
44. Khi nào một test chỉ nên kiểm outbox intent thay vì consumer effect?
45. Những bằng chứng nào cần lưu trước khi retry một flaky test?
46. Một test quarantine lâu ngày ảnh hưởng trust vào release gate thế nào?
47. Ai nên sở hữu failure: application team, test harness hay platform team?
48. Vì sao dependency upgrades nên có focused tests và version matrix?
49. Một maintenance cadence có thể gồm những hoạt động nào?
50. Khi root cause thay đổi theo evidence mới, tại sao phải cập nhật failure category?

## 30. Checklist chẩn đoán và bảo trì integration tests

- [ ] Mỗi failure report ghi test ID, phase, attempt, shard/fork và code revision.
- [ ] Đọc root cause chain, suppressed exceptions và worker future cause.
- [ ] Phân loại category chính: context, configuration, data, connectivity hoặc behavior.
- [ ] Ghi contributing factors như lifecycle, concurrency, time, capacity và test harness.
- [ ] Không retry trước khi lưu first-attempt evidence.
- [ ] Spring context failure được tách khỏi test method assertion failure.
- [ ] Active profiles, property source names và bean wiring được xác minh.
- [ ] Không dump secrets từ Environment/system properties.
- [ ] Context cache key/reuse và context ID được xem xét khi test phụ thuộc thứ tự.
- [ ] `@DirtiesContext` chỉ dùng khi context-level state cần reset có chủ đích.
- [ ] Dynamic container endpoints được inject đúng qua supported mechanism.
- [ ] Testcontainers container state, readiness, image tag và mapped ports được ghi.
- [ ] Context không reuse DataSource trỏ tới container đã stop.
- [ ] Migration tool/version/history/schema/search_path được xác minh.
- [ ] SQLState và constraint name được ghi an toàn.
- [ ] Không dùng `ddl-auto=update` để che migration failure.
- [ ] Fixture IDs/tenant/scenario thuộc test; query dùng exact ownership filter.
- [ ] Fixture cho async worker đã commit trước khi worker đọc.
- [ ] Assertion về commit đọc qua transaction boundary độc lập khi cần.
- [ ] Rollback của test thread không được giả là rollback worker commits.
- [ ] Cleanup theo tenant/scenario/FK order; không truncate shared database.
- [ ] Connect timeout, read timeout, pool timeout và test timeout được phân biệt.
- [ ] Destination alias/client location/protocol stage được ghi an toàn.
- [ ] DNS/proxy/TLS/hostname/truststore được kiểm khi CI khác local.
- [ ] Không dùng trust-all TLS hoặc tắt hostname verification để né lỗi.
- [ ] Health/readiness được kiểm ở đúng protocol và business dependency layer.
- [ ] Hikari active/idle/pending/timeout metrics được xem khi pool nghẽn.
- [ ] PostgreSQL lock/deadlock/serialization failures được phân loại đúng.
- [ ] HTTP MockMvc và RANDOM_PORT được chọn theo boundary cần kiểm.
- [ ] HTTP status được bổ sung committed DB/business assertions.
- [ ] HTTP 202 không bị hiểu là async processing đã hoàn tất.
- [ ] External stubs được phân biệt với provider thật/sandbox smoke tests.
- [ ] Kafka outbox intent, producer ack, consumer poll và consumer commit được tách.
- [ ] Kafka advertised listeners, group ID, offsets, partition và schema được kiểm.
- [ ] RabbitMQ exchange/queue/binding/ack/DLQ được kiểm theo protocol.
- [ ] Retry/idempotency được assert qua logical business effects.
- [ ] Awaitility/Future waits có deadline và terminal business condition.
- [ ] Không dùng `Thread.sleep` hoặc retry vô hạn làm workaround.
- [ ] Flaky tests được tái hiện theo order, repeat và parallel modes.
- [ ] Random seed/generator revision/counterexample được lưu khi có fixture random.
- [ ] Test evidence dùng allowlist; không log PII, credentials hoặc raw message.
- [ ] CI console, JUnit XML, traces và artifacts đều được phân loại.
- [ ] Artifact uploader chọn explicit safe paths, ACL và retention rõ.
- [ ] Failure category có owner và regression action.
- [ ] Quarantine có issue, owner, deadline, risk và exit criteria.
- [ ] Dashboard theo dõi first-attempt result, retries, flake rate và p95 duration.
- [ ] Dependency/image upgrades có compatibility matrix và focused tests.
- [ ] Test fixture builders/migrations/cleanup helpers được bảo trì cùng schema.
- [ ] Refactor suite dựa duration/failure value, không xóa coverage mù quáng.
- [ ] Runbook ghi cách reproduce, capture evidence, fix và verify.
- [ ] Sau fix chạy test mục tiêu, boundary tests và suite/parallel mode liên quan.
- [ ] Test report nói rõ điều đã quan sát và điều vẫn unknown.

## Kết luận

**Chẩn đoán tốt bắt đầu bằng việc xác định test thất bại ở phase nào và dependency boundary nào, sau đó phân loại theo context, configuration, data, connectivity hoặc behavior.** Một `ApplicationContext` không load, một DataSource trỏ sai port, một migration chưa chạy, một PostgreSQL lock timeout và một consumer chưa commit có thể cùng biểu hiện thành “integration test failed”, nhưng cần các cách xử lý hoàn toàn khác nhau.

Trong **JUnit, Spring TestContext và Testcontainers**, hãy lưu failure identity trước retry, đọc root cause chain, xác minh profiles/properties/container readiness/migration/transaction, rồi theo dõi request qua HTTP, outbox, broker, consumer và committed business effect. Dùng timeouts theo đúng layer, correlation theo scenario, evidence đã che dữ liệu nhạy cảm và assertions ở đúng terminal boundary. Với suite dài hạn, theo dõi first-attempt pass rate, flaky rate, duration, cleanup/resource leaks, quarantine age và dependency upgrades; mỗi failure cần owner, root cause và regression coverage.

Một integration test suite đáng tin không chỉ trả lời “xanh hay đỏ”. Nó phải giúp nhóm biết **điều gì đã xảy ra, ở đâu, dựa trên bằng chứng nào, cách tái hiện ra sao và cần bảo trì phần nào** — mà không che lỗi bằng sleep/retry, cũng không biến diagnostics thành một nguồn rò rỉ dữ liệu.


