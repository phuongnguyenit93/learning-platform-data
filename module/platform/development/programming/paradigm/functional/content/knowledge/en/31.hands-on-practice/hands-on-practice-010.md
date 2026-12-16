# Refactoring a Service with Side Effects into a Functional Core and Imperative Shell

## Learning Objectives

A typical business service often has to **read state from a database, check rules, read the current time, update data, write logs, and send notifications**. If everything sits inside one method, reproducing a calculation bug may require a database, clock, network, and numerous mocks. Changing one small rule can also accidentally alter the order of side effects.

In **Functional Programming**, the *functional core – imperative shell* approach does not demand eliminating I/O. Instead, we place **business decisions** inside functions that only take values and return new values; reading, writing, calling external systems, and coordinating retries stay at the **effect boundary**.

This is a **guided hands-on practice** in the **Hands-On Practice** chapter of the `FUNCTIONAL_PROGRAMMING` module. You will transform a "subscription renewal" service that mixes state and side effects into a design testable piece by piece, while connecting concepts you have studied: **pure functions, immutable data, higher-order functions, composition, typed error handling, State/Result, concurrency, and trade-offs when applying functional style**.

After this lesson, you can:

1. Identify sources of side effects and hidden state in an application service.
2. Draw the boundary between **reading current data**, **making a pure decision**, and **persisting results**.
3. Turn clock dependencies, pricing policies, and state snapshots into explicit inputs.
4. Design immutable data representing **accepted / rejected decisions**, instead of performing I/O during computation.
5. Return **update plans and notification events as data**, rather than sending emails inside the core.
6. Write a shell that orchestrates `load → decide → commit` and handles concurrent state changes properly.
7. Understand why **writing to an outbox in the same transaction**, checking versions, and handling duplicate requests via an idempotency key matter.
8. Test the core with plain inputs/outputs, and then test the shell using controlled fake adapters.
9. Refactor incrementally without unintentionally altering contracts, errors, or effect ordering.
10. Evaluate when this architecture is worthwhile and when a simpler solution should be kept.

> **Environment:** Code examples use **Java 17+** with `record`, `sealed interface`, `Optional`, and pattern matching for `instanceof`, which are stable in Java 17. The complete program in section 19 requires no external libraries. JUnit examples use **JUnit Jupiter 5** in a separate test file; this text only describes how to write tests and does not run JUnit itself. The in-memory storage service is solely for learning, **not a production database transaction or email delivery system**.

## 1. Problem Context and Business Contract

Suppose a system tracks subscription accounts with expiration timestamps. Users can submit a request to extend by a number of days and must pay a fee.

A request contains:

```text
requestId  : unique key to prevent duplicate processing
accountId  : account to renew
extraDays  : number of days to extend
```

Subscription state contains:

```text
accountId  : account identifier
expiresAt  : expiration timestamp (Instant)
active     : activation flag
version    : state version to detect concurrent writes
```

The policy specifies `maxDays` and `feePerDayCents`. In this example:

- The account must exist and be active.
- The request must have both IDs non-blank and `1 ≤ extraDays ≤ maxDays`.
- Renewal is rejected if `expiresAt` is **already before** `now`; if exactly equal to `now`, it is still accepted under this lesson's contract.
- The new expiration timestamp equals the current `expiresAt` plus `extraDays × 24 hours` on the `Instant` timeline.
- The fee equals `extraDays × feePerDayCents` in **cents**, without floating-point rounding.
- If date calculation, fee calculation, or version increment overflows type bounds, return domain error `OVERFLOW`.
- The update may only be persisted if the stored version still equals the version used to make the decision.
- A `requestId` may only be applied once; resending the same request receives the **prior receipt**, without extending the subscription a second time.
- Persisting the state change and recording an event in the **outbox** must happen in the same transaction; actual notification delivery happens afterward.

### 1.1. Defining Success

Example at fixed time `2026-12-07T00:00:00Z`:

```text
Account   : acc-1
Old expiry: 2026-12-20T00:00:00Z
Active    : true
Version   : 0

Request   : req-1, acc-1, renew 5 days
Policy    : max 30 days, 1,500 cents / day

New expiry = 2026-12-25T00:00:00Z
Fee        = 5 × 1,500 = 7,500 cents
New version = 1
```

This is the **business oracle** for subsequent tests. Never run an implementation and declare whatever it outputs to be the answer.

### 1.2. What This Example Deliberately Leaves Out

Real payment charging, timezone-based business-day rules, tax laws, account authorization, and HTTP request authentication are not modeled. Those concerns matter in production, yet they must not be "disguised" as part of the pure renewal calculation function.

## 2. Initial Code: One Method Doing Everything

Consider a service sketch typical of many existing systems:

```java
// Pre-refactor code: illustrates an anti-pattern,
// not a standalone Java program.
public RenewalReceipt renew(RenewalRequest req) {
    log.info("Renewal {}", req.requestId());

    SubscriptionEntity entity =
        subscriptionRepository.findByAccountId(req.accountId());

    if (entity == null || !entity.isActive()) {
        throw new BusinessException("Cannot renew");
    }

    if (Instant.now().isAfter(entity.getExpiresAt())) {
        throw new BusinessException("Already expired");
    }

    int maxDays = config.getMaxRenewalDays();
    long dailyFee = priceClient.getDailyFee(req.accountId());

    if (req.extraDays() <= 0 || req.extraDays() > maxDays) {
        throw new BusinessException("Invalid number of days");
    }

    entity.setExpiresAt(
        entity.getExpiresAt().plus(req.extraDays(), ChronoUnit.DAYS)
    );
    entity.setVersion(entity.getVersion() + 1);

    subscriptionRepository.save(entity);

    long fee = req.extraDays() * dailyFee;
    emailClient.sendRenewed(req.accountId(), entity.getExpiresAt());

    return new RenewalReceipt(req.requestId(), fee);
}
```

This example is for **analysis**; do not assume all of these issues happen identically in any single framework.

### 2.1. Why Is This Hard to Test?

To test "renewing 5 days yields the correct new expiry", a test might have to wire up:

- A repository returning the right `SubscriptionEntity`.
- Config providing the maximum number of days.
- A price client returning the daily fee.
- A clock at a non-expired timestamp.
- A save operation.
- An email client that does not send real emails.
- Logger and other dependencies.

A bug in `ChronoUnit.DAYS`, multiplication, or time-boundary comparison can be obscured by I/O setup.

### 2.2. Other Risks

- `Instant.now()` turns time into a hidden dependency.
- `entity.set...` mutates an object that another repository or cache might still reference.
- `getVersion() + 1` can overflow or perform an unconditioned concurrent update.
- `extraDays * dailyFee` can overflow silently with plain multiplication.
- `save` followed by sending email can send duplicates on client retry; an email failure after save leaves a "saved but unnotified" state.
- Two different requests can read the same old version and overwrite each other without optimistic concurrency.
- Resending a request with the same `requestId` can renew **twice**.

**Key takeaway:** refactoring is not just replacing `for` with `map`. We must **isolate decisions and make effect ordering explicit through clear contracts**.

## 3. Step 1 — Map the Service's Effects

Before editing code, classify every action:

| Action | Pure? | Who should own it |
| --- | --- | --- |
| Reading `request.accountId` from a stable value object | Yes, under value contract | Core or boundary |
| Querying subscription from DB | No | Shell |
| Reading mutable policy/config | No if read live | Shell takes snapshot |
| Getting `Instant.now()` | No | Shell |
| Checking `extraDays ≤ maxDays` | Yes | Core |
| Computing new expiry from `expiresAt`, `days` | Yes for valid inputs | Core |
| Computing fee and checking overflow | Yes | Core |
| Creating new state record | Yes in value model | Core |
| Creating "needs notification" event data | Yes | Core |
| Writing DB with version check | No | Shell/adapter |
| Writing outbox inside DB transaction | No | Shell/adapter |
| Actually sending email | No | Dispatcher/adapter |
| Writing logs, metrics, traces | No | Shell/observability |

