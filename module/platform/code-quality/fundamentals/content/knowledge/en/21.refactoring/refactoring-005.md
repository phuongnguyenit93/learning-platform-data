# Executing Small, Verifiable, and Reversible Steps

A team wants to improve an order-processing method that has become long and hard to understand. The tempting option is rewriting everything on a large branch—renaming classes, extracting repositories, adding new abstractions, and running tests at the end. If results go wrong, the team will have to hunt for the bug across dozens of simultaneous changes. Once deployed, if an incident occurs, reverting to the old version may not be simple either.

A safer approach is **refactoring in small steps, each with a clear goal, verification evidence, and a rollback plan**. Improving structure then becomes an observable sequence of decisions, rather than a rewrite where nobody knows when behavior started changing.

This lesson belongs to the **Refactoring** chapter of **CODE_QUALITY_FUNDAMENTALS**. Aligned with the module's goal—understanding the properties that determine whether source code is **reliable, understandable, and easy to change**—this lesson guides you in choosing refactoring steps small enough to protect behavior, separating structural changes from business changes, organizing reviewable commits, and distinguishing **reverting source code** from **rolling back a deployed system**.

## 1. What Is Refactoring, and What Is Not?

**Refactoring** is changing internal structure to make code easier to understand, test, or modify, while **preserving observable behavior under the active contract**.

Examples:

- Extracting a subtotal calculation snippet into a clearer method while keeping the same formula.
- Renaming local variable `x` to `subtotalVnd` without changing types or data.
- Separating pricing logic from report formatting while still returning the exact same result.
- Removing a pass-through forwarding layer with no separate responsibility after confirming no public contract depends on it.
- Moving an I/O dependency behind a clear boundary to test calculations independently without altering business behavior.

The following are **not purely refactoring**:

- Raising the free-shipping threshold from 500,000 VND to 600,000 VND.
- Fixing a bug where money was rounded incorrectly.
- Adding a field to a response that clients previously did not receive.
- Changing when emails are sent or events are emitted in a way callers can observe.
- Changing data write ordering in a way that alters transactions or retry capability.
- Altering data freshness by adding a cache.

Those changes may be necessary and valuable, yet they must be described as **behavior changes**, **bug fixes**, or **operational changes**, with matching tests and deployment processes. Calling everything "refactoring" makes it easy for reviewers to miss impacts.

### 1.1. Behavior to Preserve Is More Than Return Values

| Boundary | Question to Ask Before Editing |
| --- | --- |
| **Business results** | Do identical inputs yield the same totals, permissions, and states? |
| **Errors and exceptions** | Are error types, codes, and trigger conditions contractual with callers? |
| **I/O and side effects** | Are DB writes, emails, events, files, or API calls happening at different times? |
| **Ordering and atomicity** | Does it change write order, transaction boundaries, or recovery behavior? |
| **Concurrency** | Does it change shared state scopes, locks, or possible execution orders? |
| **Public contract** | Are method signatures, JSON, schemas, topics, or APIs used externally? |
| **Resources and performance** | Is there significant impact on memory, latency, or external call counts? |
| **Security** | Are access controls and data exposure limits maintained as required? |

Not every internal detail needs to stay identical. For example, how many times a private helper is called can change when extracting methods. What must hold is **the behavior that users, integrators, and relevant technical contracts are entitled to rely on**.

In some cases, legacy code has bugs. **Preserving bugs is not the final goal**; what matters is clearly separating the refactoring phase from the bug-fixing phase so everyone knows what output changed, why, and whether tests protect it.

## 2. Why Are Small Steps Easier to Verify and Revert?

A small change creates **fewer hypotheses to test at once**. When transitioning from a "green" state to a "red" state, the team knows the exact scope that just changed and can fix or revert immediately.

A pragmatic loop:

~~~mermaid
flowchart TD
    A[Pick one concrete structural problem] --> B[Keep baseline green]
    B --> C[Ensure tests protect behavior]
    C --> D[Perform one small transformation]
    D --> E[Quick verification and diff review]
    E --> F{Meets expectations?}
    F -- Yes --> G[Commit meaningful small milestone]
    F -- No --> H[Fix within small scope or revert]
    H --> B
    G --> I{More problems to solve?}
    I -- Yes --> A
    I -- No --> J[Integration verification and prepare handoff]
~~~

**A small step** does not mean "change strictly one line". An appropriate step is a change that can be clearly stated:

> "Move subtotal computation into `calculateSubtotalVnd`, keeping data, calculation order, and error conditions identical."

An overly large step might be "rewrite the whole checkout while adding a new payment policy". Too tiny a step can also add noise if a single logical change is fragmented into unreadable commits. The aim is **a verifiable, meaningful unit of change**, not chasing line counts.

### 2.1. Three Criteria for Choosing Step Size

1. **One primary reason:** reviewers can clearly state what is being improved.
2. **Fast evidence:** tests, structural checks, or behavioral comparisons run right after the step.
3. **Clear exit path:** you know how to return to the prior good state without untangling unrelated edits.

If one step changes input data, swaps SQL, shifts transactions, and adds caching together, finding the source of a failure becomes very hard. Split along boundaries.

