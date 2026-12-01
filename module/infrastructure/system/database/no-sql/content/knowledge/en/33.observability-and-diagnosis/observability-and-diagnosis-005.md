# Monitoring Timeouts, Retries, Conditional Errors, and Unknown Write Outcomes

## 1. Does a Timed-Out Write Mean Failure or Success?

Suppose a Java application uses NoSQL to create an order:

~~~text
t0 Client sends CreateOrder(operationId=OP-101, orderId=O101).
t1 NoSQL receives the request, validates conditions, and commits the record.
t2 The "success" response is lost due to a dropped connection.
t3 Java driver throws a timeout.
t4 Application logs "CreateOrder failed", then retries with orderId=O102.
t5 NoSQL persists O102 as well.
~~~

From the **client**'s perspective, the first request timed out. From **storage**'s perspective, O101 already committed. From the **business** perspective, one click of the create-order button produced two orders.

If a system only counts HTTP 500s or driver timeouts, nobody knows which requests actually caused side effects. If it only tracks server-side "write success", it fails to see clients receiving errors and retrying. That is why you must observe **logical outcomes**, **each network attempt**, and **verifiable vs. unverified commit state**.

This lesson belongs to **Database No SQL**, chapter **Observability and Diagnosis**. Its focus is monitoring and handling four signals that are often wrongly conflated: **timeouts**, **retries**, **conditional errors**, and **unknown write outcomes**.

### Objectives

After this lesson, you will be able to:

1. Distinguish pre-send failures, in-flight send failures, post-commit timeouts, and backend-confirmed rejections.
2. Define logical operation, request attempt, retry, accepted write, committed write, and unknown outcome.
3. Design metrics with the **right denominator**, never confusing attempt counts with business actions.
4. Classify conditional conflicts into expected contention, business data errors, or abnormal contention.
5. Monitor retry amplification, backoff, deadlines, and the impact of retry storms on NoSQL.
6. Use idempotency, operation status, versioning, unique claims, and reconciliation to resolve unknown commits.
7. Design diagnostic logs, traces, metrics, dashboards, alerts, and runbooks.
8. Apply these patterns across MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, and CDC/outbox architectures.
9. Run tests for network faults, delayed ACKs, response loss, and fault injection without misinterpreting timeouts as rollbacks.

## 2. Vocabulary That Must Be Used Precisely

| Term | Definition in this lesson | What cannot be inferred immediately |
|---|---|---|
| Logical operation | One business intent, e.g., create Order O101 | Does not necessarily correspond to one network call |
| Attempt | One request transmission sent to driver/backend | Does not necessarily create a new side effect |
| Retry | Another attempt continuing the same logical operation | Not automatically idempotent |
| Timeout | A wait deadline expired | Does not by itself prove commit failure |
| Conditional failure | A condition/constraint unmet per deterministic response | Not necessarily a system error |
| Definite rejection | Backend confirms mutation was not applied per contract | Does not cover all timeouts |
| Known committed | Evidence of commit under durability/consistency contract | Does not guarantee every replica/index reflects it |
| Unknown outcome | Insufficient evidence on whether mutation committed | Does not mean FAILED |
| Reconciliation | Verifying state from an authoritative source after ambiguous outcome | Not a blind retry |
| Idempotency key | Stable identifier for the same logical intention | Does not replace a unique business key |

### 2.1. One Business Operation Can Spawn Multiple Requests

~~~text
POST /orders
  -> check idempotency claim
  -> conditional insert Order
  -> append outbox entry
  -> query operation status after timeout
~~~

Never count these four requests as four orders. Depending on transaction design, a single business operation may require multiple DB calls and attempts.

### 2.2. Backend "Success" Must Specify Guarantee Level

Success at one write-acknowledgment level does not automatically mean:

- Replicated to every Region.
- Visible through secondary indexes.
- Durable across every failure mode.
- Downstream side effects completed.

Logs and SLOs must align with actual acknowledgment and transaction semantics.

### 2.3. HTTP Errors and Database Errors Do Not Map One-to-One

A backend conditional failure might map to HTTP 409. A backend timeout might return HTTP 503, 504, or `PENDING`/`UNKNOWN` depending on protocol. Never rely solely on HTTP status when investigating storage behavior.

## 3. Diagram of a Write and Its Break Points

~~~mermaid
sequenceDiagram
    participant C as Java Client
    participant N as Network
    participant DB as NoSQL Authority
    C->>N: Send write attempt #1
    N->>DB: Request bytes
    DB->>DB: Validate condition, apply and commit
    DB-->>N: ACK success
    Note over N: ACK lost / connection dropped
    N--xC: Client deadline exceeded
    C->>DB: Lookup operationId on authoritative path
    DB-->>C: COMMITTED, revision 8
    Note over C: Return previous result, avoid duplicate creation
~~~

### 3.1. Failure Before Request Dispatch

For example, input validation rejects before calling the database. You can conclude the mutation was **not sent along this path**, though background workflows must still be considered.

### 3.2. Failure Before the Backend Receives the Full Request

If the client is certain the socket never opened or bytes were never transmitted, retrying may be safer. However, many network exceptions lack such strong proof; record *not sent* only when the driver/application actually knows.

### 3.3. Failure During Backend Processing

The backend may not have applied the mutation yet, may have partially applied within transaction bounds, or may have committed. Clients must never conclude failure from elapsed wait time alone.

### 3.4. Response Loss After Commit

This is the most critical case of **unknown write outcome**. A non-idempotent retry can create duplicate orders, double-charge payments, or double-increment counters.

### 3.5. Backend Returns Explicit Conditional Rejection

For instance, DynamoDB returns `ConditionalCheckFailedException` on a conditional `PutItem`. Per contract, this request did not write the item in that conditional step. Still, it **does not by itself prove** whether a prior attempt committed for the same `operationId`.

### 3.6. Failure After Successful ACK

Even after the source write is confirmed, cache invalidation or event publishing may fail. Track that as a separate downstream projection state rather than arbitrarily flipping the source commit metric to "failed".

## 4. State Machine for a Logical Write

A useful state machine:

~~~mermaid
flowchart TD
    A["RECEIVED"] --> B["IN_PROGRESS"]
    B --> C["COMMITTED"]
    B --> D["DEFINITELY_REJECTED"]
    B --> E["UNKNOWN_OUTCOME"]
    E --> F["RECONCILING"]
    F --> C
    F --> D
    F --> G["UNRESOLVED"]
    G --> F
~~~

### 4.1. `COMMITTED`

Evidence confirms the origin persisted the result for the same `operationId` under the defined transaction/consistency contract.

### 4.2. `DEFINITELY_REJECTED`

Blocked before commit by deterministic validation or condition checks. Use this state only when there is proof the request was rejected and no prior attempt left an unknown outcome.

### 4.3. `UNKNOWN_OUTCOME`

The client lacks sufficient evidence; never transition straight to `FAILED` merely because waiting took too long.

### 4.4. `UNRESOLVED`

After bounded reconciliation attempts or a business deadline, the outcome remains undecided. Manual intervention or continued background checks may be needed; never guess committed or failed.

### 4.5. `FAILED` Is Not a Single State

If a system retains `FAILED`, define it clearly: failed before submission, definite business rejection, or failed response delivery. These three differ fundamentally in retry safety and duplicate side-effect risk.

### 4.6. APIs Should Preserve Ambiguity When Ambiguity Exists

An API can return the `operationId` with a processing/unknown status and expose a status-check endpoint. Not every API needs the exact same HTTP code, but **never claim "nothing happened" before the backend proves it**.

## 5. Timeouts Come in Many Types

| Timeout | Touchpoint | What to monitor |
|---|---|---|
| Connect timeout | Opening TCP/TLS connection | Was the attempt even sent? |
| Socket/read timeout | Reading response from connection | Backend may already have processed |
| Server selection/discovery timeout | Locating node/coordinator | Was the request dispatched? |
| Driver per-attempt timeout | One RPC/statement | Attempt count and retry budget |
| End-to-end request deadline | Entire API/business operation | Remaining budget to retry/reconcile |
| Queue/acquire timeout | Waiting for connection or thread | Backend may not have been called |
| Transaction deadline | Transaction expiry | Specific commit/abort semantics |
| Upstream HTTP timeout | Caller calling service | Service may still continue executing |

### 5.1. Distinguish Configured Timeout From Observed Timeout

A 1-second configured timeout does not mean the backend spent 1 second processing. It can include queuing, connection acquisition, network, serialization, and server execution.

### 5.2. Cancellation Does Not Guarantee Rollback

Java `CompletableFuture.cancel(true)`, closing an HTTP connection, or caller timeout does not automatically tell the database to abort and roll back a write. Know the protocol and check origin state.

### 5.3. Per-Attempt Timeout Shorter Than Business Deadline

Example:

~~~text
API deadline:         3,000 ms
First DB attempt:      700 ms
Backoff with jitter:   100 ms
Second attempt:        700 ms
Reconciliation budget: 800 ms
Response budget:       remainder
~~~

This is illustrative; real budgets must account for network, queuing, serialization, retry caps, and minimum time for status lookup.

### 5.4. Do Not Auto-Classify Timeouts as Retryable

A timeout on an **idempotent GET** can be retried within budget. A timeout on a **non-idempotent write** requires analyzing side-effect risk before retrying.

## 6. Classify Failures Before Recording Metrics

A potential taxonomy:

~~~text
REQUEST_VALIDATION_ERROR
AUTHENTICATION_OR_AUTHORIZATION_DENIED
CONDITIONAL_CONFLICT_EXPECTED
CONDITIONAL_CONFLICT_UNEXPECTED
THROTTLED
BACKEND_UNAVAILABLE
NETWORK_TIMEOUT
CLIENT_DEADLINE
TRANSIENT_SERVER_ERROR
SCHEMA_OR_SERIALIZATION_ERROR
WRITE_OUTCOME_UNKNOWN
KNOWN_COMMITTED
KNOWN_REJECTED
~~~

### 6.1. Do Not Mix Business Conflicts With Availability

A request claiming a unique username already taken fails as designed. If 30% of username signups collide, that is not necessarily a database outage.

### 6.2. Yet Conflicts Can Signal Bugs

A sudden spike in conditional conflicts on a counter or hot partition can signal contention or a retry storm. Separate **expected vs. unexpected** by use case.

### 6.3. Throttling Differs From Conditional Failure

DynamoDB throttling or Redis/driver backpressure signals load/capacity pressure. Never lump it with "condition unmet", as the remediation is completely different.

### 6.4. Driver-Specific Error Mapping

Java libraries vary in exception classes and retry behavior across versions. When implementing, map **real error codes/exceptions** into a stable application taxonomy; never `catch (Exception)` and assume timeout.

## 7. "One Write" Must Keep Its Identity Across All Retries

Suppose a logical create:

~~~json
{
  "operationId": "CREATE-O101-CLIENT7",
  "orderId": "O101",
  "tenantId": "T17",
  "payloadHash": "hash-of-canonical-business-payload"
}
~~~

Store `operationId`/tenant scope alongside the result or an idempotency record with matching authoritative durability.

### 7.1. Stable `operationId`

Retries reuse the **same** `operationId`. Generating a new `operationId` per attempt hides that they represent one intent.

### 7.2. Idempotency Key vs. Business Key

A unique `orderId` prevents two records with the same ID, yet fails to stop one "Place Order" click from retrying with a fresh `orderId`. The idempotency key identifies intent; the unique business key identifies the entity.

### 7.3. Payload Mismatch

Two requests sharing an `operationId` with different payloads should be rejected as misuse/conflict per contract. Never silently return an old result for a different payload.

### 7.4. Result Retention

Retain idempotency records long enough to cover retry horizons and failure windows. If record TTL is shorter than mobile app or broker retries, duplicate side effects can occur after key expiry.

### 7.5. Scope and Authorization

Scope `operationId` by tenant/account and enforce authorization. One caller must never use another's key to peek at results or block operations.

## 8. Logical Operations Differ From Physical Attempts

Example:

~~~text
Logical CREATE operations: 1,000
First attempts:           1,000
Retry attempts:             180
Physical attempts:        1,180
Known committed:            960
Known rejected:              25
Still unknown:               15
~~~

Where:

\[
\text{AttemptsPerLogicalOp}
=\frac{1{,}180}{1{,}000}=1.18.
\]

### 8.1. Retry Amplification

\[
A_\text{retry}=
\frac{\text{all physical attempts}}
{\text{logical operations initiated}}.
\]

With zero retries and one attempt per operation, `A=1`. If an application intentionally runs multi-step writes, compute amplification **per specific DB call type** rather than dividing all internal calls by order count and calling it retry amplification.

### 8.2. Retry Fraction

\[
R_\text{attempt}=
\frac{\text{retry attempts}}{\text{all attempts}}
=\frac{180}{1180}\approx15.25\%.
\]

