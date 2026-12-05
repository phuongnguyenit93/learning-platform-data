# Risk-Based Test Gap Tracking

In the **Module Coverage** chapter, the goal of tracking test gaps is to answer a practical question: **which business or architectural risks lack strong enough verification evidence to prevent regressions?** A module with 90% line coverage can still double-charge, publish events before transactions commit, or directly access another module's internal implementation.

In **SPRING_MODULITH_VERIFICATION_TESTING**, we combine `ApplicationModules.verify()` to enforce boundaries and dependency rules; `@ApplicationModuleTest` with Java/JUnit to protect behavior inside modules; database, event, and integration testing to confirm post-commit effects; and **CI quality gates** to stop high-risk gaps from slipping through. This lesson focuses on **the process of creating, updating, and closing gaps by risk**, without repeating Spring Modulith introductions.

The running example is the `orders` module of an e-commerce application. The APIs and rules below are **illustrative contracts to implement in the sample app**; never assume they represent every ordering system's behavior.

## 1. Define the Coverage Unit by Risk Scenario

When planning tests for an application module, a test file or Java class is not the best unit reflecting risk. Use **boundary-observable scenarios**:

> Under condition X, when a caller performs action Y via a public API, the system must guarantee outcome Z; if Z fails, the business consequence is H.

For `orders`, sample scenarios include:

- Resending the same `requestId` after a timeout must return the **same order ID**, preventing duplicate orders.
- Zero quantity must be rejected; no valid order may be created from this input.
- A confirmed order must be readable in a separate transaction after commit.
- Duplicate confirmation must not publish two `OrderConfirmed` events for the same order when the contract specifies once-only publication.
- Consumer `shipping` must receive confirmation after commit and avoid creating two shipment requests on duplicate events.
- Other modules must not import `orders.internal`, even when business tests stay green.

These six scenarios demand **different evidence layers**. Public API tests do not prove async listeners ran; `ApplicationModules.verify()` does not prove idempotency or real transactions.

Each scenario in the tracker should record at minimum: risk ID, owning module, consequence if broken, reproduction steps, expected test type, priority, evidence status, owner, and target due date if applicable.

## 2. Explainable Priority Scoring Instead of Chasing Line Percentages

A simple rubric for a team includes:

- **Impact (I), 1–5:** 1 is minor inconvenience, 5 is monetary loss, severe data corruption, or outage of a critical service.
- **Likelihood (L), 1–5:** 1 is very rare in the current context, 5 is frequent or easily triggered.
- **Priority Score R = I × L:** from 1 to 25. Higher scores demand earlier remediation.

This is a **team-defined illustrative rubric**, not a Spring Modulith algorithm or standard. Document qualitative rationale: endpoint frequency, incident history, retry likelihood, recent churn, broker/database reliance, or consumer count. When data is missing, record `UNKNOWN` instead of defaulting to a low score.

A sample grouping scheme:

| Score R | Suggested Priority | Illustrative Handling Rule |
| --- | --- | --- |
| 15–25 | High | Must have a confirming test at the right layer and passing CI execution before accepting related changes |
| 8–14 | Medium | Add tests in the upcoming change cycle or track with explicit owner and due date |
| 1–7 | Low | Monitor, consider sampling/consolidated tests; raise priority if defect history shifts |

**Distinguish “needs verification” from “needs another test.”** If an existing integration test already proves post-commit outcomes reliably, there is no need to duplicate an identical test in another class. Conversely, a test asserting only HTTP 200 from a controller does not prove “duplicate orders cannot be created.”

## 3. Build a Risk Register and Find Evidence Gaps

The sample table below assumes the team inspected code and collected matching test results. Statuses in the last column **only illustrate how to record them**, not results executed inside this lesson.

