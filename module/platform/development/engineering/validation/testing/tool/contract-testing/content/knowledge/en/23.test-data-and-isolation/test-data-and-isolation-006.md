# Separating Contract Errors from Network and External Resource Errors

A failing provider verification does not always mean the API broke the contract. A test may fail to reach the provider, the test database may not be ready, a container may fail to start, a token may have expired, or an external service may be experiencing an outage. Lumping all these situations into "Pact mismatch" leads teams to fix the wrong implementation; dismissing every connection error as an environment issue risks letting a genuine breaking change slip past the deployment gate.

In contract testing, you must **classify the failure category before drawing conclusions**. A contract error is evidence that an actual request/response or message fails to satisfy the published expectations. Network and external resource errors are incidents that prevent an interaction from executing or deprive it of valid evaluation conditions. Both categories can occur at the same time, so logs, provider states, test targets, and dependency setups must be clear enough to trace.

This lesson belongs to the **Test Data and Isolation** chapter in the Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. The goal is to design reproducible provider verification, isolate out-of-scope dependencies, recognize network/resource failures, and ensure PASS/FAIL results on the Broker reflect genuine evidence.

## 1. Two Different Questions When a Contract Test Fails

Suppose consumer order-service calls provider inventory-service:

```http
GET /api/stock/SKU-42 HTTP/1.1
Accept: application/json
```

Pact expects:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

Provider verification can encounter two groups of situations:

**Contract error:** the provider receives the request, processes the interaction, and returns HTTP 200, yet the body omits availableQuantity, returns the wrong type, or uses the wrong status. This is a mismatch comparable against the Pact.

**Execution/infrastructure error:** the verifier cannot open a socket to the provider, Spring Boot has not bound its port, the database refuses connections, the provider state fails to prepare, or an external dependency times out before the endpoint produces a response. At that point there is no trustworthy business response to conclude a contract mismatch.

| Observation | Initial Classification | Can You Conclude Contract FAIL? |
|---|---|---|
| HTTP 200, body omits field required by Pact | Response mismatch | Yes |
| HTTP 200, field type differs from matcher | Response mismatch | Yes |
| HTTP 404 from provider when Pact expects 200 | Response received, wrong status/route or state | Mismatch exists; inspect request and state |
| Connection refused to provider target | Connection/test lifecycle error | Not yet |
| Broker DNS lookup fails before downloading Pact | Contract source access error | Not yet |
| Provider state cannot connect to database | Fixture/dependency setup error | No response contract evidence yet |
| Provider returns 500 due to dependency timeout | HTTP response received, internal cause unclear | Needs classification; do not automatically assume logic mismatch |
| Broker fails to receive published result | Evidence publication error | Verification may have run, yet Broker lacks the result |

Key point: **a non-zero test process exit code does not explain its own root cause**. Check which phase failed, whether the request was sent, whether the provider returned a response, and whether the verifier compared that response.

## 2. Provider Verification Lifecycle and Failure Boundaries

Provider verification typically proceeds through these stages:

1. Connect to the Pact Broker or read Pacts from the selected source.
2. Load the Pacts/interactions to verify.
3. Boot Spring Boot or prepare the provider target.
4. Prepare provider states and test data.
5. Send HTTP requests or invoke message producers per interaction.
6. Receive the actual response/message.
7. Match status, headers, body, metadata, and matching rules.
8. Collect results and publish verification results to the Broker.

```mermaid
flowchart TD
    A[Load Pact] --> B[Start provider target]
    B --> C[Prepare provider state]
    C --> D[Execute interaction]
    D --> E[Receive response/message]
    E --> F[Compare with contract]
    F --> G[Publish verification result]
    A -->|Broker/network error| X[Infrastructure or source error]
    B -->|Port/startup error| X
    C -->|Fixture/database error| X
    D -->|Connection/dependency error| X
    F -->|Mismatch| Y[Contract verification failure]
    G -->|Publish/auth/network error| Z[Evidence publication failure]
```

Each stage yields distinct evidence:

