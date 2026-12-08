# Distinguishing Old Code from Code That Is Hard to Change Safely

## 1. The Age of Code Does Not Determine the Risk of Changing It

A module written ten years ago can still be easy to understand, have a stable contract, reliable tests, and require only a small change to meet a new requirement. Conversely, a service built just a few months ago can be very hard to modify if business logic is mixed with I/O, global state, implicit configuration, and uncontrolled side effects.

Therefore, **old code** and **code that is hard to change safely** are not two names for the same problem:

- **Old code** refers to age, technology, context, or origin history. The word "old" alone does not prove poor code quality.
- **Code that is hard to change safely** refers to the ability to understand impact, protect behavior, and deploy a change without causing regressions or unexpected incidents.

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal is to **understand the properties that determine whether source code is reliable, understandable, and easy to change**. Within the **Existing Code** chapter, this lesson focuses on distinguishing the age of code from the actual risk of changing it.

A system may use an older Java version yet have good modularization, stable tests, and clear APIs. A system using the newest framework can still have circular class dependencies, methods writing data in many places, and no way to verify behavior after refactoring.

The question to evaluate is not "When was the code written?" but:

1. Do we understand the current behavior and the contracts we must preserve?
2. Do we know which components a change will affect?
3. Is there reliable enough evidence to detect broken behavior?
4. Can we deploy, observe, and recover if the change causes an incident?

After this lesson, you will be able to distinguish age from maintainability, recognize mechanisms that make code hard to change, investigate a system before editing, create characterization tests, find seams to isolate dependencies, migrate incrementally, and decide when to leave an old module unchanged.

## 2. Old Code, Legacy Code, and Hard-to-Change Code

The terms "legacy code" and "old code" are often used interchangeably in conversation, but technical decisions require stating their exact meaning.

| Concept | Practical Meaning | What Cannot Be Concluded from the Label Alone |
| --- | --- | --- |
| **Old code (by age)** | Written or released long ago | Not necessarily hard to understand or unsafe |
| **Legacy code (by context)** | Code currently in operation with users/dependencies to maintain, possibly carrying historical decisions | Does not mean it must be rewritten |
| **Hard-to-maintain code** | Structure makes understanding, editing, and verifying expensive | Not necessarily years old |
| **Code hard to change safely** | Insufficient ability to predict impact, verify contracts, limit scope, and recover | Not just a matter of style or line count |
| **Untested code** | Lacks automated evidence in certain areas | Does not automatically prove behavior is wrong |
| **Code without clear ownership** | Lacks dedicated maintenance responsibility and concentrated understanding | Code is not necessarily buggy, but knowledge risk is high |

For example, an internal library with a stable API, contract tests, and only a few callers may be old yet safe to change in a controlled way. A newly created microservice can be hard to edit if every request writes to multiple systems, retry states are unclear, and there is no correlation across side effects.

### 2.1. "Legacy" Is Usually a Relationship with the Present

A component becomes legacy because it lives in an ecosystem with dependencies: users, historical data, client versions, partner integrations, operational procedures, or business regulations. It can continue creating value and require maintenance for a long time.

Therefore, calling a module legacy should not be shorthand for "throw it away." A better question is **who does it still serve, which contracts must be preserved, and is the replacement cost justified?**

### 2.2. New Technology Does Not Guarantee Changeability

A modern framework may provide dependency injection, observability, and test tooling, yet code can still misuse them. A class using modern annotations does not automatically have clean boundaries if it simultaneously handles HTTP requests, calculates prices, writes to the database, and calls payment APIs.

Changeability is a property of **how a system organizes behavior and evidence**, not a technology version badge.

## 3. What Makes a Change Safe?

No change is completely risk-free. "Safe" here means the team **understands and controls the risk at a level commensurate with the consequences**.

A change can be considered controlled when:

- The scope of code, data, callers, and dependent systems is sufficiently identified.
- Behavior to preserve is expressed via contracts, tests, or other evidence.
- Critical failure paths and edge cases have been considered.
- Side effects, transactions, concurrency, and operation ordering are not altered unintentionally.
- Appropriate deployment, monitoring, and recovery mechanisms exist.
- Those responsible understand remaining assumptions and limitations.

### 3.1. Six Dimensions to Evaluate

