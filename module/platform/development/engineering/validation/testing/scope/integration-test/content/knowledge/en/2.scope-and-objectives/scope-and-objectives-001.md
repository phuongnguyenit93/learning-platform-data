# Defining the System Under Test and In-Scope Dependencies

> **Chapter:** Scope and Objectives  
> **Topic:** Integration testing — defining the *system under test* (SUT), integration boundaries, and the dependencies to be verified.

## Learning Objectives

After this lesson, you will be able to:

1. Accurately describe the **system under test (SUT)** for an integration scenario: the entry point, real running components, end point, and observable outcomes.
2. Map dependency flows across APIs, services, databases, message brokers, and external services; distinguish between **real**, **controlled simulated**, and **out-of-scope** dependencies.
3. Choose how to run dependencies using Spring TestContext, Testcontainers, or test doubles based on risk and testing objectives.
4. Write a verifiable scope statement, avoiding calling a test "full integration" when it only verifies part of a flow.
5. Identify the impact of transactions, shared data, time, asynchronous processing, and CI configuration on test boundaries.

## 1. Why Define Scope Before Writing Tests?

In unit tests, we typically isolate a class or function deliberately. In **integration tests**, what needs to be verified is how components collaborate **across real boundaries**: HTTP, calls between beans, JDBC, ORM, message protocols, caches, or APIs from another system. A test can execute many beans yet still fail to verify a critical boundary if every outbound connection is mocked.

For example, verifying that `OrderService` called `orderRepository.save()` does not prove PostgreSQL actually persists the record properly, enforces unique constraints, or handles transactions as in production. Similarly, mocking `KafkaTemplate` only proves a Java call happened; it does not prove the message was serialized properly and delivered to the broker.

The **SUT (*system under test*)** is the set of components whose behavior is being verified in **a specific scenario**. The SUT does not automatically equal the entire system, the entire repository, or the entire deployed application. For a Spring Boot API, the SUT might be controller + service + persistence adapter; for an event flow, the SUT might be producer, broker, and consumer. The scope must be stated explicitly for each scenario.

Three concepts need to be separated:

| Concept | Question to answer | Example |
| --- | --- | --- |
| **SUT** | Whose behavior is being evaluated? | `OrdersController`, `OrderService`, `OrderRepository` |
| **Dependency** | Which components/services does the SUT need to run properly? | PostgreSQL, Kafka, HTTP payment service, clock, authentication configuration |
| **Test boundary** | Which connections run for real, which are simulated, and which remain unverified? | Real JDBC to PostgreSQL; real HTTP to payment stub; real payment provider out of scope |

A dependency may need to exist for the application to start and still **not** be within the verification target of the test. Nor does "the container started successfully" automatically prove integration with that container was tested: the test must actually traverse the connection and observe a meaningful result.

## 2. Mapping an Integration Flow from a Business Capability

Suppose an order-processing system has the following flow:

- A customer calls `POST /orders` over HTTP.
- The controller validates the input and calls the service to create the order.
- The service writes the order and an outbox record within the same PostgreSQL transaction.
- A background component reads the outbox and publishes an `OrderCreated` event to Kafka.
- A payment step uses an HTTP client to call a payment provider; in the test environment, this HTTP client can be routed to a stub.

Here is a diagram of the dependencies that may participate; **this does not mean every test must exercise all branches**:

```mermaid
flowchart LR
    Test["JUnit / HTTP client"] -->|"HTTP"| API
    subgraph APP["Order Application (Spring Boot)"]
        API["OrdersController"] --> Service["OrderService"]
        Service --> Repo["OrderRepository"]
        Service --> Outbox["OutboxRepository"]
        Service --> Pay["PaymentHttpClient"]
        Relay["Outbox relay"] 
    end
    Repo -->|"JDBC / SQL"| DB[("PostgreSQL<br/>Testcontainers")]
    Outbox --> DB
    Relay -->|"read outbox"| DB
    Relay -->|"Kafka protocol"| Broker["Kafka<br/>Testcontainers"]
    Pay -->|"HTTP"| Stub["Payment stub<br/>WireMock"]
    Broker -.-> Consumer["Consumer / other service<br/>in scope only if selected"]
```

