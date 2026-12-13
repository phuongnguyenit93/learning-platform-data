# Expiration boundary: protecting business rule expiration boundaries

## 1. Expiration is an authorization condition

In the **Time Based Rules** chapter, the expiration boundary is the boundary distinguishing an operation that is still permitted from an operation that has lost validity due to time. This can be the deadline to accept a price quote, redeem a promotion, confirm an approval, finalize a hold, or use a temporary permission.

Flaws often appear only within a very narrow window:

- Using inconsistent comparison operators so that the request is still accepted at the exact expiration timestamp.
- Checking before waiting for a lock, then executing after the entitlement has already expired.
- Trusting client-supplied time or having a skewed clock on one application host.
- A worker has not yet transitioned the state to EXPIRED, so the API continues allowing usage.
- Rounding timestamps in a way that extends validity beyond policy.
- Renewal and expiration revocation running concurrently, reviving a terminated entitlement.
- Replaying a successful response and inadvertently performing the business side effect a second time.

These requests may have valid login tokens and well-formed payloads. The issue lies in enforcing the time invariant right at the business decision point.

Running example: a **promotional price quote** for a customer is valid from 10:00 to 10:05. The customer may use that price to create one order within the allowed interval. The server manages the price, quote contents, authorized subject, and expiration time. Each quote may only be accepted once.

The goal of this lesson is to design a rule where every execution path agrees on the question: **at the decision time, is this entitlement still valid?**

## 2. Lock down the time contract before writing code

A statement such as “expires after 5 minutes” is not sufficient for a safe implementation. At least the following points must be specified explicitly:

| Question | Decision for the example |
| --- | --- |
| When does validity begin? | At valid_from |
| Is the end boundary included? | No; expires_at is the first instant that is no longer valid |
| Who issues the deadline? | The server, according to the quote policy |
| Where is time obtained from? | The authoritative time source of the deciding database |
| When is the check evaluated? | After acquiring the necessary locks, immediately before the acceptance decision |
| What is the precision? | One canonical precision chosen and used consistently throughout |
| Is there renewal or a grace period? | Only when explicitly specified by policy, never added implicitly |
| Request arrives before the deadline but is processed after? | Rejected if the decision time has already expired |
| Accepted before the deadline, committed after the deadline? | Still valid under the example's decision-time policy |
| Does a retry after the deadline re-execute the operation? | No; only replay the committed result if idempotency matches |

A policy may choose a different point in time, such as the request arrival time at a trusted gateway. In that case, you must build proof of receipt time, queue controls, replay protection, and bounded processing windows. You cannot implement that policy by trusting a `sentAt` field from the client.

This lesson uses a policy based on **decision time inside the transaction**. Choosing a different policy must be reflected in the business requirements and every enforcing component.

## 3. Half-open validity interval

Convention:

~~~text
valid_from <= decision_time < expires_at
~~~

This is the interval [valid_from, expires_at): inclusive of the start point and exclusive of the end point.

Suppose:

~~~text
valid_from = 2026-11-22T03:00:00.000Z
expires_at = 2026-11-22T03:05:00.000Z
~~~

These instants correspond to 10:00 and 10:05 in the UTC+07:00 timezone in the example.

| decision_time | Time evaluation result |
| --- | --- |
| 02:59:59.999Z | Not yet valid |
| 03:00:00.000Z | Valid |
| 03:04:59.999Z | Valid |
| 03:05:00.000Z | Expired |
| 03:05:00.001Z | Expired |

The values in the table are illustrated with millisecond precision. Systems using a different precision must test the corresponding adjacent points.

A pure function in Java style:

~~~java
static boolean withinWindow(
        Instant decisionTime,
        Instant validFrom,
        Instant expiresAt) {

    return !decisionTime.isBefore(validFrom)
        && decisionTime.isBefore(expiresAt);
}
~~~

Before use, the data must satisfy valid_from < expires_at. Do not treat an empty interval or an inverted range as a valid promotion.

Two common symmetric bugs:

~~~text
Wrong: decision_time <= expires_at
       -> accepts right at the expiration point.

Wrong: treating as expired only when decision_time > expires_at
       -> misses the case where decision_time = expires_at.
~~~

The consistent pair of conditions is:

~~~text
still valid: decision_time < expires_at
expired:     decision_time >= expires_at
~~~

