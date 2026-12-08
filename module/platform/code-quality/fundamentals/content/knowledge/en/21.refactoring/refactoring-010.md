# Running Appropriate Checks After Every Meaningful Step

A development team decides to refactor a shipping-fee calculation class because rules are tangled with order processing. Developers rename several methods, extract logic into a new class, change how services are instantiated, and then run **all tests once at the end**. When multiple test cases fail, it is very hard to pinpoint which step altered behavior. The author may have to trace back through a long chain of edits, even though each individual edit was simple.

An alternative is taking **small, meaningful steps**, running **checks matched to the scope and risk** after each step. When tests turn red, the bug likely lies in the most recent edit. When tests stay green, you gain incremental evidence that part of the contract remains intact. This keeps refactoring controlled without waiting for a full system suite after every single line.

In the **Refactoring** chapter of `CODE_QUALITY_FUNDAMENTALS`, this lesson focuses on selecting and structuring checks during refactoring: **compilation, unit tests, integration, contract, end-to-end, static analysis, and specialized measurements**. The module's goal is understanding the properties that make source code **reliable, understandable, and easy to change**; a verified refactoring loop sustains those properties while internal structure shifts.

After this lesson, you will be able to define a meaningful refactoring step, establish a reliable baseline, pick checks matching each change, pause and diagnose when checks turn red, schedule broader checks at key milestones, and explain **what a green check actually proves**.

## 1. Refactoring Changes Structure, Never Arbitrarily Changing Behavioral Contracts

**Refactoring** means altering internal code structure to improve readability, maintainability, or design **without intentionally changing committed external behavior**.

Changes typically considered refactorings:

- Renaming a variable or method for clarity while maintaining compatibility with callers.
- Extracting a calculation into a pure method.
- Moving business rules from controllers into appropriate services.
- Replacing two copies of the same policy with one clearly owned policy class.
- Splitting an over-burdened class into components with narrower contracts.

Changes that are **no longer pure refactorings** if they intentionally alter behavior:

- Raising the free-shipping threshold from 300,000 to 350,000 VND.
- Changing an HTTP `404` response to `403` without public contract authorization.
- Allowing order cancellation in a status previously rejected.
- Reordering order persistence and confirmation sending in a way that alters timing/side effects.

A pull request can contain both refactoring and functional changes, yet you should **separate them into clearly distinguishable steps**. When a test fails, you need to know whether it is an unintended refactoring bug or expected behavior under a new requirement.

### 1.1. What Does "Preserving Behavior" Include?

Observable behavior is not just return values. Depending on the API contract, protect:

| Aspect | Examples to Preserve |
| --- | --- |
| **Values and formulas** | Fees on both sides of the 300,000 VND threshold |
| **Errors and rejection conditions** | Negative totals continue throwing the committed error type |
| **Side effects** | No duplicate emails; no order persisted when validation fails |
| **Execution order** | Persist data successfully before publishing events |
| **State** | Valid state transitions and invariants maintained |
| **API contracts** | JSON field names, status codes, value semantics |
| **Permissions and security** | No new path bypassing authorization |
| **Resources** | Connections/streams closed or returned cleanly per lifecycle |
| **Concurrency** | Overlapping calls still maintain business invariants |
| **Committed non-functional properties** | Critical latency, memory, or throughput limits |

You do not always need to run every test type to guard all rows above. **Check types must match the parts of behavior a refactoring step can affect.**

## 2. What Is a "Meaningful Step"?

A meaningful refactoring step is **a change small enough to grasp its intent and impact scope, yet complete enough to verify a concrete contract**.

Examples:

- Extract fee condition into `shippingFeeVnd(...)`, update call sites, and verify outputs.
- Move that condition into `ShippingFeePolicy`, update constructors/callers, compile, and run relevant tests.
- Swap a fake repository for a JDBC adapter, then run query integration tests.
- Convert a synchronous sequence to `CompletableFuture`, then test ordering, errors, and async outcomes.

Conversely, **typing a single semicolon** is not a standalone step worth running system suites. Half-written code that fails to compile is not a valid quality milestone either.

Three questions help size steps:

1. **Can the goal be stated in one sentence?** E.g., "extract fee rule without altering formula."
2. **Can the step be verified with clear evidence?** Compile, boundary output tests, contract tests?
3. **If checks turn red, can the fault be isolated to the edit just made?**

If after one step you must explain "I changed 12 related things so I'm not sure where the bug is", that step was likely too big.

### 2.1. Short Loop With Stopping Points

```mermaid
flowchart TD
    A["Identify one small structural change"] --> B["Edit code within clear scope"]
    B --> C["Run appropriate checks"]
    C --> D{"Passed?"}
    D -->|"No"| E["Stop expanding changes; find root cause"]
    E --> F["Fix or revert the step just taken"]
    F --> C
    D -->|"Yes"| G["Review diff, record checkpoint"]
    G --> H{"More refactoring steps?"}
    H -->|"Yes"| A
    H -->|"No"| I["Run broad checks, review, and finish"]
```

