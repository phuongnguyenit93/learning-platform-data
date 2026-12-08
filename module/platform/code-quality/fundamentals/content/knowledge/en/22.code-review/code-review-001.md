# Goals of Code Review and the Limits of Manual Reading

A pull request adds a seat reservation feature for an event. The reviewer reads the Java method: if the remaining seats are sufficient, subtract the number of seats the customer requested. Variable names are clear, the condition is easy to understand, the formatter reports no errors, and the unit test for a single booking passes. However, two customers can book the **last seat** at almost the same time. Both calls read the remaining seat count as 1 before either call updates the state, and then both report success.

Reading a change by eye can help uncover **assumptions about concurrent access**; however, the fact that someone has read the code and clicked “Approve” does not prove that all execution orders, database configurations, or real-world failure scenarios are safe.

In the **CODE_QUALITY_FUNDAMENTALS** module, we explore the attributes that determine whether source code is **reliable, understandable, and easy to change**. In the **Code Review** chapter, this lesson discusses **the goals of code review**, **the limits of manual reading**, and how to combine review with testing, automated analysis, system design, and operational evidence to make responsible decisions.

## Learning Objectives

After this lesson, you will be able to:

- Explain the goals of code review: **protecting behavioral contracts, reducing design risk, improving understandability, and sharing knowledge**, not merely finding syntax errors.
- Distinguish what a reviewer can evaluate directly from code from what must be **executed, measured, or verified in an appropriate environment**.
- Recognize the limitations of diff-only review, missing requirements, lack of context, cognitive overload, and bias when tests are already green.
- Write review comments that include **location, risk mechanism, impact, and verification guidance** instead of merely saying “this code is not good.”
- Use a Java 17/JUnit 5 example to see why reviewing concurrent state must be accompanied by testing and guarantees at the storage layer.
- Choose the right work for humans, formatters/linters, static analysis, tests, and post-deployment operations.

## 1. What Code Review Is and What It Is Not

**Code review** is the activity in which one or more people examine source code changes, how related contracts are used, and the accompanying evidence before accepting or deploying a change. It can take place via pull requests, pair programming, design review meetings, or emergency change inspections following a dedicated process.

A good review asks:

1. **Why is this change needed?** What requirement and use case are being addressed?
2. **Does the code do what is required?** Are there missing error paths, boundary values, or critical invariants?
3. **Are the component responsibilities right?** Does it expose state, add circular dependencies, or create unexpected side effects?
4. **Is the change safe in the context of the system?** Access control, concurrency, transactions, performance, compatibility, and recoverability?
5. **Can someone else continue changing this code?** Are naming, structure, documentation, and tests clear enough?
6. **Is the accompanying evidence properly scoped?** What conclusions do tests, analysis results, and operational data support, and what has not yet been checked?

Review is **not** a game of counting minor mistakes to prove the reviewer is smarter than the author. Nor is it an act of “read and approve” merely because the author ran tests. The goal is to **reduce the risk of the change and improve the quality of engineering decisions**.

### Approved Code Is Not Necessarily Correct Code

A change can be approved and still contain defects. That is why it is necessary to distinguish:

| Concept | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **Review completed** | The designated reviewers have carried out the review activity according to process | Every requirement and every execution path has been verified |
| **Review approved** | Within the scope of current understanding and available evidence, the reviewer accepts the change or risk within their authority | No hidden defects remain or no testing is needed |
| **Tests passed** | The tests that ran did not detect discrepancies against their expected results | Expected results are guaranteed correct, or all scenarios are covered |
| **Static checks passed** | The enabled rules/configurations reported no blocking issues | No logic bugs or vulnerabilities remain |
| **Production healthy** | Operational indicators are being observed over a period of time | Unused or unmeasured behaviors are safe |

An approval should be a **scoped and accountable decision**, not an absolute guarantee.

## 2. Primary Goals of Code Review

### 2.1. Checking Behavior Against Requirements

Reviewers can compare conditions in the code against the **confirmed business contract**:

- Orders from **500,000 VND and up** get free shipping—does the code use `>=` or mistakenly use `>`?
- A service requires permission to view a report—does the code check **per-resource** authorization, or only check that the user is logged in?
- Does a failed operation leave partially modified state behind?
- Does a payment request retried after a timeout create a duplicate transaction?

