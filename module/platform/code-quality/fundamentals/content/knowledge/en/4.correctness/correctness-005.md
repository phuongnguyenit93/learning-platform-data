# Control Flow and Paths That Must Be Examined

A method can return the right result for common cases yet still be wrong when input is empty, values sit near a threshold, exceptions occur, or multiple conditions hold simultaneously. To evaluate **correctness**, we must examine which branches the program actually takes and whether the outcome matches requirements on every path.

In code quality fundamentals, **control flow** describes the execution order of statements. Analyzing control flow uncovers missed paths, contradictory conditions, unreachable branches, and abnormal termination cases. It provides the foundation for designing meaningful tests, though the number of paths tested does not by itself guarantee the program is correct.

## 1. Distinguishing Conditions, Branches, and Paths

Consider this Java snippet:

~~~java
if (amount < 0) {
    throw new IllegalArgumentException("Invalid amount");
}

if (amount == 0) {
    return "EMPTY";
}

return "POSITIVE";
~~~

Concepts to separate clearly:

| Concept | Meaning | Illustration |
| --- | --- | --- |
| **Condition** | A boolean expression evaluating to true/false that affects execution decisions. | amount < 0 |
| **Branch** | Execution direction taken after a decision. | The true or false branch of an if statement. |
| **Path** | Sequence of steps/branches taken by an actual run from start to an observed exit point. | amount = 0: skips exception, returns EMPTY. |
| **Exit point** | Where the current flow stops or transfers control outward. | return, throw; in loops, break can exit the loop. |
| **Feasible path** | At least one valid input/state exists that causes execution to follow that path. | amount = -1 causes the throw branch to execute. |

In the example above, three input groups correspond to three main paths: **negative** (throws exception), **zero** (returns EMPTY), and **positive** (returns POSITIVE).

Not every imaginable branch combination is feasible. For instance, in a single run, **amount < 0** and **amount == 0** cannot both be true for the same `amount` value. When drawing or counting paths, check feasibility instead of mechanically multiplying branch counts.

## 2. Why Testing Only the “Happy Path” Is Insufficient

Suppose an author tests only `amount = 10` and receives `POSITIVE`. That check confirms one case, yet says nothing about:

- Whether **negative** values are rejected.
- Whether **0** is classified accurately.
- Whether the call **throws the right exception type** for invalid data.
- Whether adding a condition at the start of the method later accidentally blocks an existing path.

**Correctness** requires comparing actual behavior against the **specification**: valid conditions, expected results, mutated state, and cases that must be rejected. A test that executes a branch without proper assertions on outputs can still miss logic defects.

## 3. End-to-End Example: Shipping Fee Calculation

Suppose business requirements are finalized as follows:

1. Merchandise subtotal (`subtotalVnd`) **must not be negative**; negative values throw an error.
2. If merchandise subtotal is **500,000 VND or more**, the **base shipping fee** is 0; if lower, the base fee is **30,000 VND**.
3. Express delivery (`express`) adds **20,000 VND**.
4. Remote area (`remoteArea`) adds **15,000 VND**.
5. Surcharges still apply even when the base fee is 0.

A Java implementation where every decision is easy to read:

~~~java
public final class ShippingFeeCalculator {
    private static final int FREE_BASE_FEE_THRESHOLD = 500_000;
    private static final int BASE_FEE = 30_000;
    private static final int EXPRESS_SURCHARGE = 20_000;
    private static final int REMOTE_SURCHARGE = 15_000;

    private ShippingFeeCalculator() {}

    public static int calculate(
            int subtotalVnd,
            boolean express,
            boolean remoteArea) {

        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Subtotal must not be negative");
        }

        int fee = subtotalVnd >= FREE_BASE_FEE_THRESHOLD ? 0 : BASE_FEE;

        if (express) {
            fee += EXPRESS_SURCHARGE;
        }

        if (remoteArea) {
            fee += REMOTE_SURCHARGE;
        }

        return fee;
    }
}
~~~