| Dimension | Question | Evidence to Inspect |
| --- | --- | --- |
| **Understandability** | Can others explain the flow and main rules? | Names, module boundaries, documentation, reviews |
| **Impact predictability** | Do we know which callers, data, and dependencies are affected? | Dependency graph, find references, tracing |
| **Verifiability** | Are there reliable tests for important contracts? | Unit, contract, integration, regression tests |
| **Isolatability** | Can logic be changed without booting the entire system? | Seams, interfaces, dependency boundaries |
| **Deployability** | Can the change roll out across existing versions and data? | Migration plan, compatibility, rollout |
| **Recoverability** | If wrong, can we detect and mitigate the impact? | Metrics, logs, alerts, rollback/forward-fix |

There is no need for a single aggregate score to judge every module. One area of code may be easy to understand yet lack tests; another may have good tests yet risky migrations. Explicitly record **which dimension is the obstacle and why**.

### 3.2. Changes Small in Line Count Can Still Carry Large Risk

Changing an access-control condition might take a single character yet affect sensitive data. Renaming a local variable may have near-zero impact. Diff size is not a reliable measure of consequence scope.

### 3.3. Safety Depends on the Type of Change

Adding an optional field to a response may be low-risk if callers ignore unknown fields. Removing an old field can break released clients. Changing a pure calculation can be verified with unit tests; changing transactions or event ordering requires integration/failure tests.

Hence, code should not be judged with a blanket "easy/hard to edit" label detached from **the specific change planned**.

## 4. Real Signals That Code Is Hard to Change Safely

Signals should be treated as hypotheses to investigate, not a mechanical checklist.

### 4.1. One Rule Duplicated in Multiple Places

If the same fee, authorization, or order-status policy appears in a controller, a batch job, and an event consumer, a change might update only some of them. As a result, different paths produce different outcomes.

**Questions:** Do those similar code blocks truly share the same contract? Do they use the same data source, units, and timing? Is there a single owner of the rule?

### 4.2. One Class Knows Too Much About Other Components

A service that reads numerous internal fields of another object, controls repository call sequences, and interprets adapter statuses itself may hold too many responsibilities. Changing one component's structure forces many callers to change too.

### 4.3. Hidden Side Effects or Global State

Calls such as `System.currentTimeMillis()`, `LocalDate.now()`, static mutable fields, mutable singletons, and direct environment access make results depend on environment or timing. Tests are hard to isolate, and modifiers struggle to know which behaviors are affected.

### 4.4. No Reliable Verification Path

A module might lack tests, have tests that only check implementation details, or have a flaky suite. When making changes, the team must manually test many steps and still not know what was missed.

### 4.5. Unclear Transaction and Failure Boundaries

Code that writes to the database and then calls an external service without defining state on timeout, retry, or process restart is hard to modify because moving a single line can alter consistency.

### 4.6. A Small Change Produces a Large Diff

A policy change requires editing multiple unrelated modules, configuration files, or adapters. This signals coupling or missing useful abstractions, though you must analyze whether the broad scope stems from debt or because the requirement genuinely spans multiple components.

### 4.7. Only One Person Knows How to Operate It

If only one person understands deployment scripts, backfill data, or feature-flag ordering, the risk is not only in the code. Unshared knowledge makes changes dependent on one individual's availability.

### 4.8. Unable to Tell How Running Artifacts Differ from Tested Ones

If artifacts, commits, configuration, and schemas are not traceable, the team cannot be sure which version passed tests or is processing data. This is a process and operational issue that cannot be fixed by merely renaming methods.

## 5. Things That Look Like Debt Without Enough Evidence

Some signals are labeled too quickly.

| Observation | Could It Be a Problem? | Needs Further Verification |
| --- | --- | --- |
| 10-year-old code | May have accumulated old decisions | Current behavior, tests, callers, and cost of change |
| 80-line method | May mix multiple responsibilities | Are there multiple reasons to change, is the flow hard to follow? |
| Uses an old library | May lack support or have vulnerabilities | Is the version still supported, CVEs, upgrade feasibility |
| No interfaces used | May have tight coupling | Is there a real need to swap implementations or add test seams? |
| Low coverage | May lack evidence | Which areas are high-risk, what do existing tests protect? |
| Many classes | May be over-abstraction | Does each class have a distinct responsibility and contract? |
| Does not use a modern framework | Not a problem by itself | Are any technical or operational requirements unmet? |
| Few comments | May lack rationale for unusual decisions | Do names, tests, and existing docs express enough? |
| Slow build | May slow down feedback | Is it slow in compile, tests, dependency downloads, or runners? |
| No end-to-end tests | May lack critical flow checks | How much do existing unit/contract/integration tests protect? |

