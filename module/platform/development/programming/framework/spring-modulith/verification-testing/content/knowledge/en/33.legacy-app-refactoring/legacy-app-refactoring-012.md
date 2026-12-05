# Measuring the Benefits of Verification After Refactoring

In the **Refactoring an existing app** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**, the question to answer after splitting a legacy application into application modules is: **what evidence of improvement does verification provide, and what does that evidence cost?** A "green build" is only a single point-in-time observation. To conclude that refactoring succeeded, compare dependency structure, regression detection capability, behavioral preservation, CI feedback speed, and escaped-defect risk against a consistent baseline.

This practice uses Spring Modulith to verify boundaries with `ApplicationModules.verify()`, `@ApplicationModuleTest` to protect module contracts, risk-based event/database/integration tests, and CI quality gates. The focus is on **designing trustworthy before/after measurements**; this is not a re-introduction to annotations or basic test writing.

## 1. Turn refactoring goals into testable hypotheses

Suppose a legacy retail app had `orders` calling `inventory`'s internal repository directly, cyclic package dependencies, and integration tests forced to boot nearly the entire app. The team replaces these links with `inventory`'s public API and inter-module events.

Before editing code, write down explicit hypotheses and confirmation signals:

| Hypothesis | Before/after evidence | Evaluation criterion |
| --- | --- | --- |
| H1: Reduce boundary-violating dependencies | Count of internal API reference sites, dependency cycles, `verify()` outcome | Zero violations under the same ruleset |
| H2: Preserve intended behavior | Same inputs, outputs, events, final DB state, and exceptions across canonical scenarios | Zero deltas beyond approved business changes |
| H3: Catch new faults more reliably | Share of intentionally seeded faults caught by tests/gates | Architecture gate and regression tests catch their assigned fault classes |
| H4: Deliver more actionable technical feedback | Time to actionable failure, test stability, operational cost | Earlier detection at acceptable CI cost |
| H5: Shrink change blast radius | Modules and files modified for an equivalent requirement | Downward trend across comparable changes |

`ApplicationModules.verify()` flipping from **fail** to **pass** is direct evidence for H1, yet it proves neither H2–H5. Likewise, higher line coverage only proves more code executed; it does not prove cleaner module boundaries.

**Define "benefit"** around the refactoring's goals: cutting dangerous coupling, enabling independent changes, and reducing the odds of regressions reaching production. Not every metric needs to improve immediately: CI may take slightly longer once real DB tests are added in exchange for catching faults earlier.

## 2. Lock the baseline before touching legacy code

Before/after comparisons are meaningful only when **measurement samples and definitions stay constant**. Record two immutable revision checkpoints, for example:

~~~text
baseline_revision: <commit-before-refactor>
candidate_revision: <commit-after-refactor>
java_runtime: same-major-version
spring_modulith_version: same-version-for-comparison
ci_runner: same-machine-class
test_scenarios: same-acceptance-suite-v1
architecture_rules: same-ruleset-v1
database_seed: same-fixture-and-migration-state
~~~

Values above are **metadata placeholders**—replace them with real repository values. For a fair comparison:

1. Keep the same JDK, Spring Modulith/ArchUnit versions, Gradle, and CI settings when comparing **two code states**. If dependencies must be upgraded during refactoring, record that as a confounding variable and run isolated measurements when possible.
2. Freeze the acceptance scenario set: scenario IDs, inputs, outputs, post-commit data, and expected events. Add scenarios only when business requirements genuinely change, and separate **legacy scenarios** from **new scenarios** in reports.
3. Define how "violations" are counted: forbidden dependency edges, classes referencing internal packages, dependency cycles, or failing rules; these are different units.
4. Execute the new gates against the **before** revision using the same verification config for a comparable baseline; a failing architecture test is meaningful baseline data, not a reason to skip recording.
5. Measure CI duration across multiple runs and store distributions rather than the single fastest run; separate dependency downloads, build, tests, database startup, and artifact uploads.

**Common trap:** having zero architecture tests before refactoring, adding one afterward, and reporting "errors went from 0 to 0." "Unmeasured" must be recorded as **no data**, never encoded as zero.

## 3. Measure reduction in invalid dependencies with `ApplicationModules`

