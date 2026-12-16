# Removing Duplicate or Obsolete Tests Without Losing Critical Protection

## 1. The Problem: A Large Test Suite Does Not Equal High Confidence

An ordering system has over 700 tests. After numerous bug fixes and feature expansions, the same HTTP request `POST /api/orders` appears across 12 test classes. Each test boots a Spring context and PostgreSQL container, sets up similar fixtures, checks `201 Created`, and sometimes compares `response.status = CONFIRMED`. Pipelines slow down, maintenance costs rise, and legitimate changes turn dozens of tests red at once.

The team wants to delete duplicate tests. Yet within those 12 tests there might be:

- Two tests genuinely checking the exact same HTTP mapping and assertions.
- One test going through HTTP yet checking only JSON.
- One test verifying PostgreSQL commit and unique constraints.
- One test proving the outbox is written atomically alongside the order.
- One test catching Kafka consumer duplicate delivery without creating two shipments.
- One test checking that a user from another tenant cannot read the data.
- One test for a timeout after payment authorization followed by a client retry with the same key.

Superficially all of them "create an order," yet they **do not protect the same risk**. Deleting by method name, duplicate line count, or input similarity drops dangerous regressions through the cracks.

In the **Diagnostics and Maintenance** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, the objective is learning integration test design to verify real interactions across API, service, database, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable CI suite.

**Core principle:** a test may be retired only when **the behavior and risk it protects are already verified by equivalent or stronger evidence elsewhere**, or the business contract has officially ceased to apply. Execution cost is an optimization input; cost alone never proves a test can be deleted.

### Learning Objectives

After this lesson, you can:

1. Distinguish true duplicates, partial overlaps, complementary tests, and obsolete tests.
2. Build a **requirement → risk → scenario → boundary → assertions → evidence** matrix.
3. Evaluate API, service, PostgreSQL, transaction, outbox, Kafka, provider, and security evidence at each level.
4. Distinguish weak "status 2xx" assertions from durable commit and side-effect evidence.
5. Spot obsolete tests caused by contract changes, old fixtures, migrations, or implementation refactors.
6. Use coverage, mutation testing, fault injection, and failure history as supporting signals rather than substitutes for business judgment.
7. Decide between **keep, merge, upgrade, move layer, replace-then-delete, or delete with rationale**.
8. Avoid losing regression guards when moving full integration tests down to unit/slice tests.
9. Verify replacement tests are actually discovered, run in CI, and carry sufficient assertions.
10. Govern test pruning reversibly, measure impact, and avoid manufacturing artificially green suites.

## 2. "Duplicate" Exists at Multiple Levels

| Situation | Example | Assessment |
|---|---|---|
| Literal duplicate | Two tests with same HTTP request, fixture, response assertions, and scope | Safe to merge/delete if environment matches |
| Same goal, different inputs | 5 tests for negative/0/oversized quantity all expecting 422 | Parameterize without dropping key boundary classes |
| Partial overlap | Same POST, yet one checks DB commit while one checks JSON | Not duplicate evidence |
| Different risk in same workflow | Happy path vs concurrent idempotency | Must keep |
| Different boundaries | Repository test vs HTTP–DB test | Evaluate separately at minimum |
| Different failure windows | Rollback before commit vs lost response after commit | Keep if contract matters |
| Different provider behavior | WireMock 503 before processing vs 503 after authorization | Two distinct business outcomes |
| Obsolete test | Asserts response field officially retired from contract | Check remaining versions/consumers first |
| Unexecuted test | `@Disabled`, class missed by test task discovery | Provides zero protection despite existing in source |
| False-green test | Query counts old rows without test-ID filter | Repair before using as replacement |

**Similar source code does not mean identical protection.** **Different source code does not guarantee different coverage.** Judge redundancy by observable contracts, failure modes, and evidence sources.

### One Test Can Protect Multiple Risks

A full integration test spanning HTTP, database, and outbox can verify validation, mapping, transactions, and event contracts together. Merging too many scenarios into one giant test means failing at HTTP 400 skips all DB/Kafka assertions, destroying fault localization. Pruning must preserve **signal independence** and diagnostic clarity.

## 3. Protection Model: Which Regressions Does a Test Guard Against?

Describe each test along five dimensions:

1. **Contract:** Given/When/Then preconditions and caller/consumer expectations.
2. **Failure mode:** the exact bug the test catches, e.g., transaction persisting only half the writes.
3. **Real boundaries:** HTTP socket, Spring controller, service, PostgreSQL, Kafka, external HTTP stub.
4. **Oracle/assertions:** expected outcomes determined independently of production code.
5. **Isolation/CI:** fixtures and dependencies are sufficiently real, and the test runs regularly and reliably.

Short profile example:

```text
Test ID: OrderCreationIT.createsOrderWithOutbox
Requirement: ORD-CREATE-001
Risk: API returns 201 yet outbox does not commit with order
Input class: valid quantity, authenticated tenant, sufficient stock
Boundary: HTTP RANDOM_PORT -> service -> PostgreSQL (Testcontainers)
Oracle: response.orderId matches order row; one outbox event;
        amount equals fixture price * quantity
Failure modes: wrong JSON mapping, missing DB commit, missing outbox,
               duplicate outbox
Non-goals: Kafka consumer processing, real payment provider semantics
CI task: integrationTest
```

If two tests share this entire profile, one may safely replace the other. If one test covers an extra boundary or failure mode, never call it a duplicate merely because the request body matches.

## 4. Risk-to-Evidence Traceability Matrix

Example for checkout functionality:

| Risk | HTTP Response | DB Commit | Outbox/Kafka | Provider/Consumer | Recommended Guard |
|---|---|---|---|---|---|
| Invalid quantity validation | 422/clear code | No new order | No outbox | No payment | HTTP negative integration |
| Wrong total calculation | Correct total | Correct amount | Right payload if needed | — | Domain oracle + one HTTP–DB test |
| 201 returned before commit | 201 | Read committed row | Durable intent | — | HTTP RANDOM_PORT + JDBC |
| Order committed without outbox | Maybe 201 | Order exists | Outbox missing | Consumer receives nothing | DB transaction/outbox IT |
| Duplicate request idempotency | Replay semantics | One order | One logical event | One authorization | Concurrent HTTP/DB/provider IT |
| Cross-tenant data leak | 403/404 | Other tenant untouched | No event | No effect | Security integration |
| Broken event schema | HTTP silent | Outbox has payload | Consumer fails deserialize | No projection | Kafka contract/consumer IT |
| Kafka replay double effect | HTTP already done | Order intact | Event redelivery | Duplicate projection | Consumer/inbox IT |
| Lost payment response | 502/unknown | State may be committed | Reconcile intent | Ledger authorization exists | Provider fault-injection IT |
| Partial rollback | 5xx/error contract | No partial writes | No orphan outbox | Per compensation policy | Transaction failure IT |

Before deleting a test, ask **which cell in the matrix becomes unprotected**. Never merge "DB commit" and "Kafka processed": they are distinct completion boundaries.

### Three Levels of Evidence Sources

- **Invocation evidence:** Mockito `verify(adapter)` proves an internal call occurred.
- **Transport evidence:** WireMock received HTTP, Kafka broker accepted record; does not prove business effect completion.
- **Business effect evidence:** committed PostgreSQL rows, provider ledgers, or updated consumer projections.

