# Repeated Conditions, Excessive Branching, and Hard-to-Track State

A feature may run properly for months, yet every small modification forces developers to spend a long time reading nested `if/else` blocks. A state such as "in progress" is checked in three different methods; adding a new state requires finding and updating all of them. Sometimes an object also holds multiple `boolean` flags that can combine into nonsensical states, such as a support ticket that is simultaneously "closed" and "never started".

Those symptoms belong to the **code smells** group involving **repeated conditions, excessive branching, and hard-to-track state**. They do not automatically prove the code has a bug, yet warn that **business intent, state transition rules, and change impact** may be scattered across many conditional branches.

Within the **Code Smells** chapter of `CODE_QUALITY_FUNDAMENTALS`, this lesson helps you analyze control structures that risk making source code hard to read and maintain. The goal aligns with the module's direction: understanding the properties that make code **reliable, understandable, and easy to change**. We will distinguish symptoms from causes, examine before-and-after Java 17 examples, write JUnit 5 tests, and make justified refactoring choices.

After this lesson, you can:

- Spot the same business condition being copied or interpreted differently in multiple places.
- Distinguish **necessary** branching from **hard-to-track** branching caused by unclear responsibilities or structure.
- Point out risks from multiple status flags, boolean parameters, and order-dependent call sequences.
- Use meaningful names, guard clauses, pure decision methods, `enum` types, or state machines when appropriate.
- Write tests protecting state transitions and evaluate whether reducing branches genuinely improves quality.

> **Principle:** Do not refactor just because you see many `if` statements. Look for **which rule lacks a clear owner**, which states are invalid, and how many places a business change will touch.

## 1. A Code Smell Is an Investigation Signal, Not a Verdict

A **code smell** is a structural characteristic in code suggesting a design or maintenance problem may exist. It is not the same as a bug proven by wrong behavior (**defect**).

For example, a 12-branch method might be a parser for a protocol with 12 genuinely distinct message types. Those branches may be necessary and thoroughly tested. Conversely, a method with only three branches that coordinates five status flags and mutates data across multiple objects can be very dangerous.

| Symptom | What May Hide Behind It | Questions to Ask |
| --- | --- | --- |
| **Same condition appears in many places** | One rule maintained in multiple spots | Do both conditions share the same decision source and have to change together? |
| **Deeply nested `if/else` levels** | Readers must keep many conditions in mind | Can we validate inputs early, name conditions, or separate abstraction levels? |
| **Many branches on strings/statuses** | Business workflow is not clearly modeled | Where do the valid state set and transitions live? |
| **Multiple `boolean` flags** | Allows meaningless state combinations | Can state be represented by a dedicated type? |
| **Flag `true/false` parameters** | One method handles multiple modes or call sites are hard to read | Is this a named option or two genuinely independent behaviors? |
| **Special-case branches keep growing** | The abstraction lumps different responsibilities together | Do the exceptions share the same reason to change? |
| **Same pre-update check in multiple places** | Unclear which component has authority to change state | Is there an authoritative check at the update boundary? |

What matters is **context**: change frequency, testability, impact of errors, and maintainer understanding. There is no single `if` count or nesting depth applicable to every project.

### 1.1. Viewing Code Smells Through Cost of Change

Suppose the product adds a requirement: "A closed support ticket cannot be reopened." If this rule sits in three controllers, two services, and one background job, the risk of missing a spot is high. The smell lies in **one decision having multiple enforcement points**, not merely the number of conditional branches.

If a change only requires editing one transition table and related tests, maintainers can determine impact more easily. However, centralizing the rule must also preserve access-control and concurrency boundaries; merely grouping statements into a helper is not enough.

## 2. Repeated Conditions: One Rule with Many Copies

Consider two illustrative methods in a support-ticket management system:

```java
boolean canResolve(LegacyTicket ticket) {
    return ticket.started
            && !ticket.resolved
            && !ticket.closed;
}

void resolve(LegacyTicket ticket) {
    if (ticket.started
            && !ticket.resolved
            && !ticket.closed) {
        ticket.resolved = true;
        return;
    }

    throw new IllegalStateException("Cannot resolve ticket");
}
```

Both express the same rule: **only an in-progress, not-yet-resolved/closed ticket can be resolved**. If a "waiting for customer reply" state is added later, updating `canResolve` while forgetting `resolve` can make the UI say "not allowed" while the API still permits the action, or vice versa.

This is **business knowledge duplication**: the same decision condition is implemented twice. It may also be syntactic duplication because the expressions look alike, though the two concepts do not completely overlap.

### 2.1. Why Do Two Copies Easily Drift?

One version might be written:

```java
return ticket.started && !ticket.resolved && !ticket.closed;
```

Another version might be written:

```java
if (ticket.closed) {
    return false;
}
if (ticket.resolved) {
    return false;
}
return ticket.started;
```

Both snippets are **equivalent across expected states** yet syntactically different. A token-based duplicate detector may not flag them. If both belong to the same rule, they still must stay synchronized when the rule changes.

