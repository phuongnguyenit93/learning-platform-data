# Combining Integration Tests with Cross-Team Contract Testing

> **Chapter:** Integration Strategy  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Context:** Learn to design integration tests verifying real interactions across API, service, database, messaging, and external dependencies; practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable CI suites.

## Learning Objectives

After studying this lesson, you will be able to:

1. Explain what **contract testing** proves and how it differs from **integration testing**.
2. Divide responsibilities between **consumer** and **provider** teams communicating over HTTP or messaging.
3. Design a multi-layered test suite: consumer contracts, provider verification, internal integration tests, and selected live cross-system integration flows.
4. Organize contracts, fixtures, test data, and compatibility checks in CI so teams can deploy relatively independently.
5. Analyze cases where **all contracts pass yet system integration still fails**, and add the missing tests.

## 1. Why Combine Both Kinds of Testing?

In multi-team systems, one team routinely calls an API or consumes events owned by another team. Integration failures arise from two distinct layers:

- **Incompatibility at the boundary:** the provider renames `reservationId` to `id`, changes an HTTP status code, drops a message field the consumer needs, alters authentication, or changes a topic/schema without notice.
- **Behavioral failure when real components run:** a request matches the schema yet fails to write the database, a transaction rolls back improperly, a Kafka consumer double-processes, a message fires pre-commit, or services fail to connect in the deployed environment.

**Contract testing** catches incompatibilities early at an interface both teams agreed upon. **Integration testing** verifies that the components and dependencies placed within the test scope actually collaborate to produce the required outcome.

Neither replaces the other. An API can return JSON matching the contract while failing to reserve inventory in its database; conversely, an endpoint can write the database properly yet change HTTP `201` to `200`, breaking consumer handling.

> **Rule:** Contracts answer *“Do both sides understand and satisfy the agreed interface?”*; integration tests answer *“When these components/dependencies run together, does the business behavior actually happen?”* The two checks overlap yet hold **different boundaries and evidence**.

## 2. Running Example: Order Team and Inventory Team

Suppose the **Order Team** owns Order Service and the **Inventory Team** owns Inventory Service. When a customer places an order:

1. `Order Service` accepts `POST /api/orders` and saves the order in `PENDING` status in **Order DB**.
2. Order calls Inventory’s `POST /v1/reservations` with `orderId`, `sku`, `quantity`.
3. Inventory checks stock, writes a reservation in **Inventory DB**, and returns `201` with `reservationId`, `status=RESERVED`.
4. Inventory may emit `inventory.reservation.created.v1` to Kafka; Order consumes the event to update order status, depending on architecture.

```mermaid
flowchart LR
    subgraph O[Order Team - Order Service]
        OA[Order API] --> OB[Order Application Service]
        OB --> OD[(Order DB)]
        OB --> OC[Inventory HTTP Client]
        OE[Reservation Event Consumer] --> OB
    end
    subgraph I[Inventory Team - Inventory Service]
        IA[Reservation API] --> IB[Reservation Service]
        IB --> ID[(Inventory DB)]
        IB --> IP[Event Publisher]
    end
    OC -->|POST /v1/reservations| IA
    IP --> K[(Kafka)]
    K -->|reservation.created| OE
```

The HTTP contract boundary sits between **Inventory HTTP Client** (consumer) and **Reservation API** (provider). For events, roles swap per interface: Inventory is the **event producer/provider**, and Order is the **event consumer**. Responsibility follows the **communication flow under inspection**, not a permanent “provider” label across the whole system.

### Classifying Checks in the Example

| Check | Primary Owner | Valid Conclusion |
|---|---|---|
| Order runs client against an HTTP stub built from the contract; checks reading `reservationId` | Order Team, **consumer contract test** | Order’s client works with responses conforming to the contract it requires. |
| Inventory verifies its real endpoint satisfies contracts published by consumers | Inventory Team, **provider contract verification** | The tested provider version can fulfill the declared interactions. |
| Inventory runs controller → service → repository → PostgreSQL via Testcontainers | Inventory Team, **component integration test** | Inventory’s endpoint and database process data properly inside the running SUT. |
| Order runs controller → service → database with Inventory HTTP stubbed | Order Team, **component integration test** | Order’s internal flow works with simulated Inventory responses; does not prove real Inventory works. |
| Run both services and separate DBs; submit an order in Order and read the real reservation in Inventory | Integration team or both teams, **system integration test** | Cross-system call path and downstream business state work in the test environment. |
| Run both services with Kafka; confirm events from Inventory are consumed properly by Order | Both teams, **system integration test** | Messaging path and async processing work across both systems. |