Each **edge** in the diagram is a candidate for integration testing. Choose edges according to the question you want to answer:

- "Does an HTTP request create the right record in PostgreSQL?" requires the API, Spring configuration, service, repository, and PostgreSQL running for real.
- "Does the application construct the right HTTP request and handle error codes from the payment API?" requires the real HTTP client paired with an HTTP stub returning controlled responses.
- "Does the outbox relay publish events readable by a Kafka consumer?" requires the outbox, relay, real Kafka, and a real consumer/reader. Checking only the outbox row in the database does **not** prove the message reached Kafka.
- "Will the partner's payment service accept this request?" requires a sandbox environment or contract tests with the partner; a self-written stub cannot prove that.

Therefore, a title like "test order creation" is not enough. You must clearly state **entry point → real boundaries → output evidence**.

## 3. Classifying Dependencies by Participation Level

Each dependency should be assigned a specific mode for each scenario:

| Mode | Implementation | What is actually proven | Limitations |
| --- | --- | --- | --- |
| **Real, in scope** | Run the real implementation; connect to PostgreSQL/Kafka/Redis via Testcontainers, or run the real service | Configuration, protocol, serialization, queries/constraints, and behavior at the traversed boundary | Still depends on parity between test and production environments |
| **Controlled simulation** | WireMock, MockWebServer, fake service, cloud API emulator; simulate only at the specified boundary | Application-side integration logic: URL, headers, payload, timeout, response mapping, and error branches | Does not prove third-party implementation or operations |
| **Out of scope** | Not traversed in the scenario; disable unrelated workers or split into another test | No guarantees about excluded dependencies | Must document the missing verification |

Example classification for the ordering system:

| Dependency / component | Typical choice | When to include in scope? |
| --- | --- | --- |
| REST controller, validation, service, Spring bean wiring | **Real** | When verifying a request flow entering the application |
| Repository, JPA/JDBC, PostgreSQL | **Real PostgreSQL via Testcontainers** | When verifying SQL, mapping, transactions, migrations, constraints, or locking |
| Kafka producer, broker, consumer | **Real Kafka via Testcontainers** for messaging tests | When the goal is publication, serialization, partition/key, offset, retry, or consumption |
| External payment provider / REST service | **Real HTTP client + stub** for most internal tests | Verifying request/response handling, timeouts, and errors; add sandbox/contract tests when partner-side confirmation is needed |
| Redis / cache | Real Redis when testing TTL, serialization, invalidation, or cache consistency | Do not add merely because the dependency appears in configuration |
| Object storage, email, SMS | Emulator, test double, or sandbox depending on objective | Choose a real implementation/sandbox when provider-specific behavior is the focus |
| Clock, scheduler, random ID, feature flag | Controlled via configuration/fixture | When these factors affect timing, reproducibility, or scenario paths |

**Decision rule:** If a bug can only appear due to the characteristics of a dependency (e.g., PostgreSQL constraints, Kafka serialization, Redis TTL), you need a test running through a sufficiently real implementation of that dependency. If the goal is solely how the application **reacts** to responses from an external system, a stub at the protocol boundary is usually more appropriate.

There is no single "real or mock" choice that fits every test. The decision depends on the objective, risk, environmental control, and CI stability cost.

## 4. Process for Defining the SUT and Dependencies

### Step 1: Write the business question in an observable form

Avoid vague goals like "test that OrderService works well." Write:

> When receiving a valid `POST /orders` with a new `clientRequestId`, the system returns HTTP 201 and persists exactly one order with its idempotency key in PostgreSQL after the transaction commits.

This statement identifies the **trigger**, **path**, **output**, and **state to verify**. It does not yet require Kafka, so a Kafka consumer should not be pulled into the test by default.

### Step 2: Trace the execution flow and list dependencies

Map from the entry point to side effects:

1. Entry point: HTTP endpoint, message listener, scheduled task, command, or event.
2. Application logic: controller/filter, validation, service, mapper, security, transaction boundary.
3. Outbound adapters: database, cache, HTTP/gRPC client, broker, filesystem, cloud service.
4. Infrastructure systems: migrations, connection pool, secrets/config, schema registry, token issuer, clock.
5. Asynchronous behavior: outbox relay, consumer, retry job, dead-letter queue, background thread.

Include **hidden** dependencies too. For example, an endpoint might only call a repository, yet the Spring context still initializes a Kafka listener or an HTTP client requiring a configured endpoint. If a hidden dependency prevents the test from starting, choose explicitly: provide the corresponding dependency, replace it with an intentional test configuration, or narrow the context.

### Step 3: Choose boundaries according to the bugs you want to catch

Mark each connection as **real**, **stub/fake**, or **out of scope**, then write down the rationale. Prioritize bugs that unit tests struggle to catch: SQL mapping, transaction commits, unique keys, JSON deserialization, HTTP routing, message keys, retries, and effects of asynchronous mechanisms.

### Step 4: Identify the sources of evidence

Check **observable outcomes**, rather than stopping at verifying method invocations:

- API: HTTP status code, headers, response body, and validation errors.
- Database: records, relationships, constraints, migration version, state after **commit**.
- External HTTP client: actual requests arriving at the stub, body/headers, handling of timeouts/4xx/5xx.
- Messaging: message reaching the broker/consumer, key, payload, schema, processing count, or persisted state after consumption.
- Resilience: bounded retries, idempotency, no duplicate side effects, recovery after failure.

### Step 5: Document environment and isolation conditions

For each real dependency, specify the version/protocol, connection settings, schema, and prepared data. For simulated dependencies, specify the mocked responses and the unverified parts of the contract. For asynchronous data, specify a deadline and completion criteria rather than waiting for a fixed duration.

### Step 6: Lock down the scope with a short statement

Reusable template:

```text
SUT:
  <entry point and real components>
Objective:
  <behavior/outcome to verify>
REAL Dependencies:
  <service/protocol/schema/critical version>
SIMULATED Dependencies:
  <boundary and simulated responses>
OUT OF SCOPE:
  <components and unverified guarantees>
PASS Evidence:
  <assertions and post-commit/post-consumption state>
Isolation:
  <fixtures, cleanup, correlation ID, timeout, CI configuration>
```

This template helps reviewers see which risks the test protects against, as well as which parts still require another test suite.

## 5. Scope Matrix for the Same System

You do not need a single integration test covering everything. Split **meaningful integration paths** into scenarios small enough to diagnose when they fail.

| Scenario | SUT and real dependencies | Simulated / out-of-scope dependencies | Core assertions |
| --- | --- | --- | --- |
| **A. API → PostgreSQL** | HTTP server, controller, service, JPA/JDBC, PostgreSQL | Payment stubbed if called; Kafka publisher/consumer out of scope | HTTP 201 and exactly one order row after commit; constraints enforced |
| **B. HTTP client → Payment stub** | Payment client and HTTP transport, response mapping logic | Real payment provider out of scope | Correct URL/headers/body; 200, 4xx, 5xx, and timeouts handled properly |
| **C. Outbox → Kafka** | PostgreSQL, outbox relay, Kafka broker, test event reader consumer | Payment provider and other business consumers out of scope | Event reaches broker with right key/payload; do not confuse saving outbox with publishing |
| **D. Kafka → business consumer → PostgreSQL** | Kafka broker, listener, service, PostgreSQL | Upstream producer can be replaced by a test publisher | Event is deserialized, processed, and state saved; replay causes no duplicates |
| **E. Payment provider compatibility** | Real HTTP client + provider sandbox or contract verification | Not a mandatory part of the local CI suite | Real contract verified via a separate strategy, with credentials and safety limits |