Ask:

1. **Is it the same decision?** For example, permission to resolve a support ticket.
2. **Is there the same decision owner?** For example, the support workflow policy.
3. **When the rule changes, must both places change together?**
4. **Are there genuinely different exceptions?** For example, an admin job with separate defined authority.
5. **Is the condition used to display a hint, or to enforce an actual update?**

If they only share syntax while belonging to **two independent rules**, merging them can create wrong coupling. For instance, a "maximum 20 items" check in a shopping cart and "maximum 20 files" on a support form happen to share a number today, yet are decided by two different teams.

### 2.2. Naming a Decision While Still Keeping One Authoritative Place

A method named `canResolve(ticket)` can make statements easier to read. However, if a caller calls `canResolve` and then elsewhere mutates the `resolved` field directly, the responsibility boundary still leaks:

```java
if (workflow.canResolve()) {
    // Between these two operations, a state change may occur.
    workflow.markResolvedDirectly();
}
```

Even when the condition is written once, this **check-then-act** pattern can fail if state is modified by multiple threads or processes. **The execution point of the operation** must re-check the condition using an appropriate atomic mechanism. `can...` methods used for UI should only be treated as **a hint of current eligibility**, not a replacement for the rule at the update site.

In the following sections, we will bring transition rules into a single place to avoid scattered decisions.

## 3. Excessive Branching and Deep Nesting: The Problem Is Cognitive Load

Conditional branching is a natural part of programs. Smells usually appear when:

- Branches are nested across many levels so readers must remember all outer preconditions.
- One method mixes input validation, authorization, business decisions, data access, and notifications.
- Multiple `else` blocks contain completely different responsibilities.
- Check order dictates side effects without being stated clearly.
- A small change requires tracing many `return`, `break`, and hidden state updates.

### 3.1. Before Example: Deep Nesting Just to Reject Early

```java
record TicketRequest(String title, String requesterId, int priority) {}

final class NestedTicketRequestValidator {
    static void validate(TicketRequest request) {
        if (request != null) {
            if (request.title() != null) {
                if (!request.title().isBlank()) {
                    if (request.requesterId() != null
                            && !request.requesterId().isBlank()) {
                        if (request.priority() >= 1
                                && request.priority() <= 5) {
                            return;
                        }
                    }
                }
            }
        }

        throw new IllegalArgumentException("Invalid ticket request");
    }
}
```

Most of the method body sits inside layers of nested conditions. The branches perform no separate handling; they serve a single decision: **reject invalid requests**.

It can be rewritten using **guard clauses**:

```java
final class TicketRequestValidator {
    static void validate(TicketRequest request) {
        if (request == null) {
            throw new IllegalArgumentException("Request is required");
        }
        if (request.title() == null || request.title().isBlank()) {
            throw new IllegalArgumentException("Title is required");
        }
        if (request.requesterId() == null
                || request.requesterId().isBlank()) {
            throw new IllegalArgumentException("Requester is required");
        }
        if (request.priority() < 1 || request.priority() > 5) {
            throw new IllegalArgumentException("Priority must be 1..5");
        }
    }
}
```

Both methods implement the same illustrative input-acceptance rules. The latter clearly expresses **each invalid input condition leading to rejection**, reduces nesting, and gives more specific error messages.

**Point of caution:** This example uses both validator versions for comparison; it is not mandatory to add both to an application. If a public API promises a specific error code or exception type, changing the message/error type can also be a contract change; real product refactoring must check compatibility requirements.

### 3.2. Guard Clauses Are Not a "More Returns Is Always Better" Rule

If a method manages a transaction, resource, or side effect, turning branches into multiple `return` statements can skip recording or cleanup **if the old code is not safely structured**. Preserve lifecycles with `try-with-resources`, `finally`, or appropriate transaction boundaries.

A useful review question is: **After branching, which invariants must still hold?** If you cannot answer, adjusting `if` shape alone is not enough.

### 3.3. Long Conditions Need Meaningful Names, Not Just Line Breaks

An expression:

```java
if ((user.active() && user.verified() && !user.suspended())
        && request.priority() >= 4
        && ticket.status() == TicketStatus.IN_PROGRESS) {
    // ...
}
```

can be hard to read because it mixes **user conditions**, **priority**, and **ticket status**. When they serve one decision, give clear names to the parts:

```java
boolean requesterEligible =
        user.active() && user.verified() && !user.suspended();
boolean isHighPriority = request.priority() >= 4;
boolean ticketInProgress =
        ticket.status() == TicketStatus.IN_PROGRESS;

if (requesterEligible && isHighPriority && ticketInProgress) {
    // ...
}
```

Here `user`, `request`, and `ticket` are illustrative objects with corresponding methods; this snippet is not a complete Java program. Variable names help explain *intent*, yet critical authorization conditions must not be evaluated once in the UI and trusted to still hold at the update step. Decisions need enforcement at the authoritative place.