This ratio differs from the fraction of operations that retried at least once:

\[
R_\text{logical}=
\frac{\text{logical operations with >=1 retry}}
{\text{all logical operations}}.
\]

If one operation retries 10 times, those 10 attempts must not count as 10 logical operations.

### 8.3. Do Not Count Attempt Successes as Business Throughput

Attempt #1 committed but lost its ACK; attempt #2 hits the idempotency record and returns the cached result. Two requests may register as "successful RPCs" in some counters, yet **only one Order was created**.

### 8.4. Metrics Need Two Layers

**Business layer:** one logical operation, one final status.

**Transport/driver layer:** attempt count, retry count, latency per attempt, timeout/throttle/error class.

### 8.5. Correlation IDs

Carry `operationId` and `traceId` across retries; give each attempt its own `attemptNumber` and span so you can trace where and why an operation retried.

## 9. Monitoring Timeouts Without Confusing Semantics

### 9.1. Logical Operation Timeout Rate

\[
\text{LogicalTimeoutRate}=
\frac{\text{logical operations with at least one timeout}}
{\text{logical operations started in cohort}}.
\]

### 9.2. Attempt Timeout Rate

\[
\text{AttemptTimeoutRate}=
\frac{\text{attempts ending in timeout}}
{\text{attempts started}}.
\]

These differ: one operation can suffer three timeouts within a single user journey.

### 9.3. Never Share One Metric Name Across Two Denominators

`TimeoutRate=5%` is meaningless unless you specify client API requests vs. DB attempts; moreover, "timeout" might mean client deadline or driver socket read timeout.

### 9.4. Windows and Cohorts

If an operation starts at 09:59 and finishes at 10:01, per-minute started vs. completed counters diverge. For final-status ratios, track start-time cohorts or state the denominator and pending operations explicitly.

### 9.5. Alert on Business Impact

Driver timeouts rising from 1% to 3% while retries still succeed within SLO differs starkly from 1% of payments sitting in `UNKNOWN` for 30 minutes. Emit both low-level signals and high-level unresolved outcome alerts.

## 10. Distinguishing Request Timeouts From Slow Operations

A DB call may finish in 950 ms under a 1,000 ms timeout. It did not time out, yet it violates a 200 ms latency SLO.

### 10.1. Inspect Latency Distributions

Measure p50, p95, and p99 by operation class and retry count.

### 10.2. Tail Amplification

An API issuing three sequential DB calls can exceed the p99 of any individual call. Retries, queuing, and backoff add further to total duration.

### 10.3. "Raising the Timeout" Is Rarely a Fix

Raising a timeout from 1s to 10s reduces timeout exceptions at the cost of holding more requests in flight, inflating queues/memory and worsening UX. Investigate queuing, GC, hot partitions, throttling, or network causes instead.

### 10.4. Measure Both Per-Attempt and Logical Operation Latency

~~~text
Attempt #1: 700ms -> timeout
Backoff:     150ms
Attempt #2: 120ms -> success
Total logical latency ≈ 970ms + client overhead
~~~

Reporting only attempt #2 = 120ms hides nearly a full second of user wait.

## 11. Unknown Write Ratio: Define the Denominator Before Measuring

Among all metrics, the **unknown-write ratio** is vital because it captures the risk where current responses cannot prove success or failure.

Defined per cohort:

\[
U_\text{initial}=
\frac{\text{logical write operations with outcome UNKNOWN after initial call/deadline}}
{\text{logical write operations started in cohort}}.
\]

A second metric captures lingering risk past the reconciliation budget:

\[
U_\text{unresolved}(T)=
\frac{\text{logical write operations still unverified after }T}
{\text{logical write operations aged at least }T\text{ in cohort}}.
\]

### 11.1. Why Two Metrics?

Out of 1,000 writes, 50 time out leaving initial outcome `UNKNOWN`. After status lookups, 48 are confirmed committed, 1 is confirmed rejected, and 1 remains `UNKNOWN`:

~~~text
Initial unknown = 50/1000 = 5%.
Unresolved after reconciliation = 1/1000 = 0.1%.
~~~

Never erase the "50 initially unknown" statistic just because most later resolved. The two numbers answer distinct questions: **write-path reliability** vs. **unresolved residual risk**.

### 11.2. Never Count "Unknown" as Failed or Successful

A dashboard showing:

~~~text
success = 95%
failure = 5%
~~~

misleads operators if that 5% includes unknown writes that may have committed. Keep at least three outcomes:

~~~text
KNOWN_COMMITTED
DEFINITELY_NOT_COMMITTED
UNKNOWN
~~~

With conditional conflicts, definitely-not-committed splits further into business conflict, validation rejection, or policy denial.

### 11.3. Immature Cohorts

Do not divide 100 operations submitted 1 second ago by "unknown after 5 minutes" and treat them as having breached reconciliation SLA. The denominator must include only operations **older than threshold T**.

### 11.4. Do Not Mix Retries and Logical Writes

One operation with 5 timed-out attempts contributes only 1 to `U_initial`/`U_unresolved`. Conversely, all 5 physical timeouts belong in `AttemptTimeoutRate`.

### 11.5. Never Report `unknown=0` When Telemetry Is Missing

If the application lacks `operationId`/status tracking, "zero unknowns observed" does not prove zero uncertain commits. Mark the metric unavailable/incomplete and improve instrumentation.

### 11.6. Late Verification of Outcomes

An operation still `UNKNOWN` at 5 minutes that reconciles to `COMMITTED` at 30 minutes should update its final status and time-to-resolution. Keep an audit trail of **state transitions** rather than rewriting history to make unknown incidents disappear.

## 12. Time to Resolve `UNKNOWN` and Reconciliation Backlog

### 12.1. Time to Resolution

\[
\text{UnknownResolutionLatency}
=t_\text{known terminal outcome}-t_\text{first unknown}.
\]

Track p50/p95/p99 histograms, not just the mean.

### 12.2. Backlog

~~~text
unknown_outcomes_pending
oldest_unknown_outcome_age_seconds
reconciliation_attempts_total
reconciliation_success_total
reconciliation_exhausted_total
~~~

### 12.3. Age Buckets

Example:

| Age of UNKNOWN | Logical operations | Action |
|---|---:|---|
| Under 10 seconds | 45 | Likely awaiting retry/status lookup |
| 10–60 seconds | 12 | Investigate if breaching SLO |
| 1–10 minutes | 3 | Alert on reconciliation lag |
| Over 10 minutes | 1 | Escalate if business-critical |

Base alert thresholds on business SLOs rather than copying these illustrative figures verbatim.

### 12.4. Final Outcome by Age

A system with 5% initial `UNKNOWN` and 0% left after 1 minute behaves very differently from one with 0.5% `UNKNOWN` lingering after 24 hours. Measure the unresolved curve over `T`.

### 12.5. Do Not Double-Count Backlog

Count each unresolved `operationId` once; 100 reconciliation attempts for the same operation are not 100 unknown operations.

## 13. What Is a Conditional Error?

A **conditional write** mutates only if a predicate holds at backend evaluation time:

~~~text
Put if key not exists.
Update if version == 7.
Delete if owner == tenant T17.
Reserve stock if available >= quantity.
~~~

If the predicate fails, the backend returns a conditional rejection.

### 13.1. Can Be Correct Behavior

Two clients race for the last seat:

~~~text
Seat available = 1.
Client A reserves successfully.
Client B conditional update is rejected.
~~~

Request B fails as intended by the business transaction while the database **protects the invariant**. This is not a system outage.

### 13.2. Can Signal Contention

If a hot counter key sees 95% conditional conflicts from too many writers racing on the same `expectedVersion`, inspect the read-modify-write design, retry/backoff, or load distribution.

### 13.3. Can Be a Retry of an Already-Committed Write

A `PutItem` with `if-not-exists` times out; the retry sees the key already exists. The retry's conditional failure may mean **the prior attempt created the record**, or another operation did. Read the idempotency record, payload digest, and owner generation instead of blindly calling it "duplicate request failed".

### 13.4. Business-Aware Classification

~~~text
CONFLICT_ALREADY_OWNED_BY_SAME_OPERATION
CONFLICT_OWNED_BY_OTHER_OPERATION
CONFLICT_STALE_EXPECTED_VERSION
CONFLICT_INSUFFICIENT_STOCK
CONFLICT_INVALID_STATE_TRANSITION
CONFLICT_UNKNOWN_OWNER_NEEDS_RECONCILIATION
~~~

These labels belong to the application layer. A generic driver exception may require an authoritative read to classify accurately.

## 14. Monitoring Conditional Conflicts Properly

### 14.1. Raw Conditional Failure Rate

\[
C_\text{attempt}=
\frac{\text{conditional rejected attempts}}
{\text{all conditional write attempts}}.
\]

Useful for DB contention, but not a business operation failure rate.

### 14.2. Logical Business Conflict Rate

\[
C_\text{logical}=
\frac{\text{logical operations ending in business conflict}}
{\text{logical operations applying that condition}}.
\]

An operation that retries three times and succeeds must not count as three business failures.

### 14.3. Separate Duplicate-Safe Conflicts

When a retry with the same `operationId` finds the record was already created by that operation, the final logical result is **COMMITTED**, even though the physical conditional-failure counter incremented. That is not a contradiction.

### 14.4. Conflicts by Resource Class

Split by domain:

~~~text
unique_username_claim
inventory_reservation
optimistic_order_version
payment_idempotency_claim
lease_fencing
~~~

Never judge from a single aggregate conflict ratio. 10% "username already taken" may be normal; 10% payment operations colliding on payload is alarming.

### 14.5. Tag Cardinality

Never put raw usernames, `orderId`, or `operationId` into metric labels; time-series cardinality explodes and PII leaks. Use bounded `operationClass`, `errorType`, `tenantTier`, or `shardGroup`; keep ID details in access-controlled logs and traces with appropriate retention.

## 15. Decision Table: Retry or Verify?

| Scenario | Attempt outcome | Viable action |
|---|---|---|
| Validation rejection pre-call | Definitely not submitted | Fix input; do not blindly retry |
| Clear backend conditional failure, no prior unknown | Definite rejection for that attempt | Return business conflict or read/refresh version |
| Driver throttled | Not committed per specific error contract | Bounded backoff, shed rate, monitor |
| Server unavailable confirmed pre-dispatch | Not sent | Can retry within budget |
| Network read timeout after dispatch | Unknown | Stable idempotency/status lookup; careful retry |
| Lost response after commit | Unknown to client | Reconcile via `operationId` |
| Transaction commit ambiguous | Unknown per engine semantics | Driver-specific commit retry/status verification |
| Retry conditional conflict after unknown | Ambiguous logical result | Inspect owner/payload/result before declaring failed |
| Retry GET by primary key | Read-only attempt | Can retry if budget/consistency permit |
| External payment capture call timeout | Unknown side effect | Provider idempotency key and authoritative status API |

### 15.1. "Retryable" Is Not Enough

A driver may flag a transport error as retryable, yet the application must still check whether the operation is idempotent, how much budget remains, and how outcomes are tracked.

### 15.2. Never Retry Indefinitely When an Invariant Blocks

If a username belongs to someone else, retrying the same conditional `PutItem` will never free it. If a version is stale, reload the latest state/version or return conflict per business rules.

### 15.3. Retry With Jitter

Clients retrying simultaneously at exactly 100 ms create synchronized waves. Exponential backoff with jitter spreads load, though it does not replace capacity planning, load shedding, or proper status handling.

### 15.4. Deadlines and Retry Budgets

With a 2-second request deadline, never fire one last retry with 10 ms left, generating useless load; reserve time for response handling, reconciliation, and clean cancellation.

## 16. Retry Storms: When Self-Healing Causes Overload

Suppose initial API traffic is 10,000 logical operations/sec, one DB attempt each. The backend begins timing out 30% of attempts, and the driver auto-retries each timeout once.

In a simplified model, extra attempts are roughly:

\[
10{,}000\times0.30=3{,}000\text{ attempts/sec},
\]

pushing total database load to ~13,000 attempts/sec, **assuming at most one retry** and timeout rate measured on first attempts.

### 16.1. Multiple Layers Can Multiply Retries

~~~text
HTTP client retries request.
API gateway retries upstream.
Java service retries database call.
Database driver retries request.
~~~

Without coordination across layers, attempts multiply far beyond any single layer's cap. Count retries at every layer and enforce an end-to-end deadline.

### 16.2. Retries Increase Queuing

A saturated database slows down further as load climbs. Slower requests cause more timeouts, triggering more retries in a positive feedback loop.

### 16.3. Ratio-Based Retry Budgets

Cap total retries to a small fraction of normal traffic over a window, paired with rate limiters and circuit breakers. Specific budget limits must be set by workload and risk owners.