| ID | Risk in `orders` | I | L | R | Required Evidence | Example Status |
| --- | --- | ---: | ---: | ---: | --- | --- |
| R-01 | Retrying same `requestId` creates two orders | 5 | 4 | **20** | API idempotency + data check | Verified |
| R-02 | `OrderConfirmed` fails to reach `shipping` after commit | 5 | 3 | **15** | Integration test publisher → consumer | **Gap** |
| R-03 | Invalid quantity accepted | 4 | 4 | **16** | `@ApplicationModuleTest` error path | Verified |
| R-04 | Confirmed state not durable after commit | 4 | 3 | **12** | Two-transaction DB test | Verified |
| R-05 | Repeated confirm publishes event twice | 4 | 3 | **12** | `PublishedEvents` verifies emit count | Verified |

Define status conventions clearly:

| Status | Meaning | Counts as Protected? |
| --- | --- | --- |
| **Gap** | No suitable test exists or no execution evidence exists | No |
| **Partial** | Test covers only part, environment misses key components, or error branches remain uncovered | No, until acceptance criteria are confirmed |
| **Verified** | Assertions match the risk, test passes in an appropriate environment, backed by an accepted run | Yes |
| **Regressed** | Test used to pass but now fails or is no longer executed | No |

A newly committed test in the repository **does not automatically become Verified**. Transition the status only after the test passes, assertions target the exact risk, and CI/jobs reproduce it reliably.

In the example, **R-02** is the top-priority gap even though four other tests are green: publishing an event does not mean the consumer handled it after commit. That is also why it needs an explicit owner and next action, such as “add an integration test with committed transactions and observable `shipping` state.”

## 4. Connect Each Risk to the Right Test Layer

A risk scenario should be verified at the **lowest layer that still observes the consequence to prevent**. Picking a test purely because it runs fast can yield false conclusions.

| Risk | Preferred Test Layer | What Must Be Observed | What This Test Cannot Confirm Alone |
| --- | --- | --- | --- |
| R-03 — invalid input | `@ApplicationModuleTest` or public service unit test | Exception/error outcome, input rejected | Data durability and commit |
| R-01 — retry creates duplicate | Module test + persistence assertion | Same ID, no extra record | Retries from external infra/brokers |
| R-04 — data after commit | Module test with DB, separate transactions | Accurate state readable from a fresh transaction | Untested isolation/concurrency rules |
| R-05 — duplicate event emit | Spring Modulith `PublishedEvents` | Type, payload, and count of published events | Consumer committed or succeeded |
| R-02 — post-commit consumer | Real integration test, consumer bootstrapped | Observable outcome in `shipping` after commit | Other failure modes not injected |
| Wrong dependency direction | JUnit calling `ApplicationModules.verify()` | API/cycle/allowed-dependency violations in static graph | Business logic, direct cross-schema SQL, broker runtime |

Add external API contract tests (HTTP/messaging) when callers live outside the application. **Line/branch coverage and mutation testing are supporting signals**: they hint at unexecuted code or weak assertions, yet never replace a risk register because they do not describe business consequences.

For high risks involving rollbacks, double charges, lost events, or data loss, a slower integration test is still worth running in the right pipeline stage.

## 5. Define the Public API to Anchor Risk Assertions

Use a simple contract for the `orders` module. The illustrative files below belong to the API package `com.acme.shop.orders`:

**`Orders.java`**

```java
package com.acme.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface Orders {

    UUID open(UUID requestId, String sku, int quantity);

    OrderView confirm(UUID orderId);

    Optional<OrderView> get(UUID orderId);
}
```

**`OrderStatus.java` and `OrderView.java`**

```java
package com.acme.shop.orders;

public enum OrderStatus {
    DRAFT, CONFIRMED
}
```

```java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderView(
        UUID orderId,
        String sku,
        int quantity,
        OrderStatus status
) {
}
```

**`OrderConfirmed.java`**

```java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderConfirmed(UUID orderId) {
}
```

The sample contract specifies:

1. `open(requestId, sku, quantity)` rejects `quantity <= 0` with `IllegalArgumentException`.
2. Calling `open` repeatedly with the **same request ID and same payload** must return the same order ID. Matching request IDs with differing payloads need a separate conflict rule.
3. `confirm(orderId)` transitions an order from `DRAFT` to `CONFIRMED`; repeated confirmation emits no extra event.
4. `get(orderId)` returns persisted state; other modules only need these public types.
5. Upon a successful transition, the module publishes one `OrderConfirmed`; post-commit handling by `shipping` is verified at the integration layer.