**Do not split every comparison into a method** if doing so forces readers to jump across many files to understand a simple rule. Names and abstractions only help if they reduce the information one must keep in mind.

## 4. Multiple `boolean` Flags Cause State-Combination Explosion

Consider a support ticket with three flags:

```java
final class LegacyTicket {
    boolean started;
    boolean resolved;
    boolean closed;
}
```

In terms of data structure, three independent flags can form:

\[
2^3 = 8 \text{ value combinations}
\]

Meanwhile, the illustrative domain expects only four states:

| Expected State | `started` | `resolved` | `closed` |
| --- | --- | --- | --- |
| Newly created (`NEW`) | `false` | `false` | `false` |
| In progress (`IN_PROGRESS`) | `true` | `false` | `false` |
| Resolved (`RESOLVED`) | `true` | `true` | `false` |
| Closed (`CLOSED`) | `true` | `true` | `true` |

The remaining four combinations **have no meaning** in this model. For example, `started == false` and `closed == true` forces other code to guess whether this is a "closed ticket" or a "corrupted data ticket".

Adding a fourth flag can raise combinations to `2^4 = 16`. If the system must check combination validity across many methods, maintenance cost rises rapidly.

**Note:** Not every set of booleans represents a single state. Truly independent properties, such as `emailOptIn` and `smsOptIn`, can be valid in all combinations. Replace with an `enum` only when the flags actually represent **a mutually exclusive set of states**.

### 4.1. Why Does an `enum` Help?

Replace the three flags with:

```java
enum TicketStatus {
    NEW,
    IN_PROGRESS,
    RESOLVED,
    CLOSED
}
```

Now a variable of type `TicketStatus` represents only one of the four declared states, instead of eight flag combinations. `enum` also supports clear `switch` statements and lets the compiler catch missing cases when using a `switch expression` without `default`.

However, an `enum` **does not enforce every valid transition by itself**: code can still assign `status = CLOSED` directly in an inappropriate spot if write access is exposed. State mutation paths must be controlled through an API with a clear contract.

## 5. Java 17 Example: Modeling a Support Workflow with a Transition Table

Suppose the product requires the lifecycle:

- `NEW`: newly created ticket, can start work (`START`).
- `IN_PROGRESS`: being handled, can be marked resolved (`RESOLVE`).
- `RESOLVED`: can be reopened for further work (`REOPEN`) or closed (`CLOSE`).
- `CLOSED`: terminal, no further state transitions allowed.

These rules are **only a lesson model**, not automatically applicable to every customer-support system. If a product allows closing straight from `NEW` or reopening a closed ticket, the transition table must differ.

### 5.1. State Diagram

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> IN_PROGRESS: START
    IN_PROGRESS --> RESOLVED: RESOLVE
    RESOLVED --> IN_PROGRESS: REOPEN
    RESOLVED --> CLOSED: CLOSE
    CLOSED --> [*]
```

The diagram presents the **allowed** transitions, not merely a list of states. It lets reviewers quickly see when `CLOSE` is valid and why `RESOLVE` after `CLOSED` must be rejected.

### 5.2. Centralizing Rules Into One Table

Here is a Java 17 implementation with immutable `Map.of`, keeping the transition table in one place:

```java
import java.util.Map;
import java.util.Objects;
import java.util.Set;

enum TicketStatus {
    NEW, IN_PROGRESS, RESOLVED, CLOSED
}

enum TicketAction {
    START, RESOLVE, REOPEN, CLOSE
}

final class TicketTransitions {
    private static final Map<TicketStatus,
            Map<TicketAction, TicketStatus>> ALLOWED = Map.of(
            TicketStatus.NEW,
                    Map.of(TicketAction.START, TicketStatus.IN_PROGRESS),
            TicketStatus.IN_PROGRESS,
                    Map.of(TicketAction.RESOLVE, TicketStatus.RESOLVED),
            TicketStatus.RESOLVED,
                    Map.of(
                            TicketAction.REOPEN, TicketStatus.IN_PROGRESS,
                            TicketAction.CLOSE, TicketStatus.CLOSED),
            TicketStatus.CLOSED,
                    Map.of());

    private TicketTransitions() {}

    static Set<TicketAction> allowedActions(TicketStatus status) {
        Objects.requireNonNull(status, "status");
        return ALLOWED.get(status).keySet();
    }

    static TicketStatus next(TicketStatus current, TicketAction action) {
        Objects.requireNonNull(current, "current");
        Objects.requireNonNull(action, "action");

        TicketStatus target = ALLOWED.get(current).get(action);
        if (target == null) {
            throw new IllegalStateException(
                    "Action " + action + " not allowed from " + current);
        }
        return target;
    }
}
```

Here, **a single table** determines:

- Which actions each state permits.
- Which state each valid action transitions to.
- That an action absent from the table must be rejected.

`allowedActions` can serve the UI or documentation displaying currently available operations; `next` uses that exact same table to make decisions. Thus the two methods do not duplicate separate check expressions.

### 5.3. Encapsulating the State Update Site

```java
final class TicketWorkflow {
    private TicketStatus status = TicketStatus.NEW;