| Stage | Evidence to Collect | Example Failures |
|---|---|---|
| Load Pact | Broker URL, HTTP status, selector, Pact identity | 401, 403, timeout, DNS |
| Start target | Host, port, readiness state, startup logs | Port not open, context failed |
| Provider state | State name, fixture ID, DB readiness, transaction | DB unavailable, fixture setup exception |
| Execute interaction | Request method/path, correlation ID, socket/HTTP trace | Connection reset, timeout |
| Compare | Actual status/headers/body and mismatch report | Missing field, wrong status, type mismatch |
| Publish result | Provider version, Broker endpoint, publish response | Insufficient token scope, network failure |

One test can suffer cascading failures. For example, an unready database causes provider state setup to fail; if the test harness still sends the request, the provider returns 500. In that case, do not read only the final mismatch line while ignoring the initial setup failure.

## 3. Isolation Principle: Keep the Boundary Under Test Real

Isolation does not mean mocking everything. Decide **which boundary is the subject of the contract test** and which boundaries are merely supporting dependencies.

In HTTP Pact provider verification:

- Keep **Spring controllers, routing, serialization, validation, and contract-scoped service behavior** real.
- Use provider states to prepare deterministic data.
- Replace external systems such as payment gateways, email providers, geocoding APIs, or fraud services with controlled fakes/stubs when they are not the boundary under verification.
- Never mock the controller or serializer and then claim the real endpoint satisfies the Pact.
- If the contract directly covers an interaction with another dependency, decide whether that dependency is in scope or belongs in a separate test.

For instance, inventory-service returns stock counts from a database. If the Pact verifies the inventory API, use a real test database or appropriate repository fixture to preserve the HTTP-to-logic-and-persistence path you intend to verify. Yet if the service also calls an unrelated pricing API, stub the pricing API to avoid external network dependencies.

### Decision Table: Keep Real vs. Replace

| Component | Typically Appropriate Approach | Reason |
|---|---|---|
| HTTP endpoint under Pact verification | Keep real | This is the boundary needing evidence |
| Controllers and JSON serialization | Keep real | Wrong routes/DTOs/serializers are real contract errors |
| Provider state handlers | Run real, deterministic fixtures | Must build accurate preconditions |
| Repositories/databases | Test DB or container if in the path under verification | Verifies queries, mappings, and data |
| Third-party payment/email outside contract | Fake/stub | Avoids external networks and side effects |
| Broker used to fetch/publish Pacts | Real Broker or configured source | Needed for accurate Pact/version evidence |
| Kafka broker when message contract checks producer/consumer boundary | Appropriate test container/broker | Verifies real protocol/serialization |
| DNS, internet, production endpoints | Never depend on in routine tests | Instability and data risk |

A fake dependency is only useful if it accurately models the internal contract the provider relies on. If the fake returns overly idealized data or omits necessary failure behaviors, dedicated business/integration tests must still cover those cases.

## 4. Distinguishing Three Targets: Broker, Provider, and Dependency

A common cause of misdiagnosis is calling every URL "the Pact endpoint."

| Target | Purpose | Example | If It Fails |
|---|---|---|---|
| Pact Broker | Download Pacts and publish verification results | https://broker.example.test | Source/evidence error |
| Provider target | Where the verifier sends Pact HTTP requests | http://localhost:49152 | Target or provider error |
| External dependency | Component called by the provider while handling requests | DB, pricing API, Kafka | Dependency/fixture/runtime error |

