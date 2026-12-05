# Identifying Modules with Heavy Code and Thin Test Evidence

## 1. The Problem: A “Large” Module with “Thin” Behavioral Verification Evidence

A Spring Modulith module may contain thousands of lines of Java, dozens of components, and many endpoints, yet have only a single `contextLoads()` test or a few tests checking “does not throw.” It **has executed**, yet critical contracts—such as *never refunding twice*, *publishing no event when a transaction fails*, or *never accessing another module's internal package*—remain unverified.

In the **Module Coverage** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**, the goal is to sharpen your ability to verify boundaries with `ApplicationModules` and dependency rules, practice `@ApplicationModuleTest`, test events, databases, and integrations, and build CI quality gates preventing illegal dependencies and regressions. This lesson addresses the exact question **“Identifying modules with heavy code and thin evidence”**: how to locate where tests must be added **first**, rather than an introductory guide to JUnit or general coverage theory.

**Working definition:** A module is an **evidence gap candidate** when it carries **significant code surface and risk**, yet lacks tests **executed by CI** with assertions strong enough to protect its critical contracts.

```mermaid
flowchart LR
    C["Code surface: size, complexity, churn"] --> T{"Are there tests that fail if contracts break?"}
    R["Risk: money, data, events, external calls"] --> T
    T -->|No or insufficient| G["Evidence gap: prioritize adding tests"]
    T -->|Yes| V["Verify quality of evidence"]
    V --> M["Mutation / failure injection / CI report"]
    M --> P["Track evidence by module and contract"]
```

Three propositions to keep distinct:

1. **Lots of code ≠ poor quality**: a module full of DTOs/generated code can be long with few business decisions; a small module handling payments carries very high risk.
2. **Lots of tests ≠ strong evidence**: 100 tests hitting the same happy path with mocks at every layer may fail to protect rollbacks, event contracts, or concurrency.
3. **High line coverage ≠ proven contract**: executing `events.publishEvent(...)` does not prove the payload is right, the event fires only after valid conditions, or consumers processed it.

Sample figures in this lesson are **hypothetical data to guide analysis**, not metrics taken from the learner's repository. `SPECIAL_NOTE` adds no extra constraints.

## 2. Build an “Evidence Ledger” by Contract, Not by Test Name

Before labeling a module “under-tested,” list *what it promises to external callers*. Each row is a **verifiable claim**, paired with an observation point and a deliberate way to break it so you know the test truly guards that claim.

For example, a `refund` module handles refund requests and depends on the `payment` module's public API:

| Claim / Postcondition of `refund` | Required Test | Assertion or Evidence to Inspect | Red-Making Probe |
| --- | --- | --- | --- |
| Amounts `<= 0` are rejected | Unit policy | Exception type + payment port not called | Remove validation |
| Small refunds are auto-accepted | Module behavior | Saved state + event + payment call | Skip save, alter event amount |
| Large amounts need manual review | Boundary policy | Payment not called; review-requested event | Shift threshold or mistakenly call payment |
| Payment provider throws error | Negative path | Completed state not saved, completed event not published | Swallow exception or still publish |
| Duplicate refund ID | Idempotency | No second side effect created | Remove duplicate guard |
| DB transaction rollback | Persistence integration | Row absent after real rollback | Remove rollback rule |
| Event for another module | Event publication/consumer | Source event accurate; separate consumer completion test | Remove event; listener never runs |
| Dependencies use valid module API | Architecture gate | `ApplicationModules.verify()` must fail on violation | Import `payment.internal` |

A row is marked **“evidenced”** only when all four elements hold:

1. **Test is discovered and executed**: not skipped by `@Disabled`, tag filters, or naming rules.
2. **Appropriate stimulus**: exercises the exact branch the claim describes, not just Spring context startup.
3. **Fail-capable oracle**: an assertion, Mockito verification, `PublishedEvents` cardinality/payload, or terminal `Scenario` actually runs.
4. **Right observation tier**: mock interactions are not called persistence tests, internal events are not called broker delivery, and DB queries inside uncommitted transactions are not called durability.

### Evidence Tiers Useful During Review

| Tier | Description | Example |
| --- | --- | --- |
| **E0 — unclear** | No CI-executed testcase found protecting the claim | Empty `@Test` or no test |
| **E1 — basic behavior** | Assertions cover happy path or validation | `RefundPolicyTests` |
| **E2 — errors & boundaries** | Negative cases, thresholds, duplicates, failure injection | Payment failure leaves no completed event |
| **E3 — real boundary** | Appropriate repository/consumer/provider tests | Post-commit DB query, consumer event matching ID |
| **E4 — recovery** | Retry/replay/rollback/idempotency observed after failure | No double refund when ACK is lost |

**These are descriptive labels, not an additive scoring scale**: the claim “amount must be > 0” may be fully satisfied at E2 without Kafka; the claim “never double-charge after redelivery” demands E4 at the adapter/provider. Do not force every claim to E4 or sum labels into a meaningless “80% coverage.”