These interfaces/records are **illustrative contracts**. To run the tests below, the sample project needs a Spring bean implementing `Orders`, repositories/transactions, and an appropriate database setup. This lesson presents verification code and gap tracking without claiming tests run automatically without an implementation.

## 6. Prioritize `@ApplicationModuleTest` for R-01, R-03, and R-05

Place the JUnit 5 test in `src/test/java/com/acme/shop/orders/OrdersRiskTests.java` so Spring Modulith infers module scope from the test package.

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrdersRiskTests {

    @Autowired Orders orders;

    @Test
    void r01_sameRequestDoesNotCreateAnotherOrder() {
        UUID requestId = UUID.randomUUID();

        UUID first = orders.open(requestId, "SKU-01", 2);
        UUID retry = orders.open(requestId, "SKU-01", 2);

        assertThat(retry).isEqualTo(first);
        assertThat(orders.get(first)).contains(
                new OrderView(first, "SKU-01", 2, OrderStatus.DRAFT));
    }

    @Test
    void r03_rejectsInvalidQuantity() {
        assertThatThrownBy(() ->
                orders.open(UUID.randomUUID(), "SKU-01", 0))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void r05_confirmPublishesOneEventDespiteRetry(
            PublishedEvents events
    ) {
        UUID id = orders.open(
                UUID.randomUUID(), "SKU-01", 2);

        orders.confirm(id);
        orders.confirm(id);

        assertThat(events.ofType(OrderConfirmed.class)
                .matching(OrderConfirmed::orderId, id))
                .hasSize(1);
    }
}
```

**Actual evidence produced by these assertions:**

- R-01 checks idempotency via ID and the `get` API. If acceptance criteria also require **strictly one database row**, add a persistence assertion via an internal repository test or suitable SQL; do not claim row counts were proven from these two assertions alone.
- R-03 checks the contracted exception type. When assessing the risk “no data persisted after error,” add a database state or row-count assertion.
- R-05 verifies a single event was published even when `confirm` runs twice. `PublishedEvents` **does not test** that consumers succeeded and does not equal sending via a message broker.

In `@ApplicationModuleTest`, the default bootstrap mode targets the module under test. If it depends on external systems, use explicit fakes/test doubles for adapters or widen scope deliberately; never boot the entire context just to turn one test green.

**Action in the risk register:** mark R-01/R-03/R-05 as Verified only after executing the tests against a real implementation and adding missing evidence if the risk description demands more than current assertions check.

## 7. For R-04, Verify Durability After Commit

The scenario “confirmed yet state lost” must observe results from a **fresh transaction**; re-reading inside the same persistence context is too weak.

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@ApplicationModuleTest
class OrdersPersistenceRiskTests {

    @Autowired Orders orders;
    @Autowired PlatformTransactionManager transactionManager;

    @Test
    void r04_confirmedStateSurvivesCommit() {
        TransactionTemplate tx =
                new TransactionTemplate(transactionManager);

        UUID id = tx.execute(status ->
                orders.open(UUID.randomUUID(), "SKU-01", 2));

        assertThat(id).isNotNull();

        tx.executeWithoutResult(status -> orders.confirm(id));

        OrderView observed = tx.execute(status ->
                orders.get(id).orElseThrow());

        assertThat(observed.status())
                .isEqualTo(OrderStatus.CONFIRMED);
    }
}
```

The test **does not put `@Transactional` on the test class/method**. With a standard transaction manager, each `TransactionTemplate.execute(...)` opens and completes its own transaction when no outer transaction exists. That verifies data committed before being read back.

Configure a test DB isolated from production, run migrations/schemas, and use a real repository; `@ApplicationModuleTest` bootstraps the module, yet **does not supply a configured database automatically**. If a module has multiple transaction managers, select the exact manager governing the data under test.

R-04 is only closed once the test actually passes and reflects the system's storage rules. This test does not yet cover deadlocks, race conditions, connection-drop rollbacks, or read-replica lag; those risks need separate IDs if their impact is material.

## 8. R-02: Measure the Post-Commit Event Path to the Consumer

This is where coverage is easily overstated: `PublishedEvents` proves the publisher emitted `OrderConfirmed`, not that `shipping` received, handled, and persisted results **after commit**.

For a consumer designed with `@ApplicationModuleListener`, the integration test must:

1. Bootstrap both real publisher and consumer in one Spring Boot test context or appropriate integration setup.
2. Create and confirm an order via public APIs inside **genuinely committed** transactions.
3. Read results from a trustworthy API/query exposed by `shipping`.
4. If processing is asynchronous, await the condition with a timeout and fail if unmet; never use `Thread.sleep` as an assertion.
5. If retries are a risk, test consumer idempotency when the same event is redelivered.

Integration-oriented JUnit example, assuming the project exposes `ShipmentQuery` from `shipping` and includes Awaitility:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.acme.shop.orders.Orders;
import com.acme.shop.shipping.ShipmentQuery;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class OrdersShippingIntegrationTests {

    @Autowired Orders orders;
    @Autowired ShipmentQuery shipments;
    @Autowired PlatformTransactionManager transactionManager;

    @Test
    void r02_shippingObservesConfirmationAfterCommit() {
        TransactionTemplate tx =
                new TransactionTemplate(transactionManager);

        UUID id = tx.execute(status ->
                orders.open(UUID.randomUUID(), "SKU-01", 2));

        tx.executeWithoutResult(status -> orders.confirm(id));

        await().atMost(Duration.ofSeconds(10))
                .untilAsserted(() ->
                        assertThat(shipments.requestCount(id))
                                .isEqualTo(1));
    }
}
```

`ShipmentQuery.requestCount(UUID)` in this example is an **illustrative contract that must exist in the sample application**. If the consumer sends messages to an external broker, the test must start/test the matching broker or adapter; `@SpringBootTest` alone does not guarantee that infrastructure works.

Avoid wrapping the whole test in `@Transactional` because rolling back can prevent after-commit listeners from firing. For duplicate delivery risks, run an additional test simulating *at-least-once delivery* and assert `requestCount(id) == 1` after repeated deliveries.

**R-02 remains a Gap** until the environment, real consumer, and post-commit assertions have been verified. Writing a test skeleton in documentation is not enough to transition its status.

## 9. Do Not Forget Architectural Boundary Risks

The runtime risks above do not guarantee dependency directions stay clean. A change might leave order outcomes intact while letting `shipping` import `orders.internal.OrderRepository`, creating coupling that becomes hard to test later.

Use a dedicated JUnit test:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void rejectsInvalidModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the root Spring Boot class in the example. `ApplicationModules.verify()` verifies architectural rules supported by Spring Modulith, including **dependency cycles**, module API access, and declared dependency restrictions. It inspects the static graph of discovered application modules; it does not automatically observe runtime coupling via raw SQL, reflection, or message brokers.

In legacy apps, this global test may fail due to **pre-existing violations unrelated** to the current change. In that case, establish an evidenced baseline, assign owners, and schedule remediation for each violation. Never interpret a failing `verify()` as every module being broken, and never claim the architecture quality gate passes while unresolved cycles remain.

Add a dedicated row in the risk register:

| ID | Architectural Risk | Evidence | Closing Condition |
| --- | --- | --- | --- |
| R-ARCH-01 | Caller accesses `orders.internal` | `ApplicationModules.verify()` + offending import location | Caller uses only valid APIs and the architecture test passes once global baseline is resolved |

`@ApplicationModule(allowedDependencies = ...)` can tighten allowed module dependencies, yet **does not delete existing cycles**. Passing business tests never replace boundary verification.

## 10. Track Risk-Weighted Coverage and Set Quality Gates

Reports should present **two layers of results**: per-gap status and a priority-guiding summary. Line coverage percentages stand separately because they measure something else.

Using section 2's rubric, you can compute:

\[
\text{Risk-weighted verified coverage}
= \frac{\sum R_i \text{ of Verified scenarios}}
{\sum R_i \text{ of all in-scope scenarios}} \times 100\%.
\]

From section 3's sample table: total weight is `20 + 15 + 16 + 12 + 12 = 75`; the four risks illustrated as Verified sum to `20 + 16 + 12 + 12 = 60`. Thus risk-weighted coverage is **60/75 = 80%**.

**80% does not mean passing.** R-02 scores 15 and lacks an integration test; a quality gate can stipulate “zero Gap or Regressed items with R ≥ 15 in recently modified flows.” That threshold is also a team-illustrative policy, not a built-in Spring Modulith rule.

For the gap tracker to drive decisions, each row should maintain at minimum:

- `riskId`, `module`, `scenario`, `impact`, `likelihood`, `score`;
- `testId` or test path/JUnit method, **what the assertion proves**;
- `state`: Gap / Partial / Verified / Regressed;
- `evidence`: link to CI job, commit, run result, test environment, and verification date;
- `owner`, `nextAction`, `dueDate` for any non-Verified status.

When a test is disabled, persistently flaky, run only manually, or altered so assertions no longer verify the risk, revert its status to Partial/Regressed; **never preserve a pretty percentage on reports**. When adding new features, data, or consumers, update the risk register before assuming existing coverage suffices.

Sample quality gate commands for Maven, using class names from this lesson:

```bash
./mvnw -B -Dtest=OrdersRiskTests,OrdersPersistenceRiskTests test
./mvnw -B -Dtest=OrdersShippingIntegrationTests test
./mvnw -B -Dtest=ModuleArchitectureTests test
```

These commands are templates; run with your project's actual build tool, dependencies, database, and test broker. In real CI, JUnit results check **test pass/fail**; enforcing “all R ≥ 15 are Verified” only takes effect if the team adds a step reading/reconciling the risk register. Never assume Maven infers risk levels from method names.

Prioritize fast feedback: module tests on every pull request, integration tests sized to risk and infrastructure, and architecture verification once the global baseline is green. If the baseline is currently red, document it explicitly for remediation and promote the gate back to mandatory; never mask reality by deleting tests.

## 11. Gap Review Checklist and Hands-On Exercise

Use this checklist when reviewing changes affecting application modules:

- [ ] Every critical business flow is expressed by condition, action, outcome, and failure consequence.
- [ ] Owners and evidence back Impact/Likelihood scores; “unknown” never defaults to low risk.
- [ ] Test layer matches the consequence: API, post-commit DB, event publisher, consumer integration, or architecture boundary.
- [ ] High-scoring risks have tests with strong assertions that **actually pass** in a representative environment.
- [ ] `PublishedEvents` confirms the publisher; post-commit listeners/consumers have separate evidence where risk requires it.
- [ ] Persistence tests separate transaction boundaries; never accidentally inspect uncommitted data.
- [ ] Retries, duplicate requests, duplicate events, rollbacks, and concurrency anomalies are covered when consequences are significant.
- [ ] `ApplicationModules.verify()` has clear results/baselines; no out-of-API imports or new dependency cycles are ignored.
- [ ] The risk register tracks `Gap/Partial/Verified/Regressed`, test ID, CI evidence, owner, and next action.
- [ ] Aggregate coverage never hides open high risks; quality gate conditions are enforceable and reflect real runs.

**45–60 minute hands-on exercise:** on a Spring Modulith application with an `orders` module, define at least five risks with Impact/Likelihood and evidence; pick the two highest-scoring Gaps. Write one `@ApplicationModuleTest` locking down idempotency or validation and one DB/event test matching the risk tier. Execute tests against real code, attach CI links, and update each row's status. Finally, run `ApplicationModules.verify()`, log any remaining global violations, and recalculate risk-weighted coverage.

**Acceptance criteria:** the risk register clearly shows **which gaps come first, who owns them, which tests provide evidence, and what conditions close each gap**. Coverage reporting prevents business bugs and illegal dependencies from returning, rather than merely inflating a dashboard percentage.