### 3.1. Reading Data Differs from Deciding on Data

`repo.load(accountId)` is a system-dependent operation. Yet **determining whether a subscription is still valid at a given timestamp** is a value computation:

```java
static boolean isExpired(Instant expiresAt, Instant now) {
    return expiresAt.isBefore(now);
}
```

Passing `now` into the function lets tests exercise **before, equal, and after** without waiting on a real clock.

### 3.2. Do Not Only List "Has I/O"

Also document:

- **Effect inputs:** accountId, idempotency key, expected version.
- **Outputs and errors:** not found, conflict, timeout, duplicate.
- **Ordering:** which effects occur before or after which steps.
- **Atomicity:** which changes must commit together.
- **Repeatability:** whether retries trigger duplicate effects.

These are the details the shell must preserve after refactoring.

## 4. Step 2 — Draw the Functional Core – Imperative Shell Boundary

Establish a crisp boundary:

```mermaid
flowchart TD
    A["HTTP / Job: RenewalRequest"] --> B["Shell: boundary & idempotency checks"]
    B --> C["Shell: load Subscription snapshot / Clock / Policy"]
    C --> D["Core: decide(request, snapshot, now, policy)"]
    D --> E{"Decision"}
    E -->|Rejected| R["Shell: return domain error"]
    E -->|Accepted| P["Plan: next state + receipt + outbox event"]
    P --> T["Shell: atomic commit if version matches"]
    T -->|Conflict| X["Shell: handle conflict"]
    T -->|Committed / Duplicate| S["Shell: return receipt"]
    T --> O["DB outbox"]
    O --> M["Worker: send notification and mark delivered"]
```

Seen in terms of data:

```text
Core:
  (Request, Optional<Subscription>, Instant, Policy)
      -> Decision

Decision:
  Rejected(ErrorCode)
  Accepted(Plan)

Plan:
  expectedVersion
  updatedSubscription
  renewalReceipt
  notificationEvent
```

**The core only produces values.** The core does not call repositories, hold a `Clock` field, send emails, or commit anything itself.

### 4.1. Do Not Turn "Command Data" into a Side Effect

A `NotificationEvent` such as `("renewal:req-1", "acc-1", newExpiry)` is a value describing intent; **creating** it is pure in the value model.

By contrast, calling `emailClient.send(event)` is an I/O effect. This separation enables testing business decisions without sending emails.

### 4.2. The Shell Does Not Have to Be One Giant Method

The shell can still be split into adapters, transaction boundaries, dispatchers, retry coordinators, and logging middleware. "Imperative shell" is the **role of managing effects**, not necessarily a single class.

## 5. Step 3 — Design Immutable Value Types

Using Java 17 `record`:

```java
record RenewalRequest(
    String requestId,
    String accountId,
    int extraDays
) {}

record Subscription(
    String accountId,
    Instant expiresAt,
    boolean active,
    long version
) {}

record Policy(
    int maxDays,
    long feePerDayCents
) {}

record Receipt(
    String requestId,
    String accountId,
    int extraDays,
    Instant newExpiry,
    long feeCents
) {}
```

A `record` stores its components in final fields, provides value-based `equals`/`hashCode`, and exposes clear accessors. However, **records do not automatically deep-freeze nested objects**: if a component is a mutable `List`, defensive copying is required.

This lesson's example uses only `String`, `Instant`, `int`, `long`, and boolean; these values are suitable as snapshots.

### 5.1. Records Differ from ORM Entities

A JPA/Hibernate entity may carry lifecycle state, proxies, lazy loading, and mutable collections. **Do not treat an ORM entity as pure data** if accessors trigger I/O or the object continues to be mutated by a persistence context.

At the shell boundary, map the entity into a `Subscription` snapshot holding the needed values. On commit, the adapter translates the `Plan` into a conditional update statement.

### 5.2. Where Should Invariants Be Enforced?

- Raw HTTP/JSON payloads should be parsed and shape-validated at the boundary.
- Internal records can use compact constructors to reject null, negative versions, or invalid policy settings.
- The core validates business rules such as day bounds, active/expired status, and overflow.
- The adapter enforces persistence invariants and version conditions at commit time.

Not every error needs to originate from one place, but **which layer owns which error kind must be explicit**.

## 6. Step 4 — Model Errors as Values

A Java 17 option:

```java
enum ErrorCode {
    INVALID_REQUEST,
    NOT_FOUND,
    INACTIVE,
    EXPIRED,
    OVERFLOW,
    CONCURRENT_MODIFICATION,
    IDEMPOTENCY_CONFLICT
}

sealed interface Decision permits Accepted, Rejected {}

record Rejected(ErrorCode code) implements Decision {}

record Accepted(Plan plan) implements Decision {}
```

In this example, `Plan` is a record holding the next state, receipt, and planned notification data.

### 6.1. Why Not Return `null`?

`null` fails to distinguish:

- Subscription not found.
- Subscription inactive.
- Request exceeding maximum days.
- Fee uncomputable due to overflow.

`Rejected(ErrorCode.EXPIRED)` is a clear, meaningful output. Tests can check `equals` against expected values, and callers know exactly how to respond.

### 6.2. Exceptions Still Have a Role

Throwing exceptions can be appropriate for **programmer errors**, unexpected contract violations, or infrastructure failures. However, avoid `catch (Exception e) { return REJECTED; }`, which swallows a DB timeout as an "ineligible" business rejection.

In this lesson, **expected** failure branches are modeled via types; adapter failures that cannot be handled within demo scope still belong to the shell.

## 7. Step 5 — Write the Pure Core Signature Before Its Body

Key signature:

```java
static Decision decide(
    RenewalRequest request,
    Optional<Subscription> snapshot,
    Instant now,
    Policy policy
) {
    // Pure domain decision.
}
```

Notice what is **absent**:

```text
Repository
EmailClient
Clock
Logger
HTTP client
@Transactional
mutable global cache
```

Instead of fetching resources itself, the core receives **already-read values**. Thus:

```text
request + snapshot + now + policy
          ↓
        decide
          ↓
Rejected or Accepted(Plan)
```

This is a transformation that tests can exercise purely on in-memory inputs.

### 7.1. Preconditions and Contract

Inputs are structurally valid, non-null records and `Optional`. For requests with blank IDs or invalid days, the core returns `INVALID_REQUEST`.

If `snapshot` is empty, return `NOT_FOUND`. If the snapshot's accountId differs from the request's, that contradicts the lookup contract; here we return `INVALID_REQUEST` under a fail-safe rejection policy rather than accidentally renewing the wrong account.

### 7.2. Time Condition

```java
if (subscription.expiresAt().isBefore(now)) {
    return new Rejected(ErrorCode.EXPIRED);
}
```

Equality with `now` is accepted. Do not change this to `!expiresAt.isAfter(now)` without updating the contract, because that expression would also reject the exact boundary.

### 7.3. Overflow Protection

```java
long fee = Math.multiplyExact(
    policy.feePerDayCents(),
    (long) request.extraDays()
);

long nextVersion = Math.addExact(
    subscription.version(), 1L
);

Instant nextExpiry = subscription.expiresAt().plus(
    request.extraDays(),
    ChronoUnit.DAYS
);
```

If arithmetic or date computation overflows bounds, the core returns `OVERFLOW`. Do not silently accept negative fees caused by `long` overflow. For products using calendar days instead of 24-hour UTC intervals, explicit timezone rules are needed; **`Instant` plus `DAYS` in this demo means fixed 24-hour durations**, not local calendar arithmetic.

