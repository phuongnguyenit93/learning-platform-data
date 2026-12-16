# Modeling Business States with Types Instead of Multiple Boolean Flags

An approval request can be in **draft**, **pending review**, **approved**, **rejected**, or **cancelled** states. If all of these are stored using flags such as `isSubmitted`, `isApproved`, `isRejected`, and `isCancelled`, developers must constantly remember which combinations are valid. If a single piece of code forgets to clear `isRejected` when setting `isApproved`, the system ends up with a request that is simultaneously rejected and approved.

In the **Types and Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module, we explore how to turn **mutually exclusive states** into **data-type variants**, so programs express business rules structurally instead of through a set of manually synchronized flags.

~~~text
Multi-flag model:

Request {
  submitted: boolean
  approved: boolean
  rejected: boolean
  cancelled: boolean
  reviewerId: String?
  rejectionReason: String?
}

       2^4 = 16 flag combinations
                |
                v
       Many meaningless combinations

Type-driven model:

                 RequestState
                      |
       +--------------+--------------+
       |              |              |
      Draft        Pending        Approved
                                      ...
       |              |              |
   draft data    submittedAt     approver,
                                 approvedAt
~~~

A state that is **type-valid** is not necessarily **completely valid across all business rules**. Using a `sealed interface` prevents an object from holding both `Approved` and `Rejected` variants at once, yet it does not automatically prove **who is authorized to approve**, **when approval is permitted**, or **whether database records are valid**. This lesson distinguishes those levels of guarantees clearly.

## Learning Objectives

After this lesson, you will be able to:

- Explain **boolean blindness**, the \(2^n\) combination count, and why multiple state flags introduce bugs.
- Distinguish **product types** (*coexisting fields*) from **sum types** (*one of several cases*), and understand how to combine them.
- Use `enum`, `sealed interface`, `record`, and value objects to model states carrying distinct data.
- Design a **state transition table** returning typed errors for invalid transitions.
- Write **pure functions** taking an immutable state and an action to produce the next state without mutating old data.
- Distinguish **type-level validity**, **invariant validity**, **business authorization**, and **successful commit**.
- Place **I/O, authorization checks, clocks, transactions, and auditing** at the proper boundary.
- Test **all edges of a state machine**, error branches, immutability, and concurrent update conflicts.
- Recognize when a simple `enum` or single `boolean` suffices instead of building an elaborate typestate system.

Examples throughout use **Java 17** without preview features. Pattern-matching `switch` statements over `sealed` types are **not** used because they require preview mode in Java 17; instead, the code uses standardized `instanceof` pattern matching.

## 1. The Problem: Flag Combinations Grow Exponentially

With \(n\) independent boolean flags, the number of representable combinations is:

\[
2^n.
\]

If there are four status flags:

\[
2^4=16.
\]

Yet the business workflow only has five basic states: `Draft`, `Pending`, `Approved`, `Rejected`, `Cancelled`. Combinations like `approved=true` and `rejected=true` **do not represent a valid state** in this workflow.

~~~java
record ApprovalFlags(
    boolean submitted,
    boolean approved,
    boolean rejected,
    boolean cancelled
) {}

var impossible = new ApprovalFlags(
    true, true, true, true
); // Java still allows constructing this object.
~~~

A `record` supplies a constructor, `equals`, `hashCode`, and `toString`, but **does not define business rules on its own**. Even though a record is immutable, it can still represent invalid state combinations.

### 1.1. 16 combinations do not mean 16 valid states

A typical flag mapping:

| State | submitted | approved | rejected | cancelled |
| --- | --- | --- | --- | --- |
| Draft | false | false | false | false |
| Pending | true | false | false | false |
| Approved | true | true | false | false |
| Rejected | true | false | true | false |
| Cancelled | depends on prior state | false | false | true |

Even the `Cancelled` row reveals an ambiguity: cancelling from draft differs from cancelling while pending review. Having to rely on `submitted` to explain past history mixes **current state** with **process history**.

Adding `paid`, `shipped`, `refunded`, and `archived` raises the combinations to \(2^8=256\). Not every combination is wrong; some flags are genuinely **independent**, such as `emailVerified` and `marketingOptIn`. The issue arises when **multiple flags are used to represent mutually exclusive alternatives or tightly coupled constraints**.

### 1.2. Flags and nulls often go hand in hand

~~~java
record ApprovalRequest(
    boolean approved,
    boolean rejected,
    String reviewerId,
    String rejectionReason
) {}
~~~

This API still permits constructing:

~~~java
new ApprovalRequest(false, false, "bob", "Missing documents");
new ApprovalRequest(true, false, null, "Rejected");
new ApprovalRequest(true, true, "bob", "Invalid data");
~~~

To interpret this data, every caller must check multiple relationships:

- If approved, there must be a reviewer.
- If rejected, there must be a reason and a reviewer.
- If pending, there must not be a rejection reason yet.
- It cannot be both approved and rejected.

These conditions get duplicated across **constructors, APIs, UIs, database mappers, serializers, tests, and services**, so missing a check in just one spot creates inconsistent data.

## 2. Boolean Blindness: The `boolean` Type Does Not Say "What"

Consider an API:

~~~java
sendNotification(user, true, false, true);
~~~

The three arguments `true`, `false`, `true` might stand for:

~~~text
urgent?
sendEmail?
includeAttachment?
~~~

The compiler sees only **three booleans**, offering the reader no help distinguishing their meanings. This is *boolean blindness*—losing semantics by encoding distinct concepts with the same `boolean` type.

### 2.1. Not all booleans are bad

~~~java
boolean isEmpty = list.isEmpty();
boolean hasPermission = accessPolicy.allows(user, resource);
~~~

These values represent **true yes/no questions**, where booleans are usually appropriate. There is no need to turn every predicate into a `sealed interface`.

Problems arise when a `boolean`:

- Encodes a **business state belonging to multiple mutually exclusive alternatives**.
- Accompanies multiple related flags that must stay synchronized.
- Governs the **presence of other fields**.
- Takes on different meanings at different points in the lifecycle.
- Appears as an unnamed parameter in a multi-argument API.

### 2.2. Replace "mode" flags with named types

Instead of:

~~~java
// Hard to read:
renderReport(data, true, false);
~~~

we can use:

~~~java
enum ReportFormat { PDF, CSV }
enum DetailLevel { SUMMARY, FULL }

renderReport(data, ReportFormat.PDF, DetailLevel.SUMMARY);
~~~

This is a case where an **enum** works well if each choice only needs a name, without specialized payloads or complex transition paths. `sealed` is not necessary everywhere.

## 3. Product Types: Combining Coexisting Data

A **product type** holds multiple components simultaneously. In Java, `record` is a natural fit:

~~~java
record Money(long minorUnits, String currency) {}

record RequestData(
    String requestId,
    String ownerId,
    String description,
    Money amount
) {}
~~~

Every `RequestData` has a request ID, owner, description, *and* amount *at the same time*. This is not an "either request ID or amount" choice; the fields together form one **value**.

### 3.1. Structural immutability is not enough for invariants

The snippet above still allows `Money(-20, "")` without a validating constructor. A sound value object protects its rules:

~~~java
record Money(long minorUnits, String currency) {
    Money {
        if (minorUnits < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        java.util.Objects.requireNonNull(currency, "currency");
        if (!currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency");
        }
    }
}
~~~

`[A-Z]{3}` checks the **format of the code**, not whether the currency is supported or active in the system; production requires an explicit policy. This lesson illustrates **types and invariants**, not universal financial rules.

### 3.2. Product types fit data shared across all states

Request ID, owner, and locked-in amount can reside in an immutable `RequestData` and be **shared** across `Draft`, `Pending`, `Approved`, `Rejected`, and `Cancelled`. No manual field-by-field copying is needed during state transitions.

## 4. Sum Types: Strictly One Meaningful Case

A **sum type** represents a value belonging to **one of several variants**.

In Java 17:

~~~java
sealed interface ApprovalState
    permits Draft, Pending, Approved, Rejected, Cancelled {}

record Draft(RequestData data)
    implements ApprovalState {}

record Pending(RequestData data, java.time.Instant submittedAt)
    implements ApprovalState {}

record Approved(
    RequestData data,
    java.time.Instant submittedAt,
    java.time.Instant approvedAt,
    String approvedBy
) implements ApprovalState {}

record Rejected(
    RequestData data,
    java.time.Instant submittedAt,
    java.time.Instant rejectedAt,
    String reviewedBy,
    String reason
) implements ApprovalState {}

record Cancelled(
    RequestData data,
    java.time.Instant cancelledAt,
    String cancelledBy,
    String reason
) implements ApprovalState {}
~~~

An `ApprovalState` is **one concrete variant**. There is no constructor accepting both `approved=true` and `rejected=true`: the program no longer models those two situations as **two flags on the same object**.

### 4.1. "Sum of products"

The model typically takes the form:

~~~text
ApprovalState
    = Draft(RequestData)
    | Pending(RequestData, submittedAt)
    | Approved(RequestData, submittedAt, approvedAt, approvedBy)
    | Rejected(RequestData, submittedAt, rejectedAt, reviewedBy, reason)
    | Cancelled(RequestData, cancelledAt, cancelledBy, reason)
~~~

The **sum** expresses "one of five cases"; each branch is a **product** holding the exact fields required for that case.

### 4.2. Data appears only in the state that needs it

In a flag-based model, `rejectionReason` can be null or populated even when not rejected. With a sum type:

- `Rejected` **must carry** `reason`.
- `Approved` **must carry** `approvedBy`.
- `Draft` **has no** `approvedAt` or `reason`.

If a non-blank rejection reason is an invariant, `Rejected`'s constructor must also check `reason.isBlank()`. Thus **shape** is expressed via types, while **value constraints** are guarded inside constructors.

### 4.3. Limits of "making illegal states unrepresentable"

The slogan *make illegal states unrepresentable* means using type structure so **many nonsensical combinations cannot be constructed** through normal APIs. It does **not** mean every structurally valid state is permitted in business history.

For instance, `new Approved(...)` can be called directly if its constructor is public to callers; the `Approved` type alone does not prove the request previously passed through `Pending`. Guaranteeing valid transitions requires **controlled creation/transition APIs, proper constructor visibility, and persistence protocols**.

## 5. `enum` or `sealed interface`?

An `enum` suffices if you only need **phase names**:

~~~java
enum Status {
    DRAFT, PENDING, APPROVED, REJECTED, CANCELLED
}
~~~

However, if phases carry **different data**, an `enum` plus nullable fields brings back the old problem:

~~~java
record RequestWithEnum(
    Status status,
    String approvedBy,
    String rejectionReason
) {}
~~~

You can still get `status=APPROVED` with `approvedBy=null` or an invalid `rejectionReason`. Choose based on needs:

| Condition | Choice |
| --- | --- |
| Only a label is needed; all fields are shared | `enum` + value objects enforcing invariants |
| Each phase carries its own distinct data | `sealed interface` + variant `record`s |
| Multiple genuinely independent state axes | Orthogonal types/enums, not forced onto one axis |
| Need phase-restricted commands at compile time | Typestate/generic wrappers with controlled factories |
| State stored outside Java (DB/API) | Schema, decoders, and boundary validation |

**You do not always need to replace every boolean with a large hierarchy.** Pick the smallest structure that accurately expresses the important constraints.

## 6. Separating Mutually Exclusive States from Independent Axes

Suppose an account has:

- Lifecycle status: `NEW`, `ACTIVE`, `SUSPENDED`, `CLOSED`.
- Notification channels: `EMAIL`, `SMS`, `PUSH`, which may be enabled simultaneously.
- Permission role: `VIEWER`, `EDITOR`, `ADMIN`.

These are **different dimensions**. Attempting to build a single enum:

~~~text
ACTIVE_VIEWER_EMAIL
ACTIVE_EDITOR_EMAIL_SMS
SUSPENDED_ADMIN_PUSH
...
~~~

multiplies the variant count across choices, becoming even harder to maintain than the original booleans.

A sensible design:

~~~java
enum Lifecycle { NEW, ACTIVE, SUSPENDED, CLOSED }
enum Role { VIEWER, EDITOR, ADMIN }
enum Channel { EMAIL, SMS, PUSH }

record AccountConfig(
    Lifecycle lifecycle,
    Role role,
    java.util.Set<Channel> channels
) {
    AccountConfig {
        java.util.Objects.requireNonNull(lifecycle);
        java.util.Objects.requireNonNull(role);
        channels = java.util.Set.copyOf(channels);
    }
}
~~~

`Set<Channel>` models a **multi-select set**; three independent boolean flags permitting all combinations might also be reasonable. If there is a rule "do not send notifications when CLOSED", put it in a **transition/policy**, rather than generating hundreds of classes.

### 6.1. When is a set of booleans genuinely independent?

If `canRead`, `canWrite`, and `canExport` are privileges toggled independently, three booleans or `Set<Permission>` can model the domain well. Convert flags into a sum type only when they **represent mutually exclusive states**, not merely because they happen to sit side by side.

### 6.2. Avoid redundant state

If `status == APPROVED` already indicates approval, do not store a separate mutable `boolean isApproved`. That is **derived data**:

~~~java
static boolean isApproved(ApprovalState state) {
    return state instanceof Approved;
}
~~~

This function computes from **a single source of truth**, rather than keeping two fields synchronized. A boolean predicate here is completely appropriate: it **asks a question about state**, rather than replacing state.

## 7. Build a State Transition Table Before Writing Code

Having five type variants does not yet describe **valid transition paths**. You need a transition table:

| From state | Action | To state | Additional conditions |
| --- | --- | --- | --- |
| `Draft` | `Submit` | `Pending` | Submitter is the request owner |
| `Draft` | `Cancel` | `Cancelled` | Canceller is the owner, valid reason |
| `Pending` | `Approve` | `Approved` | Reviewer differs from owner; approval authority verified |
| `Pending` | `Reject` | `Rejected` | Reviewer differs from owner; valid reason |
| `Pending` | `Cancel` | `Cancelled` | Canceller is the owner |
| `Approved` | Any action in table | Unchanged | Terminal state in this example |
| `Rejected` | Any action in table | Unchanged | Terminal state in this example |
| `Cancelled` | Any action in table | Unchanged | Terminal state in this example |

**Rules of this lesson:** disallow approving an unsubmitted request; disallow approving and rejecting simultaneously; disallow cancelling after approval. A real product might support *reopen*, *appeal*, *withdraw*, or *revoke approval*—each capability must be added to the **transition table** and tested.

~~~text
       +------------------+
       | Draft            |
       +------------------+
          | Submit    \ Cancel
          v            \
       +------------------+            +------------------+
       | Pending          |----------->| Cancelled        |
       +------------------+  Cancel    +------------------+
          |       |
   Approve|       |Reject
          v       v
   +----------+ +----------+
   | Approved | | Rejected |
   +----------+ +----------+