    synchronized TicketStatus status() {
        return status;
    }

    synchronized Set<TicketAction> allowedActions() {
        return TicketTransitions.allowedActions(status);
    }

    /**
     * Performs a state transition on the same instance.
     *
     * @throws IllegalStateException if the action is not valid
     *         in the current state; state remains unchanged when rejected
     */
    synchronized TicketStatus apply(TicketAction action) {
        TicketStatus next = TicketTransitions.next(status, action);
        status = next;
        return next;
    }
}
```

The `apply` method checks and assigns inside the same `synchronized` block on **the current instance**. If the action is invalid, `TicketTransitions.next` throws an exception **before** updating `status`, so state remains unchanged.

Another effect of this design is that **callers cannot assign state directly**. External code cannot set `status = CLOSED` to bypass `RESOLVED`.

The Java snippets in sections 5.2 and 5.3 belong to **the same example**, so they should be placed in the same package and `import java.util.Set;` added for the file containing `TicketWorkflow` if split into separate files. If placed together in one practice file, keep only one definition of each `enum`/`class` and place imports at the top of the file.

### 5.4. What the Example Does Not Guarantee

A transition table clarifies **flow rules**, yet does not solve every problem by itself:

- **No durability:** `TicketWorkflow` only holds state in memory. Restarting the application creates new objects in `NEW` without a persistence store.
- **No authorization checks:** `TicketAction.CLOSE` being valid from `RESOLVED` does not prove the caller has permission to close. Authorization must be checked where authentication info and context are available.
- **No distributed transactions:** `synchronized` only protects threads on the same instance within one JVM. Two servers modifying the same ticket in a database still need concurrency/synchronization at the storage owner.
- **No external side effects:** Actions do not send emails, create invoices, or call external APIs. Adding such operations requires clearly designing commit timing, error handling, and retries.

This is an important learning point: **reducing branches and flags does not automatically yield whole-system correctness**. Refactoring makes rules easier to see, while correctness must be protected by contracts and tests at the right boundaries.

### 5.5. JUnit 5 Tests Protecting Valid Paths and Invariants

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class TicketWorkflowTest {
    @Test
    void supportsResolveReopenAndCloseLifecycle() {
        TicketWorkflow ticket = new TicketWorkflow();

        assertEquals(TicketStatus.NEW, ticket.status());
        assertEquals(TicketStatus.IN_PROGRESS,
                ticket.apply(TicketAction.START));
        assertEquals(TicketStatus.RESOLVED,
                ticket.apply(TicketAction.RESOLVE));
        assertEquals(TicketStatus.IN_PROGRESS,
                ticket.apply(TicketAction.REOPEN));
        assertEquals(TicketStatus.RESOLVED,
                ticket.apply(TicketAction.RESOLVE));
        assertEquals(TicketStatus.CLOSED,
                ticket.apply(TicketAction.CLOSE));
    }

    @Test
    void rejectsInvalidActionWithoutChangingState() {
        TicketWorkflow ticket = new TicketWorkflow();

        assertThrows(IllegalStateException.class,
                () -> ticket.apply(TicketAction.CLOSE));
        assertEquals(TicketStatus.NEW, ticket.status());

        ticket.apply(TicketAction.START);
        ticket.apply(TicketAction.RESOLVE);
        ticket.apply(TicketAction.CLOSE);

        assertThrows(IllegalStateException.class,
                () -> ticket.apply(TicketAction.REOPEN));
        assertEquals(TicketStatus.CLOSED, ticket.status());
    }

    @Test
    void advertisedActionsAndActualTransitionUseSameRule() {
        TicketWorkflow ticket = new TicketWorkflow();

        assertTrue(ticket.allowedActions().contains(TicketAction.START));
        assertFalse(ticket.allowedActions().contains(TicketAction.CLOSE));

        ticket.apply(TicketAction.START);
        assertTrue(ticket.allowedActions().contains(TicketAction.RESOLVE));
        assertFalse(ticket.allowedActions().contains(TicketAction.START));
    }
}
```

The test suite verifies:

1. Valid transitions produce the right state.
2. Forbidden transitions throw an error and **do not change** state.
3. Advertised actions and executed actions come from **the same rule source**.

This suite **does not** verify database transactions, multi-JVM synchronization, account permissions, or HTTP communication. For real systems, those boundaries need appropriate integration, contract, or concurrency tests.

## 6. Why a Transition Table Beats Many `if` Statements — and When It Doesn't

Putting conditions into a table is an option when **the decision's output is primarily the next state**. It offers several benefits:

| Before | After Modeling the Right Boundary |
| --- | --- |
| Every method checks `started/resolved/closed` itself | One `TicketStatus` represents valid states |
| Each place has its own version of `canResolve` | `allowedActions` and `next` share the same rule |
| Flags can be assigned in an order causing invalid intermediate states | `apply` performs one controlled state transition |
| Adding a state requires searching many logic expressions | You can audit the transition table and tests for the new state |
| Hard to answer "what can be done from this state?" | You can look directly at the table or state diagram |