## 8. Step 6 — The Core Returns a Change Plan, Not Executed Changes

When accepted, the core builds:

```java
record NotificationEvent(
    String eventId,
    String accountId,
    Instant newExpiry,
    long feeCents
) {}

record Plan(
    long expectedVersion,
    Subscription nextSubscription,
    Receipt receipt,
    NotificationEvent notification
) {}
```

Example decision:

```text
Accepted(
  expectedVersion = 0,
  nextSubscription = Subscription(acc-1, 2026-12-25, true, 1),
  receipt          = Receipt(req-1, acc-1, 5, ..., 7500),
  notification     = NotificationEvent(renewal:req-1, ...)
)
```

`Plan` has no `save()`, `chargeCard()`, or `sendEmail()` methods. It is **data describing the desired state**.

### 8.1. Why Is `expectedVersion` Needed?

The snapshot had `version = 0` at decision time. If another request already committed version 1 beforehand, this plan is **no longer safe to apply**. The adapter must check the condition:

```text
UPDATE subscription
SET expires_at = :newExpiry, version = 1
WHERE account_id = :id AND version = 0
```

If zero rows are updated, treat it as a **conflict** or stale state; do not overwrite with last-write-wins.

### 8.2. Why Include Both Receipt and Event in the Same Plan?

The receipt describes the **outcome of the accepted request**; the event describes the **notification to send** after commit. Both must match the exact snapshot and policy used.

When the core builds them together, tests easily verify consistency:

```text
receipt.newExpiry == nextSubscription.expiresAt
event.newExpiry   == receipt.newExpiry
receipt.feeCents  == event.feeCents
```

## 9. Step 7 — The Shell Fetches Real Data and Calls the Core

Shell responsibilities:

1. Validate boundary inputs.
2. Look up any prior receipt by `requestId` to support retries.
3. Load the subscription snapshot.
4. Read the timestamp from an injected `Clock`.
5. Call `decide`.
6. If rejected, return the error code **without committing**.
7. If accepted, hand `Plan` to the store for a **version-checked commit**.
8. Return `Committed`, `Duplicate`, or `Conflict`.
9. Do not send emails directly inside the call mutating the database.

Dependencies are represented as *ports*:

```java
interface RenewalStore {
    Optional<Subscription> load(String accountId);
    Optional<Receipt> findReceipt(String requestId);
    CommitOutcome commit(Plan plan);
}
```

`Clock` is a dependency of the shell, **not** of the core.

### 9.1. Ports Differ from Mock-Heavy Architecture

An interface is valuable when it **pushes a real effect** outward or defines a clean contract. There is no need to create interfaces for multiplication, date comparison, or every pure helper.

### 9.2. Injection Should Make Dependencies Explicit

```java
RenewalService service =
    new RenewalService(store, clock, policy);
```

From the constructor, readers immediately see that the service needs a store, a clock, and a policy. If policy varies across requests, the shell can **capture a policy snapshot at the start of each request**; this demo fixes policy in the constructor to keep focus on purity.

## 10. Step 8 — Idempotency: Retrying the Same Request Never Applies Twice

When a client misses a response, it may resend the request even though the first attempt already committed. If the service renews on every call, the system could extend twice and double-charge.

Proposed rule:

```text
requestId=req-1 + accountId=acc-1 + days=5
  first time → commit once, return Receipt R
  retry      → do not recommit, return the same Receipt R

requestId=req-1 but different accountId/days
  → IDEMPOTENCY_CONFLICT
```

### 10.1. Check Before Deciding

The shell can call:

```java
Optional<Receipt> prior =
    store.findReceipt(request.requestId());
```

If found and the payload matches, return `prior`. If it does not match, reject reusing the ID.

**Yet checking beforehand is not enough**: two concurrent requests can both see "no receipt yet". Therefore, **commit must also enforce `requestId` uniqueness atomically**.

### 10.2. Keys Need an Explicit Uniqueness Scope

This example uses a globally unique `requestId`. Production systems may use composite keys `(tenantId, requestId)`, retention windows for idempotency records, and canonical payload fingerprints/hashes.

If other fields affecting decisions—such as currency, product, or client-supplied fee policy—exist, idempotency matching must inspect them per contract. Do not compare only `requestId` while ignoring altered payloads.

### 10.3. Difference Between a Retry and a New Request

Two requests with different `requestId`s for the same `accountId` and `extraDays` are **two independent commands** under this model. If business rules forbid back-to-back renewals, a separate rule is needed. **Idempotency** is not by default a guard against semantically duplicate operations.

## 11. Step 9 — Optimistic Concurrency: Never Write Based on a Stale Snapshot

Here is the race scenario:

```text
Time t0: Account A, expiresAt=Dec 20, version=0

Request X: reads version=0
Request Y: reads version=0

X computes nextExpiry=Dec 25, expectedVersion=0
Y computes nextExpiry=Dec 27, expectedVersion=0

X commits: version 0 → 1, succeeds
Y commits: expected 0 but current 1, CONFLICT
```

If the store blindly calls `save(entity)` without a version condition, Y overwrites X's change.

### 11.1. The Core Cannot Lock Data Itself

`decide` knows only the snapshot. It cannot ensure the snapshot stays current until commit; that is the job of the **transaction/adapter**.

### 11.2. Do Not Retry Infinitely Inside the Pure Core

On version conflict, the shell can:

- Return an error asking the client to retry.
- Or reload a fresh snapshot and re-invoke `decide` under a bounded retry policy.

If retrying, recompute using the **fresh snapshot and defined time/policy**, never "force-commit" the stale `Plan`. When real payments or other effects are involved, retry ordering requires even more care.

### 11.3. A Single Version Check Does Not Protect Every System Invariant

If an invariant spans **multiple tables or multiple accounts**, checking one record's version may be insufficient. Proper transactions, unique constraints, check constraints, isolation levels, or data modeling are required.

## 12. Step 10 — Outbox: Commit First, Notify Decoupled Afterward

Common failure pattern:

```text
1. UPDATE subscription succeeds
2. Sending email fails
3. Client retries the entire request
4. Subscription gets renewed a second time
```

One way to avoid this is the **transactional outbox**:

```text
In ONE DB transaction:
  - Update subscription if version matches
  - Insert Receipt keyed by unique requestId
  - Insert NotificationEvent into outbox table

After COMMIT:
  - Worker fetches unsent events
  - Calls Mail API
  - Marks as delivered
```

### 12.1. Know the Exact Guarantees

An outbox allows **business state** and **notification intent** to commit atomically. It **does not automatically provide "exactly-once delivery"**: if the worker sends the email and crashes before marking it delivered, it may resend on restart.

For critical integrations, you need:

- Stable event IDs.
- Consumers/providers supporting idempotency or deduplication where possible.
- Bounded retries with backoff and dead-letter handling.
- Observability over backlog, transport errors, and event status.
- Claim/lock mechanisms so multiple dispatchers do not arbitrarily process the same event.

### 12.2. Why Is Creating the Event in the Core Still Pure?

The core returns:

```java
new NotificationEvent(
    "renewal:" + request.requestId(),
    request.accountId(),
    newExpiry,
    feeCents
)
```

No email is sent when that line executes. Only when the dispatcher calls `mail.send(event)` does the **real effect** occur.

### 12.3. In-Memory Adapter Is Only an Illustration

The complete program at the end uses `synchronized` on an in-memory store to illustrate an atomic commit **within a single process**. It cannot replace database transactions across multiple service instances, nor does it survive restarts.

## 13. Step 11 — Move Time, Config, and Randomness to the Boundary

In the pre-refactor code:

```java
if (Instant.now().isAfter(entity.getExpiresAt())) {
    ...
}
```

Boundary-time tests easily become flaky. After refactoring:

```java
Instant now = clock.instant();                  // Shell
Decision d = decide(req, snapshot, now, policy); // Core
```

In tests:

```java
Instant fixed = Instant.parse("2026-12-07T00:00:00Z");
Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);
```

Core results are determined by the passed `now`, independent of when the test machine runs.

### 13.1. Time Always Needs Defined Units and Semantics

`Instant` represents a point on the UTC timeline. Adding `ChronoUnit.DAYS` in this demo corresponds to 24-hour intervals. If the business rule says "calendar days in Vietnam timezone" or "expires at 23:59 local time", model with `LocalDate`/`ZonedDateTime` and an explicit `ZoneId`, checking daylight saving rules in relevant regions.

### 13.2. Policy Is an Input, Not a Hidden Singleton

`Policy(30, 1_500)` is injected into the shell. Pricing that varies by user or promotion should capture a policy snapshot at the boundary and pass it into the core. Do not let the core call a pricing service whose rates could change mid-calculation.

### 13.3. Random Request IDs Can Be Generated at the Outer Layer

This demo receives `requestId` from the client. If the backend generates IDs, generator/UUID calls belong at the boundary. Inside the core, use the **already-known ID** to derive stable event keys rather than calling `UUID.randomUUID()` inside.

## 14. Step 12 — Test the Pure Core Before Testing Infrastructure

A pure core test looks like:

```java
var request = new RenewalRequest("req-1", "acc-1", 5);

var snapshot = Optional.of(
    new Subscription(
        "acc-1",
        Instant.parse("2026-12-20T00:00:00Z"),
        true,
        0L
    )
);

var now = Instant.parse("2026-12-07T00:00:00Z");
var policy = new Policy(30, 1_500L);

Decision actual = decide(request, snapshot, now, policy);
```

Expected values come from the contract:

```text
Accepted:
  expectedVersion = 0
  nextSubscription.version = 1
  nextSubscription.expiresAt = 2026-12-25T00:00:00Z
  receipt.feeCents = 7500
  notification.eventId = renewal:req-1
```

**No database, Clock, or email client is needed to verify these values.**

### 14.1. Key Test Cases Table

| Input / State | Expected |
| --- | --- |
| 5-day request, active and unexpired account | `Accepted(Plan)` |
| `extraDays = 0` | `Rejected(INVALID_REQUEST)` |
| `extraDays > maxDays` | `Rejected(INVALID_REQUEST)` |
| Blank `accountId` | `Rejected(INVALID_REQUEST)` |
| Missing snapshot | `Rejected(NOT_FOUND)` |
| Subscription `active=false` | `Rejected(INACTIVE)` |
| `expiresAt < now` | `Rejected(EXPIRED)` |
| `expiresAt == now` | Accepted if remaining conditions hold |
| `feePerDay × days` overflows `long` | `Rejected(OVERFLOW)` |
| `version == Long.MAX_VALUE` | `Rejected(OVERFLOW)` |

### 14.2. Non-Interference Test

With immutable record inputs:

```java
Subscription before = snapshot.orElseThrow();
Decision decision = decide(request, snapshot, now, policy);

if (!snapshot.orElseThrow().equals(before)) {
    throw new AssertionError("Core mutated the snapshot");
}
```

This illustrates ensuring the **core returns new records** without mutating the loaded entity. With mutable nested collections, verify defensive copies at the appropriate boundary.

### 14.3. Determinism and Edge Cases

You can call `decide` twice with **identical values** and compare decisions with `equals`. However, such a test alone does not prove absolute purity; inspect the implementation to ensure it reads no external state and invokes no side-effecting callbacks.

## 15. Step 13 — Test the Shell with Fake Adapters

Shell tests ask different questions from core tests:

- Does it load the right `accountId`?
- Does it read `Clock` once and pass that timestamp?
- Does it **skip committing** when the core rejects?
- Does it handle duplicate `requestId`s **without bumping version**?
- When commit reports a version conflict, does it return `CONCURRENT_MODIFICATION`?
- When commit succeeds, are **receipt and outbox** both persisted properly?
- Are events dispatched only after commit?

A simple Map-backed fake store suffices to verify orchestration at the unit/contract level. Still, a fake **does not prove real database transactions work**.

### 15.1. Do Not Mock Pure Computations

Do not write:

```java
when(calculator.multiply(5, 1500)).thenReturn(7500L);
```

when `Math.multiplyExact` and fee logic live in the core. Mocking them couples tests to implementation details and fails to protect the real arithmetic.

### 15.2. Separate Orchestration Tests from Storage Tests

- **Core unit tests:** verify `decide`.
- **Shell unit tests:** use a fake store, fixed clock, and fake mail/outbox.
- **Storage integration tests:** use a real database/testcontainer to check unique keys, transactions, CAS, and rollbacks.
- **Delivery integration tests:** check providers, retries, timeouts, and boundary idempotency.
- **Load/concurrency tests:** run contending requests to confirm invariants.

Each test category answers a different question; do not lump them all under "unit test".

## 16. Step 14 — Refactor Incrementally Without Changing Behavior and Structure Together

A suitable PR sequence:

| PR | Change | Safety evidence |
| --- | --- | --- |
| 0 | Write characterization tests for the old service | Contract captured |
| 1 | Create immutable `RenewalRequest`/`Subscription` snapshots | Mapping and null/alias tests |
| 2 | Extract `Policy` and `now` from live config/clock reads | Time-boundary tests |
| 3 | Extract `decide` returning `Decision`/`Plan` | Pure core unit tests |
| 4 | Keep old shell, apply `Plan` during save | Non-regression integration tests |
| 5 | Add version-checked commit and idempotency | Concurrency/duplicate tests |
| 6 | Persist outbox in same transaction, dispatch afterward | Failure/retry tests |
| 7 | Add metrics/traces and remove legacy branches | Before/after behavior comparison |

### 16.1. Avoid a Common Refactoring Trap

If old code allowed renewing expired accounts while new code forbids it, you are **changing business rules**, not just refactoring. That change may be necessary, yet it deserves its own requirement and tests; do not sneak it into a structural PR.

### 16.2. Baselines Must Capture Unintended Behavior Too

Characterization tests may record legacy behavior, bugs included, so you know what changed. Afterward distinguish:

- **Behavior to preserve** as part of the contract.
- **Broken behavior to fix** via separate tickets and new tests.
- **Unspecified behavior** needing domain-owner confirmation.

Do not preserve every bug forever just because tests recorded them.

### 16.3. With I/O Changes, Plan for Rollback

Adding constraints, outbox tables, or shifting transaction boundaries may require migrations, feature flags, and data/deployment rollback plans. Refactoring a pure core can be simple; **refactoring real side effects often carries operational risk**.

## 17. Step 15 — Transaction Boundaries Are Business Concerns, Not Just Technical Ones

It is easy to misread this lesson as claiming "having a pure core makes the system safe". That is not true.

### 17.1. The Core Can Make a Valid Decision on a Stale Snapshot

Two requests both load version 0, and each core call returns a `Plan` valid for its inputs. Only when the shell commits does the system know which `Plan` is **still valid**.

### 17.2. Outbox Guarantees Intent, Not Single Delivery

If the transaction writes the outbox and the dispatcher crashes afterward, the notification remains pending for retry. If it crashes **after sending yet before acking**, the message can be sent twice. Consumers may need deduplication by event ID; do not label this mechanism "exactly once".

### 17.3. Real Payment Charging Requires Deeper Design

In this lesson, `feeCents` is a **computed fee**, not a payment transaction. If the business requires charging a card:

- Never charge directly from the pure core.
- Require idempotency at the payment provider.
- Use a transaction/saga model or explicit pending states.
- Distinguish "renewal request accepted" from "payment captured".
- Handle transition failures and refunds/compensations appropriately.

