# Balancing Testability with Encapsulation

A developer wanted to verify the remaining uses on a service pass. Instead of invoking the pass-usage behavior, they changed the `remainingUses` field from `private` to `public` so the test could read and write it directly. Writing the test became easier, yet any component in the system could arbitrarily alter the count and bypass business rules. **Code made easier to test this way became less safe and harder to maintain.**

In the **CODE_QUALITY_FUNDAMENTALS** module, we examine the properties that make source code **reliable, understandable, and easy to change**. In the **Testability** chapter, this lesson focuses on an important trade-off: **how to provide enough observation and control points for reliable testing without exposing implementation details or breaking encapsulation?**

The core idea is: **test what the component promises to do, while controlling necessary dependencies at its boundaries**. Never assume tests must read every private field or invoke every `private` method.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **testability**, **observability**, and **encapsulation** in Java code.
- Recognize when a getter, setter, or public method was added solely to appease tests and weakens an object's contract.
- Test through **public behavior**, using business-meaningful inputs, outputs, errors, and side effects.
- Control dependencies outside a method's scope—such as clocks, data stores, and message publishers—through appropriate dependency injection.
- Decide when to extract a rule into a separate component, when unit tests vs. integration tests are needed, and when checking implementation details merely produces brittle tests.

## 1. Why Do Testing and Encapsulation Appear to Conflict?

**Encapsulation** is when a component manages its state and rules through a controlled interface. Callers know **which behaviors they may request**, without needing to know **which fields, collections, or algorithms live inside**.

**Testability** is how easily we can set up conditions, execute behavior, observe results, and reliably determine whether outcomes are correct.

At first glance, the two goals seem to pull in opposite directions:

| Desire | Hasty Shortcut | Problem |
| --- | --- | --- |
| Observe state after calling a method | Let tests read every `private` field directly | Implementation details become something tests depend on |
| Set up data for each scenario | Add public `setRemainingUses(int)` | Production callers can also create invalid states |
| Verify a helper calculation | Change `private` method to `public` | Expands public API solely to test internals |
| Simulate time or external data | Mutate global `static` variables in each test | Tests interfere with each other, hard to parallelize |
| Know whether an algorithm ran | Verify every helper call or mock the whole class | Tests lock onto implementation, brittle during refactoring |

What must be distinguished is **what the test needs to observe**. If product users only care how many uses a pass has left, whether it is usable, and how usage changes the count, those facts belong in the business contract. Tests do not need to know whether the count is stored as an `int`, a state object, or a database row.

## 2. An Example That Is Easy to Test Yet Weakly Encapsulated

Suppose we have **confirmed** business requirements for a service pass:

- A pass starts with a count **greater than 0**.
- Each successful use consumes **one use**.
- Cannot be used once uses run out.
- The pass is valid only **before** its expiration timestamp; at the exact expiration timestamp, it is expired.
- Failed usage must not decrement remaining uses.

This is an assumed specification for this lesson; real systems may include additional rules.

A weak design:

~~~java
import java.time.Instant;

public class UnsafeAccessPass {
    public int remainingUses;
    public Instant expiresAt;

    public UnsafeAccessPass(int remainingUses, Instant expiresAt) {
        this.remainingUses = remainingUses;
        this.expiresAt = expiresAt;
    }

    public void use() {
        if (remainingUses > 0 && Instant.now().isBefore(expiresAt)) {
            remainingUses--;
        }
    }
}
~~~

A test can write `pass.remainingUses = -10` to construct a test case. Yet callers in the application can do the exact same thing. Consequently:

1. **No invariant protection:** remaining uses can become negative or increase illegally.
2. **Silent failure:** `use()` does nothing silently when out of uses or expired, leaving callers unsure whether usage succeeded.
3. **Hidden clock dependency:** tests near expiration can pass or fail depending on execution time.
4. **Tests coupled to storage layout:** if `remainingUses` changes to a different object representation, tests reading the field directly break even though valid behavior is unchanged.

Making the field `private` while adding a public setter for tests **does not fix the root problem**. State mutation remains exposed outside the business contract.

## 3. Designing an Object That Is Both Encapsulated and Testable

Rather than letting outsiders edit counts directly, the object should offer **business-meaningful operations**. Time is a dependency controllable at object creation.