These questions require **requirements context**. Looking only at a `>` comparison, you cannot tell it is wrong without knowing whether the confirmed rule is “from ... and up” or “greater than ...”.

### 2.2. Reviewing Design and Responsibility Boundaries

Review is where humans can evaluate:

- Is a class taking on business logic, HTTP, database, and logging all at once?
- Is mutable data returned directly to callers in a way that breaks invariants?
- Are there hidden dependencies on the system clock, global variables, or shared state?
- Does a method name hide side effects, such as `checkBalance()` writing to a ledger?
- Does the change add unnecessary abstraction or force a single rule to be edited in multiple places?
- If requirements change next month, which boundary will own the responsibility?

These questions are hard to decide from method length or a complexity score alone. An analyzer can point out **areas worth inspecting**, but the reviewer must understand **the intent and reason for the change**.

### 2.3. Reviewing Security, Consistency, and Operational Risks

Humans can question **trust assumptions and data paths**: can user-supplied values reach SQL, has the principal been authenticated, is a tenant check skipped when loading records, could secrets end up in logs?

For systems with concurrent requests, reviews must examine **read-then-write** operations, lock ordering, idempotency, retries, and transaction boundaries. For file or network handling, they must inspect resource closing, timeouts, limits, and recovery.

Review does not by itself replace **threat modeling, race testing, integration tests, or load evaluation**. It helps **surface key questions** to select the right kinds of evidence.

### 2.4. Improving Understandability, Maintainability, and Knowledge Sharing

Code review also helps authors and reviewers align on:

- Names and data types that express the domain model.
- Conventions for exceptions, nulls, resources, and logging.
- Appropriate placement of rules, contract documentation, and tests.
- The rationale behind non-obvious decisions, especially when dealing with legacy systems.
- Limitations and risks that future maintainers need to know.

A comment that explains the mechanism helps **transfer knowledge**, unlike a “change it to my style” comment without stated criteria.

## 3. What Inputs Does a Review Need?

Reviewers should not have to **guess the intent** from a ticket title or a few lines of diff. A reviewable pull request typically provides:

| Input | Why It Is Useful | Example |
| --- | --- | --- |
| **Goal of the change** | Know which behavior must exist or be preserved | “Prevent booking more seats than remaining capacity” |
| **Rules and boundary values** | Evaluate whether conditions have the right meaning | “Booking the exact remaining seat count is valid” |
| **Impact scope** | Understand call flows and shared data | Checkout, booking API, retry job |
| **Test evidence** | See which scenarios ran, their results, and limitations | JUnit 5, database tests, concurrency tests |
| **Automated tool results** | Save time on checks machines perform better | Format, compile, SAST, dependency checks |
| **Risks and rollout plan** | Evaluate side effects in real environments | Migrations, feature flags, rollback |
| **Areas needing reviewer focus** | Avoid missing tricky parts in a large diff | “Please inspect the atomicity of the seat deduction step” |

This information does not necessarily require a long form. A short PR description, a link to confirmed requirements, and verification results may suffice for a small change. For edits involving transactions, access control, or persistent data, context proportional to the risk is needed.

**If key requirements are missing, the reviewer should call out the gap** instead of assuming the current code is the target specification.

## 4. Java Example: A Very Readable Piece of Code That Carries Risk

Suppose an event has a remaining seat count. The **assumed contract for this lesson**:

- Initially the seat count is non-negative.
- Each request reserves a **positive integer** number of seats.
- If enough seats are available, the request succeeds and reduces the seat count by the exact reserved amount.
- If not enough seats are available, return failure and leave the seat count unchanged.
- Multiple requests can occur concurrently; the total number of successfully reserved seats **must not exceed the remaining seats**.

An initial implementation:

~~~java
public final class UnsafeSeatInventory {
    private int remainingSeats;

    public UnsafeSeatInventory(int initialSeats) {
        this.remainingSeats = initialSeats;
    }

    public boolean reserve(int requestedSeats) {
        if (remainingSeats < requestedSeats) {
            return false;
        }
        remainingSeats -= requestedSeats;
        return true;
    }

    public int remainingSeats() {
        return remainingSeats;
    }
}
~~~

A reviewer looking only at the happy path might think:

> “Check if there are enough seats, subtract the seats, and return true — makes sense.”

Yet even when the code is short and variable names are clear, **at least three questions** must be asked.

### 4.1. Are Invalid Inputs Blocked?