**Crucial point:** When a relevant check fails, do not keep piling on more refactorings hoping everything turns green at the end. Find the cause before enlarging the broken area.

"Recording a checkpoint" can be a small commit, a clearly saved working state, or an easy-to-revert milestone. You do not need to commit every variable rename, yet keep understandable, recoverable checkpoints.

## 3. Establish a Baseline Before Starting

A **baseline** is the initial state and verification result against which later steps are compared.

Before refactoring, determine:

- Does current code **compile**?
- Which relevant tests are **green, red, or skipped**?
- What are active behavioral rules, especially at boundary values and error paths?
- Are integration checks or environments needed?
- Are there **pre-existing** static analysis warnings or errors?
- Which components will structural changes affect?

### 3.1. Why Does a Red Baseline Complicate Evaluation?

Suppose an integration test occasionally timed out before refactoring. After extracting a method, that test fails again. Without a baseline, it is easy to blame the new edit; or make the opposite mistake: ignoring a real new bug because "that test is flaky anyway".

Therefore, record **test names, failure types, stability, configuration, and commit**. If a critical check is already red, isolate or clarify its cause before relying on its signal. You cannot conclude a refactoring is safe from a test that lost signal fidelity.

### 3.2. Characterization Tests for Legacy Code

For under-documented legacy code, write **characterization tests** capturing observed behavior before restructuring. Examples:

- At `subtotalVnd = 299_999`, what is the fee?
- At `subtotalVnd = 300_000`, does the condition include the threshold?
- Does `vip = true` set the fee to 0?
- When subtotal is negative, does the API return a value or throw an exception?
- When a dependency fails, does the caller produce any side effects?

**Warning:** Characterization tests can capture **existing bugs**. Before treating a behavior as a contract to preserve, cross-check requirements and business owners. If buggy behavior needs fixing, separate the bug fix from refactoring and update tests to right expectations.

## 4. Choose Checks by Change Scope, Not Habit

No single command set is optimal for every refactoring step. Pick checks based on **blast radius** and **risk type**.

| Change Step | Immediate Check After Step | Supplementary Check at Appropriate Milestone |
| --- | --- | --- |
| Rename local variable, extract pure expression | Compile + direct unit tests, read diff | Broad tests pre-merge if relevant |
| Change method or constructor signature | Compile affected callers + unit tests | Integration/contract if public cross-module API |
| Extract fee policy | Unit tests for boundaries, errors, consumers | Integration tests verifying real wiring |
| Swap JDBC adapter or transaction handling | Integration tests against representative DB | Concurrent update, migration, related system tests |
| Change DTO/serialization or HTTP error mapping | Compile + contract tests | Integration/E2E for API consumption flows |
| Reorder operations or convert to async | Tests for ordering, errors, cancellation, side effects | Integration/concurrency/system tests per risk |
| Refactor path handling, uploads, authorization | Validation/authorization tests, fitting static checks | Security/integration tests at real boundaries |
| Optimize cache, algorithm, or pagination | Behavioral unit tests and edge cases | Benchmarks/profiling on representative data, load tests if needed |
| Transfer ownership of stream/connection/executor | Close/shutdown tests on success and error | Integration, pool/thread/handle metrics |
| Adjust runtime-loaded config or dependencies | Build and config/startup checks | Smoke tests in target environment |

**Compiling is cheap and helpful**, yet it catches neither wrong formulas, SQL mistakes, async ordering bugs, nor permission leaks. Conversely, running full E2E after every small helper extraction wastes time without proportional evidence.

### 4.1. Two Complementary Verification Loops

Checks can be split into:

- **Inner loop (fast):** compiler, focused unit tests, linters/formatters, or static checks near the edit. Run after each meaningful step for quick feedback.
- **Outer loop (broad):** broader unit suites, integration/contract tests, key E2E flows, performance or security checks when relevant. Run at boundary milestones, before merge, before release, and in CI per policy.

```mermaid
flowchart LR
    STEP["Small refactoring step"] --> FAST["Fast checks<br/>compile + relevant tests"]
    FAST --> CHECK{"Passed?"}
    CHECK -->|"No"| FIX["Isolate and fix"]
    FIX --> FAST
    CHECK -->|"Yes"| NEXT["Next step"]
    NEXT --> MILESTONE["Boundary milestone / ready to merge"]
    MILESTONE --> BROAD["Broad test suite and specialized checks"]
```

**The inner loop does not replace the outer loop.** It catches bugs close to where they arose; the outer loop catches multi-component interactions invisible to local tests.

## 5. Running Java 17 Example: Extracting Shipping Fee Rules Step by Step