## 3. Collect Three Data Sources: Code, Execution, and Contract Evidence

To identify a module with **heavy code and thin evidence**, cross-check **three independent sources**.

### Source A — Code Surface

Collect per **module recognized by Spring Modulith**, not merely directory names:

- Class count and LOC of **production code**; exclude generated classes, test fixtures, build outputs, and auto-generated mappers.
- Decision branches (*if/switch/exception handling*), async handlers, `@Transactional`, repositories, listeners, and external adapters.
- Coupling to other modules, public contracts, and APIs/events consumed elsewhere.
- Recent churn: changes affecting behavior or transactions; do not equate format-only commits with business risk.

`ApplicationModules.of(ShopApplication.class)` supplies Spring Modulith's architectural model; module root packages, named interfaces, and dependency rules establish the **unit of evaluation**. A module may contain API/internal subpackages and generated classes; **do not glob package names and claim every class was mapped accurately without checking the module model**.

### Source B — Execution Coverage

JaCoCo measures instruction/line/branch coverage of JVM classes; the Gradle Java plugin can produce **XML + HTML** reports.

In `build.gradle.kts` of a Java project with the `jacoco` plugin:

```kotlin
plugins {
    java
    jacoco
}

tasks.test {
    useJUnitPlatform()
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}

tasks.named("check") {
    dependsOn(tasks.jacocoTestReport)
}
```

This is an **additive configuration snippet** for a build already configured with dependencies and JUnit Platform. `jacocoTestReport` does **not depend on `test` by default**, so `dependsOn(tasks.test)` is required to ensure reports always reflect fresh test data. If a separate `integrationTest` task exists, `test`'s report **does not automatically include** its execution data; generate a merged report or separate per-task reports. Never mix “unit-only coverage” with “full-suite coverage” without stating so explicitly.

JaCoCo XML contains counters per package/class, such as this **hypothetical** sample:

```xml
<package name="com/example/shop/refund">
  <!-- Other classes/sourcefiles and counters omitted -->
  <counter type="LINE" missed="340" covered="660"/>
  <counter type="BRANCH" missed="82" covered="38"/>
</package>
```

From this, `LINE = 660 / (340+660) = 66%` and `BRANCH = 38 / (82+38) ≈ 31.7%` for the illustrative package. Package counters **do not directly reflect assertion count**, oracle quality, behavior contracts, or cleanup correctness. Low branch coverage is a **tracking signal**, not a conclusion that all branches carry equal risk.

### Source C — Test Execution + Evidence Ledger

From JUnit XML and CI reports, record which tests **actually ran** (not just `*Tests.java` files), how many passed/failed/skipped, which tags or tasks were selected, and which tests used real fixtures. Then **manually or via controlled mapping**, link assertions to the claims in section 2.

| Indicator | What It Answers | What It Does Not Answer |
| --- | --- | --- |
| Test methods/invocations count | How many times tests ran? | Which contracts do those tests protect? |
| JaCoCo LINE/BRANCH | Which code segments executed? | Did oracles check the right postconditions? |
| Assertion inventory | What explicit checks exist? | Will an assertion actually fail if production breaks? |
| Red-control/mutation result | Do tests catch intentional breaks? | Untested failure modes or production infra bugs |
| Contract evidence map | Which claims have matching tests / verification tiers? | Cannot be generated from raw coverage reports |

**Do not rely on “assertions per LOC” as an absolute metric**: high assertion counts can be redundant. Measure the **ratio of critical claims with fail-closed verification**, recording untested claims and module owner responsibilities.

## 4. Ranking Candidates: Heavy Code, Thin Evidence, Prioritized by Risk

Suppose after combining the module catalog with JaCoCo, JUnit XML, and the evidence ledger, we have **hypothetical** data:

| Module | Production LOC | Line / Branch | Executed Tests | Critical Claims Evidenced | Risk Factors | Assessment |
| --- | ---: | --- | ---: | --- | --- | --- |
| `refund` | 2,400 | 81% / **31%** | 3 | **2/8** | Money, payment gateway, duplicates | **High priority** despite pretty line coverage |
| `notification` | 1,850 | 87% / 73% | 8 | **2/9** | Async events, broker/retry | **High priority** due to missing delivery evidence |
| `catalog` | 1,100 | 68% / 62% | 22 | **8/9** | Read-heavy, low side effects | Improve untested branches, not top urgency |
| `reporting` | 3,900 | 57% / 49% | 14 | **6/7** | Many mappers/generated DTOs | Audit LOC scope before labeling |
| `payment-adapter` | 420 | 93% / 89% | 11 | **2/6** | External money transfer | **High priority despite small code** |

The `2/8` figure is **reviewed claims with sufficient evidence / total critical claims in this catalog**, not a built-in JaCoCo metric. Priority must not be derived solely from `LOC/testCount`; `payment-adapter` has only 420 LOC yet remains high-impact.

### Two-Axis Classification