**Do not refactor just to make code match a preferred style.** Structural changes should have a purpose, such as reducing the number of places where the same policy must be edited, isolating an uncontrollable dependency, or establishing evidence for an important contract.

## 6. Why Is Code Hard to Change? Look at Mechanisms Rather Than Symptoms

### 6.1. Coupling Across Boundaries

A module that directly depends on details of many other modules is affected whenever those details change. Circular dependencies make it unclear where to change first and hard to test parts independently.

Distinguish **necessary coupling** (a service must call a repository to save data) from unnecessary coupling (a pricing policy knowing the connection pool type or table structure).

### 6.2. Low Cohesion

A class that parses HTTP, calculates discounts, sends emails, and persists data typically has multiple reasons to change. When email requirements change, the editor must read money logic; when money logic changes, tests have to stand up an email client.

Separating responsibilities helps, but creating a class for every line does not increase cohesion. Boundaries should be based on concepts and reasons to change.

### 6.3. Unexpressed Contracts

A method returning `boolean` might mean "saved," "allowed," "found," or "sent." If callers cannot tell whether `false` is a business outcome or an infrastructure failure, changes easily lose semantics.

Data types, names, exceptions, Javadoc, and contract tests should express important states.

### 6.4. Data and Behavior Do Not Share Ownership

If one class pulls internal data from another object to compute that object's rules, changing the data model affects many places. Moving responsibility can reduce this when the right owner is identified, while preserving transactions and side effects.

### 6.5. Hidden Environment Dependencies

Code that directly reads the system clock, locale, timezone, environment variables, or current working directory is hard to reproduce in tests. Results may differ across laptops, CI, and production.

These dependencies can be passed in via constructors or method parameters, such as `Clock`, `ZoneId`, config objects, or adapter interfaces.

### 6.6. No Safe Path Through Legacy Data

Existing schemas, events, and APIs often have old callers. Changing a field may require running multiple versions in parallel, backfilling, or dual-read/dual-write phases. Without understanding data history and callers, new code may pass on fixture data yet fail on production data.

### 6.7. Lack of Observability

If the system does not record appropriate versions, transaction states, adapter errors, and correlation IDs, the team struggles to assess post-deployment impact. Safe changeability requires both **detection and response**, not just compiling and testing.

## 7. Investigate Before Editing: Build an Impact Map

Before modifying an existing area of code, understand it to a sufficient extent. The goal is not to read the entire repository, but to map the specific change.

### 7.1. Start from the Requested Behavior

Rewrite the requirement into verifiable questions:

- Which user or system is calling?
- What condition triggers it?
- What must the correct outcome be?
- What are the edge cases and failure states?
- What data is read/written?
- What side effects or events occur?
- Which versions/callers must continue working?

If these cannot be answered yet, you may need to verify the contract before editing.

### 7.2. Trace the Call Path

Find entry points, callers, dependencies, and where state is stored. In Java, you can inspect references, search method/interface names, read module dependencies, and check adapters. In large systems, tracing can reveal real runtime paths that static code search does not fully expose.

### 7.3. Find Where Data Changes

A rule may appear in multiple read sites yet only one write site; or multiple jobs may write to the same table. Identify:

- Who creates the data?
- Who updates it?
- Who reads and interprets it?
- Are there migrations, backfills, or legacy data?
- Are there unique, foreign-key, or check constraints?
- Is there retry/idempotency?
- Are there out-of-request tasks like batches or consumers?

### 7.4. Review Change and Incident History

Commit history, pull requests, bug reports, and incidents can highlight code areas prone to regressions or workarounds. However, high edit frequency does not automatically prove bad design: a successful feature may change often because the business is evolving.

### 7.5. Use Multi-Source Evidence

| Source | Can Answer | Cannot Answer Alone |
| --- | --- | --- |
| Code search | Reference locations and static wiring | Whether runtime execution actually passes through |
| Dependency graph | Package/module relationships | Business meaning of dependencies |
| Tests | Behaviors covered by assertions | Requirements that remain untested |
| Tracing/logs | Observed paths and events | Rare or un-triggered paths |
| Incident/PR history | Areas that previously had issues | Whether the root cause is always design |
| Schema/contract | Published data shapes and APIs | Which version every consumer is currently using |
| Operators/domain owners | Context and historical rules | Substitute evidence for tests or real data |

Never infer from a single source alone. For example, a method that appears unused in code search might still be invoked by a framework via reflection or configuration.

## 8. When Tests Are Missing: Characterization Tests Build a Foothold

