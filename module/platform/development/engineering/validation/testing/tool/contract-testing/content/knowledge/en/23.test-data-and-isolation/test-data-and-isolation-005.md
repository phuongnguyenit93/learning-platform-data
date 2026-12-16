# Avoiding Dependencies on Shared Environments or Production Data

A contract test can pass on a developer's machine yet fail in CI because two runs simultaneously modify the same order, share the same Kafka topic, or read a record altered by another job. Worse still, if provider verification connects directly to a **production database, message broker, or API**, the test can alter live data, send real notifications, or inadvertently depend on state the team does not control.

In contract testing, the goal is to verify **the communication boundary between consumer and provider**: whether HTTP requests/responses or messages have the structure, status, headers, metadata, and semantics agreed upon by the other party. Results are only trustworthy when provider tests can recreate the necessary state, observe a deterministic response, and run repeatedly without relying on shared environments or production data.

This lesson explains how to design **test data isolation** and **environment isolation** for Java/Spring with Pact, Pact Broker, and Spring Cloud Contract. Topics include synthetic data, provider states, dedicated databases, Testcontainers, emulated brokers, build-scoped namespaces, parallel CI execution, cleanup, secret management, and handling external services. The goal is a reproducible, safe, traceable workflow: **each contract interaction has its own fixtures, each run has clear resource boundaries, and production data is never used as a test source**.

## 1. Why Do Shared Environments Make Contract Tests Unreliable?

Suppose provider `order-service` has this interaction:

~~~http
GET /v1/orders/ORD-42 HTTP/1.1
Accept: application/json
~~~

The Pact requires the response:

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000
}
~~~

The test's provider state is `order ORD-42 is paid`. If the test queries a shared database hoping record ORD-42 happens to exist, the outcome depends on whichever person or job created, updated, or deleted that order.

Common forms of coupling:

- **Shared database:** tests read data created by QA, developers, or other jobs; one test's cleanup deletes another test's data.
- **Shared message broker:** consumer tests accidentally read stale messages; two jobs share the same topic, queue, or consumer group.
- **Shared staging API:** responses depend on staging data, feature flags, deployment schedules, and other services' states.
- **Shared accounts:** one test changes a password, locks an account, exhausts quotas, or depletes balances needed by another test.
- **Shared file/object storage:** fixed object names get overwritten or accidentally deleted.
- **Shared cache:** stale data or cache invalidations from another job alter responses.
- **Clocks and schedules:** tests depend on wall-clock time, timezones, or cleanup schedules.
- **Real external services:** sending emails/SMS, creating payments, or firing webhooks causes uncontrolled side effects.

These dependencies create **flaky tests**: identical source code and contracts yield changing results depending on timing and execution order. They also keep a passing verification from cleanly representing provider code, because responses may originate from external data or services rather than test-defined fixtures.

### 1.1. Four Required Properties of a Test Environment

| Property | Question to Answer | Indicator of Success |
|---|---|---|
| Deterministic | Do identical inputs and fixtures yield identical responses? | Data, clocks, and dependencies are controlled |
| Isolated | Can this test affect another test? | Dedicated database/schema/namespace or container |
| Reproducible | Can it rerun on another machine and CI? | Dependencies and fixtures are explicitly declared |
| Disposable | Can resources be destroyed after tests without leaving debris? | Containers, databases, topics, and files have clear lifecycles |

You do not always need to spin up the entire production stack. Stand up **the exact boundary the contract test intends to verify**, replacing out-of-scope dependencies with controlled fixtures or test doubles.

## 2. Do Not Use Production Data as Fixtures

Production data often contains personal information, trade secrets, tokens, addresses, transactions, and live states. Using it directly in contract tests creates multiple problems:

1. **Privacy risk:** data can leak into logs, Pact artifacts, test reports, CI caches, or developer laptops.
2. **Side effects:** provider state handlers might update, delete, or emit messages affecting real entities.
3. **Instability:** production records change continuously with live business activity.
4. **Poor reproducibility:** you cannot guarantee a customer/order remains in the same state upon rerun.
5. **Over-broad permissions:** CI needs production read credentials, magnifying blast radius if secrets leak.
6. **Wrong purpose:** contract tests check interfaces, not whether a real customer currently holds specific data.

**Default rule: use synthetic data created by tests.** This data should be realistic enough to test schemas and business rules without representing real individuals or transactions.

Safe fixture example:

~~~json
{
  "orderId": "TEST-ORDER-7F31",
  "customerId": "TEST-CUSTOMER-91",
  "status": "PAID",
  "totalCents": 125000,
  "currency": "VND"
}
~~~

Names prefixed with TEST help identify test data, yet **prefixes alone do not create isolation**. If two jobs both write TEST-ORDER-7F31 to a shared database, they will still collide. Add test-run namespaces or dedicated resources.

### 2.1. If Production-Like Data Is Needed to Reproduce a Bug

Sometimes a defect only surfaces with complex shapes—accented names, long strings, many line items, large amounts, or rare state combinations. In such cases:

- Prefer crafting **synthetic fixtures** that mimic the required structure and traits.
- If derived from real sources, use only organization-approved processes that remove or synthesize identifying data and assess re-identification risk.
- Never copy production database dumps onto laptops, CI artifacts, Pact files, or logs for convenience.
- Never assume masking names or emails is sufficient when other fields remain identifying.
- Never store real tokens, session cookies, passwords, payment credentials, or secrets in fixtures.

Contract tests rarely need production data. They need **a representative contract example**, paired with suitable matchers so tests do not hinge on concrete IDs or timestamps.

## 3. Designing Fixtures Around Provider States

In Pact provider verification, the consumer describes preconditions via `given`; the provider implements them via provider state handlers. Example:

~~~text
given: "order ORD-42 is paid"
interaction: "a request for the paid order"
expected: HTTP 200 with status PAID
~~~

A provider state is **a data setup contract**, not a table name or SQL statement. The handler must establish the condition that the real request reads.

Java/Spring example:

~~~java
@State("order ORD-42 is paid")
void orderIsPaid() {
    orderFixture.createPaidOrder(
        "ORD-42",
        125000L,
        "VND"
    );
}
~~~

`OrderFixture` is a project-defined test component. It can call repositories, test data builders, or internal setup APIs in the test environment. It should never call production endpoints or use production accounts to mutate data.

### 3.1. Fixtures Must Be Idempotent

Pact may run multiple interactions or retry tests. Provider state handlers should behave safely on repeated runs:

~~~java
void createPaidOrder(String orderId, long cents, String currency) {
    repository.deleteById(orderId);
    repository.save(OrderEntity.paid(orderId, cents, currency));
}
~~~

This snippet is only safe if the repository resides in **a database dedicated to the test run** and orderId is properly namespaced. In a shared database, deleting by a fixed ID can wipe out another job's data. A better option is giving each job its own schema/database and seeding data via controlled transactions/setup.

Idempotency does not mean every fixture must delete first. Upserts or pre-suite test database resets work too. Choose a strategy suited to the storage engine while ensuring no out-of-scope data is touched.

### 3.2. State Names Should Describe Business Conditions

Good names:

~~~text
"order ORD-42 is paid"
"customer TEST-CUSTOMER-91 has an active subscription"
"inventory SKU-7 has five available units"
"payment PAY-TEST-12 has been declined"
~~~

Poor names:

~~~text
"insertOrder"
"runSql"
"setupCase3"
"callKafka"
"databaseReady"
~~~

Clear state names help reviewers understand which precondition the consumer requires while allowing the provider to refactor data preparation without exposing internal schemas.

### 3.3. A State Must Not Depend on Other Tests

Do not let state A create a customer and then have state B assume that customer already exists because test A ran first. Pact verifiers may run interactions in different orders or in parallel depending on configuration. Every state must prepare **its own interaction's preconditions in full**.