### 16.4. Hedged Requests

Speculative concurrent reads can help some idempotent read paths; for side-effecting writes, hedging demands airtight idempotency and consistency contracts. Never issue a naive "speculative second write" just to trim p99.

### 16.5. Report Retry Success Honestly

Distinguish "retry succeeded" into:

- Backend applied the mutation on the retry.
- Backend returned the first attempt's committed result via idempotency.
- Operation status lookup confirmed the first attempt committed.

All three yield the same business outcome yet point to different system behaviors.

## 17. Practical Backoff and Deadlines

A common algorithm is exponential backoff with full jitter:

\[
\text{cap}_n=\min(B_\max,B_0 2^n),\qquad
\text{sleep}_n\sim Uniform(0,\text{cap}_n).
\]

### 17.1. Enforce Max Attempts and Max Elapsed Time

`B_max` without an overall deadline can still retry far too long. Set:

~~~text
maxAttempts
overallDeadline
perAttemptTimeout
minRemainingTimeForRetry
retryableErrorClassifier
~~~

### 17.2. Respect Server Hints

When a service returns `Retry-After` or reliable throttling metadata, honor it alongside deadlines and jitter instead of overriding capacity signals.

### 17.3. Start With Backpressure

Under saturation, admission control and bounded concurrency are essential alongside retries. Never try to preserve success rates by holding 100,000 requests queued in memory.

### 17.4. Count Skipped Retries

A `retry_skipped_total` metric tagged with reasons (`deadline_exhausted`, `non_idempotent`, `budget_exceeded`, `not_retryable`) explains why retries stopped—do not miscount it as a backend failure.

## 18. Idempotency as Both Observability and Safety Mechanism

An operation-tracking table/collection can store:

~~~json
{
  "tenantId": "T17",
  "operationId": "CREATE-O101-CLIENT7",
  "payloadDigest": "sha256-of-canonical-payload",
  "state": "COMMITTED",
  "resourceId": "O101",
  "sourceVersion": 8,
  "committedAt": "2026-11-14T08:30:00Z"
}
~~~

### 18.1. Operation Record States

~~~text
IN_PROGRESS
COMMITTED
REJECTED
UNKNOWN / NEEDS_RECONCILIATION
~~~

Never record `COMMITTED` before the origin mutation commits within its transaction boundary. An existing status record alone does not prove the business record persisted if written across two non-atomic calls.

### 18.2. Commit Atomically When Possible

Where the store supports it, commit the business record and idempotency record inside one transaction/conditional write boundary. Where unsupported, design an explicit state machine, compensation/reconciliation, and failure semantics.

### 18.3. Do Not Use a Redis Cache as Sole Proof

Redis can hold temporary idempotency keys, yet an evictable cache does not provide authoritative durability for payments or inventory reservations. Choose durability and consistency per risk.

### 18.4. Payload Digests Must Not Leak Data

Never put raw sensitive payloads in metric labels or trace baggage. A digest detects `operationId` reuse with altered content, though canonicalization, security, HMAC, and privacy threat models still apply.

### 18.5. Monitoring

Track:

~~~text
idempotency_replay_total
idempotency_payload_mismatch_total
idempotency_records_in_progress
idempotency_record_age_seconds
idempotency_expiry_risk_total
~~~

A surge in `replay_total` indicates client/network instability; rising `payload_mismatch` suggests API misuse or client retry bugs.

## 19. Reconciliation: Turning `UNKNOWN` Into Evidence

After a create timeout, instead of generating a new request:

~~~text
1. GET authoritative operation status by (tenantId, operationId).
2. If COMMITTED with matching payload digest -> return resourceId/result.
3. If definitely REJECTED -> return business rejection.
4. If IN_PROGRESS -> wait/backoff/poll within budget.
5. If absent but absence cannot be trusted -> remain UNKNOWN.
6. If source has evidence no attempt could commit -> controlled retry.
7. If deadline exhausted -> return pending/unknown, retain reconciliation task.
~~~

### 19.1. `NotFound` on a Status Record Does Not Always Prove Failure

If operation status is written asynchronously **after** the business record, `NOT_FOUND` on status can coexist with a committed order. Know your authority and atomicity guarantees.

### 19.2. Reconciling via Business Key

If `orderId` is fixed upfront as a canonical unique key, a `GET` by `orderId` provides partial verification. You must still verify tenant, request digest, and operation ownership; if another operation owns that key, you cannot claim success for the current one.

### 19.3. Budget Reconciliation Time

Do not poll every 10 ms for 10 minutes. Use exponential backoff, jitter, deadlines, event signals, and rate limits; if still unclear, hand off to a background operational workflow per contract without guessing.

### 19.4. Reconciling Side Effects Across Services

In a Saga, Order Service reports `CREATED` while Payment Provider status remains `UNKNOWN`. Never assume payment settled just because the order exists. Query each authoritative owner for its own fact.

### 19.5. Audit Trail

Record transitions:

~~~text
08:30:00 REQUESTED
08:30:01 DB_TIMEOUT (unknown)
08:30:03 STATUS_CHECK #1 -> IN_PROGRESS
08:30:06 STATUS_CHECK #2 -> COMMITTED revision=8
~~~

Audit trails prove why an API returned a given outcome and help debug retry behavior post-incident.

## 20. Unknown Ratio Differs From Lost-Write Ratio

An unknown write is **not automatically a lost write**.

### 20.1. Committed With Lost ACK

Initially unknown yet committed is a normal distributed-systems case to handle cleanly.

### 20.2. Did Not Commit

The backend stopped before committing, unknown to the client. Reconciliation confirms no-effect/definite rejection only once evidence suffices.

### 20.3. Committed Then Rolled Back Under Weak Durability

If a write was acknowledged at a durability/consistency level weaker than business requirements and a failover lost data, that is a separate durability/correctness failure. Know your acknowledged write concern/consistency and monitor recovery rather than lumping everything into unknown.

### 20.4. Duplicate Side Effects From Unsafe Retries

One logical operation creating two orders is a **duplicate effect**. Measure:

~~~text
duplicate_business_effect_total
reconciled_commit_total
unresolved_write_total
confirmed_missing_after_ack_total
~~~

Classify lost or duplicate writes only after verification. Never measure "writes lost" by counting driver timeouts.

## 21. MongoDB: Retryable Writes, Duplicate Keys, and Ambiguous Commits

The MongoDB Java Driver supports retryable writes and error labels depending on topology, version, operation type, and settings. One of the first observability checks is recording **whether the driver is auto-retrying**.

### 21.1. One `insertOne` Can Trigger Multiple Attempts

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;

MongoCollection<Document> orders = database.getCollection("orders");
Document order = new Document("_id", "O101")
        .append("tenantId", "T17")
        .append("operationId", "CREATE-O101-CLIENT7")
        .append("status", "CREATED");

orders.insertOne(order);
Document persisted = orders.find(Filters.eq("_id", "O101")).first();
~~~

If a network timeout hits after dispatch, never assert `insertOne` did not commit. The driver may even have retried under `retryWrites`; the app must track logical outcomes and retry settings.

### 21.2. `E11000` Duplicate Key Does Not Always Mean "Operation Failed"

A retry after ACK loss may hit a duplicate key if routed outside the same retryable-write session semantics:

~~~text
Existing _id = O101, operationId=CREATE-O101-CLIENT7
Retry tries same _id O101
E11000 duplicate key
~~~

If the persisted record shares the same tenant, `operationId`/payload digest, and valid business result, the logical operation may already have succeeded. If the key belongs to another operation, it is a business conflict. Use an authoritative read to classify.

### 21.3. Retryable Writes Do Not Replace Application Idempotency

Driver-level retries on a single statement do not protect multi-write workflows, external provider calls, or apps generating new IDs on every call. Use a stable `operationId` and transactions/outbox as needed.

### 21.4. Ambiguous Transaction Commit Outcomes

In MongoDB multi-document transactions, a commit error can carry the **UnknownTransactionCommitResult** label. An exception does not automatically mean the transaction aborted. Follow version-appropriate driver patterns: retry commit when safe, or query authoritative business state.

### 21.5. `TransientTransactionError` Differs From `UnknownTransactionCommitResult`

A transient transaction error may allow retrying the **entire transaction** per supported pattern; an unknown commit result concerns whether the commit completed. Never handle both in one catch block by "re-running all business side effects".

### 21.6. Change Streams / Outbox

If the source write committed while the outbox publisher/indexer lags, you may observe source success alongside search `NOT_FOUND`. Measure projection lag separately instead of calling it a source write failure.

### 21.7. Suggested Metrics

~~~text
mongo_commands_started_total{command=insert}
mongo_commands_failed_total{error_class=...}
mongo_duplicate_key_total{operation_class=...}
mongo_transaction_commit_unknown_total
mongo_retryable_write_attempts_total
mongo_server_selection_timeout_total
mongo_replication_lag
~~~

These are suggested names an app/collector can emit—not metrics emitted verbatim by the driver out of the box.

## 22. DynamoDB: `ConditionCheckFailed`, Throttling, and Retries

A conditional `PutItem`:

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;
import software.amazon.awssdk.services.dynamodb.model.ConditionalCheckFailedException;

PutItemRequest request = PutItemRequest.builder()
        .tableName("Orders")
        .item(Map.of(
            "PK", AttributeValue.builder().s("ORDER#O101").build(),
            "operationId", AttributeValue.builder()
                    .s("CREATE-O101-CLIENT7").build(),
            "state", AttributeValue.builder().s("CREATED").build()
        ))
        .conditionExpression("attribute_not_exists(PK)")
        .build();

try {
    dynamoDbClient.putItem(request);
} catch (ConditionalCheckFailedException conflict) {
    // A definite rejection of this conditional attempt.
    // If a previous attempt timed out, inspect authoritative record/operation.
}
~~~

### 22.1. What Does `ConditionalCheckFailedException` Mean?

The condition for the *responded attempt* failed. Do not keep retrying the exact same condition blindly unless state changes or the goal was already satisfied.

### 22.2. When a Prior Attempt Timed Out

If attempt #1 left an `UNKNOWN` outcome and attempt #2 throws `ConditionalCheckFailed`, the key may have been created by attempt #1 or another caller. Read the existing item and compare `operationId`/digest and tenant before classifying.

### 22.3. Throttling Is a Separate Category

DynamoDB throttles under capacity/partition pressure or service limits. Monitor throttled requests, consumed capacity, hot partitions, retry backoff, and outstanding requests; never count throttles as conditional business conflicts.

### 22.4. Consistent Reads Where Appropriate

To reconcile an item with a known primary key, use `GetItem` with `ConsistentRead` where table/Region/API support it and consistency needs demand it. Never rely on strongly consistent reads on a GSI, as GSIs are eventually consistent.

### 22.5. Transactions and `ClientRequestToken`

DynamoDB `TransactWriteItems` supports idempotency via `ClientRequestToken` within the service's contract window. Pick a stable token and enforce payload consistency; never assume the token persists forever or prevents duplicates outside the supported window.

### 22.6. `TransactionCanceledException`

A canceled transaction carries cancellation reasons such as `ConditionalCheckFailed`, `TransactionConflict`, or other API-reported errors. Classify by those reasons instead of lumping them all into timeout.

### 22.7. Metrics

~~~text
dynamodb_conditional_check_failed_total
dynamodb_transaction_cancel_total{reason=...}
dynamodb_throttled_total
dynamodb_sdk_retry_attempts_total
dynamodb_request_latency_seconds
dynamodb_unknown_write_total
dynamodb_consumed_capacity
~~~

Some come from SDK/CloudWatch depending on config, others from the application; document measurement sources clearly.

## 23. Cassandra/ScyllaDB: LWTs and Timeouts Are Not the Same Error

Example conditional insert in CQL:

~~~sql
INSERT INTO username_claims (tenant_id, username, owner_id)
VALUES ('T17', 'alice', 'U101')
IF NOT EXISTS;
~~~

### 23.1. `[applied]` = true/false Results

When the backend responds normally:

- `applied=true`: conditional statement applied under protocol consistency.
- `applied=false`: condition unmet; current row values may be returned depending on driver/query.

### 23.2. Timeouts During LWT Execution

If the coordinator/client times out without a result, **do not assume the LWT failed**. The conditional operation may still be resolving or already decided in the Paxos quorum path.

### 23.3. Retrying the Same Claim With the Same Owner

If an `IF NOT EXISTS` times out and a retry receives `applied=false`, read the claim record:

~~~text
ownerId == U101 with same operationId -> may be replay success.
ownerId == U999 -> business conflict.
owner unknown/stale -> reconcile.
~~~

### 23.4. Consistency Level and Serial Consistency