The half-open interval also helps stitch consecutive validity windows together. If window A ends right when window B starts, no single instant belongs to both windows just because both included their endpoints.

## 4. Invariants and state machine

For a price quote, the invariants to protect include:

1. Each quote has one tenant, one authorized subject, and clearly identified contents.
2. valid_from and expires_at are managed by the server; valid_from < expires_at.
3. Only an OPEN quote with sufficient authorization and satisfied conditions may be accepted.
4. The acceptance time satisfies valid_from ≤ accepted_at < expires_at.
5. One quote produces at most one valid acceptance result.
6. Price, currency, and order contents are taken from the server-verified quote version.
7. A quote that is EXPIRED or CANCELLED must not transition back to OPEN automatically.
8. Resending a request does not create a new order or reuse an already consumed entitlement.
9. An expiration job must not cancel an acceptance that has already committed validly.
10. A renewal must not rely on state or expiration read before a concurrent modification.

~~~mermaid
stateDiagram-v2
    [*] --> OPEN: Issued by server
    OPEN --> ACCEPTED: Authorized, matching version, still valid
    OPEN --> EXPIRED: Deadline reached and marked
    OPEN --> CANCELLED: Revoked under granted authority
~~~

The OPEN state does not mean still valid. It only indicates that no terminal state transition has been recorded yet. The API must still check the time.

Conversely, ACCEPTED does not automatically turn into EXPIRED as time passes. In the example, the expiration time limits the opportunity to accept the quote; it does not automatically cancel an order that was validly created. If the product has an order payment deadline, that is a separate rule with its own state and deadline.

We can distinguish:

- **Derived validity:** computed from state, version, permissions, and current time.
- **Stored state:** serves lifecycle orchestration, querying, and auditing.

A worker may update the stored state later than the expiration time. That delay must not extend the usage entitlement.

## 5. Choosing the right decision time

### 5.1. Timestamps that cannot be used interchangeably

A request may pass through these points:

| Point | Meaning |
| --- | --- |
| client_sent_at | Self-reported by the client when sending |
| edge_received_at | Ingress component records the request |
| transaction_started_at | Transaction begins |
| lock_acquired_at | Exclusive access acquired on the data needed for the decision |
| decision_time | Time used to evaluate the business rule |
| committed_at | Transaction result becomes durable |
| downstream_processed_at | Downstream service executes the side effect |

If the policy uses decision_time, do not substitute client_sent_at, transaction_started_at, or a time read before waiting for a lock.

Example:

~~~text
10:04:59.900  Request starts, application reads "not yet expired".
10:04:59.950  Request waits for a lock held by another transaction.
10:05:00.200  Acquires lock on the quote.
10:05:00.210  Application creates order based on the stale check result.
~~~

This request must be rejected under this lesson's policy. The “not yet expired” information at 10:04:59.900 no longer proves the condition holds at the decision time.

### 5.2. Checking after acquiring all protected data

A suitable sequence:

~~~text
authenticate
-> enter transaction
-> handle idempotency
-> acquire required locks
-> re-read state and version
-> check authorization, contents, approval conditions
-> obtain decision_time from the authoritative source
-> check time window
-> write business result
-> commit
~~~

If condition verification requires network calls, handle them beforehand using a separate protocol and re-verify the evidence inside the transaction. Do not hold a lock on the quote while waiting for an external service to respond.

If multiple policy rows need protection, they must also participate in the locking or version-checking protocol. Do not read a condition that can be revoked concurrently and assume it remains immutable until commit.

### 5.3. Decided before the deadline and committed after the deadline

Example:

~~~text
10:04:59.999  Locks acquired, check passes, accepted_at written.
10:05:00.003  Commit succeeds.
~~~

Under this lesson's contract, this is a valid acceptance because accepted_at is the decision_time before the deadline. Do not label it “late acceptance” merely by looking at the HTTP response timestamp.

If the business requires the side effect to finish before the deadline, a pre-commit check does not prove that requirement. You must design appropriate execution boundaries and enforce controls where the side effect occurs. Writing accepted_at = a pre-deadline timestamp does not make an actual side effect occurring after the deadline happen before the deadline.

Similarly, whether a long-running task started while the entitlement was valid may continue after expiration must be specified separately. “Permitted to start” and “permitted to continue using the resource” are two different entitlements.

## 6. Time sources and clock assumptions

### 6.1. The client does not decide the business clock

