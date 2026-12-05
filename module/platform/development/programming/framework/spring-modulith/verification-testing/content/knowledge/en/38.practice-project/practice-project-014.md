# Practice Project: Assessing the Remaining Limitations of a Verification Suite

A Spring Modulith verification suite can run green in CI and still let bugs slip through: calling another module via reflection, a consumer processing duplicate events, queries failing only on PostgreSQL, or a listener failing after the business transaction already committed. This practice exercise puts you in the role of assessing **residual risk** after the team has `ApplicationModules.verify()`, `@ApplicationModuleTest` tests, and several integration tests. Your task is to measure the fault-detection power of the existing verification suite, add high-value probes, and document limitations that cannot yet be closed.

The scope belongs to **SPRING_MODULITH_VERIFICATION_TESTING**: verifying architectural boundaries, dependency rules, module tests, events, databases, and CI quality gates. Because this is a final project assessment, we skip spending time rebuilding introductory module or JUnit examples.

**Assumptions used consistently across the illustrative snippets:** the Spring Boot application has root class `com.acme.shop.ShopApplication`; the `checkout` module provides `CheckoutService.submit(UUID orderId)` and emits `OrderPlaced(UUID orderId)`; the `billing` module has `InvoiceEventHandler.on(OrderPlaced)` calling `InvoiceService.ensureCreatedFor(UUID)` and `InvoiceRepository.countByOrderId(UUID)`. These business classes are **assumed lab contracts**, not built-in Spring Modulith APIs. When practicing on another codebase, map the names and prepare valid order fixtures before calling `submit`. Common domain and AssertJ imports are shown explicitly in relevant examples.

## 1. Locking Down Assessment Questions and Output Criteria

Frame questions falsifiably: **"If bug X occurs, which check turns red, and what evidence proves it turned red for the exact cause?"** Reject "covered" claims based merely on a test's name or high line-coverage percentages.

Deliverables to submit: (1) inventory of existing verification checks and baseline logs, (2) a limitations matrix with likelihood and impact, (3) at least three intentional fault-injecting *negative probes*, (4) targeted tests strengthening key gaps, (5) quality gate configuration alongside an open-risks report. Each finding needs an `ID`, description of the potential failure, affected component, proving test, priority, and owner.

Three evidence states defined:

| State | Condition Permitted for Recording |
| --- | --- |
| **Catches the bug** | Bug was reproduced, test failed with matching assertion/violation, bug reverted, and test turned green again. |
| **Happy path verified** | Test is green in a specific environment, yet has **not** been proven to turn red when behavior breaks. |
| **Unverified** | No test exists, not run against real dependencies, or logs/evidence were not preserved. |

## 2. Locking the Baseline and Mapping Existing Checks

Capture the commit SHA, JDK, Spring Boot/Modulith versions, profiles, database engine, parallel execution settings, and CI commands as a reproducible baseline. Run the project's exact test suite, save JUnit XMLs and error logs; never infer "pass" from a CI job exiting without running any tests. Cross-check `tests`, `failures`, `errors`, and `skipped` between reports and expected counts.

Inventory tests by *detection target*, not filename:

| Verification Layer | Evidence Sought | Open Questions Remaining |
| --- | --- | --- |
| `ApplicationModules.verify()` | Detects dependency cycles, unexposed type access, `allowedDependencies` violations | Are there dynamic calls, reflection, or dependencies outside Java code? |
| `@ApplicationModuleTest(STANDALONE)` | Internal rules and bean wiring within a module | Do mocks or replacement beans mask bugs when running alongside real modules? |
| `DIRECT_DEPENDENCIES` / `ALL_DEPENDENCIES` | Wiring of bootstrapped dependent modules | Are consumers that only listen to runtime events instantiated in test scope? |
| Event emission / consumption tests | Event contracts and listeners actually running | Failures on retry, lost events, duplicates, out-of-order delivery, or tx rollback? |
| Repository / database tests | Data invariants, migrations, transactions | Is H2 used instead of the real operational SQL dialect? |
| End-to-end / contract / CI | Interactions over HTTP, brokers, external dependencies | Stable under latency, outages, and changing environment configs? |