Never replace `Kafka consumer writes projection` with `verify(kafkaTemplate).send` and claim equivalent protection. They are completely different kinds of evidence.

## 5. Inventory Before Merging or Deleting Tests

Every test needs a minimum inventory record:

| Field | Purpose |
|---|---|
| Test class/method and CI task | Confirm test exists and actually executes |
| Module/chapter/product feature | Owner and scope |
| Requirement/bug ticket ID | Why the test was written |
| Given/When/Then | Scenario intent |
| Assertion oracle | Are expected values independent? |
| Real boundaries vs mocks | Which integration boundaries are protected |
| Failure mode | Which regressions the test catches |
| Test data/fixture scope | Collisions or order dependencies? |
| Historical failures | Has the test caught real regressions before? |
| Median/p95 runtime | Execution cost |
| Flake/skip/quarantine status | Signal reliability |
| Replacement candidate | Which test preserves the same guard |
| Owner and decision | Accountability for the change |

**You do not need to read every file in the repository to start:** inventories can be built from test reports, source indexes, feature-owner reviews, and CI telemetry in engineering workflows. Examples in this lesson illustrate methodology, not a requirement to run tools on the authored module.

### What Constitutes the Same "Logical Scenario"?

Two HTTP POST tests differing in role, tenant, idempotency key, transaction failure window, or timing are rarely the same scenario. Conversely, two differently named classes using identical fixtures, expected results, and test doubles may be true duplicates.

## 6. Formulate Duplicate Hypotheses Instead of Judging by Names

Suppose you have:

```text
OrderControllerTest.shouldReturn201ForValidRequest
OrderApiIT.shouldCreateOrder
OrderPersistenceIT.shouldPersistOrderAndOutbox
CheckoutRetryIT.shouldReturnSameOrderForSameKey
OrderEventConsumerIT.shouldApplyEventOnce
```

Do not delete the last four merely because the first one already creates an order. To evaluate duplication, compare:

1. Do they traverse the same code path to the same integration boundaries?
2. Which test fails if the JSON mapper breaks, the SQL insert breaks, or the outbox is dropped?
3. Which assertions distinguish returning a response from committing state?
4. Do any failure windows or concurrency behaviors appear in only one test?
5. Does one test mock an adapter, turning a real boundary into a simulation?
6. Is any test merely a legacy snapshot of an expired contract?

The right outcome might be keeping a focused controller mapping check, a strong HTTP–DB–outbox test, and two separate retry/consumer tests. There is no rule forcing every feature down to a single test.

## 7. Why Percentage Coverage Is Insufficient to Justify Deletion

Statement, line, and branch coverage measure whether code executed—not whether assertions are meaningful or boundaries are real.

Consider two tests executing the same method:

```java
@Transactional
public Order create(CreateOrderCommand cmd) {
    Order order = orderRepository.save(buildOrder(cmd));
    outboxRepository.save(buildEvent(order));
    return order;
}
```

- Test A asserts only `order != null` against a mocked repository.
- Test B calls the real HTTP server, reads PostgreSQL after commit, and verifies the outbox row.

Both cover the lines under simple coverage metrics; **B protects the transaction boundary that A misses completely**. High branch coverage still misses duplicate effects, lost responses, database constraints, and wire-format incompatibilities.

### Coverage Metrics Are Useful When Their Limits Are Known

| Metric | Signal | Does Not Prove |
|---|---|---|
| Line coverage | Which lines ran | Whether assertions catch bugs |
| Branch coverage | Which branches ran | Correct interleavings or failure windows |
| API endpoint coverage | Which routes have tests | Correct DB/provider effects |
| Contract scenario coverage | Requirement conditions tested | Whether tests run reliably |
| Mutation score | Artificial changes caught | All real distributed faults caught |
| Fault injection | Behavior under a specific fault | Exhaustive distributed failure coverage |
| Historical bug detection | Past regressions caught | Alignment with new contracts |

**Zero coverage** on a critical boundary is a warning. **High coverage** is not an automatic license to delete tests.

## 8. Mutation Testing Helps Expose Weak Tests

Mutation testing injects small code edits (flipping comparisons, removing calls, changing return values) and reruns tests. If a mutation causes a test failure, it is *killed* within tool scope; if tests still pass, it *survives*.

Example:

```java
if (quantity <= 0) {
    throw new InvalidQuantityException();
}
```

A mutant changes `<=` to `<`. If the suite tests quantity `-1` without testing `0`, the mutant survives.

### Using It in Deletion Decisions

1. Identify mutations tied to critical requirements and failure modes.
2. Run the candidate suite before and after dropping a test.
3. If a previously killed mutant survives, **equivalent protection is missing**; keep the test or strengthen assertions.
4. Inspect surviving mutants: some are equivalent or unobservable, not always a gap.
5. Mutation tools operate primarily within a single process; they rarely simulate network partitions, post-commit crashes, or Kafka redelivery.

A cross-service rollback test may barely move the global mutation score while remaining vital. **Mutation score is an auxiliary signal, never the sole oracle for deleting integration tests.**

## 9. Fault Injection Matters More When Risk Lives at a Boundary

A transaction or resilience test may share identical inputs with the happy path while differing in **where a failure is injected**.

| Fault Injection Point | What the Test Must Prove |
|---|---|
| After order insert, before outbox commit | Both order and outbox roll back |
| After DB commit, before HTTP response | Retry creates no second order |
| After provider authorization, before response | Reconciliation uses same idempotency key |
| After Kafka ACK, before outbox marked published | Republish may occur while consumer stays idempotent |
| After consumer DB commit, before offset commit | Redelivery does not duplicate projection |
| During new schema migration | Old data + new code stay compatible per rollout |
| When authentication/tenant lookup fails | Unauthorized data is never leaked or mutated |

Never collapse all of these into one test `returns 500 when dependency fails`. "Dependency failed" says nothing about whether state committed before the error.

### Use Latches/Barriers Instead of Random Timing

To pause at a failure point, use test seams, transaction callbacks, Toxiproxy, or stateful fake providers—never `Thread.sleep(200)` hoping to hit the window. A deleted test might have been your only guard for a hard-to-trigger interleaving.

## 10. What Is an Obsolete Test?

A test can be genuinely obsolete when:

- Business requirements changed with confirmed approval.
- An old endpoint/version was officially retired with zero remaining consumers.
- Old database columns or event schemas were migrated and passed their compatibility window.
- The test asserts library/implementation quirks that were never contracted.
- Test fixtures no longer satisfy the current domain model or validation rules.
- Assertions depend on random state, default timezones, arbitrary row order, or message offsets.
- The test verified a workaround for a dependency bug fixed in the upgraded version, **and** no equivalent risk remains.
- The test stayed `@Disabled` indefinitely or undiscovered by tasks—which is itself a protection defect.

**A test turning red after a refactor is not automatically obsolete.** A red test may be your best regression alarm. Before editing or deleting, verify the new contract with product/consumer evidence—never use the desired build result as justification.

## 11. Distinguishing Contract Changes from Implementation Refactors

### Implementation Refactor

Switching repositories from JPA to JDBC while API, transaction, and event contracts remain unchanged. Integration tests at the API–DB boundary should keep passing. If a test relied on `verify(entityManager.persist)`, it was coupled to implementation and is obsolete. Add a stronger behavioral guard before removing the internal call assertion.

### Contract Change