Suppose a quoting app has these rules:

- VIP customers get free shipping.
- Regular customers with merchandise subtotal from **300,000 VND** get free shipping.
- Regular customers below threshold pay **30,000 VND**.
- Negative subtotal is invalid.
- The method returns **subtotal plus fee**; no order persistence or payment yet.

We want to extract the fee policy out of the total-calculation class so it can be tested and reused later. **The goal is refactoring, without changing any business thresholds or conditions.**

### 5.1. Initial State

```java
final class QuoteTotals {
    long totalVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                    "Subtotal must be nonnegative");
        }

        long shippingFeeVnd = 30_000L;
        if (vip || subtotalVnd >= 300_000L) {
            shippingFeeVnd = 0L;
        }

        return Math.addExact(subtotalVnd, shippingFeeVnd);
    }
}
```

The class is small, yet a new feature may need the same fee policy in checkout. Do not rush to edit both flows yet; first **protect existing behavior**.

### 5.2. Step 0 — Establish Baseline and Add Boundary Tests

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class QuoteTotalsTest {
    private final QuoteTotals totals = new QuoteTotals();

    @Test
    void chargesStandardFeeJustBelowThreshold() {
        assertEquals(329_999L,
                totals.totalVnd(299_999L, false));
    }

    @Test
    void givesFreeShippingExactlyAtThreshold() {
        assertEquals(300_000L,
                totals.totalVnd(300_000L, false));
    }

    @Test
    void vipGetsFreeShippingBelowThreshold() {
        assertEquals(50_000L,
                totals.totalVnd(50_000L, true));
    }

    @Test
    void rejectsNegativeSubtotal() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> totals.totalVnd(-1L, false));

        assertEquals("Subtotal must be nonnegative",
                error.getMessage());
    }
}
```

JUnit 5 tests confirm **happy path, boundary, and input errors**. Asserting the exception message in this example reflects wanting to keep the exact existing message. In real projects, lock messages only if part of a committed contract; many APIs commit only error codes or exception types.

**Appropriate check at this point:** compile the project/relevant sources and run `QuoteTotalsTest`. If the baseline fails because current behavior already differs, investigate before extracting.

For example, in a **Gradle project configured with JUnit 5 and suitable test filters**, an illustrative command is:

```bash
./gradlew test --tests '*QuoteTotalsTest'
```

This is a **reference command for study**, not a command executed on a repository in this lesson. If your project uses Maven or another build layout, run its equivalent. Never guess build setups from folder names alone.

### 5.3. Step 1 — Extract a Pure Method Inside the Same Class

Before creating a new class, separate the fee decision into its own method:

```java
final class QuoteTotals {
    long totalVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                    "Subtotal must be nonnegative");
        }

        long shippingFeeVnd = shippingFeeVnd(subtotalVnd, vip);
        return Math.addExact(subtotalVnd, shippingFeeVnd);
    }

    private static long shippingFeeVnd(
            long subtotalVnd, boolean vip) {
        return (vip || subtotalVnd >= 300_000L)
                ? 0L : 30_000L;
    }
}
```

**Change scope:**

- Conditional logic moves from `totalVnd` body into a private helper.
- No changes to threshold, fee rate, negative-subtotal validation order, or return type.
- No changes to constructors, dependencies, database, or public API.

**Appropriate checks:** compile + re-run `QuoteTotalsTest`; then inspect the diff to verify `>=` did not accidentally flip to `>`.

If the `300_000` test fails, the bug is immediately isolated to the extraction just performed. No need to wait through more refactorings to investigate.

**Evidence after Step 1:** Within tested inputs, extraction preserved observed results. It has not proven equivalence across all `long` values, nor checked any cross-module changes.

### 5.4. Step 2 — Move Policy Into a Dedicated Class

Next, create `ShippingFeePolicy`:

```java
final class ShippingFeePolicy {
    long feeVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                    "Subtotal must be nonnegative");
        }

        return (vip || subtotalVnd >= 300_000L)
                ? 0L : 30_000L;
    }
}
```

Have the total calculator use the new policy while retaining the old constructor:

```java
import java.util.Objects;

final class QuoteTotals {
    private final ShippingFeePolicy shipping;

    QuoteTotals() {
        this(new ShippingFeePolicy());
    }

    QuoteTotals(ShippingFeePolicy shipping) {
        this.shipping = Objects.requireNonNull(shipping);
    }