### 2.2. Small-Step Refactoring Does Not Replace Design

Small steps still need a **sensible destination**. Randomly extracting methods can leave code with thin layers that are hard to follow and increase dependencies.

Before starting, describe the **current friction** and **sign of success**: for example, "to change the discount rule, only one policy and its tests need editing; report rendering no longer depends directly on pricing formulas".

This goal lets the team stop once the issue is solved, rather than endlessly splitting classes just to make the architecture look "clean".

## 3. Preparing a Baseline and Protective Evidence

Before refactoring, establish a **trustworthy starting state**:

- Code version, configuration, and environment in use.
- Whether relevant tests are passing or already failing beforehand.
- Which inputs, outputs, and business contracts must stay intact.
- Which external systems participate and require integration tests.
- Unclear behaviors or known pre-existing bugs.
- Ability to revert commits and roll back deployed versions.

You do not need 100% coverage to refactor. Yet for risky areas, you need **evidence sensitive enough to detect critical deviations**.

### 3.1. Characterization Tests vs. Spec-Based Tests

**Characterization tests** record observed behavior of current code. They help when legacy code has sparse documentation, convoluted branches, and risk of accidental changes.

However, if old behavior is wrong, snapshots or golden outputs can **freeze bugs**. Therefore:

- Mark test cases that only describe **current behavior**.
- For important rules, verify **expected** outcomes from specs or domain owners.
- If a bug is found, create a separate bug-fixing task with the right expectation.
- Never silently adjust expected values just to turn tests green during refactoring.

### 3.2. Choosing Discriminating Cases

For a discount policy with a threshold, test:

| Case | Input | What to Confirm |
| --- | --- | --- |
| VIP exactly at threshold | 500,000 VND | Discount applies |
| VIP just below threshold | 499,999 VND | No discount |
| Non-VIP above threshold | 800,000 VND | VIP discount does not apply |
| Invalid value | Negative total | Rejected per contract |
| Large value | Near `long` limit | Does not silently produce overflowed output |
| Text output | Values and line order | Report schema unchanged |

A test that runs the code yet only calls `assertNotNull` does not protect these behaviors. **Every test must have an oracle**: a reason to trust the expected outcome is right.

## 4. Running Java Example: Separating Pricing From Report Formatting

Suppose an application generates order reports. Current code handles both pricing calculations and presentation inside one method. The need is to **clarify responsibilities** so pricing policy updates do not drag in report-rendering code.

Illustrative contract:

- An order has a non-blank `orderId` and line items; unit price in integer VND is non-negative, quantity is positive.
- Subtotal before discount = sum of `unitPriceVnd × quantity`.
- VIP customers with subtotal of 500,000 VND or more receive a `subtotal / 10` discount, rounded down to integer VND.
- Amount due = subtotal before discount − discount.
- The UTF-8 report in this example uses `\n` line endings, intentionally **independent of** `System.lineSeparator()`.
- Addition, multiplication, and subtraction use `Math.*Exact` to detect numeric overflow.

These are **hypothetical rules for this lesson**, not policies of a specific system.

### 4.1. Input Data Model

Java 17 example using immutable records:

~~~java
import java.util.List;
import java.util.Objects;

record OrderLine(String sku, long unitPriceVnd, int quantity) {
    OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (unitPriceVnd < 0L) {
            throw new IllegalArgumentException(
                    "unitPriceVnd must not be negative");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "quantity must be positive");
        }
    }
}

record CheckoutOrder(
        String orderId,
        List<OrderLine> lines,
        boolean vip) {

    CheckoutOrder {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                    "orderId is required");
        }
        Objects.requireNonNull(lines, "lines");
        lines = List.copyOf(lines);
    }
}
~~~

`List.copyOf` takes a structural snapshot of the list and rejects `null` elements. It is a **shallow copy**; sufficient for the example since `OrderLine` holds only immutable fields. This is an input condition for both before and after versions, not validation added mid-refactoring.

### 4.2. Before Version: Right Behavior, Mixed Responsibilities

~~~java
final class LegacyCheckoutReport {
    String render(CheckoutOrder order) {
        long subtotalVnd = 0L;

        for (OrderLine line : order.lines()) {
            long lineTotalVnd = Math.multiplyExact(
                    line.unitPriceVnd(), (long) line.quantity());
            subtotalVnd = Math.addExact(
                    subtotalVnd, lineTotalVnd);
        }

        long discountVnd =
                order.vip() && subtotalVnd >= 500_000L
                        ? subtotalVnd / 10L
                        : 0L;

        long amountDueVnd = Math.subtractExact(
                subtotalVnd, discountVnd);

        return "orderId=" + order.orderId() + "\n"
                + "subtotalVnd=" + subtotalVnd + "\n"
                + "discountVnd=" + discountVnd + "\n"
                + "amountDueVnd=" + amountDueVnd + "\n";
    }
}
~~~

This code can produce the right result per the contract. The **design smell** lies in pricing formulas and report formatting living together. If more formats are added later or pricing rules change, maintainers may unintentionally touch both responsibilities.

