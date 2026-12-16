# Distinguishing Contract Test Evidence from Real-Connection Evidence

## 1. Goal: What Does a Green Test Actually Prove?

A consumer sends an HTTP request to the Inventory API. The consumer contract test passes because the WireMock/Pact mock returns the agreed JSON. Provider contract verification also passes because the current Inventory version can return that JSON. Yet when Order Service is deployed to a real environment, the call still fails: DNS fails to resolve, TLS rejects the CA, the token is invalid, a port is blocked, or the client cannot reach the provider. **Compatible contracts do not automatically create working network paths.**

The reverse happens too: an HTTP integration test calls Inventory staging and gets `200 OK`, yet an older consumer still crashes because the provider dropped `reservationId` or changed `expiresAt` units—things that test never checked. **A successful connection does not automatically prove every consumer version remains compatible.**

In the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, we learn integration test design to verify real interactions across **APIs, services, databases, messaging, and external dependencies**. Practical tools include **JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** to build CI-stable suites. This lesson in the **Data and Contracts** chapter focuses on identifying the exact **evidence** each testing approach provides, its limits, and how to combine them into a trustworthy strategy.

After this lesson, you will be able to:

- Distinguish **consumer contract tests**, **provider verification**, **schema compatibility checks**, and **real-connection integration tests**.
- State explicitly what each test can and cannot prove regarding HTTP, Kafka, databases, DNS/TLS, authentication, transactions, and data.
- Design realistic fixtures/matchers so contract tests do not validate overly trivial examples.
- Use JUnit 5, Spring Boot, Testcontainers, and HTTP stubs to build complementary layers of evidence without wasteful duplication.
- Recommend CI quality gates before publishing contracts, deploying providers, or releasing consumers.
- Interpret a green test result without making claims beyond its verified scope.

**Core message:** contract tests prove **a described set of interactions conforms to the checked agreement**; integration tests with real dependencies prove **a specific connection and execution path works under test conditions**. Both are necessary when risks exist at both data boundaries and operational boundaries.

## 2. Running Example: Order, Inventory, PostgreSQL, and Kafka

Suppose an Order system receives `POST /orders` and then:

1. `OrderService` writes a `PENDING` order and `outbox_events` inside the same PostgreSQL transaction.
2. The outbox publisher sends an `order.created` event to Kafka.
3. `ReservationConsumer` handles the event and sends `POST /reservations` to the Inventory HTTP API.
4. Inventory returns a reservation ID or rejection details; the consumer updates the order to `CONFIRMED` or `REJECTED`.
5. The client polls `GET /orders/{id}` for the final status.

```mermaid
flowchart LR
    U["HTTP Client"] --> OA["Order API"]
    OA --> OS["Order Service"]
    OS --> DB[("PostgreSQL")]
    DB --> OP["Outbox Publisher"]
    OP --> K[("Kafka topic order.created")]
    K --> RC["Reservation Consumer"]
    RC --> IC["Inventory HTTP Client"]
    IC --> INV["Inventory Provider"]
    RC --> DB
```

Across this flow lie distinct **contracts** and distinct **connections**:

| Boundary | Contract to Align | Real Connection / Runtime Conditions |
| --- | --- | --- |
| Client ↔ Order API | Method, path, status, JSON fields, errors, auth semantics | HTTP listener, routing, filters, TLS/gateway if present |
| Outbox producer ↔ Kafka consumer | Topic, key, event schema, version, optional/required fields | Bootstrap/advertised listener, topic/ACL, subscription, offset, serialization |
| Order/consumer ↔ PostgreSQL | Tables/columns/constraints, transaction semantics, migrations | Driver, connection URL, credentials, schema, commit/isolation |
| ReservationConsumer ↔ Inventory | Request/response schema, status, timeout/retry expectations | DNS, proxy, TLS, token, socket, rate-limit, provider availability |
| Order client ↔ final status | Meaning of `202`, idempotency, eventual consistency | Running publisher/consumer, committed data, retry/compensation |

No single tool can verify every row in this table by itself. Always answer: **which side of the boundary does the test sit on, which components are real, which are simulated, and which outcomes are observed?**

## 3. Defining Contract Tests: Compatibility of Observed Interfaces

**Contract testing** verifies a specific set of expectations about how two systems exchange data or handle interactions. Two common approaches:

- **Consumer-driven contract (CDC):** the consumer specifies the requests it will send and the response parts it actually depends on; the provider verifies its implementation can satisfy those published expectations.
- **Provider-owned contract/schema testing:** the provider publishes OpenAPI/AsyncAPI/JSON Schema/Avro/Protobuf or other contracts; tests verify both the implementation and consumers conform to the chosen contract.

A contract does not have to be only JSON shape. It can include **method, path, headers, status, mandatory fields, data types, enums, business identifiers, expected errors, and certain semantic rules**. However, a contract stretched across an entire business workflow becomes hard to stabilize; a contract so loose it checks only `status=200` has no value in preventing incompatibilities.

### 3.1. What Does a Consumer Contract Test Do?

A consumer test typically:

1. Declares an interaction (properly typed request, needed response).
2. Uses a mock provider configured by the contract/DSL so the consumer executes a real call against the mock server.
3. Asserts the consumer sends a valid request and **parses/uses the data** per business behavior.
4. Produces a contract artifact (e.g., a pact) or validates against a stored/versioned contract.

It proves **the consumer code interacts cleanly with the declared provider model**; it does not prove the production provider is running.

### 3.2. What Does Provider Verification Do?

Provider verification takes the contract interactions (and matching provider states), invokes the provider implementation via a harness, and checks responses against the contract's matchers/rules. It proves **the provider version executed during verification satisfies the tested interactions**.

It does not automatically prove the deployed provider runs with the exact same binary, secrets, ingress, and network in production. Verification may run in-process, on a random port, or against an authorized endpoint; what **network** is proven depends on the exact topology.

### 3.3. Schema Compatibility Checks Are Another Layer

An event schema registry can confirm Avro/Protobuf/JSON Schema changes satisfy configured compatibility rules. This is **schema-level evidence**; it does not mean:

- The real producer successfully serialized the event.
- The Kafka broker received the message.
- The right consumer version decoded it and handled business logic accurately.
- New/missing fields kept their business meaning.

A syntactically compatible schema can still be semantically wrong—for instance, keeping type `integer` while switching from **cents** to **dollars** without renaming the field.

## 4. Defining "Real Connection": Specify Real at Which Layer

**Real-connection integration tests** use real deployed/implementation components to execute an interaction over actual protocols or dependencies. There are degrees of "real":

| Test Type | Opens Socket to Server? | Real Database/Broker? | Real External Provider? |
| --- | --- | --- | --- |
| JUnit calling `OrderService` directly | Not necessarily | Depends on config | Depends on config |
| `@WebMvcTest` + `MockMvc` | No HTTP server socket | Usually no | Usually no |
| `@SpringBootTest(RANDOM_PORT)` + HTTP client | **Yes** to Order server | Only if configured with real DB/broker | Only if pointed at real provider |
| `@DataJpaTest` + PostgreSQL Testcontainers | Driver connects to real PostgreSQL | **Real PostgreSQL** | No |
| WebClient → WireMock on real port | **Yes** HTTP socket to stub | Optional | **No**: stub is not the provider |
| Kafka producer/consumer → Testcontainers broker | TCP to real Kafka broker | **Real Kafka** | Nothing external if test owns broker |
| Authorized staging E2E | Yes, per staging topology | Possibly yes | Yes, if truly calling staging provider |

An HTTP client opening a real TCP socket to **WireMock** proves HTTP transport, headers, and request serialization over a socket—yet is **not** proof the Inventory provider implemented the contract. Conversely, provider verification using `MockMvc` without a real socket still holds high value for compatibility testing.

### 4.1. "Real" Is Not a Single Boolean Flag

Describe four dimensions:

1. **Implementation:** do handlers, serializers, repositories, and consumers run production code or fakes/mocks?
2. **Transport:** Java method call, mock servlet exchange, or real socket/protocol?
3. **Dependency:** PostgreSQL/Kafka/HTTP stub or real provider, and which version?
4. **Environment:** local JVM/Testcontainers/CI runner/staging/production-like network with what DNS/TLS/auth?

A test can be very real on the transport axis while using fake data; a contract test can run the real provider implementation without crossing an external network. That distinction must appear in test names, suite descriptions, and CI reports.

## 5. Evidence Matrix: One PASS Does Not Cover Everything

| Claim to Prove | Consumer Contract Test | Provider Verification | Schema Compatibility | Real-Connection Integration Test |
| --- | --- | --- | --- | --- |
| Consumer builds right HTTP request per contract | **Yes**, for described interactions | Not directly | No | **Yes**, for executed requests if asserted |
| Provider implementation satisfies interactions | No | **Yes**, for verified provider states/harness | No | Possibly, if calling real provider and asserting deeply |
| JSON/event fields have right types and required/optional rules | Yes, for checked data | Yes, for provider responses | **Yes**, per schema/rules | Yes, for executed payloads |
| Old and new versions are compatible | Can support via contract versions | Can verify via matrix | Yes per compatibility mode | Only if suite runs enough version combinations |
| HTTP/TCP/DNS/TLS/ACL to destination works | **No** with mocks | Only if verification uses target network | No | **Yes**, on tested environment and route |
| Kafka broker, topic, offset, subscriber work | No, if mocking consumer | No | No | **Yes**, when real producer/broker/consumer run and are observed |
| Real PostgreSQL constraints/transactions | No | No if provider state mocks DB | No | **Yes**, with real PostgreSQL and commit/rollback assertions |
| Retries, idempotency, eventual outcomes | Only modeled parts | Only behaviors triggerable in verify | No | Yes, with faults/scenarios and business assertions |
| Production is healthy at deploy time | No | No | No | **Uncertain**: CI/staging differ from production |

**Conditional "Yes":** a test is evidence only for **the cases, versions, assertions, and environment actually executed**. Even a passing E2E test on staging cannot guarantee production will not suffer a DNS outage afterward.

### 5.1. Two Common Fallacies

**Fallacy 1:** "Pact tests all pass, so we don't need integration tests."

Pact verifies request/response compatibility, yet does not verify DNS, TLS, deployed-environment authorization, Kafka listeners, or real transactions.

**Fallacy 2:** "POST on a real port returned 200, so we don't need contract tests."

One request may fail to protect older consumer versions; the test may miss optional/required field checks, error statuses, new enums, pagination, time zones, or schema evolution.

**Better:** use contract tests to verify agreed compatibility; use focused integration tests to prove real paths and semantics when components collaborate.

## 6. Illustrative HTTP Contract: Specificity Increases Value

Suppose `ReservationConsumer` calls Inventory:

```http
POST /reservations HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: reserve-order-42

{"orderId":"order-42","sku":"BOOK-1","quantity":2}
```

Provider responds:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "reservation-73",
  "status": "RESERVED",
  "expiresAt": "2030-04-01T10:15:30Z"
}
```

A useful contract specifies:

| Attribute | Expected Example | Why It Matters |
| --- | --- | --- |
| Method/path | `POST /reservations` | Wrong route prevents consumer from calling right API |
| Headers | `Content-Type`, `Idempotency-Key` | Serialization and duplicate-side-effect protection |
| Request body | `orderId` string, `quantity` positive integer | Provider requires valid data |
| Status | `201` on success | Consumer branches on reservation creation status |
| Response fields | `reservationId`, `status`, `expiresAt` | Consumer cannot confirm without ID |
| Format | `expiresAt` ISO 8601 UTC instant | Avoids parser/time-zone bugs |
| Error responses | 400, 409, 429, 503 per contract | Retries and mappings must match errors |
| Semantics | One operation key never creates two reservations | Needs behavioral tests, not just JSON schema |

Fields the consumer **does not use** need not be over-constrained in CDC; forcing a provider to match every unused field makes contracts brittle. Yet fields the **consumer relies on** must be constrained tightly enough: types, required presence, enum domains, and concrete value examples.

### 6.1. Contracts Should Not Cover Only One "Happy Path"

If consumer code has a `switch(status)` across `RESERVED`, `OUT_OF_STOCK`, and `RETRYABLE_ERROR`, a contract checking only `RESERVED` leaves the other branches unprotected. Prioritize interactions matching **real consumer dependencies**:

- Success: non-empty reservation ID, valid state.
- Insufficient stock: right domain response, no infinite retries.
- Invalid request: 400 with structured error code.
- Throttling/temporary unavailability: 429/503 plus retry metadata if contracted.
- Duplicate idempotency key: identical prior result or 409 under one consistent policy.

Do not turn contracts into SLA/latency tests or full-system failover tests; those properties fit integration/performance/resilience tests better.

## 7. Consumer-Driven Contract: An Intentional Pact Example

Tools like **Pact** let consumers define interactions. The example below is an **illustrative pattern** in Java/JUnit 5; exact methods and annotations vary by Pact JVM version, so align dependencies and real APIs with your project's version when applying.

```java
@ExtendWith(PactConsumerTestExt.class)
class InventoryConsumerContractTest {