**Do not equate contract tests with hitting an arbitrary stub.** A stub has value when **generated from or verified against a provider-checked contract**. A hand-written stub never reconciled with the provider can keep tests green even after the live API has changed.

## 3. What Must a Contract Describe?

A good contract captures what the consumer actually relies on and what the provider commits to preserve. For HTTP, this typically covers:

- **Request:** method, path, query params, headers, content type, required auth, and mandatory fields.
- **Response:** status, content type, field structure, data types, and values/formats the consumer requires.
- **Error scenarios:** status codes, business error codes, out-of-stock cases, invalid inputs, or unauthorized errors.
- **Compatibility constraints:** required vs. optional fields, enum values, ID semantics, versioning, and extensible fields.
- **Critical behavioral expectations:** e.g., resending the same `orderId` will not create two reservations; note that such properties usually require supplemental **behavioral/integration tests**, since checking one HTTP response shape is not enough.

### HTTP Contract Example Using OpenAPI

Below is an **illustrative OpenAPI 3.0.3 excerpt** for the `Order → Inventory` interaction. It describes the interface; it belongs in the project’s full API specification and should be checked automatically with appropriate contract/schema validation tools.

```yaml
openapi: 3.0.3
info:
  title: Inventory Reservation API
  version: 1.0.0
paths:
  /v1/reservations:
    post:
      operationId: createReservation
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [orderId, sku, quantity]
              properties:
                orderId:
                  type: string
                  minLength: 1
                sku:
                  type: string
                  minLength: 1
                quantity:
                  type: integer
                  minimum: 1
      responses:
        '201':
          description: Reserved successfully
          content:
            application/json:
              schema:
                type: object
                required: [reservationId, status]
                properties:
                  reservationId:
                    type: string
                    minLength: 1
                  status:
                    type: string
                    enum: [RESERVED]
        '409':
          description: Insufficient stock
          content:
            application/json:
              schema:
                type: object
                required: [code]
                properties:
                  code:
                    type: string
                    enum: [OUT_OF_STOCK]
```

In this contract, the Order Team must read `reservationId` and branch on `201`/`409`. The provider may add optional response fields if the contract and consumer parser allow it; removing `reservationId` or changing `quantity` from integer to string risks breaking consumers.

OpenAPI primarily describes the interface from an API-first view. With **consumer-driven contract testing** (CDC), the consumer also declares **the specific interactions it uses**: for example `POST /v1/reservations` when stock is sufficient vs. out of stock. Tools like **Pact** let consumers publish interaction contracts and let providers run verification against matching data states. **Spring Cloud Contract** also supports defining contracts, generating provider tests, and producing consumer stubs in the Spring ecosystem. Pick one consistent workflow matching your project’s tooling and versions; avoid maintaining two conflicting definitions for the same interaction.

### Asynchronous Message Contracts

If Inventory publishes `inventory.reservation.created.v1`, consumers need an event contract: topic/routing name, key, encoding format, required fields, schema version, and status semantics.

```json
{
  "eventId": "f6a4f071-10c5-4959-a3cc-1c8774dc876a",
  "eventType": "inventory.reservation.created.v1",
  "orderId": "ORD-2026-101",
  "reservationId": "RSV-2026-818",
  "status": "RESERVED",
  "occurredAt": "2026-12-01T10:00:00Z"
}
```

The JSON above is a **sample event**, not a self-enforcing validation schema. Express contracts with JSON Schema, Avro/Protobuf, and Schema Registry appropriate to your architecture; tests must validate payloads/headers against the schema or constraints the consumer relies on. Beyond structure, test **behavior**: does replaying the event create duplicates, how does the consumer handle a wrong version, out-of-order events, or a producer publishing pre-commit? Message contract tests prove the producer builds well-formed messages and the consumer parses valid samples; they do **not automatically prove** Kafka delivery, offset commits, retries, or eventual consistency.