With `requestedSeats = -1`, the condition `remainingSeats < requestedSeats` is typically false when seats remain, and then `remainingSeats -= -1` **increases the seat count**. The constructor also allows a negative initial seat count. This is a defect that can be caught by **reading conditions against the contract** and testing boundary values.

### 4.2. Are Read and Update a Single Atomic Operation?

Suppose only one seat remains and two threads simultaneously call `reserve(1)`. One possible interleaving is:

~~~text
Initial state: remainingSeats = 1

Thread A: reads remainingSeats = 1 -> enough seats
Thread B: reads remainingSeats = 1 -> enough seats
Thread A: computes 1 - 1, writes 0; returns true
Thread B: computes 1 - 1, writes 0; returns true

Result: both requests are confirmed as successful,
        even though initially there was only one seat.
~~~

This is an example of a **lost update / non-atomic read–modify–write** and unsynchronized access to an `int`. In Java, two threads reading/writing a mutable field without a synchronization protocol also suffer from *visibility* issues under the Java Memory Model. The final value is **not proof** that both bookings were valid; the critical defect is **returning success for more requests than capacity**.

Sequential single-call tests may be completely green. A visual review **can deduce that a risk exists**, but it cannot prove that every execution schedule or every real database implementation preserves the invariant.

### 4.3. What Is the Scope of the State?

If the application has multiple server instances, each instance holding its own `UnsafeSeatInventory` creates multiple uncoordinated “remaining seat counts.” Changing it to `synchronized` or `AtomicInteger` inside one JVM only protects state within **a single object/process memory**, and does not coordinate across multiple servers.

The review must ask: **what is the authoritative source of truth for seat counts?** If it is the database, the “enough seats then subtract” rule must be enforced at the **appropriate transaction/storage boundary**, not only at the HTTP layer.

## 5. Illustrative Design with a Clearer Contract

For **a single in-memory object shared across threads**, Java 17 provides `AtomicInteger` to perform updates via **compare-and-set (CAS)**.

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class SeatInventory {
    private final AtomicInteger remainingSeats;

    public SeatInventory(int initialSeats) {
        if (initialSeats < 0) {
            throw new IllegalArgumentException(
                "initialSeats must not be negative"
            );
        }
        this.remainingSeats = new AtomicInteger(initialSeats);
    }

    public boolean tryReserve(int requestedSeats) {
        if (requestedSeats <= 0) {
            throw new IllegalArgumentException(
                "requestedSeats must be positive"
            );
        }

        while (true) {
            int current = remainingSeats.get();
            if (current < requestedSeats) {
                return false;
            }

            int updated = current - requestedSeats;
            if (remainingSeats.compareAndSet(current, updated)) {
                return true;
            }
            // Another thread modified the value: re-read and retry.
        }
    }

    public int remainingSeats() {
        return remainingSeats.get();
    }
}
~~~

**What this revision improves within the scope of the example:**

- Rejects negative initial seat counts and non-positive requested seat counts.
- Checks sufficient seats and decrements using a CAS loop: each successful reservation must update based on a value still valid at the CAS point.
- Operations on `AtomicInteger` provide proper synchronization semantics for this counter within the same object; there is no longer an unsynchronized mutable `int` field.
- The method name `tryReserve` indicates that “insufficient seats” is an expected outcome signaled via `false`.

**What this revision does not solve:**

- Does not persist seats across restarts.
- Does not protect capacity when multiple processes/servers have their own in-memory store.
- Does not record per-customer bookings, prevent duplicate bookings, or handle compensation when a subsequent step fails.
- Does not perform authorization, idempotency, or transaction guarantees when booking involves payment.

A responsible reviewer does not declare “system-wide concurrency safety achieved” merely from seeing `AtomicInteger`. It is necessary to define **the scope and the layer that owns the state**.

## 6. Testing That Complements Reasoning During Review

In the Java 17 example, JUnit 5 can verify **local invariants** and test multiple calls contending for one seat.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class SeatInventoryTest {

    @Test
    void rejectsInvalidCounts() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new SeatInventory(-1)
        );

        SeatInventory inventory = new SeatInventory(2);
        assertThrows(
            IllegalArgumentException.class,
            () -> inventory.tryReserve(0)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> inventory.tryReserve(-1)
        );
        assertEquals(2, inventory.remainingSeats());
    }

    @Test
    void exactAvailabilityCanBeReserved() {
        SeatInventory inventory = new SeatInventory(2);

        assertTrue(inventory.tryReserve(2));
        assertEquals(0, inventory.remainingSeats());
        assertFalse(inventory.tryReserve(1));
        assertEquals(0, inventory.remainingSeats());
    }

    @Test
    void insufficientSeatsDoNotChangeState() {
        SeatInventory inventory = new SeatInventory(1);

        assertFalse(inventory.tryReserve(2));
        assertEquals(1, inventory.remainingSeats());
    }
}
~~~