LWTs use dedicated serial consistency for conditional coordination. Read CL and serial CL govern semantics and latency; benchmarks and telemetry must record the actual configuration. Never assume a low-CL `SELECT` suffices to verify a cluster-wide claim.

### 23.5. `WriteTimeout` and `WriteFailure`

These exceptions carry driver/coordinator metadata on timeout type, write type, and received vs. required ACKs. Map to `UNKNOWN` based on operation, phase, and exact error semantics; never infer full rollback merely from a write timeout.

### 23.6. Contention Metrics

Rising LWT conflicts on a hot partition drive up latency and retries. Monitor coordinator saturation, per-partition hotspots, Paxos contention (where exposed by the engine), conditional p99, and unresolved outcomes.

## 24. Redis: Timeouts on `INCR` or `SET NX`

Redis executes each command atomically on the server, yet if the client loses the response, uncertainty still arises.

### 24.1. `INCR` Can Double-Execute

~~~text
INCRBY account:counter 1
  -> Redis increments successfully.
  -> Network drops response.

Client retries INCRBY account:counter 1
  -> Redis increments again.
~~~

One logical increment becomes two. Never equate atomic commands with idempotent commands.

### 24.2. `SET NX` Does Not Explain Ownership by Itself

~~~text
SET claim:alice U101 NX
  -> timeout
Retry SET claim:alice U101 NX
  -> nil (key exists)
~~~

The retry result only says the key existed at retry time—not whether `U101` or someone else owns it. Read the value/generation and verify `operationId`.

### 24.3. Lua Is Atomic Within Redis, Not Across Systems

Lua can bundle `SET NX`, a result marker, and validation into one atomic Redis execution, yet if you also update MongoDB or a Payment Provider, a Lua script does not create a distributed transaction.

### 24.4. Expiration and Failover

If a claim carries a TTL and expires, the same key can be re-issued. Ownership tokens/generations, fencing, and durability policies matter whenever external side effects exist.

### 24.5. Redis as Cache vs. Authoritative State

Before using `GET` to reconcile an operation, verify whether Redis is durable authoritative storage or an evictable cache. A cache alone is not authoritative evidence that a payment committed.

## 25. Search Index / CDC: Another Kind of "Committed Yet Not Visible"

The source Order committed, yet Elasticsearch/OpenSearch or a materialized read model has not processed the event yet:

~~~text
Order source:       O101 exists, version=8.
Outbox:             event published.
Search index:       O101 missing.
~~~

### 25.1. Separate Two Questions

- **Source write committed?** Ask the Order authority.
- **Projection visible?** Ask the search/read model and inspect its watermark.

Never conclude a create failed from a search `NOT_FOUND`.

### 25.2. CDC / Outbox Lag

Track:

~~~text
outbox_oldest_pending_age_seconds
cdc_capture_lag_seconds
broker_consumer_lag
projection_applied_source_version
search_refresh_visibility_latency_seconds
~~~

### 25.3. Duplicate Events

An outbox publisher can redeliver on lost ACKs; projectors must be idempotent by `eventId`/`entityVersion`. Never confuse repeated event deliveries with "duplicate business writes".

### 25.4. Compensation and Sagas

In multi-source workflows, Order `COMMITTED` with Payment `UNKNOWN` does not prove checkout succeeded. Dashboards must distinguish status per domain owner.

## 26. Multi-Region: Where to Verify?

An active-active system with Regions A and B:

~~~text
Region A acknowledges write O101.
Region B has not replicated O101.
Client retries via Region B.
~~~

### 26.1. Region B `NOT_FOUND` Is Not Proof

If cross-Region replication is eventual, reads in B can be stale. Never treat B `NOT_FOUND` as proof A did not commit.

### 26.2. Operation Routing

Systems can pin an `operationId` to a home Region/owner or use global coordination to preserve a single authority across retries. Clearly define write ownership and failover rules.

### 26.3. Conflict Resolution in Global Tables

If multiple Regions accept writes with resolution policies such as last-writer-wins, that alone does not protect unique business claims or prevent duplicate payments. Monitor conflict rates and run business reconciliation.

### 26.4. Regional Dashboards

Slice timeouts, retries, and unknowns by Region/AZ, network path, and replica placement. A healthy global p99 can mask one Region suffering 10% unknown outcomes.

### 26.5. When the Home Region Fails

Failover can prolong ambiguous outcomes. Protocols must specify safe retries, owner epochs/fencing, and where to look up operation state. Never blindly replay non-idempotent writes into a new Region.

## 27. Distinguishing Write Acknowledgments From Durable Business Outcomes

### 27.1. Acknowledged by Node

A backend can acknowledge a write at a durability/consistency level weaker than quorum/majority. If business rules require surviving node failures, tests and metrics must match that acknowledgment mode.

### 27.2. Quorum Acknowledgment

Quorum does not automatically mean global replicas or secondary indexes have caught up. Origin consistency and projection freshness are separate contracts.

### 27.3. Transaction Commit

A transaction may commit inside the origin boundary while downstream email/search has not run yet. Track transaction outcomes and downstream side effects separately.

### 27.4. External Payments

The provider captured funds while the Order DB update failed—a cross-service inconsistency. Never "fix" it by turning `UNKNOWN` into `FAILED` and charging again non-idempotently.

### 27.5. Match SLOs to Risk

For a search catalog, seconds of eventual visibility may be acceptable. For a payment ledger, unknown-write aging and duplicate effects matter far more than p95 network latency alone.

## 28. Designing Three-Layer Telemetry

An observability flow:

~~~mermaid
flowchart TD
    A["Client / API logical operation"] --> B["Java Service"]
    B --> C["DB driver attempt #1"]
    B --> D["DB driver attempt #2"]
    C --> E["NoSQL authoritative store"]
    D --> E
    B --> F["Operation state / reconciliation"]
    F --> E
    B --> G["Metrics"]
    C --> G
    D --> G
    F --> G
    B --> H["Traces and structured logs"]
    F --> H
    G --> I["Dashboards and alerts"]
    H --> I
~~~

### 28.1. Logical Operation Metrics

~~~text
business_operation_started_total
business_operation_finalized_total{outcome=...}
business_operation_unknown_initial_total
business_operation_unresolved_after_deadline_total
business_operation_duration_seconds
~~~

### 28.2. Driver/Transport Attempt Metrics

~~~text
db_attempts_total{operation_class=...,result=...}
db_attempt_duration_seconds{operation_class=...}
db_retry_attempts_total{reason=...}
db_retry_skipped_total{reason=...}
db_connection_acquire_timeout_total
db_throttled_attempts_total
~~~

### 28.3. Reconciliation/Projection Metrics

~~~text
unknown_outcomes_pending
oldest_unknown_outcome_age_seconds
unknown_resolution_duration_seconds
reconciliation_attempts_total{result=...}
outbox_oldest_pending_age_seconds
projection_lag_seconds
~~~

### 28.4. Assign Owners to Signals

Driver timeouts belong to the service/DB path; origin unknown backlogs belong to the business service team; search lag belongs to the projector team. Never create generic alerts with no clear owner.

### 28.5. Choose Stable Metric Names

Names in this lesson are suggestions, not a rigid standard. Keep `_total` and `_seconds` suffixes and counter/gauge/histogram semantics consistent with your monitoring library.

## 29. When to Use Counters, Gauges, and Histograms?

### 29.1. Counters

Attempts, timeouts, retries, and conditional failures are cumulative events:

~~~text
db_attempts_total
db_timeouts_total
conditional_conflicts_total
~~~

Counters increase monotonically and reset on process restart; query `rate()`/`increase()` over windows rather than subtracting raw samples naively.

### 29.2. Gauges

In-flight requests, queue depth, and unknown backlog:

~~~text
db_outstanding_requests
unknown_outcomes_pending
reconciliation_queue_depth
~~~

Gauges go up and down. When summing per-process gauges, ensure shared operation states are not double-counted across service instances.

### 29.3. Histograms

Attempt duration, logical operation latency, and time to reconcile:

~~~text
db_attempt_duration_seconds
business_operation_duration_seconds
unknown_resolution_duration_seconds
~~~

Histograms estimate p95/p99 percentiles accurately when buckets cover key boundaries.

### 29.4. Never Hide the Tail Behind Averages

Rare 30-second attempts can still break SLOs and trigger retry storms. Watch p99, timeouts, and `UNKNOWN` age; a 20 ms average hides critical tail behavior.

### 29.5. Distinguish "In-Flight" From "Unknown"

An operation still awaiting a normal response is `IN_PROGRESS`; move to `UNKNOWN` per state machine only once a timeout/missing response leaves the outcome unverified and unreconciled.

## 30. Java With Micrometer: Recording Attempts and Results

Conceptual example assuming Micrometer:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class DbAttemptMetrics {
    private final MeterRegistry registry;

    public DbAttemptMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(
            String operationClass,
            String resultClass,
            long durationNanos
    ) {
        Counter.builder("db_attempts_total")
                .tag("operation_class", operationClass)
                .tag("result", resultClass)
                .register(registry)
                .increment();

        Timer.builder("db_attempt_duration")
                .tag("operation_class", operationClass)
                .tag("result", resultClass)
                .register(registry)
                .record(java.time.Duration.ofNanos(durationNanos));
    }
}
~~~

### 30.1. Intentionally No Raw Key Tags

Never add `orderId`, `operationId`, `username`, or full SQL/CQL text to tags. They explode cardinality and risk exposing sensitive data.

### 30.2. This Timer Does Not Measure Full Business Latency

The timer above measures one **physical attempt**. The API may retry twice and reconcile, requiring a separate timer for logical operations.

### 30.3. Tags Need an Allowlist

`operationClass` might allow:

~~~text
order.create
order.confirm
stock.reserve
payment.capture
~~~

`resultClass` might allow:

~~~text
committed_ack
conditional_conflict
throttled
timeout
server_error
unknown
~~~

Avoid putting exception messages or user input into labels.

### 30.4. Note on Naming Conventions

Micrometer exporters adapt metric names per backend conventions. Verify final exported names in Prometheus/OTel to avoid duplicate unit suffixes.

### 30.5. Do Not Double-Count When the Driver Auto-Retries

Wrapping a client method with a timer records **one method call** even if the driver sent two wire attempts. Measuring physical attempts requires driver telemetry, command listeners, or SDK instrumentation—keep the two layers distinct.

## 31. Java: Logical Operation Timer and Final Outcome

Illustrative wrapper:

~~~java
import java.util.function.Supplier;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class OperationMetrics {
    private final MeterRegistry registry;

    public OperationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T measure(
            String operationClass,
            Supplier<T> action
    ) {
        Timer.Sample sample = Timer.start(registry);
        try {
            return action.get();
        } finally {
            sample.stop(Timer.builder("business_operation_duration")
                    .tag("operation_class", operationClass)
                    .register(registry));
        }
    }
}
~~~

### 31.1. Wrapper Measures Until Action Returns, Not Necessarily Final Verification

If `action` returns `UNKNOWN` after 2 seconds while reconciliation runs for 5 minutes, this timer measures only the API call. Maintain separate metrics for resolution latency and final status.

### 31.2. Record Final Outcome Metrics Once

An `operationId` must transition to a terminal state only once under a conditional state machine. If workers A and B reconcile concurrently, prevent both from incrementing a "finalized" counter for the same transition.

### 31.3. Exactly-Once Metrics Are Harder Than Business Correctness

Synchronizing in-memory metric counters atomically with DB transactions is generally impossible. For **exact final outcome counts**, aggregate durable operation state or audit logs. In-memory counters provide operational signals, though crashes/replays can skew counts.

### 31.4. Logical Rejections Are Not Always Exceptions

A conditional business rejection can be a valid terminal response. Record `outcome=business_conflict` rather than treating it as an availability failure if your API SLO defines it otherwise.

## 32. MongoDB Java Driver Command Monitoring

The MongoDB Java Driver offers a command monitoring API to observe dispatched commands and outcomes.

~~~java
import com.mongodb.event.CommandListener;
import com.mongodb.event.CommandStartedEvent;
import com.mongodb.event.CommandSucceededEvent;
import com.mongodb.event.CommandFailedEvent;
import java.util.concurrent.TimeUnit;

public final class MongoCommandObserver implements CommandListener {
    @Override
    public void commandStarted(CommandStartedEvent event) {
        // Record start for operation class / command name.
        // Never log full command payload without redaction.
    }

    @Override
    public void commandSucceeded(CommandSucceededEvent event) {
        long ms = event.getElapsedTime(TimeUnit.MILLISECONDS);
        // Record command-level latency and success.
    }

    @Override
    public void commandFailed(CommandFailedEvent event) {
        long ms = event.getElapsedTime(TimeUnit.MILLISECONDS);
        // Map failure to a controlled taxonomy.
    }
}
~~~

Register the listener via `MongoClientSettings` / driver configuration for your version.

