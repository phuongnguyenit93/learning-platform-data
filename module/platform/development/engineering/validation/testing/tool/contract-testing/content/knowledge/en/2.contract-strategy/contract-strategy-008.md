# Combining Contracts with Business Testing and Infrastructure Testing

In a multi-service Java/Spring system, an API returning HTTP 200 with valid JSON structure can still cause business failures: overselling inventory, miscalculating order totals, or charging twice. Conversely, business rules can pass unit tests while the application fails when connecting to PostgreSQL, Kafka, or an external service. **Contract testing, business testing, and infrastructure testing must form complementary layers of evidence**, rather than trying to use one test type to prove everything.

This lesson belongs to the **contract strategy** group: defining test boundaries, coordinating Pact, Pact Broker, and Spring Cloud Contract with Java/Spring tests, isolating data, managing versions, and bringing compatibility evidence into CI/CD.

## 1. Three questions to answer before writing tests

Suppose an e-commerce system has the following components:

- `order-service`: accepts order requests, applies ordering rules, and persists orders in PostgreSQL.
- `inventory-service`: provides stock levels and accepts stock reservation requests.
- `payment-service`: creates payment transactions and returns statuses.
- Kafka: delivers `order.created` events to asynchronous processors.

Simplified processing flow:

```mermaid
flowchart LR
    Client[Client / Public API] --> Order[order-service]
    Order -->|GET /api/stock/sku| Inventory[inventory-service]
    Order -->|POST /api/reservations| Inventory
    Order -->|POST /api/payments| Payment[payment-service]
    Order --> DB[(PostgreSQL)]
    Order -->|order.created| Kafka[(Kafka)]
    Kafka --> Notification[notification-service]
```

For every behavior to test, first ask:

1. **Do the systems understand each other?** This is the *contract* question: do requests, responses, headers, statuses, schemas, and messages match the agreement between consumer and provider?
2. **Does the system make the right decisions?** This is the *business* question: is stock sufficient, is pricing accurate, is status recorded properly, and are duplicate payments prevented?
3. **Do components operate properly when wired together for real?** This is the *infrastructure/integration* question: do transactions commit, do queries run on the real database, do messages flow through Kafka, and are timeouts and connection configs valid?

An end-to-end (E2E) journey can verify overall business outcomes when these components run together. E2E should be reserved for critical scenarios, because failures there are harder to diagnose than focused tests at individual boundaries.

| Evidence layer | Primary target | Claims you can make | What remains unproven |
|---|---|---|---|
| **Contract test** | Consumer–provider or producer–consumer interactions | Both sides obey the communication expectations recorded in the contract | Overall business rules, real networking, database, and broker reliability |
| **Business test** | Rules, use cases, policies, business invariants | Given deterministic inputs and state, business decisions are correct | External providers actually support the API; wiring, serialization, and prod config are right |
| **Infrastructure/integration test** | Spring context, database, broker, HTTP adapters, transactions | Real components in the test scope connect and execute properly | Every business case, every consumer, and full-system journeys are correct |
| **E2E/acceptance test** | Flow from public entry point to observable outcome | A key business journey works across required layers | All edge cases and all version combinations have been checked |

These are **dimensions of verification**, not mutually exclusive labels. A provider verification test may boot a Spring context and query a database; it uses integration mechanics, yet its primary goal and assertions remain contract compliance.

## 2. Designing contracts at the right boundary

`order-service` is a consumer of the inventory API. To decide whether an order can be placed, it needs minimal information:

```http
GET /api/stock/SKU-42
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

A useful contract needs to clarify:

- Request uses `GET` and a path containing the `sku` parameter.
- Success response returns HTTP `200`, JSON with `sku` as string and `availableQuantity` as integer suitable for consumer processing.
- When the SKU does not exist, the provider must return a structured error that the consumer actually handles, such as `404` with an agreed error code.
- Required headers such as `Content-Type`, `Accept`, or identity/authorization headers must be declared if the consumer depends on them.
- Fields unused by the consumer should not be locked down unnecessarily.

If the provider renames `availableQuantity` to `quantity` before the consumer updates, the contract can detect the incompatibility. If the provider still returns valid schema reporting stock `5` when the real database only has `2`, this contract **is insufficient** to conclude inventory business logic is right.

### Pact: evidence from consumer and provider

With **Pact**, consumer tests run `order-service`'s HTTP client against a mock provider and declare expected interactions. The generated Pact file is the executable agreement. Provider verification then starts the `inventory-service` version under test, replays those requests, and compares responses against the contract's matching rules.

Responsibility diagram:

```mermaid
flowchart TD
    C[Consumer test<br/>order-service + Pact mock] --> P[Versioned Pact contract]
    P --> B[Pact Broker]
    B --> V[Provider verification<br/>inventory-service]
    V --> R[Versioned verification result]
    R --> B
    B --> G[can-i-deploy before deployment]