Do not copy this demo and insert `payment.charge()` between `load` and `commit` as though a local DB transaction could roll back a remote network call.

## 18. Step 16 — Quality Checklist Before Running the Demo

Before reading the complete code in section 19, verify these decisions:

- **Emitted events carry deterministic IDs** derived from `requestId`, rather than generating a new UUID per retry.
- **Duplicates** do not change expiration/version and do not insert extra events.
- **Reusing the same ID with a different payload** is rejected.
- **Conflicts** are detected at commit time, not masked by last-write-wins.
- **The core reads no clock, DB, or mail**.
- **Policy** is supplied as a value with valid bounds.
- **Outbox insertion happens inside commit**; dispatching is a separate step.
- **Expected domain rejections** produce `Rejected`; infra errors are not mislabeled as domain rejections.
- **Snapshot records** hold no mutable nested lists.
- **Tests** cover before/at/after expiry, overflow, determinism, and non-mutation of inputs.

If any item fails, fix **contracts and tests** before evaluating performance or syntactic "functional style".

## 19. Complete Java 17+ Program: From Pure Decisions to Effectful Shell

Save the entire code below into `RenewalRefactorDemo.java`. The program uses only JDK 17+, simulating storage, a fixed clock, and a mail dispatcher in one process. Checks in `main` throw `AssertionError` on failure and **do not send real emails**.