A **characterization test** records a system's existing behavior, often used when legacy code lacks specifications or reliable tests. It helps detect when a refactor alters observable behavior.

However, a characterization test **does not prove the old behavior is business-correct**. If the system has a bug, a test recording that bug can make it harder to fix unless clearly distinguished.

### 8.1. Separate Observed Behavior from Required Behavior

You can keep two columns:

| Current Observation | Confirmed Desired Contract |
| --- | --- |
| Fee is charged at exactly the 200.00 threshold | Must be free at the exact threshold |
| Gateway timeout returns `FAILED` status | Status must be unknown and require reconciliation |
| Old clients sending `customer_id` are still accepted | Continue supporting during the migration period |
| Re-running the job creates duplicate records | Same request ID must be idempotent |

If the two columns differ, you must **fix the bug or make an intentional contract change** before/after refactoring according to a clear plan. Do not label a PR as a "behavior-preserving refactor" when semantics actually changed.

### 8.2. Example Simple Characterization Test

Suppose legacy code has a fee policy:

```java
import java.math.BigDecimal;

public final class LegacyShippingFee {
    private LegacyShippingFee() {}

    public static BigDecimal calculate(BigDecimal subtotal) {
        if (subtotal.compareTo(new BigDecimal("200.00")) > 0) {
            return BigDecimal.ZERO;
        }
        return new BigDecimal("30.00");
    }
}
```

A characterization test can record what is currently happening:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class LegacyShippingFeeCharacterizationTest {
    @Test
    void recordsCurrentBehaviorAtExactThreshold() {
        BigDecimal actual =
                LegacyShippingFee.calculate(new BigDecimal("200.00"));

        assertEquals(0, actual.compareTo(new BigDecimal("30.00")));
    }
}
```

This test records that the current implementation **charges a fee at the exact threshold**. If business documentation confirms the exact threshold must be free, do not treat the test above as the final specification. File the bug and add the expected regression test:

```java
@Test
void approvedPolicyWaivesFeeAtExactThreshold() {
    BigDecimal actual =
            ShippingFeePolicy.calculate(new BigDecimal("200.00"));

    assertEquals(0, actual.compareTo(BigDecimal.ZERO));
}
```

The second snippet assumes a target policy with the new contract already exists. It illustrates a test for **confirmed behavior**, not a runnable call against the legacy class above.

### 8.3. Test Contracts, Avoid Locking Implementation Details

Prefer assertions on:

- Return values and statuses.
- Contracted exceptions.
- Persisted data or emitted events at key boundaries.
- Ordering when ordering is a real invariant.
- No side effects when validation fails.
- Behavior with boundary, null, empty, error, and timeout inputs.

Do not verify that a private helper was called exactly three times merely because the current code has three steps. When structure changes, that test may fail even though the contract holds.

## 9. Find Seams: Create Points to Observe or Substitute Behavior

A **seam** is a place in a design where behavior can be altered or observed without editing everything around it. A seam can be an interface, constructor parameter, adapter, method boundary, configuration point, or module boundary.

For example, code that directly calls a static method to get the current date:

```java
if (invoice.dueDate().isBefore(LocalDate.now())) {
    markOverdue(invoice);
}
```

The result depends on the actual date of the machine running the code. A simple seam is passing a `Clock`:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

public final class InvoiceDeadlinePolicy {
    private final Clock clock;

    public InvoiceDeadlinePolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    public boolean isOverdue(LocalDate dueDate) {
        Objects.requireNonNull(dueDate, "dueDate");
        LocalDate today = LocalDate.now(clock);
        return dueDate.isBefore(today);
    }
}
```

