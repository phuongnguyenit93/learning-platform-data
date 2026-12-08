# Business time source: Time Source for Business Decisions

## 1. Why is the time source part of logic security?

Many business rules depend on time:

- A discount code can only be used during the promotion period.
- An order can only be cancelled before the warehouse starts processing it.
- A reservation can only be confirmed before the deadline.
- A user can only receive an offer once per day according to the business calendar.
- A sensitive operation must be separated from the previous execution by at least a certain interval.
- An approval is only valid while the policy or authorization remains in effect.

In these cases, a timestamp is not just for display. It is **an input to the decision to allow or deny a business state transition**.

If each component interprets "now" differently, users may get different decisions when retrying or switching servers. Abusers can also send forged timestamps, replay old requests, or time concurrent requests to bypass rules.

A **business time source** is the time source designated by the system as the basis for a type of business decision, along with the rules for obtaining, interpreting, and using that time.

A complete design needs to answer four questions:

1. Where does the time come from, and who can influence it?
2. Which milestone does the rule use: receipt time, decision time, event occurrence time, or completion time?
3. Is reading the time inside the boundary of checking and updating state?
4. When the time source drifts or is unavailable, which operations may proceed and under what policy?

No single time source fits all purposes. What matters is that each decision has an explicit contract and all execution paths adhere to that contract.

## 2. Start from the rule's time contract

Consider a discount promotion with an effective window:

~~~text
starts_at <= decision_at < ends_at
~~~

This is a half-open interval (closed on the left, open on the right):

- At the exact start time: eligible for evaluation.
- Before the end time: still effective.
- At the exact end time: expired.

The time condition is only part of the overall condition:

~~~text
eligible =
  valid permission on the order
  AND order is in an allowed state
  AND promotion is active at decision_at
  AND customer meets eligibility criteria
  AND quota not exceeded
  AND benefit not yet used according to the rule
~~~

A request still within promotional hours can still be rejected due to state or quota. Conversely, a correct authorization check cannot compensate for using the wrong time.

The contract should be described before choosing a time API:

| Contract Component | Example |
| --- | --- |
| Authoritative source | The clock of the database deciding the transaction |
| Decision milestone | After locking the order and promotion, before writing |
| Effective window | Start is inclusive, end is exclusive |
| Precision | Use the same precision as stored data |
| Calendar rule | "Day" is calculated in the configured business time zone |
| Retry handling | Return the committed result if the intent is the same |
| Policy on source failure | Do not grant new benefits if time cannot be verified |
| Policy version | Record the version used at decision time |

Another contract may allow a request **received before the deadline** to complete after the deadline. That requires a trusted receipt-recording mechanism and replay controls; you cannot simply rename a client-submitted field to `received_at`.

## 3. Distinguishing time milestones

| Milestone | Meaning | Does it independently decide business entitlement? |
| --- | --- | --- |
| `client_sent_at` | Time declared by the client device when sending | No; the client can change its clock or modify the request |
| `received_at` | Time a server component received the request | Only if the contract designates that component and recording mechanism |
| `decision_at` | Time used to evaluate the rule | Yes, within the scope of the defined rule |
| `event_occurred_at` | Time the event actually occurred according to the emitter | Only if the source and event semantics are trusted under the contract |
| `recorded_at` | Time the system persisted the event or record | Does not implicitly equal the time the event occurred |
| `effective_at` | Effective start milestone defined by the rule | Policy data; not necessarily "now" |
| Commit time | Milestone when the transaction is committed in storage | Does not implicitly equal the time read before the commit statement |

For example: the customer sends at 09:59:58, the gateway receives at 09:59:59, the transaction waits for a lock until 10:00:02, while the offer ends at 10:00:00.

- If the contract uses the decision time after locking, the request is ineligible.
- If the contract protects requests received before the deadline, the system needs valid receipt evidence and additional conditions.
- If `client_sent_at` is trusted blindly, a customer can send at 10:30 while declaring 09:59.

Do not pick the most favorable timestamp after knowing the outcome. That is an implicit policy change, hard to audit, and easy to abuse.

In this article, concurrent database write examples use `decision_at` after acquiring all required locks. A pre-deadline decision may commit after the deadline while the transaction still holds the locks. Requiring "commit before the deadline" is a different contract and requires a separate design.

## 4. Classifying time sources and trust boundaries

### 4.1. Client device