    @Pact(consumer = "order-service", provider = "inventory-service")
    V4Pact reservationContract(PactDslWithProvider builder) {
        return builder
            .given("SKU BOOK-1 has two units available")
            .uponReceiving("a reservation request")
            .path("/reservations")
            .method("POST")
            .headers("Content-Type", "application/json")
            .body("""
                {"orderId":"order-42","sku":"BOOK-1","quantity":2}
                """)
            .willRespondWith()
            .status(201)
            .headers("Content-Type", "application/json")
            .body("""
                {
                  "reservationId":"reservation-73",
                  "status":"RESERVED",
                  "expiresAt":"2030-04-01T10:15:30Z"
                }
                """)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reservationContract")
    void parsesReservationFromContractMock(MockServer mockServer) {
        InventoryHttpClient client =
            new InventoryHttpClient(mockServer.getUrl());

        Reservation result =
            client.reserve("order-42", "BOOK-1", 2);

        assertThat(result.reservationId()).isNotBlank();
        assertThat(result.status()).isEqualTo("RESERVED");
    }
}
```

**Technical note:** this DSL illustrates the concept and does not guarantee verbatim compilation across all Pact versions. With Pact V4, use the matching builder APIs and body matchers; `PactDslJsonBody` can replace raw string bodies to enforce **types, formats, and matchers**. In a real project, supply proper types/imports, declare provider states, and verify generated pact artifacts. No JUnit/Gradle execution was run during this authoring pass.

### 7.1. Two Pieces of Evidence When the Consumer Test Passes

If the test above passes, we have evidence that:

1. The consumer HTTP client under test sends requests compatible with **the contract-configured mock server**.
2. The consumer parses and uses the **contract-compliant sample response**.

This test provides zero evidence that:

- The Inventory provider actually implements that interaction.
- DNS `inventory.internal` resolves.
- TLS certificates, OAuth/JWT, or mTLS are valid.
- Rate limits, network timeouts, eventual commits, or Kafka offsets work.

To prove the provider implementation, **provider verification** must run separately against the published contract. To prove connectivity/runtime paths, focused integration tests in an appropriate topology are still needed.

### 7.2. Matchers Too Tight or Too Loose

```text
Too tight:
  reservationId must equal "reservation-73"
  -> valid provider returning another ID fails.

Too loose:
  entire response just needs to be a JSON object
  -> provider drops reservationId and still passes.

Sensible:
  reservationId is a non-empty string;
  status belongs to values handled by consumer;
  expiresAt is a timestamp with agreed format.
```

For dynamic IDs, use type/regex matchers or semantic matchers supported by the framework rather than pinning one test literal. For business-critical fields like `status` or `currency`, a bare `string` type matcher may not be enough.

## 8. Provider Verification: Proving the Provider Satisfies the Contract

Consumers and providers are typically built by different teams releasing asynchronously. Provider verification fetches **relevant consumer contracts** and executes them against the provider implementation under controlled state.

```mermaid
flowchart TD
    C["Order Consumer Test"] --> P["Pact artifact"]
    P --> B["Contract broker / artifact store"]
    B --> V["Inventory Provider Verification"]
    V --> R{"Provider satisfies interactions?"}
    R -->|Yes| G["Version-scoped compatibility evidence"]
    R -->|No| F["Block breaking change or negotiate contract"]
```

A solid verification step must:

- Identify the exact **contract version and consumer version** being verified.
- Execute real provider code for the relevant endpoints.
- Set up explicit **provider states** (e.g., SKU in stock vs. out of stock).
- Verify response statuses, headers, and body matchers—not just `200 OK`.
- Clean up provider-state fixtures and ensure tests are order-independent.
- Publish verification results tagged with the provider version/build identifier to inform deployment decisions.

### 8.1. Provider State Does Not Mean Writing Directly to the Production DB

For example, provider state `"SKU BOOK-1 has two units available"` can be prepared via test fixtures or a state-change endpoint **present only in controlled test environments**. Never ship a "seed fake stock" endpoint to production merely to run contract tests.

If provider verification mocks repositories internally, it proves HTTP mapping/serialization without proving real persistence. When protecting provider semantics tied to DB constraints, run provider verification against a real test database or add focused DB integration tests.

### 8.2. Verification Against a Real Server Is Still Not Production E2E

The provider may boot on a random port while the verifier sends HTTP over a socket. That yields **both contract evidence and loopback HTTP evidence against the provider test instance**. Yet it still does not prove production DNS/TLS/auth/ingress or the availability of every downstream dependency. Describe environments accurately rather than classifying everything solely by the Pact tool.

### 8.3. Never Equate "Provider Tests Green" with "All Consumers Safe"

A provider might verify only published contracts, miss an unpublished consumer contract, or miss an uncataloged legacy consumer still running. Scope verification to currently deployed consumer versions and candidate versions; verifying one interaction does not represent the entire client ecosystem.

## 9. OpenAPI and Spring Cloud Contract: Same Problem, Different Evidence Collection

Not every project uses Pact. HTTP contracts can be expressed with **OpenAPI**, **Spring Cloud Contract**, or a custom DSL/schema, provided the team has a process verifying both **implementation** and **consumer compatibility**.

### 9.1. OpenAPI Is a Descriptive Document, Not Verification Proof

An OpenAPI document describes methods/paths, request/response schemas, status codes, and security schemes. Simply storing an OpenAPI file in a repository **does not prove** the runtime matches that description.

A verification strategy includes:

1. **Lint/validate spec:** catch structural errors in OpenAPI.
2. **Check compatibility/diff:** evaluate breaking changes against the prior version under an agreed rule set.
3. **Implementation conformance tests:** send requests to the provider implementation and compare responses against schema/status.
4. **Consumer tests:** run consumer code against a mock provider generated or configured from the spec.
5. **Integration/network tests:** call a real server over HTTP with required dependencies.

Each layer supplies different evidence. A tool that "generates clients from OpenAPI" reduces compile-time mismatches yet **does not automatically prove** TLS, deployment, database transactions, or semantic correctness.

### 9.2. Where Does Spring Cloud Contract Fit?

**Spring Cloud Contract** can describe an HTTP interaction in a DSL, generating provider tests and consumer stubs depending on the active version's capabilities. Conceptual sample contract:

```groovy
Contract.make {
    description "Reserve stock successfully"
    request {
        method POST()
        url "/reservations"
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: "order-42",
            sku: "BOOK-1",
            quantity: 2
        )
    }
    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "reservation-73",
            status: "RESERVED"
        )
    }
}
```

This DSL is **illustrative**, not a complete build configuration. Functions/matchers, packages, and Gradle/Maven plugins change across Spring Cloud Contract versions. Pick DSL and plugins compatible with your project's Spring Boot/Spring Cloud versions.

If generated provider tests run with `MockMvc`, they prove controller/provider behavior for that interaction **without opening a TCP port**. If generated stubs replace the real provider for consumers, they prove consumer behavior against **the stub**. Tests with real sockets/DB/Kafka still must be designed separately.

### 9.3. Avoid Contract Tests That Verify Only Hand-Built Stubs

Anti-pattern:

```text
Order consumer test:
  manually writes WireMock response {"status":"RESERVED"}
  asserts consumer returns RESERVED

Inventory provider test:
  manually writes a different sample response
  asserts isolated code returns RESERVED
```

Both tests can pass yet **share no contract artifact** and never test the same interaction/version; that is not a complete consumer-driven contract loop. To get compatibility evidence, link consumer expectations with provider verification or conformance checks against a shared specification.

## 10. Kafka Event Contracts: Valid Schema Is Insufficient for Message Delivery

Kafka transports records; an event like `order.created` also carries contracts for **topic, key, payload, headers, partitioning, and meaning**.

Example:

```json
{
  "eventId": "evt-8d2a",
  "eventType": "order.created",
  "eventVersion": 2,
  "orderId": "order-42",
  "externalOrderId": "customer-order-42",
  "sku": "BOOK-1",
  "quantity": 2,
  "createdAt": "2030-04-01T10:00:00Z"
}
```

A consumer contract may require:

- `eventId` is a non-empty ID, stable on redelivery.
- `orderId` and `externalOrderId` have defined meanings and types.
- `quantity` is a positive integer.
- `eventType` is `order.created`; `eventVersion` follows upgrade rules.
- `createdAt` uses timestamps with explicit time zone/UTC.
- Message key uses `orderId` when per-aggregate ordering is needed.
- Consumer handles extra fields/unknown enums per agreed compatibility strategy.

A JSON schema can verify required fields and types, yet **has no idea** whether the outbox publisher sent to the right topic or which consumer group committed offsets.

### 10.1. What Are Backward, Forward, and Full Compatibility?

Common terms:

| Rule Name | General Meaning | What to Check |
| --- | --- | --- |
| Backward compatibility | New consumer/schema reads old data | Defaults/optional fields, enums, type changes |
| Forward compatibility | Old consumer/schema reads new data per format rules | Unknown fields, defaults, reader/writer schemas |
| Full compatibility | Satisfies both directions per policy | Both old→new and new→old |
| Transitive compatibility | Checked against multiple historical versions, not just latest | Consumers still running older versions |

Exact definitions also depend on serializer, schema registry, and versioning modes. For example, Avro uses **writer schemas** and **reader schemas** with distinct default/evolution rules; Protobuf and JSON Schema have different rules. Never use an arbitrary JSON example to deduce Avro compatibility results.

### 10.2. Safe and Breaking Evolution Examples

Version v1:

```json
{"orderId":"order-42","sku":"BOOK-1","quantity":2}
```

Version v2 adds `customerTier`:

```json
{
  "orderId":"order-42",
  "sku":"BOOK-1",
  "quantity":2,
  "customerTier":"STANDARD"
}
```

If old consumers ignore unknown JSON properties, v2 **can** avoid breaking old consumers; yet if the consumer mapper enables `FAIL_ON_UNKNOWN_PROPERTIES` or verifies strict JSON signatures, this must be tested. If `customerTier` is required without a default in a schema format demanding defaults on evolution, compatibility checks may reject it.

Changing `quantity` from integer to string `"2"`, or changing `quantity`'s meaning from item count to **cartons**, can be breaking even when serializers accept coercion. Schema-only checking never proves **semantic accuracy**.

### 10.3. Three Non-Substitutable Event Test Layers

1. **Schema compatibility:** registry or schema tools approve the event change.
2. **Producer/consumer serialization contract:** serialize real event and deserialize into the corresponding consumer DTO/version; check field semantics.
3. **Kafka integration:** producer sends to a Kafka Testcontainer; real consumer subscribes/deserializes/processes and persists the right DB state.

If layer 1 passes while layer 3 fails, the culprit may be bootstrap/ACL/topic/offset, serializer config, or consumer readiness—not necessarily the schema. If layer 3 passes with **one** new event, it does not prove all legacy event versions still read cleanly.

## 11. Running a Version Matrix: Contracts Are Relationships, Not Isolated Versions

In microservices, Order consumer v1 may coexist with v2 while Inventory provider rolls out between v3 and v4. A contract holds deployment value only when verifying the **version pairs that can actually meet**.

| Live Consumer | Candidate Provider to Deploy | Contract That Must Be Checked |
| --- | --- | --- |
| Order v1 running | New Inventory v4 | Interactions of Order v1 with Inventory v4 |
| Order v2 about to run | Running Inventory v3 | Interactions of Order v2 with Inventory v3 |
| Order v2 about to run | Releasing Inventory v4 | Interactions of Order v2 with Inventory v4 |
| Order v1 fully retired | Inventory v5 | Contract v1 may retire per policy, never assumed from one green build |

Verifying only `latest consumer against latest provider` can miss un-upgraded consumers in production.

### 11.1. Publishing Contracts and Verification Results

In ecosystems with a **Pact Broker** or equivalent:

- Consumer CI publishes contract artifacts tagged with consumer version/branch.
- Provider CI fetches interactions for relevant consumers, runs verification, and publishes results tagged with provider version.
- Deployment gates (such as *can-i-deploy* where supported) evaluate compatibility **by recorded environment/versions**.
- Post-deploy, record each app's actual deployed version so the matrix does not rely on guesswork.

Never let a broker retain only a single `latest.json` contract overwritten in place: losing history impairs old/new compatibility checks. Conversely, do not force providers to support decommissioned consumers forever: apply retirement policies grounded in real deployments.

### 11.2. A Contract Gate Is Not a Network-Health Gate

A deployment gate can report "compatible" because the provider version passed every relevant contract, yet **never checks** ingress load balancers, DNS propagation, service credentials, or firewalls at deploy time. Supplement with post-deploy connectivity smoke/integration checks or operational health monitoring.

## 12. Real Connections Over HTTP: From Mock Interactions to Network Boundaries

To prove the Order API works over an HTTP listener, boot a Spring Boot test server on a random port. JUnit 5/Spring example:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("integration")
class CreateOrderHttpIT {

    @LocalServerPort
    int serverPort;

    @Autowired
    TestRestTemplate http;

    @Test
    void givenValidOrder_whenPostingOverHttp_thenReturnsAccepted() {
        String externalId = "it-" + UUID.randomUUID();
        CreateOrderRequest request =
            new CreateOrderRequest(externalId, "BOOK-1", 2);

        ResponseEntity<CreateOrderResponse> response =
            http.postForEntity(
                "/orders",
                request,
                CreateOrderResponse.class
            );

        assertThat(serverPort).isGreaterThan(0);
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.ACCEPTED);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().orderId()).isNotNull();
    }
}
```