Place an architecture test in the application's root package. For instance, `ShopApplication` sits in `com.example.shop`, while `orders` and `inventory` are direct module packages underneath it:

~~~java
// src/test/java/com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    @Tag("architecture")
    void respectsApplicationModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` validates Spring Modulith structural rules, including valid module API access, absence of dependency cycles, and constraints declared in the module model. If post-refactoring code still touches internal packages directly, the test must fail and the quality gate must block.

Example of a legacy dependency that compiles in Java yet violates boundaries:

~~~java
// BEFORE: com.example.shop.orders.CheckoutService
package com.example.shop.orders;

import com.example.shop.inventory.internal.StockJpaRepository;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final StockJpaRepository stocks;

    public CheckoutService(StockJpaRepository stocks) {
        this.stocks = stocks;
    }
}
~~~

This example **assumes `StockJpaRepository` is `public`** inside `inventory.internal` so Java allows the import; concrete repository members are not needed here. After refactoring, `orders` depends solely on a public contract:

~~~java
// com/example/shop/inventory/StockAvailability.java
package com.example.shop.inventory;

@FunctionalInterface
public interface StockAvailability {
    boolean available(String sku, int quantity);
}
~~~

~~~java
// AFTER: com/example/shop/orders/CheckoutService.java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final StockAvailability stocks;

    public CheckoutService(StockAvailability stocks) {
        this.stocks = stocks;
    }

    public boolean canCheckout(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        return stocks.available(sku, quantity);
    }
}
~~~

A bean implementing `StockAvailability` lives in `inventory` or `inventory.internal`, while `orders` knows nothing about persistence details. To restrict `orders` to depend **only** on `inventory`, add `com/example/shop/orders/package-info.java`:

~~~java
@ApplicationModule(allowedDependencies = "inventory")
package com.example.shop.orders;

import org.springframework.modulith.ApplicationModule;
~~~

**Proper reporting:** `verify()` is a **pass/fail** check, not a pre-packaged counter reporting "7 architecture errors." To track violation counts, apply one consistently defined counting method (such as exporting source→target edge pairs from dependency analysis or counting distinct rule violations from structured reports) with consistent deduplication. Never infer counts from an exception message or log line count.

## 4. Prove gates genuinely catch violations with negative controls

An always-green gate can result from skipped tests, wrong root package, forbidden types accidentally sitting outside module scope, or misconfigured tasks. Measure **detection capability** via controlled faults on a test branch:

| Seeded fault | Expected outcome | Evidence |
| --- | --- | --- |
| `orders` holds a field of a public type in `inventory.internal` | `ModuleArchitectureTests` fails | JUnit failure naming the illegal dependency |
| Create `orders ↔ inventory` cycle via public types | Architecture check fails | Report/stack trace showing dependency cycle |
| Call API of module outside `allowedDependencies` | Verification fails | Allowed-dependency rule triggers |
| Alter public event payload or drop event | Contract/event test fails | Payload mismatch or missing event assertion |
| Drop rollback or reservation release | DB/integration test fails | Wrong persisted state or side effect |

For the first fault, **create an actual bytecode reference**, such as a field or call to the internal type. An unused `import` line can be stripped by the compiler and is unreliable dependency evidence. Inject faults on a temporary branch, run the gate, record results, and **remove the faults before integrating code**.

Define the negative-control detection rate:

~~~text
detected_seeded_faults / total_seeded_faults
~~~

If 5 independent faults are seeded and gates catch 4, the rate is `4/5 = 80%` on **the seeded fault set**, not a guarantee of catching 80% of all future bugs. Evaluate **false positives** separately: legitimate changes blocked by overly tight rules also degrade verification effectiveness.

## 5. Measure behavioral preservation with golden scenarios and `@ApplicationModuleTest`

Sound architectural refactoring must preserve every business contract meant to stay intact. Before altering dependencies, build **golden scenarios** from legacy flows: inputs, return values, exceptions, events, post-commit data, and related module state. For example:

| Scenario ID | Behavior to preserve | Before/after comparison point |
| --- | --- | --- |
| `O-01` | Sufficient stock, valid order | Order creation result; one valid reservation |
| `O-02` | Insufficient stock | Error/rejection matches contract; no confirmed order created |
| `O-03` | Cancel after reserving stock | Cancelled status; stock returned once |
| `O-04` | Mid-transaction failure | Proper rollback/compensation; no false success event emitted |
| `O-05` | Duplicate event | Idempotent result per agreed contract |

Once module boundaries exist, test contracts at the **module** level via tests inside that module's package. Minimal example of an event publication promised by `orders`:

~~~java
// src/main/java/com/example/shop/orders/OrderConfirmed.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderConfirmed(UUID orderId) {
}
~~~

~~~java
// src/main/java/com/example/shop/orders/OrderConfirmation.java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderConfirmation {

    private final ApplicationEventPublisher events;

    public OrderConfirmation(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void confirm(UUID orderId, boolean stockReserved) {
        if (!stockReserved) {
            throw new IllegalStateException("Stock not reserved");
        }
        events.publishEvent(new OrderConfirmed(orderId));
    }
}
~~~

~~~java
// src/test/java/com/example/shop/orders/OrderConfirmationModuleTests.java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

@ApplicationModuleTest
@RecordApplicationEvents
class OrderConfirmationModuleTests {

    @Autowired
    OrderConfirmation confirmation;

    @Autowired
    ApplicationEvents recordedEvents;

    @Test
    void confirmsByPublishingExactlyOneEvent() {
        UUID orderId = UUID.randomUUID();

        confirmation.confirm(orderId, true);

        assertEquals(1L, recordedEvents.stream(OrderConfirmed.class)
                .filter(event -> event.orderId().equals(orderId))
                .count());
    }

    @Test
    void refusesConfirmationWithoutReservation() {
        UUID orderId = UUID.randomUUID();

        assertThrows(IllegalStateException.class,
                () -> confirmation.confirm(orderId, false));
        assertEquals(0L, recordedEvents.stream(OrderConfirmed.class)
                .filter(event -> event.orderId().equals(orderId))
                .count());
    }
}
~~~

This provides evidence of **publication inside the test context**; it does not prove post-commit listener execution, DB state, or exactly-once delivery across messaging infrastructure. To measure scenarios `O-03`–`O-05`, run integration tests with a real DB/transactions, actual consumers, and observable commit points. With `@TransactionalEventListener(phase = AFTER_COMMIT)`, auto-rolling-back tests produce no evidence of post-commit listeners.

**Result analysis:** mark each scenario `PASS_BEFORE`, `PASS_AFTER`, and `PARITY`. If a requirement changed intentionally, mark it `APPROVED_CHANGE` and compare against the new contract rather than counting it as a regression. Line coverage never replaces an acceptance scenario list.

## 6. Measure boundary protection effectiveness across real changes

Post-refactoring, observe pull requests of comparable scope to evaluate change blast radius:

- **Modules touched per change:** count of application modules whose production code changed for a feature/bug fix; separate pure formatting/rename changesets.
- **Cross-module files touched:** count of files outside the feature-owning module modified due to implementation coupling.
- **Public contract changes:** count of public API changes requiring caller updates; distinguish versioned/compatible evolution from breaking changes.
- **Boundary-violation recurrence:** count of PRs caught by gates for internal accesses or cycles, relative to relevant PRs.
- **Review/rework effort:** revision rounds after gate failures and time from initial push to clear actionable diagnostics.

For example, "add another stock storage mechanism" previously required editing `inventory` and two services in `orders`, whereas post-refactoring it touches only `inventory`'s internal implementation. That is concrete evidence of **reduced blast radius** for that category of change. Still, comparing a typo fix PR against a transaction change PR is unfair—group PRs by complexity, diff size, and feature type.

Never optimize "modules touched" at all costs. A change updating a contract between two bounded contexts legitimately edits both modules; quality lies in explicit, tested contracts rather than minimizing absolute counts.

## 7. Measure CI feedback latency and verification cost

Adding module tests, architecture checks, database tests, and event integration tests can lengthen pipeline duration. Measure **time to useful feedback**, not just total wall-clock duration:

| Metric | How to measure | Meaning |
| --- | --- | --- |
| Architecture gate duration | Duration of task running `ModuleArchitectureTests` | Cost of catching bad dependencies |
| First actionable feedback | Push to failure message detailed enough for author to fix | Early-feedback responsiveness |
| Test p50/p95 | Median and 95th percentile across multiple CI runs on same runner class | Execution time stability |
| Flake rate | Share of reruns flipping outcome with identical code and environment | Alert-noise cost |
| Failure diagnosis time | Failure detection to root-cause identification | Clarity of error messages and reports |
| CI cost per change | Compute time or runner cost per PR | Price paid to protect changes |

You can schedule **fast architecture tests** and unit/module tests early, running DB/integration tests in a subsequent stage. Compare before/after median/p95 across pipeline changes while documenting staging and caches so cache hits are not mistaken for architectural gains.

**Illustrative example** (hypothetical numbers, not real project measurements):

| Measurement unit | Before | After | Interpretation |
| --- | ---: | ---: | --- |
| Illegal inter-module references | 7 | 0 | Scored with same rules and snapshot; known violations removed |
| Dependency cycles | 2 | 0 | Scored with same module model |
| Golden scenarios passing | 18/20 | 20/20 | Two scenarios fixed or newly protected |
| Time to actionable error (p50) | 35 min | 12 min | Pipeline gives faster feedback |
| Total pipeline duration (p50) | 9 min | 14 min | Trade-off: longer total runtime |
| Cross-module bugs escaping to prod / 4 weeks | 3 | 1 | Tracking signal, insufficient alone for causal claims |

Faster time-to-feedback alongside a slower total pipeline is **not contradictory**: fast gates run immediately on push to catch bugs early while heavy integration tests run afterward. This informs how you stage CI by risk.

## 8. Build evidence-backed quality gates, not just green badges

Ensure the `test` task executes `ModuleArchitectureTests` and relevant module tests. For a Gradle project using Java and JaCoCo plugins, sample configuration:

~~~groovy
plugins {
    id 'jacoco'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}

tasks.named('jacocoTestReport') {
    dependsOn tasks.named('test')
    reports {
        xml.required = true
        html.required = true
    }
}

tasks.named('jacocoTestCoverageVerification') {
    dependsOn tasks.named('test')
    violationRules {
        rule {
            element = 'BUNDLE'
            limit {
                counter = 'LINE'
                value = 'COVEREDRATIO'
                minimum = 0.80
            }
        }
    }
}

tasks.named('check') {
    dependsOn tasks.named('jacocoTestCoverageVerification')
}
~~~

A CI stage can run:

~~~yaml
- name: Verify architecture, module behavior and coverage
  run: ./gradlew clean check jacocoTestReport
~~~

This gate has teeth **only when tests are genuinely discovered and executed**; for instance, if integration tests sit in a separate `integrationTest` task, wire that task into CI and merge JaCoCo execution data accordingly. The `0.80` line coverage threshold is an illustrative **bundle-wide** target—it guarantees neither 80% per module nor behavioral correctness.

For every CI run, archive at least: commit SHA, JDK/tool versions, executed test list, architecture test outcome, JUnit XML, JaCoCo XML/HTML, scenario results, and stage durations. Such records expose cases where a gate stayed "green" because critical tests dropped out of configuration.

Define merge-blocking criteria crisp enough for reviewers to enforce: **zero violations of mandatory rules**, **zero failing critical golden scenarios**, **zero skipped mandatory integration tests**, and **coverage meeting approved thresholds**. Any waivers require an owner, reason, and expiration date; never tweak rules to turn a build green without architecture review.

## 9. Turn measurements into qualified conclusions

Compute deltas using consistent units and denominators:

~~~text
absolute_reduction = violations_before - violations_after
relative_reduction = absolute_reduction / violations_before
scenario_pass_rate = passed_required_scenarios / total_required_scenarios
seeded_fault_detection = detected_seeded_faults / total_seeded_faults
~~~

Compute relative reduction only when `violations_before > 0`. If baseline data is missing, leave it blank instead of entering zero; if `violations_before = 0`, state "maintained 0 errors," never "100% reduction."

In section 7's example, illegal inter-module references fell from 7 to 0—an absolute drop of 7 and a 100% relative reduction **under the measured ruleset**. However, if module boundaries or `allowedDependencies` also loosened simultaneously, that number no longer proves real coupling dropped. Reports must include rule/configuration diffs and the names of modified boundaries.

Different metrics mean different things:

- **Architecture:** proves the boundary model is enforced, not that business logic is right.
- **Scenarios/parity:** proves checked behaviors held, not every future edge case.
- **Feedback speed:** shows how early developers get signals, not directly how many production bugs exist.
- **Escaped defects:** reflects real outcomes, yet is influenced by traffic, release frequency, change volume, and defect reporting processes.

When comparing escaped defects, compare across equal time windows or comparable release/PR counts, accompanied by change volume and defect severity. One quiet month with zero reported bugs is not enough to prove refactoring prevented all regressions.

## 10. Spot counterexamples and measurement distortion risks

| Situation | Why numbers can mislead | Remedy |
| --- | --- | --- |
| Deleting or loosening rules so `verify()` passes | Violations drop due to moved goalposts | Version rulesets; review rule diffs separately |
| Splitting extra modules without placing packages right | Some dependencies fall outside tool detection | Inspect application module model and package roots |
| Raising coverage via getters or assertion-free tests | Code runs without protecting behavior | Tie tests to verifiable scenarios and invariants |
| Golden scenarios "pass" by mocking all dependencies | Misses DB errors, after-commit events, cross-module wiring | Maintain selective integration tests with real DB/transactions |
| High test flakiness | Gate flips green/red; developers ignore alerts | Track flakiness and fix root causes |
| Post-refactoring PRs are smaller and simpler | Unfair speed/blast-radius comparison | Bucket PRs by work type and scale |
| Production defect rate dips during low-traffic season | Signal cannot be attributed to verification | Normalize by releases, traffic, or change count |

Specifically in Spring Modulith, "zero `internal` imports" **does not automatically** mean strong boundaries if teams indiscriminately dump types into API packages. Review public API breadth, data ownership, and implicit coupling via DB tables/events. Structural verification catches relationships **expressible in rules**; it cannot automatically tell whether a business contract changed wrongly.

## 11. Acceptance checklist and benefit-measurement exercise

Use this checklist at the post-refactoring review:

- [ ] Captured **before/after** revisions, tool versions, and identical architecture rulesets for comparison.
- [ ] Listed defined module boundaries and documented justification for every `allowedDependencies`/named-interface exception.
- [ ] `ApplicationModules.of(...).verify()` runs in CI with evidence the gate catches seeded faults.
- [ ] Architectural error counts use a consistent **unit definition**, separate from pass/fail results.
- [ ] Critical golden scenarios record inputs, outputs, events, and matching DB/transaction outcomes.
- [ ] `@ApplicationModuleTest` guards internal contracts; integration tests guard cross-module paths, listeners, and commits where needed.
- [ ] Verified no critical tests are skipped or quarantined without an explicit review decision.
- [ ] Collected time-to-feedback, p50/p95 duration, and flake rates across multiple runs.
- [ ] Tracked CI cost and blast radius of real changes across several release cycles.
- [ ] Avoided mixing ruleset edits, dependency upgrades, or acceptance-criteria changes into one "before/after" table without explanation.
- [ ] Report clearly separates **proven conclusions**, **insufficient-data signals**, and next test investments.

**Guided exercise:** On the sample system, suppose pre-refactoring has 6 illegal internal references, 1 dependency cycle, and 16/18 golden scenarios passing; post-refactoring has 0 illegal references, 0 cycles, and 18/18 scenarios passing. CI p50 rises from 8 to 12 minutes, while time to actionable architectural errors drops from 25 to 7 minutes. Do the following:

1. Compute absolute/relative reductions in boundary violations and before/after scenario rates; state explicitly that these numbers are **hypothetical**.
2. Add `ModuleArchitectureTests` and an `@ApplicationModuleTest` for the event contract as shown; explain what they verify and what they do **not** verify.
3. On a test branch, add a field referencing a public type in `inventory.internal`; prove verification fails; remove the field and verify tests pass.
4. Record durations across at least several CI runs on the same runner, comparing p50/p95 rather than a single run; analyze why total CI got slower while architectural feedback got faster.
5. Write a qualified conclusion: architecture is cleaner and selected scenarios are preserved, while post-commit DB/event evidence and long-term escaped-defect tracking are still required.

**Completion criteria:** learners can design a controlled comparison baseline, use verification to prove post-refactoring module boundaries, protect behavior with module/integration tests, calculate benefit metrics and CI cost trade-offs, and avoid equating a "green build" with full application quality certification.