The example below uses Java 17 or newer:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class AccessPass {
    private final Instant expiresAt;
    private final Clock clock;
    private int remainingUses;

    public AccessPass(int initialUses, Instant expiresAt, Clock clock) {
        if (initialUses <= 0) {
            throw new IllegalArgumentException(
                "initialUses must be positive"
            );
        }

        this.expiresAt = Objects.requireNonNull(expiresAt, "expiresAt");
        this.clock = Objects.requireNonNull(clock, "clock");
        this.remainingUses = initialUses;
    }

    public boolean canUse() {
        return remainingUses > 0 && clock.instant().isBefore(expiresAt);
    }

    public void use() {
        if (!canUse()) {
            throw new IllegalStateException("Pass cannot be used");
        }
        remainingUses--;
    }

    public int remainingUses() {
        return remainingUses;
    }
}
~~~

Callers only need to know:

- `canUse()`: at the **current check instant**, does the pass satisfy usage conditions?
- `use()`: requests consuming one use; throws an error if ineligible.
- `remainingUses()`: how many uses remain?

`remainingUses` stays `private`; there is no `setRemainingUses`. Callers cannot arbitrarily raise uses or make them negative via the public API. `Instant` is an immutable value type, and `Clock` is passed through the constructor, so tests can pick timestamps **without tampering with the entire machine's clock**.

### Why Does `remainingUses()` Not Break Encapsulation?

This read method exposes **useful business information**: remaining uses, which may be needed for user display. It does not permit callers to mutate state, nor force them to know how the field is stored internally.

By contrast, a method like `getInternalCounterArray()` returning a mutable internal array leaks representation and grants mutation access. Starting a name with `get` does not make a method automatically safe.

**A public query should be justified by the component's contract, not merely by a test wanting to inspect a variable.** If remaining uses were not business data permitted to be exposed, outcomes could be tested via other operations instead of adding a getter.

## 4. Testing Public Behavior with JUnit 5

`Clock.fixed(...)` enables creating before, exact, and after expiration scenarios without `Thread.sleep()` or changing the system clock.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class AccessPassTest {
    private static final Instant EXPIRES_AT =
        Instant.parse("2026-11-16T12:00:00Z");

    private AccessPass passAt(String now, int initialUses) {
        Clock clock = Clock.fixed(
            Instant.parse(now),
            ZoneOffset.UTC
        );
        return new AccessPass(initialUses, EXPIRES_AT, clock);
    }

    @Test
    void usingPassConsumesOneUse() {
        AccessPass pass = passAt("2026-11-16T11:59:59Z", 2);

        assertTrue(pass.canUse());
        pass.use();

        assertEquals(1, pass.remainingUses());
        assertTrue(pass.canUse());
    }

    @Test
    void noUseIsAllowedAfterLastUse() {
        AccessPass pass = passAt("2026-11-16T11:59:59Z", 1);
        pass.use();

        assertFalse(pass.canUse());
        assertThrows(IllegalStateException.class, pass::use);
        assertEquals(0, pass.remainingUses());
    }

    @Test
    void exactExpiryRejectsUseWithoutChangingState() {
        AccessPass pass = passAt("2026-11-16T12:00:00Z", 2);

        assertFalse(pass.canUse());
        assertThrows(IllegalStateException.class, pass::use);
        assertEquals(2, pass.remainingUses());
    }

    @Test
    void invalidInitialUsesAreRejected() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-11-16T11:59:59Z"),
            ZoneOffset.UTC
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> new AccessPass(0, EXPIRES_AT, clock)
        );
    }
}
~~~

These tests:

- Neither read nor mutate `private` fields.
- Invoke no internal helper methods.
- Verify **promised outcomes**: success consumes one use, exhaustion is rejected, exact expiration is rejected, and failures leave remaining uses unchanged.
- Can be rerun at any time without depending on the real clock.

If the code later replaces `int remainingUses` with another storage model while keeping its public contract, these tests **can remain untouched**. That is a key benefit of behavior-based testing.

**Limitation of the example:** `AccessPass` is a simple in-memory model; it does not address multiple threads calling `use()` concurrently or persisting counts to a database. If production requires concurrency or durable persistence, appropriate concurrency control and integration tests are needed. `canUse()` only reports eligibility at call time; it does not guarantee a future `use()` call will succeed.

## 5. Which Behavior Should Tests Observe?

Imagine two groups of tests.

**Group A — Contract testing:**

~~~java
pass.use();
assertEquals(1, pass.remainingUses());
~~~

This test verifies a meaningful outcome: one successful use reduces remaining uses by one.

**Group B — Implementation-detail testing (hypothetical illustrative code):**

~~~java
// Not part of the AccessPass API in the example above.
// verify(pass).validateExpiry();
// verify(pass).decrementInternalCounter();
~~~

Group B tries to confirm which helpers ran and how many times, rather than confirming the actual count. If a refactor merges those two helpers, the test fails even though business behavior remains right.