This is an illustrative skeleton. If the app requires PostgreSQL, Kafka, or an Inventory client on Spring context startup, configure those dependencies **according to scope**. `TestRestTemplate` is supported by Spring Boot tests under random ports, yet HTTP calls are safe only when test profiles never point at production/staging accidentally.

**Evidence on PASS:** client sends HTTP to Order's embedded server, server parses request, runs through the loaded stack, and returns 202 with matching body.

**Not proven unless asserted:** order/outbox committed, Kafka consumer processed, real Inventory provider received requests, all consumer versions remain compatible, production TLS/ingress works.

### 12.1. TestRestTemplate Is Real; MockMvc Opens No TCP

`MockMvc` uses mock servlet requests/responses, great for MVC contracts and exception mappings. `TestRestTemplate` with `RANDOM_PORT` traverses real HTTP sockets into the embedded server and active servlet filters.

This matters when verifying **HTTP transport, port binding, thread/transaction boundaries, and security filters**. Still, if a contract merely requires `quantity=0` to return 400, `@WebMvcTest` gives faster feedback and tighter fault isolation. Both levels are valuable; not every case requires booting the full context.

### 12.2. `localhost` Does Not Represent Every Topology

If JUnit and the embedded server share a machine/JVM, `http://localhost:<@LocalServerPort>` makes sense. If the Order app runs inside another container, `localhost` inside that container refers to itself; use Docker network aliases or mapped host ports matching the client's location.

Loopback tests in CI **cannot prove** production's external DNS/TLS works. To test real mTLS/certificates, run HTTPS servers/clients with valid test CAs and hostnames; never disable certificate verification to force a test green.

## 13. PostgreSQL: Schema Contracts and Real Transactions Are Two Distinct Proofs

A migration/schema check verifies table structure: `orders.external_order_id` `NOT NULL`, unique indexes, and foreign keys to outbox. Yet reading migration scripts or Hibernate entity annotations **does not prove** PostgreSQL enforces those constraints properly.

Testcontainers example:

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderDatabaseContractIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dataSource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired OrderRepository orders;

    @Test
    void givenSameExternalId_whenInsertingTwice_thenUniqueConstraintFails() {
        String key = "it-" + UUID.randomUUID();

        orders.saveAndFlush(OrderFixtures.pendingOrder(key));

        assertThatThrownBy(() ->
            orders.saveAndFlush(OrderFixtures.pendingOrder(key))
        ).isInstanceOf(DataIntegrityViolationException.class);
    }
}
```

This example requires matching entities/repositories/fixtures/migrations/imports. Spring Data JPA exception translation wraps driver/ORM exceptions; to verify the **exact constraint**, assert SQL state, constraint name, or controlled root cause per dialect rather than overly broad exception types.

### 13.1. Watch `@DataJpaTest` Transactions

`@DataJpaTest` normally executes tests inside a transaction that rolls back by default. `saveAndFlush` forces SQL execution and tests constraints, **yet does not prove commits**. For API tests over HTTP server threads, server transactions sit outside JUnit-thread rollbacks; verify committed state and clean up data separately.

### 13.2. Outbox Atomicity Is Behavior, Not Just Schema

An event contract says `order.created` has `orderId`; the outbox schema defines `outbox_events`. Neither **proves**:

- Order and outbox commit inside the same transaction.
- When outbox insertion fails, the order insert rolls back.
- The publisher never emits events for uncommitted transactions.
- Publisher retries do not produce duplicate business effects.

To prove this, write a service/transaction integration test against real PostgreSQL: deliberately induce an outbox failure, wait for the transaction to finish, and query from an independent connection. Full-flow tests add a real Kafka broker to confirm events publish and consumers process accurately.

## 14. Kafka: A Green Event Contract Does Not Prove Producer/Consumer Connectivity

A contract test can parse JSON/Avro events and assert required fields. Yet verifying Kafka **really sends/receives** requires a real broker and clients.

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant P as Real Producer
    participant K as Kafka Testcontainer
    participant C as Real Consumer
    participant D as PostgreSQL
    T->>P: Send event with unique eventId
    P->>K: Produce(topic,key,payload)
    K->>C: Consumer poll/receive
    C->>D: Process and commit side effect
    T->>D: Query committed business state
    D-->>T: State matches expected contract
```

Example routing Kafka Testcontainers in Spring Boot:

```java
@Testcontainers
@SpringBootTest
class OrderMessagingIT {

    @Container
    static final KafkaContainer KAFKA =
        new KafkaContainer(
            DockerImageName.parse("confluentinc/cp-kafka:7.8.0")
        );

    @DynamicPropertySource
    static void kafkaSettings(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.kafka.bootstrap-servers",
            KAFKA::getBootstrapServers
        );
    }
}
```

Kafka container APIs/modules vary by Testcontainers version; some versions use `ConfluentKafkaContainer`. This is an illustrative skeleton; supply matching dependencies, topics, producer/consumer configs, and database/migrations if the consumer writes to a DB.