### 32.1. Correlation

Command events carry request metadata linking started/succeeded/failed within the driver. Attaching business `operationId` to traces still requires application context.

### 32.2. Never Log Full Commands

MongoDB commands can carry emails, tokens, addresses, account numbers, or PII. Command monitoring must never become a data-leak channel.

### 32.3. Command-Level Metrics Do Not Replace Business Outcomes

A succeeded `insert` command could sit inside an uncommitted transaction or one Saga step. Never increment business `committed_count` blindly on every `commandSucceeded`.

### 32.4. Auto-Retry Visibility

Check your driver version's command instrumentation to verify how command monitoring reports individual retry attempts and server selection failures. Never assume one method call equals one command event.

## 33. AWS SDK Java: Separating Retry Policies From Application Metrics

AWS SDK for Java v2 provides retry strategies and metric publishing/observability per configuration. With DynamoDB:

- Record SDK physical attempts where exposed.
- Record error code, throttle reason, and API operation.
- Record `ConsumedCapacity`/`RequestId` when returned and permitted.
- Record logical `operationId` at the application layer.
- Never stack two independent retry loops without a shared overall deadline.

### 33.1. SDK Retries vs. Application Retries

A `PutItem` call may retry internally; after it throws a timeout, an outer HTTP handler might retry the entire command. Diagnosis requires seeing retries at both SDK and service layers.

### 33.2. SDK Request IDs

Request IDs help with vendor support and log correlation, but they are neither business identities nor `operationId`.

### 33.3. Throttling vs. Conditional Errors

Throttles may be retried per policy; conditional failures signal unmet conditions requiring application decisions. Never blanket-retry every `DynamoDbException`.

### 33.4. Transaction Status

A network timeout on `TransactWriteItems` still leaves an ambiguous outcome. `ClientRequestToken` provides idempotency within its supported window; beyond that window, rely on operation records and reconciliation.

## 34. Cassandra Driver: Coordinator and Execution Visibility

A Java CQL driver can expose request latency, pool/in-flight counts, coordinator info, retry policies, and exception metadata depending on version.

### 34.1. Measure by Statement Class

~~~text
SELECT users_by_id
SELECT orders_by_customer LIMIT 50
INSERT orders_by_id
UPDATE stock IF available >= ?
INSERT username_claim IF NOT EXISTS
~~~

Never put raw CQL containing `tenantId`/values into metric labels; use statement templates or operation classes.

### 34.2. Separate LWTs

Track `applied=true/false`, timeouts, contention, serial consistency, and reconciliation. Never mix LWT conditional failures into the same denominator as regular `INSERT`s.

### 34.3. Read/Write Timeout Context

A write timeout may report write type and received vs. required ACKs per driver/engine; log safe structured fields for triage without treating them as proof of rollback.

### 34.4. Driver Retry Policy

Inspect configured retry policies and speculative execution. An application may be issuing extra physical attempts not visible in business code.

## 35. OpenTelemetry Tracing: One Operation, Many Spans

A trace:

~~~text
HTTP POST /orders
  ├─ validate request
  ├─ DB insert attempt=1 (timeout)
  ├─ retry backoff
  ├─ DB insert attempt=2 (condition not met)
  ├─ authoritative operation status read
  └─ logical result COMMITTED
~~~

### 35.1. Span Attributes

Example application-defined attributes:

~~~text
app.operation.class = order.create
app.operation.outcome = committed
app.db.attempt.number = 2
app.db.retry.reason = network_timeout
app.db.conditional.reason = already_owned_same_operation
app.reconciliation.used = true
~~~

Names are illustrative; when using official OpenTelemetry semantic conventions, follow names supported by your framework version rather than claiming custom keys are standard.

### 35.2. Span Status vs. Business Status

A DB attempt span may record `ERROR` (timeout) while the parent logical span finishes `COMMITTED`. Keep both facts rather than erasing the attempt failure after reconciliation succeeds.

### 35.3. Sampling

If trace sampling drops most successful requests, retain targeted sampling for unknown/conditional anomalies along with matching structured logs. Never enable "capture every full request body" to debug failures.

### 35.4. Cross-Service Propagation

`traceparent`, baggage, and correlation IDs connect API → Order → Inventory → Payment. Still, `operationId` and business IDs need lifecycles and access controls separate from `traceId`; `traceId` never replaces an idempotency key.

## 36. Structured Logging for Unknown Writes

A log event:

~~~json
{
  "event": "db_write_outcome_unknown",
  "service": "order-service",
  "operationClass": "order.create",
  "operationIdHash": "hmac-or-redacted-id",
  "tenantTier": "enterprise",
  "attempt": 1,
  "driverErrorClass": "READ_TIMEOUT",
  "sourceRegion": "region-a",
  "elapsedMs": 701,
  "retryAllowed": false,
  "reconciliationScheduled": true
}
~~~

### 36.1. Useful Fields

~~~text
timestamp
operationClass
correlationId/traceId
operationId (protected) or safe hash
attemptNumber
backend operation type
endpoint/collection/table template
region/node/partition group when available
timeout/deadline budgets
exception type/code/label
status transition
sourceVersion/commit evidence if known
~~~

### 36.2. Never Log Secrets

Never log plaintext passwords, authorization headers, full payment payloads, personal emails, or unredacted document bodies. Ensure log retention and RBAC comply with security policies.

### 36.3. Correlation vs. Uniqueness

A new trace may start on each client retry. Use a stable `operationId`/HMAC to stitch the logical operation; trace IDs investigate individual calls and may vary.

### 36.4. Link Event Logs and Metrics

When an unknown-backlog alert fires, dashboards should link straight to logs/traces filtered by operation class, error label, and time range—never force engineers to hunt through millions of raw lines.

## 37. Dashboard Design: Four Signals That Must Stay Separate

A NoSQL operations dashboard should contain at least four dedicated areas:

| Area | Primary charts | Question |
|---|---|---|
| Timeout | Attempt timeout rate, logical timeout rate, latency p99 | Where are requests slowing down or dropping responses? |
| Retry | Retry attempts/sec, amplification, budget exhausted | Are retries helping or overloading? |
| Conditional failure | Conflict rate by business op, expected/unexpected | Are predicates blocking properly or is contention surging? |
| Unknown writes | Initial unknown ratio, pending, age, resolution rate | How many writes have unverified commit status? |

### 37.1. Header Overview

~~~text
Logical writes/sec:                8,000
Known committed (matured cohort): 98.8%
Definite business rejects:         0.9%
Unresolved after 60s:               0.3%
Retry amplification:                1.17x
DB attempt p99:                     180 ms
End-to-end logical p99:             420 ms
Oldest UNKNOWN:                    280 sec
~~~

Values are illustrative and must state window, cohort, and operation class. Never add percentages with different denominators into one pie chart.

### 37.2. Breakdown by Command Type

Separate:

~~~text
order.create
order.confirm
inventory.reserve
payment.capture
username.claim
~~~

A service may look healthy on `GET` while failing conditional `PUT` or payment capture. One blended p99 hides that.

### 37.3. Breakdown by Region, AZ, Node, and Partition Group

If unknowns spike only in Region B or on one coordinator, network/topology triage differs from a cluster-wide surge.

### 37.4. Overlay System Changes

Annotate deployments, index builds, cache invalidation incidents, capacity shifts, compaction/repairs, and traffic bursts on the timeline.

### 37.5. Never Conclude From "99% Cache Hit" Alone

A Redis cache returning stale `NOT_FOUND` can boast a high hit rate while origin writes already committed. Keep read-path correctness and unknown-write dashboards distinct.

## 38. Alerts: Fewer, Yet Actionable

### 38.1. Alert on `UNKNOWN` Ratio Past Deadline

~~~text
Unresolved write ratio after 60s > agreed threshold
for 5 consecutive minutes,
with enough matured sample size.
~~~

Choose thresholds and durations from SLOs and risk rather than a universal default.

### 38.2. Alert on Oldest `UNKNOWN`

A payment operation stuck `UNKNOWN` for 30 minutes matters even when the ratio is tiny. Combine age-of-oldest per operation criticality with absolute backlog counts.

### 38.3. Alert on Retry Amplification

Rapidly climbing retry amplification alongside backend p99 and throttling warns of a retry storm; respond with rate limiting/backpressure rather than raising `maxAttempts`.

### 38.4. Alert on Abnormal Conditional Conflicts

Do not page on "username already taken 20%" if normal. Alert on spikes in unexpected conflicts or hot-key contention driving p99/availability breaches.

### 38.5. Alert on Data Correctness

~~~text
duplicate_business_effect_total > 0
confirmed_missing_after_ack_total > 0
reconciliation_checksum_mismatch_total > threshold
~~~

When a critical business invariant breaks, alert immediately per policy rather than waiting for timeout rates to rise.

### 38.6. Every Alert Needs a Runbook and Owner

Each alert should specify:

- Meaning and denominator.
- Related dashboards and traces.
- Owning service and on-call team.
- Safe mitigation steps.
- Auto-resolve and escalation criteria.

## 39. SLOs Differ by Command

### 39.1. `GET` Does Not Normally Have Unknown Writes

Read paths primarily measure freshness, availability, latency, and errors. Unknown-write tracking applies to mutations or unverified external side effects.

### 39.2. Conditional Unique Claims

Business conflicts are normal outcomes and typically excluded from availability error budgets, whereas claim timeouts/`UNKNOWN` merit attention.

### 39.3. Inventory Reservations

A retry reserving stock twice is a correctness failure. SLOs should cover duplicate-reservation prevention and time-to-known-outcome.

### 39.4. Payment Captures

Especially critical:

~~~text
No duplicate capture for same operation.
Unknown capture has bounded reconciliation duration.
No false "failed" presented as permission to capture again.
~~~

### 39.5. Product Catalog Writes

A successful origin product update taking seconds to reach search can satisfy the freshness SLO. Never treat search `GET` `NOT_FOUND` as an uncertain origin commit.

### 39.6. SLOs Are Not Just p99

Availability, correctness, durable commits, unknown ratio, and resolution latency are distinct dimensions. A system with p99=20 ms and 1% duplicate charges is unhealthy.

## 40. Investigating Timeout Spikes Layer by Layer

### Layer 1 — Client / Gateway

- Offered rate vs. completed rate.
- Request deadlines and client saturation.
- Connection pool exhaustion and DNS/TLS/network errors.
- Gateway retry counts and upstream timeouts.

### Layer 2 — Java Service

- Thread pool saturation, queue depth, and GC pauses.
- Serialization and tail payload sizes.
- Circuit breaker and rate limiter states.
- Nested retry loops and expired deadlines.

### Layer 3 — Driver

- Server selection and connection acquisition.
- Per-attempt latency, error labels, and retries.
- In-flight commands and pool utilization.
- Retry policy changes after driver upgrades.

### Layer 4 — NoSQL Backend

- Hot partitions/shards, CPU, disk, and network.
- Throttling and quorum timeouts.
- Replication lag, leader elections, and failovers.
- Compaction, index builds, repairs, and checkpoint/flushes.
- Conditional write contention / LWTs.

### Layer 5 — Outcome Reconciliation

- Do committed records exist matching `operationId`?
- How many pending unknown operations exist?
- Are outbox/CDC pipelines lagging?
- Did non-idempotent retries cause duplicate effects?

### 40.1. One Root Cause Can Trigger Many Symptoms

A hot partition raises p99 → client timeouts → automatic retries → higher load → more conditional conflicts. Never treat symptoms by raising timeouts/retries before identifying the source.

### 40.2. The System Can Recover While Backlogs Linger

Once the database stabilizes, reconciliation queues and outbox backlogs may remain. Monitor drain rates and avoid unleashing repair bursts that overload the cluster again.

## 41. Concrete Runbook: A `CreateOrder` With Outcome `UNKNOWN`

### Step 1 — Stop Retries That Mint New IDs

Keep `tenantId`, `operationId`, and business payload intact. If the client already retried with a fresh key, assess duplicate risk and halt further side effects.

### Step 2 — Look Up the Operation Record

Query the authoritative source by `(tenantId, operationId)` under appropriate read consistency. Never rely solely on caches or search projections.

### Step 3 — If `COMMITTED`

Verify payload digest and `resourceId`, return the existing result, and record reconciliation success. Never create a second Order.

### Step 4 — If `REJECTED`

Verify the rejection belongs to the **same attempt/operation** with no prior unknown attempts. Return the matching business response.

### Step 5 — If `IN_PROGRESS`

Poll with backoff within budget; check that workers/transactions are not wedged. Never flip `IN_PROGRESS` to `FAILED` merely on elapsed time without a recovery protocol.

### Step 6 — If the Record Is Absent

Check whether operation status commits atomically with the record, whether the read hits the authority, and whether retention expired. Absence alone may not prove non-commit.