An API moves from synchronous `201 Created` to `202 Accepted` returning an `operationId` while a worker writes the order asynchronously. The old test asserting the DB row exists right after the response fails **because of the approved new contract**. Yet deleting it immediately removes the guard on durable enqueue and eventual completion.

Replace with:
- `202` + operation ID and durable job/outbox intent.
- Polling operation status to terminal state within a deadline.
- Readback of committed DB state, projections, and side effects promised by the new contract.
- Retained error-path and idempotency assertions.

Only then delete the old test. **Semantics changes require replacement tests, not merely deleting failing assertions.**

## 12. Compatibility Windows: Do Not Delete Tests for Living Clients

A `v1` API marked deprecated may still serve un-upgraded mobile apps or partners. A `v1` test is not obsolete merely because `v2` exists in the codebase.

### Checklist to Close a Compatibility Window

- Is there an approved end-of-support decision?
- Do client/consumer inventories and usage metrics confirm zero required callers remain?
- Are old-version event consumers still deployed, or replaying from topic retention?
- Does the database migration still have a rollback or dual-read/write window?
- Do old integration tests protect supported LTS/maintenance branches?
- Is the deletion scoped to the current branch or all release lines?

With Kafka, a new consumer may still need to parse older event schemas retained in topics, DLTs, or event stores. Deleting old contract tests just because the producer stopped emitting that version can break replay.

## 13. Flaky Tests Are Not Redundant Tests

A test failing intermittently due to shared fixtures, bad polling timing, external clocks, or cleanup races may be a **critical test** exposing a real race.

| Symptom | Investigate | Do Not Do |
|---|---|---|
| Fails in parallel runs | Shared state, DB locks, WireMock journals | Delete just for "flakiness" |
| Kafka test times out | Listener assignment, consumer lag, DLT | Increase sleep indefinitely |
| Random HTTP/DB mismatch | Response before commit, replica lag | Delete DB readback assertions |
| Fails on CI timezone | Implicit `ZoneId`/clock | Drop date boundary checks |
| Passes on retry | Race or transient infrastructure | Treat the first failure as worthless |
| Always skipped | Discovery/filter/tag misconfiguration | Count toward existing coverage |

### Handling Flaky Tests

1. Capture failure evidence, request IDs, source state, and CI attempt details.
2. Separate product defects from harness/environment issues.
3. Fix fixtures, readiness, or assertions without weakening oracles.
4. When temporary quarantine is necessary, assign owner, issue, deadline, and keep running in an observed lane.
5. Never claim a feature is protected by a test excluded from the required CI gate.

**Quarantine does not erase risk.** It merely manages the signal for a bounded duration.

## 14. False Greens: Tests That Exist Yet Catch Nothing

Example:

```java
@Test
void createsOrder() {
    service.create(command);
    assertThat(orderRepository.count()).isPositive();
}
```

If the database already has pre-existing orders, this passes even if the request inserted nothing.

Similarly, a test asserting only `201` without checking body or DB passes falsely if the controller returns a hardcoded response.

### Making Tests Evidentiary

- Generate unique `operationId`/`tenantId` per test.
- Verify the row matching the exact request ID.
- Assert domain values, not merely row existence.
- For commits, perform fresh JDBC readbacks after the HTTP response.
- For outboxes, query by `aggregateId`/`eventId`.
- For providers, distinguish request journals from ledger state.
- For async flows, await terminal conditions rather than guessing with sleeps.

When a weak test overlaps a strong test, you may **upgrade or drop the weak test** only after confirming the strong test covers the same requirement and runs in the required CI scope. Never assume a longer test automatically has stronger oracles.

## 15. Test Hierarchy: Moving Layers Must Not Lose Boundaries

| Test Level | Fast/Isolated Strengths | What It Usually Leaves Unproven |
|---|---|---|
| Pure unit | Algorithms, branches, domain invariants | Spring wiring, serialization, DB/HTTP |
| Controller slice `@WebMvcTest` | Routing, validation, JSON/error mapping | DB transactions, Kafka, providers |
| Persistence slice `@DataJpaTest` + PostgreSQL | ORM/SQL/constraint mapping | HTTP layer, event consumers |
| Service integration | Spring bean wiring, DB transactions | Real HTTP server unless `RANDOM_PORT` |
| Full HTTP–DB IT | Request to real server, DB commit | Broker/provider when mocked |
| HTTP–DB–Kafka IT | Messaging and consumer projections | Live production provider behavior |
| Contract test | Schema/wire compatibility | Full workflows and side effects |
| Staging E2E | Deployed services and real infrastructure | Controlled crash windows |

**Do not blindly promote or demote everything.** An effective pyramid pairs many cheap unit/slice tests for edge cases with focused full integration tests across critical boundaries.

### Right-Sizing Example

Suppose 15 tests validate `quantity` using full Spring Boot + PostgreSQL while validation lives strictly at DTO/HTTP mapping. Move most cases into parameterized `@WebMvcTest` cases, **while keeping** one full integration negative case proving failed validation creates zero DB/outbox/provider side effects.

This cuts runtime and redundancy while preserving integration safety.

## 16. Optimizing Tests Does Not Mean Cramming Everything into One Vague Test

A bad cleanup approach:

```java
@Test
void everythingWorks() {
    // Create order
    // Reject invalid quantity
    // Retry payment
    // Publish Kafka event
    // Cancel order
    // Verify security
}
```

If the first assertion fails, the rest never runs; setup/cleanup balloons and failures become opaque. Giant tests also encourage order and state coupling, hurting isolation.

### Sensible Separation

- One happy-path test spanning HTTP–DB–outbox.
- One fast parameterized validation group.
- One cross-tenant negative security test.
- One concurrent idempotency race test.
- One Kafka consumer idempotency/replay test.
- One unknown payment outcome + reconciliation test.
- One transaction rollback test at a critical failure window.

"Fewer tests" is not the goal; **less redundant work while keeping independent critical signals** is the goal.

## 17. Parameterized Tests: Merging Repetition Intentionally

When tests differ only in input values, parameterization clarifies coverage. Example checking `quantity` validation:

```java
@ParameterizedTest(name = "quantity={0} rejected")
@ValueSource(ints = {-10, -1, 0})
void rejectsNonPositiveQuantity(int quantity) {
    CreateOrderRequest request =
        new CreateOrderRequest("P-100", quantity);

    assertThatThrownBy(
        () -> validator.validate(request)
    ).isInstanceOf(InvalidQuantityException.class);
}
```

This illustrates **unit/domain validation**; if validation sits in the controller or Jakarta Bean Validation, test at the `MockMvc` layer asserting 400/422 per contract.

### Do Not Parameterize Away Edge Cases

| Input | Equivalence Class | Reason to Keep |
|---|---|---|
| -1 | Negative boundary | Invalid quantity |
| 0 | Exact lower boundary | Catches `<=` mutated to `<` |
| 1 | Minimum valid | Proves no over-rejection |
| Max allowed | Upper boundary | Limit semantics |
| Max+1 | Outside upper boundary | Rejects over-limit |
| Non-numeric JSON | Parsing error | HTTP binding, not just domain validation |

If `-1` and `-10` share one equivalence class, trimming one may be safe; `0` is a distinct boundary worth keeping. Never delete cases just to shrink method counts.

### Benefits of JUnit Parameterized Naming