```text
                           CREDIBLE EVIDENCE
                       thin                  more complete
CODE SURFACE  large ┌───────────────────┬───────────────────┐
              / high│ P0: audit and     │ P1: inspect       │
              risk  │ add gates         │ missing branches  │
                    ├───────────────────┼───────────────────┤
              small │ P1 if critical    │ Monitor changes   │
              / low │ (e.g., payment)   │ periodically      │
                    └───────────────────┴───────────────────┘
```

“Large” might mean above the 75th percentile of **your own repo**, or high branch/ownership complexity; do not enforce one fixed LOC threshold across every company. “Thin” means lacking evidence for critical claims, not automatically below 80% line coverage.

### Candidate Confirmation Process Before Assigning Work

1. **Check mapping:** Is the module truly within Spring Modulith scope? Are named interfaces or classes sitting outside the counted glob?
2. **Check report scope:** Which test tasks is JaCoCo aggregating? Do integration/smoke tests run in another pipeline?
3. **Check generated code:** Do DTOs, generated mappers, or thin adapters dominate LOC?
4. **Check test oracles:** Do assertions fail when behavior is removed? Do tests only do `contextLoads()`, `assertDoesNotThrow()`, or stub mocks without `verify`?
5. **Check cross-tier contracts:** `PublishedEvents` tests only observe internal events, not brokers or post-commit listeners.
6. **Confirm ownership:** Module owners review the claim list and flag missing evidence; document risk acceptance if deferred.

**A good output is a themed verification backlog**, such as “REFUND-04: gateway failure must not publish `RefundCompleted`,” not “raise `refund` coverage from 81% to 90%” without specifying what is protected.

## 5. Small Production Sample to Distinguish Executed Code from Verified Contracts

We use a `refund` module with two branches: **automatic refund** at or below a threshold and **manual review required** above it. `refund` depends on a public port of `payment`, never touching internal implementations. Examples use **Java 17+, Spring Boot 3.4/3.5, Spring Framework 6.2, Spring Modulith 1.4, JUnit Jupiter 5**, and compatible BOMs.

```text
src/main/java/com/example/shop/
  ShopApplication.java
  payment/PaymentGateway.java
  refund/
    RefundDecision.java
    RefundPolicy.java
    RefundStatus.java
    RefundRecord.java
    RefundCompleted.java
    RefundReviewRequested.java
    RefundStore.java
    RefundService.java
src/test/java/com/example/shop/
  refund/RefundPolicyTests.java
  refund/RefundEvidenceTests.java
  ModuleArchitectureTests.java
```

Essential dependencies, **added to a POM that already has Spring Boot/Modulith dependency management**, not a full POM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Root application:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

### Public port of module `payment`

`src/main/java/com/example/shop/payment/PaymentGateway.java`:

```java
package com.example.shop.payment;

import java.util.UUID;

public interface PaymentGateway {
    void refund(UUID refundId, long amountMinor);
}
```

In `refund`'s `@ApplicationModuleTest`, this port is supplied via `@MockitoBean`. To boot the **full application** outside this lesson, the project needs a real `PaymentGateway` implementation/adapter configured inside `payment`. We **never** call mock tests proof that a real money provider processed payments.

### Easily missed branching policy

`src/main/java/com/example/shop/refund/RefundDecision.java`:

```java
package com.example.shop.refund;

public enum RefundDecision {
    AUTO, REVIEW
}
```

`src/main/java/com/example/shop/refund/RefundPolicy.java`:

```java
package com.example.shop.refund;

import org.springframework.stereotype.Component;

@Component
public class RefundPolicy {

    public RefundDecision decide(long amountMinor) {
        if (amountMinor <= 0) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }
        return amountMinor > 500_000L
                ? RefundDecision.REVIEW
                : RefundDecision.AUTO;
    }
}
```

**Three branches carrying distinct risks:** `amountMinor <= 0` is rejected, `amountMinor == 500_000` is auto-processed, `amountMinor == 500_001` requires review. Calling `decide(10_000)` hundreds of times produces nice coverage on one branch yet **fails to protect the threshold**.

### Module states and events

`src/main/java/com/example/shop/refund/RefundStatus.java`:

```java
package com.example.shop.refund;

public enum RefundStatus {
    COMPLETED, PENDING_REVIEW
}
```

`src/main/java/com/example/shop/refund/RefundRecord.java`:

```java
package com.example.shop.refund;

import java.util.UUID;

public record RefundRecord(
        UUID refundId, long amountMinor, RefundStatus status) {}
```

`src/main/java/com/example/shop/refund/RefundCompleted.java`:

```java
package com.example.shop.refund;

import java.util.UUID;

public record RefundCompleted(UUID refundId, long amountMinor) {}
```

`src/main/java/com/example/shop/refund/RefundReviewRequested.java`:

```java
package com.example.shop.refund;

import java.util.UUID;

public record RefundReviewRequested(UUID refundId, long amountMinor) {}
```

`src/main/java/com/example/shop/refund/RefundStore.java`:

```java
package com.example.shop.refund;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Repository;

@Repository
public class RefundStore {

    private final ConcurrentMap<UUID, RefundRecord> records =
            new ConcurrentHashMap<>();

    public Optional<RefundRecord> findById(UUID id) {
        return Optional.ofNullable(records.get(id));
    }

    public void save(RefundRecord record) {
        if (records.putIfAbsent(record.refundId(), record) != null) {
            throw new IllegalStateException("DUPLICATE_REFUND");
        }
    }

    public void deleteById(UUID id) {
        records.remove(id);
    }
}
```

`RefundStore` is **in-memory state**, not a database with transactions and durable unique constraints. It suffices to show how to verify *bean state* and enforce cleanup under Spring context caching, yet **does not prove** rollbacks or cross-process duplicate prevention.

### Service using policy, port, store, and event publisher

`src/main/java/com/example/shop/refund/RefundService.java`:

```java
package com.example.shop.refund;

import java.util.UUID;
import com.example.shop.payment.PaymentGateway;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class RefundService {

    private final RefundPolicy policy;
    private final PaymentGateway gateway;
    private final RefundStore store;
    private final ApplicationEventPublisher events;

    public RefundService(RefundPolicy policy,
                         PaymentGateway gateway,
                         RefundStore store,
                         ApplicationEventPublisher events) {
        this.policy = policy;
        this.gateway = gateway;
        this.store = store;
        this.events = events;
    }

    public RefundStatus request(UUID id, long amountMinor) {
        if (id == null) {
            throw new IllegalArgumentException("INVALID_REFUND_ID");
        }
        RefundDecision decision = policy.decide(amountMinor);

        if (store.findById(id).isPresent()) {
            throw new IllegalStateException("DUPLICATE_REFUND");
        }

        if (decision == RefundDecision.REVIEW) {
            store.save(new RefundRecord(
                    id, amountMinor, RefundStatus.PENDING_REVIEW));
            events.publishEvent(new RefundReviewRequested(
                    id, amountMinor));
            return RefundStatus.PENDING_REVIEW;
        }

        gateway.refund(id, amountMinor);
        store.save(new RefundRecord(
                id, amountMinor, RefundStatus.COMPLETED));
        events.publishEvent(new RefundCompleted(id, amountMinor));
        return RefundStatus.COMPLETED;
    }
}
```

**Two intentional design limits so learners spot evidence gaps:** (1) The payment provider may complete the refund while the ACK is lost, and then `store.save(...)` fails; in-memory state cannot refund-revert money at the provider. (2) `findById → gateway.refund → save` is **not atomic** under concurrent requests; two threads with the same ID can both invoke the gateway before one wins `putIfAbsent`. Sequential tests cannot prove distributed idempotency. This is a **claim requiring integration/transactional redesign**, not a flaw to hide behind green tests.

## 6. Cover **Decision Boundaries** with JUnit Unit Tests, Without a Spring Context

To quickly add evidence to a branch-heavy module, start with **pure policies**. Do not boot `@SpringBootTest` just to test three boundary values of one function.

File `src/test/java/com/example/shop/refund/RefundPolicyTests.java`:

```java
package com.example.shop.refund;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrowsExactly;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

@Tag("unit")
@Tag("refund")
class RefundPolicyTests {

    private final RefundPolicy policy = new RefundPolicy();

    @ParameterizedTest(name = "amount={0} -> {1}")
    @CsvSource({
        "1,AUTO",
        "500000,AUTO",
        "500001,REVIEW",
        "999999,REVIEW"
    })
    void amountBoundarySelectsCorrectWorkflow(
            long amountMinor, RefundDecision expected) {
        assertThat(policy.decide(amountMinor)).isEqualTo(expected);
    }

    @ParameterizedTest
    @ValueSource(longs = {0L, -1L})
    void nonPositiveAmountIsRejected(long amountMinor) {
        var error = assertThrowsExactly(
                IllegalArgumentException.class,
                () -> policy.decide(amountMinor));

        assertThat(error).hasMessage("INVALID_AMOUNT");
    }
}
```

**Why is this stronger evidence than `contextLoads()`?** If `amountMinor > 500_000L` changes to `>=`, testcase `500000,AUTO` must turn **red**. If validation is dropped, both non-positive tests turn **red**. With only `policy.decide(1000) == AUTO`, the suite cannot detect threshold shifts.

### Do Not Optimize Test Count at the Expense of Assertion Meaning

`@ParameterizedTest` can run many invocations, yet a method feeding 100 rows into the `AUTO` branch still fails to prove `REVIEW`. For policies/decision trees, prioritize:

- Values **below, equal to, and above** boundaries.
- Invalid input categories.
- Partitions that alter **side effects**, not merely accepted values.
- Exception contracts (type/message where meaningful), not just boolean `isNotNull()`.

**Reasonable stopping point:** Once every independent decision branch has a strong oracle, move on to integrated behavior verification. There is no need to turn every SKU/amount permutation into a testcase when they produce identical behavior.

## 7. `@ApplicationModuleTest`: Prove **Postconditions**, Not Just Code Execution