### Step 7 — If Still `UNKNOWN`

Persist pending reconciliation, return an inconclusive status per API contract, cap retries, and escalate by severity.

### Step 8 — Reconcile Dependencies

In a Saga, check Order origin, Inventory reservation, Payment capture, and outbox events individually; never use one service's missing record as proof another service failed to commit.

### Step 9 — Track to Terminal State

Record resolution duration and final evidence. Never discard `UNKNOWN` records just because the HTTP request ended.

## 42. Runbook: Sudden Spike in `ConditionalCheckFailed`

### 42.1. Identify Operation Class

Unique claim, optimistic version, stock reservation, or CAS counter? Expected conflict baselines differ.

### 42.2. Cross-Check First-Attempt Timeouts

If timeouts rose before conflicts, retries after unknown commits may be failing because the key now exists. Rising conflicts do not always mean more real user collisions.

### 42.3. Read the Existing Owner

Inspect owner/version, tenant, and idempotency digest. Classify into same-operation replay, competing operation, or stale version.

### 42.4. Check Hot Keys/Partitions

Never put plaintext keys into metric labels; use access-controlled sampled traces/hashes alongside engine shard metrics.

### 42.5. Stop Useless Retries

If the condition cannot become true without a state change, return conflict or refresh state; never retry the same `expectedVersion` 1,000 times.

### 42.6. Check for Post-Deploy Logic Bugs

New code might increment `expectedVersion` wrongly or send an incompatible `conditionExpression`. Cross-check deploy timeline, payload validation, request traces, and before/after records.

## 43. Runbook: Retry Storm

### 43.1. Detection

~~~text
Offered logical ops/sec stable.
Physical DB attempts/sec sharply increases.
Retry amplification jumps from 1.05 to 2.8.
DB throttles and p99 rise together.
~~~

### 43.2. Check Nested Retries

Are the HTTP client, gateway, service wrapper, and SDK all retrying independently? A driver upgrade can change retry defaults.

### 43.3. Mitigation

- Enable bounded concurrency and rate limits.
- Reduce or temporarily disable unsafe retries.
- Enforce deadlines and jitter.
- Shed non-critical traffic.
- Never trigger mass kill/replay jobs onto an already struggling origin.

### 43.4. Keep Idempotency and Status Lookup Active

While shedding retry load, preserve `UNKNOWN` reconciliation and duplicate-effect prevention.

### 43.5. Verify After Mitigation

Did physical attempts/sec drop? Did p99/timeouts fall? Is the unknown backlog draining? Are business success and correctness intact?

## 44. Runbook: Origin Healthy Yet API Reports Write Errors

### 44.1. Locate Where Errors Originate

Gateway timeouts? Java GC? Exhausted driver pool? Inter-service network? Cache write failures? Outbox publisher?

### 44.2. Check Commit Evidence

Does the origin operation status/transaction log contain committed records matching `operationId`? If yes, never turn a successful backend write into a business failure just because an HTTP ACK was lost.

### 44.3. Never Delete Committed Data to "Match Logs"

An API "failed" log may result from response loss, not a business decision to undo a transaction. Use proper reconciliation and valid correction workflows if needed.

### 44.4. Check Reads via Replicas/Indexes

An API create succeeded, yet a status `GET` returns `NOT_FOUND` due to GSI/search lag; that is projection/read freshness. Never classify the source write as `UNKNOWN` when the origin commit is clear.

### 44.5. Fix the Response Path

Check client-side connection resets, TLS, proxy/load-balancer timeouts, response buffering, and JSON serialization errors.

## 45. Conditional Error Events Must Include Data Version Context

An update:

~~~text
Order O101 expectedVersion=7
Current source version=8
~~~

The backend rejects the CAS. To diagnose, know:

- Where did the client read version 7 (cache/replica)?
- How much time elapsed between read and update?
- Did another valid update commit version 8?
- Did a retry send version 7 repeatedly?
- Is code overwriting versions from a stale DTO?

### 45.1. If Stale Reads Are Normal

Refresh from the origin or return 409 per API contract. Never retry endlessly without refreshing `expectedVersion`.

### 45.2. If Legitimate Concurrent Writes

Conflict rates reflect real contention. Consider narrowing critical sections, partitioning load, serializing specific commands, or designing commutative operations per invariants.

### 45.3. If Duplicate Retry

A prior update committed version 8 with a lost ACK; retrying `expectedVersion=7` hits a conflict. Reconcile via `operationId`/result version instead of blindly retrying with `expectedVersion=8` if that would apply the effect twice.

### 45.4. Log Current Version Under Access Control

Source versions are usually informative and far less sensitive than raw payloads, yet never emit unbounded IDs/tenants/raw values in metric labels.

## 46. Without Correlation IDs, Retries Are Hard to Investigate

A flow carries identifiers:

~~~text
business operationId = CREATE-O101-CLIENT7
HTTP requestId       = HTTP-174
traceId              = TRACE-A
DB attempt #1        = DBREQ-301
DB attempt #2        = DBREQ-302
~~~

### 46.1. One Operation, Multiple HTTP Requests

A mobile client may re-POST after dropping connectivity, generating a new `requestId`/`traceId` while keeping `operationId` stable.

### 46.2. One HTTP Request, Multiple DB Attempts

The driver auto-retries within one method call; `requestId` stays the same while wire requests carry distinct identifiers.

### 46.3. Metrics Do Not Hold High-Cardinality IDs

`operationId` and `requestId` belong in logs and traces, not `Counter` tags. Dashboards aggregate by operation class, error kind, region, and cohort.

### 46.4. Verification Path

Traces from API to DB status lookup must link via `operationId` or a safe hashed ID so you can trace final outcomes long after the initial trace ended.

## 47. Is Each Error an Event or a State?

A driver timeout is an **event** at `t1`. An unresolved operation is a **state** lasting from `t1` to `t2`.

### 47.1. Event Counters

~~~text
timeouts_total (increment on timeout event)
conditional_conflicts_total (increment on conflict)
retry_attempts_total (increment per retry)
~~~

### 47.2. State Gauges

~~~text
unknown_outcomes_pending
oldest_unknown_age_seconds
reconciliation_queue_depth
~~~

### 47.3. Event/State Mapping

Reconciling an operation to `COMMITTED` does not erase the timeout event that occurred. It decrements the `unknown_outcomes_pending` gauge and increments `reconciliation_completed`.

### 47.4. Avoid Miscounts After Restarts

Derive `unknown_outcomes_pending` from durable operation state or reliable aggregation rather than volatile static in-memory variables wiped on restart. Event counters may reset, and the monitoring backend must handle resets properly.

## 48. Failure Injection: Deliberately Creating Post-Commit ACK Loss

A naive timeout test ("sleep the database for 2 seconds") fails to test unknown commits. You need tests where **the commit genuinely succeeds yet the response never reaches the client**.

### 48.1. Possible Fault Injection Points

~~~text
Before client sends request
After request is sent, before server accepts
After server accepts, before commit
After commit, before response leaves server
After response leaves server, before client receives
After client receives ACK, before service sends HTTP response
~~~

### 48.2. Essential Test Case

~~~text
1. Start logical CREATE with operationId K.
2. Intercept/drop the backend success response after commit.
3. Observe client timeout and classify UNKNOWN.
4. Retry/status-check with same operationId K.
5. Assert exactly one committed business resource/effect.
6. Assert metrics show initial UNKNOWN then COMMITTED.
~~~

### 48.3. Simulate Network Partitions Safely

Test only in isolated/authorized environments with TTLs and cleanup; never sever production links or intentionally overload live customer workloads.

### 48.4. Never Rely on Lucky Timing

Use fault proxies, hooks, or barriers to guarantee commit-before-drop when testing ACK loss. Random latency injection often hits pre-commit failure and misses the riskiest path.

### 48.5. Verify the Origin After Tests

Count committed records and inspect `operationId`/payload digest via authoritative reads. Do not assert only HTTP 500/504 responses.

## 49. Test Matrix: Timeouts, Retries, Conditionals, and `UNKNOWN`

| Test | When does fault occur? | What to verify |
|---|---|---|
| Request rejected before send | Validation | No side effect, no UNKNOWN |
| Connect timeout | Connection never opened | Accurate retry classifier; not mistaken for rollback proof |
| Response lost after commit | After origin commit | UNKNOWN → COMMITTED, zero duplicates |
| Retry same idempotency key | After timeout | Returns prior result |
| Retry different payload, same key | After timeout | Rejects payload mismatch |
| Retry with fresh key | Client bug | Test catches duplicate risk |
| Conditional insert same owner | Attempt #1 commits, ACK lost | Retry conflict reconciled |
| Conditional insert other owner | Competing operation | Returns business conflict |
| CAS stale version | Concurrent writer | Expected rejection, bounded retries |
| Throttle burst | Capacity pressure | Bounded jitter, no storm |
| LWT timeout | Coordinator loses ACK | Does not infer not-applied |
| Redis `INCR` ACK loss | After `INCR` | Does not double-increment for one intent |
| Driver auto-retry | Transient network issue | Physical attempt count accurate |
| Gateway + SDK retry | Two layers retrying | Total amplification measured |
| Region failover | Replication lag | Does not treat Region B absent as proof |
| CDC lag | Origin committed | Projection freshness tracked separately |
| Reconciliation unavailable | Status origin outage | Unresolved persists; age alerts |
| Operation record TTL expiry | Very late retry | No duplicate effects |
| Service restart | Unknown queue persisted | State survives restart |
| Concurrent reconcilers | Concurrency | Single terminal transition |
| Low sample count | Sparse metric window | No noisy ratio alerts |

### 49.1. Test Final Status Does Not Double-Count

If two workers both read `UNKNOWN` and conclude `COMMITTED`, the application must persist only one terminal transition. Event counters may need derivation from transition audits to stay accurate across crashes.

### 49.2. Test Performance Under Faults

Test more than a single operation. Under 10% timeouts at 10,000 ops/sec, watch p99, physical attempts, throttling, queues, and unknown backlog while injection is active.

### 49.3. Test Recovery

Once injection stops, does the unknown backlog drain within SLO? Do retry storms subside? Are there zero duplicates after repair?

## 50. Prometheus: Metric Query Examples Without Mixing Denominators

Suppose the exporter emits counters:

~~~text
db_attempts_total{operation_class="order.create",result="timeout"}
db_attempts_total{operation_class="order.create",result="success"}
db_retry_attempts_total{operation_class="order.create"}
logical_operations_started_total{operation_class="order.create"}
logical_operations_initial_unknown_total{operation_class="order.create"}
~~~

### 50.1. Attempt Timeout Ratio

~~~promql
sum(rate(db_attempts_total{operation_class="order.create",result="timeout"}[5m]))
/
sum(rate(db_attempts_total{operation_class="order.create"}[5m]))
~~~

Ratio over physical attempts, not logical operations.

### 50.2. Retry Amplification

When each logical operation normally issues one base attempt of that DB command type:

~~~promql
sum(rate(db_attempts_total{operation_class="order.create"}[5m]))
/
sum(rate(logical_operations_started_total{operation_class="order.create"}[5m]))
~~~

This is an accurate proxy only when base attempts per operation equal one and windows align. If a business operation normally performs two inserts, count attempts by DB command class or use a dedicated retry counter.

### 50.3. Initial Unknown Ratio

~~~promql
sum(increase(logical_operations_initial_unknown_total{
  operation_class="order.create"
}[1h]))
/
sum(increase(logical_operations_started_total{
  operation_class="order.create"
}[1h]))
~~~

This is a time-window approximation because `unknown` events fire slightly after `started`. For exact cohorts, aggregate durable operation statuses by **start-time cohort** rather than dividing two counters in the same window.

### 50.4. Unresolved Ratio After `T` Needs Cohort-Aware Data

Never divide the gauge `unknown_outcomes_pending` by `rate(logical_operations_started_total)`: units mismatch (count divided by count/sec). Compute from durable state/audit data:

~~~text
SELECT count(logical operations unresolved after T)
     / count(logical operations whose start time <= now-T)
FROM committed operation tracking data
WHERE cohort_start_in_window(...)
~~~

This is pseudocode for the measurement method, not directly runnable SQL on every NoSQL store.

### 50.5. When Denominator Is Zero

Never return 0% and declare health when no writes ran. Dashboards should show no data/insufficient samples; ratio alerts must require minimum traffic volume to avoid noise.

### 50.6. Avoid Nonsensical Metric Arithmetic

Never add attempt-based timeout rate to logical-operation conditional conflict rate and call it "7% error rate". If you need a composite, build a **mutually exclusive outcome taxonomy over the same cohort** first.

## 51. Operational State Table in NoSQL

An operation-tracking table can use these fields:

| Field | Meaning |
|---|---|
| `tenantId` | Authorization and uniqueness scope |
| `operationId` | Stable logical intent ID |
| `operationClass` | `order.create` / `inventory.reserve` |
| `payloadDigest` | Checks retry payload consistency |
| `state` | `IN_PROGRESS`, `COMMITTED`, `REJECTED`, `UNKNOWN` |
| `attemptCount` | Dispatched attempt count (separate by command) |
| `firstAttemptAt` | Start timestamp |
| `firstUnknownAt` | First timestamp outcome became unverified |
| `lastCheckedAt` | Most recent reconciliation check |
| `nextReconcileAt` | Scheduled next check |
| `resourceId` | Created or updated entity ID if applicable |
| `sourceVersion` | Commit/version evidence when known |
| `terminalAt` | When terminal state was verified |
| `errorCategory` | Classified cause |

### 51.1. Never Flip State Purely on Elapsed Time

Never transition `UNKNOWN` → `REJECTED` simply because 5 minutes passed with no result, unless a protocol/consistency guarantee proves the request could not commit.

### 51.2. Atomic Terminal Transitions

Multiple reconcilers may inspect the same record. Use conditional state updates so only one worker moves `UNKNOWN` → `COMMITTED`/`REJECTED` once evidence arrives, preventing backward transitions.

### 51.3. Version Monotonicity

A late event must never revert `COMMITTED` back to `UNKNOWN`. Enforce state-machine rules on terminal states and restrict manual corrections to authorized owners.

### 51.4. Retention

Retain tracking data at least across retry/reconciliation windows, balancing audit retention and privacy policy. Deleting too early allows late retries to trigger duplicate side effects.

### 51.5. Capacity

If every user request writes a tracking record plus reconciliation updates, tracking itself consumes write capacity, indexes, and compaction. Design partition keys and TTLs for the access pattern.

## 52. When to Auto-Fix and When to Escalate to Humans?

### 52.1. Safe to Auto-Reconcile

An Order create with stable `orderId`/`operationId`, matching source record digest, and idempotent downstream steps. A worker can safely mark it `COMMITTED`.

### 52.2. Requires Manual Inspection

A payment provider lacks a reliable idempotency/status API, or two distinct captures exist with unclear ownership. Hold the case as `UNRESOLVED` rather than guessing and firing another capture.

### 52.3. Never Roll Back Outside Authority

Once a mutation commits, undoing it is normally a new business command (cancel/refund), never raw record deletion to make metrics "look clean".

### 52.4. Escalation Criteria

Base escalation on:

- Business severity (payments vs. catalog metadata).
- Age of `UNKNOWN`.
- Financial exposure/volume at risk.
- Any sign of duplicate side effects.
- Likelihood of origin data loss or replica failover.

### 52.5. Safe Investigation

For sensitive commands, perform read-only investigation before mutating. Every manual correction needs an audit trail, authorization, and idempotency for the correction itself.

## 53. Root-Cause Analysis via a Timeline

Suppose a dashboard shows:

~~~text
09:00:00 Product release raises offered write rate.
09:00:15 Top partition CPU/latency increases.
09:00:18 Client socket timeouts increase.
09:00:20 SDK retries double physical attempts.
09:00:23 Conditional conflicts on same hot key increase.
09:00:30 UNKNOWN write backlog starts growing.
09:04:00 Release rolled back; source latency recovers.
09:08:00 Reconciliation backlog drains.
~~~

### 53.1. Root Cause Is Not Always "High Conflicts"

Conflicts here were a downstream symptom of the hot partition and retries. Fixing conflict catch blocks will not cure partition design or traffic spikes.

### 53.2. Measure Before/After Rollback

Compare actual logical throughput, retry amplification, p99, conditional conflicts by operation class, and unknown backlog.

### 53.3. Preserve Evidence

Retain deployment markers, metrics/traces within retention, client/driver versions, and source commit audits. Most timeout triage requires zero PII or raw payloads.

### 53.4. Quantify Customer Impact

How many logical operations entered `UNKNOWN`? How many later confirmed `COMMITTED`? Were there any duplicate effects? How long did resolution take?

## 54. Common Anti-Patterns

| Anti-pattern | Consequence | Replacement |
|---|---|---|
| Catch timeout and return `FAILED` | Committed write reported missing | `UNKNOWN` state + reconciliation |
| Retry with a new ID each time | Duplicate orders/payments | Stable `operationId` |
| Unbounded driver + service retries | Retry storm | Shared deadline, budget, backoff |
| Treating every 409/condition failure as an outage | False alerts | Separate business vs. infra errors |
| Treating duplicate key always as failed retry | Misses committed first attempt | Read owner/payload digest |
| Counting SDK attempts as business throughput | Counts one intent multiple times | Separate logical vs. physical metrics |
| One catch-all `errors_total` counter | Impossible to diagnose cause | Controlled error taxonomy |
| Counting `UNKNOWN` as failed | Skews success rate | Three-state outcome model |
| Counting `UNKNOWN` as successful ("probably committed") | Hides correctness risk | Pending + reconciliation |
| Counting retry successes as new writes | Inflates throughput | Operation-level terminal status |
| Exposing raw `operationId`/email in metric labels | High cardinality, PII leakage | Structured logs + safe tags |
| Not tracking `UNKNOWN` age | Cases stuck for hours unnoticed | Backlog/oldest age/SLO |
| Continuously raising timeouts to hide errors | Queues grow and UX degrades | Find bottleneck, bound concurrency |
| Retrying CAS with stale `expectedVersion` endlessly | Cannot succeed without refresh | 409/refresh/merge |
| Checking search `NOT_FOUND` to verify create | False negative from indexing lag | Origin authority |
| Checking eventual Region B `NOT_FOUND` after Region A write | False conclusion | Home region/consistency |
| Treating absent status record as uncommitted | Status may lag behind origin | Atomic status or strong evidence |
| Metric shows `retries=0` while SDK auto-retries | Hides amplification | Driver telemetry |
| Dropping 5xx/timeouts from latency distributions | SLO looks artificially rosy | Dedicated error/timeout budgets |
| Storing operation tracking in evictable Redis cache | Loses proof | Durable storage |
| Dropping `UNKNOWN` queue on process restart | Loses reconciliation | Persisted state/checkpoints |
| Counting reconciliation attempts as unknown cases | Wrong denominator | Unique `operationId` |
| Never testing post-commit ACK loss | Duplicate retries go undetected | ACK-loss fault injection |
| Testing only single-threaded unit tests | Misses terminal transition races | Multi-worker conditional tests |
| Treating HTTP 202 `PENDING` as committed | Conflates accepted and committed | Explicit operation contract |
| Skipping correction audits | Untraceable data edits | Audited domain commands |

## 55. Pre-Deployment Observability Design Checklist

### 55.1. Operation Semantics

- Are logical operations and physical attempts defined separately?
- Is `operationId`/idempotency key stable across all retries?
- Does `UNKNOWN` exist alongside `SUCCESS`/`FAILED`?
- Which origin/durability semantics prove commit?
- Are conditional rejections classified by business reason?

### 55.2. Retries

- Does the driver/SDK auto-retry?
- Do the gateway/service/client retry independently?
- Are overall deadline, max attempts, jitter, and retry budget configured?
- For non-idempotent mutations, are retries safe?
- Does the client preserve payload and `operationId` on retry?

### 55.3. Metrics

- Are attempt timeout ratio and logical timeout ratio separated?
- Is retry amplification measured per DB command class?
- Are attempt-level and business-level conditional conflicts separated?
- Do initial unknown ratio and unresolved-after-`T` ratio use clear cohorts?
- Do dashboards track backlog, oldest age, and resolution latency?
- Are p99, throttling, node/partition metrics, and error taxonomy covered?

### 55.4. Logs / Traces

- Do traces link `attemptNumber` and logical operation?
- Do logs record failure cause, error labels, region, and latency?
- Are metric labels free of PII and raw keys?
- Does evidence survive process restarts and failovers?

### 55.5. Operations

- Is there an endpoint/status lookup for reconciliation?
- Are terminal transitions atomic with adequate retention?
- Are runbooks ready for unknown writes, retry storms, and conditional conflicts?
- Are ACK loss, stale replicas, region failover, and transaction ambiguity tested?
- Are duplicate business effects and post-recovery correctness verified?

## 56. Do Small Systems Need Every Metric?

You do not need the entire stack on day one. Prioritize by risk:

### Baseline Tier

- Logical request counts and final outcomes.
- Database attempt errors and latency.
- Timeout and retry counts.
- Conditional failure rates by operation class.
- Protected logs carrying `traceId` and stable `operationId`.

### Business-Critical Transaction Tier

- Durable idempotency records.
- Initial `UNKNOWN` and unresolved aging metrics.
- Reconciliation worker and status endpoint.
- Duplicate-effect detectors.
- Post-commit fault-injection tests.

### Large Distributed Tier

- Per-Region / per-partition dashboards.
- Driver-level retry amplification.
- Cross-service Saga/outbox/CDC lineage.
- Cohort-based SLOs, runbooks, and automated safe reconciliation.

Choose based on business criticality; a low-traffic payment service still needs stronger unknown-write correctness than a massive product catalog.

## 57. Exercise 1 — Timeout Does Not Equal Rollback

A Java service creates Order O101 via insert. The backend commits O101, then the ACK is lost. The driver throws a read timeout; the API returns HTTP 504.

1. What is the physical attempt's outcome?
2. What is the right logical operation state the moment the API sees the timeout?
3. May it transition straight to `FAILED`?
4. If the client retries with `orderId=O102`, what risk arises?
5. Propose a stable `operationId` and status lookup to return the final outcome.
6. Which metrics increment at timeout time and when reconciliation finishes?

## 58. Exercise 2 — Distinguishing Timeout Types

Scenarios:

~~~text
A. Server selection timeout before any command sent.
B. Timeout waiting for pooled connection.
C. Socket read timeout after request was dispatched.
D. HTTP gateway deadline exceeded after service committed.
E. Conditional update returned version conflict.
F. Database returned throttling response.
~~~

1. Which cases are certain no DB command was sent if instrumentation confirms?
2. Which cases risk an unknown commit?
3. Which case is a definite conditional rejection?
4. Which case calls for capacity backoff?
5. Map each to `REQUEST_NOT_SENT`, `OUTCOME_UNKNOWN`, `CONDITION_REJECTED`, and `THROTTLED`.

## 59. Exercise 3 — Retry Amplification

A system records:

~~~text
Logical writes initiated:       10,000
First DB attempts:              10,000
Retry attempts:                  2,500
Total physical DB attempts:     12,500
Logical operations with retry:   1,800
~~~

1. Compute attempts per logical write.
2. Compute the retry fraction of total attempts.
3. Compute the fraction of logical operations that retried.
4. Why do these three metrics differ?
5. If one operation has 10 retries, how much does it contribute to each numerator?
6. If every logical write normally executes two DB calls, how must the amplification formula change?

## 60. Exercise 4 — Initial vs. Post-Reconciliation Unknown Ratio

A cohort has 2,000 logical writes. After the first deadline:

~~~text
120 operations UNKNOWN.
Among the 120:
  110 verified COMMITTED.
    8 verified DEFINITELY_REJECTED.
    2 remain UNKNOWN after 60 seconds.
~~~

1. Compute `U_initial`.
2. Compute `U_unresolved(60s)` once the whole cohort has aged 60 seconds.
3. Should all 120 be treated as write failures?
4. Why doesn't finalizing as `COMMITTED` erase the timeout event?
5. Draw state transitions for all three outcome paths.
6. If an operation remains `UNKNOWN` past 24 hours, what alert should fire?

## 61. Exercise 5 — Cohort Bias

Between 10:00 and 10:01, 1,000 new operations start; only 200 have aged 60 seconds when the dashboard samples.

1. Can you compute `U_unresolved(60s)` across all 1,000 operations?
2. How should the right denominator be selected?
3. When started and unknown events land in different minutes, what flaw affects rate-of-counters ratios?
4. Design a query over durable operation records.
5. When sample counts are tiny, what safeguards do ratio alerts need?

## 62. Exercise 6 — Conditional Failure on Retry

Timeline:

~~~text
t1 PutItem if attribute_not_exists(PK) sent.
t2 Backend commits Order O101.
t3 Response lost -> client timeout.
t4 Client retries same conditional PutItem.
t5 Backend says ConditionalCheckFailed.
~~~

1. Did attempt #2 commit?
2. Can you conclude the logical `CREATE` failed?
3. Which item must be read to verify ownership?
4. If the existing `operationId` matches the request, what is the final result?
5. If the existing `operationId` belongs to another request, how should you respond?
6. If an eventual read has not seen the item yet, may you cache `NOT_FOUND`?

## 63. Exercise 7 — Optimistic Concurrency