These tests verify the **structure-independent contract**: negative values are rejected, exact capacity succeeds, and insufficient seats fail without mutating state.

### A Controlled Contention Test

To start two tasks close together without using arbitrary `Thread.sleep()`, `CountDownLatch` can be used. The following example holds **one seat** and has **two threads** concurrently request one seat:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class SeatInventoryConcurrencyTest {

    @Test
    void onlyOneOfTwoConcurrentRequestsCanSucceed() throws Exception {
        SeatInventory inventory = new SeatInventory(1);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);

        Callable<Boolean> reserve = () -> {
            ready.countDown();
            start.await();
            return inventory.tryReserve(1);
        };

        try {
            Future<Boolean> first = executor.submit(reserve);
            Future<Boolean> second = executor.submit(reserve);

            assertTrue(ready.await(10, TimeUnit.SECONDS));
            start.countDown();

            int successCount = (first.get(10, TimeUnit.SECONDS) ? 1 : 0)
                + (second.get(10, TimeUnit.SECONDS) ? 1 : 0);

            assertEquals(1, successCount);
            assertEquals(0, inventory.remainingSeats());
        } finally {
            start.countDown();
            executor.shutdownNow();
        }
    }
}
~~~

This test helps catch certain mistakes and demonstrates the outcome on **the execution schedule that ran**. However, it has three limitations:

1. `CountDownLatch` gets threads started in the same wave, **it does not force them to interleave at every instruction**. Passing a contention test does not prove every interleaving is correct.
2. The 10-second timeout is a **hang guard**, not a promise that every CI machine will always schedule completion within that time. If a test is flaky, investigate load and the synchronization protocol rather than increasing timeouts indefinitely.
3. The test uses **the same object inside one JVM**. It does not test multiple instances, database transactions, or booking/payment steps outside `SeatInventory`.

**Reading code and testing complement each other:** review can identify why CAS is needed; tests verify some predicted outcomes; broader verification must examine the real storage mechanism and architecture.

## 7. With a Database, Review Must Check a Different Boundary

Suppose remaining seats live in a database and two servers both handle bookings. One solution may be a **conditional update at the database**, for example the illustrative SQL statement:

~~~sql
UPDATE event_inventory
SET remaining_seats = remaining_seats - ?
WHERE event_id = ?
  AND remaining_seats >= ?;
~~~

If the database and transaction provide appropriate atomicity, code can check the **number of updated rows** to determine whether the seats were reserved. However, this is not yet a complete design:

- The same valid `requestedSeats` must be passed in the first and third parameters.
- **Insufficient seats** must be distinguished from a **non-existent event** if required by the contract.
- Transactions must be handled when saving the booking, updating seats, and publishing domain events.
- It must be decided what happens when a request is retried after a timeout.
- Booking authorization, per-user limits, and multi-tenant data isolation (if applicable) must be checked.
- Integration tests on the **appropriate database type, isolation level, and deployment model** are required.

Looking only at SQL syntax or reviewing the service is not enough to prove system-wide atomicity. A good review must point out **the assumptions that need verification against the real adapter**.

## 8. Limits of Reading Code by Eye

### 8.1. Reviewers Cannot Hold Every Execution Path in Their Heads

Programs have branches, loops, state, callbacks, exceptions, and multiple asynchronous tasks. The number of combinations can grow rapidly. Even a very skilled reviewer struggles to simulate every execution flow simply by reading a diff.

For example, if there are 8 conceptually independent Boolean conditions, there can be **2⁸ = 256 input combinations** before considering timing, external data, or concurrency. That number does not mean every combination is feasible or requires 256 tests, but it shows the limit of merely “reading through once and seeing that it looks fine.”

### 8.2. Diff-Only Review Easily Loses Context

A single changed line:

~~~java
return inventory.tryReserve(requestedSeats);
~~~