The example uses **int** to focus on control flow, with small fixed fees and integer VND inputs. In real monetary problems, data types, value limits, rounding, and currency storage must be evaluated per system requirements.

### Control-Flow Diagram

~~~mermaid
flowchart TD
    A([Start]) --> B{"subtotalVnd < 0?"}
    B -- Yes --> X["Throw IllegalArgumentException"]
    B -- No --> C{"subtotalVnd >= 500000?"}
    C -- Yes --> D["fee = 0"]
    C -- No --> E["fee = 30000"]
    D --> F{"express?"}
    E --> F
    F -- Yes --> G["fee += 20000"]
    F -- No --> H{"remoteArea?"}
    G --> H
    H -- Yes --> I["fee += 15000"]
    H -- No --> J([return fee])
    I --> J
~~~

From the diagram, two exit kinds are clear:

- **Negative input:** terminates via exception; no fee is calculated.
- **Non-negative input:** sequentially decides base fee, express fee, remote fee, and returns.

### Path Matrix

For non-negative inputs, three independent decisions—**base-fee threshold, express, and remote area**—form **8 feasible combinations**. Negative inputs add one more path ending in an exception.

| Case | subtotalVnd | express | remoteArea | Expected Result |
| --- | ---: | :---: | :---: | ---: |
| C1 | 100,000 | false | false | 30,000 |
| C2 | 100,000 | true | false | 50,000 |
| C3 | 100,000 | false | true | 45,000 |
| C4 | 100,000 | true | true | 65,000 |
| C5 | 500,000 | false | false | 0 |
| C6 | 500,000 | true | false | 20,000 |
| C7 | 500,000 | false | true | 15,000 |
| C8 | 500,000 | true | true | 35,000 |
| C9 | -1 | Any | Any | IllegalArgumentException |

**Error-prone point:** an implementer might mistakenly write “at 500,000 VND the final fee is 0,” wiping out express and remote surcharges. Yet the requirement only waives the **base fee**. To catch this bug, you must test combinations **C6–C8** in addition to the ordinary free-shipping case C5.

### Checking Condition Boundaries

The matrix separates branches, yet you should also test exact **branch-switching points**:

- 499,999 VND: base fee is still 30,000.
- 500,000 VND: base fee is 0.
- 500,001 VND: base fee remains 0.
- -1 VND: rejected; 0 VND: valid with base fee 30,000.

Using **>** instead of **>=** appears only right at the 500,000 VND threshold. This is why control-flow analysis must combine **equivalence partitioning** with **boundary value testing**.

## 4. Turning the Matrix into Tests with Assertions

With JUnit 5, representative path groups can be tested as follows:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    @Test
    void feeBelowThresholdWithBothSurcharges() {
        assertEquals(65_000,
                ShippingFeeCalculator.calculate(100_000, true, true));
    }

    @Test
    void thresholdOnlyWaivesBaseFee() {
        assertEquals(35_000,
                ShippingFeeCalculator.calculate(500_000, true, true));
    }

    @Test
    void justBelowThresholdStillPaysBaseFee() {
        assertEquals(30_000,
                ShippingFeeCalculator.calculate(499_999, false, false));
    }

    @Test
    void negativeSubtotalIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingFeeCalculator.calculate(-1, false, false));
    }
}
~~~

These tests illustrate key assertions; to check **all 9 rows of the matrix**, add the remaining cases or use parameterized tests. Do not call these four sample tests “full coverage of all paths.”

When checking correctness, verify both **outputs** and **side effects** if any exist: persisted data, external service call counts, transaction state, emitted events, and absence of mutation on rejected paths.

## 5. Control-Flow Structures Commonly Overlooked

### 5.1. If/Else, Guard Clauses, and Early Returns

~~~java
String classify(int score) {
    if (score < 0 || score > 100) {
        return "INVALID";
    }
    if (score >= 80) {
        return "HIGH";
    }
    return "NORMAL";
}
~~~