Do not accept now, acceptedAt, or expiresAt from the request as the basis for granting access. A client can alter its clock, replay an old request, or tamper with payload fields.

If the client sends a quote code, the server must look up the quote or verify suitably signed evidence. A signature protects data from tampering; whether it is still valid must still be evaluated by the server against the policy's time source.

A countdown timer in the UI only supports user experience. When the UI shows one second remaining but the transaction decides after the deadline, the correct result is still expired.

### 6.2. Use one authoritative source within the consistency domain

For example, choose time from the database making the write decision for the quote. Every instance must follow that choice.

Distinguish between:

- Transaction start time.
- Statement start time.
- Actual wall clock at the moment the expression is evaluated.

Database engines may provide functions with different semantics. Do not assume an expression named “current time” returns actual time after waiting on a lock. The data access layer must choose and verify the exact semantics of the database engine in use.

A possible abstraction:

~~~java
interface DecisionTimeSource {
    Instant nowAfterLocks(Connection connection);
}
~~~

The method name expresses the contract to implement; it is not a standard JDBC API. In integration tests, you must prove the returned time is not pinned to when the transaction started.

### 6.3. UTC does not replace clock synchronization

Using UTC provides a uniform representation of the same instant. It does not automatically make two machines have the same time.

Two machines both using UTC that differ by a few seconds can still make different decisions near the deadline. You must operate a reliable time source, monitor drift/skew, and define the response when reliability is lost.

If a clock steps backward, comparing time alone can make an OPEN record appear valid again. A durably persisted EXPIRED state helps prevent reopening that record, but does not solve all clock skew issues for records not yet marked.

Do not add a post-deadline acceptance buffer merely to mask clock bugs. If a safety margin is needed, specify explicitly how it makes decisions more conservative and how it affects user entitlements.

### 6.4. Monotonic clocks serve a different purpose

In Java, internal duration measurements using a monotonic source are suitable for measuring timeouts or latency within a single process. It does not provide a business timestamp that can be stored and compared across multiple machines.

Do not store a value like System.nanoTime() as expires_at, and do not send it to another machine to compare against epoch time.

Separate:

- Business deadline: an absolute instant from the authoritative source.
- Request timeout, lock wait time, and backoff: technical processing budgets.

A request that has not timed out does not mean the quote is still valid.

## 7. Precision, rounding, and time zones

### 7.1. Timestamps must have a canonical representation

An application might receive an Instant with nanosecond precision, store it in the DB at microsecond precision, and return JSON in milliseconds. Without a convention, three places may be comparing three different deadlines.

Decide on:

1. Supported business precision.
2. Deadline normalization rule at issuance.
3. How the driver and time column store values.
4. The canonical value used for signing, API responses, comparisons, and auditing.

For example, if the system publishes deadlines in milliseconds, store and use that same canonical deadline. Do not sign a timestamp with more fractional digits and then store a differently rounded value.

Dangerous bug:

~~~text
expires_at = 10:05:00.500
actual now = 10:05:00.900

Application truncates only now to seconds:
now used for check = 10:05:00.000

Wrong result: concludes now < expires_at.
~~~

Do not truncate only the current time to a lower precision than the deadline. If normalization can change entitlement at the boundary, it must be defined and tested as part of the policy.

Do not use floating-point numbers for epoch time and compare decimal digits intuitively. Choose a proper temporal type or an agreed integer time unit.

### 7.2. Duration differs from local calendar rules

“Expires after 24 hours” can be modeled as a Duration from the issuance instant. “Expires at end of day in the event's local time” requires a specific time zone and calendar rule.

For calendar rules, the server must determine the date, time zone, and how to handle non-existent or ambiguous local times in regions with seasonal time changes (DST), then convert to a canonical instant.

Do not use time strings missing an offset or timezone when that makes the deadline ambiguous. Do not let the deployment host's timezone silently change the meaning of a deadline.

For end of day, you can represent it as **the start of the next day as an exclusive endpoint** instead of inventing “23:59:59.999” and assuming that is the system's finest precision.

## 8. Atomic enforcement with business data

### 8.1. Data that must be bound to a time-limited entitlement

A `price_quote` record may contain:

| Field | Role |
| --- | --- |
| tenant_id, quote_id | Object identifier and scope |
| subject_id | Authorized subject |
| state | OPEN, ACCEPTED, EXPIRED, or CANCELLED |
| valid_from, expires_at | Canonical validity window |
| version | Content and policy version to check |
| amount_minor, currency | Server-determined price |
| items_digest | Identifier of the quoted item contents |
| accepted_at, accepted_order_id | Evidence of the acceptance outcome |