    long totalVnd(long subtotalVnd, boolean vip) {
        long feeVnd = shipping.feeVnd(subtotalVnd, vip);
        return Math.addExact(subtotalVnd, feeVnd);
    }
}
```

In this version:

- `QuoteTotals.totalVnd` still takes `long` and `boolean` and returns `long`; the no-arg constructor stays.
- `ShippingFeePolicy` owns negative-subtotal checking and fee calculation.
- `QuoteTotals` coordinates the policy with total addition.
- When subtotal is negative, the policy throws **before** addition occurs, matching the initial version.
- Class and method names clarify responsibilities, yet **object wiring has changed**.

**Immediate checks after Step 2:**

1. Compile to spot invalid call sites or imports.
2. Run `QuoteTotalsTest` to verify the old contract.
3. Add/run `ShippingFeePolicyTest` directly for the new rule.
4. If the edit changed application DI configuration, check assembly at the appropriate component/integration level.

Direct policy test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void appliesSameThresholdAndVipRules() {
        assertEquals(30_000L, policy.feeVnd(299_999L, false));
        assertEquals(0L, policy.feeVnd(300_000L, false));
        assertEquals(0L, policy.feeVnd(50_000L, true));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.feeVnd(-1L, false));
    }
}
```

**Note on code organization:** The three versions of `QuoteTotals` in steps 0, 1, and 2 are **snapshots over time**, not three definitions placed together in one package. When practicing, keep only the **current version** of the class and matching tests.

### 5.5. Step 3 — Connect Another Consumer to the Shared Policy

Suppose checkout needs the same policy and previously duplicated the threshold. Inject the shared dependency via constructor:

```java
import java.util.Objects;

final class CheckoutTotals {
    private final ShippingFeePolicy shipping;

    CheckoutTotals(ShippingFeePolicy shipping) {
        this.shipping = Objects.requireNonNull(shipping);
    }

    long totalVnd(long subtotalVnd, boolean vip) {
        long feeVnd = shipping.feeVnd(subtotalVnd, vip);
        return Math.addExact(subtotalVnd, feeVnd);
    }
}
```