Paths to inspect include: score outside valid bounds, valid score 80 or above, and valid score below 80. **Early returns** clarify guard conditions, but can also make readers forget that subsequent statements **do not execute** in that branch.

An important rule: do not infer the specification solely from the existing structure. If requirements say negative scores must throw an exception instead of returning INVALID, following the right path yet returning INVALID is still a bug.

### 5.2. Compound Conditions and Short-Circuiting

In Java, **&&** and **||** evaluate left to right and may **skip evaluating the right-hand operand**.

~~~java
boolean canNotify(User user) {
    return user != null
            && user.isActive()
            && user.hasNotificationConsent();
}
~~~

Check at least these cases:

| State | Which Expressions Run? | Result |
| --- | --- | --- |
| user = null | Calls no methods on user | false |
| user exists but inactive | Calls isActive; skips hasNotificationConsent | false |
| active without consent | Calls both methods | false |
| active and consented | Calls both methods | true |

Reordering to **user.isActive() && user != null** causes a **NullPointerException** on null input. Thus correctness depends not only on expected boolean values, but also on **evaluation order** and statements that can fail or produce side effects.

For complex compound conditions, verify the independent effect of each condition. For instance, testing only “all conditions true” and “all conditions false” does not prove each sub-condition actually influences the decision.

### 5.3. Switch and Unlisted Cases

A **switch** flow may branch across states (NEW, PAID, CANCELLED...). Verify:

- Are all **valid** states handled?
- Are **unsupported** states rejected or mistakenly lumped into another state?
- Can **null** appear; if so, how is the program required to handle it?
- In traditional **switch statements**, can missing breaks cause accidental fall-through to the next branch?

Java offers several switch forms depending on version. Not every switch needs a default branch; what matters is **handling the full input domain per specification**, especially when enums or states expand.

### 5.4. Loops

Loops can generate huge—or infinite—numbers of paths if iteration counts are unbounded. A useful minimum test set typically covers:

| Path to Inspect | Question |
| --- | --- |
| **0 iterations** | Is an empty list handled properly? |
| **1 iteration** | Does a single element yield the exact result? |
| **Multiple iterations** | Are results accumulated accurately without duplication or data loss? |
| **Early exit (break/return)** | Does finding a result mid-loop skip required work? |
| **Skipping an iteration (continue)** | Are invalid elements skipped cleanly without corrupting state? |
| **Boundary/termination conditions** | Are there off-by-one bugs, non-termination, or out-of-bounds access? |

For example, when counting positive elements: test an empty list, one positive element, one non-positive element, and a mixed multi-element list. If the problem has size limits or overflow risks, include those cases per specification.

### 5.5. Exceptions and Resource Cleanup Branches

~~~java
try (var stream = openInputStream()) {
    return parse(stream);
} catch (IOException ex) {
    return defaultValue();
}
~~~

Distinguish at least: open succeeds and parse succeeds; open fails with IOException; read error during parse as IOException; another error not caught by this catch block. **try-with-resources** also closes the resource when exiting the try block, including when exceptions are thrown; in some cases, exceptions during close are recorded as **suppressed exceptions**.

If **parse** throws a non-IOException, that catch block does not catch it. Having a catch block does not mean every error is recovered. When testing exception flows, verify **exception type**, **recovery behavior**, **data integrity**, and **resource release**.

### 5.6. State and Event Ordering

Actual execution paths can depend not only on one call's arguments, but also on **prior state**:

- Calling refund before an order is paid.
- Calling refund a second time after a full refund.
- Two requests updating the same record concurrently.
- An operation succeeding while its response delivery is interrupted, followed by a caller retry.

These require testing state, ordering, and invariants—not just counting `if` branches in a single method. In multithreaded or multi-service systems, execution schedules can change outcomes even with identical per-call inputs.

## 6. What Coverage Shows—and Where Its Limits Lie

Common metrics:

| Metric | Interpretation | What Cannot Be Concluded |
| --- | --- | --- |
| **Statement/line coverage** | How many executable statements or lines ran at least once (as measured by the tool). | An executed line does not mean outputs are right. |
| **Branch coverage** | How many decision outcomes were executed. | Does not guarantee all branch combinations were tested. |
| **Condition coverage** | How sub-conditions evaluated to true and false (tool/criterion dependent). | Does not prove each condition independently affected the final decision. |
| **Path coverage** | How many distinct execution paths were tested. | Can be infeasible to exhaust due to loops, data, or combinatorial explosion. |

For instance, in the shipping fee function, the two cases **(100,000, true, true)** and **(500,000, false, false)** hit both true and false for every decision in the valid input portion. Yet those two cases **miss the six remaining valid combinations**. Only adding a negative input traverses the exception branch of the first condition.

This illustrates: **high branch coverage does not imply high path coverage**; and neither proves conformance to the specification. Metrics are signals for finding unexecuted regions, whereas **assertions, test data, specifications, and impact analysis** determine whether tests are meaningful.

Some branch-combination paths are **impossible**. Others are possible yet very expensive to set up. Practically, choose a test set that is **representative, verifies core invariants, prioritizes boundaries and high-risk branches**, and uses coverage as supporting evidence.

## 7. Workflow for Analyzing Paths That Must Be Examined

1. **Take the requirement as the baseline.** Record valid input domains, outputs, exceptions, state mutations, and invariants.
2. **Mark branch points.** Locate if/else, switch, compound conditions, return/throw, loops, break/continue, catch/finally, and calls that can fail.
3. **Sketch or describe the flow.** For complex methods, use a control-flow diagram to see where branches split and merge; note paths depending on state or external calls.
4. **Eliminate infeasible combinations.** Check data constraints and evaluation order to avoid writing impossible test cases.
5. **Build a test matrix.** Include typical paths, invalid inputs, boundaries, important branch combinations, exceptions, and recovery cases.
6. **Write expected outcomes before running.** Derive return values, exceptions, and post-state from the specification; avoid using the algorithm under test as the sole oracle.
7. **Run and evaluate evidence.** Inspect assertions, check coverage for missed areas, and add cases when high-risk paths lack verification.
8. **Re-examine when code or requirements change.** Adding branches, changing thresholds, reordering conditions, or introducing new states can create paths needing fresh checks.

You do not need a full path table for a tiny, low-risk helper. For code touching payments, access control, critical data, or safety, documenting invariants and failure cases makes reviews and maintenance far more reliable.

## 8. Self-Check Exercise

Consider this method:

~~~java
static String decide(int stock, boolean priority) {
    if (stock < 0) {
        throw new IllegalArgumentException("Negative stock");
    }
    if (stock == 0) {
        return "OUT_OF_STOCK";
    }
    if (stock < 3 && !priority) {
        return "WAIT";
    }
    return "READY";
}
~~~

**Question 1:** Identify the input groups producing distinct outcomes.

**Question 2:** If you test only `stock = 5, priority = true` and `stock = 0, priority = false`, which important branches remain unexamined?

**Question 3:** Why must you test both `stock = 2, priority = false` and `stock = 2, priority = true`?

**Answer hints:**

- Negative stock → throws exception; `stock == 0` → `OUT_OF_STOCK`; `stock` 1 or 2 without priority → `WAIT`; remaining positive stock → `READY`.
- Missing the exception path and the `WAIT` path; also need to check the **2/3** boundary of `stock < 3`.
- At `stock = 2`, changing `priority` flips the result from `WAIT` to `READY`; both cases prove the priority condition actually governs the decision. Remember `!priority` is evaluated only when `stock < 3` is true.

---

**Key takeaway:** Examining control flow means asking “where can the program go, and what must be true at each destination?”. Cover success, rejection, boundary values, condition combinations, loops, and exceptions proportional to the feature's risk. Code coverage helps spot missing checks, while correctness must be confirmed through **expected behavior against the specification**.