Sample baseline table: `ARCH-01` has 1 green architecture test; `EVT-02` has a green event-emission test yet no `billing` side-effect test; `DB-03` runs only on H2; `OPS-04` has no redelivery test on the consumer. This is only an **inventory template**, not measurements from a specific project.

## 3. Bounding What Each Tool Actually Proves

`ApplicationModules.verify()` analyzes module structure from types/packages and declared rules; it does not prove payment semantics, broker message existence, or how many times a consumer succeeds. `@ApplicationModuleTest` supports module-scoped booting, yet different bootstrap modes create different observation boundaries. A `Scenario` observing an emitted event does not automatically guarantee the consumer's transaction committed cleanly.

Classify blind spots into four buckets to avoid picking the wrong test type:

1. **Outside the static dependency graph:** reflection, `Class.forName`, dynamically loaded code, REST clients calling other services/modules, SQL querying another module's tables directly.
2. **Outside test bootstrap scope:** mocked beans, unbooted modules, listeners registered only in another profile, conditional wiring.
3. **Outside the happy path:** timeouts, redeliveries, pre/post-commit crashes, concurrency, and dirty data.
4. **Outside the test environment:** migrations, DB permissions, brokers, message schemas, secrets config, deployment timing, and CI filters skipping tests.

For each blind spot, write two separate sentences: **what the current test proves** and **what it does not yet prove**. Expand coverage only when new tests target the second sentence directly.

## 4. Re-Verifying Architectural Boundaries with Negative Probes

Place the structural check at the application root, independent of booting a Spring context or database. This is a real assertion-backed JUnit 5 test, well suited to run early in CI:

```java
package com.acme.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;

@Tag("architecture")
class ModuleArchitectureTest {

    @Test
    void obeysDeclaredModuleBoundaries() {
        assertDoesNotThrow(() ->
                ApplicationModules.of(ShopApplication.class).verify());
    }
}
```

If `checkout` may use only `billing`'s public API, declare the constraint in `checkout/package-info.java` and the interface in `billing/api/package-info.java` as follows (two examples for existing packages):

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "billing::api")
package com.acme.shop.checkout;
```

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.billing.api;
```

Intentionally have a `checkout` class import a **`public` class** inside `com.acme.shop.billing.internal` and call it. If the code compiles yet `ModuleArchitectureTest` does not turn red, check module detection, root package, module names, and whether that class sits inside a named interface. After capturing logs, revert the edit and confirm the test turns green. Never use a package-private class for this probe, because the compiler blocks it first and prevents evaluating Modulith.

Document the limitation: even when that probe succeeds, `Class.forName("...")`, HTTP/gRPC, and SQL cannot be considered verified by the type graph. Those paths need supplementary rules (such as ArchUnit conventions) or real integration tests at the integration boundary.

## 5. Re-Evaluating Module Slice Reliability

A `STANDALONE` test can prove internal policies work yet cannot prove `checkout` runs against real `billing` or `catalog` dependencies. Compare at least two bootstrap levels and intentionally break a dependency in an isolated probe.

```java
package com.acme.shop.checkout;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

import static org.assertj.core.api.Assertions.assertThat;

@Tag("module")
@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
class CheckoutStandaloneTest {

    @Autowired CheckoutPolicy checkoutPolicy;

    @Test
    void rejectsNonPositiveQuantity() {
        assertThat(checkoutPolicy.canOrder(0)).isFalse();
        assertThat(checkoutPolicy.canOrder(-1)).isFalse();
    }
}
```

`CheckoutPolicy.canOrder(int)` is a lab-assumed policy to be implemented in the learner's module. This test holds two rule assertions, yet observes only that slice's beans. Add another test with `@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)` to exercise **real dependencies** declared by `checkout`; assertions must measure business results, such as quotes from `catalog`, rather than just `assertThat(service).isNotNull()`. If a rule flows via events to a module that **`checkout` does not directly depend on**, `DIRECT_DEPENDENCIES` does not guarantee that consumer is present: use a full-app integration test for that path.