```

Key practical points:

- Use **matchers** for variable values like SKUs, IDs, or quantities, while preserving the type and structural constraints the consumer truly needs. Do not hardcode every dynamic value, nor relax rules so invalid schemas pass.
- **Provider states** establish deterministic test preconditions, such as "SKU-42 exists with available quantity 5" or "SKU does not exist". States are interaction preconditions, not replacements for business invariant tests.
- Test both success paths and error branches handled by the consumer: out of stock, SKU not found, standardized application errors, etc.
- Publish Pacts with **consumer version** and verification results with **provider version**. Never use a "green" result from one version to infer compatibility for another version.
- When checking deployability, use environment and version data recorded on the Broker with `can-i-deploy`; this reflects **existing contract compatibility evidence**, not a guarantee that all infrastructure dependencies are healthy.

### Spring Cloud Contract: contracts, provider tests, and stubs

With **Spring Cloud Contract**, teams can define HTTP contracts on the provider side using a DSL, then generate provider tests and stub artifacts. Illustrative Groovy syntax example:

```groovy
Contract.make {
    description("Query inventory for an existing SKU")
    request {
        method GET()
        urlPath('/api/stock/SKU-42')
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body([
            sku: 'SKU-42',
            availableQuantity: 5
        ])
    }
}
```

During provider builds, tests generated from the contract verify the endpoint. Stubs generated from the same contract can be consumed via Stub Runner to test adapter logic without starting `inventory-service`. To avoid self-validating contracts, cross-check contract contents with consumer needs and verify the real consumer calls the exact endpoint.

The DSL snippet above is simplified to focus on boundaries; real projects still need base tests, fixtures/provider states, matchers, plugin versions, and stub generation config.

**Where the two tools intersect:** Pact typically organizes workflows around consumer expectations published to a Broker; Spring Cloud Contract typically organizes around provider-side contracts and versioned stubs. Both can be part of a multi-layered testing strategy. Choose based on API ownership, how teams develop independently, and desired compatibility controls.

## 3. Placing business rules in the business testing layer

Suppose an order requests `3` items while stock only has `2`. The system rule is: **do not initiate payment and do not record a successful order when out of stock**. A contract with `inventory-service` can confirm the API returns a valid numeric quantity, yet does not prove `order-service` makes the right rejection decision.

At the business layer, verify invariants without booting the full system:

- Ordered quantity must be positive; reject zero or negative numbers.
- Do not create payments when available quantity is less than ordered quantity.
- Order totals are calculated server-side from valid prices; never trust client-submitted totals directly.
- Reusing the same idempotency key for a request must not create duplicate payments.
- When payment fails, order status and stock reservation compensation must obey agreed rules.
- State transitions may occur only along allowed paths, e.g. `PENDING → PAID` or `PENDING → REJECTED`.

JUnit 5 + Mockito example at the use-case level (interfaces and types defined in the application):

```java
@Test
void outOfStock_doesNotInitiatePayment() {
    // Given: business rule, no real provider needed.
    when(inventoryPort.availableQuantity("SKU-42")).thenReturn(2);

    // When
    PlaceOrderResult result =
        orderUseCase.place(new PlaceOrderCommand("SKU-42", 3));

    // Then
    assertThat(result.status()).isEqualTo(REJECTED_OUT_OF_STOCK);
    verifyNoInteractions(paymentPort);
    verify(orderRepository, never()).save(any());
}
```

This example assumes the use case persists orders only on success. If the design stores rejected orders for auditing, adjust the repository assertion to match the official rule. What matters is that **assertions reflect business policy**, unclouded by API mocking mechanics.

Another test should verify behavior when stock suffices yet payment is declined: the order does not transition to `PAID`; releasing the reservation is requested or queued for retry per design. For distributed processing, explicitly document eventual consistency and compensation mechanisms rather than assuming a single transaction spans multiple service databases.

### When do business tests need contract stubs?

Pure business tests can use fake implementations of `InventoryPort` to check logic cleanly. When verifying that the real adapter translates requests/responses properly and the use case handles HTTP outcomes as expected, boot the consumer against a Pact mock server or Spring Cloud Contract stub.

These test forms provide different evidence:

- **Business test with fake port:** ordering decisions based on stock levels are right.
- **Consumer test with contract stub:** HTTP client builds the right request, parses responses, and maps errors into outcomes the use case understands.
- **Business integration test with stub:** Spring wiring and the `port → adapter → use case` call flow work; still does not prove the real provider runs in the target environment.

Never push the entire set of business rules onto contract assertions. If a new requirement changes pricing formulas without changing the API, that calls for more business tests, not necessarily contract edits.

## 4. Using integration tests to prove adapters and real infrastructure

Infrastructure testing here focuses on **behavior when wired to real dependencies within test scope**: PostgreSQL, Kafka, HTTP servers, Spring configuration, serializers, transactions, retries, and connection security.

### Databases and transactions

Suppose `order-service` must persist an order, payment reference, and outbox record in the same transaction. Business tests using fake repositories cannot prove:

- SQL and JPA mappings work with real PostgreSQL.
- Unique constraints on `idempotency_key` block duplicates even under concurrent requests.
- Transactions roll back all changes on error.
- Outbox and order records commit atomically.
- Schema migrations match entities and application queries.

You can use Testcontainers to spin up a dedicated PostgreSQL instance for tests, then run `@SpringBootTest` or appropriate test slices. Example dynamic database setup with Spring and Testcontainers:

```java
@Testcontainers
@SpringBootTest
class OrderPersistenceIT {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void configureDb(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // Tests must assert:
    // - order and outbox commit together
    // - errors inside transaction roll back both
    // - duplicate idempotency_key is blocked per design rules
}
```

This is a configuration skeleton; Testcontainers dependencies, drivers, migrations, and concrete tests/assertions are needed for a complete test. A useful verification technique is querying the database after the action to verify actually committed state, rather than merely asserting a mock repository's `save()` was called.

### Kafka and asynchronous communication

Suppose after saving a valid order, `order-service` emits:

```json
{
  "eventId": "evt-1001",
  "eventType": "order.created",
  "orderId": "ord-501",
  "amount": 120000,
  "currency": "VND"
}
```

Distinguish three questions:

1. **Message contract:** does the consumer (e.g., `notification-service`) receive `orderId`, `amount`, and `currency` with agreed types? If the producer renames `orderId` to `id`, compatibility checks must fail for active consumers.
2. **Messaging integration:** does the real producer serialize accurately, publish to the right topic, does the broker accept it, and does the consumer deserialize and process it? Should partition keys, serializers, and retry/DLQ paths be verified?
3. **Business behavior:** when an order is confirmed, does exactly one business outcome occur, or does redelivering an event under at-least-once semantics avoid sending duplicate notifications/transactions?

Message contract tests verify **communication format and expectations**. Tests with a Kafka container verify **transmission and reception on a real broker**. Business and integration tests verify **correct event consequences**, including deduplication and final state.

For asynchronous retries, avoid fixed `Thread.sleep(...)` calls. Poll with bounded timeouts, assert final state, and ensure consumer groups, topics, and data are isolated per test run.

### Networking and configuration

Contract tests can assert an `Authorization` header appears on a request, yet cannot by themselves prove TLS certificates, secrets, DNS, ingress, firewalls, service discovery, or runtime access policies are valid. For those risks, add integration, smoke, or environment-specific infrastructure tests.

Examples:

- Connecting to real databases with least-privilege user accounts.
- Checking Kafka ACLs or topic names in test environments.
- Verifying requests through gateways with real authentication configs.
- Testing timeouts, retries, and circuit breakers via controlled connection faults.
- Separating performance, load, and disaster-recovery tests when SLAs require them; those goals exceed schema contract evidence.

There is no need to pull the entire real system into a single integration test. Pick one critical dependency per controllable scope, keeping tests focused enough to pinpoint root causes.

## 5. Designing a test suite by risk for an ordering journey

The same `POST /api/orders` use case can be covered across layers:

| Scenario | Contract test | Business test | Infrastructure / integration test | E2E |
|---|---|---|---|---|
| `inventory-service` removes `availableQuantity` | Provider verification catches unmet interaction | Not necessarily changed | Real calls may fail deserialization | Checkout may fail |
| Stock is 2 while customer orders 3 | Quantity schema remains valid | **Required** to reject, no payment | Can verify DB state transitions | Pick one key rejection flow |
| Payment request retried on timeout | Contract verifies idempotency header/request if agreed | **Required** not to cause duplicate effects | Verify unique keys, retries, concurrency | One key recovery scenario |
| Kafka topic renamed | Message schema may remain valid | Order rules may not change | **Required** to verify publish/consume on right topic | May detect missing notification |
| PostgreSQL migration drops column used by repo | Outside API contract | Mock repos can stay green | **Required** to run migrations and real queries | May fail yet hard to localize |
| Payment returns `DECLINED` | Contract describes status/body consumer relies on | **Required** to update order and compensate properly | Verify persistence, outbox, retries | Pick key failure scenario |
| Payment API path changed | Contract test catches request mismatch | Pure logic stays green | HTTP adapter integration can catch it | E2E may fail late |
| Gateway misconfigures route/secret | Does not prove environment routes/secrets | Does not detect | Environment smoke/integration catches it | E2E journey catches it |

From this table follows the strategy: **contract tests protect communication boundaries; business tests protect decisions and invariants; infrastructure tests protect execution mechanics.** Relying solely on an end-to-end suite to replace all layers yields slow feedback loops and hard-to-trace failures.

## 6. Combining tests by point of change

### Case A — Provider changes response structure

`inventory-service` renames `availableQuantity` to `remainingStock`.

- Existing consumer Pact fails to match the provider's verified response: breaking risk caught prior to release.
- Provider can keep the old field during transition or coordinate a new consumer release.
- Once the consumer updates how it reads data, update consumer tests and related business tests.
- Integration tests need updating only if data transport or real dependencies changed significantly.
- Before deployment, use versioned verification results on the Broker to validate running combinations.

### Case B — Reservation hold policy changes

New rule: an order may hold stock for at most 15 minutes; expired holds must release reservations.

- HTTP schema may remain **unchanged**; existing contract tests remain valid.
- Business tests must verify before/after the 15-minute mark using a controlled clock, covering paid and unpaid states.
- Integration tests must check the scheduler job or worker, transactions, persistence, and reservation-release messages if any.
- E2E should keep only high-value scenarios; do not wait 15 real-time minutes in every test.

This illustrates why **green contract tests do not imply new logic is correct**.

### Case C — Kafka configuration changes

The team renames a topic or rolls out a new security policy.

- If the event schema is unchanged, message contracts remain green.
- Integration/smoke tests must check producer–broker–consumer using the real topic name, serializer, credentials, and ACLs.
- Business tests still verify consumer idempotency and final state upon event redelivery.
- E2E verifies key journeys observe asynchronous outcomes.

The change centers on infrastructure, so running targeted infrastructure tests makes far more sense than modifying contracts without schema changes.

## 7. Isolating data and state to avoid false results

A good test suite must be **independent, repeatable, and clear when failing**.

### Isolation in contract tests

- Consumer tests use dedicated mock servers; never depend on production endpoints.
- Provider verification defines explicit provider states, e.g. `"SKU-42 exists with availableQuantity=5"`.
- Each interaction prepares data for its own state; never depend on execution order of other interactions.
- If provider verification uses a database, seed or reset fixtures in a controlled way, avoiding reusing data created by parallel tests.
- Matchers allow valid variable data while still constraining fields the consumer needs.

### Isolation in business tests

- Use fakes/mocks on outbound ports to stay focused on rules.
- Fix clocks, ID generators, and required inputs when testing deadlines, idempotency, or retries.
- Structure tests with `Given–When–Then` and names stating the rule clearly.
- Assert side effects that **must not occur**, such as not creating payment requests when out of stock.

### Isolation in infrastructure/integration tests

- Use dedicated test databases/schemas/containers or reliable cleanup mechanisms.
- Use transaction rollback when appropriate; do not assume rollback cleans up messages already sent to a broker or processed asynchronously.
- Isolate topics, consumer groups, idempotency keys, and entity IDs across parallel tests.
- Await asynchronous outcomes with bounded polling timeouts rather than fixed sleep intervals.
- Retain enough logs and diagnostics to pinpoint whether failures lie in application code, database, broker, serializer, or environment config.

### Isolation in E2E tests

- Dedicate sandbox environments, test users, tokens, and payment sandboxes.
- Clean up or namespace orders, products, events, and user data.
- Limit E2E to high-value journeys to avoid coupling to too many volatile services.
- Distinguish product bugs from environment outages, dirty data, or third-party failures.

Flaky tests caused by shared mutable data train teams to ignore real alerts. Therefore, data isolation is part of compatibility strategy, not merely a test-engineering optimization.

## 8. Bringing evidence into CI/CD

Pipelines can be structured into decision gates by cost and scope. Example:

```mermaid
flowchart TD
    Commit[Commit / Pull request] --> Unit[Unit + business tests]
    Commit --> Consumer[Consumer contract tests]
    Commit --> Infra[Integration tests with DB / broker]
    Consumer --> Pact[Publish Pact with consumer version]
    Pact --> Verify[Provider verification by version]
    Verify --> Broker[Publish verification result]
    Unit --> Build[Build artifact]
    Infra --> Build
    Broker --> Gate[can-i-deploy for target env]
    Build --> Gate
    Gate --> E2E[Selective E2E/smoke]
    E2E --> Deploy[Approve and deploy]
```

This is a logical responsibility diagram; real pipelines may split across repositories or trigger provider verification via webhooks/CI when contracts are published. Consumer pipelines do not need to run provider tests directly.

A practical stage-by-stage strategy:

1. **On consumer pull requests:** run unit and business tests, run consumer Pact tests, prepare/publish contracts tagged with exact version identifiers per team policy.
2. **When new contracts or provider code change:** run provider verification for relevant consumer versions; publish results to Pact Broker.
3. **On each service build:** run critical integration tests with PostgreSQL/Kafka or real adapters; transaction, migration, or serializer failures must block the build.
4. **Before deployment:** call `can-i-deploy` with participant version and target environment, ensuring the Broker has compatibility evidence against currently present versions.
5. **Post-deploy or in staging:** run smoke/E2E for critical ordering journeys; record deployed versions in the environment so subsequent evaluations have accurate data.

### What to distinguish when setting quality gates

- **Provider verification PASS**: the provider satisfied the verified set of interactions. Does not prove gateways, credentials, or all business flows work.
- **Business tests PASS**: rules encoded in tests hold for chosen fixtures. Does not prove the real provider satisfies contracts.
- **Infrastructure tests PASS**: real dependencies in the test environment collaborated properly for tested scenarios. Does not extrapolate automatically to production if configurations differ.
- **`can-i-deploy` PASS**: contract compatibility evidence exists for queried versions and environment. Not an actual deployment test.
- **E2E PASS**: the journey executed properly in that environment. Does not guarantee all branches or load levels behave cleanly.

Group failure reports by root-cause category (contract mismatch, business invariant, database/messaging, environment) and retain versions, test reports, pact verifications, and logs for fast triage. A test name alone is insufficient to show which evidence layer failed.

## 9. Avoiding duplication and common gaps

**Mistake 1 — Cramming every rule into contracts.** Contracts get locked to specific prices, timestamps, IDs, or internal data. Every valid change breaks tests. Restrict assertions to what consumers depend on; move calculations and policies to business tests.

**Mistake 2 — Mocking too deeply in integration tests.** If database, broker, and HTTP adapters are all mocked, the test may check orchestration flow yet fails to prove real infrastructure. Every integration test must identify at least one real connection boundary it is responsible for verifying.

**Mistake 3 — Using stubs to conclude the provider is healthy.** Stubs help consumers run independently, yet only represent defined contracts. Provider verification and infrastructure/deployment tests are required for evidence about real implementation and environments.

**Mistake 4 — Testing only the happy path.** Communication may succeed on HTTP `200`, yet consumers break on `404`, HTTP `409`, timeouts, or payment declines. Contracts should cover agreed error branches actually handled by consumers; business tests must verify corresponding business consequences.

**Mistake 5 — Looking only at green status while ignoring versions.** An old provider version may have verified cleanly while the new build never ran; a consumer in production may differ from the consumer just built. Tie results to exact versions and environments before deciding deployment.

**Mistake 6 — Turning E2E into the catcher for every bug.** Checking every layer only at the end of the pipeline slows feedback and obscures root causes. Push focused checks down to contract, business, and integration tests, keeping E2E for high-risk journeys.

**Mistake 7 — Failing to check consistency under retries.** Request/response contracts may pass completely while the app double-charges payments or processes duplicate events. Add business tests for idempotency and integration tests for unique constraints, outbox, broker retries, and recovery E2E where critical.

## 10. Test planning template for a change

Before implementing a change, fill in the table below to determine which tests to add or update.

| Check question | Example with ordering feature | Required evidence |
|---|---|---|
| What does the consumer depend on from the provider? | `availableQuantity` is an integer, HTTP `404` when SKU missing | Pact or Spring Cloud Contract and provider verification |
| Which business rules must hold? | Out of stock means no payment; server computes total | Unit/business tests in use case or domain |
| Which real dependencies could break behavior? | Order/outbox transaction, unique key constraint, Kafka serializer | Integration tests with PostgreSQL/Kafka or real adapters |
| What are the consequences of error responses and retries? | Payment decline, timeouts, duplicate events | Appropriate business tests + integration tests |
| Which versions will run together? | New consumer version with inventory version in staging | Pact Broker verification + `can-i-deploy` |
| Which journey needs system-level proof? | User places order successfully and receives confirmation | E2E/smoke in suitably configured environment |

When a test catches a failure, the first question is: **what was violated—communication agreement, business rule, or integration mechanism?** Choosing the right testing layer fixes the bug at the proper boundary and adds regression tests close to the root cause. With that strategy, Pact/Pact Broker or Spring Cloud Contract safeguards compatibility across Java/Spring services, while business tests and infrastructure tests prove the system does the right work and runs reliably with real dependencies.