Tests can use a fixed clock:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class InvoiceDeadlinePolicyTest {
    @Test
    void evaluatesAgainstInjectedClock() {
        Clock fixedClock = Clock.fixed(
                Instant.parse("2026-11-16T10:00:00Z"),
                ZoneOffset.UTC);
        var policy = new InvoiceDeadlinePolicy(fixedClock);

        assertTrue(policy.isOverdue(LocalDate.of(2026, 11, 15)));
        assertFalse(policy.isOverdue(LocalDate.of(2026, 11, 16)));
    }
}
```

This example only replaces how the date is obtained so tests are deterministic; it **does not decide** whether the business considers an invoice due today as overdue. If the rule uses the customer's local timezone, pass the appropriate `ZoneId` instead of defaulting to UTC.

### 9.1. Seams Can Wrap Old Code

You do not need to rewrite a module to create a seam. You can add small adapters:

- An interface wrapping a static SDK.
- A repository interface in front of database calls.
- A wrapper providing clock/configuration.
- A facade keeping the old API while delegating to a new implementation.
- A pure function boundary taking data and returning a pure result.

The goal is to **isolate what is hard to control** so the logic needing change can be verified independently.

### 9.2. Do Not Add Abstractions Without a Problem to Isolate

If a very small pure function has only one caller and no external dependencies, adding three interfaces just to "make mocking easy" can overcomplicate code. A seam is useful when it reduces coupling or enables necessary verification, not because every dependency must be wrapped.

## 10. Migrate Incrementally Instead of Rewriting Everything

When a system is hard to change, the "rewrite from scratch" reflex is tempting. But rewriting means reproducing both known and undocumented behaviors, handling historical data, staying compatible with callers, and operating two versions.

Incremental strategies are usually safer.

### 10.1. Branch by Abstraction

Create an abstraction or facade first, then migrate callers incrementally to the new implementation. During the transition, the abstraction can route to old or new code according to a clear policy.

Benefit: changes do not need to happen across all callers simultaneously. Risk: a period where two implementations coexist, requiring result verification and avoiding unintended routing differences.

### 10.2. Strangler Pattern

For large systems, place a facade or router in front of the legacy system. Individual capabilities move to new components while unmigrated paths still use the legacy system. Once all callers and related data are migrated, the old part is removed.

Do not use this pattern for a small class without clear operational boundaries; adding a router and two deployment paths may not be worth it.

### 10.3. Expand-and-Contract for Schemas and APIs

When changing a data structure with legacy callers:

1. **Expand:** add new fields or schemas in a way that keeps the old version working.
2. **Dual support:** the application reads/writes during a defined compatibility period.
3. **Backfill:** migrate old data and run reconciliation checks.
4. **Switch:** move callers to the new schema and observe outcomes.
5. **Contract:** remove old fields/paths only after confirming no supported consumer still needs them.

Migrations must have a realistic rollback or forward-fix strategy. Not every data change is safely reversible after new data has been written.

### 10.4. Do Not Let Two Data Sources Become "Sources of Truth" Together

During dual-write, two systems can drift if a write succeeds in one place and fails in the other. You must define the source of truth, retry/idempotency rules, reconciliation, and migration completion criteria. Dual-write does not automatically guarantee consistency.

## 11. Example: Wrapping a Legacy Dependency to Enable Change and Verification

Suppose a service currently calls a static payment gateway directly. This makes unit tests hard to control because each test may depend on the SDK, network, or external state.

One way to isolate it is to define a small payment port:

```java
public interface PaymentPort {
    PaymentResult charge(String requestId, long amountCents);
}

public record PaymentResult(
        PaymentStatus status,
        String transactionId) {}

public enum PaymentStatus {
    APPROVED,
    DECLINED,
    UNKNOWN
}
```

In a Java project, each `public` type in this example belongs in its own correspondingly named source file (`PaymentPort.java`, `PaymentResult.java`, and `PaymentStatus.java`). They are placed in one block here to show the relationship among the types.

The legacy adapter handles SDK communication:

```java
public final class LegacyPaymentAdapter implements PaymentPort {
    @Override
    public PaymentResult charge(String requestId, long amountCents) {
        // Call the legacy SDK here and map the response to internal types.
        // Must map timeouts to UNKNOWN if it is uncertain whether the transaction ran.
        throw new UnsupportedOperationException(
                "Illustrative adapter boundary; SDK integration is project-specific");
    }
}
```

The adapter implementation above is **intentionally an illustrative skeleton**, without real SDK integration. It shows where mapping belongs; it cannot be used as-is in production.

The business service can receive `PaymentPort` via its constructor:

```java
import java.util.Objects;

public final class CheckoutPaymentService {
    private final PaymentPort paymentPort;

    public CheckoutPaymentService(PaymentPort paymentPort) {
        this.paymentPort = Objects.requireNonNull(paymentPort, "paymentPort");
    }