Do not refactor by changing the discount algorithm, money type, text format, and class structure all at once. Let us walk through incremental steps with verification milestones.

### 4.3. Step 0 — Write Tests for Committed Outputs

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class LegacyCheckoutReportTest {
    private final LegacyCheckoutReport report =
            new LegacyCheckoutReport();

    @Test
    void preservesVipReportAtThreshold() {
        CheckoutOrder order = new CheckoutOrder(
                "O-01",
                List.of(new OrderLine("A", 250_000L, 2)),
                true);

        String actual = report.render(order);

        assertEquals(
                "orderId=O-01\n"
                        + "subtotalVnd=500000\n"
                        + "discountVnd=50000\n"
                        + "amountDueVnd=450000\n",
                actual);
    }

    @Test
    void preservesNonVipAndNoDiscount() {
        CheckoutOrder order = new CheckoutOrder(
                "O-02",
                List.of(new OrderLine("B", 300_000L, 2)),
                false);

        assertEquals(
                "orderId=O-02\n"
                        + "subtotalVnd=600000\n"
                        + "discountVnd=0\n"
                        + "amountDueVnd=600000\n",
                report.render(order));
    }

    @Test
    void preservesOverflowDetection() {
        CheckoutOrder order = new CheckoutOrder(
                "O-03",
                List.of(new OrderLine(
                        "C", Long.MAX_VALUE, 2)),
                false);

        assertThrows(ArithmeticException.class,
                () -> report.render(order));
    }
}
~~~

Expected outputs must be checked against the agreed contract, not pulled automatically from the old code. In the example, tests verify both **amounts and line order**. If the report format is a public contract, changing order or line breaks can impact clients too.

Once the baseline is green, the team can start changing structure. If initial tests are red, identify **pre-existing bugs** before blaming refactoring.

### 4.4. Step 1 — Extract Method for Subtotal Calculation

Replace the loop in `render` with a call:

~~~java
long subtotalVnd = calculateSubtotalVnd(order);
~~~

And move the **exact existing loop** into a private method:

~~~java
private static long calculateSubtotalVnd(CheckoutOrder order) {
    long subtotalVnd = 0L;

    for (OrderLine line : order.lines()) {
        long lineTotalVnd = Math.multiplyExact(
                line.unitPriceVnd(), (long) line.quantity());
        subtotalVnd = Math.addExact(
                subtotalVnd, lineTotalVnd);
    }
    return subtotalVnd;
}
~~~

Do not change calculation order, do not switch `Math.addExact` to `+`, and do not convert to a stream purely for style. **A step that only extracts a method** makes it easy to confirm old and new algorithms execute equivalently on the chosen inputs.

Checks after the step:

1. Code compiles.
2. Report, boundary value, and overflow tests remain green.
3. Diff contains only creating the method and replacing the loop with a call.
4. No new dependencies or side effects appear.

This is a **good stopping point**: if work is interrupted, the code remains in a valid, cleaner state.

### 4.5. Step 2 — Group Calculation Results in a Meaningful Object

When separating pricing from formatting, related values can be grouped into a data type:

~~~java
record PriceQuote(
        String orderId,
        long subtotalVnd,
        long discountVnd,
        long amountDueVnd) {}
~~~

Before moving logic to a new class, you can extract a `calculateQuote` method inside the old class returning `PriceQuote`. Then `render` reads each field of `PriceQuote`.

Because **text output format is unchanged**, old tests remain valid. Separate unit tests for `calculateQuote` can be added if the method is exposed package-wide or moved to a class with its own contract. Do not add a new abstraction merely to raise class counts; `PriceQuote` has value because it **represents a real business result** shared across steps.

### 4.6. Step 3 — Move Method to a Pricing Policy

Once the calculation method stands alone and tests protect its output, move it to `PricingPolicy`:

~~~java
final class PricingPolicy {
    PriceQuote quote(CheckoutOrder order) {
        long subtotalVnd = 0L;
        for (OrderLine line : order.lines()) {
            long lineTotalVnd = Math.multiplyExact(
                    line.unitPriceVnd(), (long) line.quantity());
            subtotalVnd = Math.addExact(
                    subtotalVnd, lineTotalVnd);
        }

        long discountVnd =
                order.vip() && subtotalVnd >= 500_000L
                        ? subtotalVnd / 10L
                        : 0L;

        long amountDueVnd = Math.subtractExact(
                subtotalVnd, discountVnd);

        return new PriceQuote(
                order.orderId(),
                subtotalVnd,
                discountVnd,
                amountDueVnd);
    }
}
~~~

This preserves the exact formula and validation order from the original example. The goal of this step is **moving ownership of responsibility**, not optimizing the formula.

When multiple packages or modules exist, ensure **proper dependency direction**: the pricing policy should not have to import report formatters, HTTP controllers, or JDBC just to calculate prices.

### 4.7. Step 4 — Extract Report Formatting

~~~java
import java.util.Objects;

final class CheckoutReportFormatter {
    private final PricingPolicy pricing;

    CheckoutReportFormatter(PricingPolicy pricing) {
        this.pricing = Objects.requireNonNull(pricing, "pricing");
    }