The browser or phone clock is suitable for rendering countdowns, recording UX interactions, and submitting user-declared calendar dates.

Do not use it directly to:

- Extend a benefit.
- Prove an order was submitted before the deadline.
- Reset a quota.
- Bypass a waiting period.
- Perform an action using an expired right.

Date of birth, desired delivery date, or document date are valid business inputs to enter. However, they are not evidence of the system's "current time".

### 4.2. Application server

An application server can be an appropriate source when decisions are processed there and the policy tolerates clock skew across hosts.

Risks to account for:

- Different hosts have different skews.
- Clocks are adjusted during operations.
- A request waits a long time after reading the time.
- Newly booted or misconfigured hosts.
- Time-simulation settings accidentally enabled in production.

Multiple hosts using the same time library does not mean they read the same "now".

### 4.3. Authoritative database

When state and quotas are protected within a database, reading the time from that database ties the decision to the data being locked and updated.

This is an architectural choice, not a guarantee that the database clock is always accurate. Proper clock operations, understanding time APIs, and avoiding stale time after lock waits are still required.

Reading the time from a replica and writing to another decision node does not automatically form an atomic boundary. In multi-writer setups, designate a decision authority per dataset or use an appropriate coordination mechanism.

### 4.4. External event sources

A payment provider may send payment time; a shipping system may send handover time.

Signatures or source authentication verify the message under the integration contract. They do not answer all the questions:

- What event does the timestamp represent?
- Can the event be redelivered or arrive out of order?
- What is the maximum delay and how are event corrections handled?
- Can that time be used to preserve benefits after a deadline?
- How should replay protection and reconciliation by event ID be handled?

Only the designated source is authorized to supply the timestamp for the corresponding decision.

## 5. Wall-clock time vs. monotonic elapsed-time clocks

Two kinds of tools must be distinguished:

| Tool | Suitable for | Limitations |
| --- | --- | --- |
| Wall-clock time, such as `Instant` from a system source | Comparing against absolute deadlines, campaign schedules, audit | Can be adjusted; multiple machines may drift from each other |
| Monotonic clock for measuring elapsed intervals | Measuring execution duration, internal timeouts within one process | Does not represent a shared date/time across machines |

In Java:

~~~java
long startedNanos = System.nanoTime();

performLocalWork();

long elapsedNanos = System.nanoTime() - startedNanos;
~~~

The difference between two `System.nanoTime()` readings measures elapsed time within the same JVM. Do not store that absolute value as a business deadline and do not compare it with values from another JVM.

For a reservation deadline that must survive restarts:

~~~text
expires_at = a persistently stored absolute point in time
valid      = decision_at < expires_at
~~~

For timeouts of internal calls within a single process, an elapsed-time clock is generally more suitable than subtracting two wall-clock timestamps.

A monotonic clock cannot replace a promotional calendar; likewise, a wall clock does not guarantee accurate measurement of an execution interval when the system adjusts its clock.

## 6. Time, locks, and transactions must go together

Error-prone pattern:

~~~java
Instant now = applicationClock.instant();

return transaction.execute(() -> {
    Order order = orders.lockForUpdate(orderId); // May wait a long time.

    if (now.isBefore(order.cancelDeadline())) {
        return cancel(order);
    }

    return CancelResult.expired();
});
~~~

If a request reads `now` before the deadline but waits for the lock until after the deadline, it is still allowed to cancel based on the stale value.

Pattern matching the "decide after locking" contract:

~~~text
BEGIN
  lock rows in the designated order
  re-read state and permissions on the object
  decision_at = read authoritative time
  evaluate rules using decision_at
  write state, quota, idempotency result, and outbox
COMMIT
~~~

Time conditions and state conditions must be decided on the same protected data. Two requests that are both on time can still consume a one-time benefit twice if they only check time without locks, unique constraints, or conditional updates.

Other paths must also follow the same protocol. An admin endpoint that skips the deadline check or a worker updating state without locks can break the main API's invariants.

Time is also implicitly versioned data: if an administrator changes `ends_at` or updates a policy while requests are in flight, concurrency control must determine which configuration a request uses. You can lock the policy or store a reference to an immutable policy version matching the business model.

## 7. Understanding database time APIs correctly

Not every function containing "now" represents time at the same milestone.

For example in PostgreSQL:

| Function or expression | Time milestone |
| --- | --- |
| `CURRENT_TIMESTAMP`, `now()`, `transaction_timestamp()` | Transaction start time |
| `statement_timestamp()` | Current statement start time |
| `clock_timestamp()` | Wall-clock time at the moment the function is called |