## 4. Dividing Responsibilities Between Teams

Both teams must agree on who writes, who runs, and who fixes red tests.

| Task | Order Team: HTTP Consumer | Inventory Team: HTTP Provider | Integration Team / Pipeline |
|---|---|---|---|
| Identify actually used fields and response cases | Propose and write consumer contracts | Review feasibility, clarify semantics | — |
| Publish versioned contracts with consumer metadata | Publish contracts to chosen broker/repo | Fetch exact contract set to verify | Manage relevant deployment evidence |
| Test client against contract-derived stub | Run on Order PRs | — | — |
| Provider verification with concrete state data | Keep contracts stable, optionally provide examples | Run on Inventory PRs, report outcomes | Collect compatibility matrix |
| Controller/service/DB integration tests | Run with Order DB and stubs/adapters | Run with real Inventory DB | — |
| Cross-system tests with both real apps | Support endpoints, test IDs, tracing | Support endpoints, stock fixtures, tracing | Orchestrate, run key scenarios, gather logs |

For messaging, ownership flips with the flow: Order is the **event consumer**, so it expresses the expectations Order handles; Inventory is the **event producer**, so it must prove emitted messages match the agreed contract. When multiple consumers subscribe to the same event, the provider must consider **all contracts currently used by deployed consumers**, not merely the newest consumer on a development branch.

### Proposed Contract Change Workflow

1. **Consumer describes the need:** requests an optional field or new case and writes a test describing the interaction.
2. **Place contract in a versioned shared store:** broker/repo tracks consumer, branch/version, provider, and verification runs. Manage OpenAPI similarly if taking a specification-first route.
3. **Provider verifies contract against implementation:** seed required state, run tests against the provider’s in-process real API, checking method/path/status/headers/body. Check events at the actual publish/serialization point.
4. **Each team runs its own integration tests:** verify logic, transactions, database, adapters, and messaging.
5. **Pre-deploy, check compatibility with deployed versions:** against consumers/providers actually live in the target environment. With Pact, use **can-i-deploy** when the broker and deployment records are properly wired.
6. **Post-deploy, run a few cross-system tests in a suitable environment:** verify networking, security config, URLs, broker, schema registry, DB, and business paths.

This workflow lets consumers catch type mismatches right on PRs, lets providers catch contract-breaking changes before release, and lets real integrated tests catch bugs stubbed tests cannot see.

## 5. Implementing with JUnit, Spring TestContext, and Testcontainers

### 5.1. Consumer Test: Testing the Client Against Contract Responses

Consumer tests run the **real Order HTTP client** against an HTTP stub server fed from the managed contract. Example flow to confirm:

```text
Given Inventory has enough stock for SKU-42
When  Order calls POST /v1/reservations
      with {orderId: "ORD-42", sku: "SKU-42", quantity: 2}
Then  Inventory responds HTTP 201
      with {reservationId: <non-empty string>, status: "RESERVED"}
And   Order maps it to ReservationResult(reservationId, RESERVED)
```

Implementation-wise, you can use **Pact JUnit 5 consumer tests** to start a mock server from consumer-declared interactions, or **Spring Cloud Contract Stub Runner** to fetch stubs generated from provider-published contracts. After the test runs, publish the interaction contract or version the stub so the provider runs matching verification. Never hardcode a response in an isolated mock and call it a “consumer contract test” without reconciling it with the provider.

Include the `409` case with `code=OUT_OF_STOCK`: Order’s client must recognize out-of-stock rather than treating it as a parse error or timeout. These tests are fast because they avoid booting Inventory Service.

### 5.2. Provider Verification: Checking Real API with Real State

**Provider contract verification** runs Inventory’s implementation, uses fixtures to establish “in-stock” and “out-of-stock” states, and matches responses against registered interactions/schemas. With Pact, provider tests typically hook into the broker and state handlers; with Spring Cloud Contract, generated tests run against a provider base class/context. Adapt configuration to your library version.