The unit tests above protect the policy. Claims such as **calling the payment gateway once**, **persisting state**, **emitting events with matching IDs**, or **producing zero side effects on failure** require a `refund` module test.

File `src/test/java/com/example/shop/refund/RefundEvidenceTests.java`:

```java
package com.example.shop.refund;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.UUID;
import com.example.shop.payment.PaymentGateway;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@Tag("module")
@Tag("refund")
@DisplayName("Refund — evidence for workflows with side effects")
@ApplicationModuleTest
class RefundEvidenceTests {

    @Autowired RefundService refunds;
    @Autowired RefundStore store;
    @MockitoBean PaymentGateway gateway;

    @Test
    void smallRefundCallsPaymentAndPublishesExactlyOneEvent(
            PublishedEvents events) {
        UUID id = UUID.randomUUID();
        long amountMinor = 10_000L;

        try {
            RefundStatus result = refunds.request(id, amountMinor);

            assertAll("Auto refund — one consistent outcome",
                () -> assertThat(result)
                        .isEqualTo(RefundStatus.COMPLETED),
                () -> verify(gateway, times(1))
                        .refund(id, amountMinor),
                () -> assertThat(store.findById(id))
                        .contains(new RefundRecord(
                                id, amountMinor, RefundStatus.COMPLETED)),
                () -> assertThat(events.ofType(RefundCompleted.class)
                        .matching(RefundCompleted::refundId, id))
                        .as("Exactly one RefundCompleted with matching payload")
                        .singleElement()
                        .satisfies(e -> assertThat(e.amountMinor())
                                .isEqualTo(amountMinor))
            );
        } finally {
            store.deleteById(id);
        }
    }

    @Test
    void largeRefundRequiresReviewWithoutCallingPayment(
            PublishedEvents events) {
        UUID id = UUID.randomUUID();
        long amountMinor = 500_001L;

        try {
            RefundStatus result = refunds.request(id, amountMinor);

            assertAll("Large amount requires review, no money transferred",
                () -> assertThat(result)
                        .isEqualTo(RefundStatus.PENDING_REVIEW),
                () -> verifyNoInteractions(gateway),
                () -> assertThat(store.findById(id))
                        .contains(new RefundRecord(
                                id, amountMinor,
                                RefundStatus.PENDING_REVIEW)),
                () -> assertThat(events.ofType(
                        RefundReviewRequested.class)
                        .matching(RefundReviewRequested::refundId, id))
                        .singleElement()
                        .satisfies(e -> assertThat(e.amountMinor())
                                .isEqualTo(amountMinor)),
                () -> assertThat(events.ofType(RefundCompleted.class)
                        .matching(RefundCompleted::refundId, id))
                        .isEmpty()
            );
        } finally {
            store.deleteById(id);
        }
    }

    @Test
    void providerFailureCannotAppearAsCompletedRefund(
            PublishedEvents events) {
        UUID id = UUID.randomUUID();
        long amountMinor = 10_000L;
        doThrow(new IllegalStateException("PROVIDER_DOWN"))
                .when(gateway).refund(id, amountMinor);

        try {
            assertThatThrownBy(() -> refunds.request(id, amountMinor))
                    .isInstanceOf(IllegalStateException.class)
                    .hasMessage("PROVIDER_DOWN");

            assertAll("Payment failure preserves postconditions",
                () -> verify(gateway, times(1))
                        .refund(id, amountMinor),
                () -> assertThat(store.findById(id)).isEmpty(),
                () -> assertThat(events.ofType(RefundCompleted.class)
                        .matching(RefundCompleted::refundId, id))
                        .isEmpty()
            );
        } finally {
            store.deleteById(id);
        }
    }

    @Test
    void repeatedSequentialRequestDoesNotPayTwice(
            PublishedEvents events) {
        UUID id = UUID.randomUUID();
        long amountMinor = 10_000L;

        try {
            refunds.request(id, amountMinor);

            // Two INTENTIONAL stimuli: testing duplicate request.
            assertThatThrownBy(() -> refunds.request(id, amountMinor))
                    .isInstanceOf(IllegalStateException.class)
                    .hasMessage("DUPLICATE_REFUND");

            assertAll("One ID sequentially calls gateway only once",
                () -> verify(gateway, times(1))
                        .refund(id, amountMinor),
                () -> assertThat(store.findById(id)).isPresent(),
                () -> assertThat(events.ofType(RefundCompleted.class)
                        .matching(RefundCompleted::refundId, id))
                        .hasSize(1)
            );
        } finally {
            store.deleteById(id);
        }
    }
}
```

### Reading Evidence Within Proper Scope

| What the Test **Has** | What the Test **Lacks** |
| --- | --- |
| Spring bootstraps `refund` in isolation with real service/store | Full application and real `payment` adapter |
| `@MockitoBean PaymentGateway` provides controllable responses | Durable money transfer, proper HTTP timeouts/retries |
| `PublishedEvents` verifies exact source events for the testcase | Consumer processing or Kafka record delivery |
| Singleton `RefundStore` state matches after command | DB transactions, post-commit rollback, restart recovery |
| Same ID sent **sequentially** twice triggers no extra gateway call | Two **concurrent** requests not calling provider twice |