Negative probe: on a temporary branch, break a required bean or adapter configuration in the CI profile; confirm the wiring/behavior test turns red. Document cases where `STANDALONE` stays green while full integration turns red: that demonstrates **slice observation limits**, not a broken test.

## 6. Distinguishing "Event Published" from "Business Operation Completed"

First, use `Scenario` to verify the source module emits the exact event type with a traceable correlation key:

```java
package com.acme.shop.checkout;

import java.util.UUID;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@Tag("event")
@ApplicationModuleTest
class CheckoutEventContractTest {

    @Autowired CheckoutService checkout;

    @Test
    void emitsOrderPlacedWithCorrectId(Scenario scenario) {
        UUID orderId = UUID.randomUUID();
        // The lab fixture has created a valid order with this ID.
        scenario.stimulate(() -> checkout.submit(orderId))
                .andWaitForEventOfType(OrderPlaced.class)
                .matching(event -> event.orderId().equals(orderId))
                .toArrive();
    }
}
```

This is evidence of **the event being observed** in the test, insufficient to claim an invoice was persisted. If business rules expect a listener in `billing` to update its repository, add an integration test along the real execution path. The example below uses Awaitility (`org.awaitility:awaitility`) to wait on asynchronous effects and assert durable state:

```java
package com.acme.shop;

import java.time.Duration;
import java.util.UUID;
import com.acme.shop.billing.InvoiceRepository;
import com.acme.shop.checkout.CheckoutService;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@Tag("integration")
@SpringBootTest
class CheckoutBillingFlowTest {

    @Autowired CheckoutService checkout;
    @Autowired InvoiceRepository invoices;

    @Test
    void persistsOneInvoiceAfterOrderPlaced() {
        UUID orderId = UUID.randomUUID();
        // Fixture creates a valid order; test omits @Transactional.
        checkout.submit(orderId);

        await().atMost(Duration.ofSeconds(10))
                .untilAsserted(() -> assertThat(
                        invoices.countByOrderId(orderId)).isEqualTo(1L));
    }
}
```

This full-context test must genuinely instantiate the consumer and use the production listener configuration. Asserting `countByOrderId == 1` proves the expected effect existed at check time; **it does not rule out** a late duplicate execution. Per-test `UUID` values isolate stale data. Never substitute timeouts for business completion criteria; wait only on expected state. To prove no duplication happens, explicitly test reprocessing after two runs complete as in section 7. If a listener calls an external service, use contract tests or a real integration environment for that endpoint rather than treating an in-memory event as completing external transactions.

## 7. Assessing Transactions, Redelivery, and Idempotency

A test annotated with `@Transactional` can roll back all changes afterward and accidentally hide **after-commit** event-emission issues. Test the path without wrapping the test method in a transaction, letting transactions live on application services/listeners, and verify durable effects. Distinguish at least three failure points: before saving the event publication, after saving yet before the consumer finishes, and after the side effect yet before marking the publication complete.

If a consumer can receive `OrderPlaced` again, the same event must not create two invoices. In this example, `InvoiceEventHandler` delegates to `InvoiceService.ensureCreatedFor(UUID)`; the test calls the service synchronously twice to isolate the idempotency invariant, because invoking an `@ApplicationModuleListener` directly may still go through an async proxy. Add tests with the publication registry or a real broker to verify redelivery mechanics:

```java
package com.acme.shop.billing;

import java.util.UUID;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@Tag("integration")
@SpringBootTest
class InvoiceIdempotencyTest {

    @Autowired InvoiceService invoiceService;
    @Autowired InvoiceRepository invoices;

    @Test
    void duplicateDeliveryMustNotCreateTwoInvoices() {
        UUID orderId = UUID.randomUUID();
        invoiceService.ensureCreatedFor(orderId);
        invoiceService.ensureCreatedFor(orderId);

        assertThat(invoices.countByOrderId(orderId)).isEqualTo(1L);
    }
}
```