The example below is a **component integration test supporting provider behavior verification**, not an automated contract verifier. It proves the real endpoint writes PostgreSQL accurately. Assume Inventory’s migrated schema has `stock(sku, available)` and `reservations(order_id, sku, quantity, status)`, exposes `POST /v1/reservations` honoring the contract above, and enforces unique constraints fitting the project’s data model.

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class InventoryReservationIntegrationTest {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    private final String suffix = UUID.randomUUID().toString();
    private final String sku = "SKU-IT-" + suffix;
    private final String orderId = "ORD-IT-" + suffix;

    @BeforeEach
    void prepareStock() {
        jdbc.update("insert into stock(sku, available) values (?, ?)", sku, 3);
    }

    @Test
    void successfulContractResponseAlsoPersistsReservation() throws Exception {
        mvc.perform(post("/v1/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"orderId":"%s","sku":"%s","quantity":2}
                    """.formatted(orderId, sku)))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.reservationId").isNotEmpty())
            .andExpect(jsonPath("$.status").value("RESERVED"));

        Integer saved = jdbc.queryForObject("""
                select count(*) from reservations
                where order_id = ? and sku = ? and status = 'RESERVED'
                """, Integer.class, orderId, sku);
        assertEquals(1, saved);
    }

    @AfterEach
    void cleanup() {
        jdbc.update("delete from reservations where order_id = ?", orderId);
        jdbc.update("delete from stock where sku = ?", sku);
    }
}
```

What this test proves: Spring MVC → service → repository → real PostgreSQL works and returns the expected response for the fixture state. What it **does not** prove: that the implementation satisfies **all** interactions published by consumers, the network path between both services, or Kafka send/receive behavior. For provider contract verification, run a **real contract verification tool** against the provider API with properly seeded state. `MockMvc` also does not open a server TCP port; to test network deployment, boot a real web server (`RANDOM_PORT` or service container) and call over HTTP.

This illustrative example is tied to an assumed schema; cleanup order, columns, migrations, and fixtures must match the real application. With foreign keys, transactions, or async consumers, simple `@AfterEach` cleanup may fall short; use isolated schemas/databases or proven cleanup routines.

### 5.3. System Integration Test: Keep One Real End-to-End Path

Once both sides pass contract verification and internal integration tests, keep at least one scenario across both real services for high-risk flows:

```text
GIVEN   Inventory DB has 3 units of SKU-42 and no reservation for ORD-42
AND     Order Service and Inventory Service are running with test config
WHEN    Send POST /api/orders with ORD-42, SKU-42, quantity=2
THEN    Order Service creates the order per business rules
AND     Inventory DB/API has exactly one reservation for ORD-42
AND     Inventory DB reflects remaining stock per defined rules
AND     If using async events: Order eventually reaches CONFIRMED status
```

In CI, you can boot both services, both PostgreSQL instances, and Kafka using Testcontainers or a controlled integration environment. Use unique IDs per run; inspect results at the **real provider’s API or DB**. For async steps, bounded polling (e.g., Awaitility) beats `Thread.sleep(...)` because it waits only until convergence. When confirming exactly one reservation, query or count all matching rows; seeing one row does not prove there are no duplicates.

The key is **real connection settings**: right host/port, TLS, credentials, policies, topics, consumer groups, and schema versions. When Inventory is merely stubbed, tests miss DNS, token, network config, and Inventory’s actual persistence behavior.

## 6. Test Matrix and Execution Order in CI

To optimize feedback speed and confidence, layer complementary tests:

| Layer | Reference Trigger | Real Components | Primary Defects Caught |
|---|---|---|---|
| Consumer contract | Consumer PR | Consumer client/adapter; contract-backed mock server | Consumer parse/serialize bugs, missing required interactions |
| Provider contract verification | Provider PR, after contract updates | Provider API/handler with provider states | Provider breaks request/response/event expected by consumer |
| Component integration | Each service’s PR | Spring context, real DB/broker if in scope | Wiring, persistence, SQL, transactions, message handling |
| Compatibility gate | Pre-deploy per service | Contract metadata and versioned verification | Target consumer/provider deployment versions incompatible |
| System integration smoke | Integration/deploy pipeline, or PR if fast enough | Both real services, test infra and networking | Config errors, auth, routing, cross-system interactions |
| Resilience/workflow tests | Scheduled pipeline or dedicated env | Multiple services, failure injection | Timeouts, duplicates, retries, recovery, eventual consistency |

```mermaid
flowchart TD
    A[Consumer PR: client + contract tests] --> B[Publish contract/version]
    C[Provider PR: implementation + component integration] --> D[Provider verifies contracts]
    B --> D
    D --> E{Provider verification passes?}
    E -->|No| F[Fix provider or align contract]
    F --> D
    E -->|Yes| G[Compatibility gate for deployment version]
    G --> H{Version pairs compatible?}
    H -->|No| F
    H -->|Yes| I[Deploy to integration environment]
    I --> J[System integration smoke]
    J --> K{Real flow passes?}
    K -->|No| L[Inspect config, network, DB, broker, logs, and traces]
    K -->|Yes| M[Allow next deployment step]
```

**Note:** A green provider contract check on `main` does not automatically prove every deployed consumer is compatible with the provider version about to ship. Verification evidence must be tied to **exact versions**; track which versions are deployed in each environment rather than checking only against `latest` while ignoring older live consumers. Treat this as a compatibility-based **deployment gate**, yet that gate does not replace system integration smoke tests.

## 7. Versioning and Evolving Without Breaking Consumers

### Usually Compatible Changes, If Permitted by Contract

- **Adding optional fields** to responses/events while preserving every field currently in use.
- **Adding new endpoints** without altering existing ones.
- **Accepting additional input values** while still handling old values and preserving old semantics.

These changes are not automatically safe: strict JSON parsers with `additionalProperties: false`, closed enum mappings, or deserializers configured to reject unknown fields can still fail. Verify with actual contract tests rather than assuming “adding fields is always safe.”

### Potentially Contract-Breaking Changes

- Renaming `reservationId` to `id`, changing `quantity` from number to string, or removing an enum value handled by a consumer.
- Changing `201` to `202` when clients handle synchronous success.
- Making a new field mandatory in an existing request without a backward-compatible step.
- Changing topic, message key, schema, or status semantics still relied upon by older consumers.

For breaking changes, plan **expand → migrate → contract**: first the provider supports both old and new interfaces, then consumers migrate to the new interface, and finally old support is removed only when no dependent version remains. For HTTP, use path versioning or explicit capability/versioning; for events, maintain compatible schema/subject versions per serialization rules. Never bump a version number and assume compatibility is solved.

## 8. Fixtures, Transactions, and Data Isolation Across Teams

### Provider State Is Part of the Test Agreement

A contract may describe *“SKU in stock returns `201`”* and *“SKU out of stock returns `409`.”* To verify, Inventory must provide a mechanism to seed matching data states:

| Provider State | Minimal Fixture | Assertions |
|---|---|---|
| `stock available` | SKU exists, available quantity ≥ 2, no reservation yet for test order ID | `201`, non-empty `reservationId`, `status=RESERVED` |
| `stock exhausted` | SKU available = 0 | `409`, `code=OUT_OF_STOCK` |
| `reservation exists` | Order ID already processed previously | Response matches agreed idempotency policy; no extra reservation created |

Provider state is **test precondition setup**, not a business API for production consumers to call. If tooling uses a provider state endpoint, ensure it exists/is protected strictly within appropriate test environments. Fixtures must be deterministic: unique IDs, fixed clocks when needed, and no reliance on pre-existing staging data.

### Transactions and Messages Do Not Share One Boundary

`@Transactional` on a Spring test can roll back operations inside the Spring TestContext-managed transaction. It **does not automatically roll back** effects executed by another service, requests on separate server threads/transactions, or processed Kafka consumers. For example, provider verification can mutate a real running Inventory DB; if data setup or request handling runs outside the test’s transaction, apply cleanup or isolated databases/schemas.

Testcontainers gives exact PostgreSQL/Kafka versions and rebuildable data. Still, sharing a container during parallel test runs can mix state if tests reuse order IDs, topics, consumer groups, or fixture tables. Isolate by database/schema/test namespace or per-run IDs; clean up data in **both systems** when cross-system tests finish. For async events, ensure the consumer finishes processing before deleting related data.

### Testing Retries and Idempotency

A contract might state that the same `orderId` yields a single reservation, yet **behavioral tests** are needed to prove it. For instance, send the same request twice simulating a network timeout between provider DB commit and consumer response receipt; then check Inventory holds only one reservation per idempotency policy. With at-least-once Kafka delivery, inject the same `eventId` twice and confirm the consumer records it once. Contract schemas do not guarantee idempotency or end-to-end exactly-once semantics.

## 9. Diagnosing Failures When Tests Turn Red

| Symptom | Likely Cause | First Layer to Inspect |
|---|---|---|
| Consumer contract red while provider integration green | Client expects different field/status than provider returns, or stub/contract out of sync | Compare interaction contract, parser, and stub version |
| Provider contract red while API integration green | API handles data properly yet breaks a field/status/header needed by consumer, or missing provider state | Compare contract, response mapping, fixture/state |
| Contracts all green yet system smoke red on HTTP | Wrong URL, DNS, TLS, token, policy, routing config, or deployed version | Request/response logs, trace ID, service discovery, deployed versions |
| HTTP succeeded yet reservation missing | Transaction rollback, written to wrong schema, async processing unfinished | DB integration tests, transaction logs, and provider state |
| Message matches schema yet order not updated | Consumer group/offset, retries, DB error, duplicates, or missing handler | Consumer integration test with real broker, logs, and DLQ |
| Fails only when CI runs in parallel | Colliding IDs/fixtures, shared topic/group/database, cleanup race | Isolate namespaces and check cleanup order |

When reconciling failures across teams, logs should carry the same `correlationId`/`orderId` across HTTP requests and messages; records should show **running versions**, schema/event versions, and transaction outcomes. Capturing such evidence pinpoints whether the bug sits in the **interface**, **internal logic**, or **connection environment**, rather than vaguely blaming “flaky integration tests.”

## 10. Practice Exercise

**Context:** Order Team and Inventory Team deploy independently. Inventory just changed the `POST /v1/reservations` response from:

```json
{"reservationId":"RSV-1","status":"RESERVED"}
```

to:

```json
{"id":"RSV-1","status":"RESERVED","warehouse":"HCM"}
```

Meanwhile, Inventory’s provider integration tests still pass because the DB holds a valid reservation, yet Order reads `reservationId`.

**Tasks:**

1. Identify which test type must turn red **before deployment** and who owns running it.
2. Propose how to evolve the API so older Order versions continue working.
3. Write **one** system integration smoke scenario to verify after the new version deploys.
4. If Inventory adds a Kafka event announcing a successful stock hold, what kind of contract tests are needed and what must be checked beyond schema?

**Suggested answers:**

1. Order’s consumer contract must express its need for `reservationId`. When the provider changes, Inventory’s **provider contract verification** must fail if verifying the right version/interactions. Consumer tests using the old stub will still pass—which is why provider verification is mandatory.
2. Keep `reservationId` on the old response temporarily while adding `id` and `warehouse` under an expansion policy, then migrate consumers and drop the old field only once dependent versions stop using it.
3. Send `POST /api/orders` through real Order, confirm real Inventory stores one reservation for the order ID, and Order handles the result/reaches the expected state. Clarify separately if async messaging must also be checked.
4. Verify the message contract between Inventory (producer) and Order (consumer): topic/event type, schema, required fields/keys/headers. Add integration tests with real Kafka to verify delivery, consumer processing, retries/idempotency, and post-processing state.

## 11. Project Adoption Checklist

- [ ] Every cross-team boundary has clearly identified consumers/providers and contract owners.
- [ ] Contracts reflect actual **interactions and fields used by consumers**, including error cases.
- [ ] Contracts/stubs are versioned with a single source of truth and provider verification against the real implementation.
- [ ] CI checks compatibility against **deployed / about-to-deploy versions**, not solely latest on main.
- [ ] Each service has component integration tests verifying real database/transactions and messaging at appropriate scope.
- [ ] Selected system integration smoke tests traverse real services for critical business flows.
- [ ] Provider states/fixtures are explicit; independent of shared env data and never relying on cross-process rollbacks.
- [ ] Event contracts have schemas/versions; behavioral tests cover retries, duplicates, and eventual consistency where relevant.
- [ ] On failure, correlation IDs, deployed versions, and data states can be traced on both sides.

**Remember:** Contract testing creates **compatibility evidence between what consumers need and what providers supply**; integration testing creates **evidence that real systems execute the required behavior**. Combining both with clear team ownership and CI pipelines catches bugs early while preserving realistic verification at cross-system boundaries.