Consumer test for both calculators:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ConsumersUsePolicyTest {
    @Test
    void quoteAndCheckoutAgreeAtThreshold() {
        ShippingFeePolicy policy = new ShippingFeePolicy();
        QuoteTotals quote = new QuoteTotals(policy);
        CheckoutTotals checkout = new CheckoutTotals(policy);

        assertEquals(300_000L, quote.totalVnd(300_000L, false));
        assertEquals(300_000L, checkout.totalVnd(300_000L, false));
    }
}
```

**Verification needs grow** because two consumers now depend on it:

- Compile consumers, checking signatures and constructors.
- Run unit tests for the policy and both consumers.
- If real controllers/services use DI or factories, run integration tests confirming real instances receive the right policy.
- If quote and checkout are public APIs, consider contract/API tests ensuring responses retain pre-refactoring meanings.

At this step, a unit test instantiating objects via `new` may pass while live app wiring still injects the wrong bean or an old policy. That clearly illustrates why **check scope expands when refactoring crosses component boundaries**.

### 5.6. Step 4 — Broad Verification at Completion Milestone

Once small steps are green, before declaring refactoring done, examine real change scope:

- Compile the whole module or dependent modules.
- Run relevant unit suites and project-mandated static checks / quality gates.
- Run integration tests wiring consumers with real policies if wiring changed.
- Run contract tests if APIs, serialization, or external consumers could be affected.
- Run key E2E checks covering quote–checkout journeys if that is a change risk.
- Review the final diff: no stray duplicated thresholds remain, no accidental policy edits, no out-of-scope edits.

If database or external protocols did not change, **you do not need to run all DB and E2E suites after every small step**. However, pre-merge CI must satisfy project quality gates and test policies.

### 5.7. Checkpoint Table for the Example

| Milestone | Change | Focus Checks | Valid Conclusion |
| --- | --- | --- | --- |
| **Baseline** | No refactoring yet; describe existing behavior | Compile, `QuoteTotalsTest` boundaries & errors | Behavioral reference established |
| **Step 1** | Extract private helper | Compile + `QuoteTotals` tests | Conditions and observed outputs unchanged on test cases |
| **Step 2** | Extract `ShippingFeePolicy` and wire into `QuoteTotals` | Compile + policy tests, consumer tests; integration if wiring changed | Rule separated while old outputs stay protected |
| **Step 3** | Migrate checkout to shared policy | Compile + both consumers' tests + config check | Both consumers verified sharing policy within test scope |
| **Completion** | All refactoring steps green | Broad risk-based suites, static analysis, CI review | Broader evidence of change impact established |

**Important:** "Green tests" never automatically equals "100% behavior preserved". Conclusions always depend on **test scope, test data, and environment**.

## 6. What to Do If a Check Fails?

Running checks after every step pays off only if the team **responds with discipline to red results**.

### 6.1. Stop Expanding Scope

When a focused unit test fails right after extracting a helper, first:

1. Preserve or note the diff of the step just taken.
2. Identify which test failed, with which input, and which expectation broke.
3. Compare data paths and conditions **before vs. after that step**.
4. Fix the root cause or revert just that step.
5. Re-run required checks to confirm.
6. Advance to the next step only once passing, or when remaining risks are documented and handled per process.

Never mix fixing a failure with "cleaning up" neighboring classes further; that usually widens the investigation area.

### 6.2. Classifying Red Results

| Symptom | Appropriate Investigation |
| --- | --- |
| **Compile error** | Check signatures, imports, generics, visibility, return types, and affected callers |
| **Boundary unit test red** | Compare `> / >=` operators, constants, rounding, and validation order |
| **Ordering/side-effect test red** | Check whether moving code shifted write timing, event emission, or transactions |
| **Integration test red** | Check wiring, config, schemas, queries, connections, or real dependency contracts |
| **Contract test red** | Check JSON changes, status codes, required fields, and consumer semantics |
| **Static check red** | Inspect whether warning is new or baseline, applied rule, real risk; avoid blind suppression |
| **Flaky test** | Compare with baseline, check shared state, clocks, thread scheduling, dependencies; never mark PASS |
| **Environment error** | Verify test environment, permissions, services, versions; separate infra failures from code regressions |
| **Benchmark degradation** | Check workload, noise, warm-up, sample counts, and real hot-path changes |

Sometimes a failure was not caused by the latest step. Yet that must be an **evidence-backed conclusion**, not a default excuse when tests annoy you.

### 6.3. Never "Fix Tests to Turn Green" by Dropping the Contract

Practices that undermine evidence:

- Changing expected values to match new wrong output without a requirements change.
- Adding `@Disabled` to red tests just to pass CI.
- Raising timeouts indefinitely to hide race conditions or deadlocks.
- Replacing all integration tests with mocks and claiming the DB is verified.
- Deleting side-effect assertions because they are tricky to stabilize.
- Adding `@SuppressWarnings` without understanding new warnings.

If the **contract intentionally changed**, label it a functional change, update tests to the new spec, and assess consumer impact. If only refactoring, a red test on old behavior is a signal to investigate.

## 7. Not All Checks Run at the Same Cadence

Feedback speed matters: a check cycle taking seconds encourages small steps; if every check takes half an hour, authors tend to batch huge edits before testing.

Still, **running only fast tests** misses boundary bugs.

### 7.1. A Pragmatic Cadence Layering

| Cadence | Typical Checks | Goal |
| --- | --- | --- |
| **After a meaningful small step** | Compile, focused unit tests, relevant lint/format checks | Fast feedback and fault localization |
| **After changing a boundary** | Integration, contract, concurrency, or security tests at that boundary | Verify re-wired components |
| **After a stable group of steps** | Larger unit suites, module static analysis, component tests | Catch wider ripples before piling on edits |
| **Before merge / CI gate** | Mandatory quality gates and policy-defined broad suites | Broad evidence for review and integration |
| **Pre/post-deployment when warranted** | Smoke tests, health/metric checks, canary, behavior monitoring | Catch live configuration and environment issues |

**There is no rigid rule** like "run full tests every three lines" or "run tests once at PR time". The right trigger is whenever **a type of contract or boundary could just have changed**.

### 7.2. Test Selection Can Miss Things

A test-selection tool using changed files or import graphs can save substantial time. However, accuracy depends on graph completeness and configuration:

- Reflection and runtime DI create dependencies invisible statically.
- SQL, migrations, config, schemas, and resource files may sit outside import graphs.
- Changing a shared library can affect modules missed by simple filters.
- Build plugins, generated code, and environment settings alter behavior indirectly.

Thus, **focused tests give early feedback, not an excuse to skip broader integration checks at final milestones**.

### 7.3. Avoid Lumping All Checks Into One "Test" Button

Ideally, CI results distinguish:

- Did compilation or type checking fail?
- Which unit and test case failed?
- Did integration tests hit infrastructure errors or assertion failures?
- Which contract broke compatibility?
- Which security/static analysis rule raised new findings?
- Were any tests skipped or disabled?

**Specific, actionable** feedback leads to faster fixes than a vague "Build failed".

## 8. Quality Checks Beyond Unit Tests: Pick the Right Moment

Refactoring can accidentally affect properties invisible to return-value tests.

### 8.1. Databases and Transactions

If changing where `Connection` opens, moving queries to repositories, or shifting transaction boundaries, verify:

- Real queries work on supported schemas and versions.
- Connections return to pools on both success and exceptions.
- No partial data writes violate error contracts.
- Database constraints and concurrent updates hold.
- Migrations do not make historical data unreadable.

**Unit tests with fake repositories cannot prove these**; run integration tests at the real boundary.

### 8.2. Async and Processing Order

Switching:

```java
store.save(order);
sender.sendConfirmation(order);
```

into a `CompletableFuture` pipeline, though shorter, can change **when** notifications go out and **when** the method returns.

Verify:

- Sending starts only after saving completes successfully.
- If saving fails, is a wrong notification sent?
- If sending fails, is saved state handled appropriately?
- Who observes future exceptions, and who handles retries?
- On cancellation or timeout, did any side effects occur?
- Is any unsafe mutable state shared across tasks?

When testing multithreading, prefer deterministic synchronization tools like `CountDownLatch` or futures with timeouts over `Thread.sleep`. One passing concurrent test run never proves zero race conditions; pick suitable invariants and workloads.

### 8.3. Security and Access Control

If refactoring moves permission checks from controllers down into services, ensure **every entry path** (HTTP, jobs, queues, test helpers) still goes through authorized checkpoints. Tests should cover allowed users, denied users, and cross-tenant resources.

Compiling and pure pricing unit tests **are not evidence** that authentication/authorization boundaries survived refactoring.

### 8.4. Performance and Resources

Swapping loops for streams, adding caches, raising object allocations, or changing pagination can leave result tests green while latency or heap spikes.

When performance matters, you need:

- Representative workloads and data.
- Pre-refactoring baseline measurements.
- Post-refactoring comparisons under reproducible conditions.
- Tracking percentile latency, throughput, allocations, or relevant resources.
- Avoiding conclusions from un-warmed runs or mismatched loads.

Shorter methods are not automatically faster. Conversely, readability gains can justify tiny CPU costs if SLAs remain satisfied and maintenance gains outweigh them. Decide based on contracts and measurements.

## 9. Running Checks Means More Than Watching Green/Red

A useful verification note includes at least four parts:

1. **Check:** Which compile, test, static analysis, contract check, or measurement?
2. **Scope:** Which files, modules, consumers, databases, environments, and datasets?
3. **Result:** Pass, fail, skip, timeout, flaky, new warnings vs. baseline?
4. **Bounded conclusion:** What does this evidence support trusting, and what remains unverified?

Example:

> "After extracting `ShippingFeePolicy`, compilation and fee-threshold unit tests are green. This supports concluding the calculation and tested edge cases stayed intact. We still need integration tests confirming live checkout wires the right policy."

This is far more valuable than "Ran tests, looks good", because reviewers see **the scope of evidence**.

### 9.1. Separate Results From Different Sources

Never casually add "100 unit tests + 1 integration test = 101 equal pieces of evidence". Different test types answer different questions:

- Unit tests: an isolated rule or behavior holds on selected cases.
- Integration tests: real components collaborate properly at a chosen boundary.
- Contract tests: provider and consumer agree on communication expectations.
- System/E2E tests: an assembled journey works per scenario.
- Static analysis: configured analysis rules found no matching violations.
- Performance tests: measurements under specified workloads and environments.

**Test count never replaces assertion quality or representativeness.**

### 9.2. Coverage and Mutation Testing Are Supplementary Signals

**Coverage** shows which code executed by line/branch metrics; it does not guarantee assertions detect wrong outputs. A test merely calling `policy.feeVnd(...)` with no assertions boosts coverage while protecting zero contracts.

**Mutation testing** helps gauge test strength: deliberately flipping `>=` to `>` to see if boundary tests catch the difference. Yet runtime cost and supported mutators are limited. You do not need mutation testing after every variable rename; it shines when hardening tests on risky business logic.

## 10. Designing Checkpoints for a Pull Request

A refactoring pull request can structure reviewable milestones:

| Checkpoint | Contents | Gate Before Moving On |
| --- | --- | --- |
| **C0 – Baseline** | Tests recording old behavior, invariants, known bugs | Baseline scope and results clear |
| **C1 – Minor structure** | Rename/extract private methods, no public API changes | Compile and focused tests pass |
| **C2 – Split responsibility** | Create policy/port and connect callers | Compile, unit tests, relevant static analysis pass |
| **C3 – Real boundaries** | Wire DI/adapters or update consumers | Appropriate integration/contract tests pass |
| **C4 – Completion** | Cleanup, docs, diff review | Broad CI suites pass; zero unexplained regressions |
| **C5 – Post-deploy if needed** | Monitor operational metrics of affected flows | No contract drift or new risk signals in monitored window |

Not every PR needs all six milestones. A small local refactoring may only need C0, C1, and C4; transaction or public API edits lean heavily on C3 and C5.

### 10.1. Separating Refactoring From Functional Changes

For example, the team wants to raise the free threshold from 300,000 to 350,000 VND:

- **Refactoring milestone:** Move current `>= 300_000` condition into `ShippingFeePolicy`; old tests stay green.
- **Business-change milestone:** Update policy to `>= 350_000` and update tests per new requirements.
- **Integration milestone:** Confirm both quote and checkout apply the new policy, response data matches contract, and config is right.

This split lets reviewers see **exactly when behavior intentionally changed** and makes out-of-scope deviations easier to spot.

### 10.2. Small Commits and Reversibility

Checkpoints passing checks can become meaningful commits, e.g.:

```text
test: characterize shipping fee boundaries
refactor: extract shipping fee decision
refactor: move shipping rule into policy
refactor: wire checkout to shipping policy
```

These are **commit message examples**, not commands mutating any repository. When working on shared branches, be careful not to undo others' work. Overly huge commits hinder diff comparison, bisecting regressions, and targeted reverts; tiny meaningless commits create noise too.

## 11. Automated Checks in CI and Reviewer Responsibilities

Local checks give fast feedback, while CI enforces **a shared verification environment and policy** prior to integration.

Illustrative pipeline:

```mermaid
flowchart LR
    PR["Refactoring pull request"] --> BUILD["Compile / type checking"]
    BUILD --> STATIC["Policy-based static analysis"]
    STATIC --> UNIT["Unit tests"]
    UNIT --> INT["Integration + contract tests"]
    INT --> E2E["Key E2E if needed"]
    E2E --> REVIEW["Review diff, risks, and evidence"]