```java
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public class RenewalRefactorDemo {

    enum ErrorCode {
        INVALID_REQUEST,
        NOT_FOUND,
        INACTIVE,
        EXPIRED,
        OVERFLOW,
        CONCURRENT_MODIFICATION,
        IDEMPOTENCY_CONFLICT
    }

    record RenewalRequest(
        String requestId,
        String accountId,
        int extraDays
    ) {
        RenewalRequest {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(accountId, "accountId");
        }
    }

    record Subscription(
        String accountId,
        Instant expiresAt,
        boolean active,
        long version
    ) {
        Subscription {
            Objects.requireNonNull(accountId, "accountId");
            Objects.requireNonNull(expiresAt, "expiresAt");

            if (accountId.isBlank() || version < 0) {
                throw new IllegalArgumentException(
                    "Invalid snapshot"
                );
            }
        }
    }

    record Policy(
        int maxDays,
        long feePerDayCents
    ) {
        Policy {
            if (maxDays <= 0 || feePerDayCents < 0) {
                throw new IllegalArgumentException(
                    "Invalid policy configuration"
                );
            }
        }
    }

    record Receipt(
        String requestId,
        String accountId,
        int extraDays,
        Instant newExpiry,
        long feeCents
    ) {}

    record NotificationEvent(
        String eventId,
        String accountId,
        Instant newExpiry,
        long feeCents
    ) {}

    record Plan(
        long expectedVersion,
        Subscription nextSubscription,
        Receipt receipt,
        NotificationEvent notification
    ) {}

    sealed interface Decision permits Rejected, Accepted {}

    record Rejected(ErrorCode code) implements Decision {}

    record Accepted(Plan plan) implements Decision {}

    // Pure validation: reads no I/O, clock, or external state.
    static Optional<ErrorCode> validateRequest(
        RenewalRequest request,
        Policy policy
    ) {
        Objects.requireNonNull(request, "request");
        Objects.requireNonNull(policy, "policy");

        if (request.requestId().isBlank()
            || request.accountId().isBlank()
            || request.extraDays() <= 0
            || request.extraDays() > policy.maxDays()) {
            return Optional.of(ErrorCode.INVALID_REQUEST);
        }

        return Optional.empty();
    }

    // Functional core: computes decision and plan solely from known values;
    // performs no side effects.
    static Decision decide(
        RenewalRequest request,
        Optional<Subscription> snapshot,
        Instant now,
        Policy policy
    ) {
        Objects.requireNonNull(snapshot, "snapshot");
        Objects.requireNonNull(now, "now");

        if (validateRequest(request, policy).isPresent()) {
            return new Rejected(ErrorCode.INVALID_REQUEST);
        }

        if (snapshot.isEmpty()) {
            return new Rejected(ErrorCode.NOT_FOUND);
        }

        Subscription before = snapshot.orElseThrow();

        if (!before.accountId().equals(request.accountId())) {
            return new Rejected(ErrorCode.INVALID_REQUEST);
        }

        if (!before.active()) {
            return new Rejected(ErrorCode.INACTIVE);
        }

        if (before.expiresAt().isBefore(now)) {
            return new Rejected(ErrorCode.EXPIRED);
        }

        final Instant nextExpiry;
        final long fee;
        final long nextVersion;

        try {
            nextExpiry = before.expiresAt().plus(
                request.extraDays(),
                ChronoUnit.DAYS
            );

            fee = Math.multiplyExact(
                policy.feePerDayCents(),
                (long) request.extraDays()
            );

            nextVersion = Math.addExact(
                before.version(), 1L
            );
        } catch (ArithmeticException | DateTimeException error) {
            return new Rejected(ErrorCode.OVERFLOW);
        }

        Subscription after = new Subscription(
            before.accountId(),
            nextExpiry,
            before.active(),
            nextVersion
        );

        Receipt receipt = new Receipt(
            request.requestId(),
            request.accountId(),
            request.extraDays(),
            nextExpiry,
            fee
        );

        NotificationEvent event = new NotificationEvent(
            "renewal:" + request.requestId(),
            request.accountId(),
            nextExpiry,
            fee
        );

        return new Accepted(
            new Plan(
                before.version(),
                after,
                receipt,
                event
            )
        );
    }

    static boolean sameRequest(
        Receipt prior,
        RenewalRequest request
    ) {
        return prior.requestId().equals(request.requestId())
            && prior.accountId().equals(request.accountId())
            && prior.extraDays() == request.extraDays();
    }

    // Saving state and outbox are effectful operations.
    sealed interface CommitOutcome
        permits Committed, Duplicate, Stale {}

    record Committed(Receipt receipt) implements CommitOutcome {}

    record Duplicate(Receipt receipt) implements CommitOutcome {}

    record Stale() implements CommitOutcome {}

    interface RenewalStore {
        Optional<Subscription> load(String accountId);
        Optional<Receipt> findReceipt(String requestId);
        CommitOutcome commit(Plan plan);
    }

    interface OutboxPort {
        List<NotificationEvent> pending();
        void markDelivered(String eventId);
    }

    interface MailPort {
        void send(NotificationEvent event);
    }

    // Illustrates atomicity WITHIN A SINGLE PROCESS only.
    // Not a durable multi-instance DB transaction.
    static final class InMemoryStore
        implements RenewalStore, OutboxPort {

        private final Map<String, Subscription> subscriptions =
            new HashMap<>();

        private final Map<String, Receipt> receipts =
            new HashMap<>();

        private final Map<String, NotificationEvent> outbox =
            new LinkedHashMap<>();

        synchronized void seed(Subscription state) {
            subscriptions.put(state.accountId(), state);
        }

        @Override
        public synchronized Optional<Subscription> load(
            String accountId
        ) {
            return Optional.ofNullable(subscriptions.get(accountId));
        }

        @Override
        public synchronized Optional<Receipt> findReceipt(
            String requestId
        ) {
            return Optional.ofNullable(receipts.get(requestId));
        }

        @Override
        public synchronized CommitOutcome commit(Plan plan) {
            // Check duplicate inside the same atomic region.
            Receipt oldReceipt =
                receipts.get(plan.receipt().requestId());

            if (oldReceipt != null) {
                return new Duplicate(oldReceipt);
            }

            Subscription current =
                subscriptions.get(plan.nextSubscription().accountId());

            // Optimistic CAS by version.
            if (current == null
                || current.version() != plan.expectedVersion()) {
                return new Stale();
            }

            // Simulates a single transaction:
            // real systems use a DB transaction,
            // unique constraints, and conditional updates.
            subscriptions.put(
                plan.nextSubscription().accountId(),
                plan.nextSubscription()
            );

            receipts.put(
                plan.receipt().requestId(),
                plan.receipt()
            );

            outbox.put(
                plan.notification().eventId(),
                plan.notification()
            );

            return new Committed(plan.receipt());
        }

        @Override
        public synchronized List<NotificationEvent> pending() {
            return List.copyOf(outbox.values());
        }

        @Override
        public synchronized void markDelivered(
            String eventId
        ) {
            outbox.remove(eventId);
        }
    }

    // Shell outcomes are also represented as data.
    sealed interface ServiceOutcome
        permits Completed, Failed {}

    record Completed(
        Receipt receipt,
        boolean replayed
    ) implements ServiceOutcome {}

    record Failed(ErrorCode code) implements ServiceOutcome {}

    static final class RenewalService {
        private final RenewalStore store;
        private final Clock clock;
        private final Policy policy;

        RenewalService(
            RenewalStore store,
            Clock clock,
            Policy policy
        ) {
            this.store = Objects.requireNonNull(store);
            this.clock = Objects.requireNonNull(clock);
            this.policy = Objects.requireNonNull(policy);
        }

        ServiceOutcome handle(RenewalRequest request) {
            Optional<ErrorCode> invalid =
                validateRequest(request, policy);

            if (invalid.isPresent()) {
                return new Failed(invalid.orElseThrow());
            }

            // Fast path for retries; idempotency must still be
            // checked inside the atomic commit.
            Optional<Receipt> prior =
                store.findReceipt(request.requestId());

            if (prior.isPresent()) {
                Receipt receipt = prior.orElseThrow();

                return sameRequest(receipt, request)
                    ? new Completed(receipt, true)
                    : new Failed(ErrorCode.IDEMPOTENCY_CONFLICT);
            }

            Optional<Subscription> snapshot =
                store.load(request.accountId());

            Instant now = clock.instant(); // Time effect.

            Decision decision = decide(
                request, snapshot, now, policy
            );

            if (decision instanceof Rejected rejected) {
                return new Failed(rejected.code());
            }

            Plan plan = ((Accepted) decision).plan();
            CommitOutcome saved = store.commit(plan);

            if (saved instanceof Committed applied) {
                return new Completed(applied.receipt(), false);
            }

            if (saved instanceof Duplicate duplicate) {
                return sameRequest(duplicate.receipt(), request)
                    ? new Completed(duplicate.receipt(), true)
                    : new Failed(ErrorCode.IDEMPOTENCY_CONFLICT);
            }

            // Never overwrite with stale Plan or retry infinitely.
            return new Failed(ErrorCode.CONCURRENT_MODIFICATION);
        }
    }

    // Outer dispatcher; ack only after successful delivery.
    // Crash after send but before ack: may resend.
    static void dispatchPending(
        OutboxPort outbox,
        MailPort mail
    ) {
        for (NotificationEvent event : outbox.pending()) {
            mail.send(event);                      // I/O.
            outbox.markDelivered(event.eventId()); // I/O.
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Instant now =
            Instant.parse("2026-12-07T00:00:00Z");

        Instant oldExpiry =
            Instant.parse("2026-12-20T00:00:00Z");

        Instant newExpiry =
            Instant.parse("2026-12-25T00:00:00Z");

        Policy policy = new Policy(30, 1_500L);

        RenewalRequest request =
            new RenewalRequest("req-1", "acc-1", 5);

        Subscription original =
            new Subscription("acc-1", oldExpiry, true, 0L);

        // 1) Core needs no store, clock, or email.
        Decision decision = decide(
            request, Optional.of(original), now, policy
        );

        check(decision instanceof Accepted,
            "Must accept valid request");

        Plan plan = ((Accepted) decision).plan();

        check(plan.expectedVersion() == 0L,
            "Wrong expectedVersion");
        check(plan.nextSubscription().version() == 1L,
            "Wrong new version");
        check(plan.nextSubscription().expiresAt().equals(newExpiry),
            "Wrong new expiry");
        check(plan.receipt().feeCents() == 7_500L,
            "Wrong fee");
        check(plan.notification().eventId().equals("renewal:req-1"),
            "Wrong eventId");

        // Input is an immutable record and remains unchanged.
        check(original.version() == 0L,
            "Core mutated snapshot");

        // 2) Pure core covers expected failure branches.
        check(decide(
            new RenewalRequest("bad", "acc-1", 0),
            Optional.of(original), now, policy
        ).equals(new Rejected(ErrorCode.INVALID_REQUEST)),
            "Did not reject 0 days");

        check(decide(
            request, Optional.empty(), now, policy
        ).equals(new Rejected(ErrorCode.NOT_FOUND)),
            "Did not return NOT_FOUND");

        check(decide(
            request,
            Optional.of(new Subscription(
                "acc-1", oldExpiry, false, 0L
            )),
            now, policy
        ).equals(new Rejected(ErrorCode.INACTIVE)),
            "Did not return INACTIVE");

        check(decide(
            request,
            Optional.of(new Subscription(
                "acc-1",
                Instant.parse("2026-12-01T00:00:00Z"),
                true,
                0L
            )),
            now, policy
        ).equals(new Rejected(ErrorCode.EXPIRED)),
            "Did not return EXPIRED");

        check(decide(
            new RenewalRequest("large", "acc-1", 2),
            Optional.of(original),
            now,
            new Policy(30, Long.MAX_VALUE)
        ).equals(new Rejected(ErrorCode.OVERFLOW)),
            "Did not detect fee overflow");

        // 3) Shell with fixed clock and fake store.
        InMemoryStore store = new InMemoryStore();
        store.seed(original);

        RenewalService service = new RenewalService(
            store,
            Clock.fixed(now, ZoneOffset.UTC),
            policy
        );

        ServiceOutcome first = service.handle(request);

        check(first instanceof Completed,
            "First request must commit");

        Completed completed = (Completed) first;

        check(!completed.replayed(),
            "First attempt is not a replay");
        check(completed.receipt().newExpiry().equals(newExpiry),
            "Receipt has wrong new expiry");
        check(store.load("acc-1").orElseThrow().version() == 1L,
            "Version did not increment");
        check(store.pending().size() == 1,
            "Must have one outbox event");

        // 4) Retry with same requestId does not renew again.
        ServiceOutcome replay = service.handle(request);

        check(replay instanceof Completed,
            "Retry must return stored result");

        check(((Completed) replay).replayed(),
            "Retry must be marked replayed");
        check(store.load("acc-1").orElseThrow().version() == 1L,
            "Retry incremented version again");
        check(store.pending().size() == 1,
            "Retry inserted an extra event");

        // 5) Reusing ID with different days causes conflict.
        ServiceOutcome changed = service.handle(
            new RenewalRequest("req-1", "acc-1", 6)
        );

        check(changed.equals(
            new Failed(ErrorCode.IDEMPOTENCY_CONFLICT)
        ), "Did not detect differing payload for same requestId");

        // 6) Two different plans derived from the same snapshot.
        InMemoryStore conflictStore = new InMemoryStore();
        conflictStore.seed(original);

        Plan a = ((Accepted) decide(
            new RenewalRequest("req-a", "acc-1", 5),
            Optional.of(original), now, policy
        )).plan();

        Plan b = ((Accepted) decide(
            new RenewalRequest("req-b", "acc-1", 6),
            Optional.of(original), now, policy
        )).plan();

        check(conflictStore.commit(a) instanceof Committed,
            "Plan A must commit");
        check(conflictStore.commit(b) instanceof Stale,
            "Plan B must report version conflict");
        check(conflictStore.pending().size() == 1,
            "Conflict must not record a second event");

        // 7) Mail is an effect outside the core.
        List<NotificationEvent> sent = new ArrayList<>();
        dispatchPending(store, sent::add);

        check(sent.size() == 1,
            "Dispatcher must send one event in demo");
        check(store.pending().isEmpty(),
            "Sent event must be acked in demo");

        System.out.println(
            "PASS: pure core, shell, idempotency, conflict and outbox"
        );
        System.out.println(completed.receipt());
        System.out.println(
            "Pending outbox after dispatch: "
            + store.pending().size()
        );
    }
}
```