    String render(CheckoutOrder order) {
        PriceQuote quote = pricing.quote(order);

        return "orderId=" + quote.orderId() + "\n"
                + "subtotalVnd=" + quote.subtotalVnd() + "\n"
                + "discountVnd=" + quote.discountVnd() + "\n"
                + "amountDueVnd=" + quote.amountDueVnd() + "\n";
    }
}
~~~

Now:

- `PricingPolicy` owns pricing calculations.
- `CheckoutReportFormatter` owns text representation.
- `PriceQuote` expresses meaningful intermediate data.
- `CheckoutOrder` holds immutable inputs.

**Do not unilaterally switch the format to JSON or add new delimiters** in the same step. If you want to change the output contract, make that a separate change with tests and a compatibility plan.

### 4.8. Step 5 — Keep the Old Facade During Caller Migration

If `LegacyCheckoutReport` is called in many places, you do not have to update all callers right away. A compatibility class can stay:

~~~java
final class LegacyCheckoutReport {
    private final CheckoutReportFormatter formatter =
            new CheckoutReportFormatter(new PricingPolicy());

    String render(CheckoutOrder order) {
        return formatter.render(order);
    }
}
~~~

This is a **transition layer with clear purpose and lifecycle**, not a speculative abstraction kept "just in case". It allows internal restructuring while preserving the old call site. Once callers migrate and no compatibility dependency remains, it can be removed in another step.

Additional checks needed:

- Do consumers outside the repository use the old class/method?
- Does a framework load the class via reflection or DI?
- Do constructors or exceptions of the old facade have a different contract?
- Does instantiating dependencies inside the facade impact state, thread safety, or resources?

For this pure calculation example, a shared `PricingPolicy` holds no mutable state, so it fits. Never copy this instantiation pattern for HTTP clients, DB connections, or request-stateful objects without analyzing lifecycles.

## 5. Matching Verification to Each Step

Not every step needs to run a lengthy end-to-end suite. Yet every step needs **verification commensurate with its risk**.

| Step | Expected Change | Fast Verification | Additional Verification |
| --- | --- | --- | --- |
| Rename private variable | Better naming, no data change | Compile, relevant unit tests, diff review | Search strings/reflection if name might be used indirectly |
| Extract Method | Move identical logic | Unit tests, linter, compare calculation order | Error/overflow tests if region carries risk |
| Move Method | Change logic location | Behavioral tests and dependency check | Architecture tests, module wiring |
| Introduce Parameter Object | Group meaningful data | Validation, value, and nullability tests | Serialization/compatibility if part of public contract |
| Separate I/O from domain | Change boundary, keep use case | Unit tests with fakes, outcome tests | Adapter integration tests, transactions |
| Change public signature | May impact callers | Compile and contract tests | SDK compatibility, external consumers |
| Shift config/DI | Change instantiation or implementation wiring | Startup/wiring test | Smoke test in representative environment |
| Change database/schema | May exceed pure refactoring scope | Migration test | Mixed-version, rollback, backup/recovery per risk |

**Successful compilation does not prove business correctness**. Green tests only prove selected conditions. Place evidence layers where risk lives, rather than running a giant test suite ritualistically and ignoring what it actually covers.

## 6. Splitting Commits for Easy Review, Bisect, and Revert

A good refactoring commit should contain **one change with a clear rationale, left in a verifiable state**. Example reasonable history:

~~~text
1. test(checkout): protect report at VIP threshold and overflow
2. refactor(checkout): extract calculateSubtotalVnd
3. refactor(checkout): encapsulate calculation results in PriceQuote
4. refactor(checkout): move pricing policy to PricingPolicy
5. refactor(checkout): extract CheckoutReportFormatter
6. refactor(checkout): keep compatibility adapter, update callers
7. chore(checkout): remove old adapter once unused
~~~

Commit titles are illustrative, not a mandate for one specific convention. What matters is that reviewers can inspect **which behavior each step preserves or intentionally alters**.

### 6.1. Why Avoid Mixing "Refactoring + Bug Fix + Feature"?

When one PR simultaneously renames symbols, swaps the discount algorithm, and alters SQL, a failing test has too many possible causes. Rolling back may also undo an important bug fix or feature the team wanted to keep.

You can organize into:

- **Commits protecting current behavior.**
- **Pure refactoring commits.**
- **Bug-fix or requirements-change commits**, with dedicated tests proving new expected behavior.

Sometimes strict separation is impossible, such as changing an interface to fix a security bug. In that case, clearly state **which parts are behavior changes** and which are structural changes, along with risk assessment; never dishonestly label it "refactor only".

### 6.2. Independent Verifiability of Milestones

Ideally, after every commit you can:

1. Check out the exact code version.
2. Compile in supported configurations.
3. Run relevant tests.
4. Read the diff and understand the change without opening later commits.
5. Use `git bisect` or inspect history to pinpoint when a regression began if needed.

Short uncompilable intermediate states may exist locally in a workspace, yet **do not push a history full of untestable commits** if team workflows expect green commits. The goal is having multiple safe recovery checkpoints.

### 6.3. Illustrative Git Commands