A Spring Boot test configuration may use a random port:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {
    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }
}
```

This illustrates Pact JVM JUnit 5. The Broker URL is configured separately for the Pact loader; it is not the target where the verifier sends GET /api/stock/SKU-42.

If the Broker is reachable yet the provider port is not open, the fault lies in the provider lifecycle. If the provider runs fine yet the Broker cannot receive published results, verification may have completed while Broker evidence remains unrecorded. The two situations require different fixes.

## 5. Using Provider States to Isolate Data

Provider states describe business preconditions of an interaction, such as:

- SKU-42 exists with 5 available units
- SKU-99 is out of stock
- customer cus-42 has no delivery preference

In Pact JVM JUnit 5, provider states can be handled with @State:

```java
@State("SKU-42 exists with 5 available units")
void stockAvailable() {
    inventoryFixtures.reset();
    inventoryFixtures.createStock("SKU-42", 5);
}
```

This is a conceptual example; inventoryFixtures is a project helper. States must:

1. Clean up data left by earlier interactions.
2. Create data with deterministic IDs or dedicated namespaces.
3. Commit data if HTTP requests run on another thread.
4. Never depend on interaction order.
5. Clean up resources after tests when needed.
6. Fail loudly if fixtures cannot be created.

If a provider state needs a database, check database readiness before creating fixtures. Never catch connection errors and continue with stale data; verification results become untrustworthy.

### Distinguishing State Setup from Assertions

Provider states only prepare preconditions. They do not prove the provider returns the right response. The verifier still must send requests to the real application and compare responses against the Pact.

A completing state method does not mean the interaction PASSed. Conversely, if a state method fails due to a database timeout, you cannot conclude a response contract mismatch.

## 6. Database Isolation: Embedded, Container, or Fake Repository?

Select a database strategy according to the evidence needed.

### Embedded/In-Memory Database

Suitable when schemas/queries are supported and behavior matches that database. It starts fast, yet can differ from PostgreSQL/MySQL in data types, transactions, locking, collations, JSON operators, or SQL dialects.

Do not use H2 to conclude that a PostgreSQL-specific query works like production without equivalent verification.

### Testcontainers or Database Containers

Suitable when provider behavior relies on real engines, migrations, constraints, transactions, or specific queries. Containerization makes environments reproducible and reduces reliance on shared databases.

Check readiness, healthchecks, migration completion, and port mappings before running provider states. A running container process does not guarantee the database is accepting connections yet.

### Fake Repository / In-Memory Adapter

Suitable when contract tests primarily check HTTP serialization/routing and persistence is not the risk targeted by that test. However, fake repositories do not verify real SQL, transactions, or mappings.

### Selection Table

| Goal | Strategy | Limitations to Note |
|---|---|---|
| Verify routes, DTOs, status, and serialization | Fake adapter or in-memory | Does not prove real persistence |
| Verify critical repository queries | Test DB matching engine/container | Startup overhead |
| Verify migrations and constraints | Engine-matched database container | Needs readiness/migration lifecycle |
| Verify business service standalone | Fake repository | Does not verify HTTP boundary |
| Verify full HTTP-to-database path | Spring Boot + DB container | Needs explicit fixtures, cleanup, and timeouts |

You can split provider verification into separate test tiers if a full suite is too slow. Yet the suite acting as the contract gate must exercise a realistic enough path to validate what consumers depend on.

## 7. Isolating External HTTP Dependencies with WireMock or MockWebServer

Suppose inventory-service calls pricing-service to enrich responses with prices. The Pact verifies inventory-service's response, while the pricing API is outside this Pact's provider boundary.

Start a mock HTTP server in tests and point the pricing client's base URL to it. Tests can configure deterministic responses:

```json
{
  "sku": "SKU-42",
  "unitPrice": 125000,
  "currency": "VND"
}
```

When the provider receives the stock request, the pricing client calls the mock server. The mock server returns the defined payload; the verifier observes only inventory-service's final response.

This avoids:

- External internet or DNS dependencies.
- Shifting data from a live pricing system.
- Rate limits or production credentials.
- Unintended side effects.
- Hard-to-reproduce timeouts.

However, if mapping errors from the pricing response into inventory-service are a risk to test, keep the client adapter and mapping real; stub only the HTTP peer. Do not mock PricingClient at the method level if you want to verify URLs, headers, serialization, or HTTP error handling.

### Dynamic Base URL Configuration Example

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {

    @DynamicPropertySource
    static void externalServiceProperties(DynamicPropertyRegistry registry) {
        registry.add("pricing.base-url", () -> "http://localhost:9099");
    }
}
```

Port 9099 is illustrative; in real tests, fetch the dynamically allocated URL/port from the mock server. With JUnit 5, use a lifecycle extension to start and stop the server within test scope.

Prevent the application from accidentally calling production URLs if the mock server has not started. Configure an explicit test profile and fail fast if the test base URL is unset.

## 8. Distinguishing Network Errors from Response Mismatches

Network errors usually occur before any comparable HTTP response exists. Common signs:

- Connection refused: no process is listening at host/port.
- Connection timeout: connection could not be established within the timeout.
- Read timeout: connected, but no response arrived in time.
- Connection reset: connection closed unexpectedly.
- DNS resolution failure: hostname could not be resolved.
- TLS handshake failure: TLS session could not be established.
- HTTP 502/503 from proxy/gateway: an HTTP response arrived, yet it may be an intermediary error rather than the provider's business response.

By contrast, response mismatches include:

- Actual status differs from expected status.
- Content-Type header is wrong or missing.
- Body omits keys or uses different data types.
- Values fail to match matchers.
- Response body is invalid JSON.
- Message metadata or payload fails to satisfy the Pact.

### Diagnostic Matrix

| Log Symptom | First Check | Classification |
|---|---|---|
| Connection refused | Did the provider start and bind the right port? | Lifecycle/target |
| UnknownHostException | DNS, hostname, and network namespace | Network |
| SocketTimeoutException | Is the provider hung or a dependency slow? | Runtime/dependency; needs trace |
| TLS certificate error | Truststore, hostname, certificate chain | TLS/config |
| HTTP 200 with missing field | DTO/mapper/serializer | Contract mismatch |
| HTTP 400 instead of 200 | Validation, request mapping, provider state | Contract mismatch if Pact expects 200 |
| HTTP 500 | Provider or dependency exception | Investigate cause; response may mismatch, yet root cause must be separated |
| HTTP 502/503 | Gateway/proxy or service availability | Infrastructure/intermediary first |
| Broker HTTP 401/403 | Broker token and permissions | Source/publish auth |
| Broker timeout on publish | Network and Broker availability | Evidence publication |

Do not classify solely by status code. For instance, HTTP 500 is a response the verifier compares against the Pact and reports as a mismatch, yet the root cause might be an unavailable DB rather than contract logic. Preserve both pieces of information: **the comparison outcome** and **the execution root cause**.

## 9. When the Provider Returns 500 Because an External Dependency Failed

Suppose the Pact expects GET /api/stock/SKU-42 to return 200. The provider calls an inventory authorization service that times out. The controller catches the generic exception and returns 500.

The verifier sees status 500 instead of 200, so the interaction fails the Pact. Yet changing the controller to return 200 is not the right fix when a critical dependency is down.

Diagnostic workflow:

1. Check whether the provider target received the request.
2. Use the correlation ID to find logs for that request in Spring Boot.
3. Inspect the stack trace and outbound HTTP/database traces.
4. Determine whether that dependency belongs in the scope of the contract under verification.
5. If it is only a supporting condition, stub/fake it with deterministic responses and rerun.
6. If it is a required boundary under test, use an appropriate container/test environment with real readiness checks.
7. Conclude an implementation contract mismatch only after valid execution conditions exist.

If an external dependency suffers outages in production, that is an availability risk requiring dedicated tests. Contract tests must not turn into uptime checks for the internet or third-party providers.

## 10. Readiness Differs from a Started Process

A Spring Boot process may have launched without yet being ready to serve requests. A database container may be running while still finishing recovery or migrations.

A good test harness waits for **readiness conditions**, not fixed sleeps.

For example, Spring Boot can expose health endpoints or check port binding and internal readiness. With Testcontainers, wait for healthcheck/log strategies or bounded connection checks before running provider states.

Do not use Thread.sleep(10000) assuming all dependencies are ready. On slow machines, 10 seconds may not suffice; on fast machines, most of that time is wasted.

Instead, wait on explicit conditions with bounded timeouts:

- Provider HTTP endpoint reports the expected readiness state.
- Database accepts connections and executes a simple query.
- Migrations have completed.
- Mock server is listening.
- Broker is reachable if the suite fetches/publishes Pacts.

If readiness times out, report clearly which dependency was not ready. Do not execute interactions or publish false FAIL results caused by unbuilt fixtures.

## 11. Testcontainers: Isolating External Resources by Test Lifecycle

Testcontainers is helpful when tests require a real database, Kafka, or supporting service. PostgreSQL example:

```java
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

This is an illustrative skeleton; add Testcontainers dependencies, drivers, Spring configuration, and schema/migration initialization. Pin image versions explicitly rather than using floating tags.

### Common Container Pitfalls

- Docker daemon unavailable or runner lacks permissions.
- Image pulls blocked or registry rate-limited.
- Container started but healthcheck not yet passing.
- Port mapping changed while the app still uses a default port.
- Database starts before migrations finish.
- Tests reuse a static container across tests without resetting data.
- Cleanup skipped when a job is canceled, leaving orphaned resources.

Classify these as test environment/container lifecycle failures. Once the container is ready, queries succeed, and the provider returns the wrong body, then investigate a contract mismatch.

## 12. Isolating Kafka and Message Brokers

With message Pacts, a provider may build messages from producer code so the verifier can compare payloads and metadata. If the producer publishes to a shared live Kafka cluster, tests can suffer interference from consumer groups, old topics, other tests' messages, or indeterminate offsets.

Use a dedicated Kafka container or test broker with run-scoped topics/namespaces.

Principles:

- Never share test topics with production or staging environments.
- Use interaction-specific message keys and correlation IDs.
- Reset topic/consumer offsets or create fresh topics per test run.
- Wait for broker readiness and metadata propagation before publishing.
- Keep serializers, header mappings, and producer adapters real if they are the boundary under verification.
- Stub unrelated external services called by the producer to avoid network dependencies.

### Distinguishing Message Contract Errors from Broker Errors

| Symptom | Classification |
|---|---|
| Producer cannot connect to Kafka | Broker/network |
| Topic missing or ACL denied | Infrastructure/config |
| Message produced, yet payload misses Pact-required field | Contract mismatch |
| Wrong headers/metadata | Contract mismatch |
| Verifier times out waiting for message | Could be broker, producer, or test synchronization; needs trace |
| Stale message from earlier test read | Data isolation/offset |
| Serialization exception before publish | Runtime/serializer; likely implementation bug, yet no message exists to compare |

A passing message contract does not prove the production Kafka cluster has sufficient partitions, replication, or retention. Those infrastructure properties need separate integration/operational tests.

## 13. Distinguishing Broker Pact-Loading Errors from Provider Target Errors

The Pact Broker sits in the test orchestration path, not the business request path.

**Pact loading errors:**

- Wrong Broker URL.
- Expired token or missing read permissions.
- TLS/DNS/network unreachable.
- Selector finds no matching Pacts.
- Broker returns an error serving content.

**Provider target errors:**

- Spring Boot fails to start.
- Random port not passed accurately to HttpTestTarget.
- Application bound only to a different network interface.
- Wrong request path/base path.
- Target shuts down before tests finish.

**Result publication errors:**

- Provider verification ran, yet the token is read-only.
- Provider version missing or mismatched with artifact.
- Publish Broker URL differs from the URL queried by the deployment gate.
- Network fails after verification finishes.

Do not handle all three with a single blanket retry. Retrying Broker access will not fix a provider port; restarting Spring Boot will not fix a publish token. Retry the right error layer with bounds and clear logging.

## 14. Using Logs, Correlation IDs, and Reports to Pinpoint Root Causes

A useful report connects a Pact interaction to provider and dependency logs.

Log:

- Consumer name/version and Pact identity.
- Provider name/version.
- Interaction description.
- Provider state name.
- Test run ID and correlation ID.
- HTTP method/path (never log secrets or sensitive payloads).
- Provider target host/port.
- Request/response status and content type.
- Mismatch path, e.g., $.availableQuantity.
- Outbound dependency host/service name (without credentials).
- Wait duration, retry count, and exception class.
- Broker publish outcome.

Structured log example:

```text
testRun=run-204
provider=inventory-service
providerVersion=inv-7f31
consumer=order-service
consumerVersion=ord-a91c
interaction="available stock for SKU-42"
state="SKU-42 exists with 5 units"
correlationId=contract-run-204-01
target=http://localhost:49152
httpStatus=200
mismatchPath=$.availableQuantity
mismatch="expected integer field was missing"
```

This log is illustrative. In production-like tests, redact personal data, tokens, authorization headers, and sensitive fields. Never dump entire bodies into logs when payloads contain secrets.

### Decisive Signals

- Correlation ID and HTTP response from provider present: inspect response/contract comparison.
- No request reached the provider: check loader, lifecycle, and target.
- Request arrived yet never entered the controller: check network mapping, gateway/filters, or routing.
- Request reached controller yet threw before responding: check provider state and dependencies.
- Response arrived and mismatch report cites a JSON path: check serializer/DTO/implementation.
- Tests PASS yet Broker lacks result: check the publish step separately.

## 15. When to Retry and When to Fix the Test

Retries fit only transient, recoverable failures such as a starting container or brief Broker disconnect. Never use retries to mask deterministic bugs.

| Failure | Retry Appropriate? | Action Needed |
|---|---|---|
| Container not ready during startup | Yes, with timeout | Wait for healthcheck/readiness |
| Brief Broker timeout from flaky network | Yes, bounded | Retry accessing the right URL |
| Connection refused due to wrong target port | Never retry endlessly | Fix target/port mapping |
| Provider state always seeds wrong data | No | Fix fixture/state |
| Body missing field on every run | No | Fix implementation or contract per agreement |
| Expired token | Not retry alone | Provision valid credentials |
| HTTP 500 from dependency outage | Only after dependency recovery or proper stubbing | Identify root cause |
| Race condition from shared database | Retries do not fix root cause | Isolate data and transactions |
| Unexplained test timeout | Only after capturing traces | Identify where execution hangs |

A bounded retry can reduce false failures from slow startup, yet if the same interaction repeatedly fails with the same mismatch, that is a deterministic signal needing resolution. Never publish a false PASS merely because a rerun succeeded against a different Pact set.

## 16. Isolating Data and Cleanup to Avoid Cross-Interaction Interference

Provider verification typically runs multiple interactions in one test suite. If state from an earlier interaction lingers, a later interaction receives wrong data.

Example:

- Interaction A seeds SKU-42 with quantity 5.
- Interaction B expects SKU-42 out of stock.
- If fixture B only updates partially or skips cache eviction, the response may still report 5.

Design fixtures around these steps:

1. **Arrange:** create exact data for the provider state.
2. **Act:** verifier sends the Pact request/message.
3. **Assert:** verifier compares results; supplementary tests may check side effects.
4. **Cleanup:** delete data or destroy containers/namespaces.

When using database transaction rollbacks on the test thread while provider requests execute on an HTTP server thread, rollbacks may not cover server operations. Setup data must commit for requests to see it; cleanup can run after the interaction in a separate transaction.

Never use fixed IDs against a shared database when jobs run in parallel. Create run-scoped namespaces or dedicated containers to avoid collisions.

## 17. Do Not Turn Contract Tests into External Vendor Uptime Checks

A provider may call many external systems: payment gateways, address validation, tax services, notifications, fraud scoring. If contract tests call the live internet, results depend on:

- Whether the external vendor is up.
- Runner DNS and proxies.
- Whether API keys are still valid.
- Rate limits and quotas.
- Changing external data.
- Request costs or side effects.

When the goal is verifying inventory-service satisfies its Pact with order-service, these factors should not decide the outcome.

Use fake/mock servers or test doubles at outbound boundaries. Define required success and error responses while keeping the provider's real HTTP client, mapping, and error handling. Dedicated tests for external integrations can run in a controlled integration suite using sandbox credentials and an appropriate schedule.

**Never call production endpoints or use production credentials in routine provider verification.**

## 18. A Layered Testing Strategy

You do not have to choose between "mock everything" and "make everything real." Divide evidence across layers:

| Test Layer | Real Scope | Replaceable Dependencies | Evidence |
|---|---|---|---|
| Consumer Pact test | Consumer code building requests and handling responses | Provider emulated by Pact mock server | How the consumer actually communicates |
| Provider Pact verification | Provider HTTP/message boundary, serialization, validation, state | Dependencies outside contract are stubbed | Provider satisfies consumer Pacts |
| Repository integration | Repositories, ORM, DB engine | Services outside DB are faked | Queries, mappings, transactions |
| External adapter integration | HTTP/Kafka clients and peer protocols | Peer runs sandbox/container/mock server | Adapter handles protocol and errors |
| End-to-end/smoke | Journey across selected components | May use dedicated integration environment | Overall behavior inside an environment |

Pact provider verification does not replace repository integration or end-to-end tests. Conversely, passing E2E tests do not replace verifying individual consumer contract versions in the Broker.

## 19. Example Investigation of a Failed Provider Verification

Suppose provider test logs show:

```text
Interaction: available stock for SKU-42
State: SKU-42 exists with 5 units
Request: GET /api/stock/SKU-42
Error: expected HTTP 200 but received HTTP 500
```

Do not immediately edit the Pact or change the expected status to 500. Investigate in order:

**Step 1 — Check whether the request reached the right provider.** Confirm host, port, path, and Spring Boot startup.

**Step 2 — Locate the correlation ID.** Check whether the controller received the request and where the exception occurred.

**Step 3 — Check the provider state.** Did the fixture create SKU-42 and commit the data?

**Step 4 — Check dependencies.** Can the repository reach the database? Did the pricing API or inventory cache time out?

**Step 5 — Rerun in an isolated environment.** Use a DB container/test database and stub out-of-boundary external APIs.

**Step 6 — Inspect the response under valid execution conditions.** If the provider returns 200 yet omits availableQuantity, that is a clear body mismatch.

**Step 7 — Publish only meaningful results.** Never turn an infrastructure setup error into evidence that the provider contract FAILed if the verifier could not properly evaluate the interaction. If the runner records the interaction as FAIL due to a 500 response, preserve the report and investigate the root cause before deciding to change any contract.

## 20. Controlling Timeouts per Dependency

One huge global timeout lets tests hang for a long time; timeouts that are too short cause false failures. Configure separate timeouts for:

- Spring context startup.
- Database/container readiness.
- HTTP connection to provider target.
- Outbound HTTP dependencies.
- Kafka metadata/publish/consume.
- Individual interactions.
- Fetching Pacts and publishing results to the Broker.

Conceptual configuration example:

```yaml
test:
  startup-timeout: 60s
  database-ready-timeout: 45s
  provider-http-connect-timeout: 3s
  provider-http-read-timeout: 10s
  external-api-timeout: 2s
  interaction-timeout: 15s
  broker-connect-timeout: 5s
  broker-publish-timeout: 10s