If a transaction starts at 09:59:58 but waits for a lock until 10:00:02, reading `CURRENT_TIMESTAMP` after acquiring the lock still returns the transaction start time. That can violate a "check deadline after locking" contract.

An illustrative sequence of statements:

~~~sql
BEGIN;

-- Queries must verify the correct tenant and object relationships.
SELECT id, state, promotion_id
FROM orders
WHERE tenant_id = :tenant_id
  AND id = :order_id
FOR UPDATE;

SELECT id, starts_at, ends_at, policy_version
FROM promotions
WHERE tenant_id = :tenant_id
  AND id = :promotion_id
FOR UPDATE;

-- Run this query only after acquiring all required locks.
SELECT clock_timestamp() AS decision_at;

-- The application uses the newly read decision_at to validate and write in the same transaction.

COMMIT;
~~~

The lock order above is illustrative only. A real system must choose a single global order for all write paths; if one path locks the promotion first while another locks the order first, a deadlock can occur.

Do not embed a time expression inside a complex SQL statement and assume it is always evaluated after all lock waits. An easily verifiable approach is to acquire all locks with earlier statements, then read the time in a separate statement.

Also do not call `clock_timestamp()` multiple times to check different clauses of the same decision if the contract requires a single shared milestone. Read once, assign to `decision_at`, and use it for conditions, decision data, and audit.

If a transaction must be retried due to deadlock or concurrency failure, the new attempt must re-read state, policy, and time after acquiring locks. Do not reuse `decision_at` from a rolled-back transaction.

Do not extrapolate PostgreSQL behavior to every other DBMS. When implementing, verify the exact semantics, precision, and evaluation behavior of time functions in the system in use.

## 8. Incorporating the time source into Java design

### 8.1. Separate pure policy from reading the clock

A pure policy can accept time as a parameter:

~~~java
public final class PromotionWindow {
    private final Instant startsAt;
    private final Instant endsAt;

    public PromotionWindow(Instant startsAt, Instant endsAt) {
        if (!startsAt.isBefore(endsAt)) {
            throw new IllegalArgumentException("Invalid time window");
        }
        this.startsAt = startsAt;
        this.endsAt = endsAt;
    }

    public boolean allows(Instant decisionAt) {
        return !decisionAt.isBefore(startsAt)
            && decisionAt.isBefore(endsAt);
    }
}
~~~

This class does not call a clock itself, making boundary testing easy. However, it also does not know whether the timestamp is trustworthy. The application boundary is responsible for supplying `decisionAt` from the proper source.

Do not let a controller map `request.now` into this parameter. Clear type naming and restricting where decision time is created help reduce mistakes.

### 8.2. Use Clock when the application is the authoritative source

~~~java
public final class EligibilityService {
    private final Clock clock;

    public EligibilityService(Clock clock) {
        this.clock = clock;
    }

    public boolean isWithinWindow(PromotionWindow window) {
        Instant decisionAt = clock.instant();
        return window.allows(decisionAt);
    }
}
~~~

In tests, `Clock.fixed(...)` can be used. In production, `Clock.systemUTC()` can be configured if the contract selects the application server clock.

`Clock.systemUTC()` does not synchronize time across machines. UTC defines the time-zone representation of the clock, not a certification of OS clock accuracy.

Dependency injection also does not automatically guarantee time control. Do not expose a header, query parameter, or public endpoint that allows changing the production clock.

### 8.3. When the database is the decision source

When the contract selects the database, do not substitute `Clock.systemUTC()` just because it is easier to call.

A dedicated port can be defined:

~~~java
public interface TransactionTimeSource {
    Instant readDecisionTime();
}
~~~

The implementation must execute the time query using **the exact connection of the current transaction**, after the required locks have been acquired. The interface expresses intent only; it does not enforce those conditions by itself.

Pseudocode for applying a once-per-customer promotion:

~~~java
return transaction.execute(() -> {
    // Lock functions follow the same global lock order across the system.
    LockedContext context = repository.lockOrderAndPromotion(
        principal.tenantId(), orderId, promotionId
    );

    authorization.requireApplyPromotion(principal, context.order());

    Optional<ApplyResult> previous = idempotency.findSameIntent(
        principal, operationKey, requestFingerprint
    );
    if (previous.isPresent()) {
        return previous.get();
    }

    Instant decisionAt = transactionTimeSource.readDecisionTime();

    if (!context.window().allows(decisionAt)) {
        return ApplyResult.outsideWindow();
    }

    context.requireOrderCanAcceptPromotion();
    context.requireCustomerEligible(principal);
    context.requireQuotaAvailable();

    // Requires a unique constraint or equivalent concurrency mechanism
    // to protect single-use entitlement.
    repository.recordRedemption(context, principal, decisionAt);
    repository.applyDiscountAndConsumeQuota(context);

    ApplyResult result = ApplyResult.applied(context.order().id());
    idempotency.save(operationKey, requestFingerprint, result);
    outbox.addPromotionApplied(context, decisionAt);

    return result;
});
~~~

The classes and methods above are pseudocode. When implementing, preserve atomicity across recording redemption, updating the order, quota, idempotency, and outbox.

If the policy allows each customer to use it once for the entire promotion, a unique key can be based on `(tenant_id, promotion_id, customer_id)`. If it allows once per day, the key also needs the business period calculated according to the defined calendar.

Time checks do not replace object authorization or duplicate-usage protection. A request could still tamper with `orderId` to target someone else's order or run concurrently twice.

## 9. UTC, time zones, and business dates

### 9.1. An absolute instant differs from a calendar date

`Instant` represents a point on the timeline. "November 22" is a calendar value that requires a time zone or additional rules to determine a span of instants.

Example policy "one offer per customer per day in Vietnam time":

~~~java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate businessDate =
    decisionAt.atZone(businessZone).toLocalDate();
~~~

`businessDate` must be computed from the authoritative `decisionAt`. Do not accept an arbitrary date or time zone from the request and use it as the quota key.

If the policy follows the branch's time zone, retrieve the branch configuration that the object actually belongs to. If users are allowed to change their profile time zone, rules are needed to prevent re-claiming benefits by changing that setting.

### 9.2. "One day" is not always 24 hours

In regions with daylight saving time transitions, a calendar day can be longer or shorter than 24 hours. The following calculations express two different intents:

~~~text
decision_at + 24 hours
tomorrow at start of day in the business time zone
~~~

Example computing a business day's span in Java:

~~~java
ZonedDateTime dayStart = businessDate.atStartOfDay(businessZone);
ZonedDateTime nextDayStart =
    businessDate.plusDays(1).atStartOfDay(businessZone);

Instant fromInclusive = dayStart.toInstant();
Instant toExclusive = nextDayStart.toInstant();
~~~

This approach fits if the policy adopts the library's start-of-day interpretation. If the business has custom day-opening hours or different requirements when the calendar has non-existent/ambiguous times, the handling must be explicitly specified and tested.

### 9.3. Do not reset entitlements with a reversible flag

Weak pattern:

~~~text
is_claimed = false at midnight
if is_claimed == false then grant
~~~

If the job reruns, runs in the wrong time zone, or the clock steps backward, customers can claim extra times.

A more defensible pattern is recording claim events with a business period:

~~~text
UNIQUE(tenant_id, benefit_id, customer_id, business_date)
~~~

The period is computed on the server per policy. Aggregation jobs can rerun without creating new claim entitlements within the same period.

If changing time zones or period definitions, a transition policy is required. Mechanically including the version in the unique key can inadvertently allow re-claiming the same benefit; cross-version deduplication rules must be defined.

## 10. Clock skew, precision, and uncertainty intervals

### 10.1. Time synchronization is an operational prerequisite, not business proof

Clock synchronization reduces skew, but does not mean every machine always reads the exact same time. Skew, loss of synchronization, and abnormal clock jumps must be monitored.

If Application A thinks it is 09:59:59 while Application B thinks it is 10:00:01, two requests for the same 10:00:00 deadline can receive different outcomes.

For decisions requiring consistency, route decisions to the same authoritative source or use a protocol with explicit uncertainty handling. Do not solve this by letting the client pick the timestamp of the most favorable host.

### 10.2. Do not turn tolerance into an implicit extension

Adding `ends_at + 30 seconds` to "compensate for clock skew" effectively widens the acceptance window. If that is an approved business policy, represent it explicitly. If it is just a technical patch in one API, other paths will decide inconsistently.

When the system has a **reliable error bound**, true time can be modeled as lying within `[lower_bound, upper_bound]`. For an effective window `[starts_at, ends_at)`, it is guaranteed to be within the window only if:

~~~text
lower_bound >= starts_at
AND upper_bound < ends_at
~~~

If the uncertainty interval touches a boundary, reject, request a retry, or follow a defined procedure. Do not arbitrarily pick the favorable half of the interval.

This is a reasoning model. Do not assign an arbitrary error bound and treat it as a guarantee when operations have not proven that bound.

### 10.3. Precision must be consistent

One component stores milliseconds while another keeps nanoseconds; one API rounds up while a worker truncates fractional parts. Near the deadline, results can diverge.

Do the following:

- Choose the precision of policy timestamps at storage time.
- Use the normalized, stored timestamp as the reference.
- Define how higher-precision input data is handled.
- Test immediately before, exactly at, and immediately after the boundary at the supported precision.

Do not truncate current time to seconds in one validation path while keeping full precision in another. Doing so can create an unintended acceptance window outside the contract.

### 10.4. Backward clock jumps must not resurrect terminal states

If a reservation has transitioned to `EXPIRED`, adjusting the clock backward must not return it to `HELD`. The state machine must block that transition independently of time comparisons.

Similarly, if the clock jumps forward and the system has already revoked or finalized benefits, correcting the clock afterward does not automatically undo committed decisions. Business reconciliation and compensation procedures are required.

Do not silently clamp every "now" value to the highest timestamp ever seen and assume all issues are solved. That approach can pin the system in the future after a large forward jump and corrupt the business calendar.

## 11. Queues and late-arriving events

A request created before the deadline may sit in a queue until after the deadline. Workers need to know which milestone the contract selects.

### 11.1. Processing-time contract

The worker reads the time at decision time, after acquiring locks, and then checks the window. An old message does not gain the right to bypass the deadline merely because its `createdAt` field shows an earlier time.

This fits when a benefit is only granted if the resource is still valid at processing time.

### 11.2. Pre-deadline receipt-protection contract

If customers must be protected when the system received the request on time, you need:

1. An authoritative ingestion component recording time from the chosen source.
2. A durable record bound to identity, object, intent, and request ID.
3. Protections against tampering, spoofing, reuse, or changing intent after receipt.
4. Maximum allowed late-processing duration and policy when that limit is exceeded.
5. Rules for holding quota or resources while waiting.
6. Validation of state, permissions, and remaining conditions at processing time.

Recording `received_at` before the deadline does not guarantee the resource is still available after the deadline. If the resource was already allocated to someone else, pre-allocation or compensation handling is needed; you cannot double-confirm using an old timestamp.

A header added by an internal gateway is only meaningful if the trusted path strips spoofed external values and the service cannot be called directly to bypass the gateway. For flows requiring durability or strong anti-replay, an appropriate receipt record or evidence is needed, not just a header.

### 11.3. Payment webhooks

A webhook arriving at 10:05 may report a transaction that occurred at 09:59. Whether 09:59 qualifies for a promotion is a business decision depending on the integration contract.

You must authenticate the source, match event and transaction IDs, deduplicate, and check current state. A valid provider timestamp does not automatically authorize changing the price of a finalized order, restoring a revoked hold, or bypassing approval.

## 12. Idempotency and time: committed decisions have their own validity

Suppose an offer ends at 10:00:

1. At 09:59:59, the request is evaluated as valid and commits.
2. The response is lost.
3. At 10:00:02, the customer retries with the same key and parameters.

If the system already recorded the successful outcome, the retry should return that outcome under the idempotency contract. Do not re-run entitlement granting and reject merely because the new clock reading is past the deadline.

Conversely, if the first attempt rolled back and has no committed outcome, the new attempt must check current state and time according to the contract. "Having been sent before the deadline" is not enough to prove acceptance.

Principles:

- Idempotency keys are clearly scoped by tenant, principal, and operation.
- Same key with changed intent must be rejected.
- Result and business side effects are stored atomically.
- Returning an old result must still verify read/access permissions.
- Do not use a key as a free pass to skip deadline checks for a new operation.
- Key retention policy must cover the supported retry window.

Whether a rejection outcome is stored idempotently also needs clarity. For example, a request sent before a campaign starts might be re-evaluated later, or treated as a completed decision. Both behaviors require an explicit contract; do not let an arbitrary error cache decide.

In particular, do not implement extension logic like "on every retry of the request, set expiry to now plus five minutes" without idempotency. Customers can use retries to extend entitlement beyond policy.