Spring Modulith 1.4 uses `@ApplicationModuleTest` in `STANDALONE` mode by default; when external module dependencies are not loaded, `@MockitoBean` supplies the appropriate mock. `RefundStore` is a real bean in the context and can persist across methods due to context caching, so unique UUIDs and cleanup in `finally` are mandatory for this example.

**JUnit/Mockito note:** `verifyNoInteractions(gateway)` in the review test asserts a meaningful postcondition. If the gateway is called with any ID, the test must turn red. Stubbing `doThrow(...)` in negative tests merely prepares the error; assertions on exceptions, store, and events prove it was handled properly.

### Red-Control for Oracle Quality

Perform **on a test branch**, then revert:

1. Remove `events.publishEvent(new RefundCompleted(...))`: the successful refund test must turn **red** on cardinality.
2. Change event `amountMinor` to `amountMinor + 1`: test must turn **red** on payload.
3. Let the review branch call `gateway.refund(...)`: test must turn **red** at `verifyNoInteractions`.
4. Remove the duplicate guard: sequential test must turn **red** at call count or exception contract.
5. Change policy to `>= 500_000L`: boundary test `500000,AUTO` must turn **red**.

If a mutation only breaks Spring context startup, diagnose **setup** errors; that is not proof that assertions caught a business regression. What you want is a **failure at the defined claim's oracle**.

## 8. “Dark Zones” Remaining After JaCoCo and Module Tests Are Green

A common mistake when ranking modules is treating the **existing test suite** as the full scope needing proof. Inspect paths *executing in another context, another transaction, or another system*.

### Comparison Table: Assumed Evidence vs. Needed Evidence

| Reassuring Signal | Remaining Evidence Gap | How to Verify at the Right Layer |
| --- | --- | --- |
| `@SpringBootTest` starts cleanly | No oracle for refund contracts | State/exception/event assertions after command |
| `refund` line coverage hits 90% | Might miss `500000 / 500001` boundary | Parameterized boundary tests and `> ↔ >=` mutation |
| `verify(gateway).refund(...)` passes | Unknown whether provider transferred or doubled | Integration contract test with idempotency key and provider state |
| `RefundStore.findById(...)` returns record | In-memory map has no transaction rollback/durability | Real repository/DB, post-commit query, constraints |
| `PublishedEvents` contains `RefundCompleted` | Consumer might not boot or finish | `Scenario` awaiting consumer's resulting event/state |
| Green `@ApplicationModuleTest` | Does not verify all module dependencies if skipped in some CI jobs | Separate architecture gate `ApplicationModules.verify()` |
| Green **sequential** duplicate test | Two concurrent requests could call provider twice | Concurrency test, atomic DB dedup, downstream idempotency |
| Provider failure test throws exception | Provider may have applied side effect before ACK was lost | Failure injection post-commit/ACK, retry same ID |
| XML report contains test class | Test might be skipped/disabled or filtered to 0 invocations | CI asserts positive **executed** test count |

### Claims Needing Separate Time Windows or Transactions

For example, if `refund` emits `RefundCompleted` and module `notification` listens via `@TransactionalEventListener(AFTER_COMMIT)`, tests using only `PublishedEvents` **cannot** prove notification completed. With a real consumer implementation and transaction manager, another test can use:

```java
// Extended sample, does not run standalone with section 5 in-memory RefundStore.
// Requires notification module, RefundNoticeRecorded event,
// transaction manager, and @ApplicationModuleTest(extraIncludes="notification").
scenario.publish(new RefundCompleted(id, amountMinor))
        .andWaitAtMost(Duration.ofSeconds(5))
        .forEventOfType(RefundNoticeRecorded.class)
        .matching(event -> event.refundId().equals(id))
        .toArriveAndVerify(event ->
                assertThat(event.refundId()).isEqualTo(id));
```

**Exact limitation:** `Scenario.publish(...)` only injects an event as stimulus, so it does **not** re-test `RefundService.request(...)`. To prove both the command and consumer, use `scenario.stimulate(() -> refunds.request(...))`, ensuring proper transaction boundaries. Consumers must actually be loaded; from `refund`, `ALL_DEPENDENCIES` does not automatically load a module that only **reverse-depends** on `refund`. `Scenario` requires a terminal `toArriveAndVerify(...)` (or equivalent) to avoid false greens.

### DB/Rollback Claims: Check After the Transaction Finishes

With the sample `RefundStore` map, asserting `store.findById(id).isEmpty()` after an exception **says nothing** about database rollback. When moving to a real repository, pick a testcase proving **a write occurred before the failure**, the transaction rolled back, and a query outside that transaction sees nothing:

```text
GIVEN: isolated test database/schema, fresh refundId, valid data
WHEN : a @Transactional service INSERTs a refund row
       then throws an unchecked exception (or checked + rollbackFor)
THEN : after method/proxy exits, DB query finds no refund row
       AFTER_COMMIT listener is not executed
       refund provider is not called again unconditionally
```