looks simple. But the reviewer needs to know whether `inventory` is a shared object in one JVM or a per-request snapshot; whether seat counts are updated in another database; who creates and holds the inventory; and how rollback behaves on error.

Viewing only **added/removed lines** can miss impacts on callers, state-owning classes, legacy contracts, versioned data, or business flows that bypass this method.

### 8.3. Fatigue and Bias Reduce Review Quality

Reviewing an overly large PR, unrelated refactors, or formatting-only noise forces reviewers to hold too much information in working memory. They may:

- Miss error paths because they focus on the happy path.
- Trust that code is correct because the author is experienced or CI is green.
- Look only for familiar issues and miss a new domain model.
- Leave subjective style comments instead of verifying impact.
- Get drawn into minor discussions while missing checks on critical invariants.

Reducing PR size and scope, describing risks, automating repetitive checks, and splitting reviews by expertise help mitigate these limits, **but cannot completely eliminate human error**.

### 8.4. Source Code Does Not Contain the Whole Truth About the System

When reading only Java, a reviewer may not see:

- Runtime configuration and database/object-storage permissions.
- Real data, size distributions, and access frequency.
- How gateways, queues, or partners handle timeouts and retries.
- Performance under load, contention, and GC behavior.
- Which users or tenants are authorized to perform an operation.
- The scope of older releases still supported.

Therefore, a claim such as “I reviewed the entire file so there is definitely no performance/security risk” goes **beyond the evidence**.

## 9. Dividing Work Between Humans and Tools

To preserve review time for decisions that require context, automate checks that machines perform more reliably:

| Activity | What It Usually Does Well | Limitations Not to Ignore |
| --- | --- | --- |
| **Formatter / lint** | Formatting, unused imports, syntax conventions | Does not confirm business contracts |
| **Compiler / type checker** | Type errors and some structural issues | Does not prove logic is right or permission boundaries are valid |
| **Static analysis / SAST** | Dangerous patterns, data flows, potential null bugs | False positives/negatives; does not understand every policy |
| **Dependency scan / SCA** | Libraries, versions, and known advisories | Impact must be assessed based on configuration and reachable paths |
| **Unit tests** | Specified rules and boundary values | Does not test all states or real adapters |
| **Integration / contract tests** | Contracts between components, DB, HTTP, queues | Test environment may differ from production |
| **Load / concurrency tests** | Certain stress, contention, and performance scenarios | Does not prove every interleaving or future load level |
| **Code/design review** | Intent, boundaries, responsibilities, contextual risks | Depends on context and reviewer skill; does not execute code |
| **Monitoring / audit** | Signs of anomalies and post-deployment impact | Does not replace prevention and pre-release testing |

**No single tool replaces all the other rows.** The goal is to gather sufficient kinds of evidence for **the key risks of the change**, not to turn every tool up to maximum on every PR.

For example, for a change that only renames a variable inside a pure function, review and tests may be enough. For a money-transfer flow with retries and concurrency, you need a combination of contract review, lost-response tests, database/partner verification, and an idempotency strategy.

## 10. What Is the Structure of a Good Review Comment?

A useful comment typically specifies **location → observation → risk mechanism → consequence → question or action/verification**.

### Comment Lacking Evidence

> “This code is unsafe, fix it.”

### Actionable Comment

> “In `reserve()`, checking for enough seats and subtracting `remainingSeats` are two separate operations on mutable state. If two requests both read one seat remaining, both can return success. Is capacity managed across multiple servers? If so, we need a conditional update at the storage layer and an integration test for two requests competing for the last seat.”

The second comment:

- Points to **the specific code path and assumption**.
- Explains **a verifiable failure scenario**.
- Does not claim “there is already a production bug” without evidence.
- Separates the solution for **in-memory** vs. **multi-server**.
- Suggests a concrete next step someone can act on.

For a small bug, a brief comment is enough:

> “`requestedSeats` must be greater than 0 per the contract; currently passing `-1` increases available seats. Please reject non-positive values and add a boundary test.”

Not every comment needs to be long. What matters is **distinguishing what was observed, what is being inferred, and what needs verification**.

## 11. Classifying Comment Severity

A team can agree on simple labels:

| Category | Meaning | Example |
| --- | --- | --- |
| **Blocking / correctness** | Contract violation or serious risk that must be addressed before merge per policy | Negative seat count, missing report authorization check, incompatible protocol change |
| **Question / needs context** | Insufficient information to judge correctness | “Is this state within one JVM or already backed by a DB transaction?” |
| **Suggestion / maintainability** | Clear improvement whose timing can be weighed | Renaming an ambiguous identifier, reducing policy duplication |
| **Nit / style** | Minor detail with no material impact on the contract | Formatting not yet handled by the formatter |
| **Praise / learning** | Recognizes a valuable decision and helps others learn | “Testing right at expiration protects an important boundary” |

Labels and merge-blocking authority must follow **team process**, not personal whim. A style comment should not be treated with the same priority as a data-loss bug. Conversely, high-risk bugs need clear ownership and explicit decisions.

**Level of certainty** also differs from **level of impact**: you might suspect a high-impact race condition without full details on deployment scope. In that case, ask for more evidence rather than prematurely marking it confirmed or dismissing it because it has not been reproduced yet.

## 12. Risk-Based Review Sequence

A review workflow can be broken down into small steps:

1. **Read the goal and contract.** Identify users, changed behavior, preconditions, invariants, boundary values, and disallowed outcomes.
2. **Determine scope.** Scan the structure of changes, affected APIs, persisted data, callers, error paths, migrations, and external interactions.
3. **Prioritize high risks.** For payments, access control, data consistency, concurrency, resources, and compatibility, ask questions before debating formatting.
4. **Follow data and state flows.** Where does input come from, where are permissions verified, when does state change, are there non-atomic read–write steps, retries, or hidden side effects?
5. **Read tests as evidence.** Are expected values derived from requirements or merely copied from the algorithm? Are boundary cases, rejection paths, I/O failures, and relevant concurrency cases covered?
6. **Check automated tools.** Compilation, tests, formatter, SAST/SCA results, and reported coverage; evaluate warnings in context rather than looking only at numbers.
7. **Write purposeful comments.** Provide a scenario, impact, and verification approach. Make clear what blocks merge, what is a question, and what is only a suggestion.
8. **Verify changes after feedback.** Reviewers should check whether the new solution preserves the contract and addresses the stated risk—not merely check that comments are marked “resolved.”
9. **Record limitations or residual risks.** If an assumption could not be verified due to missing environment or information, state it clearly and decide based on risk level.

For small PRs, these steps can happen very quickly; there is no need to build a heavy ceremony. For changes risking loss of money/data or broadening access control, allocate time and evidence accordingly.

### Reducing Reviewer Load Through PR Preparation

Authors can make reviews more effective by:

- Separating **behavior-preserving refactors** from **business changes** into identifiable parts.
- Avoiding mixing repository-wide formatter runs with small logic changes.
- Providing tests for boundary values and high-impact error paths.
- Explaining why a boundary was chosen rather than just presenting new class names.
- Flagging code sections prone to misinterpretation or needing database/security specialists.
- Not requesting reviewer approval while mandatory checks have not run or verification data is missing.

This is not a ritual to add more checkboxes; the goal is to **increase the time reviewers spend on critical reasoning**.

## 13. When Visual Review Alone Is Not Enough

| Type of Change | Question Review Can Raise | Additional Evidence Usually Needed |
| --- | --- | --- |
| Boundary logic | Does `>=` or `>` match policy? | Unit tests right on the boundary and around it |
| Shared state | Is there a non-atomic read–write? | Synchronization design and concurrency/integration tests |
| Data queries | Are record-level permissions/tenants checked? | Integration tests across multi-owner data |
| Payment retries | What if the response is lost after the transaction succeeded? | Post-commit timeout simulation, idempotency tests |
| DB schema changes | Do old data and old apps still work? | Migration tests and rollback plan |
| Performance optimization | Does it reduce processing time under real load? | Benchmarks, profiling, and measurement under representative load |
| Adding cache | How are stale data / revoked permissions handled? | Invalidation tests, TTL, and concurrency conditions |
| Changing dependencies | Does the new version alter contracts or security? | SCA, compatibility tests, configuration review |
| Changing logs | Is context sufficient without leaking sensitive data? | Logging policy review and log tests/observation |

**A passing test result also has scope.** For instance, a race test passing 100 times does not prove all thread schedules were tried; a faster benchmark on a personal laptop does not automatically guarantee faster execution in production; an authorization test with one account does not prove there are no multi-tenant bugs.

## 14. Case Study Exercise

A team implements a report-download endpoint:

~~~java
public byte[] downloadReport(String reportId, String requesterId) {
    // Caller is already logged in so they can download the report.
    Report report = repository.findById(reportId)
        .orElseThrow(ReportNotFoundException::new);
    return storage.read(report.storageKey());
}
~~~

In this hypothetical scenario, business policy states that users may only view reports **they own**. `requesterId` comes from an HTTP request parameter supplied by the client, while the authentication layer is already capable of producing a trusted principal elsewhere.

The snippet illustrates a **method inside a class that already has `repository` and `storage`**; dependency types must be defined separately in a real system.

**Question A.** Identify at least three issues a reviewer should raise, distinguishing clearly observed defects from items requiring further questions.

**Question B.** Is a unit test using a fake repository that always returns `Optional.empty()` for unauthorized users enough to prove the endpoint is safe?

**Question C.** If the formatter, compiler, and happy-path tests are all green, what conclusions do those results support and what conclusions do they not support?

**Question D.** Write a short review comment containing the risk mechanism, impact, and verification guidance.

**Question E.** If the author fixes this by passing `requesterId` into `repository.findOwnedById(...)` while still reading that value from JSON/query, has the problem been solved?

### Suggested Answers

**A.** The method does not use `requesterId` to constrain the result; querying only by `reportId` creates an unauthorized access risk. The comment “already logged in” confuses **authentication** with **per-resource authorization**. Furthermore, `requesterId` is client-controlled data and must not be treated as a trusted principal. The reviewer should also ask about other download paths and object storage access permissions to assess system-wide scope.

**B.** No. A fake might enforce a rule that the real database adapter omits. Integration tests with multiple owners/tenants against the real repository are needed, along with HTTP tests verifying that the principal originates from authentication and that rejected requests do not read unauthorized content.

**C.** The results show that the code compiles and that the enabled rules/tests detected no errors within what they check. They do not prove object-level access control, because the happy path does not test user A attempting to download user B's report.

**D.** Example: “`downloadReport` fetches the report by ID without binding it to the owner. User A can substitute a `reportId` to request user B's report. Use the authenticated principal and enforce per-resource authorization before reading storage; add HTTP/repository tests for two distinct users and verify no content is read when rejected.”

**E.** No. Client-sent parameters can be forged. The **verified principal** from the authentication layer must be passed, and the repository must enforce the owner/tenant condition. Naming the method `findOwnedById` does not guarantee a correct implementation; verification at the real data boundary is required.

## 15. Final Checklist When Performing or Receiving Code Review

| Aspect | Practical Question |
| --- | --- |
| **Requirements** | Is it clear what must be preserved, what must change, and the source of confirmation? |
| **Inputs** | Are validation and `null`/boundary contracts explicit? |
| **Behavior** | Are success paths, failures, exceptions, and side effects sound? |
| **Concurrency** | What state is shared, and are there read–write steps that must be atomic? |
| **Security** | Where are identity, authorization, untrusted data, and secrets in logs protected? |
| **Design** | Are responsibilities, dependencies, and data/resource ownership clear? |
| **Compatibility** | Are older clients, schemas, configurations, and historical data affected? |
| **Testing** | Are expected values independent of implementation? Are there boundary, error-path, and appropriate integration tests? |
| **Tools** | Within what scope did formatters, compilers, analyzers, and dependency checks run? |
| **Deployment** | Are monitoring, rollback plans, or incident handling present when risk demands? |
| **Comments** | Do comments state mechanism, impact, and action clearly, distinguishing required fixes from suggestions? |
| **Conclusion** | What has been verified, and what assumptions or risks remain unverified? |

## Key Takeaways

**Code review aims to improve the quality of change decisions** by checking contracts, design, risks, understandability, and knowledge sharing. A reviewer's greatest value is not doing a formatter's job or counting lines, but **asking the right context-grounded questions** and pointing out what must be proven.

**Manual reading has limits**: diffs can lack context; humans cannot simulate every execution path, thread ordering, or real environment; and reviewers can be affected by PR size, fatigue, and bias. Therefore, a responsible review must combine **confirmed requirements, assertion-backed tests, automated analysis, integration verification, and operational observability** proportional to risk.

A good approval does not mean “no bugs remain,” but rather: **key behaviors and risks have been examined within a clear scope, required evidence has been checked, and uncertainties have been surfaced for proper ownership**.