| Question | Where Should Testing Focus? |
| --- | --- |
| What outcome does a successful operation produce? | Return values, public state per contract |
| What about a rejected operation? | Error/rejection type, unchanged state |
| Are business side effects emitted? | Promised messages, persisted data, or events |
| How many steps are in an internal algorithm? | Usually should not be pinned by unit tests |
| Under what contract is an external dependency called? | Boundary integration tests or fakes/spies when interaction is a guaranteed behavior |

Not every call-count assertion is bad. For example, if a contract states "do not send the same payment request twice," call count at the payment boundary is **critical behavior** worth verifying. The point is distinguishing **business-meaningful interactions** from **auxiliary helpers serving today's implementation**.

## 6. No Need to Open `private` Just to Test a Helper

Suppose `AccessPass` has an internal method:

~~~java
private boolean isBeforeExpiry() {
    return clock.instant().isBefore(expiresAt);
}
~~~

There are three options when wanting to test this rule:

1. **Keep it `private` and test through `canUse()`/`use()`.** For simple logic with a clear contract, this is usually best. Testing at the exact expiration instant through public behavior already catches `<=` vs. `<` bugs.
2. **Extract a genuinely independent business component** if the rule is complex, has many cases, and is reused across places. For instance, if validity depends on holiday calendars, grace periods, and time zones, a `ValidityPolicy` with a clear contract has a reason to exist beyond testing.
3. **Use package-private visibility thoughtfully** if module structure permits and the rule is a significant internal collaborator. Same-package tests can access it, accepting that other classes in the package can call it too. This is not a "test-only visibility modifier."

Avoid defaulting to `public` or reflection just so tests can poke at a small method. In Java, invoking private methods via reflection couples tests to **names, signatures, and internal structure**, and can run into module boundaries, access checks, and code churn. Needing reflection to test basic behavior signals it is time to revisit boundaries and test design.

### When Is Extracting a Class Reasonable?

A `ValidityPolicy` class pays off when it represents a **concept with clear responsibility**, such as multiple clients or objects sharing the same policy. Yet for a single `Instant` comparison, introducing interfaces, factories, and extra classes to wrap one line of code adds cognitive and maintenance cost.

**Not every extractable calculation should become a new abstraction.** Extraction is worthwhile when it separates mixed responsibilities or clarifies the model, not solely to boost "direct" test counts.

## 7. Control Dependencies Instead of Exposing State

Sometimes tests are hard to write not because fields are `private`, but because code fetches things that are **hard to control**:

~~~java
public boolean canUse() {
    return remainingUses > 0
        && Instant.now().isBefore(expiresAt);
}
~~~

If tests must alter system time or wait for expiration, tests become unstable. Rather than making `expiresAt` public so tests can tweak it, make the **time source** an explicit dependency.

In `AccessPass`, that dependency is `Clock` on the constructor. Production startup can pass `Clock.systemUTC()`; tests pass `Clock.fixed(...)`. The exact same contract runs in both environments without requiring tests to mutate hidden application state.

Dependencies typically worth controlling:

| Unpredictable Dependency | How to Put at Boundary | What Tests Can Control |
| --- | --- | --- |
| Current instant | `Clock` | Before, at, and after deadline |
| Random codes/IDs | `IdGenerator` with contract | Stable IDs in tests |
| Data store | `Repository` | Present/missing data, storage errors |
| HTTP/partners | Gateway/client interface | Success, timeouts, status codes |
| Policy config | Immutable config object | Thresholds and options |
| Task scheduling | Scheduler/queue adapter | Which tasks are scheduled and when per contract |

Not every dependency needs an interface. Standard Java `Clock` already fits. A pure function operating only on arguments may need no dependency injection at all. Control factors that genuinely prevent reproducibility or tie logic to infrastructure.

## 8. Fakes, Stubs, and Spies Belong at Boundaries

When a service must persist data or send notifications, unit tests can swap external systems for **test doubles** with predetermined behavior.

- **Stub** supplies controlled values or outcomes, e.g., a repository returning "not found."
- **Fake** has a simplified yet working test implementation, e.g., an in-memory repository.
- **Spy** records interactions for test assertions, e.g., which notifications were requested.

For example, a service emitting confirmation on pass usage can depend on a contract:

~~~java
public interface UseEventPublisher {
    void publishUsed(String passId);
}
~~~

In a test, you can use a fake/spy:

~~~java
import java.util.ArrayList;
import java.util.List;

final class RecordingPublisher implements UseEventPublisher {
    private final List<String> publishedPassIds = new ArrayList<>();