```

This configuration is illustrative, not standard Spring/Pact property names. Projects must map these to the corresponding HTTP client, Testcontainers, JUnit, Pact, and CI runner properties.

When a timeout occurs, logs must identify which component timed out. A SocketTimeoutException from a pricing client differs from the verifier timing out waiting for the provider HTTP target.

## 21. Verification Results and Pact Broker

After provider verification runs, distinguish:

1. **Interaction verification:** the verifier sent requests/received responses and compared them.
2. **Test execution result:** JUnit/Gradle/Maven aggregates suite outcomes.
3. **Publish result:** whether the Pact verifier sent results to the Broker and the Broker accepted them.
4. **Compatibility decision:** can-i-deploy evaluates relevant participant versions and environments.

One suite may run interactions, hit mismatches, and publish a FAIL result. Another suite may fail to run interactions due to a DB startup failure; that is a test environment error. Another suite may PASS locally while result publishing fails due to a token error; the Broker still lacks evidence.

Do not rely solely on the overall exit code or a single "Tests passed" line. Inspect:

- Which Pact/consumer versions were loaded.
- Which provider version was verified.
- How many interactions executed.
- Mismatch reports.
- Provider state errors.
- Infrastructure/dependency exceptions.
- Publish response from the Broker.

can-i-deploy is only meaningful when version metadata and verification results are published accurately. If the Broker never receives results, deployment gates may return unknown even when local tests passed.

## 22. Spring Boot Example: Keep HTTP Boundary Real, Stub External Dependencies

Suppose a controller calls a service, and the service calls PricingClient:

```java
@RestController
@RequestMapping("/api/stock")
class StockController {
    private final StockService stockService;