If multiple interactions need the same customer, each interaction should have a reproducible fixture or use immutable seeds in a dedicated database. Never share mutable singleton objects across tests.

## 4. Database Isolation: From Dedicated Schemas to Dedicated Containers

Isolation has multiple levels; pick the level matching your risk and runtime budget.

| Level | Example | Advantages | Limitations |
|---|---|---|---|
| Transaction rollback | Each test in its own transaction | Fast, low resource use | Does not always isolate server threads/async workers |
| Dedicated schema | Schema per test run on same DB instance | Separates data namespaces | Still shares instance, config, and quotas |
| Dedicated database | Temporary database per job | Cleaner data separation | Requires privileges to create/drop databases |
| Dedicated container | PostgreSQL Testcontainer per suite/job | Controlled version and lifecycle | Startup time and resource cost |
| Ephemeral instance | Temporary DB per pipeline | Strong isolation | Requires provisioning and cleanup infrastructure |

### 4.1. Transaction Rollback Is Not Always Enough

A Spring test annotated with `@Transactional` can roll back changes after the test finishes. Yet if Pact provider verification sends an HTTP request to a **real Spring Boot server** on another thread, the request may not join the test thread's transaction. Uncommitted setup data may be invisible to the server, or the server may commit side effects that the test transaction cannot roll back.

Similarly, asynchronous message consumers may run after the test thread finishes. Test transaction boundaries do not automatically span every thread, connection, or process.

Therefore, when provider verification runs over real HTTP sockets or brokers:

- Commit fixtures before the verifier sends requests.
- Use a dedicated database/schema per test run.
- Clean up data by namespace after the interaction/suite finishes.
- Do not assume test-thread rollbacks undo side effects in other workers.
- If using in-memory web tests in the same transaction, verify the actual transaction boundary.

### 4.2. PostgreSQL with Testcontainers

Testcontainers spins up databases with test-scoped lifecycles. Spring Boot test structure example:

~~~java
@Testcontainers
@SpringBootTest
class OrderProviderPactTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("contract_test")
            .withUsername("test")
            .withPassword("test");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
~~~

This uses Testcontainers JUnit Jupiter and Spring Boot; appropriate dependencies and an available Docker/container runtime on the machine/CI are required. Pin or manage image tags per policy so builds stay reproducible. Never use example container passwords like these in production.

A container can be shared across multiple tests in a suite to save time, but **never share mutable data between tests**. Reset schemas/fixtures or create test-specific namespaces.

### 4.3. Flyway/Liquibase Migrations Must Run Like Production

Test databases should run the application's real schema migrations rather than building a simplified schema totally unlike production. This keeps provider code running on an accurate structure. Still, migration tests do not prove zero-downtime rollout compatibility when old and new app versions run side by side; that requires a separate check.

If migrations depend on specific extensions, collations, or database features, use the matching database engine/version. H2 does not always emulate PostgreSQL or MySQL accurately.

## 5. Data Namespaces for Parallel CI Runs

Even when sharing a test database instance, collisions can be reduced using namespaces. For example, each job creates a prefix:

~~~text
contract-test/
  repository = order-service
  branch = feature/order-currency
  run = 1842
  attempt = 2
  namespace = ct-order-1842-2
~~~

Data IDs:

~~~text
ct-order-1842-2-ORD-42
ct-order-1842-2-CUSTOMER-9
~~~

Apply the namespace consistently to:

- Database schemas or tenant keys.
- Kafka topics/queues and consumer groups.
- Redis key prefixes.
- Object storage buckets/prefixes.
- Fake server routes/states.
- Temporary files and reports.
- Resources created by provider states.

Do not just prefix orderId and forget cache keys or queues. A test can read another run's cache entry or message even when the database is isolated.

### 5.1. Generating Safe Namespaces

Namespaces can combine the CI run ID and attempt with normalized service/branch names. Avoid raw branch names as identifiers if they contain invalid characters or collide after normalization. A short hash of branch/commit can disambiguate them.