Expected output on JDK 17+ (`record` `toString` and sample amounts):

```text
PASS: pure core, shell, idempotency, conflict and outbox
Receipt[requestId=req-1, accountId=acc-1, extraDays=5, newExpiry=2026-12-25T00:00:00Z, feeCents=7500]
Pending outbox after dispatch: 0
```

### 19.1. Running the Program

Can be run with JDK 17+:

```bash
javac RenewalRefactorDemo.java
java RenewalRefactorDemo
```

The code needs no database, HTTP client, or mail server. Data and clock are supplied explicitly.

### 19.2. What Is Covered

- Core result for the hand-computed case: expiry, version, fee, eventId.
- Old snapshot remains unmutated.
- Rejection for 0 days, not found, inactive, expired, and fee overflow.
- Shell persists one state update and one event.
- Retry with the same `requestId` returns the prior receipt without bumping version.
- Reusing `requestId` with a different payload is rejected.
- Two Plans on the same version produce one successful commit and one conflict.
- Dispatcher sends from outbox and marks delivered in the demo.

### 19.3. What the Program Does **Not Prove**

- Does not test a real database, unique index, isolation, or transaction rollback.
- Does not simulate crashes between write statements or between mail send and ack.
- Does not test multiple concurrent processes updating together.
- Does not guarantee real emails are delivered exactly once.
- Does not execute payment charging, even though `feeCents` is calculated.
- Does not prove every possible core edge case; STEP 6 and production testing require additional QA cycles.

## 20. Turning the Demo into Production Code: What Needs Replacing

### 20.1. Database Adapter

A real transaction must do at least:

1. Check unique `requestId` (or tenant-scoped key).
2. Ensure duplicate keys match payload under the idempotency contract.
3. Perform an optimistic update only when version equals expected.
4. Write receipt and outbox in the **same transaction**.
5. Commit or roll back **atomically**.

A conceptual SQL sketch:

```sql
-- Pseudocode: not a complete SQL migration.
BEGIN;

-- Claim/check unique idempotency key,
-- with race-safe duplicate protection policy.

UPDATE subscription
SET expires_at = :newExpiry,
    version = version + 1
WHERE account_id = :accountId
  AND version = :expectedVersion;

-- Must verify exactly 1 row affected; otherwise rollback/CONFLICT.

INSERT INTO renewal_receipt(...);
INSERT INTO outbox_event(...);

COMMIT;
```

Depending on the database, design the order of key claiming and locking/unique constraints appropriately to prevent deadlocks, rely on real isolation/constraints, and map duplicate-key errors into consistent outcomes. **Do not treat this pseudocode as a complete transaction solution.**

### 20.2. Idempotency After a Rejected Result

The demo stores only **successful** receipts. In production systems, you may need to persist stable failure outcomes for the same idempotency key or apply different replay retention policies depending on the API contract. Otherwise, a request rejected due to transient state might succeed on a later retry—that behavior must be **explicitly defined**, not left accidental.

### 20.3. Observability at the Outer Layer

For rejected requests:

```text
event=renewal_rejected
request_id=req-1
account_id=<redacted-or-authorized-id>
error_code=EXPIRED
policy_version=v3
```

Never log tokens, payment details, or sensitive email contents. Correlation IDs, trace spans, metrics, and adapter errors belong in the shell or middleware—do not add a `Logger` to the pure core just for "easier debugging".

### 20.4. Durable Dispatcher

With a real outbox, manage:

- Claiming events across multiple workers.
- Bounded retries, backoff, and observability.
- Acking after provider acceptance.
- Idempotency/deduplication on resend.
- Dead-letter queues or states needing manual intervention.
- Not losing events across restarts.

### 20.5. When Payments Are Involved

Never place a charge API call inside a database transaction expecting both systems to roll back together. Model `PENDING_PAYMENT` / `PAID` / `FAILED` states, correlation IDs, provider idempotency, potentially sagas/compensation, and explicit acceptance policies.

## 21. Common Misconceptions and Anti-Patterns

1. **"Functional core means the service cannot have I/O."** False: I/O still belongs in the shell.
2. **"Replacing `for` with `map` finishes refactoring."** False: the crux is effect and state boundaries.
3. **"A function taking a repository parameter is pure."** No: if it calls `repository.find`, it still has environment effects/dependencies.
4. **"Injecting Clock keeps the core pure even when calling `clock.instant()`."** No: the core should take a deterministic `Instant now`.
5. **"A record is always deeply immutable."** False if it contains mutable collections.
6. **"Returning `Plan` also writes to the DB."** False: constructing a plan creates data, not execution.
7. **"A pure valid decision guarantees the commit succeeds."** No: the snapshot can be stale.
8. **"Checking version inside the core is enough."** False: the adapter must check atomically on write.
9. **"If the database reports a conflict, just re-save the old Plan."** False: reload the snapshot and recompute under the retry policy.
10. **"Idempotency means checking `requestId` before loading."** Insufficient under races; commit must protect the key atomically.
11. **"Same `requestId` with different payload can return the old receipt."** False: detect mismatches per contract.
12. **"Same account and same days means duplicate request."** Not if `requestId` differs; that would be a separate business rule.
13. **"Sending email inside a DB transaction is atomic with the DB."** False: the DB cannot roll back an already-sent email.
14. **"Outbox guarantees exactly-once email delivery."** No: crashing after sending and before ack can resend.
15. **"Event IDs can be randomly regenerated on retry."** That breaks deduplication; stable IDs are required.
16. **"`InMemoryStore` with `synchronized` is as safe as a DB."** False: neither durable nor multi-process.
17. **"Fee in Receipt means payment has been captured."** False: fee calculation and payment charging are distinct states.
18. **"The core should catch every Exception and return INVALID_REQUEST."** False: masks infrastructure/programmer bugs as user errors.
19. **"Using Clock in a service makes unit testing impossible."** No: inject `Clock.fixed` into the shell and pass `Instant` to the core.
20. **"Testing the pure core requires mocking JDBC."** No: input/output values suffice to test decisions.
21. **"Fake-store tests prove real transactions work."** No: real database integration tests are required.
22. **"Having Result means every failure is typed."** No: the contract must still handle adapter exceptions, timeouts, and cancellation.
23. **"Rejection branches do not need testing since they never commit."** False: verify they **truly do not commit**.
24. **"Retries are safe if every HTTP request is identical."** Not necessarily: server-side and provider idempotency semantics are needed.
25. **"Pure functions need no validation."** False: preconditions, numeric bounds, and error variants are still needed.
26. **"A UTC Clock handles all local date rules automatically."** No: calendar dates need `ZoneId` and explicit rules.
27. **"Optimistic locking solves all concurrency issues."** No: multi-record or cross-system invariants need other mechanisms.
28. **"Log the whole request inside the core for easy debugging."** False: leaks effects and sensitive data.
29. **"One passing `main` run means production-ready."** No: it checks only illustrative scenarios.
30. **"Refactoring and changing business rules simultaneously saves effort."** Makes regressions hard to diagnose; separate them whenever possible.

## 22. Practice Exercises

**Exercise 1 — Isolate effects.** In the pre-refactor service of section 2, find at least six operations involving side effects or hidden state. Classify each into shell or core.