Including parameters in invocation names pinpoints failing cases in CI reports. A loop inside a single `@Test` stops on the first failing element, hiding subsequent values. Parameterized invocations preserve independent reporting and isolation.

## 18. Table-Driven Contract Cases and Their Limits

A Given/When/Then table highlights logical overlap clearly:

| Scenario | Given | When | Then | Boundary |
|---|---|---|---|---|
| V1 | Quantity -1 | POST order | 422 + no side effect | HTTP + DB |
| V2 | Quantity 0 | POST order | 422 + no side effect | HTTP + DB |
| V3 | Quantity 1 | POST order | 201 + committed row | HTTP + DB |
| A1 | Wrong tenant | GET order | 403/404 + no leak | Security |
| R1 | Same key, same payload | Retry POST | Same business result | HTTP + DB |
| R2 | Same key, different payload | Retry POST | 409, unchanged order | HTTP + DB |
| E1 | Duplicate eventId | Kafka replay | One projection effect | Kafka + DB |

V1 and V2 can share fast validation, while V2 uniquely guards the zero boundary. A1, R1, R2, and E1 are not duplicates because their business risks differ even though they reuse an order fixture.

## 19. Example: Real Inventory Before and After Pruning

Suppose a team has 10 tests:

| ID | Type | Current Assertion | Decision |
|---|---|---|---|
| T1 | Controller slice | Valid order → 201 + JSON | Keep or consolidate mapping validation |
| T2 | Controller slice | Same request → 201 + JSON | Delete after verifying T1 is equivalent |
| T3 | HTTP full context | 201 only | Upgrade or drop once T4 replaces it |
| T4 | HTTP + PostgreSQL | 201 + order commit | Keep |
| T5 | HTTP + PostgreSQL | 201 + atomic outbox | Intentionally merge into T4 or keep separate failure signal |
| T6 | HTTP | Quantity -1 → 422 | Parameterize with T7; keep one negative side-effect IT |
| T7 | HTTP | Quantity 0 → 422 | Parameterize, keep zero boundary |
| T8 | Kafka IT | Duplicate event replay | Keep |
| T9 | Payment IT | Lost response, retry | Keep |
| T10 | Legacy v1 contract | Old field required | Check compatibility window before deleting |

**Never claim "reduced from 10 to 4" solely because fewer method names exist.** Merging T4 and T5 must keep both order and outbox assertions executing inside real PostgreSQL transactions. If the merge drops a pre-commit rollback check, add a dedicated test for that failure window.

### Replacement Plan

```text
Current:
  T1 + T2 (duplicate mapping)
  T3 (weak happy path)
  T4 (committed order)
  T5 (committed outbox)

Target:
  T1 mapping test
  T4+T5 HTTP -> PostgreSQL order and outbox test
  T_transactionRollback test (if not covered elsewhere)

Delete:
  T2 after equivalence confirmed
  T3 only after strong T4+T5 passes in required CI
```

Test runtime drops while rollback and outbox protection stay intact.

## 20. Spring Boot: Duplicate Contexts Cost Time Yet Verify Wiring

Two `@SpringBootTest` classes testing validation may spawn extra contexts. Moving one to `@WebMvcTest` saves time, keeping in mind:

- Slice tests may mock services/repositories.
- Spring Security filters, Jackson modules, and exception advice apply only if imported into the slice.
- Only `@SpringBootTest(webEnvironment=RANDOM_PORT)` hits a real HTTP server.
- Full contexts catch bean wiring, migration startup, and config bugs that slices miss.
- Spring's context cache reuses identical configurations within a JVM; deleting a test does not necessarily save startup time if its context was already cached.

Evaluate runtime by **setup + test body + teardown**, not by annotation names alone.

### Do Not Use `@DirtiesContext` Just to Force Independence

Using dirty contexts to wipe static/global mutable state hides poor fixture design and inflates startup. Fix the root cause or isolate only tests that truly mutate context; never speed things up by deleting a test that was catching genuine pollution.

## 21. PostgreSQL Testcontainers: Evidence When Replacing Persistence Tests