A service test throwing **before writing a row** while the DB stays empty does not prove rollback. If the test method itself carries `@Transactional` and auto-rolls back, it can mask the fact that the service **does not actually manage transactions** as designed. Furthermore, DB rollback cannot undo an already-succeeded external provider call, so “no duplicate refunds” must be guarded by durable dedup/idempotency or compensation in the real design.

### Separating “Module Lacks Tests” from “Evidence Lives Elsewhere”

Before creating new testcases, check the **approved CI/test catalog**, rather than guessing from test folders in the same package:

- `payment-adapter` contracts might be tested in `*IT` or an integration-test source set outside `test`'s JaCoCo report.
- End-to-end scenarios might sit in a consumer module; map claims to that test even if it lives in another package.
- A small module might wrap a well-tested library, yet **system integration rules** (exception mapping, retries, transactions) still require tests.
- One existing test may protect multiple claims, provided each claim has **real assertions and failure sensitivity**.

The goal is finding **evidence gaps**, not writing redundant tests just because a filename filter missed a class.

## 9. Turn Findings into CI Quality Gates, Not Just Reports

A review report may flag `refund` as top priority, yet subsequent changes will still regress easily without mandatory gates.

### Gate 1 — Spring Modulith Module Structure

File `src/test/java/com/example/shop/ModuleArchitectureTests.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

@Tag("architecture")
class ModuleArchitectureTests {

    @Test
    void applicationModuleBoundariesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` enforces Spring Modulith-supported rules such as module cycles, internal package access, and declared `allowedDependencies`. `@ApplicationModuleTest` in 1.4 defaults to `verifyAutomatically=true`, yet an independent gate remains essential if CI runs tests selectively by tag/module. It does **not** prove money policies or provider side effects are correct; behavioral gates must run separately.

### Gate 2 — JaCoCo Branch Coverage Is Only an Auxiliary Warning Threshold

With Gradle Kotlin DSL having `jacoco` and JUnit Platform enabled (section 3), you can add an **illustrative threshold** for package `refund`:

```kotlin
tasks.jacocoTestCoverageVerification {
    dependsOn(tasks.test)
    violationRules {
        rule {
            element = "PACKAGE"
            includes = listOf("com.example.shop.refund")
            limit {
                counter = "BRANCH"
                value = "COVEREDRATIO"
                minimum = "0.60".toBigDecimal()
            }
        }
    }
}

tasks.named("check") {
    dependsOn(
        tasks.jacocoTestCoverageVerification,
        tasks.jacocoTestReport
    )
}
```

**60% is a sample threshold, not a universal standard.** Apply only when packages map cleanly and the report task aggregates the needed test tasks. For modules with multiple packages/named interfaces, a single package filter does not automatically represent the whole module; configure `includes` for all relevant packages or aggregate reports along Modulith structure.

JaCoCo coverage verification tells you **“code was traversed”**, not **“business claims were verified accurately”**. Never substitute branch thresholds for a ledger of payment failures, concurrent duplicates, and commit/rollback cases.

### Gate 3 — Real Testcases + Test-Count Guard + Contract Review

A pipeline can be structured as:

```mermaid
flowchart TD
    PR[Pull request] --> A["Architecture: ApplicationModules.verify()"]
    A --> U["Unit policy: boundary & validation"]
    U --> M["Module evidence: payment port, store, events"]
    M --> I["Integration: DB / provider / consumer"]
    I --> R["Report: JaCoCo + JUnit XML + contract ledger"]
    R --> Q{Do critical claims have matching evidence?}
    Q -->|No| B[Block merge or require approved risk decision]
    Q -->|Yes| OK[Merge per quality policy]
```

Checks that must be **enforceable**, not merely displayed:

1. **Architecture tests executed > 0** and when `verify()` fails, the required CI check fails.
2. **Critical `refund` tests are selected by CI**: JUnit XML must show non-skipped testcases/invocations and test failures must fail the build.
3. **Necessary integration ports are real**: `payment-adapter` DB/provider contract tests are not permanently skipped for lack of infrastructure.
4. **Never lower thresholds to hide bugs**: when a threshold turns red, inspect missing branches and linked claims before granting exclusions.
5. **Update the evidence ledger whenever adding public contracts**, with owners and claim-proving tests. This can be a review checklist/manifest; never claim JaCoCo generates it automatically.

When using Maven, remember Surefire and Failsafe follow **different class-name discovery rules**: a class tagged `integration` that does not match Failsafe's naming pattern may be dropped completely when Surefire excludes that tag. Use real reports to verify, not source annotations alone.

### Quality Gates Prioritize **Having Evidence** Over Test Counts

For instance, a PR changing `RefundService.request(...)` from `amountMinor > 500_000L` to `>=` must break `RefundPolicyTests`; a PR dropping `RefundCompleted` must break `RefundEvidenceTests`. That is concrete **red-control**. If a PR merely increases test methods from 3 to 30 while both mutations survive, confidence has **not increased** proportionally.