**Exercise 2 — Write the signature.** Write the pure function signature taking `RenewalRequest`, `Optional<Subscription>`, `Instant`, and `Policy`, returning `Decision`. Explain why `Repository` must not be a parameter.

**Exercise 3 — Time boundaries.** Construct three scenarios: `expiresAt < now`, `expiresAt == now`, and `expiresAt > now`. What is expected under the lesson's contract?

**Exercise 4 — Hand calculation.** Given old expiry 2026-12-20 UTC, renewal of 5 days, fee 1,500 cents/day, version 0, compute the entire receipt and new state by hand.

**Exercise 5 — Domain errors.** State expected outputs for account not found, inactive, expired, 0 days, and fee multiplication overflow.

**Exercise 6 — Immutable records.** If `Subscription` had `List<String> benefits`, what change is needed in the compact constructor to limit aliasing?

**Exercise 7 — Stable IDs.** Why is eventId `"renewal:" + requestId` better for retries than calling `UUID.randomUUID()` on every core run? Is it enough to guarantee single delivery?

**Exercise 8 — Plan as data.** List the fields of `Plan` and explain why `sendMail()` should not be added to it.

**Exercise 9 — Idempotency.** A request `req-1, acc-1, 5 days` succeeded. Predict the outcome of resending the same payload vs reusing `req-1` with 6 days.

**Exercise 10 — Version race.** Two requests with different `requestId`s both read `version=0` and produce two Plans. If one Plan commits version 1, what must the other receive?

**Exercise 11 — Outbox.** Draw the ordering of state update, receipt insert, event insert, and dispatch. Which components must share the same DB transaction?

**Exercise 12 — Delivery failure.** The dispatcher sends an email and crashes before acking. What happens upon restart? How can duplicate sends be mitigated?

**Exercise 13 — Testing the core.** Write a test with hand-computed new expiry and fee; where do you use an explicit `Instant` versus `Clock.fixed`?

**Exercise 14 — Non-mutation of snapshot.** Write a test calling `decide` and verifying the original `Subscription` retains its old version and expiresAt.

**Exercise 15 — Shell unit test.** Using a fake store, test that `Rejected(INVALID_REQUEST)` never calls `commit`. Why is no real database needed for this test?

**Exercise 16 — Integration tests.** Point out three behaviors unprovable with `InMemoryStore` that must be tested against a real database.

**Exercise 17 — Infrastructure errors.** The repository times out during `load`. Should it return `Rejected(NOT_FOUND)`? Describe how to separate infrastructure failures from domain failures.

**Exercise 18 — Policy design.** If renewal fees depend on region and change over time, how do you keep the core pure and identify the policy version on replay?

**Exercise 19 — Incremental migration.** Outline 4–6 small PRs migrating a legacy service to core/shell such that every PR allows regression testing.

**Exercise 20 — Payments.** If charging a card is needed, why should `paymentProvider.charge` not sit inside `decide` or a regular DB transaction? Propose how to split states and ports.

**Exercise 21 — Demo limitations.** Explain why `synchronized` in the in-memory adapter does not prevent races when 3 instances run across 3 machines.

**Exercise 22 — Synthesis scenario.** Design a functional architecture for a refund-approval service: snapshot/clock/policy inputs → pure decision → command data → transaction → outbox → external provider. Identify which tests belong in core, shell, and integration suites.

### Answer Hints

- **Exercise 1:** `repository.find`, `Instant.now`, `config.get`, `priceClient.getDailyFee`, `entity.set`, `repository.save`, `email.send`, and `log.info` belong to external effects/state; date validation, new expiry, and fee belong in core.
- **Exercise 2:** `static Decision decide(RenewalRequest r, Optional<Subscription> snapshot, Instant now, Policy policy)`. Parameters are values; calling a repository makes outputs depend on I/O.
- **Exercise 3:** Before timestamp → `EXPIRED`; equal → accepted if other conditions hold; after timestamp (`expiresAt` greater than `now`) → accepted.
- **Exercise 4:** New expiry `2026-12-25T00:00:00Z`, fee `7500` cents, new version `1`; receipt holds `req-1,acc-1,5,newExpiry,7500`.
- **Exercise 5:** `NOT_FOUND`, `INACTIVE`, `EXPIRED`, `INVALID_REQUEST`, and `OVERFLOW` respectively.
- **Exercise 6:** `benefits = List.copyOf(benefits);` and disallow mutable elements from leaking; if elements are mutable, copy at the right layer or use immutable value objects.
- **Exercise 7:** Deterministic IDs aid event deduplication and retry reproducibility; they do not guarantee single delivery by the provider if crashing after send before ack.
- **Exercise 8:** `expectedVersion`, `nextSubscription`, `receipt`, `notification`. A `send` method introduces I/O, making `Plan` cease to be plain data.
- **Exercise 9:** Resending the same payload returns the same Receipt with `replayed=true`, without bumping version; 6 days with the same key returns `IDEMPOTENCY_CONFLICT`.
- **Exercise 10:** `CONCURRENT_MODIFICATION` in the shell when commit detects a version conflict; must recompute from a fresh snapshot if a retry policy applies.
- **Exercise 11:** State, receipt, and event go in the **same DB transaction**; mail dispatch runs after commit and acks under its own contract.
- **Exercise 12:** The event may be resent; use stable event IDs and consumer deduplication / idempotent delivery where available.
- **Exercise 13:** Pass a fixed `Instant` directly when testing `decide`, and `Clock.fixed` when testing the shell calling `clock.instant()`; expected values are computed by hand.
- **Exercise 14:** Use immutable record snapshots, keep the original, `assertEquals(original, snapshot)`, and check the new `Subscription` inside `Plan`.
- **Exercise 15:** Fake store counts `commit` calls or records Plans; rejections must keep the counter at 0. No DB is needed because the test verifies orchestration only.
- **Exercise 16:** Transaction rollback across multiple inserts/updates; unique-key enforcement under two racing processes; isolation/optimistic updates and durability across restarts.
- **Exercise 17:** Do not return `NOT_FOUND`; timeouts are infrastructure failures and should surface or map to dedicated typed application/transport errors.
- **Exercise 18:** Shell captures a `Policy(region, version, rate, effectiveTime)` snapshot and passes it into the core; store the policy version on the receipt if replay contracts require it.
- **Exercise 19:** Characterization tests → immutable snapshots → pure `decide` → shell ports → version/idempotency commit → outbox/dispatcher and integration tests.
- **Exercise 20:** External providers live outside DB transactions and cannot roll back synchronously; use payment idempotency keys, pending/confirmed states, outbox/saga, and adapters.
- **Exercise 21:** Monitor locks synchronize only within one JVM; other instances have separate locks. Real database constraints/transactions or shared coordination is needed.
- **Exercise 22:** Refund core decides from snapshot + policy and returns result/commands; shell commits state & outbox, worker invokes provider; unit tests for rules, adapter tests, and integration tests for transactions/retries.

## Conclusion

**Refactoring an effectful service into a functional core and imperative shell** is not about denying the world of state and I/O, but about **placing business decisions in a region you can reason about using values**, and confining side effects to explicitly named and controlled boundaries.

In this exercise, the core takes **request, snapshot, timestamp, and policy**, returning a **decision or data plan**. The shell owns **loading storage, handling idempotency, version-checked commits, writing to the outbox, and dispatching notifications**. As a result, an expiry or fee calculation bug can be reproduced without a database, while transaction and delivery bugs are tested at their proper layers.

Effective practice means **preserving contracts during refactoring, making small incremental changes, testing core and shell separately, enforcing concurrency/idempotency at commit time, and never mistaking an outbox for exactly-once delivery**. That is how Functional Programming concepts reduce maintenance risk in real systems rather than merely changing syntax.