Illustrative integration test using a real database; `orders` and `outbox_event` schemas are created by application migrations.

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderCommitEvidenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("order_it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    @Test
    void createOrder_commitsOrderAndOutboxTogether()
            throws Exception {

        UUID operationId = UUID.randomUUID();
        HttpHeaders headers = authenticatedHeaders();
        headers.set(
            "Idempotency-Key", operationId.toString()
        );

        ResponseEntity<String> response = http.exchange(
            "/api/orders",
            HttpMethod.POST,
            new HttpEntity<>(
                """
                {"productId":"P-100","quantity":2}
                """,
                headers
            ),
            String.class
        );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);

        JsonNode body =
            mapper.readTree(response.getBody());
        UUID orderId = UUID.fromString(
            body.path("orderId").asText()
        );

        Map<String, Object> row = jdbc.queryForMap(
            """
            SELECT order_id, quantity, total_amount, status
            FROM orders
            WHERE order_id = ?
            """,
            orderId
        );

        assertThat(row.get("order_id")).isEqualTo(orderId);
        assertThat(row.get("quantity")).isEqualTo(2);
        assertThat((BigDecimal) row.get("total_amount"))
            .isEqualByComparingTo("250000.00");

        Long events = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_event
            WHERE aggregate_id = ?
              AND event_type = 'OrderCreated'
            """,
            Long.class,
            orderId
        );

        assertThat(events).isEqualTo(1L);
    }
}
```

**Assumptions of this example:** the controller, `authenticatedHeaders()` security fixture, DTOs, PostgreSQL schema, product price fixture, and migrations exist in the learning application. This is not a standalone buildable source file. When `TestRestTemplate` calls an authenticated endpoint, it needs a valid test token/cookie; never assume every client is automatically authorized.

### What Does It Protect?

- Minimal HTTP contract and `orderId` mapping.
- Real service/repository running inside Spring context.
- Committed row holding expected domain values.
- Outbox holding one intent for that exact order.

### What Does It Not Yet Protect?

- Kafka broker receipt of the event.
- Consumer processing/persisting the projection.
- Real payment authorization.
- Rollback if outbox insertion fails.
- Concurrent duplicate request races or cross-tenant authorization.

If an older test covers any of those gaps, this example has not replaced it.

## 22. Strong Assertions Require Independent Oracles

Comparing `response.total` against `db.total` is necessary yet insufficient. If both the service and DB write a wrong total `200000`, they match each other while both are wrong.

Use fixtures with known unit prices and independently computed expectations:

```java
BigDecimal expectedTotal =
    new BigDecimal("125000.00")
        .multiply(new BigDecimal("2"));

assertThat(responseTotal)
    .isEqualByComparingTo(expectedTotal);

assertThat(databaseTotal)
    .isEqualByComparingTo(expectedTotal);
```

Expected values must not invoke the same production pricing implementation under test when catching pricing bugs is the goal. For complex discounts/taxes, build a reviewed oracle table of approved business examples rather than copying production formulas into tests.

### Comparing with the Right Semantics

- `BigDecimal`: use `isEqualByComparingTo` unless exact scale is contracted.
- Timestamps: compare `Instant` values at DB precision, not local formatted strings.
- JSON objects: field order rarely matters; use `JsonNode` or JSONPath.
- Events: check `eventId`, schema, and semantic fields; Kafka record offsets vary across replays.
- Rows: filter by exact operation/tenant rather than querying "latest row."

A test packed with assertions against weak oracles is still unfit to replace a test with an independent oracle.

## 23. Database Rollback Tests Must Not Be Dropped When Merging Happy Paths

A happy-path order + outbox commit test cannot catch partial writes when inserting into the outbox throws an exception. When atomicity is contracted, keep a dedicated scenario:

```text
Given:
  unique operationId K
  product inventory prepared and committed

When:
  Inject failure after order insert, before outbox commit

Then:
  response follows failure contract
  orders(K) = 0
  outbox(K) = 0
  reservation(K) = 0 if in same transaction
  no external side effects prohibited by contract
```

### What to Verify in the Test

- Failure injection actually fired at the target point.
- Query PostgreSQL afterwards over a separate connection.
- Never use JUnit `@Transactional` as proof of server-thread rollback.
- Never infer "HTTP 500 means DB rolled back."
- Do not delete rows prior to asserting; do not let stale fixtures cause false greens.

If the old test simulates this fault while the new test covers only the happy path, **do not delete it yet**.

## 24. Kafka and Messaging: Publish Tests Differ from Consume Tests

An application may use a transactional outbox:

```mermaid
flowchart LR
    A["HTTP POST"] --> B["Orders + outbox committed"]
    B --> C["Outbox relay"]
    C --> D["Kafka broker"]
    D --> E["Consumer"]
    E --> F["Inbox + projection committed"]
```

At least three risk boundaries exist:

1. **Durable intent:** order and outbox commit together.
2. **Publish:** relay delivers the event to the broker (potentially at-least-once).
3. **Consume:** consumer deserializes, processes, and commits read model/inbox.

### Tests That Look Alike Yet Do Not Duplicate

| Test | Assertion | Failure Mode |
|---|---|---|
| Order outbox IT | One outbox row in same transaction | Dual-write gap |
| Outbox relay IT | EventId E reaches Kafka | Relay/publish failure |
| Consumer contract IT | Event schema E deserializes validly | Event schema drift |
| Consumer projection IT | Projection updated after event | Handler/DB mapping bug |
| Consumer replay IT | Same event E twice yields one effect | Dedupe/inbox bug |

When pruning duplicate messaging tests, keep contracted boundaries. If events flow over Kafka while a replacement test mocks `KafkaTemplate`, real broker/consumer interaction is no longer proven.

### At-Least-Once Does Not Mean One Kafka Record

One logical event may be published twice if the relay crashes after broker ACK and before marking the outbox published. Tests may allow multiple transport records while enforcing one business effect. Never merge a replay test into a "Kafka records = 1" test that contradicts system semantics.

## 25. Contract Tests and E2E: Intentional Overlap Can Be Valuable

An HTTP consumer contract test and a full E2E test both hit `GET /orders`, yet guard different things:

- Contract tests quickly check schemas, error codes, optional/required fields, and consumer compatibility.
- E2E tests verify routing, auth, deployed wiring, and a representative business flow.

Do not delete contract tests simply because E2E hits the same endpoint; E2E rarely exercises every schema corner case. Conversely, contract tests do not prove end-to-end transactions or messaging.

**Intentional overlapping coverage** pays off on critical paths: fast unit tests guard business rules, integration tests guard boundaries, and staging smoke tests guard deployment. The goal is every test having a **clear reason to exist**, not zero overlap.

## 26. Security Tests Must Never Be "Optimized Away" by Happy Paths

401/403 scenarios, tenant isolation, privilege escalation, resource ownership, and token propagation are **distinct failure modes** from 200/201 success responses.

A mocked unit auth test checks policy branches. Yet an API security integration test exercising the real Spring Security filter chain catches misconfigured filter chains, beans, method security, tenant resolution, and header propagation.

Example:

```text
Given: user from tenant B
And: order O belongs to tenant A
When: user B requests GET /orders/O
Then: API returns 403 or 404 by contract
And: no sensitive field is leaked
And: no state/side effect is changed
```

Never delete this test because `OrderApiIT.shouldReturn200ForOwner` already exists. Success paths and unauthorized access do not verify the same business invariant.

## 27. Isolation and Parallel CI Execution Affect Deletion Decisions

Two tests with identical bodies where one runs in parallel CI may catch shared-state bugs invisible sequentially. Distinguish whether the test intentionally asserts isolation or merely happened to run concurrently.

- Keep a suite-level guard on critical shared resources rather than cloning hundreds of happy-path HTTP tests.
- Use unique IDs, tenants, topic/group namespaces, dynamic ports, and per-test fixtures.
- Never rely on JUnit `@Transactional` rollback for `RANDOM_PORT` HTTP or Kafka listeners.
- Avoid shared `WireMock.resetAll()` across parallel tests.
- Never clean up DB/topics while consumers are still processing.
- Never treat `@ResourceLock` as cross-JVM coordination when Gradle forks run separate processes.

Pruning duplicate tests can shift scheduling/interleaving and make a hidden race rarer. For critical concurrency requirements, retain **tests using explicit barriers/latches/fault injection** rather than relying on "enough tests running together to bump into the race."

## 28. Choosing Between KEEP, MERGE, REPLACE, REPAIR, and DELETE

| Decision | When Appropriate | Pre-Merge Requirements |
|---|---|---|
| **KEEP** | Unique risk/boundary, historical regression, consumer contract | Document rationale and owner |
| **MERGE** | Same fixture/boundary/oracle; cases differ only in inputs | Parameterization/reporting keeps all boundaries |
| **REPLACE** | New test offers equal/stronger evidence or moves to right layer | Replacement is in required CI and proven running |
| **REPAIR** | Flaky/false-green yet risk remains critical | Fix root cause without deleting oracles |
| **DELETE** | Full duplicate already guarded, or contract confirmed retired | Coverage trace and change review |
| **QUARANTINE (temporary)** | Unstable test breaking gates while under diagnosis | Owner, issue, deadline, separate monitoring; does not count as gate protection |
| **BLOCK** | Unclear contract/consumers or replacement | Do not delete until evidence is established |

Never cite "often fails" or "runs slow" as the sole reason for DELETE. Those are signals for REPAIR or REPLACE.

### Decision Tree

```mermaid
flowchart TD
    A["Test proposed for removal"] --> B{"Contract still active?"}
    B -->|"Unclear"| X["BLOCK: verify owner/consumers"]
    B -->|"No"| C{"Compatibility window closed?"}
    C -->|"No"| X
    C -->|"Yes"| D["DELETE with trace/approval"]
    B -->|"Yes"| E{"Equivalent replacement exists?"}
    E -->|"No"| F["KEEP or REPAIR"]
    E -->|"Yes"| G{"Same boundary + failure mode + oracle?"}
    G -->|"No"| F
    G -->|"Yes"| H{"Replacement runs in required CI?"}
    H -->|"No"| I["Fix discovery/gate first"]
    H -->|"Yes"| J["MERGE / REPLACE, verify then DELETE"]
```

## 29. A 10-Step "Replace First, Delete Second" Workflow

1. **Pick a narrow scope:** one feature or cluster of similar tests—never bulk-delete across modules with regex.
2. **Freeze the baseline:** same commit, build profiles, Docker image versions, test list, and CI runner class.
3. **Build the risk/evidence matrix:** which invariants and boundaries each test guards.
4. **Verify contracts:** owners, API specs, consumers, compatibility windows, recent bugs.
5. **Identify replacements:** prefer tests at the right level with explicit oracles/boundaries; fill gaps first.
6. **Run both side-by-side:** both replacement and old test pass under identical environments repeatedly; inspect flakiness/coverage/diagnostics.
7. **Selectively fault-inject/mutate:** prove critical bugs still fail at least one required test.
8. **Make small delete/merge commits:** code review clearly sees old→new mapping rather than generic "remove unused tests."
9. **Verify CI discovery and quality:** tasks execute required tests, zero unexpected skips, zero increased coverage gaps.
10. **Monitor post-merge:** watch failures, escaped bugs, runtime, and rollback readiness; document rationale in PR/issue.

This workflow adapts to team size. Not every deleted test needs full-project mutation testing, yet **critical failure modes** require proportional evidence prior to removal.

## 30. Test Retirement Proposal Template

```text
Change ID: TEST-MAINT-042
Feature/owner: Checkout / Order Team
Candidate: OrderApiIT.shouldReturn201ForValidQuantity
Reason: Same valid HTTP request/body/assertions as OrderCommitIT
Risk protected by old test:
  HTTP routing + status + JSON fields
Replacement:
  OrderCommitIT.createOrder_commitsOrderAndOutboxTogether
Boundary proof:
  RANDOM_PORT HTTP server + PostgreSQL Testcontainers
Missing guard:
  Response Content-Type assert not in replacement -> ADD BEFORE DELETE
Required CI:
  integrationTest, PR gate
Validation:
  discovery count, replacement green, fault injection,
  smoke of serialization mistake
Decision:
  REPLACE after adding Content-Type assertion
Owner approval:
  API owner + test maintainer
Rollback:
  revert focused PR if regression evidence appears
```

This template forces concrete answers: exact replacement name, required CI gate, and **missing assertions**. Never use a summary like "test count reduced 5%" as proof.

## 31. Test Discovery: Existing in Source Does Not Mean CI Runs It

Tests quietly lose effectiveness when:

- Class/method names miss Gradle/Maven include patterns.
- The CI task runs only unit tests, omitting `integrationTest`.
- `@Disabled` or tag filters skip critical groups.
- Task build caches/stale reports fool readers into thinking tests ran.
- Engine/dependency mismatches misconfigure JUnit 4/Vintage/Jupiter.
- Tests abort on assumptions while aggregate counts are misread.
- Runs filter to subsets via `--tests` or IDE filters.
- CI triggers only on rare path filters.

### Checks Before and After Deletion

- List required test tasks and include/exclude rules.
- Inspect counts of **executed**, failed, skipped, and aborted tests.
- Confirm replacement test IDs appear in JUnit XML/reports of the required gate.
- Distinguish compile success from test execution success.
- A `@Disabled` or excluded new test **has not replaced** an old test.
- Zero tests with exit 0 must never be accepted as sufficient evidence.

Illustrative Gradle command for a project with that task:

```bash
./gradlew integrationTest --tests "com.example.order.OrderCommitIT"
```

This is an **illustrative command** showing selection syntax; this lesson does not execute Gradle. Assume `integrationTest` and package names are configured in your project. For Maven Surefire/Failsafe, use the corresponding commands and configuration.

## 32. Metrics: Pruning Benefits Must Be Measurable

| Metric | Why Needed | Interpretation Risk |
|---|---|---|
| Total test count | Suite size | Fewer is not automatically better |
| Tests executed in required CI | Proof the suite actually ran | Skips/discovery gaps |
| Wall-clock runtime | Developer feedback latency | Cold/warm caches, runner noise |
| p95/p99 test duration | Long-tail bottlenecks | Does not reflect whole workflow |
| Container/context starts | Integration setup cost | Different cache/lifecycle behavior |
| Flaky rate | Stability | Retries can mask product defects |
| Escaped regressions | Real protection quality | Rare observations, hard attribution |
| Boundary coverage | Which risks have tests | No universal standard formula |
| Mutation/fault-injection results | Assertion sensitivity | Tools do not cover all distributed failures |
| Maintenance effort | Cost to update fixtures/tests | Hard to measure objectively |
| CI resource usage | CPU/memory/network/DB | Scaling and contention |

**Never set a KPI like "delete 20% of tests."** That incentivizes stripping guards. A better goal: lower duplicate cost and runtime **with zero drop in protected critical risks**.

### Benchmarking Properly

Hold runner class, commit/code behavior, Docker images, and cache state comparable; measure multiple runs and report medians and ranges. A faster build caused by a less busy CI runner is not proof that deleting tests helped.

## 33. What Does "Without Losing Critical Protection" Mean?

A practical tool is a **protection ledger**:

| Requirement/Risk | Before | After | Status |
|---|---|---|---|
| Validation lower boundary 0 | T6/T7 | Parameterized validation + HTTP negative | PRESERVED |
| HTTP mapping + total | T1/T3/T4 | T1 + T4 enhanced | PRESERVED |
| Order commit | T4 | T4 enhanced | PRESERVED |
| Outbox atomic commit | T5 + rollback IT | T4 enhanced + rollback IT | PRESERVED |
| Kafka consumer replay | T8 | T8 | PRESERVED |
| Lost payment response | T9 | T9 | PRESERVED |
| v1 contract | T10 | Unknown client | BLOCKED |
| Cross-tenant isolation | SecurityIT | SecurityIT | PRESERVED |

"Preserved" requires the replacement test to be **executed with real assertions**. "UNKNOWN" or "BLOCKED" cells must never silently turn green.

### Prioritizing by Risk

Not every test carries equal weight. Evaluate:

- Impact if a regression escapes (duplicate payments, data leaks, lost events).
- Frequency of code/boundary changes.
- Difficulty of detecting in production.
- Reliance on external behavior.
- Feasibility of rollback/reconciliation.
- Historical defects and failure-window complexity.

Risk scores guide prioritization only; never delete a test using "low risk score" without verifying coverage.

## 34. Case Study A: 7 Validation Tests Running Full Spring Boot

### Initial State

Seven tests check quantity inputs `-10`, `-1`, `0`, `1`, `100`, `101`, and `null`. Each sends an HTTP request, starts context/DB, and asserts only HTTP 422 or 201. They overlap on validation logic yet cover distinct boundaries.

### Safe Refactor

- Move the validation matrix to `@WebMvcTest` or parameterized MVC contract tests.
- Keep exact boundaries (`0`, `1`, `max`, `max+1`, `null`, non-numeric JSON) per contract.
- Keep one HTTP–DB negative integration test: rejected validation **creates zero order/outbox/payment side effects**.
- Keep one HTTP–DB happy-path test: commits properly after `201`.
- If Bean Validation config differs in full context, keep one Spring context smoke test to detect config drift.

### When You Must Not Demote

If the validator loads tenant-specific limits from the DB or feature flags, validation is no longer pure DTO logic; keep an integration scenario querying the real source of truth. Pick test levels based on **the rule's real dependencies**, not the test's name.

## 35. Case Study B: Deleting "Similar Tests" Drops a Kafka Regression Guard

### Before the Change

- Test A: `POST /orders` → HTTP 201 + order row.
- Test B: `POST /orders` → outbox event.
- Test C: `OrderCreated` Kafka → projection updated.
- Test D: same event delivered twice → one projection effect.

Someone pruning sees four "create order" tests and keeps only A. Later, a consumer refactor drops the inbox idempotency insert, and Kafka redelivery produces duplicate shipments.

### Analysis

Test A never traverses the Kafka consumer. It cannot catch D's regression. B checks durable intent, C checks normal consumption, and D checks replay semantics—independent failure modes.

### Sensible Change

A and B can merge into one HTTP–DB test keeping both order commit and outbox assertions. C and D must stay (or be replaced by controlled consumer redelivery tests), independent of repeated HTTP POSTs.

**Lesson:** matching names or inputs never prove redundancy across distributed workflows.

## 36. Case Study C: Obsolete Test When API Switches from 201 to 202

### New Contract

Invoice creation moves to `202 Accepted` returning `operationId`; a worker processes asynchronously.

### Old Test

`POST /invoices` → `201`, invoice row present immediately. It fails red after the change.

### Replacement Steps

1. Confirm the approved new contract and client migration.
2. Write a `202` + `operationId`/Location response test.
3. Verify the durable job/outbox record committed right when `202` returned.
4. Await terminal operation state within a reasonable deadline.
5. Read back the invoice row and required side effects.
6. Verify retries with the same idempotency key create no second invoice.
7. Retain negative auth and validation guards.
8. Only after all new guards run in required CI, delete the old `201` assertion.

If clients still depend on the synchronous v1 API, retain v1 contract tests throughout the compatibility window.

## 37. Case Study D: A Flake Actually Exposing a Shared-State Defect

### Symptom

A payment retry integration test fails only when run alongside a refund test. Both share a static `WireMockServer` calling `resetAll()` inside `@BeforeEach`.

### Mistake

Marking the retry test `@Disabled` as "unstable" and deleting it 30 days later.

### Proper Fix

- Instrument request IDs and the WireMock journal.
- Confirm the refund test's reset wipes stubs mid-flight while the retry test sends requests.
- Scope WireMock per test/class or isolate paths/keys and lifecycles.
- Reset fake ledgers by `operationId` rather than globally across parallel tests.
- Rerun in parallel repeatedly and keep the retry guard.
- If the test is slow, optimize setup or stub state rather than deleting the retry requirement.

**Flakiness can signal a test-harness isolation defect**, not that the protected business behavior stopped mattering.

## 38. Managing the Test Lifecycle Across Long-Term Changes

A sound lifecycle:

```text
New behavior / bug
   -> Test records risk and contract
   -> CI required execution
   -> Periodic review of cost/overlap/stability
   -> Contract or architecture changes
   -> Replacement/equivalence evidence
   -> Focused delete/merge with owner approval
   -> Monitor and rollback if guard gap discovered
```

In code review, look beyond deleted line counts. Ask:

- Which bugs did the deleted test catch previously?
- Does a replacement test guard the exact same failure mode?
- In which CI gate does it run?
- Do test data and cleanup support parallel execution?
- Do downstream teams depend on compatibility behavior?
- Can we revert quickly if a regression surfaces?

Git history preserves deleted test code, **yet Git history executes zero assertions in CI**. "Recoverable from Git" does not mean "protection still exists."

## 39. Aligning Ownership and Approvals

A useful change-governance matrix:

| Role | Responsibility |
|---|---|
| Test maintainer | Inventory, equivalence analysis, code changes |
| Feature/product owner | Confirm contract and business risk |
| API/consumer owner | Confirm backward compatibility |
| Data/messaging owner | Transaction, schema, and event-replay risks |
| Security owner when needed | Auth/tenant/isolation guards |
| CI/build owner | Required tasks, discovery, reporting |
| Reviewer | Verify traceability, not just style |

Not every small unit test needs every sign-off. Yet deleting guards over payments, authorization, data migrations, or Kafka replay should be reviewed by someone who understands those failure modes.

## 40. Anti-Patterns When "Cleaning Up"

| Anti-Pattern | Why It Is Dangerous | Replace With |
|---|---|---|
| Delete similarly named tests | Ignores scope/boundaries | Risk/evidence matrix |
| Rely solely on line coverage | Does not measure oracles | Assertions + mutation/fault injection |
| Keep only the fastest test | May use mocks, losing DB proof | Compare boundaries and completion |
| Keep only end-to-end tests | Hard to localize edge cases, slow | Complementary intentional layers |
| Keep only unit tests | Loses integration proof | Selected critical full ITs |
| Cram all scenarios into one method | Early fail skips later assertions | Split by behavior/failure mode |
| Delete flaky tests | May hide product races/bugs | Repair/root-cause |
| Flip expected values for green build | Legalizes regressions | Verify approved new contract |
| `@Disabled` with no deadline | Protection silently vanishes | Owner/issue/date, active monitoring |
| Delete before replacement runs in CI | Guard gap | Replace-first |
| Delete Kafka test because outbox test exists | Publish ≠ consume | Keep consumer evidence |
| Drop migration compatibility early | Old clients/data still exist | Support-window verification |
| Omit deletion rationale | Risks repeat later | Focused PR/trace ledger |
| Use static/global fixtures | False greens/flakes | Per-test namespaces |
| Track only deleted test count | Quality unmeasured | Speed + stability + protection |

## 41. Practice A: Inventorying and Finding True Duplicates

**Context:** a module has PostgreSQL, REST API, Kafka, and a payment HTTP fake. Two tests share nearly identical names around order creation.

**Tasks:**

1. Write Given/When/Then for each test.
2. Document real boundaries and mocked dependencies.
3. Identify the failure mode each test catches.
4. Add owner, required CI task, median runtime, and historical failures.
5. Propose DELETE only if an equivalent replacement exists.
6. If any unique assertion remains, choose KEEP or MERGE preserving that logic.

**Expected output:** a traceability row mapping old test → replacement + missing assertions + CI conditions.

## 42. Practice B: Merging Validation While Keeping Side-Effect Guards

**Given:** inputs `-1`, `0`, `1`, `>max`, and `null`, currently running full-context tests.

**When:** redesigning the tests.

**Then:**

- Parameterized MVC validation cases covering all input classes and boundaries.
- One negative HTTP test verifying `422` and zero writes to order, outbox, or payment.
- One happy-path HTTP–DB test verifying `201` and committed order.
- CI reports show every parameterized invocation and the new integration tests.
- Never assume a mock repository proves PostgreSQL rollback.

**Question:** If validation reads per-tenant limits from the DB, what must stay integration-tested? Answer: the rule reading real tenant data must traverse its real database dependency.

## 43. Practice C: Mutation and Fault Injection to Spot Protection Gaps

**Given:** two tests covering order + outbox.

**Experiment:**

1. Create a mutant omitting the outbox insert in the transaction.
2. Observe which tests fail and why.
3. Inject a fault throwing an exception after the order insert.
4. Observe which test proves the whole write set rolls back.
5. Temporarily remove the duplicate candidate in a **separate experiment**, verifying the remaining suite catches both bugs.
6. If any gap appears, add/keep tests before deleting.

**Principle answer:** the happy-path test checking outbox presence catches the missing insert; only the rollback test catches partial atomicity. Do not trust an overall mutation score unless you know which critical mutants survived.

## 44. Practice D: Protecting Kafka Consumers While Trimming Test Counts

**Given:** `OrderCreated(E)` is published; consumer has inbox/projection.

**When:** event E arrives twice, separated by a DB commit.

**Then:** inbox has one marker for E, projection has one business effect, and group offsets behave per config. If the consumer fails before commit, messages retry per policy; if the DB commits yet offset does not, redelivery does not double-apply.

**Never replace with:** `verify(listener).onMessage` or a producer ACK test followed by deleting the consumer replay test.

## 45. Practice E: Controlled Contract Changes

**Given:** endpoint shifts from synchronous `201` to asynchronous `202`.

**When:** retiring the old test.

**Then:**

- Contract/consumer approval recorded.
- `202` + operation ID response test exists.
- Durable enqueue verified right after response.
- Terminal state/projection awaited within SLA.
- Retry/cancel/authorization scenarios keep semantics.
- Required CI runs the replacement tests without skipping.
- Old test deleted only once the support window closes.

## 46. Test Cleanup Approval Form Template

| Item | Required Content |
|---|---|
| Candidate test(s) | Full class/method names |
| Contract and owner | Requirement ID, owner, version |
| Failure modes protected | Validation, commit, outbox, replay... |
| Existing boundary | Unit/slice/full integration, real vs mocks |
| Replacement test(s) | IDs and CI task |
| Assertion equivalence | Old→new comparison table |
| Missing guard | NONE or follow-up work |
| Contract deprecation evidence | Client/support window status |
| Baseline quality | Executed count, flake rate, runtime |
| Validation evidence | Replacement run, targeted mutants/faults, JUnit XML |
| Decision | KEEP/MERGE/REPLACE/REPAIR/DELETE/BLOCK |
| Rollback plan | Revert, monitor related failures |
| Approval | Feature/consumer/test maintainers as needed |

A form with **Missing guard = UNKNOWN** is not ready to delete a critical test.

## 47. Pre-Merge Review Checklist

- [ ] Every test proposed for deletion has a documented contract, risk, and failure mode?
- [ ] Code duplication distinguished from assertion/boundary equivalence?
- [ ] Real resources vs mocked dependencies identified for each test?
- [ ] HTTP–DB commit guards not deleted merely because controller unit tests pass?
- [ ] Outbox atomicity guards not deleted merely because the order row exists?
- [ ] Kafka consumer/inbox guards not deleted merely because producer ACK succeeded?
- [ ] External provider recovery guards not deleted merely because the request journal recorded a call?
- [ ] Negative auth/tenant isolation cases remain protected?
- [ ] Validation boundaries `0`, `1`, `max`, `max+1`, and malformed JSON still have proper tests?
- [ ] New contracts approved rather than changing expectations to get a green build?
- [ ] Compatibility windows for old APIs/events/schemas closed before deleting old tests?
- [ ] Replacement tests have independent oracles rather than comparing potentially broken response and DB together?
- [ ] Replacement tests check post-commit DB state, not just first-level JPA caches?
- [ ] Dedicated rollback/failure-window tests kept where transaction atomicity is contracted?
- [ ] Concurrent idempotency and retry/lost-response scenarios still tested?
- [ ] Mutation testing used only as a supporting signal, never solely by score?
- [ ] Fault injection on critical boundaries still fails required suites when behavior breaks?
- [ ] Flaky tests investigated for root cause rather than deleted?
- [ ] `@Disabled` or quarantine never misrepresented as real coverage?
- [ ] Parameterized tests name cases clearly and report independently?
- [ ] Distinct failure scenarios not crammed into one hard-to-diagnose mega-method?
- [ ] Spring TestContext cache and Testcontainers lifecycles remain sound after refactoring?
- [ ] Kafka topics/groups and WireMock journals isolated for parallel CI?
- [ ] All fixture/cleanup queries filtered by test/tenant/operation ID?
- [ ] Required CI tasks discover and execute replacement tests?
- [ ] Skipped/aborted counts did not climb unexpectedly?
- [ ] Test reports preserved even on setup failure, not just green builds?
- [ ] Runtime and stability baselines captured before deletion?
- [ ] Quality/throughput re-measured on comparable runners?
- [ ] PR includes old→new mapping, owner approvals, and rollback plan?
- [ ] No `UNKNOWN`/`BLOCKED` cells in the protection ledger ignored?
- [ ] No critical risk guard traded away to hit a test-reduction KPI?

## 48. Self-Assessment Questions

**1. Are two tests with the same HTTP request and status assertion guaranteed duplicates?** Not yet. They can differ in boundaries, fixtures, or side effects; compare failure modes and oracles.

**2. Can two tests with different names be duplicates?** Yes, if they share contract, input class, boundaries, assertions, and failure modes.

**3. Why is line coverage insufficient to delete an integration test?** It does not prove DB commit, messaging completion, or assertion sensitivity.

**4. Can a controller test using a mocked service replace an HTTP–PostgreSQL test?** No, when the requirement is proving transactions/persistence through a real server.

**5. Can a happy-path test replace a rollback failure test?** No. They test different failure windows.

**6. When is merging 5 negative quantity tests into a parameterized test safe?** When equivalence classes, boundaries, and reporting stay intact without dropping side-effect tests.

**7. Should quantity `0` be deleted because quantity `-1` is already tested?** Not automatically; zero is an exact boundary catching `<=` changed to `<`.

**8. Does a Kafka producer ACK prove the consumer finished processing?** No. Inbox/projection evidence is needed.

**9. Is emitting Kafka event E twice always a bug?** Not under at-least-once delivery; what matters is that business effects are not duplicated.

**10. Why is a payment timeout test not redundant with a simple 503 test?** The provider may have authorized before the response dropped; unknown outcomes require reconciliation, unlike pre-effect errors.

**11. Is a red test after a refactor always obsolete?** No. It may be catching a regression against the active contract.

**12. Does a `@Disabled` test protect the required CI gate?** No, because it does not execute in that gate.

**13. Does an unchanged mutation score prove deleting a test is safe?** No; distributed failure windows and unmodeled behaviors are rarely simulated by mutators.

**14. Should flaky tests be deleted or fixed?** Investigate first; if the risk remains critical, fix and retain the signal. Quarantine is temporary with owner and deadline.

**15. When an API shifts from 201 to 202, what evidence must remain?** Durable accepted intent, operation status, eventual commit/effects, and retry semantics under the new contract.

**16. Why is Git history not current protection?** Old tests in history do not run in CI.

**17. Should we optimize test count or runtime/cost while keeping risk coverage?** The latter; fewer tests is a byproduct.

**18. When should the same scenario exist at two levels?** When one level checks logic fast, the other guards a vital integration boundary, and both provide distinct value.

**19. What is the minimum prerequisite before deleting a critical test?** Contract/risk verified, equivalent replacement executing in required CI, unweakened evidence, clear review/rollback.

**20. What is the most important question when retiring a test?** **If the regression this test was built to catch happens tomorrow, which test still running in CI will fail, via which assertion, and at which boundary?**

**Conclusion:** Maintaining an integration test suite is not a contest to shrink method counts or line coverage. A test is truly redundant only when its requirement, failure mode, boundary, oracle, and CI evidence are guarded elsewhere; a test is obsolete only when contracts and compatibility obligations have confirmedly changed. Inventory with a risk/evidence matrix, separate healthy overlap from true duplication, preserve transaction/outbox/Kafka/provider/security guards, repair false-green and flaky tests, parameterize equivalent inputs, and replace before deleting. With JUnit, Spring TestContext, Testcontainers, PostgreSQL, and real messaging, this discipline yields faster, easier-to-diagnose suites without surrendering critical CI protection.