~~~bash
# Illustrative commands only; not executed against any repository.
git status
git diff --check
git diff
git add path/to/changed-file.java
git commit -m "refactor(checkout): extract subtotal calculation"

# Inspect a single commit:
git show <commit-id>

# Undo impact of a shared commit with a new commit:
git revert <commit-id>
~~~

With `git revert`, conflicts must be resolved if subsequent commits depended on the change. **Reverting a commit does not guarantee returning the system to its prior state** if data was written, messages were sent, or migrations ran. Do not run `git reset --hard` on branches with unsaved work or shared branches without understanding the consequences.

This lesson does not require running Git commands; the commands above merely illustrate maintaining verifiable checkpoints.

## 7. Reverting Code and Rolling Back a System Are Two Different Things

A refactoring inside a pure calculation function can usually revert fairly easily. Yet a refactoring crossing **APIs, databases, message brokers, or external resources** can create states irreversible by Git alone.

| Change Type | Reverting Source Code | Additional Deployment Considerations |
| --- | --- | --- |
| Rename private method | Usually simple | Build and internal consumers |
| Move logic between classes | Can revert commit | Wiring/DI and deployment config |
| Rename public API | Can restore source | Upgraded clients, compatibility |
| Change database schema | Can revert migration file | New data, locks, indexes, and running app versions |
| Change event format | Can restore producer | Consumers already receiving new event version |
| Change payment write flow | Can restore handler | Sent transactions, retries, idempotency, reconciliation |
| Delete old read path | Can restore source | Can old data still be read? |
| Toggle feature flag | Can disable flag if designed properly | State and side effects already created by new path |

### 7.1. Reverting Source Code

A small refactoring commit changing only private structure with behavior-preserving tests is usually straightforward:

- Use the previous commit as baseline.
- Revert or restore the exact changed section.
- Re-run tests and verify new artifact.

This is **repository-level reversibility**.

### 7.2. Deployment Rollback

A deployed application may need to revert to a previous artifact, swap configuration, or turn off a feature flag. Yet rollback is only safe if **the old artifact can still read/write existing data and contracts**.

If the new version writes records in a schema the old version cannot parse, redeploying the old artifact can immediately break the service. Therefore, reversibility must be designed **before rollout**, not just assumed by having a "deploy previous" button.

### 7.3. Business Side Effects Do Not Undo Themselves

For example, the system already sent confirmation emails, transferred funds, or emitted messages consumed by other systems. Reverting code cannot "recall" all those side effects.

A separate plan is needed: idempotency, reconciliation, business compensation, duplicate-write prevention, distinguishing unknown states, and retry control. These belong to workflow reliability design, beyond internal refactoring.

## 8. Database Changes: Expand First, Contract Later

When refactoring includes schema changes, a common technique is **expand–migrate–contract**, allowing old and new app versions to coexist during the transition.

~~~mermaid
flowchart LR
    A[Old schema active] --> B[Expand: add compatible structure]
    B --> C[Migrate: write and read per transition contract]
    C --> D[Verify data and all consumers]
    D --> E[Contract: drop old structure]
~~~

### 8.1. Expand

Add new columns or tables in a way that **does not break reads/writes of the old version**. For example, add a nullable column so the old app continues working. Check migration impacts on locks, indexes, lock duration, and resources.

Not every schema change is compatible; examine the DB engine, column types, constraints, and write behavior of running apps.

### 8.2. Migrate

Shift data or deploy new read/write logic incrementally:

- Define the canonical source of truth during transition.
- If dual-writing is needed, design consistency checks and partial write-failure handling.
- Backfill data in recoverable batches without overloading the DB.
- Measure migrated record counts and unmappable cases.
- Verify state when old and new versions run concurrently.

Do not assume **writing to two places is atomic**. Two databases, two services, or DB plus message broker need proper transactional and recovery mechanisms.

### 8.3. Contract

Only drop old columns/tables once there is evidence:

- Old application versions no longer depend on them.
- Background jobs and external consumers are updated.
- Historical data has been migrated and is recoverable.
- Rolling back to the previous artifact is no longer a mandatory strategy, or another plan exists.

**Contract is usually the hardest step to undo.** Treat it as a separate change with clear timing and prerequisites, not bundled with "rename field in code".

## 9. Feature Flags as Transition Tools, Not Magic Rollback

When old and new paths must coexist during rollout, feature flags let you switch flows by user scope or environment. Yet two coexisting branches raise testing, configuration, and state risks.

A safe design should specify:

1. **Flag purpose:** version transition or enabling a new feature?
2. **Scope:** users, tenants, deployment regions, or traffic percentage?
3. **Safety conditions:** do both paths share the same input data and contractual outputs?
4. **Side effects:** does turning the flag off reverse written data?
5. **Observability:** how are errors, latency, and outcomes tracked per branch?
6. **Owner and removal deadline:** when is the old path no longer needed?

A flag **cannot guarantee rollback** if the new path writes data in a format the old path cannot read. Keeping flags forever also breeds **dead-branch code smells**, forcing every future change to account for two execution paths.

### 9.1. Shadow Execution Also Requires Caution