## 10. Audit Process, Exercises, and Handover Checklist

### Process for Identifying an Evidence-Thin Module

| Step | Action | Output Artifact |
| --- | --- | --- |
| **1. Lock scope** | Use `ApplicationModules` model and ownership to define modules/public APIs | Module and boundary catalog |
| **2. Measure code surface** | Production LOC, branch points, external ports, tx/event handlers, churn | Surface/risk table |
| **3. Collect execution** | Run CI test tasks; export JaCoCo XML and JUnit XML | Timestamped report with test counts |
| **4. Build claim ledger** | From contracts/incidents/behavior, list critical claims and fail-capable testcases | Supported/missing list |
| **5. Red-control** | Intentionally break thresholds, events, gateway calls on a test branch | Proof tests fail at the right oracle |
| **6. Triage** | Check out-of-package integration tests, generated code, framework ownership | Real gap list after reconciliation |
| **7. Add tests** | Unit → module → DB/broker/provider at the right risk layer | Tests with assertions and cleanup |
| **8. Enforce in CI** | Required gates, zero-test guard, metrics, and ledger review | Stable gate blocking regressions |

### Targeted Hands-On Exercises

1. **Heavy code, few tests:** Use the hypothetical table in section 4 to rank `refund`, `reporting`, and `payment-adapter`. Why can `payment-adapter` at only 420 LOC outrank `reporting`?
2. **Branch gap:** Add 500,000 and 500,001 cases for `RefundPolicy`. Flip `>` to `>=` and verify the test turns red.
3. **Fake confidence:** Replace all four tests in `RefundEvidenceTests` with a single `contextLoads()`; what do JaCoCo and the contract ledger still prove?
4. **Event gap:** Remove `events.publishEvent(new RefundCompleted(...))`. Identify which test catches the regression and why asserting saved state alone is insufficient.
5. **External boundary:** Make the gateway throw an error. Prove no `COMPLETED` record/event exists, yet explain why a mock cannot prove the provider didn't transfer money.
6. **Concurrency:** Run two concurrent requests with the same `refundId` against a fake payment port using a barrier. Expose the race between `findById` and `save`, then propose DB dedup/locking/unique constraints + provider idempotency keys.
7. **Evidence mapping:** Pick a module whose tests sit in `integrationTest`, while reports only run `test`. Explain the apparent low/missing branch coverage and design an aggregate report.
8. **Architecture vs. behavior:** Have `refund` import `payment.internal` and run `ApplicationModules.verify()`. Why might `@MockitoBean` tests miss this if CI filters out the architecture gate?
9. **Zero-test:** Configure a nonexistent tag in a CI stage; inspect test counts/reports and ensure required stages never report green with 0 executed testcases.
10. **Evidence ledger:** Build a table of at least 8 claims for a real module; for each claim list testcase, assertions, failing mutation, and missing evidence tier. Never mark “test class exists” as covered.

### Checklist Before Deciding a “Module Is Protected”

| Question | Required Evidence |
| --- | --- |
| Are module boundaries recognized accurately? | `ApplicationModules` model and ownership reconciled |
| Is code surface measured cleanly? | Generated/test code excluded; branch/line scope clear |
| Are JUnit tests verified to actually execute? | CI test count and skipped/filtered status checked |
| Are critical claims inventoried? | Behavioral ledger, not just class names |
| Do negative and boundary cases exist? | Exception/state/event assertions for error paths |
| Are observation points at the right layer? | Mock ≠ provider; in-memory ≠ DB; `PublishedEvents` ≠ consumer |
| Are anti-false-green checks verified? | Behavior-breaking mutations fail matching oracles |
| Do critical races/idempotency/rollbacks have real tests? | DB/provider/async integrations scheduled with cleanup |
| Is the architecture gate independent? | `ApplicationModules.verify()` runs in a required CI check |
| Do remaining gaps have remediation plans? | Owner, priority, deadline, or approved risk decision |

**Remember:** A module needing testing priority is not simply one with **many Java lines and few `@Test` methods**, but one with a **large change/risk surface lacking evidence capable of failing tests when contracts break**. Combine the module model, JaCoCo, JUnit reports, claim ledgers, and red-controls. Add tests at the right tier—unit for logic boundaries, `@ApplicationModuleTest` for module behavior, database/consumer/provider integration for durable side effects—and wire critical claims plus `ApplicationModules.verify()` into mandatory CI gates.

### References

- [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith 1.4 API — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [JUnit Jupiter User Guide — Parameterized Tests](https://docs.junit.org/current/writing-tests/parameterized-classes-and-tests.html)
- [JUnit Jupiter API — Assertions.assertAll](https://docs.junit.org/current/api/org.junit.jupiter.api/org/junit/jupiter/api/Assertions.html)
- [Gradle — The JaCoCo Plugin](https://docs.gradle.org/current/userguide/jacoco_plugin.html)
- [JaCoCo — Coverage Counters](https://www.jacoco.org/jacoco/trunk/doc/counters.html)
- [Spring Framework — TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