A large integrated system may also need end-to-end tests across real services. However, end-to-end tests should only supplement essential cross-system journeys; cramming every dependency into every test increases runtime, flakiness, and makes failure root causes harder to pinpoint.

## 6. Spring Boot Example: Scope Statement and API → Database Test

**Example assumptions:** a Spring Boot application has endpoint `POST /orders`, table `orders(client_request_id, sku, quantity, ...)`, and upon receiving a valid request it commits the order and returns HTTP 201. The goal is **only** the API → service → PostgreSQL connection. Dependencies unrelated to the scenario are configured separately for the test profile.

Scope statement:

```text
SUT: REST endpoint /orders, Spring bean wiring, OrderService, repository/JPA.
Real: HTTP server on random port; PostgreSQL running via Testcontainers.
Simulated: payment API if the order-creation flow calls it; simulated at the HTTP boundary.
Out of scope: Kafka publication/consumption, real payment provider.
PASS: HTTP 201 and data read back from PostgreSQL contains exactly one order.
Isolation: random clientRequestId per test; intentional data cleanup.
```

The example below uses **Spring Boot 3.1+**, JUnit Jupiter, AssertJ, and Testcontainers. Required imports and dependencies correspond to `spring-boot-starter-test`, `spring-boot-testcontainers`, `org.testcontainers:postgresql`, and `org.testcontainers:junit-jupiter`.

```java
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiPersistenceIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    TestRestTemplate http;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void postOrderPersistsOneRecord() {
        String requestId = UUID.randomUUID().toString();
        Map<String, Object> request = Map.of(
                "clientRequestId", requestId,
                "sku", "BOOK-1",
                "quantity", 2
        );

        var response = http.postForEntity("/orders", request, Map.class);
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        Integer rows = jdbc.queryForObject(
                "select count(*) from orders " +
                "where client_request_id = ? and sku = ? and quantity = ?",
                Integer.class, requestId, "BOOK-1", 2
        );
        assertThat(rows).isEqualTo(1);
    }
}
```

**Key takeaways from the example:**

- `@SpringBootTest(RANDOM_PORT)` starts the application with a real HTTP server; `TestRestTemplate` goes over the HTTP port rather than calling a controller method directly.
- `@ServiceConnection` supplies connection details from the PostgreSQL container to Spring Boot. The real database can run migrations and execute SQL/constraints with the exact chosen engine. Ensure the application's Flyway/Liquibase runs in tests if migrations are part of the scope.
- Verifying with `JdbcTemplate` by querying the database after the request finishes proves the real side effect instead of only checking a mock invocation. Verification must match actual schema and business rules.
- `UUID` reduces data collisions across tests, but **does not replace cleanup** and does not automatically prevent interference from other tests. If the API requires authentication or a payment client active at startup, the test profile must configure them explicitly.
- This is an **illustrative example based on assumed endpoints/schema**; DTOs, authentication, migrations, and project configuration must be adapted to run. It **does not prove** that Kafka or the real payment provider works.

### Transactions and Data Must Be Factored into Scope

A common misconception: putting `@Transactional` on a test that calls HTTP via `RANDOM_PORT` does not guarantee rollback of changes made by the endpoint. The request runs in the server's transaction/thread, separate from the test's transaction. Therefore, HTTP + DB tests need their own data cleanup mechanism (ordered cleanup, isolated database/schema, uniquely keyed fixtures, or controlled reset).

For repository tests running inside the same Spring TestContext transaction, test rollback can be effective. However, to test **post-commit** behavior such as outbox dispatch, post-transaction event listeners, or commit-time constraints, you must actively trigger/wait for a real commit. Identify the exact transaction boundary before choosing assertions.

## 7. When to Test with Brokers, External APIs, and Async Processing?

### Messaging: prove the message actually traverses the broker

An integration test covering Kafka boundaries can insert outbox data in PostgreSQL, enable the real relay, send through Kafka Testcontainers, and use a test-configured consumer to read the message. In that case:

1. Prepare a fixture with a unique `eventId` or `correlationId`.
2. Trigger the flow that generates the message.
3. Read from Kafka or observe the consumer's effect **via polling with a deadline**.
4. Verify the key, payload, metadata, and idempotency/duplicate behavior per the contract.
5. Clean up consumer state, offsets/topics, or use isolated topic/group names per project conventions.

Example assertion snippet when state is updated asynchronously (Awaitility library):

```java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(orderReadModel.findStatusByEventId(eventId))
            .isEqualTo("PROCESSED")
    );
```

This snippet only illustrates how to **wait on a condition**; `orderReadModel` and `eventId` must be set up by the test's actual fixture. Do not use `Thread.sleep(10000)` and hope the consumer has run: that is both slow and flaky. If the goal is to prove **publication**, inspect the broker/consumer side; seeing an outbox row alone is not enough.

### External HTTP: prove the client side, do not infer the provider side

When integrating a payment API into tests:

- If the goal is **request serialization, headers, timeouts, retries, or fallbacks**, run the real HTTP client against WireMock/MockWebServer and verify both the actual request received and the application's result.
- If the goal is the **contract with the partner**, you need contract tests or an appropriate sandbox; a self-defined stub can diverge from the provider.
- If the goal is **resilience**, deliberately test 429, 500, disconnects, slow responses, and invalid data. Specify the exact retry count, idempotency key, and allowed side effects.
- If the flow involves both an external charge and a database commit, do not assume the two actions share a cross-system atomic transaction. A dedicated scope should verify error states, retries, or compensation when one side succeeds and the other fails.

For every simulated dependency, explicitly document **which real protocol boundary the stub uses**. Mocking the `PaymentClient` interface directly is only suitable for testing service logic; it does not verify HTTP serialization, network errors, or URL configuration.

## 8. Choices That Directly Impact CI and Stability

| Factor | Decision to record in scope | Consequence if omitted |
| --- | --- | --- |
| **Dependency versions** | PostgreSQL, Kafka, Redis engines, drivers, and tested schema/migrations | Tests pass on H2 or mocks but fail on real dialect/driver |
| **Spring context initialization** | Full context vs. slice test and which beans are actually loaded | Out-of-target beans accidentally pull in network dependencies or mask real wiring |
| **Fixtures and cleanup** | Input data, unique keys, DB/cache reset, per-test isolation | Key collisions, execution-order dependencies, data leakage across tests |
| **Transactions** | Where commit happens, pre/post-commit observation needs, how cleanup works | Assertions observe uncommitted data or rollback has no effect |
| **Asynchrony** | Polling deadline, correlation ID, retry budget, dedicated group/topic | Flaky tests due to race conditions or reading another test's events |
| **External actors** | Which stub/sandbox, endpoint configuration, and credentials | Network dependency or third-party limits; non-reproducible tests |
| **Time and randomness** | Fix `Clock`, seed, timezone, and timestamps when needed | Failures dependent on run time, timezone, or randomly generated data |
| **Parallelism and CI resources** | Container reuse, resource naming, parallel isolation, reasonable timeouts | Multiple tests contend for ports/topics/schemas, causing deadlocks or runner overload |

**Isolation principle:** Every test must be able to run independently, repeatably, and without relying on execution order. Unique business keys, proper transactions, and controlled cleanup matter more than trying to keep every service running for reuse.

**Realism principle:** Real dependencies should be used wherever their behavior determines correctness. Simulation can improve stability for external dependencies, but must preserve the protocol at the boundary the test intends to protect.

## 9. Common Mistakes When Defining Scope