The prerequisite is that the service has a way to identify the same business operation (e.g., unique constraint on `order_id` and safe duplicate handling). Calling the service directly as above **only** tests service-level deduplication and transactions, not listener scheduling or retries. In a dedicated runtime test, inject a controlled failure on the first attempt, recover the consumer, replay, and check the final state; do not demand `exactly once` from message delivery when the app guarantees only *at least once*. Inspect the event publication registry matching your configured storage and version to distinguish **incomplete publications** from **committed side effects**.

## 8. Aligning Persistence with Operational Conditions

If production uses PostgreSQL while tests run only on H2, a green badge leaves discrepancies unverified across SQL syntax, locking, unique constraints, JSON types, and migrations. Testcontainers runs the real database engine; Spring Boot 3.1+ provides `@ServiceConnection` to inject connection details into the context.

```java
package com.acme.shop;

import java.util.UUID;
import com.acme.shop.billing.InvoiceRepository;
import com.acme.shop.billing.InvoiceService;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Tag("database")
@Testcontainers
@SpringBootTest
class InvoicePostgresTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16");

    @Autowired InvoiceService invoiceService;
    @Autowired InvoiceRepository invoices;

    @Test
    void invoiceSurvivesRealDatabaseCommit() {
        UUID orderId = UUID.randomUUID();
        invoiceService.ensureCreatedFor(orderId); // service manages its own transaction

        assertThat(invoices.countByOrderId(orderId)).isEqualTo(1L);
    }
}
```

Here `InvoiceService.ensureCreatedFor(UUID)` is a lab-assumed API; replace it with your real application service. To validate migrations, boot an empty container, let Flyway/Liquibase run **the exact production scripts**, and run insert/read/constraint tests against the real tables. Never use `ddl-auto=create` instead of migrations in that check. For data requiring real commits, avoid `@Transactional` on tests; clean up by test keys or use isolated containers. If the database runs async projections, use Awaitility as in section 6 and document the wait bound.

Outputs for this section: engine/version executed, migration version, evidence of constraints enforced by the real DB, and bug classes that would slip through if you kept using an in-memory fake database.

## 9. What Still Falls Outside Spring Modulith Verification?

For HTTP/gRPC interfaces, brokers, batch jobs, or external identity systems, add contract checks at **the real integration boundary**. For example, altering a required message field on the consumer side must turn schema/consumer contract tests red; returning `429` or timing out instead of `200` must trigger the intended retry/circuit-breaker policy. Use WireMock, MockWebServer, broker containers, or an appropriate staging environment instead of a mock hardcoding success.

Evaluate these dimensions using a "scenario → test → assertion → remaining blind spot" table:

| Scenario | Meaningful Assertion | Limitation Still to Record |
| --- | --- | --- |
| Downstream HTTP timeout | Call has a deadline; order status does not erroneously flip to completed | DNS/TLS/routing in real deployment networks |
| Duplicate / out-of-order broker messages | One invoice per order; state never regresses | Partitions/rebalances and high load in production |
| Consumer crash after side effect | Retry converges to exact final state without duplicating data | Monitoring/replay capabilities under split infrastructure |
| Wrong DB role/permissions | Startup/migration test fails under least-privilege credentials | Production grant policies may differ |
| Client drops required field | Contract test returns 4xx or explicit schema failure | Legacy client versions outside test scope |

Never mark a risk closed merely because part of it was mocked. For every external dependency, state the environment and versions tested, failure behaviors actively triggered, and what cannot be reproduced in CI.

## 10. Measuring *Bug-Catching Power* with Negative Probes

Run negative probes on a temporary branch/worktree in sequence: (1) save green baseline, (2) introduce **one** intentional fault, (3) run the exact test/gate expected to catch it, (4) preserve failure logs and assertions, (5) revert the fault, (6) confirm green again. Never merge fault-inducing code and never bundle multiple edits into one probe: if a test turns red, you would not know which cause was actually caught.