Yet a transition table is not a mandatory option. If each branch needs:

- Very different context-dependent authorization checks;
- Executing multiple distinct business steps;
- Coordinating separate transactions or external services;
- Returning meaningfully different result types;

then a simple `Map` table can obscure important content. You may need **dedicated behavior methods** (`resolve`, `close`) or **state pattern/strategy**, provided the shared rules still have a clear owner.

**Do not build a generic workflow engine** just to replace three `if` statements. The goal is reducing rule-comprehension cost and preventing invalid states, not increasing class count or abstraction layers.

## 7. Boolean Parameters and "Mode Flags" Blur Call-Site Meaning

A method call like:

```java
sendTicketNotification(ticket, true, false);
```

forces readers to open the signature to know what the two boolean values mean. Worse, if they control two independent business modes, the method can accumulate branches such as:

```java
void sendTicketNotification(
        Ticket ticket,
        boolean urgent,
        boolean silent) {
    if (urgent && !silent) {
        // ...
    } else if (urgent) {
        // ...
    } else if (silent) {
        // ...
    } else {
        // ...
    }
}
```

The `Ticket` type and send operation here are illustrative only. This snippet shows **two flags already create four behavior combinations**. With three independent flags there are eight combinations; many may be untested or even meaningless.

If two flags represent **a mutually exclusive choice**, an `enum` can be used:

```java
enum NotificationMode {
    NORMAL,
    URGENT,
    SILENT
}

void sendTicketNotification(Ticket ticket, NotificationMode mode) {
    // Pick the implementation matching mode.
}
```

The call becomes meaningful:

```java
sendTicketNotification(ticket, NotificationMode.URGENT);
```

If the attributes are genuinely independent, a clearly named **options object** or separate operations may make more sense than forcing them into one enum. What must be checked is **which combinations are truly valid**, who decides, and whether they share the same reason to change.

**Avoid creating modes just to hide a method doing different things.** If `urgent` changes delivery transport while `silent` alters all logging and auditing, you may need to separate notification policy from tracking policy instead of cramming both into one function.

## 8. Implicit State Is Even More Dangerous Than Boolean State

State is not always stored in a `status` field. Sometimes it is inferred from:

- A set of flags like `processed`, `approved`, `sent`.
- `null` parameters or uninitialized objects.
- Call ordering `init() → setConfig() → execute()`.
- Presence of a record in a cache or database.
- Whether a callback has run yet.
- A mutable list shared across multiple places.

For example, an API shaped like:

```java
JobRunner runner = new JobRunner();
runner.setRepository(repository);
runner.setTimeout(timeout);
runner.execute();
```

Calling `execute()` before `setRepository()` can fail at runtime. Java types do not automatically force callers to follow the right sequence. That is **temporal coupling**: call validity depends on the order of prior operations.

When design allows, require dependencies right in the constructor:

```java
final class JobRunner {
    private final Repository repository;
    private final java.time.Duration timeout;

    JobRunner(Repository repository, java.time.Duration timeout) {
        this.repository = java.util.Objects.requireNonNull(repository);
        this.timeout = java.util.Objects.requireNonNull(timeout);
        if (timeout.isNegative() || timeout.isZero()) {
            throw new IllegalArgumentException("Timeout must be positive");
        }
    }

    void execute() {
        // Can rely on dependencies already validly initialized.
    }
}
```

`Repository` in the example is an assumed application interface; the example focuses on the initialization contract rather than defining the entire job. Moving required dependencies into the constructor **reduces the valid steps callers must remember**. It does not by itself guarantee `execute()` will not encounter I/O or external dependency errors.

### 8.1. Distinguishing Lifecycle State from Data Attributes

Do not lump every attribute into one giant enum. For example, `priority` can be an independent priority level while `status` describes lifecycle; the combination `HIGH + RESOLVED` can be completely valid. Creating an enum `HIGH_RESOLVED`, `LOW_RESOLVED`, `HIGH_CLOSED`… produces a **Cartesian product of independent states**, bloating constants unnecessarily.

Good principles:

- Use **one state type** for **mutually exclusive** choices within the same lifecycle.
- Use **separate attributes** for genuinely independent data dimensions.
- Place **cross-field invariants** where the data is owned.
- Only build a **state machine** when transition order and valid states have real business meaning.

## 9. Using `switch` and Polymorphism at the Right Time

When multiple branches depend on **one finite set of values**, a `switch expression` can make the case set explicit:

```java
static String labelOf(TicketStatus status) {
    return switch (status) {
        case NEW -> "New";
        case IN_PROGRESS -> "In progress";
        case RESOLVED -> "Resolved";
        case CLOSED -> "Closed";
    };
}
```

The example needs to live inside a class or `record` to compile when placed in a project. Because there is no `default` branch, adding a new value to `TicketStatus` and **recompiling** the switch expression lets the compiler require handling the new case. This is a benefit of an explicit state set.