Running old and new logic in parallel and comparing results helps for **pure functions**, such as computing prices from an input snapshot. Yet you **must never** recklessly run functions with side effects twice, such as charging money, saving orders, or sending emails.

To shadow an I/O-heavy flow, isolate side effects or compare safely modeled results only, with proper permissions, cost limits, and data controls.

## 10. Refactoring Shared State and Concurrency

A seemingly simple structural change can break concurrency safety if it:

- Promotes a request-local variable to a singleton field.
- Shares an instance holding a mutable accumulator across threads.
- Moves `synchronized` outward or removes locks to "clean up code".
- Replaces a synchronized collection with an unsynchronized one.
- Alters the order of state reads/writes or transaction boundaries.

Unsafe example:

~~~java
final class SharedCounter {
    private int processed;

    void markProcessed() {
        processed++; // Not atomic across multiple threads.
    }
}
~~~

If refactoring introduces a shared `SharedCounter` where each task previously had its own counter, concurrent behavior has changed. Sequential unit tests can remain green.

When refactoring state, map out **who owns the data and its lifecycle**:

| State | Boundary to Preserve |
| --- | --- |
| Temporary pricing variables | Per-invocation |
| Request context | Never leaks to another request or thread pool |
| Metric counters | Thread-safe updates via appropriate library primitives |
| Balances / inventory | Transactions or business-level consistency mechanisms |
| Cache | Key, tenant, version, invalidation, and capacity limits |

Do not mix concurrency fixes into a function-renaming commit. If a race bug needs fixing, clearly document the behavior correction, design tests, and inspect reliability under real load.

## 11. Success Criteria: What to Check Beyond Green Tests?

A refactoring achieves its goal when:

- Committed behavior is **unchanged** within the defined scope.
- New code has **more recognizable** responsibilities and data flow.
- Upcoming business changes **require touching fewer unrelated places**.
- Tests are **readable and effective at catching defects**, not just higher in count.
- No new circular dependencies, shared mutable state, or hard-to-maintain APIs are introduced.
- Operational costs and performance stay within constraints.
- Good checkpoints and rollback paths can be identified if regressions appear.

Metrics like line count, Cyclomatic Complexity, or class count are only **supplementary signals**. Splitting one long method into ten meaningless methods can lower local complexity scores while raising navigation time. Deleting many lines can accidentally drop critical validation or error handling.

### 11.1. Measuring Impact Appropriately

| Refactoring Goal | Useful Evidence |
| --- | --- |
| Isolate domain logic from I/O | Unit tests run without DB; adapters have separate integration tests |
| Reduce coupling between modules | Inspect dependency direction, number of places edited when changing a contract |
| Improve readability | Reviewers explain flows and responsibilities without opening pointless extra classes |
| Ease edge-case testing | Tests have accurate business expectations at thresholds, errors, and missing state |
| Lower bug-fixing risk | Old bugs have regression tests, not just added snapshots |
| Preserve compatibility | Consumer contract tests, migration tests, or public API checks |
| Reduce operational risk | Monitor rollbacks, error rates, p95/p99, and data post-rollout |

Never claim "refactoring is 30% faster" without comparable-workload benchmarks. For most structural refactorings, **clarity of responsibility and modifiability** are the direct value; performance gains require separate evidence.

## 12. Things That Make Refactoring Hard to Revert

### 12.1. Changing Public Contracts Before Migrating Consumers

Renaming JSON fields or changing SDK signatures without a compatibility window can force multi-party coordination during rollback.

**Mitigation:** retain compatibility adapters, version contracts when needed, roll out consumers/producers in the appropriate order per strategy, and monitor legacy API usage.

### 12.2. Irreversible Persistent Data Changes

Dropping columns, lossy data merges, uncontrolled timezone shifts, or rounding money during migrations can make reverting to the old schema impossible.

**Mitigation:** design phased transitions, policy-compliant backup/recovery, data reconciliation, and deprecation plans for old versions.

### 12.3. Mixing Refactoring With Major Dependency Upgrades

Changing code, updating the Java runtime, switching frameworks, and upgrading JDBC drivers together introduces multiple regression sources.

**Mitigation:** separate dependency upgrades from structural changes when possible; use compatibility tests and note known library behavior changes.

### 12.4. No Way to Distinguish Before vs. After Failures

A flaky or pre-failing test suite leaves the team unable to tell if new errors came from refactoring.

**Mitigation:** record baseline, fix/quarantine unstable tests per process, keep before-and-after test outputs and configs for comparison.

### 12.5. Changing Widely Shared Components All at Once

Editing a widely used helper or core package simultaneously can affect dozens of modules.

**Mitigation:** identify consumers, introduce seams or adapters, migrate caller groups incrementally, and verify after each wave.

## 13. Selecting Refactoring Techniques in Small Steps