### 14.1. What Must Be Asserted?

A real test can verify sequentially:

1. Broker is ready, topic exists, and consumer is subscribed/assigned.
2. Producer emits event with explicit `eventId`, `orderId`, key, and schema version.
3. Real consumer deserializes payload and runs business logic.
4. PostgreSQL holds **committed** state matching that event.
5. Reposting the same event keeps side effects idempotent.
6. Test does not depend on messages/offsets from prior runs.

Asserting only `KafkaTemplate.send(...)` completion does not prove consumers receive/process. Asserting only JSON deserialization does not prove producers send to the right topic or broker advertised listeners work.

### 14.2. Connection/Runtime Bugs, Not Schema Bugs

- Bootstrap address pointing to `localhost` in the wrong namespace when clients run inside another container.
- Broker returning an unreachable advertised listener hostname.
- Missing topic, or ACLs blocking publish/subscribe.
- Consumer group sitting at an old offset or awaiting assignment.
- Serializers/configs configured differently from test contracts.
- Consumer retries/DLQs delaying or duplicating event processing.
- Broker/container not ready when a test publishes too early.

Green schema-registry compatibility **does not fix** those issues. Use Testcontainers/shared networks, dynamic properties, readiness checks, and dedicated test IDs rather than cranking up timeouts indefinitely.

## 15. Outbound HTTP: WireMock Has Real Sockets, Yet Is Not Production Inventory

When Order uses `WebClient`/`RestClient` to call Inventory, start **WireMock on a real port** and inject the dynamic base URL. Testcontainers skeleton example:

```java
@Container
static final GenericContainer<?> INVENTORY =
    new GenericContainer<>(
        DockerImageName.parse("wiremock/wiremock:3.10.0")
    )
        .withExposedPorts(8080)
        .waitingFor(
            Wait.forHttp("/__admin/mappings")
                .forPort(8080)
                .forStatusCode(200)
        );

@DynamicPropertySource
static void inventoryUrl(DynamicPropertyRegistry registry) {
    registry.add(
        "inventory.base-url",
        () -> "http://" + INVENTORY.getHost()
            + ":" + INVENTORY.getMappedPort(8080)
    );
}
```

This skeleton belongs in a test class with `@Testcontainers` and `@SpringBootTest` or matching context; it assumes the app binds `inventory.base-url`. If `@DynamicPropertySource` in the same class also registers PostgreSQL/Kafka, consolidate dynamic properties cleanly to avoid duplicate keys or clutter.

**Evidence when the Order HTTP client calls WireMock successfully:** client constructs right path/headers/body, socket/HTTP client works over the test route, and error mapping/timeouts/retries are verified against controlled responses. **No evidence real Inventory implements that contract**, unless stubs derive from verified contracts or real integration tests hit the provider.

### 15.1. Contract Stubs vs. Ad-Hoc Stubs

| Trait | Stub Generated from Verified Contract | Hand-Written Stub in Test |
| --- | --- | --- |
| Tied to provider expectations | Yes, when publish/verify flow is complete | Not automatically |
| Controlled success/error responses | Yes | Yes |
| Proves provider implements interaction | **Only indirectly** if provider verification for exact version PASSES | No |
| Exercises production DNS/TLS/proxy faults | Not automatically | Not automatically |
| Ease of scenario customization | Depends on tooling | Usually easy |
| Risk of wrong contract assumptions | Reduced if verification is thorough | High if teams invent sample responses separately |

A WireMock stub over real HTTP **is not equivalent** to the real provider: byte-level HTTP transport may work while the provider's service logic, auth, persistence, and deploy topology remain untested.

### 15.2. Bringing Into CI

For an Order integration suite:

- Use versioned contract/stub artifacts when guaranteeing compatibility.
- Use dedicated WireMock responses to simulate 429, 503, malformed JSON, read delays, and duplicate responses to test resilience.
- Hit a real Inventory provider **only when** an interoperability check is needed and an authorized test environment exists.
- Never embed developer credentials or secret staging URLs as default fixtures.

## 16. Network Errors, Security, and Timeouts Cannot Be "Read" from Contracts

Contracts can require `Authorization: Bearer ...` or `Idempotency-Key` headers, yet local-mock contract tests do not prove the identity provider issued valid tokens or the gateway accepted them. Operational faults demand tailored tests:

| Risk | What Contract Tests Prove | What Runtime Tests Must Do |
| --- | --- | --- |
| Wrong DNS hostname | Nothing | Call endpoint per topology, observe name resolution |
| TCP connection refused | Nothing | Connect to stopped server/unlistening port, assert transport error |
| TLS CA/SAN mismatch | Nothing | Run HTTPS tests with real test CA/hostname/certs, verification enabled |
| Invalid OAuth/JWT token | Can verify header/sample status requirements | Send real test tokens through security filters/provider tests |
| Missing mTLS client cert | Nothing | Test TLS handshakes and client identity with valid/invalid test certs |
| Provider returns HTTP 503 | Can specify error response contract | Running HTTP stub/provider returns 503; client handles cleanly |
| Proxy timeout/connection reset | Nothing | Fault injection at proxy/network layer or controlled server |
| Kafka ACL/topic/group | Not via event schema | Real broker, real test credentials/topic/group |
| PostgreSQL lock/transaction isolation | Not via HTTP schema | Real database, transaction conflict/commit assertions |
| Gateway route differs from localhost | Nothing | Smoke/integration tests on authorized environment routes |

### 16.1. An HTTP 503 Is Not Connection Refused

When WireMock **is running** and returns 503, that is a **valid HTTP response**. When an app cannot connect, the client receives exceptions like `WebClientRequestException` or HTTP library connect errors with no HTTP status 503 to parse.

Tests must state which layer a fault targets: DNS, TCP, TLS, HTTP response, serialization, database transaction, or business invariant. Switching a mock response to 503 and claiming "network outage tested" overstates the evidence.

### 16.2. Timeouts: What Are You Measuring?

Three distinct deadlines are often conflated:

1. **HTTP connect/read timeout:** client fails to connect or receive bytes in time.
2. **Application retry/deadline:** attempt counts, backoff, and fallback policy.
3. **Business workflow deadline:** an order fails to complete within the SLA/eventual-consistency window.

Contracts can describe HTTP errors and retry headers, yet verifying retry counts and zero duplicate side effects requires **integration/fault-injection tests**. Do not force contract tests to wait minutes to mimic networks, nor use virtual time to claim Docker sockets/TLS were tested.

## 17. Designing Evidence by Risk, Not Test Counts

An effective strategy is neither "add more contract tests" nor "run one giant E2E", but **placing checks closest to the failure source**. Map risks explicitly:

| Concrete Risk | Effective Test to Catch It | Supplementary Evidence If Needed |
| --- | --- | --- |
| Provider drops field consumer uses | Consumer contract + provider verification | Versioned consumer deserialization tests |
| New enum crashes old consumers | Serialization/CDC across consumer versions | Event replay over real Kafka |
| OpenAPI diverges from implementation | Provider conformance/contract verification | HTTP integration tests on key routes |
| Auth header not sent | Consumer contract asserting header | HTTP integration with security filters/test tokens |
| Misconfigured deploy DNS/TLS/ACL | Topology-matching network smoke/integration | Post-deploy monitoring/health checks |
| Kafka producer sends to wrong topic | Kafka integration test | Contract/schema tests preserving payload semantics |
| Missing PostgreSQL unique index | Migration/database integration | API test checking real conflicts |
| Order and outbox non-atomic | Service/transaction integration with PostgreSQL | Full-flow test verifying event delivery |
| Inventory timeout causes double reservation | HTTP fault-injection + idempotency test | CDC for `Idempotency-Key`/result semantics |
| Consumer group misses events | Kafka integration + readiness/offset test | Event contracts alone insufficient |
| Bug occurs only between two prod versions | Version-matrix contract verification | Staging compatibility probe if permitted |