  Approved / Rejected / Cancelled:
  terminal states in this model.
~~~

### 7.1. "Allowed" does not depend solely on the state variant

Even `Pending + Approve` is not enough. You must consider:

- Is the actor authenticated?
- Does the actor hold a valid role/permission at the time of decision?
- Is the actor forbidden from self-approving their own request?
- Is the decision timestamp valid relative to `submittedAt`?
- Is the snapshot read by the client still the current updatable revision?

These checks belong to distinct **authorization, validation, transition, and concurrency** layers. We represent the necessary conditions using named inputs and typed errors.

### 7.2. Do not write transitions using scattered flag updates

~~~java
// Prone to invalid states across branches:
// request.setApproved(true);
// request.setPending(false);
// request.setRejected(false);
// request.setApprovedBy(actor);
~~~

If an exception occurs mid-way through setter calls or one field is missed, the object temporarily enters an illegal state. Instead, **construct a whole immutable `Approved` value** and publish it via a consistent protocol.

## 8. State, Action, and Event Are Three Distinct Concepts

A practical state machine needs at least three distinct ideas:

| Concept | Meaning | Example |
| --- | --- | --- |
| **State** | Current truth of the aggregate | `Pending(request,submittedAt)` |
| **Action/Command** | Request to perform a change | `Approve(actorId)` |
| **Event** | What happened after a valid change was accepted | `ApprovalGranted(requestId,actorId,at)` |

**An action is not a committed event.** A client may send `Approve`, only to be rejected because the request was already cancelled. In that case, **no** "approved" event may be recorded.

~~~text
snapshot + action + explicit context
                  |
                  v
           pure transition
            /           \
           v             v
     Rejected(error)    Accepted(newSnapshot,event)
           |             |
           v             v
    report to caller    shell commits and publishes
~~~

An action may yield multiple events if domain rules demand it—for instance, `Approve` producing both `Approved` and a notification trigger. This lab emits **one `TransitionEvent`** per transition for observability.

### 8.1. Why not write events directly inside the transition?

~~~java
// Not a functional core:
// if (action instanceof Approve) {
//     database.save(state);
//     emailService.sendApproved(...);
//     return new Approved(...);
// }
~~~

If DB or email calls happen mid-computation, I/O errors can cause **partial side effects** without the state committing. In functional style:

~~~text
decide(snapshot, action, now) -> Result<Decision>
Decision = (newSnapshot, event)
~~~

`decide` only **computes the decision**. The shell owns transactions, idempotency, outboxes, and publishing events after commit.

### 8.2. Events should not be confused with current state

`Approved` is the current state; an `APPROVED` event is **a record of the transition**. If the system needs history across multiple submissions, withdrawals, and reopenings, store event/history logs or dedicated process fields. Do not pile booleans like `wasSubmitted`, `everRejected`, and `currentlyApproved` onto the same object without separating **history** from **current state**.

## 9. Modeling Actions with Types Instead of `doApprove=true`

A multi-flag API might look like:

~~~java
// Forces reading the method implementation to know what the two flags mean:
// update(request, true, false, false, actorId, reason);
~~~

Switch to a **sum type of actions**:

~~~java
sealed interface ApprovalAction
    permits Submit, Approve, Reject, Cancel {}

record Submit(String actorId) implements ApprovalAction {}
record Approve(String actorId) implements ApprovalAction {}
record Reject(String actorId, String reason)
    implements ApprovalAction {}
record Cancel(String actorId, String reason)
    implements ApprovalAction {}
~~~

At the call site:

~~~java
ApprovalAction action = new Reject(
    "reviewer-7", "Thiếu chữ ký"
);
~~~

We no longer guess which flag represents rejection or why a rejection reason accompanies an approve action.

### 9.1. Actions also need invariants

`new Reject("",null)` is still invalid. Constructors should enforce non-empty `actorId` and non-blank `reason`. If raw data arrives over HTTP, **the adapter must validate** the JSON request before creating domain actions. Constructor errors can catch programmer misuse; expected input errors should become proper validation responses.

### 9.2. Give each action its own data

`Submit` may need only `actorId`. `Reject` also needs `reason`, whereas `Approve` should not demand a meaningless `reason`. This is the payoff of sum of products: **each variant contains the exact data needed for its business operation**.

## 10. State Transitions as Pure Transformations

Mathematical idea:

\[
\delta:S\times A\times C\to Result(S',E),
\]

where:

- \(S\) is the current state.
- \(A\) is the action.
- \(C\) is **explicit value context**, such as the `Instant` timestamp and verified permissions.
- \(S'\) is the next state.
- \(E\) is a typed domain error.

In Java, this can be expressed as:

~~~java
// Illustrative signature; full runnable code follows below.
static Result<Decision> decide(
    Snapshot current,
    ApprovalAction action,
    Instant occurredAt
);
~~~

The function **does not** mutate `current`. Given the same three input values, it returns **the same value-equal decision** or the same error.

### 10.1. Why pass `Instant occurredAt`?

~~~java
// Impure with respect to time:
// Instant now = Instant.now();
// return new Approved(data, now, reviewer);
~~~

If `now()` is called inside the core, running with the same state and action twice can produce different outputs. The shell reads the clock once:

~~~text
Shell: now = clock.instant()
             |
             v
Core: decide(current, action, now)
~~~

When tests need to simulate a point in time, simply pass `Instant.parse(...)` without mocking the entire JVM clock.

### 10.2. Why should the output state be immutable?

If a function mutates `current` and returns the same object reference:

~~~java
// current.setApproved(true);
// return current;
~~~

callers holding the old snapshot suddenly see mutated data. In FP, **before and after states** are separate values that can be logged, compared, or tested:

~~~text
S0: Draft
S1: Pending
S2: Approved

S0 and S1 remain intact for inspection after S2 is created.
~~~

An implementation may use a **local mutable buffer** while building a value, provided it never mutates inputs or leaks mutable references. Purity is about **observable behavior**, not counting assignment statements.

## 11. Typed Errors: An Invalid Transition Is Not a "Special State"

Attempting to `Approve` a `Draft` should not return `Approved(false)` or `null`. We need a **meaningful failure result**:

~~~java
enum ErrorCode {
    INVALID_TRANSITION,
    NOT_OWNER,
    SELF_REVIEW,
    BACKDATED_ACTION,
    REVISION_EXHAUSTED
}

record DomainError(ErrorCode code, String detail) {}
~~~

A `Result<T>` type has two cases:

~~~text
Result<T>
  = Ok(T)
  | Err(DomainError)
~~~

Examples:

~~~text
decide(Draft, Approve(reviewer), timestamp)
   -> Err(INVALID_TRANSITION)

decide(Pending, Approve(owner), timestamp)
   -> Err(SELF_REVIEW)

decide(Pending, Approve(otherReviewer), timestamp)
   -> Ok(Decision(Approved(...), event))
~~~

**A transition rejection error is not a new state variant.** Putting `INVALID_TRANSITION` inside the state enum risks persisting a broken "in error" aggregate as if it were a normal workflow phase.

### 11.1. Separating expected errors from programming bugs

| Situation | Appropriate handling |
| --- | --- |
| Client tries to approve a cancelled request | `Err(INVALID_TRANSITION)` |
| Owner tries to self-approve | `Err(SELF_REVIEW)` |
| Non-owner tries to cancel | `Err(NOT_OWNER)` |
| Code constructs an action with `actorId=null` directly | Constructor fails fast or validate raw payload first |
| Database timeout on commit | Separate infrastructure/transaction error |
| CAS fails due to stale revision | Persistence-layer conflict, not a `Cancelled` state |

`Result` only helps **represent anticipated errors**. It does not prevent `OutOfMemoryError`, exceptions thrown by callbacks, or transaction failures.

## 12. Java 17 `sealed` and Exhaustiveness Checking Limitations

`sealed interface` restricts which classes are **allowed to implement it**, forming a known set of variants within the module/package per Java rules:

~~~java
sealed interface DecisionState
    permits Working, Done, Failed {}

record Working() implements DecisionState {}
record Done(String by) implements DecisionState {}
record Failed(String reason) implements DecisionState {}
~~~

When code consumes the state:

~~~java
static String describe(DecisionState s) {
    if (s instanceof Working) {
        return "In progress";
    }
    if (s instanceof Done d) {
        return "Done by " + d.by();
    }
    if (s instanceof Failed f) {
        return "Failed: " + f.reason();
    }
    throw new IllegalStateException("Unhandled state");
}
~~~

In **Java 17 without preview flags**, we use `instanceof` pattern matching as shown above. The compiler knows the sealed variant set, yet **an `if` chain is not compiler-enforced for exhaustiveness** the way modern pattern switches are. If a new variant is added, reviewers must update `describe` and tests. Pattern matching for `switch` was a preview feature before finalization in later Java versions; **do not present Java 21 switch pattern code as standard Java 17**.

### 12.1. `sealed` does not replace constructor validation

~~~java
record Done(String by) implements DecisionState {}
~~~

Calling `new Done(null)` is still possible unless the constructor validates. `sealed` restricts **subtypes**, not **internal field values of each variant**.

### 12.2. Restricting state construction

To ensure every `Approved` instance can only be created by the domain service, you can:

- Nest state implementations inside an enclosing domain class with appropriate **`private`** visibility.
- Expose only `decide`/factory APIs and **hide direct constructors**.
- Pair `sealed` + `record` constructor invariants with boundary authorization checks.
- Keep persistence/DTO types separate and **never let deserialization bypass validation**.

You cannot take a **serialized `"APPROVED"` string** and treat it as proof of properly sequenced approval. An in-memory JVM type-state is **not database provenance or authorization proof**.

## 13. Designing State with Version Metadata

If multiple reviewers handle the same request concurrently:

~~~text
Reviewer A reads Pending, revision=7.
Reviewer B reads Pending, revision=7.
Reviewer A approves -> Approved, revision=8.
Reviewer B rejects -> Rejected, revision=8?
~~~

If both overwrite without conflict detection, the system can lose an earlier decision. We can wrap state in a snapshot:

~~~java
record Snapshot(long revision, ApprovalState state) {
    Snapshot {
        if (revision < 0) {
            throw new IllegalArgumentException("Negative revision");
        }
        java.util.Objects.requireNonNull(state);
    }
}
~~~

Pure `decide` produces a **candidate snapshot** with `revision+1`. Deciding **which candidate gets committed** is storage's responsibility:

~~~text
read Snapshot(revision=7)
       |
       v
decide(...) -> candidate(revision=8)
       |
       v
CAS/UPDATE ... WHERE revision = 7
       |
     success? ----- no ---> conflict/retry/reload
       |
      yes
       v
persist candidate + audit/outbox
~~~

### 13.1. Two valid candidate states cannot both commit

`Approved` and `Rejected` are **both type-valid variants**; yet they cannot **both become the current state for the same request/revision**. Atomic compare-and-set or optimistic locking prevents lost updates under contention.

### 13.2. Revision is not authorization

Knowing the latest revision does **not** authorize a client to approve. Authorization must verify the actor, tenant, role, and access policy. Sometimes permissions change mid-request; the shell must enforce authorization at an appropriate **point/transaction**.

### 13.3. Even `long` has a limit

At `revision=Long.MAX_VALUE`, adding 1 overflows. The domain can return `Err(REVISION_EXHAUSTED)` or adopt an epoch/version strategy. Never silently wrap around to negative numbers when using revision for optimistic concurrency.

## 14. Modeling Effects as Data Instead of Running Them During Computation

After `decide`, instead of directly calling:

~~~java
// sendEmail(request.ownerId(), "Approved");
// auditRepository.write(...);
~~~

we produce an event value such as:

~~~text
TransitionEvent(
  requestId="REQ-01",
  from=DRAFT,
  to=PENDING,
  actorId="alice",
  occurredAt="2026-12-07T10:00:00Z",
  fromRevision=0,
  toRevision=1
)
~~~

`TransitionEvent` is **a value describing what ought to be recorded**, not automatic proof that the event has committed. The shell can:

1. Open a transaction.
2. Verify the expected revision.
3. Persist the snapshot and event/outbox together in the same transaction.
4. Commit.
5. Have a separate worker deliver notifications from the outbox with retry/idempotency.

This makes the core easy to test without a database or email server. The shell still has to handle network drops, duplicate delivery, authorization, and consistency; **sum/record types do not eliminate side effects**.

## 15. Case Study: Expense Request Approval

We design a state machine for internal expense requests using **immutable values** and explicit state variants instead of four flags. The aim is to demonstrate **functional programming at the data-modeling level**, not to supply a full enterprise procurement/payment system.

### 15.1. Stated assumptions

- A request has an ID, owner, description, integer amount in minor units, and currency code.
- The owner may `Submit` or `Cancel` from `Draft`.
- The owner may `Cancel` while `Pending`.
- An actor other than the owner may `Approve`/`Reject` while `Pending`, **after the shell has verified reviewer authority**.
- A reviewer may not self-approve their own request.
- `Approved`, `Rejected`, and `Cancelled` are terminal states.
- Rejection/cancellation reasons must not be blank.
- The action's `Instant` is supplied externally and must not precede `submittedAt` for decisions on `Pending`.
- Every valid transition increments `revision` by 1 and produces a `TransitionEvent` **value**.
- `decide` does not send emails, save to a DB, or read the system clock.

### 15.2. Things not implied by types alone

`ActorId("reviewer-1")` **does not prove** the user is logged in or authorized. `Approve` does not mean the event has committed. Currency code `[A-Z]{3}` does not mean every code is supported. Nor does this example implement tax, currency conversion, refunds, or multi-stage approvals; adding those requires expanding the specification and tests.

## 16. Complete Java 17 Program: `TypedApprovalDemo`

Below is a standalone `TypedApprovalDemo.java` file using JDK 17 with no preview features. Inner types are package-scoped to keep the API concise for examples; in production libraries, consider **hiding state constructors/implementations**, exposing factories, and tightening public boundaries so callers cannot bypass workflow rules.

~~~java
import java.math.BigInteger;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Function;

public final class TypedApprovalDemo {
    private TypedApprovalDemo() {}

    record ActorId(String value) {
        ActorId {
            value = Objects.requireNonNull(value, "actor").strip();
            if (value.isEmpty() || value.length() > 64) {
                throw new IllegalArgumentException("Invalid actor");
            }
        }
    }

    // Shared data: present in every state.
    record RequestData(
        String requestId,
        ActorId owner,
        String description,
        BigInteger amountMinor,
        String currency
    ) {
        RequestData {
            requestId = Objects.requireNonNull(
                requestId, "requestId"
            ).strip();
            Objects.requireNonNull(owner, "owner");
            description = Objects.requireNonNull(
                description, "description"
            ).strip();
            Objects.requireNonNull(amountMinor, "amountMinor");
            currency = Objects.requireNonNull(
                currency, "currency"
            ).strip();

            if (requestId.isEmpty() || description.isEmpty()
                    || amountMinor.signum() <= 0
                    || !currency.matches("[A-Z]{3}")) {
                throw new IllegalArgumentException(
                    "Invalid request data"
                );
            }
        }
    }

    // A state belongs to strictly one variant.
    sealed interface State
        permits Draft, Pending, Approved, Rejected, Cancelled {
        RequestData request();
    }

    record Draft(RequestData request) implements State {
        Draft {
            Objects.requireNonNull(request, "request");
        }
    }

    record Pending(
        RequestData request,
        Instant submittedAt
    ) implements State {
        Pending {
            Objects.requireNonNull(request, "request");
            Objects.requireNonNull(submittedAt, "submittedAt");
        }
    }

    record Approved(
        RequestData request,
        Instant submittedAt,
        Instant approvedAt,
        ActorId approvedBy
    ) implements State {
        Approved {
            Objects.requireNonNull(request, "request");
            Objects.requireNonNull(submittedAt, "submittedAt");
            Objects.requireNonNull(approvedAt, "approvedAt");
            Objects.requireNonNull(approvedBy, "approvedBy");
            if (approvedAt.isBefore(submittedAt)
                    || approvedBy.equals(request.owner())) {
                throw new IllegalArgumentException(
                    "Invalid approval"
                );
            }
        }
    }

    record Rejected(
        RequestData request,
        Instant submittedAt,
        Instant rejectedAt,
        ActorId reviewedBy,
        String reason
    ) implements State {
        Rejected {
            Objects.requireNonNull(request, "request");
            Objects.requireNonNull(submittedAt, "submittedAt");
            Objects.requireNonNull(rejectedAt, "rejectedAt");
            Objects.requireNonNull(reviewedBy, "reviewedBy");
            reason = Objects.requireNonNull(
                reason, "reason"
            ).strip();
            if (rejectedAt.isBefore(submittedAt)
                    || reviewedBy.equals(request.owner())
                    || reason.isEmpty()) {
                throw new IllegalArgumentException(
                    "Invalid rejection"
                );
            }
        }
    }

    record Cancelled(
        RequestData request,
        Instant cancelledAt,
        ActorId cancelledBy,
        String reason
    ) implements State {
        Cancelled {
            Objects.requireNonNull(request, "request");
            Objects.requireNonNull(cancelledAt, "cancelledAt");
            Objects.requireNonNull(cancelledBy, "cancelledBy");
            reason = Objects.requireNonNull(
                reason, "reason"
            ).strip();
            if (!cancelledBy.equals(request.owner())
                    || reason.isEmpty()) {
                throw new IllegalArgumentException(
                    "Invalid cancellation"
                );
            }
        }
    }

    enum Phase {
        DRAFT, PENDING, APPROVED, REJECTED, CANCELLED
    }

    // For UI/reporting; avoids storing an extra isApproved boolean.
    static Phase phase(State state) {
        Objects.requireNonNull(state, "state");
        if (state instanceof Draft) return Phase.DRAFT;
        if (state instanceof Pending) return Phase.PENDING;
        if (state instanceof Approved) return Phase.APPROVED;
        if (state instanceof Rejected) return Phase.REJECTED;
        if (state instanceof Cancelled) return Phase.CANCELLED;
        throw new IllegalStateException("Unhandled state");
    }

    record Snapshot(long revision, State state) {
        Snapshot {
            if (revision < 0) {
                throw new IllegalArgumentException(
                    "Negative revision"
                );
            }
            Objects.requireNonNull(state, "state");
        }
    }

    static Snapshot initial(RequestData request) {
        return new Snapshot(0, new Draft(request));
    }

    // Each action carries only the data needed for that command.
    sealed interface Action
        permits Submit, Approve, Reject, Cancel {
        ActorId actor();
    }

    record Submit(ActorId actor) implements Action {
        Submit {
            Objects.requireNonNull(actor, "actor");
        }
    }

    record Approve(ActorId actor) implements Action {
        Approve {
            Objects.requireNonNull(actor, "actor");
        }
    }

    record Reject(
        ActorId actor,
        String reason
    ) implements Action {
        Reject {
            Objects.requireNonNull(actor, "actor");
            reason = Objects.requireNonNull(
                reason, "reason"
            ).strip();
            if (reason.isEmpty()) {
                throw new IllegalArgumentException(
                    "Blank rejection reason"
                );
            }
        }
    }

    record Cancel(
        ActorId actor,
        String reason
    ) implements Action {
        Cancel {
            Objects.requireNonNull(actor, "actor");
            reason = Objects.requireNonNull(
                reason, "reason"
            ).strip();
            if (reason.isEmpty()) {
                throw new IllegalArgumentException(
                    "Blank cancellation reason"
                );
            }
        }
    }

    enum ErrorCode {
        INVALID_TRANSITION,
        NOT_OWNER,
        SELF_REVIEW,
        BACKDATED_ACTION,
        REVISION_EXHAUSTED,
        STALE_REVISION
    }

    record DomainError(ErrorCode code, String detail) {
        DomainError {
            Objects.requireNonNull(code, "code");
            detail = Objects.requireNonNull(
                detail, "detail"
            ).strip();
            if (detail.isEmpty()) {
                throw new IllegalArgumentException(
                    "Error detail required"
                );
            }
        }
    }

    // Typed result: success or an expected business error.
    sealed interface Result<T> permits Ok, Err {
        <U> Result<U> map(
            Function<? super T, ? extends U> mapper);

        <U> Result<U> flatMap(
            Function<? super T, ? extends Result<U>> mapper);
    }

    record Ok<T>(T value) implements Result<T> {
        Ok {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public <U> Result<U> map(
                Function<? super T, ? extends U> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Ok<>(
                Objects.requireNonNull(
                    mapper.apply(value), "mapped value"
                )
            );
        }

        @Override
        public <U> Result<U> flatMap(
                Function<? super T, ? extends Result<U>> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return Objects.requireNonNull(
                mapper.apply(value), "mapped result"
            );
        }
    }

    record Err<T>(DomainError error) implements Result<T> {
        Err {
            Objects.requireNonNull(error, "error");
        }

        @Override
        public <U> Result<U> map(
                Function<? super T, ? extends U> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Err<>(error);
        }

        @Override
        public <U> Result<U> flatMap(
                Function<? super T, ? extends Result<U>> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Err<>(error);
        }
    }

    private static <T> Result<T> error(
            ErrorCode code, String detail) {
        return new Err<>(new DomainError(code, detail));
    }

    // Event is a value for the shell to persist upon commit.
    record TransitionEvent(
        String requestId,
        Phase from,
        Phase to,
        ActorId actor,
        Instant occurredAt,
        long previousRevision,
        long revision
    ) {
        TransitionEvent {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(from, "from");
            Objects.requireNonNull(to, "to");
            Objects.requireNonNull(actor, "actor");
            Objects.requireNonNull(occurredAt, "occurredAt");
            if (requestId.isBlank()
                    || from == to
                    || previousRevision < 0
                    || previousRevision == Long.MAX_VALUE
                    || revision != previousRevision + 1) {
                throw new IllegalArgumentException(
                    "Invalid transition event"
                );
            }
        }
    }

    record Decision(
        Snapshot snapshot,
        TransitionEvent event
    ) {
        Decision {
            Objects.requireNonNull(snapshot, "snapshot");
            Objects.requireNonNull(event, "event");
            if (snapshot.revision() != event.revision()
                    || !snapshot.state().request().requestId()
                        .equals(event.requestId())
                    || phase(snapshot.state()) != event.to()) {
                throw new IllegalArgumentException(
                    "Decision does not reconcile"
                );
            }
        }
    }

    // FUNCTIONAL CORE: solely computes a new decision.
    static Result<Decision> decide(
            Snapshot current,
            Action action,
            Instant occurredAt) {
        Objects.requireNonNull(current, "current");
        Objects.requireNonNull(action, "action");
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (current.revision() == Long.MAX_VALUE) {
            return error(
                ErrorCode.REVISION_EXHAUSTED,
                "Revision limit reached"
            );
        }

        State before = current.state();
        State next;
        ActorId actor = action.actor();

        if (before instanceof Draft draft) {
            if (action instanceof Submit) {
                if (!actor.equals(draft.request().owner())) {
                    return error(
                        ErrorCode.NOT_OWNER,
                        "Only owner may submit"
                    );
                }
                next = new Pending(
                    draft.request(), occurredAt
                );
            } else if (action instanceof Cancel cancel) {
                if (!actor.equals(draft.request().owner())) {
                    return error(
                        ErrorCode.NOT_OWNER,
                        "Only owner may cancel"
                    );
                }
                next = new Cancelled(
                    draft.request(), occurredAt,
                    actor, cancel.reason()
                );
            } else {
                return error(
                    ErrorCode.INVALID_TRANSITION,
                    "Draft accepts Submit or Cancel"
                );
            }
        } else if (before instanceof Pending pending) {
            if (action instanceof Submit) {
                return error(
                    ErrorCode.INVALID_TRANSITION,
                    "Pending cannot be submitted again"
                );
            }
            if (occurredAt.isBefore(pending.submittedAt())) {
                return error(
                    ErrorCode.BACKDATED_ACTION,
                    "Action precedes submission"
                );
            }

            if (action instanceof Approve) {
                if (actor.equals(pending.request().owner())) {
                    return error(
                        ErrorCode.SELF_REVIEW,
                        "Owner cannot approve"
                    );
                }
                next = new Approved(
                    pending.request(),
                    pending.submittedAt(),
                    occurredAt,
                    actor
                );
            } else if (action instanceof Reject reject) {
                if (actor.equals(pending.request().owner())) {
                    return error(
                        ErrorCode.SELF_REVIEW,
                        "Owner cannot reject"
                    );
                }
                next = new Rejected(
                    pending.request(),
                    pending.submittedAt(),
                    occurredAt,
                    actor,
                    reject.reason()
                );
            } else if (action instanceof Cancel cancel) {
                if (!actor.equals(pending.request().owner())) {
                    return error(
                        ErrorCode.NOT_OWNER,
                        "Only owner may cancel"
                    );
                }
                next = new Cancelled(
                    pending.request(),
                    occurredAt,
                    actor,
                    cancel.reason()
                );
            } else {
                return error(
                    ErrorCode.INVALID_TRANSITION,
                    "Unsupported action from Pending"
                );
            }
        } else {
            return error(
                ErrorCode.INVALID_TRANSITION,
                "Terminal state cannot transition"
            );
        }

        long nextRevision = current.revision() + 1;
        Snapshot nextSnapshot = new Snapshot(
            nextRevision, next
        );
        TransitionEvent event = new TransitionEvent(
            before.request().requestId(),
            phase(before),
            phase(next),
            actor,
            occurredAt,
            current.revision(),
            nextRevision
        );
        return new Ok<>(new Decision(nextSnapshot, event));
    }

    // Illustrative IMPERATIVE SHELL: atomically publishes a whole snapshot.
    static final class InMemoryApprovalStore {
        private final AtomicReference<Snapshot> current;

        InMemoryApprovalStore(RequestData request) {
            current = new AtomicReference<>(initial(request));
        }

        Snapshot snapshot() {
            return current.get();
        }

        // Single attempt. If reader holds stale revision: returns conflict.
        // Does not persist audit: this store is only an in-memory demo.
        Result<Decision> tryApply(
                long expectedRevision,
                Action action,
                Instant occurredAt) {
            Snapshot observed = current.get();
            if (observed.revision() != expectedRevision) {
                return error(
                    ErrorCode.STALE_REVISION,
                    "Snapshot revision changed"
                );
            }

            Result<Decision> candidate =
                decide(observed, action, occurredAt);
            if (candidate instanceof Err<?>) {
                return candidate;
            }

            if (candidate instanceof Ok<?> ok) {
                Decision decision = (Decision) ok.value();
                boolean committed = current.compareAndSet(
                    observed, decision.snapshot()
                );
                return committed
                    ? new Ok<>(decision)
                    : error(
                        ErrorCode.STALE_REVISION,
                        "Concurrent update won"
                    );
            }
            throw new IllegalStateException("Unknown Result");
        }
    }

    public static void main(String[] args) {
        ActorId alice = new ActorId("alice");
        ActorId bob = new ActorId("bob");
        RequestData request = new RequestData(
            "REQ-001", alice, "Mua sách kỹ thuật",
            BigInteger.valueOf(250_000), "VND"
        );
        Instant t0 = Instant.parse("2026-12-07T09:00:00Z");
        Instant t1 = Instant.parse("2026-12-07T10:00:00Z");

        Snapshot draft = initial(request);
        Result<Decision> submitted = decide(
            draft, new Submit(alice), t0
        );
        System.out.println(submitted);

        if (submitted instanceof Ok<?> ok) {
            Snapshot pending =
                ((Decision) ok.value()).snapshot();
            System.out.println(phase(draft.state())); // DRAFT
            System.out.println(phase(pending.state())); // PENDING

            System.out.println(decide(
                pending, new Approve(alice), t1
            )); // Err(SELF_REVIEW)

            System.out.println(decide(
                pending, new Approve(bob), t1
            )); // Ok(Approved, revision 2)
        }

        InMemoryApprovalStore store =
            new InMemoryApprovalStore(request);
        Snapshot old = store.snapshot();
        System.out.println(store.tryApply(
            0, new Submit(alice), t0
        )); // Ok, current revision 1.
        System.out.println(store.tryApply(
            old.revision(), new Cancel(alice, "Đổi ý"), t1
        )); // Err(STALE_REVISION)
    }
}
~~~

### 16.1. Why does the code use `instanceof` instead of pattern `switch`?

Java 17 supports pattern matching for `instanceof` as a finalized feature. Pattern matching for `switch` over sealed types in Java 17 is a **preview feature**, so the example avoids requiring `--enable-preview`.

`phase(State)` and `decide(...)` also include fallback checks in case an unhandled variant appears. When extending `State` or `Action`, you must **revisit the transition table, update the code, and test**; do not assume `if` chains get compiler exhaustiveness checking automatically.

### 16.2. Why share `RequestData`?

`Draft`, `Pending`, `Approved`, `Rejected`, and `Cancelled` all hold the same `RequestData` value composed of immutable components. When transitioning states, there is no `setSubmitted(true)` or field-by-field copying. The underlying data reference can be **shared** without fearing that one state will mutate data seen by another.

### 16.3. `Instant` makes transitions reproducible

`decide` does not call `Instant.now()`. Given the same `Snapshot`, `Action`, and chosen `Instant`, `decide` returns the same `Result` by **value equality**; this enables unit tests, replay, property testing, and deterministic error reasoning.

### 16.4. Why does `Decision` carry the event too?

The core produces both **the new state value** and **the intended event value** together. `Decision`'s constructor verifies that revision, request ID, and target phase match. However, a `Decision` is not yet persisted history: guaranteeing **transactional commit + outbox** must be verified against the real shell and database.

### 16.5. Example of restricting constructor visibility

In the program above, records are package-private so tests in the same package can construct fixtures. That also allows other code in the same package to construct `Approved` directly if constructors remain accessible. In production, you can **hide variants inside the domain class** and expose only factories/transitions:

~~~text
Public API:
  RequestData.validated(...)
  Snapshot.initial(...)
  decide(snapshot,action,at)
  Snapshot.phase() / read-only projections

Private implementation:
  Draft, Pending, Approved, Rejected, Cancelled
~~~

`sealed` limits subtypes, **but does not stop callers from invoking open constructors**. Protecting persisted state validity also requires boundary validation/mapping and restricting write paths outside the API.

### 16.6. An intentionally isolated boundary: authorization

The example forbids owner self-approval (`SELF_REVIEW`), yet `actor != owner` is **not sufficient** to prove the actor is authorized as a reviewer, belongs to the same tenant, or meets spending limits. That must be verified at a **trusted boundary** and passed into the core as a pre-validated authorization token/value, or checked inside the transaction against enterprise policy. Never treat the mere presence of `ActorId` as proof of authentication.

## 17. Analyzing Each Transition Path in the Case Study

### 17.1. `Draft -> Pending`

~~~text
Input:
  Snapshot(0, Draft(request))
  Submit(owner)
  occurredAt = 2026-12-07T09:00Z

Output:
  Ok(
    Snapshot(1, Pending(request, 09:00Z)),
    Event(DRAFT -> PENDING, actor=owner, 0 -> 1)
  )
~~~

`request` is a **shared value** across both revisions; there is no `draft.submitted=true`. If someone other than the owner attempts `Submit`, `Err(NOT_OWNER)` is returned and no new version is produced.

### 17.2. `Pending -> Approved`

~~~text
Input:
  Snapshot(1, Pending(request, submittedAt=09:00Z))
  Approve(reviewer)
  occurredAt = 10:00Z

Conditions:
  reviewer != owner
  occurredAt >= submittedAt

Output:
  Ok(Snapshot(2, Approved(...)), Event(PENDING -> APPROVED))
~~~

If the reviewer is the owner, `SELF_REVIEW` is returned. If the timestamp is `08:00Z`, `BACKDATED_ACTION` is returned. It **never** transitions to `Approved` with a bolted-on `hasError` flag.

### 17.3. `Pending -> Rejected`

`Reject(reviewer,reason)` requires a reason and reviewer; `Rejected` retains **reviewer, timestamp, and reason** within its own variant. This lets the UI or audit log read the reason without checking a nullable `rejectionReason` across every state.

### 17.4. `Draft/Pending -> Cancelled`

Under the illustrative policy, only the **request owner** may cancel. `Cancelled` stores timestamp, canceller, and reason; the event records the **source phase** as `DRAFT` or `PENDING`, avoiding any `wasSubmitted` flag on `Cancelled` just to guess history.

If the product later needs `submittedAt` after cancellation, either **add a dedicated field** or query the authoritative event log, rather than reconstructing it from an unchecked flag.

### 17.5. Terminal states

`Approved`, `Rejected`, and `Cancelled` accept no further actions in **this lesson's table**. From those states, `decide` returns `Err(INVALID_TRANSITION)`. If the business later requires "reopening a rejected request", add **a named action, a transition edge, and tests**; do not merely set `rejected=false`.

## 18. JUnit Jupiter: Testing State Semantics, Not Just Display Strings

For state machines, the most important test units are **valid transitions** and **invalid transitions**. Asserting that `toString()` contains `"Approved"` is not enough: we must verify the old snapshot, new revision, event, and errors.

Place the following test class in the **same package** as `TypedApprovalDemo`, using **JUnit Jupiter 5**. Note that this material provides test code for illustration; compilation and JUnit execution have not been run during authoring.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.time.Instant;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import org.junit.jupiter.api.Test;

class TypedApprovalDemoTest {
    private static final Instant T0 =
        Instant.parse("2026-12-07T09:00:00Z");
    private static final Instant T1 =
        Instant.parse("2026-12-07T10:00:00Z");

    private static TypedApprovalDemo.ActorId alice() {
        return new TypedApprovalDemo.ActorId("alice");
    }

    private static TypedApprovalDemo.ActorId bob() {
        return new TypedApprovalDemo.ActorId("bob");
    }

    private static TypedApprovalDemo.RequestData data() {
        return new TypedApprovalDemo.RequestData(
            "REQ-01", alice(), "Thiết bị học tập",
            BigInteger.valueOf(500_000), "VND"
        );
    }

    private static TypedApprovalDemo.Snapshot draft() {
        return TypedApprovalDemo.initial(data());
    }

    private static TypedApprovalDemo.Decision success(
            TypedApprovalDemo.Result<
                TypedApprovalDemo.Decision> result) {
        if (result instanceof TypedApprovalDemo.Ok<?> ok) {
            return (TypedApprovalDemo.Decision) ok.value();
        }
        fail("Expected Ok, got " + result);
        throw new AssertionError("unreachable");
    }

    private static TypedApprovalDemo.ErrorCode failureCode(
            TypedApprovalDemo.Result<?> result) {
        if (result instanceof TypedApprovalDemo.Err<?> err) {
            return err.error().code();
        }
        fail("Expected Err, got " + result);
        throw new AssertionError("unreachable");
    }

    private static TypedApprovalDemo.Snapshot pending() {
        return success(TypedApprovalDemo.decide(
            draft(), new TypedApprovalDemo.Submit(alice()), T0
        )).snapshot();
    }

    @Test
    void submitProducesPendingAndEventWithoutMutatingDraft() {
        var old = draft();
        var decision = success(TypedApprovalDemo.decide(
            old, new TypedApprovalDemo.Submit(alice()), T0
        ));

        assertEquals(TypedApprovalDemo.Phase.DRAFT,
            TypedApprovalDemo.phase(old.state()));
        assertEquals(TypedApprovalDemo.Phase.PENDING,
            TypedApprovalDemo.phase(decision.snapshot().state()));
        assertEquals(0, old.revision());
        assertEquals(1, decision.snapshot().revision());
        assertEquals(TypedApprovalDemo.Phase.DRAFT,
            decision.event().from());
        assertEquals(TypedApprovalDemo.Phase.PENDING,
            decision.event().to());
        assertEquals(T0, decision.event().occurredAt());
        assertEquals("REQ-01", decision.event().requestId());
    }

    @Test
    void draftCannotBeApprovedDirectly() {
        var result = TypedApprovalDemo.decide(
            draft(), new TypedApprovalDemo.Approve(bob()), T1
        );

        assertEquals(TypedApprovalDemo.ErrorCode.INVALID_TRANSITION,
            failureCode(result));
    }

    @Test
    void draftCanBeCancelledOnlyByOwner() {
        var old = draft();
        var success = success(TypedApprovalDemo.decide(
            old, new TypedApprovalDemo.Cancel(alice(), "Đổi ý"), T0
        ));

        assertEquals(TypedApprovalDemo.Phase.CANCELLED,
            TypedApprovalDemo.phase(success.snapshot().state()));
        assertEquals(TypedApprovalDemo.Phase.DRAFT,
            success.event().from());
        assertEquals(TypedApprovalDemo.Phase.CANCELLED,
            success.event().to());
        assertEquals(1, success.snapshot().revision());

        assertEquals(TypedApprovalDemo.ErrorCode.NOT_OWNER,
            failureCode(TypedApprovalDemo.decide(
                old, new TypedApprovalDemo.Cancel(bob(), "Đổi ý"), T0
            )));
    }

    @Test
    void submitByNonOwnerIsRejected() {
        assertEquals(TypedApprovalDemo.ErrorCode.NOT_OWNER,
            failureCode(TypedApprovalDemo.decide(
                draft(), new TypedApprovalDemo.Submit(bob()), T0
            )));
    }

    @Test
    void pendingCanBeApprovedByDifferentActor() {
        var old = pending();
        var decision = success(TypedApprovalDemo.decide(
            old, new TypedApprovalDemo.Approve(bob()), T1
        ));

        assertEquals(TypedApprovalDemo.Phase.PENDING,
            TypedApprovalDemo.phase(old.state()));
        assertEquals(TypedApprovalDemo.Phase.APPROVED,
            TypedApprovalDemo.phase(decision.snapshot().state()));
        assertEquals(2, decision.snapshot().revision());
        assertEquals(TypedApprovalDemo.Phase.PENDING,
            decision.event().from());
        assertEquals(bob(), decision.event().actor());
    }

    @Test
    void pendingCanBeRejectedWithReason() {
        var decision = success(TypedApprovalDemo.decide(
            pending(), new TypedApprovalDemo.Reject(
                bob(), "Thiếu chữ ký"
            ), T1
        ));

        assertEquals(TypedApprovalDemo.Phase.REJECTED,
            TypedApprovalDemo.phase(decision.snapshot().state()));
        var state =
            (TypedApprovalDemo.Rejected) decision.snapshot().state();
        assertEquals("Thiếu chữ ký", state.reason());
        assertEquals(bob(), state.reviewedBy());
    }

    @Test
    void pendingCanBeCancelledByOwner() {
        var decision = success(TypedApprovalDemo.decide(
            pending(), new TypedApprovalDemo.Cancel(
                alice(), "Không còn nhu cầu"
            ), T1
        ));

        assertEquals(TypedApprovalDemo.Phase.CANCELLED,
            TypedApprovalDemo.phase(decision.snapshot().state()));
        assertEquals(TypedApprovalDemo.Phase.PENDING,
            decision.event().from());
    }

    @Test
    void ownerCannotReviewOwnPendingRequest() {
        for (var action : List.of(
                new TypedApprovalDemo.Approve(alice()),
                new TypedApprovalDemo.Reject(
                    alice(), "Không hợp lệ")
            )) {
            assertEquals(TypedApprovalDemo.ErrorCode.SELF_REVIEW,
                failureCode(TypedApprovalDemo.decide(
                    pending(), action, T1
                )));
        }
    }

    @Test
    void pendingCannotBeSubmittedAgain() {
        assertEquals(TypedApprovalDemo.ErrorCode.INVALID_TRANSITION,
            failureCode(TypedApprovalDemo.decide(
                pending(), new TypedApprovalDemo.Submit(alice()), T1
            )));
    }

    @Test
    void actionBeforeSubmissionIsRejected() {
        var tooEarly = Instant.parse("2026-12-07T08:00:00Z");
        assertEquals(TypedApprovalDemo.ErrorCode.BACKDATED_ACTION,
            failureCode(TypedApprovalDemo.decide(
                pending(), new TypedApprovalDemo.Approve(bob()),
                tooEarly
            )));
    }

    @Test
    void terminalStatesRejectFurtherTransitions() {
        var base = pending();
        var approved = success(TypedApprovalDemo.decide(
            base, new TypedApprovalDemo.Approve(bob()), T1
        )).snapshot();
        var rejected = success(TypedApprovalDemo.decide(
            base, new TypedApprovalDemo.Reject(
                bob(), "Thiếu hồ sơ"
            ), T1
        )).snapshot();
        var cancelled = success(TypedApprovalDemo.decide(
            base, new TypedApprovalDemo.Cancel(
                alice(), "Đổi ý"
            ), T1
        )).snapshot();

        for (var state : List.of(
                approved, rejected, cancelled)) {
            assertEquals(TypedApprovalDemo.ErrorCode.INVALID_TRANSITION,
                failureCode(TypedApprovalDemo.decide(
                    state, new TypedApprovalDemo.Approve(bob()), T1
                )));
        }
    }

    @Test
    void twoPureCallsHaveEqualValues() {
        var old = pending();
        var action = new TypedApprovalDemo.Approve(bob());

        var first = TypedApprovalDemo.decide(old, action, T1);
        var second = TypedApprovalDemo.decide(old, action, T1);

        assertEquals(first, second);
        assertEquals(1, old.revision());
        assertEquals(TypedApprovalDemo.Phase.PENDING,
            TypedApprovalDemo.phase(old.state()));
    }

    @Test
    void rejectedConstructionMustCarryValidReason() {
        assertThrows(IllegalArgumentException.class,
            () -> new TypedApprovalDemo.Reject(bob(), " "));
        assertThrows(IllegalArgumentException.class,
            () -> new TypedApprovalDemo.Cancel(alice(), " "));
    }

    @Test
    void directStateConstructionStillChecksInvariants() {
        assertThrows(IllegalArgumentException.class,
            () -> new TypedApprovalDemo.Approved(
                data(), T0, T1, alice()
            ));
        assertThrows(IllegalArgumentException.class,
            () -> new TypedApprovalDemo.Rejected(
                data(), T0,
                Instant.parse("2026-12-07T08:00:00Z"),
                bob(), "Không duyệt"
            ));
    }

    @Test
    void revisionOverflowDoesNotWrap() {
        var old = new TypedApprovalDemo.Snapshot(
            Long.MAX_VALUE, draft().state()
        );

        assertEquals(TypedApprovalDemo.ErrorCode.REVISION_EXHAUSTED,
            failureCode(TypedApprovalDemo.decide(
                old, new TypedApprovalDemo.Submit(alice()), T0
            )));
    }

    @Test
    void failureSkipsDownstreamMappers() {
        var count = new AtomicInteger();
        TypedApprovalDemo.Result<Integer> bad =
            new TypedApprovalDemo.Err<>(
                new TypedApprovalDemo.DomainError(
                    TypedApprovalDemo.ErrorCode.INVALID_TRANSITION,
                    "Invalid transition"
                )
            );

        var mapped = bad.map(x -> {
            count.incrementAndGet();
            return x + 1;
        });
        var bound = bad.flatMap(x -> {
            count.incrementAndGet();
            return new TypedApprovalDemo.Ok<>(x + 1);
        });

        assertEquals(0, count.get());
        assertEquals(bad, mapped);
        assertEquals(bad, bound);
    }

    @Test
    void resultMapAndFlatMapObeyIdentityAndAssociativity() {
        Function<Integer, TypedApprovalDemo.Result<Integer>> add =
            x -> new TypedApprovalDemo.Ok<>(x + 2);
        Function<Integer, TypedApprovalDemo.Result<String>> label =
            x -> new TypedApprovalDemo.Ok<>("value=" + x);

        TypedApprovalDemo.Result<Integer> good =
            new TypedApprovalDemo.Ok<>(3);
        TypedApprovalDemo.Result<Integer> bad =
            new TypedApprovalDemo.Err<>(
                new TypedApprovalDemo.DomainError(
                    TypedApprovalDemo.ErrorCode.NOT_OWNER, "Not owner"
                )
            );

        for (var item : List.of(good, bad)) {
            assertEquals(item,
                item.map(Function.identity()));
            assertEquals(item,
                item.flatMap(x -> new TypedApprovalDemo.Ok<>(x)));
            assertEquals(
                item.flatMap(add).flatMap(label),
                item.flatMap(x -> add.apply(x).flatMap(label))
            );
        }
    }

    @Test
    void storeRejectsStaleRevisionWithoutOverwritingState() {
        var store = new TypedApprovalDemo.InMemoryApprovalStore(data());
        var old = store.snapshot();
        success(store.tryApply(
            old.revision(), new TypedApprovalDemo.Submit(alice()), T0
        ));

        var rejected = store.tryApply(
            old.revision(),
            new TypedApprovalDemo.Cancel(alice(), "Đổi ý"), T1
        );

        assertEquals(TypedApprovalDemo.ErrorCode.STALE_REVISION,
            failureCode(rejected));
        assertEquals(TypedApprovalDemo.Phase.PENDING,
            TypedApprovalDemo.phase(store.snapshot().state()));
        assertEquals(TypedApprovalDemo.Phase.DRAFT,
            TypedApprovalDemo.phase(old.state()));
    }

    @Test
    void competingReviewersCannotBothCommit() throws Exception {
        var store = new TypedApprovalDemo.InMemoryApprovalStore(data());
        success(store.tryApply(
            0, new TypedApprovalDemo.Submit(alice()), T0
        ));
        long expectedRevision = store.snapshot().revision();

        var ready = new CountDownLatch(2);
        var start = new CountDownLatch(1);
        var pool = Executors.newFixedThreadPool(2);

        try {
            Future<TypedApprovalDemo.Result<TypedApprovalDemo.Decision>>
                approve = pool.submit(() -> {
                    ready.countDown();
                    start.await();
                    return store.tryApply(
                        expectedRevision,
                        new TypedApprovalDemo.Approve(bob()), T1
                    );
                });

            Future<TypedApprovalDemo.Result<TypedApprovalDemo.Decision>>
                reject = pool.submit(() -> {
                    ready.countDown();
                    start.await();
                    return store.tryApply(
                        expectedRevision,
                        new TypedApprovalDemo.Reject(
                            new TypedApprovalDemo.ActorId("charlie"),
                            "Thiếu hồ sơ"
                        ), T1
                    );
                });

            assertTrue(ready.await(30, TimeUnit.SECONDS));
            start.countDown();
            var first = approve.get(30, TimeUnit.SECONDS);
            var second = reject.get(30, TimeUnit.SECONDS);

            int successes = 0;
            for (var result : List.of(first, second)) {
                if (result instanceof TypedApprovalDemo.Ok<?>) {
                    successes++;
                } else {
                    assertEquals(
                        TypedApprovalDemo.ErrorCode.STALE_REVISION,
                        failureCode(result)
                    );
                }
            }

            assertEquals(1, successes);
            assertEquals(2, store.snapshot().revision());
            assertTrue(
                TypedApprovalDemo.phase(store.snapshot().state())
                    == TypedApprovalDemo.Phase.APPROVED
                || TypedApprovalDemo.phase(store.snapshot().state())
                    == TypedApprovalDemo.Phase.REJECTED
            );
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

### 18.1. Why check both the event and the snapshot?

An implementation might update state to `Approved` properly, yet write `from=DRAFT` or `revision=9` in the event. If the shell uses events for auditing or notifications, auxiliary data becomes inconsistent even though the UI sees the right state.

### 18.2. Why must the old snapshot remain readable?

If an update mutates a `Pending` object in place, tests will observe `old` turning into `Approved` after commit. That violates the **immutable snapshot** model. Here, `Snapshot` is a record and all states and `RequestData` are value objects, so transitions only produce **new values**.

### 18.3. Limitations of concurrency tests

A latch creates contention between two workers on the same expected revision, yet a single passing test run **does not prove correctness under every interleaving**. Commit correctness relies on `AtomicReference.compareAndSet` semantics. With a real database, you must verify optimistic locking/transactions and any side effects emitted alongside the commit.

### 18.4. Tests do not replace authorization checks

`ownerCannotReviewOwnPendingRequest` only proves the **no self-review** rule; it does not prove `bob` holds organizational or legal authority to approve. Production APIs need shell authorization tests or an `AuthorizedReviewer` value constructed at a trusted boundary alongside permission freshness rules.

## 19. Transition-Table-Based Testing

Beyond individual tests, you can build a **coverage matrix**:

| State | Submit | Approve | Reject | Cancel |
| --- | --- | --- | --- | --- |
| Draft | Valid for owner | INVALID | INVALID | Valid for owner |
| Pending | INVALID | Valid for reviewer | Valid for reviewer | Valid for owner |
| Approved | INVALID | INVALID | INVALID | INVALID |
| Rejected | INVALID | INVALID | INVALID | INVALID |
| Cancelled | INVALID | INVALID | INVALID | INVALID |

There are 5 states and 4 action kinds, yielding **20 state/action pairs** at the category level. At a minimum, test every valid or invalid pair, then add **internal constraint** cases for actor, timestamp, reason, and revision.

### 19.1. Properties matter more than a few examples

For all valid domain inputs within resource limits:

~~~text
If decide(s,a,t) = Ok(d):
  d.snapshot.revision = s.revision + 1
  d.event.previousRevision = s.revision
  d.event.revision = d.snapshot.revision
  d.event.from = phase(s.state)
  d.event.to = phase(d.snapshot.state)
  d.event.requestId = s.state.request.requestId
  d.snapshot.state.request = s.state.request
  s retains its original value

If decide(s,a,t) = Err(error):
  No new Decision is returned for the caller to commit.
  s retains its original value.
~~~

Note: with an API returning only `Result<Decision>`, the absence of a Decision **does not itself prove external code did not write to a DB**. Proper invocation of `decide` and commit handling belong to the shell.

### 19.2. Generating actions under valid preconditions

A generator can produce:

- `Draft` with `Submit(owner)`, `Cancel(owner,nonBlankReason)`.
- `Pending` with `Approve(other)`, `Reject(other,reason)`, and `Cancel(owner,reason)`.
- Terminal states with all structurally valid actions.
- Timestamps equal to, before, and after `submittedAt`.
- Revision `0`, typical mid-range numbers, and `Long.MAX_VALUE`.

When a property fails, a shrinking framework can reduce it to `Draft -> Pending -> Approve(owner)` to expose a **self-review** bug, or `Draft -> Pending -> Approve(reviewer)` with a pre-submission timestamp to reveal a **time-ordering** bug.

### 19.3. Do not derive expected values from the implementation itself

If expected values are computed by `phase(decide(...))` and compared back against `phase(decide(...))`, the test checks nothing. Maintain an **independent reference transition table**, hand-calculated cases, and separate event/snapshot invariants to catch bugs in the implementation.

## 20. Typestate: Blocking Certain Actions at Compile Time

The `decide(Snapshot,Action)` model checks state at **runtime**. Even if a caller holds `Approved`, the compiler permits `decide(approved,new Approve(...))`, which then returns `Err(INVALID_TRANSITION)`.

Another approach is **typestate**: state becomes a **type parameter** so certain operations are available only on the matching type.

### 20.1. Minimal typestate example

~~~java
import java.util.Objects;

sealed interface PhaseTag permits DraftTag, SentTag {}
record DraftTag() implements PhaseTag {}
record SentTag() implements PhaseTag {}

record TypedDocument<S extends PhaseTag>(
    String id, S phase
) {
    TypedDocument {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(phase, "phase");
        if (id.isBlank()) {
            throw new IllegalArgumentException("Blank id");
        }
    }
}

final class DocumentActions {
    private DocumentActions() {}

    static TypedDocument<SentTag> submit(
            TypedDocument<DraftTag> draft) {
        return new TypedDocument<>(
            draft.id(), new SentTag()
        );
    }
}
~~~

Then:

~~~java
TypedDocument<DraftTag> draft =
    new TypedDocument<>("DOC-1", new DraftTag());
TypedDocument<SentTag> sent = DocumentActions.submit(draft);

// DOES NOT COMPILE:
// DocumentActions.submit(sent);
~~~

`submit` only accepts `TypedDocument<DraftTag>`. The compiler prevents passing `TypedDocument<SentTag>`. This is a useful **static type guarantee** when the caller statically knows the current phase.

### 20.2. Typestate does not prove history on its own

The snippet still allows constructing:

~~~java
TypedDocument<SentTag> forged =
    new TypedDocument<>("DOC-1", new SentTag());
~~~

It is **type-valid** yet never passed through `submit`. To enforce this tightly, you must **hide constructors/factories** or control instantiation strictly. Runtime reflection, deserialization, or database records can also cross boundaries; generics cannot act as a security verification mechanism.

### 20.3. Type erasure and mixed-state collections

If you need to store:

~~~text
TypedDocument<DraftTag>
TypedDocument<SentTag>
TypedDocument<ApprovedTag>
~~~

in the same collection, Java generics undergo **type erasure**, and callers typically have to treat them as a wider supertype and narrow dynamically. Here a **sealed ADT/runtime state machine** is often simpler than pure typestate.

### 20.4. Where should typestate be chosen?

Typestate is worth considering when:

- The sequence of operations is **short and strictly ordered**.
- The API is a library whose callers statically know the phase via types, such as `Builder<Incomplete>` and `Builder<Complete>`.
- You want the compiler to block `send()` before `build()`/`validate()`.
- You can hide constructors and control object creation.

A runtime state machine fits better when state comes from **databases, events, HTTP, or message queues**, must branch across dynamic options, or checks runtime authorization. You can **combine both approaches**: validated state ADTs in the domain core and typestate in key internal builder/protocol APIs.

## 21. State Does Not Always Sit on a Single Axis

Consider an e-commerce order:

~~~text
PaymentState:
  NotCharged | Authorized | Captured | Refunded

FulfillmentState:
  NotPacked | Packed | Shipped | Delivered
~~~

Both processes can advance somewhat independently. Merging every case into:

~~~text
CapturedAndPacked
CapturedAndShipped
AuthorizedAndPacked
RefundedAndDelivered
...
~~~

causes variants to explode. A clearer choice is a **product of two sum types**:

~~~java
record OrderProgress(
    PaymentState payment,
    FulfillmentState fulfillment
) {}
~~~

Each axis is expressed with its own `sealed`/`enum`, while **cross-axis rules** live in policies:

~~~text
Do not Ship until payment meets policy requirements.
Do not Capture the same payment intent twice.
Do not Refund money that has not been Captured.
~~~

If specific combinations must be ruled out structurally, a higher-level aggregate/state can be designed. Still, avoid creating a hundred-class hierarchy just to follow "never use booleans".

### 21.1. Orthogonal state dimensions

For instance, a user has an **account lifecycle state** and **notification preferences**. Account state can be a sum type; notification channels are a `Set<Channel>`. Good modeling reflects **whether dimensions are mutually exclusive**, not syntactic preference.

### 21.2. When derived states should not be stored

Fields like:

~~~text
isApproved = state instanceof Approved
canCancel = state instanceof Draft || state instanceof Pending
~~~

can usually be **computed from state and policy**. Storing them alongside `state` requires synchronization so they never become stale. In FP, a pure `canCancel(state,actor)` function is easier to test than a `canCancel` flag maintained across multiple handlers.

### 21.3. When derived data needs to be persisted

Reporting queries may need a **projection/cache** for fast reads. Then a field like `isApproved` is a **versioned derived read model**, not a second source of truth inside the aggregate. You need a rebuild/invalidation strategy if it drifts from domain events/state.

## 22. Reading State from Databases and JSON: Limits of JVM Types

A properly constructed enum or sealed record inside the JVM **does not make external data valid**. A database record may contain:

~~~json
{
  "status": "APPROVED",
  "approvedBy": null,
  "submittedAt": "2026-12-07T10:00:00Z",
  "approvedAt": "2026-12-07T09:00:00Z"
}
~~~

This violates at least two invariants: missing reviewer, and `approvedAt` before `submittedAt`. Deserializing straight into a DTO with nullable fields and passing it into the domain **without validation** undermines much of the value of sum types.

### 22.1. Typed decoding boundary

~~~text
JSON / DB Row / Event Payload
            |
            v
   parse fields, check schema version
            |
            v
   validate required fields/invariants
            |
       +----+----+
       |         |
       v         v
   Failure     Valid State
                 |
                 v
       Core transition/query
~~~

A parser/mapper can return `Result<State,DecodeError>` to distinguish:

- Missing required field.
- Unsupported status.
- Unparseable or misordered timestamps.
- Invalid or missing `approvedBy` when `APPROVED`.
- Invalid amount currency/bounds.
- Incompatible schema version.

### 22.2. `switch` on enum/string remains useful

In Java 17, regular `switch` over strings/enums is standard syntax:

~~~java
static String normalizedStatus(String rawStatus) {
    if (rawStatus == null) {
        throw new IllegalArgumentException("Missing status");
    }
    return switch (rawStatus) {
        case "DRAFT" -> "DRAFT";
        case "PENDING" -> "PENDING";
        case "APPROVED" -> "APPROVED";
        case "REJECTED" -> "REJECTED";
        case "CANCELLED" -> "CANCELLED";
        default -> throw new IllegalArgumentException(
            "Unsupported status: " + rawStatus
        );
    };
}
~~~

This checks only the **tag**, not yet constructing a valid `Approved`. When mapping to a state, phase-specific fields, constructor invariants, authorization, and revision checks are still required.

### 22.3. Structurally valid data does not prove event history

A DB row with `APPROVED`, a valid `approvedBy`, and valid `approvedAt` still **does not prove**:

- The approver held permission at commit time.
- The prior state really was `PENDING`.
- The event was persisted properly.
- No competing commit was overwritten.

That is why **transactions, audit/outbox logs, optimistic locking, and access control** are needed outside the type model. Never treat a `record` as a substitute for verified history.

### 22.4. State and events must share the same source of truth

If updating `state` to `APPROVED` succeeds while recording the audit event fails, the system loses approval evidence. If writing the event first is followed by a state rollback, an unoccurred event exists. A standard pattern is **persisting state and outbox/event in the same transaction**, then publishing externally after commit.

Events delivered twice must be handled downstream via **idempotency keys**, deduplication, or an explicit protocol. The purity of `decide` does not ensure exactly-once delivery.

## 23. API Evolution: Adding a State Means More Than Editing an Enum

Suppose the business adds **`NeedsRevision`**: a reviewer asks the author to revise and resubmit. To extend safely:

1. Add `NeedsRevision(RequestData,reviewer,reason,at)` to the sum type.
2. Update the `permits` list on the sealed interface.
3. Add a `RequestRevision` action with required fields.
4. Add edge `Pending -> NeedsRevision`.
5. Define `NeedsRevision -> Pending` via a `Resubmit` action.
6. Update actor authorization and timestamp policies.
7. Update `phase`, UI mappings, serializers, and database schemas.
8. Add success/failure cases for the new state to the test matrix.
9. Define how legacy data lacking this phase is read.
10. Update event schemas/versions and consumers handling the new event.

A compiler supporting **exhaustive pattern switch** helps spot unhandled branches; with Java 17 `instanceof` chains like in this lesson, careful testing and review are needed so fallbacks do not silently swallow the new state.

### 23.1. Public API compatibility

`sealed` creates a closed variant set: external code cannot arbitrarily add subtypes. This aids consistency, at a trade-off if plugins need to extend states. If external extension is truly required, choose another design or an explicit extension point.

### 23.2. Do not let UI invent domain states independently

The UI can display `"Approved"` or `"Pending"` based on `Phase`. However, the UI **must not invent a new status** simply by changing labels. Business truth must come from committed domain transitions. Display labels are projections that can be translated and modified without altering the core.

### 23.3. Schema version vs. aggregate revision

`revision=8` is the version of **a specific request** in the workflow. `schemaVersion=3` is the version of **the serialization format**. They are independent; a request at revision 100 can still be serialized under schema version 2.

## 24. Trade-offs: Expressiveness, Type Count, and Change Cost

Compared to `boolean`:

| Aspect | Multiple boolean flags | Simple `enum` | Sealed sum of records |
| --- | --- | --- | --- |
| Initial code | Few classes, many conditionals | Lightweight, named phases | More types |
| Mutually exclusive states | Callers must sync flags manually | Single tag | Single variant |
| Phase-specific data | Nullable fields / auxiliary flags | Still often needs nulls | Only on variants that need it |
| Valid transitions | Scattered `if` checks | Separate policy needed | Dedicated transition function |
| Testing | Easy to miss flag combinations | By enum transitions | By state/action matrix |
| Data versioning | Risk of stale flags | Compact | Wraps cleanly in immutable snapshots |
| Adding a new state | Adds flags and complex invariants | Add enum constant + switch cases | Add subtype + consumers |
| Serializers/ORM | Often trivial to map, prone to conflicts | Clear status | Needs variant mapping |
| Team familiarity | Common, yet risky in complex domains | High | Requires ADT/sealed/record fluency |

### 24.1. When an enum is enough

If you only need `ACTIVE`, `DISABLED`, `ARCHIVED` with no per-state fields and few transitions, `enum Status` plus transition validation can be **simple and sufficiently safe**.

### 24.2. When `sealed` is clearer

When `Approved` requires `approvedBy`, `Rejected` requires `reason`, `Pending` requires `submittedAt`, and those fields are **invalid in other states**, sealed variants model that reality directly.

### 24.3. When not to force everything into one hierarchy

An `Order` spans payment, shipment, and communication preferences. If those axes progress independently, using a **product of sums** and relational policies is far clearer than creating an enormous `PaidPackedEmailSubscribedAndShipped` type.

### 24.4. The underlying state-space size remains

Sum types cut down **meaningless representable states**, yet do not magically make complex domains trivial. With rich policies, the number of genuinely valid states can still be large; split bounded contexts, keep state machines small, and check cross-axis rules rather than hiding complexity behind a new boolean.

### 24.5. Performance and allocation

Allocating `new Pending(...)` then `new Approved(...)` creates more objects than mutating fields in place. However, immutable states:

- Reduce aliasing bugs when multiple callers retain snapshots.
- Simplify replay, comparison, and pure functions.
- Make capturing consistent versions for concurrent readers straightforward.

Conversely, in ultra-hot loops running millions of steps, allocation/GC overhead can matter; measure with a profiler/JMH and optimize appropriately. Never claim *sum types are always faster than mutable flags*; their main advantage lies in **semantics, verifiability, and state boundaries**.

## 25. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Using booleans is wrong in FP." | Booleans are great for predicates, wrong when replacing multi-variant states with invariants. |
| "Four flags definitely imply 16 business states." | 16 combinations are representable, but many are invalid. |
| "Using a `record` alone makes invalid states impossible." | A record is immutable, yet can still hold conflicting flags or null fields. |
| "`sealed` guarantees every action is valid." | Sealed restricts subtypes; transition policies must still check the current state. |
| "An `Approved` subtype proves lawful approval." | Constructors can be called directly or bypassed; authorization, provenance, and commits are still needed. |
| "One `enum Status` always suffices for any workflow." | Phase-specific fields can still end up nullable or violate invariants. |
| "Every boolean should become a subtype." | Independent flags and predicates can remain booleans or `Set`s. |
| "No error type needed; just return null on invalid transitions." | Callers lose error reasons and face NPE risks. |
| "Actions and events are the same." | Actions are requests; events are outcomes accepted/committed per protocol. |
| "Creating an event in the core means the audit log is saved." | A core event is just a value; the shell must persist it. |
| "A pure transition function cannot return errors." | It can return an immutable `Result` determined purely by its inputs. |
| "`Instant.now()` inside a constructor doesn't hurt replay." | Clocks introduce hidden inputs, causing identical calls to yield different outputs. |
| "`ActorId` means the actor is authenticated." | An ID value does not prove login, role, or tenant membership. |
| "Not being the owner is enough authority to approve." | Real authorization policies must be enforced at a trusted boundary. |
| "`AtomicReference` solves approval business rules." | CAS stops lost updates on a reference; it does not authorize approvers. |
| "If two candidates are type-valid, both can commit." | Optimistic concurrency must reject stale revisions. |
| "`List.copyOf` makes ORM snapshots atomic." | Structural copies do not replace transactions or locks under concurrent writes. |
| "Adding a sealed subtype requires no consumer updates." | Projections, serializers, UIs, and transition tables may need updating. |
| "Generic typestate proves callers cannot forge states." | Open constructors or deserialization bypasses mean history is still unproven. |
| "Typestate replaces runtime checks on DB states." | External data still needs decoding and validation before entering the domain. |
| "Removing `isApproved` stops us from asking if approved." | `state instanceof Approved` is a valid derived predicate. |
| "We need one enum for every payment/shipment pair." | Independent axes should use products of sums plus cross-axis policies. |
| "Using `Result` guarantees nothing will ever throw." | Constructors, bugs, and runtime/resource failures can still throw. |
| "Valid domain state automatically delivers emails once." | Delivery, retries, and idempotency belong to the shell/outbox. |

### 25.1. How to review a flag-heavy design

Instead of asking "did you remove every boolean?", ask:

> **Which states are mutually exclusive, which variants need distinct data, which transitions are valid, and what verifies authorization and commit conflicts?**

When those answers are clear, you usually arrive at a compact sum/product design without stuffing every responsibility into one giant class.

## 26. Exercises with Solutions

The exercises progress from spotting invalid combinations to designing APIs and testing state machines. For approval scenarios, apply the **illustrative rules of `TypedApprovalDemo`**, rather than assuming a particular organization's policy.

### Exercise 1 — Counting flag combinations

`RequestFlags` has five booleans: `submitted`, `approved`, `rejected`, `cancelled`, `archived`. How many combinations are representable without invariants?

**Solution:** \(2^5=32\) combinations. This number does **not** mean all 32 are valid business states. A flag like `archived` may be orthogonal to the lifecycle, so clarify domain semantics before replacing everything with one sum type.

### Exercise 2 — Spotting contradictory states

~~~java
record Flags(boolean approved, boolean rejected) {}
var x = new Flags(true, true);
~~~

**Question:** Is `x` valid according to the Java type system, and is it valid if the workflow forbids simultaneous approval and rejection?

**Solution:** Valid by **Java type** since the constructor takes two booleans. Invalid by **business rules**. Using a sum type `Approved | Rejected | Pending` prevents having both flags true in a single state.

### Exercise 3 — Boolean blindness

~~~java
notifyUser(user, true, false, true);
~~~

Why is this API hard to review?

**Solution:** It is unclear what the three booleans signify. If they are mutually exclusive choices, use an `enum`/sealed state; if independent options, use an **options record** or named enum set. Not every option needs to become a state type.

### Exercise 4 — Semantically sound booleans

Does `boolean isEmpty(List<?> items)` need to become a sealed sum type?

**Solution:** No. It is a predicate answering a clear yes/no question. Booleans fit well here; this lesson opposes **encoding multi-variant state machines with flags**, not booleans in general.

### Exercise 5 — Product types

Is `record Person(String name, int age)` a sum type or a product type?

**Solution:** A **product type**: every `Person` carries both `name` and `age`. Its constructor should also uphold invariants like a non-empty name and valid age range.

### Exercise 6 — Sum types

What kind of type model is `sealed interface AuthResult permits SignedIn, Denied`?

**Solution:** A two-choice **sum type**. `SignedIn` and `Denied` can be records holding distinct payloads like a session token or denial reason; any `AuthResult` belongs to strictly one variant.

### Exercise 7 — Data scoped to a specific state

Why put `reason` inside `Rejected` instead of `String rejectionReason` on every `Request`?

**Solution:** `Rejected` guarantees the reason is present, while `Draft/Pending/Approved` do not carry meaningless fields. `Rejected`'s constructor guards against `null`/blank. With shared nullable fields, callers must inspect flags and null-check per branch.

### Exercise 8 — Is an `enum` enough?

A job only has tags `NEW`, `RUNNING`, `DONE`, with no per-phase progress or extra fields. What should you start with?

**Solution:** `enum JobStatus` is usually enough. If `RUNNING` later needs `startedAt`, `DONE` needs `result`, and `FAILED` needs `error`, move to a sum type with dedicated payloads instead of accumulating nullable fields.

### Exercise 9 — Two independent state axes

An order tracks both `PaymentState` and `DeliveryState`. Should we create a single enum covering every pair?

**Solution:** Not by default. Use a **product of two sum types** paired with relational policies such as "only ship when payment requirements are met". A combined enum grows multiplicatively with variant counts.

### Exercise 10 — Derived predicates

Write `isApproved(State state)` using the types from the case study.

**Solution:**

~~~java
static boolean isApproved(TypedApprovalDemo.State state) {
    return state instanceof TypedApprovalDemo.Approved;
}
~~~

Do not store an extra `approved` field inside `Snapshot`, as it is already determined by the state variant.

### Exercise 11 — Invalid transition from Draft

What does `decide(initial(request), Approve(bob), at)` return?

**Solution:** `Err(INVALID_TRANSITION)`. `Draft` only accepts `Submit` or `Cancel` under this lesson's business table.

### Exercise 12 — Who may Submit?

The request owner is `alice`. Is `Submit(bob)` on `Draft` valid?

**Solution:** No, it returns `Err(NOT_OWNER)`. This checks **ownership within the snapshot**; the system must still authenticate that `bob` really is the caller invoking the API.

### Exercise 13 — No self-approval

`alice`'s request is `Pending`. What does `Approve(alice)` return?

**Solution:** `Err(SELF_REVIEW)` per the illustrative rule. Keep this rule separate from a stored `isOwner` flag since ownership comes directly from `request.owner`.

### Exercise 14 — Invalid timestamp

`Pending` has `submittedAt=10:00Z`; `Reject(bob,reason)` is called with `occurredAt=09:00Z`. Result?

**Solution:** `Err(BACKDATED_ACTION)`. To keep transitions pure and testable, `Instant` must be passed as a value rather than calling `now()` internally.

### Exercise 15 — Blank reason

Why must `new Reject(bob,"  ")` be rejected in the constructor?

**Solution:** Within the domain, every `Reject` must have a meaningful reason. Use `strip()` and check for blankness; avoid type-valid actions carrying empty semantics. For raw HTTP inputs, adapters should return friendly validation errors instead of letting constructor exceptions leak as HTTP 500s.

### Exercise 16 — Actions vs. events

A client sends `Approve(bob)` to a `Cancelled` request. May an `APPROVED` event be emitted?

**Solution:** No. An action is a **proposal**; `decide` returns `Err(INVALID_TRANSITION)`, leaving no valid `Decision` to commit. Events are only recorded after successful acceptance/commit.

### Exercise 17 — Pure transitions

What property should two calls to `decide(s,action,Instant.parse("2026-12-07T10:00:00Z"))` with identical input values exhibit?

**Solution:** Identical **`Result` value equality via `equals`** without mutating `s`, assuming immutable value types and no hidden dependencies. Reference identity (`==`) between two `Ok` instances is not required.

### Exercise 18 — Why pass timestamps explicitly?

What happens if `decide` calls `Instant.now()` when creating `Approved`?

**Solution:** Re-running with the same state and action can produce different outputs, complicating bug reproduction and property testing. The shell should read the clock and pass an `Instant` into the core.

### Exercise 19 — How much does revision increase?

`Snapshot(4,Pending)` receives a valid `Approve(bob)`. What are the resulting revision and event?

**Solution:** New snapshot revision **5**; the event has `previousRevision=4`, `revision=5`, `from=PENDING`, `to=APPROVED`. The old revision-4 snapshot remains unchanged.

### Exercise 20 — Lost updates

Two reviewers both read revision 5; one approves while the other rejects. Should both candidates commit as current?

**Solution:** No. Optimistic `CAS`/`UPDATE WHERE revision=5` allows at most **one successful commit**; the other gets a conflict and must reload. Both candidates may be type-valid, yet only one state commits.

### Exercise 21 — CAS is not authorization

An unauthorized user knows the current revision. Does a successful CAS prove the decision is lawful?

**Solution:** No. CAS only guards concurrent updates on a version/reference. Authorization, tenant scope, roles, and review policies must be checked at a trusted boundary consistently with the transaction.

### Exercise 22 — Version overflow

`Submit(owner)` is called when `Snapshot.revision=Long.MAX_VALUE`; may the function wrap to a negative revision?

**Solution:** No. The code returns `Err(REVISION_EXHAUSTED)`. Real systems need an epoch/versioning or ID strategy if domains can plausibly reach limits.

### Exercise 23 — What error does typestate prevent?

~~~text
submit : TypedDocument<DraftTag> -> TypedDocument<SentTag>
~~~

Why does `submit(TypedDocument<SentTag>)` fail to compile?

**Solution:** The method requires type parameter `DraftTag`, whereas the caller provides `SentTag`. This is caught **before runtime**, assuming properly typed generic signatures without raw types or unchecked casts.

### Exercise 24 — Typestate and forged constructors

A caller directly invokes `new TypedDocument<>("X",new SentTag())`. Does typestate prove the document passed through `Submit`?

**Solution:** No. You need **hidden constructors** or controlled factories alongside storage validation; generics do not prove action history or commit legitimacy.

### Exercise 25 — Java 17 pattern matching

Can standard Java 17 without preview flags write `switch(state) { case Approved a -> ... }` like Java 21?

**Solution:** Not as standard Java 17 syntax: pattern matching for `switch` is a preview feature in Java 17. Use `instanceof Approved a` or regular `switch` over enums. Never claim an `if instanceof` chain receives compiler exhaustiveness verification.

### Exercise 26 — Databases can hold corrupted state

The DB returns `status=APPROVED`, `approvedBy=null`, and `approvedAt` before `submittedAt`. Is parsing `"APPROVED"` into an enum sufficient?

**Solution:** No. You must decode and validate **phase-specific fields** before constructing `Approved`, alongside schema version and sanity checks. Runtime types do not verify approval authority or commit history.

### Exercise 27 — Snapshots and history

`Cancelled` in this lesson does not store `submittedAt`, even though cancellation can happen from `Pending`. Can history be inferred via a `wasSubmitted` flag?

**Solution:** Historical fields can be added if needed, though extra flags require invariant protection and can drift. `TransitionEvent.from` captures the source phase of **that cancellation**, while full history belongs in an event/audit log or explicitly designed domain fields. Do not infer arbitrary historical facts solely from the final state.

### Exercise 28 — Adding `NeedsRevision`

A reviewer wants to request edits instead of outright rejecting. What must change?

**Solution:** Add a `NeedsRevision` subtype with `reason/reviewer/at`, `RequestRevision` and possibly `Resubmit` actions, transition-table edges, actor permissions, timestamp rules, test matrix entries, serialization, UI, migrations, and event schemas—not just toggling a `needsRevision` flag on `Pending`.

### Exercise 29 — State modeling with an independent flag

An `ACTIVE` account has a `marketingOptIn` setting. Should you create `ActiveMarketing` and `ActiveNoMarketing` subtypes?

**Solution:** Not necessarily. If the toggle is genuinely independent of lifecycle state, use `Account(LifecycleState, boolean marketingOptIn)` or a preferences value object. Bring it into the state machine only if the toggle carries distinct lifecycle invariants, permissions, or history.

### Exercise 30 — Refactoring flags into a typed model

Given the API:

~~~java
record LegacyRequest(
    boolean submitted,
    boolean approved,
    boolean rejected,
    boolean cancelled,
    String reviewer,
    String reason
) {}
~~~

Propose a better model and essential tests.

**Suggested solution:**

1. Use `RequestData` for shared fields.
2. Use `sealed interface State` with `Draft`, `Pending`, `Approved`, `Rejected`, `Cancelled`, each carrying phase-specific fields and constructor invariants.
3. Model `Action` variants for `Submit`, `Approve`, `Reject`, and `Cancel`.
4. Implement pure `decide(Snapshot,Action,Instant) -> Result<Decision>` **without mutating inputs**.
5. Publish state via revision/CAS or optimistic locking.
6. Test the full state/action matrix, self-review, blank reasons, timestamps, stale revisions, event consistency, and old snapshot immutability.
7. Keep I/O, actor authorization, DB/audit writes, emails, and retries inside a transactional shell.

The goal is not merely "adding a sealed interface", but moving from **a set of potentially conflicting flags** to **well-defined values and testable valid transitions**.

## 27. Before-and-After Refactor Review Template

When reviewing a flag-heavy domain refactor, do not merely count **new classes**. Demand **counterexamples and evidence**.

| Criterion | Multi-boolean model | Type + transition model |
| --- | --- | --- |
| `approved && rejected` combination | Possible unless manually guarded | Neither field coexists on one variant |
| Is rejection reason mandatory? | `reason` can be null in any phase | `Rejected` requires field + constructor check |
| Who may approve? | Rules scattered across setters/services | Rules in transition + authorization boundary |
| Can `Pending` be skipped? | Setters can flip `approved` directly | `decide` rejects `Draft -> Approved` |
| Are old snapshots preserved? | Mutable objects risk aliasing changes | Immutable state records produce new versions |
| Two reviewers commit together? | Overwrites cause lost updates | Revision/CAS or optimistic DB transaction |
| Clear audit trail? | May log only final state | Decision yields event; shell commits per policy |
| Adding another state | Adds booleans and flag combinations | Adds variant/edges/consumers + tests |
| Reading from database | May load conflicting flags | Mapper constructs validated state and checks invariants |
| Development cost | Fewer initial types | More types, clearer contracts |

### 27.1. Evaluating a refactoring PR

Three evaluation tiers work well:

- **Needs work:** normal APIs still allow contradictory states, missing error-branch tests, or events inconsistent with snapshots.
- **Meets scope within the modeled domain:** clear state variants, transition policy, invariants, edge tests, and I/O separation; production gaps documented.
- **Ready for production review:** domain logic plus schema migrations, authorization, optimistic locking, outbox, idempotency, monitoring, and appropriate integration tests.

Never use a high score elsewhere to excuse a **blocker in approval authorization, lost updates, or corrupted financial data**. A clean type model that allows unauthorized approvals is not production-ready.

### 27.2. A concise review summary

~~~text
Use case: Request approval workflow

State variants:
  Draft | Pending | Approved | Rejected | Cancelled

Product fields:
  RequestData(requestId, owner, description, amount, currency)

State-specific fields:
  Pending: submittedAt
  Approved: approvedAt, approvedBy
  Rejected: rejectedAt, reviewedBy, reason
  Cancelled: cancelledAt, cancelledBy, reason

Actions:
  Submit | Approve | Reject | Cancel

Pure core:
  decide(snapshot, action, occurredAt) -> Result<Decision>

Effectful boundary:
  authenticate, authorize, read snapshot, commit,
  persist audit/outbox, publish notification

Concurrency:
  optimistic revision or CAS

Evidence:
  transition matrix tests, old snapshot immutable,
  event consistency, invalid constructors,
  stale revision and concurrent review tests

Limitations:
  no multi-stage review, withdrawal/reopen, payment,
  durable transaction, or role-based authorization demo
~~~

A summary like this clarifies **which types act as the source of truth**, where side effects live, and what remains before production use.

## 28. Business State Modeling Checklist

### 28.1. Domain analysis

1. **What are the mutually exclusive business states?**
2. **Which existing flags represent state vs. derived predicates?**
3. **How many flag combinations are theoretically representable?**
4. **Which combinations are nonsensical or violate policy?**
5. **Are any state axes genuinely independent and best kept separate?**
6. **Is data shared across all phases grouped into a value object?**
7. **Is phase-specific data placed exclusively inside the appropriate variant?**
8. **Does each variant validate null/blank/range/time invariants?**
9. **Are there duplicate fields that can be derived from state?**
10. **Is a plain `enum` used when no distinct variant payloads exist?**

### 28.2. Types and state transitions

11. **Does `sealed interface`/record or an equivalent construct constrain variants?**
12. **Can a caller forge `Approved` via an open constructor?**
13. **Is there an explicit state/action transition table?**
14. **Are actions modeled separately with dedicated payloads rather than boolean flags?**
15. **Are illegal transitions like `Draft -> Approved` blocked?**
16. **Do terminal states define clear action-handling behavior?**
17. **Are requested actions kept distinct from accepted/committed events?**
18. **Does `decide` accept snapshot, action, and explicit context?**
19. **Are invalid transitions reported with typed `Result` errors?**
20. **Are expected domain failures separated from bugs and infrastructure failures?**

### 28.3. Purity, immutability, and authorization

21. **Does each transition create a new state rather than mutating old objects?**
22. **Are states and nested structures sufficiently deeply immutable?**
23. **Are live clocks, randomness, and DB calls kept out of the core?**
24. **Are `Instant`, policy, and output-affecting inputs passed as explicit values?**
25. **Do tests verify equal inputs produce value-equal outputs?**
26. **Is the caller authenticated as the claimed actor?**
27. **Are roles, tenants, spending limits, and separation of duties verified at a trusted boundary?**
28. **Is `ActorId` distinguished from proof of actor authorization?**
29. **Are email, logging, auditing, and persistence isolated from pure transitions?**
30. **Do effects execute only after a successful commit?**

### 28.4. Concurrency and persistence

31. **Is there a per-aggregate revision/version?**
32. **Does CAS/optimistic locking prevent lost updates across concurrent reviewers?**
33. **Are stale revisions handled as conflicts rather than silent overwrites?**
34. **Are revision overflow and unsafe version reuse prevented?**
35. **Are state and event/outbox persisted in the same transaction?**
36. **Are idempotency/retries handled for notifications and side effects?**
37. **Do DB/JSON mappers validate phase fields before constructing states?**
38. **Is schema versioning kept separate from aggregate revisions?**
39. **Is there a migration plan when adding new actions or states?**
40. **Are integration tests written for authorization, transactions, concurrency, and decoders?**

A checklist is only useful when tied to **concrete tests, constraints, or counterexamples**. Checking every box without reading the transition table or testing stale revisions proves nothing.

## 29. Summary: Use Types to Express Choices, Functions to Guard Transitions

With multiple boolean flags, a program can express countless contradictory combinations:

~~~text
RequestFlags:
  approved=true
  rejected=true
  cancelled=true
  reviewerId=null

=> Object can be constructed, yet makes no business sense.
~~~

With a **sum type of product types**:

~~~text
                  RequestState
                       |
          +------------+-------------+
          |            |             |
        Draft        Pending       Approved
          |            |             |
       RequestData  submittedAt   approvedBy,
                                 approvedAt

          +------------+
          |            |
        Rejected     Cancelled
          |            |
        reason       reason
        reviewer     cancelledBy
~~~

Every value occupies strictly **one variant**, and branch-specific fields appear only where meaningful. `record` captures immutable values; `sealed` keeps variant sets controlled. Still, **no type replaces transition tables, authorization, validation, and transactions**.

A pragmatic design flow:

~~~text
1. Identify mutually exclusive states.
2. Separate shared data from phase-specific data.
3. Choose an appropriate enum or sealed sum type.
4. Guard invariants inside every value object.
5. Write a transition table + typed actions.
6. Implement pure decide(snapshot, action, context).
7. Return Result<Decision> instead of mutating flags.
8. Let the shell authorize, commit, and publish events.
9. Test valid/invalid edges, snapshots, revisions, and races.
10. When evolving the workflow, update types + policies + tests.
~~~

**Core takeaway of FUNCTIONAL_PROGRAMMING:** state need not be a collection of mutable fields; it can be **an immutable value explicitly shaped by types**. A state transition then becomes **a function from state and action to a new state or typed error**. This design makes invalid states **harder to represent**, keeps logic **focused and testable**, and isolates side effects **where protocols can safeguard them**.

Choose models by **domain semantics**: use booleans for yes/no predicates, `enum` for simple choices, `sealed`/sum types for phases carrying dedicated data, and typestate when invalid calls must be blocked at compile time. Improvements come from **clear contracts, immutable values, and verified transitions**, not from purging every `boolean` keyword from the codebase.