Appropriate constraints are needed such as valid_from < expires_at, valid state values, and no multiple orders using the same quote. A unique key on tenant and quote_id in the orders relation is an additional layer protecting the single-use invariant.

If the client changes the item list, quantity, subject, or conditions that alter the price, do not continue using the old quote just because expires_at has not arrived. The expiration time does not replace verification of approved contents.

### 8.2. Conditional update

After acquiring locks on the quote row and related rows, the application obtains a fresh decision_time. Illustrative statement:

~~~sql
UPDATE price_quote
SET state = 'ACCEPTED',
    accepted_at = :decision_time,
    accepted_order_id = :order_id,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND quote_id = :quote_id
  AND subject_id = :authorized_subject_id
  AND state = 'OPEN'
  AND version = :expected_version
  AND valid_from <= :decision_time
  AND :decision_time < expires_at;
~~~

Only when exactly one row is affected may execution proceed to create the order from the verified quote data. Updating the quote, creating the order, and recording the idempotency result must be in the same transaction. If order creation fails, roll back marking ACCEPTED as well.

Do not treat “0 rows updated” as success. The cause may be expiration, version mismatch, wrong state, or wrong subject; read and classify under an appropriate consistency mechanism while avoiding leaking out-of-scope objects.

The SQL statement uses a single decision_time parameter for the entire decision. If different places in the statement or across multiple statements fetch different `now` values, the boundary can become difficult to explain and audit.

### 8.3. Java pseudocode for a complete flow

This is an illustrative structure; tx, idem, quotes, orders, and timeSource are application abstractions.

~~~java
AcceptResult acceptQuote(AuthContext auth, AcceptCommand cmd) {
    Subject subject = authorization.resolveSubject(auth, cmd.subjectId());
    String fingerprint = fingerprint(
        subject.id(), cmd.quoteId(), cmd.quoteVersion()
    );

    return tx.required(connection -> {
        IdempotencyDecision key = idem.acquire(
            connection, auth, "ACCEPT_QUOTE",
            cmd.idempotencyKey(), fingerprint
        );

        if (key.hasResult()) {
            authorization.checkResultAccess(auth, key.originalResult());
            return key.originalResult();
        }

        Quote quote = quotes.lock(
            connection, auth.tenantId(), cmd.quoteId()
        );

        authorization.checkAcceptPermission(connection, auth, subject, quote);
        quote.requireVersion(cmd.quoteVersion());
        quote.requireOpen();
        policy.checkContentsAndApproval(connection, quote);

        Instant t = timeSource.nowAfterLocks(connection);

        if (t.isBefore(quote.validFrom())) {
            return idem.complete(
                connection, key, AcceptResult.notYetValid()
            );
        }

        if (!t.isBefore(quote.expiresAt())) {
            quotes.markExpired(connection, quote);
            return idem.complete(
                connection, key, AcceptResult.expired()
            );
        }

        String orderId = ids.newOrderId();
        quotes.acceptExactlyOnce(connection, quote, orderId, t);
        orders.createFromVerifiedQuote(connection, orderId, quote);

        return idem.complete(
            connection, key, AcceptResult.accepted(orderId, t)
        );
    });
}
~~~

Conditions for the example to hold:

- All related data access uses the same connection and transaction.
- tx.required returns the result outside only after a successful commit.
- quotes.acceptExactlyOnce checks the updated row count; conflicts cause rollback.
- Order price and contents are taken from the verified quote, not from client-submitted prices.
- Permissions and approval conditions that can change must be protected under the application's concurrency protocol.
- An expiration outcome is a business value so the transaction can commit EXPIRED, rather than a default exception that rolls back marking it expired.
- The example stores some rejection results in idempotency as well. Retrying with the same key replays the original result; trying a new business attempt after a valid change must follow the corresponding API contract.
- Technical errors or invariant violations must roll back, never be converted into a success outcome.

Only after the service returns the committed result does the HTTP layer map it to a response. Avoid confusing “returning a business error” with “forcing rollback of every change”, especially when expiration needs to be recorded.

## 9. Expiration workers and concurrent renewals

### 9.1. Workers do not decide usage entitlement on behalf of the API

A worker typically scans candidates:

~~~sql
SELECT tenant_id, quote_id, version
FROM price_quote
WHERE state = 'OPEN'
  AND expires_at <= :scan_time;
~~~

That list may become stale before the worker processes it. For each candidate, it must:

1. Start a transaction.
2. Acquire locks using the same protocol as the acceptance and renewal APIs.
3. Re-read state, version, and expires_at.
4. Obtain the current decision_time after acquiring the locks.
5. Transition OPEN → EXPIRED only if the current deadline has arrived.
6. Commit before publishing the processing outcome.

Illustrative conditional update:

~~~sql
UPDATE price_quote
SET state = 'EXPIRED',
    version = version + 1
WHERE tenant_id = :tenant_id
  AND quote_id = :quote_id
  AND state = 'OPEN'
  AND version = :locked_version
  AND expires_at <= :decision_time;
~~~

locked_version must be the version just read under the lock, not the stale value from scan time. If the application uses optimistic updates instead of locks, it must check for conflicts and re-read according to the designed protocol.

If the API has already accepted the quote earlier, state is no longer OPEN and the worker must not change ACCEPTED to EXPIRED. Two workers processing concurrently must produce at most one effective state transition.

If the worker is stopped for an hour, overdue quotes must still be rejected immediately by the API via the time predicate. Do not depend on a cron schedule to enforce authorization conditions.

### 9.2. Renewal is a separate business permission

A safe renewal flow must verify:

- The actor has permission to renew for this subject and quote.
- The quote is still OPEN.
- At the decision time, the quote has not expired.
- The version matches the content allowed to be renewed.
- The renewal count and maximum deadline have not exceeded policy.
- The new deadline is computed by the server and is genuinely valid.

Changing expires_at and incrementing version must happen in the same transaction. If there are tokens or documents signed against the version, the corresponding evidence must be re-issued.

Do not use a renewal endpoint as a way to transition EXPIRED → OPEN. If the product allows re-issuing a quote after expiration, that must be a new decision: re-verify price, contents, permissions, and approval conditions.

Setting the new deadline to now + TTL on every ping can create an infinitely lived entitlement. An absolute cap relative to issuance or campaign time helps block that abuse.

### 9.3. Racing scenarios must have clear outcomes

| Decision order | Outcome |
| --- | --- |
| Renewal acquires lock before deadline, writes new deadline, and commits | Subsequent worker must use the new deadline |
| Worker acquires lock when deadline has arrived, commits EXPIRED | Subsequent renewal is rejected |
| Renewal request arrives before deadline but waits for lock until after deadline | Rejected under the decision-time policy |
| Acceptance committed as ACCEPTED | Neither renew nor expire-revoke that quote anymore |

All write paths must use the same lock ordering for shared rows. If one endpoint locks quote first while a worker locks a related resource first in reverse order, deadlock risk increases. Retry logic must re-run the entire transaction with a new decision_time, never reusing the time check result from the rolled-back attempt.

## 10. Retries and idempotency at the expiration boundary

### 10.1. Replaying a result is not accepting again

Suppose on the first attempt:

~~~text
10:04:59.980  Accept quote and create order O1.
10:04:59.990  Commit succeeds.
10:05:00.100  Client loses response, resends with the same key.
~~~

The system should return the recorded O1 result. Do not create O2; and do not repudiate a valid acceptance merely because the replay time is past expires_at.

The second call is asking for the outcome of the prior decision, not requesting a new decision. Therefore:

- Idempotency handling must be able to recognize the committed result before re-executing the operation.
- The key must be scoped to tenant, actor, operation type, and content fingerprint.
- Same key with a different quote, subject, or version must be rejected as a conflict.
- Only someone authorized to read the result may receive the replayed content.

If the first transaction rolled back or has not committed, do not replay a success result that does not durably exist.

### 10.2. Each replayed result has an explicit scope

A response “created order O1” is not a token for all future operations. The order may have its own states or deadlines. A new endpoint must still check current permissions and the time rules applicable to that action.

If the system stores a “not yet valid” or “expired” result for a key, retrying with the same key replays that result per contract. After the quote is validly modified, a new business attempt must be clearly distinguished. Changing the key must not bypass the single-acceptance constraint for the same quote.

### 10.3. Retries after concurrency errors must fetch fresh time

Example:

1. Transaction A evaluates at 10:04:59.900.
2. A is aborted due to deadlock.
3. Application retries at 10:05:00.100.