Failures should be caught **as close to the broken boundary as possible** for fast diagnosis. Contract tests run fast and pinpoint mismatches cleanly. Focused integration tests show protocols/dependencies operate. A handful of full-flow tests supply final proof that layers collaborate.

### 17.1. Evidence Strengthens with Real Components, at Higher Cost

```mermaid
flowchart TD
    A["Static schema / API diff"] --> B["Consumer + provider contract verification"]
    B --> C["Adapter integration: real HTTP client -> stub socket"]
    C --> D["Database/Kafka focused integration"]
    D --> E["Full-flow: API -> DB -> Kafka -> HTTP -> DB"]
    E --> F["Deployment smoke / runtime observability"]
```

This diagram shows **complementary evidence layers**, not a rule that "higher layers automatically dominate in every respect". A single-request full-flow test can be far worse than a provider contract suite at catching breaking changes across dozens of consumer versions. Conversely, a contract suite cannot catch misconfigured deployment network policies. Each layer proves a different dimension.

### 17.2. Traits of a Balanced Suite

- Many narrow, fast tests for contract/schema/boundary semantics.
- Provider verification covering versions currently deployed or pending release.
- Focused integration tests with real PostgreSQL/Kafka/HTTP clients at sensitive boundaries.
- A few end-to-end full-flow tests for core business journeys and critical failures.
- Post-deploy smoke/health/observability watching for environment drift, never treating one local CI pipeline as permanent production proof.

**Never use total passing test counts as the sole metric.** One test asserting a JSON type and one test asserting committed data cannot simply be summed as "two equal points of coverage".

## 18. One Feature: How Do Three Different Tests Complement It?

Take the requirement:

> When Inventory receives `POST /reservations` with `Idempotency-Key`, it returns a non-empty `reservationId`; Order must save the result, and retried requests must not create two reservations for the same operation.

### 18.1. Contract Test: Agreed Data and Status

Consumer contract specifies:

- Request method/path/body/header `Idempotency-Key`.
- Success response status and non-empty string `reservationId`.
- Error branches 409/429/503 formatted as the consumer handles them.
- Provider verification with matching states proves the implementation satisfies each interaction.

**PASS proves:** the API interaction conforms to defined expectations and was verified against the matching provider version.

**Does not prove:** two HTTP attempts actually create only one reservation in the provider's DB, or production DNS/TLS works.

### 18.2. HTTP Client Integration Test: Requests Over Sockets and Retries

Start WireMock/MockWebServer on a real port, inject `inventory.base-url`, and let the real adapter send requests:

```java
@Test
void givenInventory503ThenSuccess_whenRetrying_thenReusesOperationKey() {
    String operationKey = "reserve-" + UUID.randomUUID();
    inventoryStubReturns503ThenCreated(operationKey);

    Reservation reservation =
        inventoryClient.reserve(operationKey, "BOOK-1", 2);

    assertThat(reservation.reservationId()).isNotBlank();
    verifyInventoryRequestsShareIdempotencyKey(operationKey);
}
```

This is an **illustrative domain skeleton**: both helpers must configure WireMock scenarios/request journals, the client must use its real retry policy, and return types must be handled properly (e.g., subscribing to a `Mono` with `StepVerifier` or timeout-bounded `block` in test threads). Do not consider the snippet complete without checking attempt counts, backoff policies, and duplicate effects.

**PASS proves:** the real HTTP adapter traverses a socket to the stub, preserves the idempotency key across attempts, and handles 503→201 per policy.

**Does not prove:** the real provider implements idempotency. The stub only echoes responses you programmed.

### 18.3. Provider/Database or Staging Test: One Business Effect

To prove Inventory actually creates no duplicate reservations for the same operation:

1. Send two HTTP requests sharing `Idempotency-Key` to the **real provider implementation** in a controlled test environment.
2. Read committed database state or an observable ledger/API **owned by the provider**.
3. Assert exactly one business reservation exists and responses obey a consistent policy.
4. Clean up fixtures within scope or discard the disposable provider DB.

**PASS proves:** the provider implementation and persistence work for that idempotency scenario. If run against a local provider + Testcontainers DB, it still does not prove production tokens/routes. If run on authorized staging networks, it adds evidence about the **staging connection path**, not all of production.

### 18.4. Full-Flow: Final Outcome After Events and Retries

Place Order API, PostgreSQL, outbox publisher, Kafka, consumer, and Inventory stub/provider into one scenario. Create an order, trigger redelivery or 503→success, wait for `CONFIRMED` via HTTP GET/committed DB query, and assert a single business effect. The added evidence is **that layers collaborated along the executed flow**. Never try to replace dozens of contract branches with full-flow tests.

## 19. Fixtures and Test Data Determine Evidence Value

A contract or integration test can produce a false green when fixtures are trivial, carry hidden state, or exercise overly easy requests.

### 19.1. Provider States Must Reflect Real Business Conditions

Example:

| Provider State | Request | Expectation |
| --- | --- | --- |
| SKU has sufficient stock | Reserve quantity=2 | `201 RESERVED` with valid ID |
| SKU out of stock | Reserve quantity=2 | Clear domain error/status, no wrong booking |
| Operation key already processed | Resend same key/payload | Identical result or conflict per policy |
| Rate limit reached | Reserve more | 429 and retry metadata if defined in contract |
| Service dependency down | Reserve | 503/structured error code per policy |

Provider verification tests must set up these states **deterministically**. Relying on random stock, shared staging data, or other test execution order breeds flakiness. When real transactions are needed, state setup must commit before the provider request runs; if setup sits inside a JUnit test transaction while the provider executes on another thread/connection, the provider will miss uncommitted fixtures.

### 19.2. Isolate Database, Broker, and Stub State Together

| State Source | Risk | Mitigation |
| --- | --- | --- |
| PostgreSQL rows/migrations | Duplicate IDs, schema migrated from prior run | Dedicated DB/schema, or unique keys/controlled cleanup |
| Kafka topics/groups | Old messages/offsets cause spurious passes or failures | Suite-scoped groups/topics/event IDs; readiness checks |
| WireMock scenarios | 503→200 test starts in `recovered` state | Reset scenarios/request journals; separate servers if parallel |
| HTTP client caches/connection pools | Uses stale base URL or dead connections | Align client/context lifecycles |
| Retry schedulers/outbox workers | Tasks continue running after teardown | Wait for quiescence or isolate workers/jobs |
| Spring context cache | DataSource holds mapped port of stopped container | Keep container alive with context, or isolate context |
| Provider-state fixtures | State from consumer contract A affects B | Per-interaction setup/teardown; avoid global state |

Resetting a contract mock server per interaction is usually easier to control than provider verification against a real database. When combining both, track **which resource belongs to which test**.

### 19.3. Give Every Test Its Own Correlation ID

```java
String externalId = "it-order-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
String idempotencyKey = "reserve:" + externalId;
```

Reuse the same operation key **across retries of a single operation**, yet use distinct keys **across tests**. Log HTTP requests, Kafka events, DB rows, and provider responses by correlation ID to diagnose failures. Never put real customer data or secrets into fixtures/CI logs.

### 19.4. Never Assume `@Transactional` Rolls Back Every Side Effect

`@DataJpaTest` normally rolls back test transactions; an HTTP request through `@SpringBootTest(RANDOM_PORT)` executes on a server thread and commits independently. Kafka listeners and HTTP providers have their own transactions too. A JUnit test method's rollback never undoes data committed on those threads/servers.

In full-flow tests, use unique IDs, wait for workflow completion, inspect **committed state**, and clean up scoped resources or destroy disposable environments.

## 20. CI Pipeline: Pairing Compatibility Gates with Connectivity Gates

A transparent pipeline separates **when breaking changes are caught** from **when runtime wiring is tested**:

```mermaid
flowchart TD
    A["Consumer/provider/event schema change"] --> B["Compile + unit + schema diff"]
    B --> C["Consumer contract tests / publish artifacts"]
    C --> D["Provider verification across relevant versions"]
    D --> E{"Compatibility gate PASS?"}
    E -->|No| X["Block release or negotiate contract"]
    E -->|Yes| F["Focused integration: DB/Kafka/HTTP socket"]
    F --> G{"Runtime gate PASS?"}
    G -->|No| Y["Fix wiring, transactions, network, lifecycle"]
    G -->|Yes| H["Full-flow critical scenarios"]
    H --> I["Controlled deploy + smoke/monitoring"]
```

This diagram illustrates **gate groupings**, without requiring every project to run them strictly sequentially. Independent jobs can execute in parallel and feed into a single release gate.

### 20.1. Each Gate Produces Distinct Artifacts and Evidence

| Gate | Input | PASS Should Produce | FAIL Should Point To |
| --- | --- | --- | --- |
| Schema lint/diff | OpenAPI/AsyncAPI/Avro/Protobuf versions | Compatibility rule/version report | Breaking field/type/version |
| Consumer contract | Consumer code + mock/DSL | Contract artifact + test report | Request/parser mismatch |
| Provider verification | Provider build + consumer contracts + provider states | Version-tagged verification result | Provider failed interaction |
| Focused HTTP IT | Spring context + HTTP stub/provider test | HTTP request/response traces, status, errors | URL, auth, headers, protocol, timeouts |
| DB integration | PostgreSQL container + migrations | SQL/transaction/constraint report | Schema, locks, commit/rollback |
| Kafka integration | Broker + producer/consumer + fixtures | Event traces, committed business state | Topic, offset, serializer, listener |
| Full-flow | API + DB + broker + HTTP stub | End-state by correlation ID | Orchestration, retries, idempotency |
| Post-deploy smoke | Deployed version + allowed endpoints | Reachability/business-smoke result | Routes, DNS, TLS, auth, availability |

Never substitute a contract verification report for smoke results, nor use "staging returned 200" in place of compatibility reports across running consumer versions.

### 20.2. Questions to Answer Before Opening a Release

- Which consumer versions are deployed and about to deploy? Did the provider build verify all relevant contracts?
- Which event schema versions still exist in Kafka or replay storage?
- Did any run test PostgreSQL migrations/constraints on a clean DB?
- Did tests exercise real HTTP sockets to service/test providers and real brokers?
- Were HTTP auth, DNS, TLS, proxies, or ACLs checked at the right layers when in scope?
- Do full-flow tests assert **committed state** and idempotency instead of only status 202?
- Do failure logs preserve enough trace to tell contract mismatches apart from network/fixture failures?

### 20.3. Optimizing Speed Must Not Change Test Meaning

Contract tests are fast, so run them broadly across interactions/consumer versions. Focused Testcontainers integration tests are heavier; group by dependency and reuse containers **within the test JVM** where data isolation allows. Run fewer full-flow tests covering core journeys. Never enable reusable containers across CI runs by default if they retain stale database/topic state.

If you save 20 seconds by replacing real Kafka with a mock, **update the test's name and evidence scope**, rather than quietly claiming it still tests broker delivery.

## 21. Diagnosing Failures from Contract vs. Integration Result Pairs

| Contract Test | Runtime Integration | How to Interpret |
| --- | --- | --- |
| PASS | PASS | Checked interactions and tested route work; does not guarantee all versions/environments |
| PASS | FAIL | Modeled contract aligns, yet runtime wiring, security, networking, schema/transactions, or fixtures may be broken |
| FAIL | PASS | Exercised runtime sample worked, yet compatibility with another consumer/version/branch may be broken |
| FAIL | FAIL | Either both contract mismatch and runtime failure exist, or one shared root cause; inspect per-layer logs |
| Not run | PASS | Evidence only for executed runtime scenarios; lacks compatibility assurance |
| PASS | Not run | Contract evidence for verified versions; lacks real-connection evidence |

### Scenario A: Pact Green, Yet Inventory URL Throws UnknownHostException

Contract mocks bind to a local address, bypassing `inventory.internal`. At runtime, that DNS hostname fails to resolve from Order's namespace. Inspect the effective base URL, DNS/search domains, container-vs.-host placement, and network policies. **Never edit a Pact matcher** to fix DNS.

### Scenario B: Staging HTTP Returns 200, Yet Consumer v1 Fails Deserialization

An integration smoke hits an endpoint and asserts only `200`, skipping v1 body fields. The provider dropped `reservationId` or changed its type; v1 consumer contract/provider verification catches it. Expand the version matrix instead of merely adding more smoke calls.

### Scenario C: Schema Registry Passes, Yet Kafka Consumer Receives No Events

Event schemas obey rules, yet the producer sent to the wrong topic or the consumer group sits at an old offset. Inspect topics, keys, headers, serializer configs, broker bootstrap/advertised listeners, group assignments, and consumer readiness. That is a delivery/runtime failure, not a schema bug.

### Scenario D: Provider Verification Passes, Yet Order/Outbox Is Non-Atomic

Provider verification checks HTTP responses; it does not check transactions between `orders` and `outbox_events`. Add a service/DB integration test injecting an outbox failure and asserting both order and outbox roll back/commit together. When downstream consumers process events, add Kafka/full-flow integration.

### Scenario E: Contract Verification Fails, Yet Full-Flow Passes

Full-flow exercises only one happy path. An older consumer may rely on `expiresAt` or handle 429 errors differently. Inspect the failing contract version/interaction, provider state, and matchers; never ignore a contract failure just because one end-to-end scenario is green.

### Scenario F: Both Contract and Runtime Green, Yet Production Fails Post-Deploy

CI and staging can differ from production in DNS TTLs, TLS CAs, gateway header rewrites, service meshes, credentials, or resource limits. Rely on deployment smoke tests, monitoring, and rollback policies. Tests prove **tested conditions**, not eternal availability.

### Scenario G: Consumer Test Passes Thanks to Overly Lenient Mocks

The mock always returns non-null `reservationId`, while production may return null on an error branch. When consumers rely on non-null success responses, tighten matchers and add error branches; provider verification with provider states must inspect real responses. Never build a permissive stub accepting anything and call it contract assurance.

### Scenario H: Kafka Test Fails in Full Suite, Passes in Isolation

The broker may retain topics/offsets/messages from other tests, fixtures may share fixed event IDs, or consumers may lack partition assignments. Isolate groups/topics/keys and enforce readiness/cleanup. Never blame schema breaking changes simply because a messaging test flaked.

## 22. Decision Workflow: Which Test Type Do You Need?

Before authoring a test, finish the sentence **"I want to prove that..."** and follow the flowchart:

```mermaid
flowchart TD
    A["What must be proven"] --> B{"Interface / payload compatibility?"}
    B -->|Yes| C["Consumer/provider contract or schema checks"]
    B -->|No| D{"Real connection / protocol / dependency?"}
    D -->|Yes| E["Focused integration with real endpoint/dependency"]
    D -->|No| F{"Transaction / workflow / idempotency?"}
    F -->|Yes| G["Service/DB/Kafka/full-flow integration"]
    F -->|No| H["Logic-appropriate unit/slice test"]
    C --> I{"Need post-deploy runtime assurance?"}
    E --> I
    G --> I
    H --> I
    I -->|Yes| J["Add environment-appropriate smoke/observability"]
    I -->|No| K["Record current evidence scope"]
```

### 22.1. Naming Tests Without Overpromising

| Vague/Misleading Name | Evidence-Accurate Name |
| --- | --- |
| `testInventoryIntegration()` when using only Pact mock | `givenReservationContract_whenCallingMockProvider_thenParsesRequiredFields()` |
| `testKafkaWorks()` when only serializing JSON | `givenOrderEventV1_whenDeserializing_thenPreservesOrderId()` |
| `testProviderHealthy()` when using only `MockMvc` | `givenProviderState_whenVerifyingContract_thenReturnsReservationFields()` |
| `testFullFlow()` when Kafka is mocked | `givenOrderRequest_whenPostingHttp_thenPersistsOutbox()` |
| `testDatabaseTransaction()` when mocking repository | `givenOutboxFailure_whenCreatingOrder_thenRollsBackPostgresTransaction()` |
| `testNetwork()` when stub returns 503 | `givenInventoryHttp503_whenReserving_thenRetriesAccordingToPolicy()` |