    StockController(StockService stockService) {
        this.stockService = stockService;
    }

    @GetMapping("/{sku}")
    StockResponse getStock(@PathVariable String sku) {
        return stockService.getStock(sku);
    }
}
```

The service uses a real repository and pricing client:

```java
@Service
class StockService {
    private final StockRepository repository;
    private final PricingClient pricingClient;

    StockService(
            StockRepository repository,
            PricingClient pricingClient) {
        this.repository = repository;
        this.pricingClient = pricingClient;
    }

    StockResponse getStock(String sku) {
        Stock stock = repository.findBySku(sku)
            .orElseThrow(() -> new StockNotFoundException(sku));

        Price price = pricingClient.getPrice(sku);

        return new StockResponse(
            stock.getSku(),
            stock.getAvailableQuantity(),
            price.amount(),
            price.currency()
        );
    }
}
```

During provider verification:

- Controller and StockService run for real.
- Repository can hit a DB container to verify data and mappings.
- PricingClient keeps its real HTTP client, while base URL points to WireMock/MockWebServer.
- The mock server returns a deterministic price fixture.
- The Pact verifier sends HTTP requests to the real Spring Boot target.

Thus tests catch route bugs, serialization errors, repository mapping mistakes, wrong pricing URLs, and pricing response mapping issues without depending on the live pricing service.

If the Pact excludes unitPrice and pricing logic is outside contract scope, faking at a deeper adapter layer can be considered. Base the decision on which boundary needs proof, not on a habit of mocking every interface.

## 23. Signs a Test Is Improperly Isolated

| Sign | Risk |
|---|---|
| Mocking controllers in provider verification | Fails to test real routes and serialization |
| Mocking ObjectMapper or response DTO mappers | Misses real JSON bugs |
| Mocking provider service to return canned Pact body | Test verifies only the mock, not the provider |
| Calling production APIs from tests | Depends on uptime, credentials, data, and side effects |
| Using unreset shared databases | Cross-talk between interactions and CI jobs |
| Tests pass only on a developer's machine | Non-reproducible local dependencies/ports/configs |
| Fixed sleeps to wait for containers | Race conditions and slow tests |
| Catching all exceptions and returning default responses | Masks dependency bugs and creates false passes |
| Unlimited retries | Masks deterministic failures |
| Checking only test suite exit code | Unclear which interactions ran or whether Broker received results |
| Not checking how many Pacts loaded | Can PASS with zero interactions |
| Reusing the same provider version across builds | Broker results no longer map to exact code |

Good isolation makes tests **less coupled while keeping the boundary under test intact**. If a test turns green because a mock replaced the very implementation under verification, that is over-isolation.

## 24. Checklist Before Concluding a Contract Mismatch

| Question | If the Answer Is "No" |
|---|---|
| Did Pacts load cleanly for the right consumer versions? | Investigate Broker URL, token, selectors |
| Was the provider target ready? | Check Spring startup, port, and readiness |
| Did provider state setup finish? | Check fixtures, DB, and transactions |
| Did the request actually reach the endpoint? | Check routing, networking, and target |
| Did the provider return an HTTP response/message? | Investigate exceptions, dependencies, and timeouts |
| Was the response a provider business response? | Check proxies/gateways and error mapping |
| Is there a specific path/status/header mismatch? | Compare actual against Pact |
| Were external dependencies properly isolated? | Use test doubles/containers at the right boundary |
| Is data reproducible and free of interference? | Reset fixtures, namespaces, and cleanup |
| Did publishing results succeed? | Check tokens, versions, and Broker endpoint |
| Did the Broker record the exact provider version? | Cross-check immutable version with artifact |
| Did the gate evaluate the right environment? | Check deployment records and Matrix |

## 25. Key Takeaways

To separate contract errors from network and external resource errors, inspect by **execution stage** and **boundary under test**:

- Pact Broker is the contract source and verification result store.
- Provider target is the real HTTP/message implementation under verification.
- Provider states prepare data for interactions.
- Databases, Kafka, and external APIs are dependencies requiring tailored isolation strategies.
- A response mismatch is evidence that the contract was not satisfied.
- Connection, readiness, credential, or resource failures are usually setup/infrastructure errors; restore conditions and rerun.
- HTTP 500 can trigger an interaction mismatch while the root cause is a dependency outage; keep both the comparison result and the execution cause.
- A passing test only holds value when the right Pacts loaded, the right provider artifact ran, and results were published to the Broker.

In Java/Spring, reliable provider verification keeps contract-scoped controllers, serialization, and logic real; prepares provider states with isolated fixtures; uses databases/containers when persistence evidence is needed; and stubs out-of-scope dependencies to eliminate flaky networking. This lets teams fix true root causes, avoid false failures, and prevent environment noise from hiding real breaking changes.