Never hard-code a static namespace like `contract-test` across concurrent jobs. For job retries, decide explicitly whether retries reuse the namespace after cleanup or allocate a new namespace. Fresh namespaces generally carry lower risk of reading stale data.

### 5.2. Tenant-Level Isolation in the Application

Multi-tenant systems may use dedicated test tenants. However, a tenant acts as an isolation boundary only when every query, cache, event, and storage operation enforces tenant context correctly. A repository query missing a tenant filter can leak cross-tenant data.

In contract tests, assert that tenant context propagates to requests/handlers when it is part of the interface. Fixture data must belong strictly to the test tenant—never a real customer's tenant.

## 6. Isolating Message Brokers and Event Streams

Message contract testing requires extra care because queues/topics can retain leftover messages from earlier tests.

Risks:

- Two jobs subscribe to the same consumer group and split messages between them.
- A test reads an old message and passes falsely.
- One job purges a queue and wipes out another job's messages.
- Topic partitions/keys are not isolated.
- Retries/DLQs deliver messages after a test has finished.
- Real messages get published and trigger production consumers.

Ways to mitigate risks:

1. Use dedicated broker containers per suite or job when verifying transport.
2. When sharing a test broker, create namespaced topics/queues and consumer groups.
3. Use unique correlation IDs or event IDs per interaction.
4. Wait for messages matching a specific condition instead of reading "any next message."
5. Clean up only test-owned topics/queues within the namespace.
6. Disable or replace out-of-scope downstream consumers.
7. Never connect to production brokers.

### 6.1. Kafka Testcontainers

An integration test can start a Kafka container and pass dynamic bootstrap servers to Spring:

~~~java
@Testcontainers
@SpringBootTest
class OrderEventPublisherTest {

    @Container
    static KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka:3.8.0")
        );

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }
}
~~~

This illustrates the structure; choose Testcontainers images and APIs matching your dependency versions. If only checking message payload contracts via Pact MessageTestTarget, a Kafka container may be unnecessary. Add a broker only when testing producer adapters, topics, keys, headers, or delivery.

### 6.2. MessageTestTarget Does Not Replace Transport Isolation

Pact message provider verification can invoke payload-building methods directly. That checks event factories/serializers, yet does not automatically verify Kafka routing or RabbitMQ exchanges. Whenever tests include a real broker, provision dedicated topics/queues and prevent test messages from reaching production consumers.

## 7. Replacing External Services with Bounded Test Doubles

A provider may depend on payment gateways, email services, identity providers, address lookups, or third-party APIs. Contract tests for the order API typically should not call those live systems.

Choosing replacements:

| Dependency | Suggested Test Double | What Still Needs Separate Testing |
|---|---|---|
| Payment gateway | Stub HTTP server/WireMock or fake adapter | Contracts with gateway and payment flows |
| Email/SMS | Fake sender recording messages to a test sink | Templates, delivery integration |
| Identity provider | Test tokens/signed fixtures in sandbox | End-to-end authentication/authorization |
| Address lookup | Fixed stub responses | Mapping and fallbacks |
| Object storage | Local emulator/container or fake client | Permissions, lifecycle, cloud integration |
| Clock | Fixed Clock bean | Real scheduler/time behavior |
| Feature flags | Explicit test configuration | Config rollout and flag service |

A test double should have **deterministic behavior and fail on unexpected requests**. A stub server returning 200 for every URL can mask the provider calling the wrong endpoint or sending an invalid body. Declare expected requests and verify invocation counts.

### 7.1. WireMock for External HTTP Dependencies

Conceptual example:

~~~java
stubFor(get(urlEqualTo("/payments/PAY-7"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"paymentId":"PAY-7","status":"SETTLED"}
        """)));
~~~

Here the WireMock stub simulates the payment service that order-service depends on. It is **not the Pact provider mock server** of consumer tests; the two tools play distinct roles in the suite. When using stubs, verify requests and block outbound calls to production endpoints if the test attempts a misrouted call.

### 7.2. Fake Clock Instead of Waiting on Real Time

If responses contain expirations or date-dependent logic, inject `Clock`:

~~~java
@Configuration
class ContractTestClockConfiguration {

    @Bean
    @Primary
    Clock contractTestClock() {
        return Clock.fixed(
            Instant.parse("2026-12-12T10:00:00Z"),
            ZoneOffset.UTC
        );
    }
}
~~~

This makes timestamps reproducible. If the consumer only needs a valid ISO timestamp, Pact matchers should check format rather than locking an absolute timestamp. If tests check expiration semantics, fixed clocks clearly establish instants before and after the boundary.

## 8. Separating Provider Contract Tests from Staging/Production Environments

Provider verification should run the implementation against controlled fixtures. Never point provider tests at staging or production URLs just because those endpoints already exist.

A test configuration can use a dedicated profile:

~~~yaml
# application-contract-test.yml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/contract_test
  jpa:
    hibernate:
      ddl-auto: validate

app:
  payment:
    base-url: http://localhost:9091
  notifications:
    enabled: false
~~~

This configuration is illustrative. In practice, Testcontainers can assign dynamic URLs/ports and `DynamicPropertySource` overrides properties. Out-of-scope adapters point to fake servers; side effects like sending emails are disabled or redirected to a sink.

**Never run the contract-test profile while still loading production secrets.** A profile is just configuration; it does not guarantee safety if environment variables or default URLs still point to production.

### 8.1. Blocking Unintended Outbound Connections

Useful safeguards:

- Permit outbound network traffic in the test environment only to declared containers/test doubles.
- Apply hostname/port allowlists to test processes.
- Inject test base URLs via configuration rather than hard-coding production endpoints.
- Check startup logs to confirm active profiles and endpoints.
- Use fake credentials lacking production permissions.
- If third-party sandboxes are required, use dedicated sandbox accounts and endpoints, never production.

Network restrictions provide defense in depth. Test doubles and configuration must still make it obvious which response is being verified.

## 9. Keeping Pact Artifacts and Logs Free of Real Data

Pact artifacts are published to a Broker for multiple teams to read. Consequently, example contents from consumer tests can spread well beyond the originating repository.

Keep out of Pacts:

- Real customer names, emails, phone numbers, or addresses.
- Access tokens, refresh tokens, cookies, or API keys.
- Real card numbers, bank accounts, or payment references.
- Private message contents or sensitive data.
- Headers containing real session/authorization values.
- Internal URLs with credentials in query strings.

Use realistically shaped fake values:

~~~http
Authorization: Bearer test-token-not-valid-outside-suite
X-Correlation-ID: ct-run-1842-ORD-42
~~~

If a contract needs to check authorization headers, use test tokens or appropriate matchers so no secrets are stored. Never use an exact production token as an expected value.

### 9.1. Logs and Test Reports

A test failure can print full request/response bodies. Enforce log sanitization, especially when contract tests run in CI where logs are retained long-term or visible to broad audiences. Pact mismatch reports need enough detail for debugging without containing sensitive data.

Protect the Pact Broker with authentication and appropriate participant permissions. Artifacts are cross-team communication documents, not secret vaults.

## 10. Cleaning Up Resources After Tests

Every test resource needs an owner and a lifecycle:

| Resource | How Created | How Cleaned Up |
|---|---|---|
| Test database/container | Suite setup | Stop/remove container after suite |
| Schema/tenant | Per-run setup | Drop exact namespace upon completion |
| Kafka topic/queue | Per-run provisioning | Delete namespace-owned topic/queue |
| Redis keys | Run-prefixed | Delete by prefix, never flush entire instance |
| Object storage | Test bucket/prefix | Delete objects under prefix |
| Temp files | Dedicated directory | Delete run directory |
| WireMock mappings | Test setup | Reset mappings on dedicated server |
| Test accounts | Synthetic identities | Disable/delete per policy |
| Pact artifacts | Consumer build output | Managed by build lifecycle; separate Broker retention |

**Never run global commands such as FLUSHALL or purge entire queues** in shared environments. Clean up only job-owned resources. If a suite fails mid-run, cleanup must still execute in finally/teardown hooks or via a TTL-based CI janitor.

### 10.1. TTLs and Janitors for Abandoned Resources

Containers or schemas can remain if a runner is killed before teardown. Tag/label resources with owner, build ID, and expiration timestamp. A scheduled cleanup job should remove only test resources past their TTL with confirmed test ownership. Never let a janitor delete databases or topics lacking test labels.

## 11. Running Contract Tests in Parallel Without Data Collisions

CI often runs multiple modules or Pact interactions concurrently. Parallelism helps, yet is safe only when states and resources share no mutable data.

Example with two jobs:

~~~text
Job A: order-service build 1842
  namespace ct-order-1842
  database schema ct_1842
  Kafka topic ct_orders_1842

Job B: order-service build 1843
  namespace ct-order-1843
  database schema ct_1843
  Kafka topic ct_orders_1843
~~~

Principles:

1. Data IDs do not collide across jobs.
2. State handlers do not rely on interaction order.
3. Caches and queues are also namespaced.
4. Cleanup deletes only the job's own namespace.
5. Tests do not pass state via static mutable singletons.
6. External fake servers use dynamic ports or dedicated instances.
7. Test reports and Pact artifacts are saved under the build version.

If a dependency cannot be isolated, limit parallelism on just the affected suite and document the reason. Never serialize all of CI over one global resource; find the shared boundary and isolate it.

### 11.1. Dynamic Ports Avoid Port Collisions

Provider HTTP verification can boot Spring Boot on a random port and point the Pact target to that port. This prevents multiple jobs from fighting over `8080`. Yet random ports only isolate HTTP sockets; they **do not isolate databases, brokers, caches, or filesystems**.

## 12. Provider States and Reactive/Asynchronous Data

In Spring WebFlux or message-driven services, data setup may be asynchronous. A provider state method creating a `Mono<Void>` without subscribing may never execute the operation:

~~~java
@State("order ORD-42 is paid")
void paidOrder() {
    fixture.createPaidOrder("ORD-42"); // returns Mono<Void>
}
~~~

If the integration callback API expects a synchronous handler and does not subscribe to the publisher automatically, the verifier may send the request before data is persisted.

On the test setup thread, wait for completion appropriately:

~~~java
@State("order ORD-42 is paid")
void paidOrder() {
    fixture.createPaidOrder("ORD-42")
        .block(Duration.ofSeconds(5));
}
~~~

This is illustrative only. Never block on a Reactor event-loop thread of the production application. Verify which state callback signatures your Pact JVM version supports; do not assume a framework awaits a returned Mono unless the API specifies it.

For asynchronous message consumers, wait on a concrete condition such as a specific event ID being processed, rather than sleeping for a fixed duration. Bounded polling with clear assertions is far more reliable than arbitrary sleeps.

## 13. Sensitive Data and Least-Privilege Access

Contract tests need credentials for test databases, test brokers, or the Pact Broker. Each credential should carry only required permissions:

- Test database accounts access only test databases/schemas.
- Test Kafka principals create/read only test-namespaced topics.
- Pact Broker tokens carry only the publish/verify rights needed for relevant participants.
- Fake payment credentials cannot charge real money.
- Test cloud roles cannot delete production buckets/queues.
- Never use personal developer credentials in CI.

If a test environment accidentally receives production credentials, misconfiguration can cause real side effects. Add a startup guard: if the active profile is contract-test while URLs/hosts point to production domains or non-test account IDs, fail fast on startup. Guards must rely on trustworthy configuration, not merely checking for "prod" in hostnames.

## 14. Contract Testing and Test Doubles: Which Boundaries Are Protected?

Not every dependency needs to be real. Choose based on the question being asked:

| Goal | What to Use? | Evidence Obtained |
|---|---|---|
| Consumer sends requests matching Pact | Pact mock server + production client | Real consumer requests match pact |
| Provider returns matching HTTP responses | Provider verification on Spring app + isolated fixtures | Real status/headers/body match pact |
| Provider produces valid event payloads | Pact message provider method using real serializer | Message content matches pact |
| Kafka publisher uses right topic/key | Kafka test broker/container | Actual transport mapping |
| DB repository works with real dialect | DB Testcontainer | Query/schema behavior on target engine |
| Email adapter invoked properly | Fake mail sink | Expected side effect recorded |
| Payment gateway contract | Dedicated Pact/SCC interaction or controlled sandbox | Compatibility with gateway |
| Full end-to-end system | Managed integration environment | Multi-component flow, at higher cost and scope |

**Test doubles do not invalidate contract tests.** They sharpen focus on the boundary under test. However, replacing the exact component you aim to prove strips the test of value. For example, if a provider contract test aims to verify the production JSON serializer yet mocks the serializer to return a canned DTO, a major risk goes untested.

## 15. More Complete Provider Test Design Example

Suppose order-service uses Spring Boot, PostgreSQL, and HTTP endpoints. Tests require:

- Real Spring application context.
- Dedicated database via Testcontainers.
- Provider states creating synthetic orders.
- Pact verifier sending HTTP requests to a random port.
- No live email or payment calls.

Illustrative structure:

~~~java
@Provider("order-service")
@PactBroker
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("contract-test")
class OrderProviderContractTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @LocalServerPort
    int port;

    @Autowired
    OrderFixture fixture;

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @BeforeEach
    void target(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ORD-42 is paid")
    void paidOrderExists() {
        fixture.replaceWithPaidOrder(
            "ORD-42",
            125000L,
            "VND"
        );
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

This is an illustrative integration skeleton; imports, dependency versions, Pact Broker selectors, authentication, and result-publishing properties must be configured per your Pact JVM version. `OrderFixture` must persist data inside the container database and be repeatable. The `contract-test` profile should point email/payment to fake adapters or disable out-of-scope side effects.

If the database container is shared across multiple interactions in the suite, state handlers must still re-establish required records. Never let an earlier interaction mutate state that a later interaction accidentally depends on.

## 16. Consumer Test Example Using Real Client and Synthetic Data

Consumer `checkout-service` uses WebClient to call order-service. The Pact mock server emulates the provider, while client code and DTOs belong to the application:

~~~java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact paidOrder(PactDslWithProvider builder) {
    return builder
        .given("order TEST-ORD-42 is paid")
        .uponReceiving("a request for a paid order")
        .method("GET")
        .path("/v1/orders/TEST-ORD-42")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringType("orderId", "TEST-ORD-42")
            .stringValue("status", "PAID")
            .integerType("totalCents", 125000))
        .toPact();
}
~~~

Tests should invoke real client methods with base URL pointing to the Pact mock server and assert DTO/business behavior. Never point to staging/production provider URLs. Synthetic IDs keep real data out of Pact artifacts.

When consumers test multiple cases, use matchers for dynamic IDs and synthetic sample values. Never embed production tokens in Pact request headers. If auth headers must be checked, use test tokens or presence/format matchers.

## 17. Checklist for Spotting Unintended Environment Dependencies

Warning signs:

- A test passes only when run after another test.
- A fixed ID exists in a developer's local database but not in CI.
- Tests require a VPN or staging access even when verifying a single provider's contract.
- A suite passes solo yet fails when run in parallel.
- Queues contain stale messages that fool assertions.
- Tests send real emails/SMS or create live payments.
- Tests require production admin privileges.
- Cleanup deletes data outside the test's namespace.
- Pact artifacts or logs contain real emails/tokens/IDs.
- Local and CI builds use different database engines/configurations.
- Tests rely on execution order or fixed sleeps.
- Provider state handlers merely mock responses instead of preparing data through the path under verification.

When encountering any sign, identify which resource is shared, who owns it, its lifecycle, and which boundary the test actually needs. Do not just raise timeouts or retries until flaky tests turn "red less often."

## 18. Contract Testing Environment Design Checklist

### Data

- [ ] Use synthetic data; never pull production data directly.
- [ ] Store no PII, payment data, tokens, or secrets in Pact artifacts/logs.
- [ ] Provider states describe clear business conditions.
- [ ] Fixtures are self-contained and idempotent.
- [ ] IDs are namespaced per test run or live in dedicated resources.
- [ ] No dependence on interaction/test order.

### Infrastructure

- [ ] Dedicated test database, schema, or container.
- [ ] Dedicated test broker or namespaced topics/queues/consumer groups.
- [ ] Caches, storage, files, and fake servers are also isolated.
- [ ] Dynamic ports for parallel test servers.
- [ ] External dependencies replaced with controlled fakes/stubs/sandboxes.
- [ ] Network/credentials prevent accidental calls to production.

### Lifecycle and CI

- [ ] Every resource has an owner, setup, cleanup, and TTL.
- [ ] Cleanup removes only test-owned namespaces.
- [ ] Retries/parallel jobs share no mutable state.
- [ ] Build metadata and Pact artifacts tie to immutable versions.
- [ ] Logs/reports are scrubbed for sensitive data.
- [ ] Test environments match production versions/configs for components under verification.
- [ ] Test doubles do not accidentally replace the boundary protected by the contract test.

## 19. Analysis Exercise: Two Provider Verifications Running Simultaneously

CI runs two jobs for order-service:

~~~text
Job A:
  build = 1842
  orderId = ORD-42
  database = shared_test
  topic = order-events

Job B:
  build = 1843
  orderId = ORD-42
  database = shared_test
  topic = order-events
~~~

Job A sets up order ORD-42 in PAID status. Job B sets up the same order in CANCELLED status. Both verifiers send GET simultaneously. One request can read the state written by the other job; message consumers can also read events belonging to the other interaction.

**Fix:**

~~~text
Job A:
  namespace = ct-order-1842
  database/schema = ct_1842
  orderId = ct_1842-ORD-42
  topic = ct_order_events_1842

Job B:
  namespace = ct-order-1843
  database/schema = ct_1843
  orderId = ct_1843-ORD-42
  topic = ct_order_events_1843
~~~

Each provider state writes data strictly within its job's namespace. Message consumers read only events carrying their run's correlation ID. Cleanup drops only the matching schema/topic. If topics cannot be namespaced, use dedicated broker containers or restrict parallelism for that suite.

Question: if both jobs have separate database schemas yet share Redis key `order:ORD-42`, is isolation sufficient? **No**. The cache remains a shared mutable dependency capable of returning stale state. Isolation must cover the entire data path read by the provider.

## 20. Tool-Specific Reference Documentation

These references help configure test resources and understand component boundaries; consult guides matching your project versions:

- [Testcontainers for Java](https://java.testcontainers.org/)
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/)
- [Spring Framework — Testing](https://docs.spring.io/spring-framework/reference/testing.html)
- [Pact — Provider states](https://docs.pact.io/getting_started/provider_states)
- [Pact JVM — JUnit 5 provider](https://docs.pact.io/implementation_guides/jvm/provider/junit5)
- [Pact Broker — Provider verification results](https://docs.pact.io/pact_broker/advanced_topics/provider_verification_results)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Stub Runner](https://docs.spring.io/spring-cloud-contract/reference/project-features-stubrunner.html)

**Conclusion:** Contract tests are only valuable when repeatable in a controlled environment. Using **synthetic data**, self-contained provider states, dedicated or build-namespaced databases/brokers, test doubles for out-of-scope dependencies, and owner-scoped cleanup prevents race conditions and unwanted side effects. Never use production data or production credentials as fixtures. With Pact and Spring Cloud Contract, test the exact boundary you want to protect—real consumer clients, real provider implementations, and real serializers—while intentionally isolating everything else. When each job owns its own data and resources, CI verification remains stable, safe, and traceable to exact application versions.