*Given–When–Then* test names help reviewers immediately see which components run for real, what is asserted, and what remains unproven.

## 23. Hands-On Practice: From One Sample JSON to a Trustworthy Evidence Suite

### 23.1. Exercise A — Build an Inventory Consumer Contract

Using the `POST /reservations` contract from Section 6:

1. Write a consumer interaction for `RESERVED` with a request carrying `Idempotency-Key`, SKU, and quantity.
2. Constrain `reservationId` non-empty, `status` in the consumer's handled enum, and `expiresAt` matching timestamp format.
3. Add `OUT_OF_STOCK` and `503` error responses per policy.
4. Execute real consumer code against the contract-generated mock server rather than just reading back raw mock bodies.
5. Export the artifact and record the corresponding consumer version.

**Expected evidence:** consumer sends right requests and handles contracted responses; **no** provider/network proof yet.

### 23.2. Exercise B — Provider Verification with Provider States

Design provider verification for the same artifact:

- State A: SKU has two units.
- State B: SKU is out of stock.
- State C: operation key was already processed.
- State D: provider is throttling/temporarily unavailable, if defined by contract.

Create deterministic fixtures, ensure the provider sees committed data before requests, and eliminate cross-test state. Verify the real provider implementation and publish verification results tagged with the provider build version.

**Expected evidence:** provider build satisfies published interactions; **no** guarantee on production routes/TLS or full DB transactions if the test harness mocked persistence.

### 23.3. Exercise C — HTTP Transport with WireMock on a Real Port

Start WireMock/MockWebServer per class or test, point the app's `InventoryHttpClient` to the dynamic port, and write three cases:

| Scenario | Fault Setup | Expectation |
| --- | --- | --- |
| 201 + valid response JSON | Successful HTTP stub | Client parses ID/status cleanly |
| 503 then 201 | Stateful response sequence | Client retries per policy, keeping one operation key |
| Read timeout | Stub delay exceeding read timeout | Client classifies timeout, never hangs, never marks order confirmed |

Inspect the request journal to prove real sockets received requests. Do not call this provider conformance, since a stub is not the provider implementation. For network failures like connection refused or TLS certificate mismatch, induce those exact faults rather than merely returning 503.

### 23.4. Exercise D — PostgreSQL + Kafka Testcontainers

Write two tests:

**Transaction IT:** use PostgreSQL Testcontainers and real migrations; trigger an outbox insert failure after the order insert, verifying both roll back. On success, inspect committed state from an independent transaction.

**Messaging IT:** publish a schema-valid event into a Kafka Testcontainer, let the real consumer receive and process it, and assert business state in PostgreSQL. Wait for consumer readiness, isolate topics/groups/event IDs, and send a duplicate event to verify idempotency.

**Expected evidence:** real database/broker runtime interactions; event contracts and version compatibility still require dedicated verification if old consumers remain active.

### 23.5. Exercise E — Simulating a Controlled Breaking Change

Provider v1 returns:

```json
{"reservationId":"res-1","status":"RESERVED"}
```

Provider v2 is changed to:

```json
{"reservationCode":"res-1","status":"RESERVED"}
```

While consumer v1 still reads `reservationId`:

1. Predict which consumer contract/provider verification fails.
2. Explain why an HTTP integration test asserting only status 201 can still PASS.
3. Propose a non-breaking upgrade path: retain the old field during support window, release new consumer, track deployments, then retire.
4. Point out why network smoke checks remain necessary post-deploy even when version-matrix contract verification is green.

### 23.6. Self-Check Questions

1. Does a passing consumer contract test prove the provider is really running or only the declared mock interaction?
2. Can provider verification test HTTP contracts without opening a TCP socket?
3. Should a WireMock server on a real port be called the real Inventory provider? Why?
4. Does schema registry backward compatibility prove the Kafka consumer committed offsets?
5. Does staging HTTP returning 200 prove every legacy consumer can still parse the response?
6. Does `saveAndFlush()` in `@DataJpaTest` prove a transaction committed?
7. Can contracts prove the difference between DNS failure and HTTP 503?
8. Why must relevant contract versions be verified rather than just latest/latest?
9. Does a request timeout guarantee Inventory did not reserve stock?
10. Why must idempotency tests observe committed business effects instead of merely counting HTTP attempts?
11. Which two complementary risk classes do contract tests and deployment smoke tests catch?
12. If Pact passes, Kafka IT fails, and staging provider HTTP passes, where should investigation start?

## 24. Checklist for Evaluating "Evidence" Before Merge or Release

- [ ] Every test has a name and description accurately matching the **boundary** verified.
- [ ] Distinguishes consumer mocks, provider implementations, real dependency containers, and external environment providers.
- [ ] Never infers from one `200 OK` test that all fields/consumer versions remain compatible.
- [ ] Consumer contracts capture the exact fields/statuses/error cases consumers actually use.
- [ ] Matchers neither over-constrain dynamic IDs nor leave required fields overly loose.
- [ ] Provider verification uses the **same contract artifact** and relevant versions with deterministic provider states.
- [ ] OpenAPI/AsyncAPI/schema changes run format-appropriate compatibility checks and versioning policies.
- [ ] Event contracts include keys, headers, topics/semantic meanings when consumers depend on them.
- [ ] Schema-only PASS is never treated as proof that the Kafka broker/delivery ran.
- [ ] HTTP connection tests run real clients against socket endpoints or authorized test-environment providers.
- [ ] Dynamic hosts/ports come from Testcontainers or test servers; never hardcode production ports.
- [ ] DNS, proxies, TLS, and auth/ACLs verified at proper layers when in scope.
- [ ] HTTP 503 distinguished from connection refused/read timeouts/TLS failures.
- [ ] PostgreSQL integration uses real schemas/migrations/transactions and reads committed state at the right time.
- [ ] Kafka integration verifies readiness, isolates topics/groups/event IDs, and asserts consumer side effects.
- [ ] Retries/idempotency verified via a single business outcome, not merely HTTP attempt counts.
- [ ] Provider-state fixtures and data cleanup are order-independent and isolated from shared production/staging state.
- [ ] Spring context caching and Testcontainers lifecycles never retain stopped container endpoints.
- [ ] CI enforces compatibility gates across **relevant deployed versions** alongside dedicated runtime/integration gates.
- [ ] Post-deploy smoke/monitoring treated as a complementary evidence layer, not a replacement for contract verification.
- [ ] Failure reports capture contract version, provider build, correlation ID, redacted endpoint, HTTP status, and needed DB/Kafka state.
- [ ] When swapping mocks for real dependencies or vice versa, test names/scopes and evidence docs are updated.

## 25. Summary

**Contract tests and real-connection integration tests answer two complementary questions.** Consumer contracts pinpoint exactly which interactions consumers require; provider verification shows a provider build meets those interactions. OpenAPI, AsyncAPI, Avro, Protobuf, and schema compatibility tools govern data shapes and versions, yet cannot prove network routes, brokers, databases, or business states are operating.

Conversely, a socket HTTP request, a PostgreSQL Testcontainers query, or an event traversing a real Kafka broker proves **one concrete runtime interaction**, yet does not automatically guarantee all legacy contract versions or production conditions remain safe. The right strategy for the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module combines **versioned contract/schema verification**, **focused integration tests with real dependencies**, **selected full-flow scenarios covering transactions and idempotency**, and **environment-appropriate deployment smoke/observability**. Only when every test states **what it proves and what it does not prove** do green results become trustworthy evidence for safe changes and releases.