| Probe | Intentional Edit | Expected Outcome | Investigate If Still Green |
| --- | --- | --- | --- |
| `P-ARCH` | Add direct import into `billing.internal` from `checkout` | `ApplicationModules.verify()` reports dependency violation | Root package, allowed dependencies, named interface, test filters |
| `P-EVENT` | Alter correlation ID or omit `OrderPlaced` | `CheckoutEventContractTest` turns red | Did test exercise the code path and match the right ID? |
| `P-CONSUMER` | Remove invoice save in listener | `CheckoutBillingFlowTest` times out and turns red | Is listener in context? Using real repository? |
| `P-REDELIVERY` | Remove duplicate check in `InvoiceService` | `InvoiceIdempotencyTest` gets count ≠ 1 | Did a DB unique constraint stop it first; which layer is the test asserting? |
| `P-DB` | Temporarily drop migration creating required index/constraint | Migration/constraint integration test turns red | Does test use real migrations and PostgreSQL? |

**Trap to note:** a test can turn red due to a compile error, a container failing to start, or missing secrets. That is not evidence that the probe was caught at the business layer. Match the exception/cause against the planted bug; fix environment issues and re-run as needed. For `P-REDELIVERY`, if a unique constraint blocks duplicates while the listener throws an exception causing infinite retries, the count invariant holds yet business behavior fails: add an assertion that retries/duplicates are handled or skipped safely.

## 11. Establishing the Quality Gate and Writing the Open-Limitations Report

Order gates by cost and feedback speed: **architecture/pure JUnit → module slice → event/DB integration → contract and infrastructure fault testing**. Run the same test filters locally and in CI; if separating `@Tag` groups, ensure at least one mandatory pipeline covers every critical tag. The GitHub Actions template below must match your repository's JDK, wrapper, caches, and container runtime:

```yaml
name: modulith-verification
on: [push, pull_request]
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Run architecture, module and integration tests
        run: ./gradlew test --no-daemon
      - name: Keep JUnit evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-results
          path: '**/build/test-results/test/*.xml'
```

A quality gate is effective only when the job is a **required check**, never skips integration tests via profiles/filters, fails on any test failure, and preserves paths to logs/JUnit XMLs. If integration tests need Docker while a runner lacks support, upgrade the runner infrastructure or explicitly document the gap — never quietly `@Disabled` tests to stay green.

Build the final report using a one-row-per-limitation template:

| ID | Failure Scenario and Impact | Existing Evidence | Priority | Decision and Owner |
| --- | --- | --- | --- | --- |
| `G-01` | Reflection invokes an `internal` class, potentially breaching module boundaries | Static verify misses string-based lookups; no probe yet | P1 | Add rule/scan at object-creation sites; module architect |
| `G-02` | Invoice duplicated on event redelivery | `P-REDELIVERY` and JUnit XML; runtime retry still needs verification | P0 | Test registry/broker + unique constraint; `billing` module owner |
| `G-03` | Production migration incompatible with SQL | PostgreSQL test with/without running real migrations | P0/P1 by data | Lock migration tests into CI; persistence owner |

Rank by real-world consequence and likelihood: **P0** for data loss, financial errors, or breachable mandatory boundaries; **P1** for major business/integration regressions; **P2** for lower-impact risks with monitoring and recovery paths. Every open risk needs an owner, acceptance rationale, mitigation, and review date. Never declare "zero limitations left," because by nature a verification suite reduces risk only within the bounds actually tested.

**Practice project completion criteria:** the matrix describes at least six real gaps; at least three negative probes injected faults and were reverted with two-way logs; assertions cover both events **and** side effects; one transaction/idempotency check and one production-engine database test exist; CI archives results and blocks pull requests when required tests turn red; and the report separates proven guarantees, happy-path-only passes, and open risks. A reviewer should be able to look up any gap ID and immediately locate the corresponding test, log, and remediation decision.