    @Override
    public void publishUsed(String passId) {
        publishedPassIds.add(passId);
    }

    public List<String> publishedPassIds() {
        return List.copyOf(publishedPassIds);
    }
}
~~~

If the business contract guarantees each successful use emits **one** notification with the matching pass ID, tests of **the service integrating the Publisher** can assert `publishedPassIds`. Note that `RecordingPublisher` is an illustrative test component; `AccessPass` in section 3 uses no publisher and **should not have a publisher added just to illustrate tests**.

In real integration, also test delivery failures, retries, ordering, and idempotency if contracted. A spy only shows **a call occurred in the test environment**; it does not prove an external service succeeded or data committed.

### Things Not to Over-Mock

Do not mock value objects or simple helpers. Types like `Instant`, `SeatCount`, or a pure point-summing function can usually be used directly in tests. Mocking them obscures tests without reducing real risk.

Likewise, verifying a long chain of internal calls—`validate()`, `normalize()`, `calculate()`—breaks tests on reorganization even when final outcomes hold. Lock call order or call counts only when **that order or count is part of the contract**.

## 9. Testing Through Public APIs Does Not Mean Ignoring Internal Structure

Some developers misunderstand "only test public behavior" to mean every test must pass through an HTTP controller or UI screen. That is unnecessary.

For any **unit with a clear contract**, you can test the unit's own API directly:

- For `AccessPass`, that is `use()`, `canUse()`, and `remainingUses()`.
- For a separately extracted policy component, that may be `evaluate(input)`.
- For a repository adapter, that is its contracted query/save methods.

The question is not whether a test calls Java's `public` keyword, but whether **the test proves a meaningful contract or locks in how a class happens to be implemented today**.

Encapsulation exists at multiple levels:

| Boundary | Contract to Test | Details Not to Depend On Arbitrarily |
| --- | --- | --- |
| Business object | State transitions, invariants, operation results | `private` fields, auxiliary algorithms |
| Service/use case | Business outcomes, side-effect coordination | Names and counts of internal helpers |
| Data adapter | Correct read/write, promised transactions | Specific SQL phrasing unless contracted |
| HTTP API | Status, payload, errors, authorization | Internal controller and service class layout |

A test exercising an implementation directly for performance, algorithmic correctness, or error paths hard to reach through outer layers can still be useful. Avoid **letting those tests define the public contract instead of business requirements**, forcing every refactor to preserve unpromised details.

## 10. When Is Difficult Testing a Sign Design Needs Improvement?

Symptoms that should prompt a team to review responsibilities and boundaries:

| Symptom | Likely Cause | Direction to Consider |
| --- | --- | --- |
| Must boot database and HTTP server to test a small rule | Business logic tightly mixed with I/O | Separate calculations/conditions from adapters |
| Tests mutate `static` variables and restore in `finally` | Hidden dependencies or global state | Pass config, clock, or collaborators explicitly |
| Tests use reflection on many `private` members | Tests coupled to internal structure | Test via contract or extract genuine responsibility |
| Tests have more mock setup than business data | Component holds too many responsibilities or wrong test level | Narrow test scope, split responsibilities, consider integration tests |
| Every refactor breaks dozens of tests | Over-verifying internal execution steps | Shift focus to observable outcomes/behavior |
| Unclear how to tell whether operation succeeded or failed | API lacks explicit outcomes or observation points | Clarify return, state, and error contracts |
| Wanting public setters to force invalid states | Object lacks valid creation path for that case | Test via permitted operations; consider test factories/fixtures |

Not every hard test implies flawed production code. Truly complex integrations warrant integration or end-to-end tests as an appropriate cost. Never add an abstract boundary solely to turn every test into a unit test.

## 11. Trade-Offs When Designing for Testability

| Choice | Benefit | Cost or Risk |
| --- | --- | --- |
| Keep fields and helpers `private` | Protects invariants, freedom to refactor | Tests must rely on behavior rather than peeking inside |
| Add business query `remainingUses()` | Lets UI and tests observe valid state | Expands public contract; must maintain query semantics |
| Pass `Clock` or repository via constructor | Tests control conditions, dependencies explicit | Adds construction/wiring step |
| Extract standalone policy | Logic has dedicated responsibility, easy to test | Extra classes/boundaries unnecessary if rule is simple |
| Use package-private for internal component | Directly testable when truly needed | Accessible to entire package, not just tests |
| Use fakes/spies at external ports | Observe critical interactions without real systems | May differ from real adapters; needs integration tests |
| Add getters/setters everywhere | Easy for tests to manipulate state | Breaks invariants, bloats API, increases coupling |