| Technique | When to Use | First Small Step | What to Keep or Check |
| --- | --- | --- | --- |
| **Rename Variable/Method** | Name misstates meaning | Rename locally with tooling support | Public API, reflection, serialization |
| **Extract Method** | Logic block has a clear responsibility | Extract verbatim without altering formula | Execution order, exceptions, mutable variables |
| **Inline Method/Class** | Layer only forwards calls | Inline at least-used call site first | Public contract or runtime hooks |
| **Move Method** | Logic lives in wrong object | Move a pure calculation to suitable type | Dependencies and state access |
| **Introduce Parameter Object** | Multiple parameters share a concept | Add type, adapt old callers if needed | Nullability, validation, serialization |
| **Extract Interface / Port** | I/O boundary truly needs isolation | Define narrow contract per use case | Integration errors, transactions, lifecycle |
| **Replace Conditional with Polymorphism** | Multiple real, independent variants exist | Extract one tested variant | Right policy selection, config, fallbacks |
| **Split Phase** | One function mixes data prep and calculation/writes | Clearly separate one data phase | Side-effect order, snapshots, concurrency |
| **Strangler migration** | Replacing a large component piece by piece | Shift one clear route/flow | Routing, state, compatibility, rollback |

Techniques are not goals in themselves. If `Extract Interface` spawns meaningless layers, or polymorphism for two tiny conditions hurts readability, it may not be a practical improvement.

## 14. Controlling Scope: Knowing When to Stop

A common difficulty during refactoring is spotting many other problems "while we're here". While separating pricing from reporting, the team might be tempted to:

- Switch money types from `long` to `BigDecimal`.
- Add multi-currency support.
- Rename all packages.
- Migrate the whole app to a new DI framework.
- Redesign API error responses.
- Rewrite SQL and add caching.

Those items may make sense long term, yet each is a **separate goal** with its own risks. Log them in a follow-up backlog rather than automatically bundling them into the current PR.

A simple rule:

> If you cannot express the next change as a step preserving the same contract, easy to verify and easy to revert, **pause to spin off a separate requirement or plan**.

This does not block improvements. It keeps progress tied to clear milestones, helping the team ship value without waiting on a giant rewrite.

## 15. Checkpoint-Based Refactoring Plan Template

You can use a brief template to align authors and reviewers:

~~~markdown
### REFACTOR-005 — <code area and friction to address>

Goal:
- Current structural issue:
- What must become easier after refactoring:
- What MUST NOT change in behavior:

Scope:
- Involved classes/modules and consumers:
- Public APIs, DB, events, config, or permission boundaries:
- Unverified assumptions:

Baseline:
- Commit/version and config:
- Active unit/integration/contract tests:
- Known bugs and flaky tests:
- How to reproduce key behaviors:

Small Steps:
1. <step one> — verification check — rollback path
2. <step two> — verification check — rollback path
3. <step three> — verification check — rollback path

Checkpoints:
- When to commit for a green state:
- When review or integration tests are needed:
- If deployment rollback happens, are artifacts and data compatible?

Definition of Done:
- Evidence behavior is preserved:
- Evidence structure improved:
- Side effects/performance/resources did not degrade past limits:

Stop or Revert Triggers:
- Which errors, metrics, or contract deviations trigger it?
- Decision owner:

Separate Follow-Up Work:
- Bug fixes, requirements changes, optimizations, or migrations needing separate PRs:
~~~

You do not need the full template for renaming a private variable. It is valuable when refactoring spans multiple layers, multiple reviewers, or production deployment impacts.

## 16. Common Misconceptions

**"Refactoring means making code run faster."** Not necessarily. The focus is structure and modifiability while preserving contractual behavior. Performance optimization is a separate goal requiring measurements.

**"Green tests mean refactoring is 100% safe."** No. Tests may miss edge data, ignore side effects, or rely solely on mocks. Choose evidence according to real risk.

**"Small step means one line per commit."** No. A small step is a unit that can be understood, verified, and reverted, not a rigid line limit.

**"With Git, rollback is always easy."** Git helps revert source code; it does not automatically undo databases, emails, messages, transactions, or APIs already consumed externally.

**"To refactor, you must fix every bug you spot along the way."** No. Document them and prioritize critical fixes, yet separate behavior corrections from structural changes when possible to keep evidence clean.

**"Changing a private class cannot affect anything outside."** Not certain. Reflection, dependency injection, serialization, and name-based configuration can create usages hidden from compile-time searches.

**"One big refactoring saves review effort."** It may reduce PR count, yet it inflates diff size, obscures root causes of bugs, and makes partial reverts hard. Appropriate batch size depends on context, not bundling more edits.

**"Characterization tests always describe right behavior."** They only describe current behavior; distinguish them from business-confirmed oracles.

**"Every Extract Method improves quality."** No. Extracting without clear names and responsibilities can increase navigation overhead.

**"Feature flags guarantee one-click rollback."** Not if the new path already wrote side effects or schemas the old path cannot understand.

**"Stopping a refactoring midway means failure."** No. A chain of verified checkpoints lets the team pause in a healthy state and resume later, instead of getting stuck on an unmergeable branch.

**"Integration tests can be skipped if only structure changed."** Not when edits affect wiring, I/O, contracts, transactions, or external consumers.

## 17. Applied Exercises

### Scenario A — Refactoring With a Bug Fix

A long quote function uses `>` instead of `>=` at the free threshold. The team wants to both Extract Method and fix the condition.