```

In practice, many steps run **in parallel** to save time. The diagram's sequence illustrates verification groups to consider, not a strict sequential mandate for all projects.

### 11.1. What Should a Useful PR Report State?

- **Refactoring goal:** Which structure changed, why, and which behavior must stay?
- **Affected boundaries:** Which modules, APIs, adapters, schemas, and consumers?
- **Checkpoints:** How was each major step verified?
- **Concrete results:** Which compile/test/static checks passed; what did not run and why?
- **Remaining risks:** Missing tests, non-representative environments, uncovered concurrency?
- **Comparison data:** If performance/resources are involved, baseline and post results?
- **Rollout plan:** If runtime behavior is touched, what rollout/rollback controls and monitoring apply?

Never post just a screenshot of green checkmarks without knowing which commit, scope, or skipped tests they represent.

### 11.2. Reviewers Check More Than "Did Tests Run?"

Reviewers should also ask:

1. Were business conditions transferred **with exact semantics**?
2. Was any error path or side effect dropped?
3. Was a wrong shared abstraction forced between independent responsibilities?
4. Do tests assert behavior, or merely execute methods for coverage?
5. Do new names and locations clarify responsibilities?
6. Did any runtime boundary change without coverage from focused checks?

**Automated checks and reviews complement each other.** Tests verify specified and observed behaviors; reviews catch omitted assumptions and unsound architectural shifts.

## 12. Common Mistakes When Checking During Refactoring

### 12.1. Running All Tests Once at the End

After dozens of accumulated steps, bugs are hard to isolate. Run fast-enough checks at meaningful checkpoints; broad suites remain essential at key milestones.

### 12.2. Running Full E2E After Every Minor Edit

This slows feedback needlessly. Favor compilation and relevant tests during local edits, running E2E for risky boundaries/journeys and CI gates.

### 12.3. Equating Green Compilation With Right Behavior

`javac` catches syntax/type errors and some structural contracts, yet it does not know if fee math is right or access control holds.

### 12.4. Ignoring Red Tests Because "We're Still Refactoring"

If refactoring is expected to preserve behavior, a valid red test signals something to investigate. Do not stack further edits without understanding why.

### 12.5. Changing Tests to Match New Outputs Without Checking Requirements

This accidentally legitimizes regressions as accepted behavior. If requirements changed, separate the functional milestone and document rationale.

### 12.6. Over-Coupling Tests to Implementation Details

Tests asserting private helper invocation counts break during valid refactorings even when external behavior holds. Prioritize outcomes, errors, and side effects per **observable contracts**; test interactions only when counts/order are true requirements.

### 12.7. Skipping Error Paths and Boundary Values

A test with `subtotal = 500_000` stays green whether using `>` or `>=`. You need `299_999` and `300_000` to guard spots easily flipped by mistake.

### 12.8. Relying Solely on Mocks When Changing Real Adapters

Mocks confirm a call occurred, not that real SQL, transactions, JSON mapping, or configs work. Choose matching integration/contract tests.

### 12.9. Using `Thread.sleep` as Proof of Ordering

Sleeping never guarantees another task finished. Use explicit signals, futures, latches, or contracted events when testing async flows.

### 12.10. Reporting Green When Tests Skipped or Hit Environment Errors

Skipping integration tests due to missing databases does not mean integration passed. Report **NOT RUN/BLOCKED** and missing evidence scope, never PASS.

### 12.11. Not Reading the Diff After Tests Turn Green

Tests do not cover every behavior, and refactoring can accidentally add unwanted imports, change logging, alter config, or shift contracts. Reviewing diffs is a cheap, vital check.

### 12.12. Thinking More Tests Are Always Better

Slow, flaky, or implementation-locked test suites make refactoring harder. Keep tests with right assertions, sensible isolation, and real risk focus.

## 13. Checklist After Every Meaningful Refactoring Step

Before advancing to the next step, verify:

1. **What is this step's goal?** Pure structure, or also a required behavior change?
2. **Is the diff within expected scope?** Any unintended edits or unfinished code?
3. **Which contracts might be affected?** Values, errors, state, APIs, transactions, concurrency, resources?
4. **Is there a valid baseline?** Were relevant tests originally green or had known failures?
5. **Did compilation pass?** Any missed signatures, imports, generics, or callers?
6. **Which focused tests guard this exact edit?** Boundary tests and key error branches?
7. **Did this step cross component boundaries?** If so, which integration/contract tests must run?
8. **Must any non-functional properties hold?** Security, performance, resources, async order?
9. **Are red tests explained and resolved?** Any ignored or disabled evidence?
10. **Can you step back cleanly?** Is the checkpoint clear enough to fix/revert independently?
11. **Are check results recorded with accurate scope?** Not calling NOT RUN a PASS?
12. **Have we hit a broad-test milestone?** After wiring changes, pre-merge, or pre-release?

If answers for a critical part are unclear, pause to narrow scope or add evidence instead of refactoring onward by inertia.

## 14. Self-Check Exercises

**Question 1.** Why is running checks after each complete step better than waiting until an entire module is refactored?

*Hint:* When failures occur, the edit window to investigate is smaller; you can fix or revert just that step. Broad suites at the end are still needed for wider ripples.

**Question 2.** You only renamed a local variable inside a pure method. Must you run the entire E2E suite after every file save?

*Hint:* Not by default. Compilation and direct tests give faster feedback; run broad suites at CI gates and proportionate to risk.

**Question 3.** After changing `subtotalVnd >= 300_000L` to `subtotalVnd > 300_000L`, the test with 500,000 VND stays green. What test is missing?

*Hint:* A test right at the 300,000 VND threshold; that value distinguishes the two operators. If the operator flip was unintended, this is a refactoring regression.

**Question 4.** A test was flaky before refactoring and keeps failing after a new step. Can you conclude the refactoring is right or wrong?

*Hint:* Not yet. Compare against the baseline, diagnose the nondeterminism, and check relevance; never mark PASS or blame refactoring without evidence.

**Question 5.** You moved fee logic into `ShippingFeePolicy` and policy unit tests are green, yet the controller injects the wrong configured bean. Which check type helps?

*Hint:* Integration/component tests booting the app with real wiring, or testing the relevant API journey. Unit tests using `new` directly never check runtime wiring.

**Question 6.** A refactoring moves saving orders and sending confirmations into an async pipeline. Is checking only the return value enough?

*Hint:* No. You must test dependency ordering, errors, cancellation, side effects, and who observes future outcomes.

**Question 7.** An integration test cannot run because the test database is down. Can you report all tests PASS because unit tests are green?

*Hint:* No. Explicitly report integration tests as **not run / blocked**. Unit test results never substitute for database evidence.

**Question 8.** Why might refactoring lower coverage while quality does not necessarily drop correspondingly?

*Hint:* Structural changes, line counts, and tool counting mechanics affect coverage. Look at assertions, protected behavioral boundaries, and actual test scope.

**Question 9.** Before splitting `OrderService` into two components, the team spots multiple pre-existing bugs. How should this be handled?

*Hint:* Establish baseline and desired contracts. Separate bug fixing from refactoring where possible; never record faulty behavior as permanent contract.

**Question 10.** Why might a test asserting a private method was called exactly three times be poorly suited to guard refactoring?

*Hint:* Refactoring can alter internal call mechanics without changing external behavior. Assert invocation counts only when counts are true requirements, such as preventing duplicate payments.

**Question 11.** A refactoring step shifts a repository's transaction boundary. What should you check beyond compiling and mocked unit tests?

*Hint:* Integration tests with a fitting database, commit/rollback, constraints, connection lifecycles, and concurrency when relevant. That is the real boundary touched.

**Question 12.** Why is diff review still needed even when all tests are green?

*Hint:* Tests only cover what was written and run. Diffs can reveal new dependencies, scope creep, altered logging/serialization, or untested assumptions.

## Key Takeaways

**In refactoring, make changes small enough to understand, complete enough to verify, and clear enough to reverse.** After each meaningful step, choose checks matching the behaviors and boundaries just touched: compiler and unit tests for fast feedback; integration/contract/concurrency/security/performance tests when risk warrants; broad suites and reviews prior to integration.

**Green checks are scoped evidence, not absolute guarantees.** When a relevant check turns red, never expand edits before understanding why. Once refactoring meets its goal, evaluate not only nicer structure or fewer lines, but also **contracts preserved, risks controlled, and safe modifiability increased**.

This habit turns "cleaning up code" into a verifiable chain of decisions, helping make Java source code **more reliable, understandable, and easy to change**.