There is no goal of "one unit test per method" or "a getter for every field." The goal is that **critical behaviors are verified reliably while the model retains ownership of its responsibilities and rules**.

## 12. Practical Workflow When Facing a Hard-to-Test Class

When adding tests to an existing class, follow this sequence:

1. **Identify the contract:** which inputs are supported, which outputs/exceptions are right, which states must never be violated, and which side effects must occur?
2. **Find legitimate observation points:** return values, business queries, recorded outputs, published events. Avoid starting by listing all `private` fields.
3. **Locate non-deterministic sources:** clocks, randomness, databases, files, HTTP, globals, scheduling, or threads. Put boundaries only around dependencies that genuinely need control.
4. **Write tests describing behavior:** normal cases, boundary values, invalid inputs, and failures leaving state unchanged. For undocumented legacy code, record current behavior and cross-check with requirements.
5. **Refactor structure incrementally and retest:** use constructor injection, extract policies, or move operations to the right object when doing so clarifies responsibilities.
6. **Keep visibility as narrow as suitable:** do not expose helpers just for tests. If adding a read method, ensure it makes sense in the contract.
7. **Add integration tests for real adapters:** fakes do not prove database queries or network protocols work. Verify critical boundaries in suitable environments.
8. **Review test durability:** would renaming a helper or changing internal calculation break tests even when behavior is right? If so, revisit implementation coupling.

In code review, a helpful question is: **"If we replaced the entire internal algorithm while preserving promised outputs and side effects, which tests should keep passing?"** The answer distinguishes tests protecting contracts from tests merely protecting today's layout.

## 13. Case Study Exercise

A point-transfer limit manager has the following code:

~~~java
class TransferLimit {
    public int remaining;

    public TransferLimit(int remaining) {
        this.remaining = remaining;
    }

    public boolean transfer(int points) {
        if (points > remaining) {
            return false;
        }
        remaining -= points;
        return true;
    }
}
~~~

Suppose the confirmed policy is: initial limit is non-negative; transfer amount must be **greater than 0**; successful transfer decreases remaining limit by the transfer amount; failed transfer leaves the limit unchanged.

**Question A.** Point out at least three ways callers or tests can put the class into an invalid state or get wrong results.

**Question B.** Propose a public API that both protects invariants and lets users inspect remaining limit. Is a public setter needed for tests?

**Question C.** Write three meaningful test cases: successful transfer, transfer exceeding limit, and invalid transfer amount.

### Suggested Answers

**A.** Callers can construct `new TransferLimit(-5)`; set `remaining = -100` directly; call `transfer(-1)` causing `remaining` to increase; call `transfer(0)` returning success even though policy forbids it. These flaws show that tests reading/writing public fields fail to protect correctness.

**B.** Use a constructor validating the initial limit, a `private int remaining` field, a `remainingPoints()` query, and `transfer(int points)` checking `points > 0`. No public `setRemaining` is needed. For "exceeding limit" returning `false`, the method can keep a boolean result; for invalid point amounts, throw `IllegalArgumentException` if specified by contract.

Sketch:

~~~java
public final class TransferLimit {
    private int remaining;

    public TransferLimit(int initialPoints) {
        if (initialPoints < 0) {
            throw new IllegalArgumentException("Negative limit");
        }
        this.remaining = initialPoints;
    }

    public int remainingPoints() {
        return remaining;
    }

    public boolean transfer(int points) {
        if (points <= 0) {
            throw new IllegalArgumentException("Points must be positive");
        }
        if (points > remaining) {
            return false;
        }
        remaining -= points;
        return true;
    }
}
~~~

**C.** Test cases: from limit 10, transfer 4 → returns `true`, 6 remaining; transfer 11 → returns `false`, still 10 remaining; transfer 0 or -1 → `IllegalArgumentException`, limit unchanged. Tests use only the constructor, `transfer()`, and `remainingPoints()`—no internal state access required.

If multiple threads can transfer concurrently from the same limit, this sketch **is not yet thread-safe**. Atomic updates or appropriate transactions are needed. Good testability does not replace properly scoping concurrency in the system.

## Takeaways

**Testability and encapsulation do not conflict when we test at the right boundaries.** A component should expose **necessary business behavior, outcomes, and state**, while keeping control over invariants and implementation details. Instead of opening `private` fields or adding test setters, prefer **testing through public contracts**, controlling **non-deterministic dependencies** at boundaries, and extracting new structures only when they reflect real responsibilities.

Reliable code is not code with the highest test count or largest public API, but code whose **critical rules are verified**, that is **hard to misuse**, and that **can change implementation without breaking tests built on valid behavior**.