    public PaymentResult pay(String requestId, long amountCents) {
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException("requestId must not be blank");
        }
        if (amountCents <= 0) {
            throw new IllegalArgumentException("amountCents must be positive");
        }
        return Objects.requireNonNull(
                paymentPort.charge(requestId, amountCents),
                "payment result");
    }
}
```

Tests can use a fake instead of calling a real gateway:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CheckoutPaymentServiceTest {
    @Test
    void passesRequestAndAmountToPaymentPort() {
        PaymentPort fake = (requestId, amountCents) -> {
            assertEquals("req-42", requestId);
            assertEquals(12500L, amountCents);
            return new PaymentResult(PaymentStatus.APPROVED, "txn-9");
        };

        var service = new CheckoutPaymentService(fake);
        var result = service.pay("req-42", 12500L);

        assertEquals(PaymentStatus.APPROVED, result.status());
        assertEquals("txn-9", result.transactionId());
    }

    @Test
    void rejectsInvalidAmountBeforeCallingPaymentPort() {
        var service = new CheckoutPaymentService(
                (requestId, amountCents) -> {
                    fail("Payment port must not be called");
                    return null;
                });

        assertThrows(IllegalArgumentException.class,
                () -> service.pay("req-42", 0L));
    }
}
```

This seam makes the service easier to test, but it does not prove that the adapter handles timeouts, idempotency, or protocols properly. Separate contract/integration tests against a sandbox or controlled provider environment are required.

### 11.1. Do Not Mock Away What Needs Verification

If the risk lies in database transactions, mocking the repository will not test constraints. If the risk lies in SDK serialization, a fake `PaymentPort` does not test the real request. Use test doubles for logic that needs isolation, and integration tests for risky boundaries.

## 12. Manage Data, Transaction, and Concurrency Risks

Existing code often carries assumptions not visible in method signatures.

Before moving or replacing data-writing code, determine:

- How many writes does one operation perform?
- Are those writes within the same transaction?
- When an error happens mid-way, what state persists?
- Can retries create duplicate side effects?
- Can concurrent requests update the same record?
- Are there database constraints protecting invariants?
- Are events published before or after commit?
- Does historical data have different values or shapes from new data?

### 12.1. Separate Read-Then-Write Can Create a Race Condition

Dangerous pattern:

```java
int available = repository.readAvailable(sku);
if (available >= requested) {
    repository.writeAvailable(sku, available - requested);
}
```

Two requests can read the same value before either writes. Both see enough stock and both subtract. Extracting this code into a helper does not solve the issue; it requires an atomic operation or database-appropriate transaction/locking/constraint.

### 12.2. Side Effects with Uncertain State

When sending a payment or publishing an event, a timeout does not prove the receiving side did not execute. Changing code around retries must preserve idempotency keys, unknown states, and reconciliation mechanisms per the real contract.

### 12.3. Migrations Must Account for Coexisting Versions

During a rollout, old and new versions may write data concurrently. A migration that only works when the new application runs alone can fail during multi-instance deployments. Test using the actual deployment sequence, not only the new schema on an empty database.

## 13. Plan Changes According to Risk and Recoverability

A safe plan typically includes these steps:

1. **Define the goal:** what behavior changes, or what structural risk is reduced?
2. **Map the impact scope:** callers, data, APIs, jobs, dependencies, versions.
3. **Confirm contracts:** what must be preserved, what may change?
4. **Establish baseline evidence:** tests, logs, traces, metrics, and characterization where needed.
5. **Create small seams:** isolate troublesome dependencies or policies.
6. **Make a narrow change:** prefer one caller or one execution path.
7. **Run tests at the right layers:** unit, contract, integration, failure/concurrency by risk.
8. **Deploy with control:** canary, feature flag, or phased rollout as appropriate.
9. **Monitor guardrails:** correctness, error rate, latency, data, and side effects.
10. **Complete the transition:** remove old code once callers and data are verified.
11. **Document what remains:** assumptions, risks, and owners of unfinished items.

```mermaid
flowchart TD
    A[Change request] --> B[Assess age vs actual risk]
    B --> C[Investigate callers, data, side effects]
    C --> D[Confirm contracts and invariants]
    D --> E[Characterization / regression tests]
    E --> F[Create small seam or adapter]
    F --> G[Migrate incrementally]
    G --> H[Unit / contract / integration checks]
    H --> I{Evidence passes and rollout safe?}
    I -->|No| J[Narrow scope, recover, or investigate]
    J --> F
    I -->|Yes| K[Monitor and remove legacy path when safe]
```

Not every change needs all 11 steps at the same depth. Renaming a local variable may only need compilation and related tests. Changing transactions or schemas may require most of the steps. **Process rigor must be proportional to the consequences and scope of the change.**

## 14. When Should Old Code Be Kept?

Seeing legacy code does not mean you must rewrite it. Keep it as-is when:

- Behavior and contracts are clear.
- The component is stable, rarely changes, and has acceptable operational cost.
- Technologies are still supported with no severe security risks.
- Enough tests/observability exist to make small changes when needed.
- Rewriting carries data-loss or compatibility risks outweighing the benefits.
- The feature is scheduled for deprecation under a credible plan.
- There is no evidence that the current structure causes high costs or incidents.

### 14.1. When Should You Invest in Improvements Before Adding Features?

You may need to pause feature expansion to build evidence if:

- State cannot be determined after timeouts.
- There is no safe way to test logic with side effects.
- A small change frequently breaks unrelated callers.
- Critical data lacks constraints or reconciliation.
- Dependencies are end-of-life or have severe vulnerabilities.
- You cannot tell which version is running or have no viable rollback path.

"Improving first" does not necessarily mean rewriting. Adding tests, constraints, adapters, logging, or a small runbook can lower risk faster than a large architecture project.

### 14.2. When Might a Rewrite Be Reasonable?

A rewrite may be considered when the platform can no longer meet mandatory requirements, maintenance costs keep rising, safe upgrades are impossible, or large-scale data/architecture model changes are required. Even then, compare against incremental migration options and account for full costs:

- Reproducing all behaviors to retain.
- Migrating historical data.
- Supporting legacy callers and versions.
- Parallel operation or traffic shifting.
- Verification and reconciliation.
- Training, operations, and incident handling during transition.
- Safely decommissioning the old system.

A rewrite cannot erase misunderstood business rules. Without knowledge and data, new code can recreate old problems under a different structure.

## 15. Assess Change Readiness Using Concrete Questions

Instead of assigning a generic "legacy health" score, use a questionnaire tailored to the planned change.

| Question | High-Risk Signal | Risk-Reduction Step |
| --- | --- | --- |
| Can callers be identified? | Unclear framework/reflection or external consumers | Inventory callers, contract tests |
| Is the contract confirmed? | Documentation, code, and real data contradict | Domain review, characterization, decision record |
| Are critical behaviors tested? | Missing boundary tests or implementation-coupled assertions | Regression tests, independent tests |
| Are dependencies isolated? | Static globals, direct network/DB calls | Adapter/seam, dependency injection |
| Are side effects clear? | Unknown write/send state on retry/timeout | Idempotency, transactions, reconciliation |
| Is legacy data supported? | Unclear legacy schemas/clients | Compatibility inventory, migration tests |
| Can it deploy incrementally? | Requires full downtime or lockstep deploy | Expand-contract, facade, feature flag |
| Can post-rollout errors be detected? | No useful metrics/logs/correlation | Observability and runbook |
| Can we recover? | Migration has no clear rollback/forward-fix | Backups, restore rehearsal, recovery plan |
| Do people understand and own it? | Unclear owner or knowledge siloed in one person | Pairing, documentation, shared ownership |

You can mark **known / unknown / not applicable** instead of forcing an aggregate number. An "unknown" in a high-consequence area is a reason to gather evidence before modifying code.

## 16. Common Mistakes When Working with Existing Code

| Mistake | Why It Causes Risk | Better Approach |
| --- | --- | --- |
| Judging code by age | Age says nothing about behavior, contracts, or tests | Evaluate by specific change and risk |
| Rewriting before understanding the system | Misses implicit rules and old callers | Investigation, characterization, and migration plan |
| Treating all current behavior as correct | Can preserve bugs | Distinguish observed behavior from approved contract |
| Treating every odd behavior as a bug | Can break workarounds or compatibility | Verify origin and owner |
| Writing tests only to raise coverage | Tests may miss critical defects | Independent assertions, boundary tests, failure modes |
| Mocking every dependency | Skips real transactions/protocols | Unit tests plus integration/contract tests |
| Creating an interface for every class | Adds abstraction without reducing real coupling | Create seams where isolation is needed |
| Moving responsibilities while altering transactions | Can lose data or events | Preserve side-effect boundaries and test failures |
| Migrating many callers at once | Large rollback scope | Migrate path by path, monitor, and reconcile |
| Keeping dual-write indefinitely | Two data sources can drift | Define source of truth and completion criteria |
| Deleting old code right after deploy | Slow-updating callers may still use it | Monitor usage and migration window |
| Not measuring after change | Cannot verify whether hypotheses held | Before/after comparison and guardrails |

### 16.1. Do Not "Clean Up" Out-of-Scope Code Without Reason

When fixing a small bug, formatting the entire repository, renaming hundreds of classes, and swapping frameworks simultaneously makes the diff hard to review. You can note discovered debt, but prioritize a change small enough to understand cause and effect.