The first attempt did not commit, so it created no accepted entitlement. The retry must fetch a fresh time and be rejected if expired. Do not keep the previous attempt's decision_time variable outside the retry loop and reuse it.

Idempotency retention duration must also match the supported retry window. Deleting records too early can cause a late request to be treated as a new attempt; the single-use quote constraint must still protect the data even after idempotency records are cleaned up.

## 11. Caching, tokens, and data cleanup

### 11.1. Cache is not the final decision authority

A cache may hold an OPEN quote before it expires or is revoked. Cache TTL mainly decides when the system should drop a copy; it does not replace authorization checks.

For state-changing operations such as accepting a quote:

- Do not read only from cache or a potentially lagging replica to conclude validity.
- Re-verify at the write decision point with an appropriate consistency mechanism.
- Always check expires_at; do not wait for the key to disappear from cache.
- If a cache serves display, the response can carry the canonical deadline so the UI can update itself.

When a cache or database physically deletes a record may be later than the deadline. The continued existence of a record does not prove the entitlement is still valid.

### 11.2. Signed tokens still need proper semantics

A quote token can bind quote_id, tenant, subject, version, contents, and expires_at. The server must verify the signature along with usage conditions per policy.

Issues a signature does not solve by itself:

- Valid token that has already expired.
- Token belonging to a different tenant or subject.
- Quote that has been revoked.
- Token for an old version after the quote's price or deadline changed.
- Valid token reused repeatedly to create multiple orders.

If immediate revocation, single use, or current-version verification is required, the design usually needs server-side state or an equivalent mechanism. A signed token alone does not record consumption.

Do not let a deadline inside a token override the current deadline of the stored record. It must be clearly specified which version the token evidences and which source is authoritative when data differs.

### 11.3. Expiration differs from retention expiration

An expired quote may need to be kept for auditing, reconciliation, or retry resolution. Idempotency records and related events also have their own retention periods.

Separate at least:

- valid_from: start of usability.
- expires_at: end of entitlement to perform the operation.
- retention deadline: when data becomes eligible for cleanup under retention policy.

Do not immediately delete all evidence at expires_at if doing so destroys the ability to recognize retries or investigate past decisions.

## 12. Asynchronous messages and late-arriving evidence

### 12.1. event_time differs from processing_time

A callback may say “approved at 10:04:59” yet reach the system only at 10:05:02.

There are two types of policies:

| Policy | What must be proven |
| --- | --- |
| Decide at system processing time | Current decision_time is still within the validity window |
| Recognize an event that occurred before the deadline | Trusted event_time source, content binding, late-acceptance conditions, and replay protection |

A callback signature only verifies origin and integrity per protocol; it does not by itself decide whether the product accepts late-arriving messages.

Under this lesson's policy, a callback arriving after the deadline must not silently set accepted_at to the past to bypass the predicate. If the business chooses to honor a pre-deadline event, it must explicitly model that evidence and business timestamp rather than altering timestamps to pass the check.

A past timestamp self-submitted by the client is not valid evidence.

### 12.2. Outcomes decided before the deadline may be processed later

If a transaction validly accepted and wrote an outbox entry before the deadline, a consumer processing the outbox after the deadline is executing the consequence of an already recorded decision.

The consumer must:

- Validate the event and map it to the committed decision.
- Deduplicate processing by event or business identifier.
- Never create an additional acceptance decision.
- Check separate current conditions if the side effect also depends on newer state.

For example, sending a confirmation email after the deadline does not make a pre-deadline acceptance invalid. Conversely, granting a new usage entitlement after the deadline must not be disguised as replaying an email or reprocessing a callback.

Outbox helps link local decisions with message publishing; it does not guarantee the receiving service executes the side effect only once. The receiver still needs idempotency or an equivalent mechanism.

## 13. Grace periods and rules that easily extend entitlements unintentionally

### 13.1. Grace periods must be an explicit policy in the system

If there is a grace period G, define a single effective deadline:

~~~text
effective_expires_at = nominal_expires_at + G
valid when valid_from <= t < effective_expires_at
~~~

G is server-managed, bounded, and tied to a policy version. If grace depends on the actor or special cases, eligibility for grace must be checked and the basis recorded.

Do not let the API use nominal_expires_at, the worker use effective_expires_at, and the UI display a third time. All components must share the same definition.