Order v7 has status `DRAFT`. Writers A and B both read v7; A confirms the Order to v8, while B tries to cancel with `expectedVersion=7`.

1. What does A's successful conditional update mean?
2. Is B receiving a version conflict a database outage?
3. If B retries `version=7` ten times, what happens?
4. When should you refresh state and return 409 or merge per domain rules?
5. If A timed out after committing and then retried, could the version conflict be a replay success?
6. Propose a metric distinguishing legitimate concurrent conflicts from stale retries.

## 64. Exercise 8 — Cassandra LWT

A service executes:

~~~sql
INSERT INTO username_claims (tenant_id, username, owner_id)
VALUES ('T17', 'alice', 'U101')
IF NOT EXISTS;
~~~

The request times out. A retry receives `applied=false`.

1. What does `applied=false` on the retry say about that attempt?
2. Why can't you conclude the first attempt was not applied?
3. Read `ownerId` to classify same-owner replay vs. other-owner conflict.
4. How does LWT contention differ from normal write throughput?
5. How should read consistency and serial consistency be recorded in benchmarks and logs?
6. If ownership changes between attempts, what generation/fencing is needed?

## 65. Exercise 9 — Redis Increment After ACK Loss

A client sends:

~~~text
INCRBY inventory:counter 1
~~~

Redis executes it, but the ACK never arrives. The client retries `INCRBY`.

1. By how many units might the counter have incremented?
2. Why doesn't an atomic command guarantee idempotency?
3. Design a Lua script combining an `operationId` marker and increment in one atomic Redis execution.
4. If the marker key has a short TTL and a retry arrives very late, what duplicate risk returns?
5. If Redis is a cache rather than an authority, should it serve as the sole ledger?
6. Which retry and duplicate-effect metrics should you track?

## 66. Exercise 10 — MongoDB Duplicate Key

A MongoDB origin has a unique index on `(tenantId, orderNumber)`. An insert hits a network timeout; a retry resubmits the same `orderNumber` and gets a duplicate key error.

1. Who might have caused the duplicate key?
2. Must you read the existing document and check `operationId`/`payloadDigest`?
3. If the existing document belongs to the first request, what should the API return?
4. If it belongs to a different request, what should the API return?
5. How do driver retryable writes differ from application idempotency?
6. How should a transaction commit carrying `UnknownTransactionCommitResult` be handled?

## 67. Exercise 11 — DynamoDB GSI and Wrong Reconciliation

A `PutItem` commits on the base table. The client times out. The service queries a GSI by `externalId`, gets empty results, and concludes "not committed".

1. Does an empty GSI prove the base table lacks the record?
2. Can you use a strongly consistent `GetItem` by known PK where the API supports it?
3. If you lack the PK yet, how should you design the operation claim/status record?
4. Why is retrying `PutItem` with a new ID dangerous?
5. How do you monitor GSI propagation lag separately from origin `UNKNOWN`?

## 68. Exercise 12 — Retry Storm

A system receives 10,000 logical writes/sec. As DB p99 climbs, 40% of first attempts time out and every error retries twice with no overall deadline cap.

1. Estimate physical attempts/sec if every initial timeout fires two extra attempts (assuming retries do not time out).
2. If retries also time out, why can actual load climb even higher?
3. If both gateway and SDK retry, how do attempts compound?
4. Propose jitter, a retry budget, rate limiting, and max outstanding bounds.
5. Which metrics show offered RPS stayed flat while DB attempts surged?
6. Should you immediately 10× timeouts to "reduce errors"? Why or why not?

## 69. Exercise 13 — Four-Signal Dashboard

Design a dashboard for a reservation service with these metrics:

~~~text
HTTP logical requests
DB physical attempts
Driver socket timeouts
SDK retries
CAS version conflicts
Unresolved bookings
Duplicate booking effects
~~~

1. Choose Counter/Gauge/Histogram for each signal.
2. Specify denominators for attempt timeout rate vs. logical timeout rate.
3. Design a cohort-based `U_unresolved(5min)` metric.
4. Add breakdowns by `operationClass`, Region, and tenant tier.
5. Which labels carry cardinality or PII risks?
6. Propose three alerts with clear runbooks.

## 70. Exercise 14 — Tracing Multiple Attempts

A trace:

~~~text
POST /orders operationId=K
  DB attempt #1 -> socket timeout 700ms
  backoff -> 100ms
  DB attempt #2 -> conditional conflict 50ms
  status lookup -> committed 80ms
~~~

1. What is the root logical outcome if the status record confirms matching `K`/payload?
2. Which attempt spans should record `ERROR` or conflict?
3. Why must the parent logical operation not be marked failed solely because a child attempt timed out?
4. Roughly what is the end-to-end latency, ignoring overhead?
5. Which fields belong as span attributes vs. protected logs only?
6. If trace sampling drops the first HTTP request while retaining the second retry trace, how do you correlate them via `operationId`?

## 71. Exercise 15 — PromQL and Denominators

Metrics over 5 minutes:

~~~text
db attempts: 12,000
attempt timeouts: 600
logical operations initiated: 10,000
logical operations with at least one timeout: 450
logical operations initially UNKNOWN: 120
logical operations unresolved after 60s in matured cohort: 10
matured cohort size: 9,000
~~~

1. Compute attempt timeout ratio.
2. Compute logical timeout ratio.
3. Compute attempts per logical operation, assuming one base attempt per logical operation.
4. Compute `U_initial`.
5. Compute `U_unresolved(60s)` on the matured cohort.
6. Why can't you divide `unknown_outcomes_pending` by attempts/sec?
7. Write a PromQL query for attempt timeout ratio by `operationClass`.

## 72. Exercise 16 — Origin vs. Projection

Order Service commits O101 v8. An outbox event has not yet been applied by the search index. Client search `GET` returns `NOT_FOUND`, while the authoritative Order API returns `FOUND`.

1. Is the source write `UNKNOWN` when commit evidence exists?
2. How does search freshness differ from source write outcome?
3. Which CDC/outbox/search metrics should be recorded?
4. Should you retry `CreateOrder` simply because search hasn't seen it yet?
5. If the search index receives the event twice, should it create two orders?
6. Design a read-your-writes API flow independent of immediate search refresh.

## 73. Exercise 17 — Multi-Region

Region A accepts a conditional create and ACKs success. Region B has not replicated yet; a client hitting B sees no record and retries with a new ID.

1. Why is Region B `NOT_FOUND` insufficient to conclude A did not commit?
2. If a global table uses eventual conflict resolution, which business invariants are at risk?
3. Propose home-Region/operation routing to preserve authority.
4. When Region A fails over, what role do fencing/epochs play?
5. Propose metric breakdowns by Region and consistency mode.
6. How do you reconcile when operation status resides only in the impaired Region?

## 74. Exercise 18 — Unknown Outcome in a Saga

Checkout includes:

~~~text
OrderCreated
ReserveInventory
CapturePayment
ArrangeShipment
~~~

The Payment Provider captured funds, yet the response timed out; Order Service remains `PENDING`.

1. Which owner determines the payment outcome?
2. Should you invoke `CapturePayment` again with a new `operationId`?
3. How are the provider idempotency key and status endpoint used?
4. Which states does the Saga orchestrator need?
5. If shipment fails after capture, is compensation/refund an ACID rollback?
6. Design metrics for `UNKNOWN` payments, duplicate captures, and reconciliation latency.

## 75. Exercise 19 — Post-Commit Fault Injection

Design an integration test for `CreateOrder` across the Java service and NoSQL:

~~~text
1. Send create operation K.
2. Backend commits O101.
3. Fault proxy drops ACK.
4. Client sees timeout.
5. Service retries/reconciles.
~~~

1. How do you guarantee fault injection triggers **after commit**, not before?
2. What test assertions check the final business record count?
3. What test assertions check operation state transitions?
4. Which metrics increment at initial timeout, retry/status lookup, and terminal outcome?
5. If two reconcilers run concurrently, how do you prevent duplicate terminal transitions?
6. Across a service restart, does the unresolved task survive?
7. After turning off fault injection, how should you verify retry backlog and drain rate?

## 76. Exercise 20 — Analyzing a Production Incident

A SaaS service processes 5,000 logical operations/sec. Post-deploy telemetry:

~~~text
Before:
  DB attempt p99            = 80ms
  Retry amplification       = 1.03x
  Conditional conflict rate = 2% of CAS attempts
  Unknown after 60s         = 0.01%

After:
  DB attempt p99            = 950ms
  Retry amplification       = 2.70x
  Conditional conflict rate = 18% of CAS attempts
  Unknown after 60s         = 0.9%
  One shard CPU             = 100%
  Average cluster CPU       = 43%
~~~

1. Can you conclude the whole database cluster is CPU-starved?
2. What causal links should you investigate among hot shard, latency, timeouts, retries, and conditional conflicts?
3. Why shouldn't you raise `maxAttempts`?
4. Propose immediate mitigations that preserve reconciliation capability.
5. Which metrics and traces uncover hot shards/partitions?
6. How do you verify whether the 18% conditional conflicts are real contention vs. post-commit retries?
7. Outline a rollback/canary plan and controlled A/B load test.
8. Draft a post-incident report covering `UNKNOWN` count, resolution time, and duplicate effects.

## 77. Exercise 21 — Designing a Record-Creation API Contract

A `POST /orders` API must operate safely when mobile clients drop connectivity and auto-retry minutes later.

Requirements:

1. Define `operationId`, tenant scope, and payload digest.
2. Define states `IN_PROGRESS`, `COMMITTED`, `REJECTED`, and `UNKNOWN`.
3. Design the operation-status lookup endpoint.
4. Define durability and retention for idempotency results.
5. Define the HTTP response when accepted yet commit remains unverified.
6. Specify when retrying with the same key is valid vs. when reconciliation is required.
7. Design cohort-based `U_initial` and `U_unresolved(T)` metrics.
8. Design unresolved backlog/age alerts and a manual correction runbook.

## 78. Summary

Monitoring timeouts and retries in NoSQL is more than counting exceptions. A transport-layer failure can still leave committed side effects; a conditional rejection can mean the database enforced an invariant properly. Accurate diagnosis requires treating **business truth**, **each DB attempt**, and **commit evidence** as separate layers.

Key takeaways:

1. **Timeouts do not prove rollback.** Once a request is dispatched, response loss leaves clients unable to tell whether the backend committed.
2. **`UNKNOWN` is not `FAILED`.** Preserve uncertainty, query the authoritative source, and finalize only with evidence.
3. **Logical operations differ from physical attempts.** One user order may trigger multiple driver calls via retries or status checks; never count them as multiple orders.
4. **Compute ratios with matching denominators.** `AttemptTimeoutRate`, `LogicalTimeoutRate`, `RetryAmplification`, `ConditionalConflictRate`, `U_initial`, and `U_unresolved(T)` answer distinct questions.
5. **Track cohorts and `UNKNOWN` age.** A low unknown percentage is unsafe if payment operations remain unresolved for hours.
6. **Conditional failures are not outages by default.** CAS version mismatches, unique-key conflicts, and insufficient stock can reflect normal domain rules or contention; classify by operation class.
7. **A retry condition conflict can be indirect proof of an earlier commit.** Read `operationId`, payload digest, and owner/generation to verify.
8. **An idempotency key is the identity of intent.** Keep it stable across network retries, gateway retries, and background reprocessing; a unique DB `_id` alone does not prevent duplicate logical actions.
9. **Retries need budgets and jitter.** Retry storms slow backends down further, while huge timeouts fail to cure hot shards, capacity limits, or network faults.
10. **Drivers and applications retry independently.** Instrument both wire/SDK attempts and logical outcomes to see true amplification.
11. **NoSQL engines differ in semantics.** MongoDB retryable writes/transaction labels, DynamoDB condition/transaction tokens, Cassandra LWTs, and Redis `INCR`/`SET NX` each need tailored classifiers.
12. **Replicas and search indexes do not verify every write.** An eventual `NOT_FOUND` does not prove an origin commit failed.
13. **Metrics, logs, and traces complement each other.** Counters/gauges/histograms show patterns; structured logs/traces pinpoint individual operations via protected IDs.
14. **Measure correctness, not just throughput.** Duplicate business effects, false failures, aging unknowns, and confirmed-missing-after-ACK can outweigh p99.
15. **Fault injection must include post-commit ACK loss.** That is the direct way to catch duplicate retries and false `FAILED` reporting.
16. **Reconciliation is a stateful workflow.** Maintain audit trails, backoff, atomic terminal transitions, retention, and escalation; never let `UNKNOWN` vanish on worker restarts.

The pivotal question whenever a write times out is:

> **"What do we know for sure about the sent attempt, what do we know about the logical operation, what evidence proves whether the mutation committed, and what safeguard lets us retry without duplicating business side effects?"**