### 16.2. Do Not Let Characterization Tests Become Permanent Contracts

Once an old behavior is confirmed as a bug, update the test to match the correct contract and record why it changed. Keeping both old and new tests without explanation leaves the team unsure which outcome is standard.

## 17. Case Study Exercises

### Exercise 1 — Ten-Year-Old Code with Good Tests

An old Java library has a stable API, contract tests, supported dependencies, and only one small change per year. Someone proposes rewriting it in a new framework because "the code is too old." Evaluate the real risk, migration cost, and evidence required before deciding.

### Exercise 2 — New Service That Is Hard to Modify

A new service has a controller containing pricing logic, database access, payment gateway calls, and event publishing. There are no tests for timeouts or retries. Explain why young age does not make the service safe, choose seams, and identify tests to create before modifying it.

### Exercise 3 — Is Current Behavior the Contract?

A legacy system charges a fee at the exact 200.00 threshold. Product docs state "free from 200.00 and up," but there are no tests. Separate characterization tests from specification tests, describe the bug-confirmation process, and avoid calling a behavior change a pure refactor.

### Exercise 4 — Static Dependencies Make Testing Hard

A class directly calls `LocalDate.now()` and a static payment SDK. Propose seams for the clock and payment gateway, identify which unit tests become easier, and specify which integration tests are still needed to verify the real adapter.

### Exercise 5 — Schema Migration with Old Callers

An API renames a JSON field while some mobile clients cannot update immediately. Design expand-and-contract steps, usage monitoring, contract tests, and safety criteria before removing the old field.

### Exercise 6 — Two Non-Atomic Writes

A job saves an order and then emits an event. After refactoring, the event is sent before the transaction commits. Analyze possible states on a process crash, propose an outbox or equivalent mechanism, and specify needed failure tests.

### Exercise 7 — Rewrite or Isolate Incrementally?

A 20,000-line module has many callers, few tests, and some outdated dependencies. Build three options: controlled keep-as-is, create seams and migrate incrementally, and rewrite. Compare data risk, compatibility, cost, and time to deliver user value.

### Exercise 8 — No Owner

A batch job runs only once a month, and only one former employee knows how to rerun it after failure. Explain why this is a change/operational risk despite rare code edits, and propose a runbook, ownership, and recovery tests.

### Exercise 9 — Tests Green Yet Production Data Differs

Unit tests use complete modern fixtures, but the production database has many records missing fields from old versions. Identify the evidence gap, design migration/data profiling, and write historical data compatibility tests.

### Exercise 10 — Over-Scoped Refactor

A PR fixes a bug in one condition while simultaneously formatting the whole module, renaming public APIs, and moving six classes. Propose how to split the scope, what evidence to run, and how to review while preserving causal traceability between change and outcome.

For each exercise, answer using the structure: **age/context → specific change → contracts and callers → real risks → evidence → options and transition plan**.

## 18. Key Takeaways

- **Old code does not equal code that is hard to change safely.** Age, frameworks, and style do not replace evaluating behavior, contracts, and risk.
- **Evaluate by specific change.** A module may be safe for a local rename yet high-risk when changing schemas or transactions.
- **Difficulty changing code usually has clear mechanisms:** coupling, mixed responsibilities, hidden state, historical data, side effects, and missing evidence.
- **Investigate before editing:** callers, dependencies, data, transactions, APIs, and incident history can all shape the decision.
- **Characterization tests record what is happening, not that it is right.** Distinguish observed behavior from confirmed contracts.
- **Create small seams to isolate hard-to-control parts.** Clocks, gateways, repositories, and facades aid testing, but do not add abstractions without a goal.
- **Incremental transitions usually shrink risk scope.** Branch by abstraction, strangler, and expand-and-contract help when old callers or data exist.
- **Preserve transactions and invariants.** Moving code with side effects requires checking concurrency, retries, idempotency, and post-error state.
- **Do not rewrite just because code is old.** Compare benefits, costs, compatibility, and recoverability; keeping as-is or improving incrementally may be better.
- **Safety requires both testing and operations.** Pre-release evidence must accompany post-deployment observability, rollout, and recovery.

Working well with existing code begins by separating **impressions of age** from **evidence of changeability**. When you know which contracts must be kept, which dependency paths need control, and where verification is lacking, the team can choose the right step: keep as-is, add tests, create seams, migrate incrementally, or replace. The ultimate goal is to make software **reliable, understandable, and easy to change**, regardless of the year it was written.