A grace period should not be a few seconds sprinkled in code to make tests stop failing. It genuinely extends a business entitlement and can affect pricing, priority, or resources.

### 13.2. Bound TTLs and check arithmetic

When issuing or renewing:

- Reject negative durations, zero durations, or durations exceeding policy limits.
- Check that time addition does not overflow or exceed the supported range.
- Disallow deadlines past a campaign end time if policy forbids it.
- Compute one canonical deadline and store it, rather than recomputing on every read.
- Do not let the client pick a huge value by flipping units from seconds to milliseconds or vice versa.

An API receiving a technical timeout must not use that field directly as a business TTL.

### 13.3. Special privileges must leave a trail

If post-deadline exception approvals are supported, there should be a dedicated administrative operation with conditions, approver, and reason. Do not put a `force = true` flag in a public API that bypasses all checks.

Exceptions may require issuing a new quote or a new approval version. Altering accepted_at to before the deadline destroys log integrity and obscures the real exception decision.

## 14. Boundary testing and attack scenarios

### 14.1. Testing the time-window function

Java example using JUnit, assuming `withinWindow` is the function from section 3:

~~~java
@Test
void expirationBoundaryIsExclusive() {
    Instant start = Instant.parse("2026-11-22T03:00:00Z");
    Instant end = Instant.parse("2026-11-22T03:05:00Z");

    assertFalse(withinWindow(start.minusMillis(1), start, end));
    assertTrue(withinWindow(start, start, end));
    assertTrue(withinWindow(end.minusMillis(1), start, end));
    assertFalse(withinWindow(end, start, end));
    assertFalse(withinWindow(end.plusMillis(1), start, end));
}
~~~

This is only a unit test of the predicate. It does not prove the transaction reads the right time, idempotency is correct, or workers do not race incorrectly.

The one-millisecond offset in the example should be replaced by the unit matching the system's canonical precision. You must also test the parse, DB write, and read-back path to confirm the deadline does not change outside normalization rules.

### 14.2. Business test matrix

| Scenario | How to create the condition | Outcome to prove |
| --- | --- | --- |
| Before valid_from | Decide immediately before start point | No order created |
| Exactly at valid_from | Decide equal to start point | May accept if other conditions pass |
| Immediately before expires_at | Use instant one canonical unit smaller | May accept |
| Exactly at expires_at | Two instants equal | Rejected as expired |
| Immediately after expires_at | Greater by one canonical unit | Rejected |
| Waiting for lock past deadline | Block request before acquiring lock | Read fresh time and reject |
| Transaction starts before deadline | Acquire lock after deadline | Do not use transaction start time |
| Decide before deadline, commit after | Controlled commit delay | Follows the decision-time contract |
| Two acceptance requests | Two connections both use one quote | At most one valid order |
| Retry after lost response | Commit then drop connection, resend same key | Same order, no new side effect |
| Retry after rollback | Abort first attempt, retry after deadline | Read fresh time and reject |
| Same key different version | Change version under the same key | Rejected as conflict |
| Worker runs late | Do not run worker after deadline | API still rejects |
| Repeated worker runs | Two workers process the same quote | No double transition or duplicate side effect |
| Renewal racing worker | Renew before worker acquires lock | Worker re-reads the new deadline |
| Renewing already expired | Still OPEN but time has passed | Do not revive the quote |
| Acceptance racing expiration | Coordinate two transactions | One valid terminal outcome |
| Client tampers with time | Send `now` or `sentAt` in the past | Does not affect decision time source |
| Wrong subject or tenant | Use another user's quote code | Rejected per object authorization |
| Change price or items | Keep deadline, alter request contents | Do not apply quote to different contents |
| Old-version token | Renew or modify quote then use old token | Handled per version rules, does not overwrite canonical data |
| Cache still shows OPEN | Use stale copy after deadline | Write path still rejects |
| Late-arriving callback | event_time before deadline, processed after | Follows published policy, no silent backdating |
| Differing precisions | Pass through JSON, driver, and DB | Does not extend entitlement beyond canonical deadline |
| Local calendar boundary | Date with an offset change in the applicable timezone | Converts accurately to the specified instant |
| Overflowing deadline | TTL too large or wrong unit | Rejected on issuance or renewal |

### 14.3. Coordinating concurrency tests

Use the target database engine and multiple real connections for locking scenarios. One way to structure it:

1. Transaction A holds the quote lock.
2. Transaction B starts before the deadline and blocks at lock acquisition.
3. Advance the test time source or real clock so B acquires the lock after the deadline.
4. Release A so B proceeds.
5. Verify B uses post-lock time and creates no order.

Integration tests against the real DB time source must also verify the semantics of the time-reading function. Merely mocking `timeSource` to return an expected value will not catch an implementation that uses transaction start time.

Do not rely solely on random sleeps. Use barriers, latches, or coordination mechanisms to prove the exact contention point was hit. If an integration test must wait on a real clock, observe and assert the relevant timestamps rather than guessing with sleep durations.

After each scenario, verify committed data:

- At most one order is attached to the quote.
- accepted_at lies within the validity window of the version used.
- An ACCEPTED quote is not overwritten to EXPIRED by a worker.
- A rejected quote has no half-created order.
- Idempotency points to the exact committed result.
- Version and deadline changes have proper audit trails.

## 15. Observing decisions near the deadline

Useful audit logs should capture:

- Tenant, quote_id, actor, and subject per log access controls.
- Decided state and version.
- valid_from, expires_at, and decision_time in canonical representation.
- Outcome, reason code, and order_id if present.
- Appropriate request, idempotency, and transaction correlation info.
- Indicators of replay, renewal, or approved exception.

You can measure `decision_time − expires_at` to see whether rejections cluster near the boundary or show signs of attempting to use long-expired entitlements. This metric must be interpreted alongside state and the time contract, not substituted with HTTP response time.

Operational metrics can include:

- Rates of expired, not-yet-valid, and version-mismatch rejections.
- Count of requests that waited on locks past the deadline.
- Worker lag in marking expirations.
- Rates of retries, idempotency replays, and key conflicts.
- Clock skew or unreliable time-source status.
- Counts of renewals and exceptions by policy group.

Do not log tokens, secret signatures, or sensitive payment data. Avoid using individual `quote_id` or `subject_id` values as high-cardinality metric labels.

If a user reports “I clicked before time ran out”, the audit must help distinguish when the client clicked, when the request arrived, and when the system decided. Error messaging should fit the product contract, such as offering the option to request a new quote if policy permits.

## 16. Self-analyzing a timeline

Quote Q has deadline 10:05:00.000, state OPEN, version 7. Policy uses decision time after acquiring locks.

| Scenario | Conclusion |
| --- | --- |
| A sends at 10:04:59.800, acquires lock and decides at 10:05:00.010 | Expired; send time does not rescue the entitlement |
| B decides at 10:04:59.990, commits at 10:05:00.020 | Valid under this lesson's policy |
| C successfully created an order before deadline, retries same key at 10:05:02 | Returns old result, creates no new order |
| D sees Q still OPEN at 10:05:10 because the worker stopped | Still expired; OPEN is not enough |
| E validly renews before deadline to version 8, then a new request uses version 7 | Cannot use old version to bypass current checks |
| F sends a callback with an old timestamp after the deadline | Do not backdate accepted_at; apply the event-ingestion policy |

If these cases cannot be explained consistently by a short set of rules, the system may be using multiple conflicting definitions of expiration.

## 17. Implementation checklist

- Does the validity window explicitly specify an inclusive start and an exclusive end?
- Do all execution paths treat exactly `expires_at` as expired?
- Are deadlines server-issued and bound to the right tenant, subject, contents, and version?
- Which time source is authoritative and is it reliable?
- Is `decision_time` obtained after acquiring all required locks rather than at request start?
- Does the time-fetching function implementation preserve the right semantics after lock waits?
- Is precision consistent across application, DB, tokens, and APIs?
- Is the OPEN state checked together with time rather than relied on alone?
- Do the decision, order creation, and idempotency share the same commit boundary?
- Do retries after rollback fetch fresh time?
- Do renewals and workers re-read current data under the same concurrency protocol?
- Does replaying a successful result avoid creating additional side effects?
- Are caches, data cleanup, and late callbacks prevented from inadvertently extending entitlements?
- Are grace periods or exceptions explicitly defined, access-controlled, and audited?
- Do tests cover before-boundary, on-boundary, after-boundary, and lock-waits-across-boundary cases?

The expiration boundary is protected when any decision can point clearly to which entitlement, which version, which time source, and which instant were used. That same definition must continue to hold when requests run concurrently, workers lag, clocks differ in precision, and users attempt to replay operations.