## 13. Audits must store the time used to decide

To explain a decision later, store:

~~~text
decision_id
operation_id / idempotency_reference
tenant_id, actor_id, object_id
operation
previous_state, next_state
decision_at
time_source_identifier
policy_id, policy_version
starts_at / ends_at or immutable policy reference
business_zone, business_period if applicable
outcome, reason_code
recorded_at
correlation_id
~~~

Not every field must reside in a single table. What matters is being able to correlate and retrieve them without depending on current policy data that may have been edited.

`decision_at` must be the exact value used in the condition. If you evaluate with the application clock and audit with the database's default `CURRENT_TIMESTAMP`, the two fields may differ in milestone and cause confusion.

`recorded_at` reflects when the record or log was persisted; it is not itself evidence of when the decision occurred. Observability tool timestamps may also reflect log ingestion time.

To reproduce a historical outcome:

~~~text
re-evaluation =
  historical policy/version
  + required historical inputs
  + recorded decision_at
~~~

Do not use current time to "replay" an old decision. Nor should you use the campaign's current end date if that date was modified after the transaction.

Logs and audits need proper access controls; avoid logging authentication secrets or full sensitive request payloads. Time source info and policy version are usually more useful than copying every header.

## 14. When the time source fails or is untrusted

Do not silently fall back from database time to client time or an arbitrary machine clock. Fallback can alter policy without leaving a trace.

Behavior should be defined per operation:

| Operation Type | Handling Approach to Consider |
| --- | --- |
| Granting time-limited offers, entitlements, or quotas | Temporarily reject or enqueue if conditions cannot be verified |
| Confirming usage of an expiring resource | Do not confirm using a time source not accepted by the contract |
| Reading display information | May return stored data with appropriate freshness metadata |
| Revoking based on expiration | Defer revocation if expiration cannot be determined, per resource safety policy |
| Cancelling or reversing by actor intent | Decide per dedicated policy; do not assume every cancellation is harmless |

For example, cancelling a money transfer or cancelling an order after warehouse processing also has time rules and financial impact. There should not be a blanket rule "allow cancellation whenever the time source fails".

If a fallback source is used, clearly specify:

- Trigger conditions and who/what is authorized to switch.
- Acceptable skew bounds.
- Scope of operations permitted to use the fallback source.
- Audit trail of the source switch.
- Reconciliation procedure when the primary source recovers.

If an abnormal clock jump is detected, sensitive decisions can be paused under a prepared policy, alerting and handling the incident. Fixing the clock afterward does not automatically repair already committed business decisions.

## 15. Testing policies and trust boundaries

### 15.1. Boundary testing with a fixed clock

JUnit-style example for the time-window policy above:

~~~java
@Test
void endIsExclusive() {
    Instant start = Instant.parse("2026-11-22T02:00:00Z");
    Instant end = Instant.parse("2026-11-22T03:00:00Z");
    PromotionWindow window = new PromotionWindow(start, end);

    assertFalse(window.allows(start.minusMillis(1)));
    assertTrue(window.allows(start));
    assertTrue(window.allows(end.minusMillis(1)));
    assertFalse(window.allows(end));
    assertFalse(window.allows(end.plusMillis(1)));
}

@Test
void serviceUsesInjectedClock() {
    Instant start = Instant.parse("2026-11-22T02:00:00Z");
    Instant end = Instant.parse("2026-11-22T03:00:00Z");
    Clock fixed = Clock.fixed(end, ZoneOffset.UTC);

    EligibilityService service = new EligibilityService(fixed);

    assertFalse(service.isWithinWindow(
        new PromotionWindow(start, end)
    ));
}
~~~

Examples require appropriate Java Time and JUnit imports when added to a project. They verify the pure rule, not whether the database time-reading adapter uses the right connection or whether transactions lock properly.

For data stored with non-millisecond precision, choose boundary points according to actual precision. Also test invalid inputs such as empty windows or end times before start times.

### 15.2. Logic attack scenario matrix