**Question:** How should it be split?

**Hint:** Confirm the spec and write a boundary test reproducing the bug. You can fix the bug in its own commit and run tests; then refactor in commits preserving the new right behavior. If the reverse order is required, document which tests capture old behavior and when the behavior correction occurs. Never claim the whole PR is refactoring only.

### Scenario B — Hard-to-Revert Refactoring Step

One PR renames a JSON field, drops a DB column, swaps an adapter, and rewrites a handler. Upon deployment, old consumers error out.

**Question:** Why is reverting hard? How should the sequence be redesigned?

**Hint:** Altering public contracts and persistent data can make the old artifact incompatible. Split into schema expand, verified reader/writer shift, consumer updates, data reconciliation, and contract later; plan rollback per phase.

### Scenario C — Unit Tests Pass Yet Wiring Fails

The team moves logic to `PricingPolicy` and tests via `new PricingPolicy()`. When deployed via the DI container, the app reports a missing bean.

**Question:** Which verification step lacked evidence?

**Hint:** Core tests only protect computation. When changing DI structure, startup/wiring tests or integration tests in real configuration are needed. Keep a compatibility adapter and switch wiring in a separate step.

### Scenario D — Created New Classes Yet Not Easier to Change

A 100-line function is split into 15 methods named `step1`, `process`, `handle`, while mutable state is passed through many parameters.

**Question:** Did it achieve the refactoring goal?

**Hint:** Fewer lines per method does not prove clear responsibilities. Evaluate naming, cohesion, dependencies, onboarding time, and how many spots change for one requirement. Group by domain concepts rather than mechanical splitting.

### Scenario E — Feature Flag Turned Off Yet Data Incompatible

The new path writes field `amount_minor_units` and stops updating the old field. When the flag turns off, the old read path lacks new data.

**Question:** Why did the flag not provide safe rollback?

**Hint:** Durable write behavior changed. You need a data compatibility strategy, a canonical source of truth, controlled dual-writes if necessary, mixed-version testing, and a recovery/reconciliation plan prior to rollout.

### Scenario F — Lacking Strong Tests to Protect Legacy Code

An ingestion job has no unit tests and depends on files, a database, and real time. The team wants to extract data validation logic.

**Question:** What should the first small step be?

**Hint:** Define input/output and error contracts, build safe fixtures, add integration/characterization tests for key scenarios, and then extract a pure validation function. Do not mock everything to the point where tests stop verifying the real job works.

### Scenario G — Small Steps Taken, Yet Tests Used Faulty Expecteds

The team refactors tax policy across several steps, and all tests pass because expected values came from buggy old code. Production still miscalculates.

**Question:** Is the issue step size or evidence?

**Hint:** Tests protected old behavior well, yet the oracle was not checked against the spec. Small steps localize changes, yet they cannot replace verifying right behavior. Add tax-rule tests and fix the bug as a separate behavior change.

## 18. Checklist Before, During, and After Refactoring

### Before Starting

- **Goal:** Which structural problem needs fixing, and how will improvement be known?
- **Behavior:** Which values, errors, side effects, and contracts must stay?
- **Baseline:** Which tests are green, which failures pre-exist, and on which version?
- **Scope:** Which code, modules, public APIs, DI, databases, and consumers are involved?
- **Risk:** Are data, permissions, money, concurrency, or availability at stake?
- **Exit path:** Can commits revert, old artifacts deploy, and new data be read?

### During Each Step

- **Single reason:** Is the change narrowly targeted without mixing unrelated work?
- **Diff:** Can code review clearly see changes and where behavior holds?
- **Verification:** Did compile, tests, static analysis, and suitable integration checks run?
- **Checkpoint:** Is there a healthy state to continue or stop?
- **Scope:** Did unintended business changes creep in?
- **Reversibility:** If this step fails, can we step back without discarding other fixes/features?

### Upon Completion

- **Outcome:** Is contractual behavior protected by sufficiently strong tests?
- **Structure:** Did responsibilities, naming, dependencies, and readability improve?
- **Integration:** Were wiring, external consumers, schemas, transactions, and security verified?
- **Deployment:** Is rollback truly compatible with created data and messages?
- **Monitoring:** Are error signals, latency, and legacy-path usage tracked?
- **Cleanup:** Do temporary adapters, flags, and old docs have owners and removal conditions?
- **History:** Can commits be read, verified, and reverted individually when needed?

## 19. Conclusion

**Safe refactoring is not refactoring that never has bugs; it is a process that makes discrepancies easy to spot early, easy to isolate, and paired with a pre-planned recovery path.** Small steps enable tests, reviews, and engineering judgment to supply evidence right at the moment of change.

For pure code, that usually means **keeping meaningful red/green tests, changing one responsibility at a time, and committing at healthy states**. For live systems, you must also weigh **API, data, transaction, and side-effect compatibility**—because reverting Git does not revert the outside world.

In **CODE_QUALITY_FUNDAMENTALS**, refactoring in small, verifiable, and reversible steps makes code **more reliable through regression evidence, easier to understand through explicit responsibilities, and easier to change by never gambling the entire system on a single rewrite**.