However, `switch` does not make code good by itself. If each `case` is hundreds of lines calling the database, sending notifications, and mutating multiple objects, the responsibility and side-effect problems remain.

### 9.1. When to Consider Strategy or State Pattern?

Polymorphic options help when:

- Multiple branches represent distinct algorithms with substantial logic.
- Each algorithm has its own responsibilities, dependencies, and change lifecycle.
- Adding new behavior routinely forces editing multiple `switch` statements across different components.
- An interface can express a stable shared contract without adding lots of flags.

For instance, in a large system, notification channels may have different adapters (`EmailSender`, `SmsSender`) implementing a small contract. Yet for two branches merely returning a label, `switch` can be clearer than creating a class hierarchy.

**There is no universal ranking saying "switch is worse than polymorphism" for every problem.** Favor the level of abstraction maintainers understand and that matches real directions of change.

## 10. Repeated Conditions Across Layers: Who Has Authority?

Suppose the UI only enables the "Close" button when a ticket is `RESOLVED`. The controller also checks, the service checks again, and the repository updates the status. Should every repeated condition be eliminated?

Not necessarily. Distinguish **the different purposes of those checks**:

| Layer | Why Might It Check? | Can It Be the Final Decision Source? |
| --- | --- | --- |
| **UI** | Help users, hide or disable invalid actions | No |
| **Controller/adapter** | Validate request format, authenticate caller, rate-limit | Does not replace permissions and business invariants |
| **Service/domain** | Execute action according to current permissions and business state | Can be the owner of business rules |
| **Repository/database** | Guard conditional updates, transactions, and concurrency on persisted state | Can enforce atomicity for stored data |
| **Tests** | Verify rules and boundaries via concrete cases | Not a production rule source |

UI and server may both know that `RESOLVED` is required to show the `CLOSE` button. That can be **one piece of information reflected across layers for different purposes**. Problems arise when each layer maintains an independent copy of the policy without an authoritative source or verification contract.

### 10.1. When Concurrent Requests Alter State

Suppose two people open the ticket screen while it is `RESOLVED`:

1. Person A clicks `CLOSE`.
2. Person B clicks `REOPEN` almost simultaneously.

Both UIs could show valid actions at page-load time. If the server processes A's request first, B's request may need to be rejected under the changed state. **You cannot trust previously read state to remain valid at update time**.

If state lives in a database and multiple servers can handle the same ticket, you can use a **state/version-conditional update** inside an appropriate transaction:

```sql
UPDATE tickets
SET status = 'CLOSED'
WHERE id = ?
  AND status = 'RESOLVED';
```

This is illustrative SQL. The application must use bound parameters, inspect the affected row count, and handle `0 rows affected` as "state no longer suitable" or "not found" per the published contract. The illustrative statement does not yet include **caller authorization checks**, tenant constraints, or event history recording; those remain mandatory when required by the domain.

**Lesson:** Grouping conditions for readability is only half the job. The update execution point must uphold invariants safely under real concurrency scope.

## 11. How to Measure "Excessive Branching" Usefully?

Code quality tools commonly provide control-flow metrics:

| Metric or Observation | What Does It Suggest? | Limitation |
| --- | --- | --- |
| **Cyclomatic complexity** | Number of linearly independent control-flow paths under the measurement model | Does not directly measure understandability or bug count; compound condition counting varies by tool |
| **Cognitive complexity** | Difficulty following control flow, typically penalizing nesting and certain structures | A heuristic, not a measurement of developer comprehension |
| **Nesting depth** | How many conditions must be held in mind simultaneously | Can be reduced with guard clauses, though it may not fix responsibilities |
| **Number of branches/states** | Number of cases the system must handle | May simply match the true complexity of the domain |
| **Number of repeated conditions** | Whether a rule has multiple implementation points | Syntax tools can miss knowledge duplication with different shapes |
| **Number of flag combinations** | State space may be very large | Truly independent flags are not necessarily a smell |
| **Test/branch coverage** | Which branches are executed by the test suite | Does not prove assertions are right or business behavior is correct |

No threshold like "a method with more than N branches is wrong" fits every module. In transaction state-handling code, **two wrong branches** can be riskier than ten clear, well-tested ones.

### 11.1. Reading Numbers in Change Context

Suppose a method has high cyclomatic complexity. Before splitting it, determine:

- Does it express **an enumerable set of rules** or mixed responsibilities?
- How many branches handle errors, input validation, or actual states?
- Can each branch be tested directly?
- Can someone new changing a rule find the right place to edit?
- Will splitting reduce dependencies or merely move branches into helpers?
- Is there historical evidence of bugs from missing a branch when editing?

Lowering one method's complexity by moving every `if` into three hard-to-read helpers can improve metrics while **not reducing overall flow comprehension cost**. Evaluate refactoring by **behavior, responsibility boundaries, testability, and change impact**, not numbers alone.

## 12. Step-by-Step Refactoring and Protecting Behavior

For a heavily branched stateful system serving live users, do not rewrite everything from scratch. A cautious progression typically includes:

1. **Map current state.** List existing states, transitions, conditions, and side effects. Distinguish required rules from accidental behavior of the old code.
2. **Identify invalid combinations.** If three booleans create eight combinations yet the domain has only four states, decide what must happen when legacy data holds unexpected states.
3. **Confirm the decision source.** Who has authority over the rule? Are two branches alike due to a shared policy or syntactic coincidence?
4. **Write characterization tests for key behavior.** Include valid states, forbidden transitions, boundary inputs, and error paths. If old code has a bug, clarify **desired behavior** rather than locking the bug into tests permanently.
5. **Isolate decisions from side effects.** Extract named conditions, create next-state functions or transition tables at the responsible component.
6. **Migrate call sites in small scopes.** Switch operations to the authoritative API, restrict public setters or mutable fields; update tests.
7. **Verify across layers.** Unit tests for decisions, integration tests if persistence/state changed, concurrency tests if contention risks exist, contract tests if public responses changed.
8. **Re-read overall complexity.** Did branches decrease, and more importantly: do newcomers know valid states and where to edit rules?
9. **Clean up legacy code and update docs.** Remove direct state-mutation paths; keep diagrams and comments aligned with implementation.

For small refactorings like guard clauses, the process can be shorter. For data-model migrations from multiple flags to an enum in the database, consider **migrations, historical data, API compatibility, and phased rollouts**.

### 12.1. Decision Flowchart

```mermaid
flowchart TD
    A["Detect many branches / repeated conditions"] --> B{"Is it the same decision?"}
    B -->|"No / unclear"| C["Clarify responsibilities, avoid wrong merging"]
    B -->|"Yes"| D{"Are there invalid states or combinations?"}
    D -->|"Yes"| E["State model + invariants"]
    D -->|"No"| F["Named condition / guard / shared policy"]
    E --> G["Authoritative update API"]
    F --> G
    G --> H["Behavior tests + concurrency boundary"]
    C --> H
    H --> I["Review readability, coupling, change impact"]
```

The purpose of the flowchart is **asking the right questions before editing**. There is no requirement that every case must build a state machine or generic rule engine.

## 13. Mistakes When Handling This Code Smell

### 13.1. Treating Every `if` as Bad Design

A simple check with a clear name, few branches, and placed properly may be the best representation. Removing it for a complex factory, strategy, or map can make code harder to understand.

### 13.2. Extracting a Helper While Still Allowing State Mutation From Anywhere

Changing a condition into `canClose(ticket)` while every controller can still set `ticket.closed = true` creates no safe boundary. Encapsulate the mutation point and protect invariants.

### 13.3. Using One `enum` for Independent Data Dimensions

If `priority`, `channel`, and `status` are genuinely independent, merging them into dozens of combined constants can blow up state count faster. Only combine flags representing **the same mutually exclusive choice**.

### 13.4. Extracting Helpers with Too Many Mode Flags

A method `process(ticket, isClose, isReopen, isAdmin, skipAudit)` may reduce duplicated lines yet makes calls unreadable and expands behavior combinations. Identify genuinely distinct actions/contexts and use named APIs.

### 13.5. Refactoring Unintentionally Alters Side-Effect Order

Converting `if` to guard clauses can cause a data write or audit log to be skipped if old logic relied on ordering. Identify **side-effect points**, preserve transaction/resource cleanup, and test error paths.

### 13.6. Ignoring Invalid Historical Data

If the database previously allowed storing `started=false, closed=true`, switching directly to an `enum` without a mapping plan can make old records unreadable or misread. Decide how to classify, report errors, or migrate data per product requirements.

### 13.7. Assuming `synchronized` on One Object Suffices Across All Servers

Instance locks only protect threads on that specific object inside one JVM. If multiple servers handle the same ticket, check and update at the shared data store using appropriate transactions/versioning.

### 13.8. Treating Reduced Metrics as Proof of Successful Refactoring

Lower cyclomatic complexity does not guarantee enough tests, right permissions, or freedom from races. A multi-layered abstraction can shrink branches per method while increasing the burden of understanding the whole system.

### 13.9. Turning the State Transition Table Into a Dumping Ground for All Business Logic

A `Map` table suits simple state transitions. If an action involves billing, permissions, I/O, and notifications, do not cram all side effects into an unwieldy map structure. Use the table for **transition rules**, and keep transaction execution in appropriate services/adapters.

## 14. Code Review Checklist

When encountering a method with many `if`s or an object with many flags, you can check:

1. **Is this one behavior or multiple responsibilities?** Does it have a consistent name and goal?
2. **Are business conditions repeated in multiple places?** Do those spots share the same reason to change?
3. **Can conditions be expressed with clear names?** Do names aid quick reading without losing context?
4. **Are all branches truly necessary?** Can invalid inputs be rejected early with guard clauses?
5. **Are there nonsensical state combinations?** Do multiple booleans describe one mutually exclusive lifecycle?
6. **Who owns state-mutation authority?** Are there setters, fields, or shortcuts bypassing checks?
7. **Are calls order-dependent?** Are there required init, close, commit, or cancel steps?
8. **Are boundaries and invalid transitions tested?** Do tests confirm state is unchanged on rejection?
9. **Is there concurrency or multiple processes?** Is check-then-act protected at the right scope?
10. **Did refactoring increase coupling?** Were independent rules merged or overly generic helpers created?
11. **Are side effects and error contracts preserved?** Data writes, notifications, exceptions, audit?
12. **Do diagrams and docs reflect the change?** Are new states, forbidden operations, and rule sources clear?

A useful review comment often reads like:

> "The condition `started && !resolved && !closed` appears in two methods enforcing the same rule. If a waiting state is added, the two spots may drift. Can we establish one owner for ticket transitions and have both the UI check and update command reference the same rule?"

It pinpoints the **change risk** and an option to evaluate, rather than concluding "there are three ifs so the code is bad."

## 15. Self-Check Exercises

**Question 1.** A method has a six-branch `switch`, where each branch simply returns a clear status label. Is converting to the strategy pattern mandatory?

*Hint:* No. If the state set is finite, the code is easy to read, and tests exist, `switch` can be an appropriate representation. Evaluate by risk and likelihood of change.

**Question 2.** Two controllers use the same condition `ticket.status() == RESOLVED` to enable the close button, yet the service does not check status when updating. What is the risk?

*Hint:* Callers can send requests directly or state can change after the UI loads. The authoritative condition must be checked where the update is processed.

**Question 3.** How many combinations do three booleans `started`, `resolved`, and `closed` create? Why can this model be hard to maintain?

*Hint:* `2^3 = 8`. If the business only permits four states, the four invalid combinations must be prevented or handled. An enum with a state-transition API can clarify the model.

**Question 4.** Does using a single `enum` for both `status` and `priority` definitely reduce complexity?

*Hint:* No. Both properties may be independent; combining them into single constants creates a product of states without adding benefit.

**Question 5.** `allowedActions()` returns `CLOSE` for a `RESOLVED` ticket. Then someone else `REOPEN`s it, and the first user clicks close. Should `CLOSE` succeed because the UI previously displayed the button?

*Hint:* No. Current state must be re-checked when processing the update. UI rules are not final decision authority.

**Question 6.** A refactoring using guard clauses lowers nesting depth, yet accidentally skips closing a file on an error path. Can the refactoring be considered successful?

*Hint:* No. Readability improvements must not violate resource lifecycles. Use `try-with-resources`/`finally` and test exit paths.

**Question 7.** Two methods both use the condition `quantity > 0`. Should a shared validator always be extracted?

*Hint:* Not necessarily. If they are two independent rules, sharing can create coupling. If the condition belongs to a single quantity type managed by one business domain, a value type with constructor validation can be used.

**Question 8.** Why do JUnit tests for `TicketWorkflow` not prove state is persisted properly when two servers concurrently modify the same ticket?

*Hint:* The example only holds state in one instance and locking applies within one JVM. Integration tests with transactions/concurrency on the shared store are required.

**Question 9.** Adding a `WAITING_FOR_CUSTOMER` state to the ticket model. What needs reviewing?

*Hint:* Valid transitions, action-advertising sites, tests, access permissions, persistence mappings, and clients consuming the enum/state over APIs.

**Question 10.** A new helper `process(ticket, true, false, true)` eliminates 20 duplicated lines. What should be checked before accepting it?

*Hint:* Meaning of each flag, valid combinations, rule ownership, testability, coupling across behaviors, and whether a named API or separate responsibility components would be clearer.

**Question 11.** Cyclomatic complexity decreased, yet the rules allowing a ticket to close still live in three services. Which code smell remains unresolved?

*Hint:* Knowledge duplication and lack of a decision owner. Reducing branches inside each method does not eliminate the risk of the policy being updated out of sync.

**Question 12.** An object stores `status = CLOSED` while `resolvedAt = null`. Can we immediately conclude the data is wrong?

*Hint:* Not enough evidence. Check the data contract: must every closed ticket be resolved first and have a `resolvedAt` timestamp? If that is a true invariant, validation/migration and tests are needed; if there is a valid special closing path, the model should express it clearly.

## Takeaways

**Repeated conditions, excessive branching, and hard-to-track state are signals worth investigating because they can scatter business decisions, permit meaningless data combinations, and amplify small changes.** Not every conditional branch is bad; what matters is whether maintainers can identify **the rule, its owner, valid states, and the consequences of each transition**.

When refactoring, prioritize clarifying responsibilities, reducing knowledge duplication, naming conditions, using guard clauses appropriately, and modeling lifecycles with types and transition APIs when warranted. At the same time, preserve error contracts, handle side effects, and test success/failure paths; do not mistake in-memory locks for multi-server concurrency guarantees.

**Success is not measured solely by the number of `if`s removed**, but by code becoming **easier to understand, easier to verify, and safer when requirements change**.