| Scenario | Invariant or Behavior to Prove |
| --- | --- |
| Client sends `now` before deadline while server is past deadline | Client time is not used to grant entitlement |
| Client changes clock or time zone | Does not alter the authoritative decision time |
| Request starts before deadline, acquires all locks after deadline | Follows the chosen decision-milestone contract |
| Transaction has been running a long time before reading time | Does not confuse transaction start time with current time |
| Two on-time requests for a single-use benefit | At most one benefit is granted |
| Transaction retry after deadlock | Re-reads time and state; does not reuse rolled-back `decision_at` |
| Retry with same key after deadline when first attempt committed | Returns prior outcome; grants no additional benefit |
| Retry after deadline when first attempt did not commit | Evaluates new attempt per contract; does not rely on old submission |
| Same key but changed order or customer | Rejected |
| Client changes business date or time zone to re-claim | Cannot exceed per-period limit |
| Day with daylight saving transition | Day span matches the business calendar |
| Precision truncated or rounded in one processing path | API and worker decide under the same contract |
| Late-arriving event carrying an old timestamp | Does not automatically bypass current state, permissions, or capacity |
| Clock steps backward after hold expired | Does not resurrect terminal state |
| Clock jumps forward and is then corrected | Does not automatically undo committed decisions |
| Primary time source unavailable | Executes defined policy; does not fall back to client |
| Admin endpoint or callback writing state | Does not bypass time and authorization rules |
| Policy modified concurrently | Actual version used can be determined |

### 15.3. Testing real transactions

Use at least two connections when testing lock contention:

~~~text
T1 acquires locks on related data
T2 starts competing request and waits

T1 writes data and commits
T2 acquires the lock
T2 re-reads state, policy, and time
T2 decides and commits or rolls back

Verify final data, quota, idempotency, and outbox
~~~

Use synchronization barriers to control ordering instead of hoping a sleep duration is always long enough. For testing real database time adapters, observe the timestamps returned by the database and arrange scenarios with clear margins; do not rely on test runner clock differences as proof.

Clock-mocking tests must be confined to test environments. Do not expose the ability for customers to arbitrarily change `decision_at` in production for test convenience.

Check not only response codes but also side effects: state, benefit claim counts, quota, audit record counts, and emitted events. A request returning the right error may still have wrongly consumed quota if the transaction was split.

## 16. Implementation patterns prone to vulnerabilities

| Flawed Pattern | Consequence | Remediation |
| --- | --- | --- |
| `request.now < expiresAt` | Client chooses favorable condition | Read authoritative time source |
| Reading time before waiting for locks | Uses stale decision | Acquire all locks, then read decision milestone |
| Using transaction start time for rules needing post-lock time | Accidentally extends window | Choose time API with proper semantics |
| Calling clock in multiple places for the same decision | Condition and audit may differ in milestone | Read once and pass the same value |
| Each service computes date in host time zone | Inconsistent quota resets | Compute period from business configuration |
| Relying solely on cron to close campaigns | Gap before run allows over-limit use | Enforce deadline on every write path |
| Adding custom tolerance only in webhook handler | Rule widened inconsistently | Model a unified policy |
| Trusting event timestamp without anti-replay | Reuse of old evidence | Reconcile ID, intent, state, and idempotency |
| Re-evaluating successful retry using new time | Loses stability of committed outcome | Return recorded idempotent result |
| Resetting flag by host time to grant daily benefits | Duplicate claims on job rerun or clock rollback | Record benefits per period with uniqueness constraint |
| Using `nanoTime` as a DB-persisted deadline | Cannot compare reliably across hosts or restarts | Store absolute deadlines; use `nanoTime` for local intervals |
| Automatically reverting terminal state on clock rollback | Resurrects revoked rights | Block via state machine |

## 17. Pre-implementation design review

A design can be reviewed through these questions:

1. Does this rule use receipt time, decision time, or an external event time?
2. Who has authority to supply that timestamp, and does the data cross any untrusted boundary?
3. Do all APIs, workers, callbacks, and admin operations follow the same contract?
4. Is time read before or after acquiring all required locks?
5. Does the effective window handle the exact end time properly?
6. Where are precision and time zone defined?
7. Can the business date be altered via user-controlled data?
8. How are post-commit retries distinguished from post-rollback retries?
9. If a timestamp is valid but state or resources changed, how does the system handle it?
10. Does the audit have enough data to explain and reproduce historical decisions?
11. When clocks skew or the time source fails, what behavior is specified?
12. Which tests prove users cannot bypass authorization or double-claim by manipulating time?

The time source for business decisions must be designed alongside object-level authorization, state machines, transactions, and idempotency. Choosing the right clock is the first step; protecting the rule requires reading at the right milestone, enforcing at the right boundary, and recording the exact basis of the decision.