| Mistake | Why it is dangerous | Fix |
| --- | --- | --- |
| Calling a test "end-to-end" just because it uses `@SpringBootTest` | Full Spring context does not mean all connections run for real | Document the entry point, real dependencies, and end-point assertions |
| Mocking the repository and claiming database integration is tested | Never touches SQL, migrations, constraints, or transactions | Use a real database when persistence needs verification |
| Using H2 instead of PostgreSQL without noting limitations | Differences in SQL dialect, types, locking, sequences, and constraints | Use PostgreSQL Testcontainers for engine-dependent risks |
| Asserting only HTTP 200/201 | Records may be missing or events may be lost | Assert state and side effects past the chosen boundary |
| Treating a partner stub as proof of the real contract | Stubs can become stale, omit fields, or return inaccurate responses | Separate contract/sandbox verification; version-manage stubs |
| Starting Kafka + Redis + every microservice in every test | Slow startup, hard to debug, flaky CI | Split tests by integration edge and objective |
| Using `Thread.sleep` or relying on test execution order | Timing races and unstable runs | Poll with a deadline, use correlation IDs, and isolate data |
| Expecting `@Transactional` on an HTTP test to roll back the server | Test client and server request use different transactions | Use proper cleanup/isolated databases and observe post-commit state |
| Equating "saved to outbox" with "published to Kafka" | Events can get stuck in the relay or fail serialization | Verify the broker/consumer in a separate publication test |

## 10. Pre-Coding Scope Sign-Off Checklist

An integration test is well-defined when you can answer **yes** to the following items:

- [ ] The objective is stated in terms of an observable behavior and output.
- [ ] The SUT has its entry point, end point, and real implementation components named.
- [ ] Every key edge in the flow has a real / stub / out-of-scope decision.
- [ ] Dependencies are chosen realistically enough to catch the target class of bugs (SQL, HTTP, messaging, cache, etc.).
- [ ] Assertions verify outcomes beyond the boundary, not merely method call counts.
- [ ] Simulations are documented explicitly and not used to claim compatibility with a real provider.
- [ ] Transactions, fixture data, cleanup, and parallel execution are accounted for.
- [ ] If asynchronous steps exist, the test uses a correlation ID and deadline-bounded polling.
- [ ] The test can run in CI with sensible configuration, resources, dependency versions, and secrets.
- [ ] Remaining unverified boundaries have another test home or are explicitly documented as untested.

## 11. Applied Exercise

**Scenario:** A subscription service receives `POST /subscriptions`, saves status `PENDING` to PostgreSQL, and publishes `SubscriptionCreated` to Kafka. A consumer sends an email via an external provider. The assigned objective is: *"Verify that the subscription API writes the data properly and the event reaches Kafka; do not test actual email sending."*

Define the SUT and dependencies. One well-scoped answer:

| Item | Decision | Rationale |
| --- | --- | --- |
| API, service, repository, outbox relay | Run real | On the processing path being verified |
| PostgreSQL | Run real via Testcontainers | Need to read committed state and outbox records |
| Kafka broker | Run real via Testcontainers | Objective is confirming the message reaches the broker |
| Email-sending business consumer | Out of scope; a test consumer reading messages may simply collect evidence | Prevent email from becoming a side effect in this test |
| Email provider | Out of scope, send no real emails | Not part of the assigned objective |
| Assertions | HTTP 201, `PENDING` record, an event with the matching subscription ID/key/payload appears at the test consumer within deadline | Proves both API → DB and relay → Kafka |

Merely using `@MockBean` (or an equivalent bean-replacement mechanism) for the Kafka producer and calling `verify(send(...))` fails the objective "the event reaches Kafka." Checking only the database also falls short of that objective. Conversely, pulling a real email provider in as a mandatory dependency expands the scope unnecessarily.

**Further self-check:** If the owner changes the objective to "the email is sent exactly once after Kafka redelivery," the scope must expand to include the consumer, deduplication/idempotency logic, and an email API stub capable of recording requests. You must verify the outbound side effect was triggered once under simulated failure conditions; you cannot simply assert the internal handler invocation count.

## Key Takeaway

Integration test scope is defined by **the behavior to prove, the path across real boundaries, and the output evidence**. Choose the right dependencies to run for real, simulate out-of-goal boundaries with an appropriate protocol, and state clearly which guarantees the test does not provide. With clear scope, JUnit, Spring TestContext, Testcontainers, fixtures, and transactions become tools serving a concrete verification goal, keeping the test suite both valuable and stable in CI.
