# Distributed limiter state

A limit stating "each account may send only a certain number of requests within a time period" requires state to remember requests that have already occurred. When the recovery service runs across multiple instances, that state must reflect a single shared budget rather than each instance granting its own separate budget.

**Distributed limiter state** comprises the data and coordination mechanisms used to make rate-limiting decisions in a distributed system. The problem is not simply putting a counter in Redis or a database. You must determine who has authority to update, which operations must be atomic, how long data persists, and what the system does when the outcome of an update is uncertain.

In account recovery, state discrepancies can cause excessive SMS sends, extra code-guessing attempts, or legitimate users being throttled improperly. Guarantee levels must be chosen based on the meaning of the action, not solely on processing speed.

## 1. Why does local state fail to represent a shared budget?

Suppose an illustrative policy allows at most 5 sends in a window for the same recipient. The service has 3 instances, each maintaining its own counter.

If requests are evenly distributed, all three instances may allow 5 sends, producing 15 sends total. When autoscaling adds instances or processes restart, additional local budgets can appear.

These numbers only illustrate the effect of splitting state, not recommended thresholds for recovery.

~~~text
                         ┌─ Instance A: counter A
Requests for same target ├─ Instance B: counter B
                         └─ Instance C: counter C

If A, B, and C do not coordinate:
  each may assume budget still remains.
~~~

Sticky sessions do not fully solve the problem. Clients can switch connections, another API path can hit a different instance, and failover can shift traffic to a node with no history.

Local state remains useful for protecting an instance's own resources or shedding inbound load. Label its scope accurately rather than treating it as a system-wide limit.

## 2. Which state must be shared?

Before choosing a data store, define the semantics of the budget:

| Budget type | Data to represent | What goes wrong if state is lost |
| --- | --- | --- |
| Recovery initiation requests | Request count by entity and time | Excessive probing or request creation |
| Sending email, SMS, or calls | Permitted, reserved, or executed sends | Amplified side effects and cost |
| OTP or backup-code attempts | Attempt history per security scope | Extra evidence-guessing opportunities |
| Resend within transaction | Most recent send, next permitted time | Burst sends or overly long user blocks |
| Provider budget | Allocated or consumed resource share | Exceeding capacity or expected cost |
| Operation idempotency | Mapping between operation and recorded outcome | Retries double-charge or repeat execution |

Not all of the above data must reside in the same store. A load-shedding limiter may tolerate error margins that a security attempt counter cannot accept.

Used token state, consumed challenges, and revoked sessions carry distinct semantics. Never lump them into a counter cache and allow them to reset by default whenever the cache disappears.

## 3. Stable identifiers determine shareability

Two instances only share a budget if they compute the exact same entity and the exact same rule.

A conceptual key may consist of:

~~~text
namespace / tenant / operation / subjectType / subjectReference
~~~

For example, SMS sending limits and OTP attempt limits need separate purposes. One tenant's budget must never accidentally be shared with another tenant.

Elements that must be consistent:

- Account-system identifier normalization rules.
- Authoritative sources for resolving tenants and network addresses.
- How endpoints map to the same business operation.
- Cost units, time windows, and algorithms.
- How data is interpreted when policies or schemas change.

Do not rewrite emails using another provider's rules. Do not trust network address headers arbitrarily declared by the client.

HMAC can be used for identifier references in key names to avoid storing raw emails or phone numbers in the limiter store. Those references remain linkable and must be protected.

Changing the HMAC secret or namespace can give the same entity a fresh key and re-grant its budget. Key rotation requires a state-transition plan; do not simply swap config and treat old history as irrelevant.

## 4. The decision point must combine check and update

The following pattern has a race condition even if every instance reads the same Redis:

~~~text
A reads remaining attempts: 1
B reads remaining attempts: 1

A allows and writes 0 remaining
B also allows and writes 0 remaining
~~~

The final value is still 0, yet two operations were authorized.

An operation with equivalent semantics to the following is needed:

~~~text
tryAcquire(key, cost):
  read current state
  apply time and policy rules
  check budget
  if sufficient: deduct or reserve budget
  persist state and appropriate expiration
  return decision
~~~

This decision logic must be coordinated atomically within the scope required by policy, such as via transactions with proper locking, conditional updates, or execution inside the data store.

Redis provides atomic Lua script execution; while a script runs, other operations on the server are blocked. It is a tool for combining reads and writes, not a reason to put long or unbounded work inside scripts. See [Redis: Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/).

Atomicity in the limiter store does not cover an external SMS call or a transaction in another database. Those boundaries must be designed separately.

## 5. Different algorithms require different state

| Algorithm | Core state | Distributed environment considerations |
| --- | --- | --- |
| Fixed window | Window ID and counter | Counter increments must coordinate; window edges can cause bursts |
| Sliding log | Events within the evaluation interval | Must prune old entries and bound size |
| Approximate sliding window | Interval counters with weights | Approximation error must be acceptable and understood |
| Token bucket | Current token count and refill timestamp | Refill calculation, deduction, and timestamp writes must stay consistent |
| Resend cooldown | Next allowed time or recorded send time | Prevent concurrent requests from claiming the same slot |

You cannot switch algorithms merely by renaming configuration if old data is still interpreted under the previous algorithm.

For fixed-window counters, define clearly whether every attempt or only admitted operations are counted. Incrementing rejected requests may fit anti-probing budgets, but does not share the same meaning as "how many SMS were sent."

## 6. Token bucket example with system-controlled time

The model below illustrates a bucket with capacity, refill rate, and cost. It is not complete library code:

~~~text
Within an atomic operation:

  validate policy and cost
  state = read bucket

  if bucket is genuinely eligible to initialize:
      tokens = capacity
      lastRefill = trustedNow

  effectiveNow = max(trustedNow, lastRefill)
  elapsed = effectiveNow - lastRefill

  available = min(capacity, tokens + elapsed * refillRate)

  if available >= cost:
      available = available - cost
      decision = ALLOW
  else:
      decision = DENY

  write available and effectiveNow
  set retention period per bucket semantics
  return decision
~~~

Client-submitted time must not govern refills. Instances must use a time source or time-handling mechanism designed consistently for the decision point.

Keeping the timestamp monotonic avoids one class of backward-clock bugs, but does not solve all clock issues. If the authoritative clock jumps far forward, buckets can refill prematurely. The architecture must consider both clock skew and store behavior across node changes.

Units must also match consistently. Mixing seconds with milliseconds or rounding tokens differently across versions can yield unexpected admission levels. If using integer units to represent fractional tokens, define bounds and rounding behavior.

## 7. TTL is part of the policy

TTL is not just memory-cleanup optimization. When a key disappears, the system typically initializes fresh state; that can re-grant permissions.

### Fixed window

Retention duration must cover the window the counter represents. If every read inadvertently pushes expiration forward, the policy can morph from a fixed window into an extended lockout.

### Token bucket

If a key expires before the bucket has refilled completely, reinitializing at full capacity grants extra budget.

One way to think about it is deleting state only when it no longer differs from a bucket eligible to initialize full. With a positive refill rate and unchanged policy, the time until self-refill depends on missing tokens. Retention periods must account for that alongside operational requirements.

### Evidence-attempt counters

State retention must match the evidence lifecycle and aggregate policy. If a transaction or token remains valid while its counter vanishes early, the caller may gain extra attempts.

Never equate "key not found" with "no request ever happened." Keys can disappear due to policy expiration, eviction, administrative action, or data loss. Those causes mean something very different from a security boundary.

Similarly, never let every rejected request extend the restriction duration indefinitely. Outsiders can exploit that to keep a victim unable to recover.

## 8. Replication and failover can lose history

A primary may record a consumed attempt while the replica has not yet received the update. If failover occurs in that gap, the new primary may serve stale state.

~~~text
Primary P: granted attempt, new state is out of budget.
Replica R: still holds old copy saying more can be granted.

P fails.
R is promoted.
Next request may be granted based on missing history.
~~~

Redis uses asynchronous replication. Its documentation also notes that `WAIT` does not turn instances into a strongly consistent system; acknowledged writes can still be lost on failover depending on configuration. See [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

This leads to an architectural decision:

- For load protection, a clearly evaluated margin of error paired with additional limit layers may be acceptable.
- For security attempt limits or budgets needing strict guarantees, choose a store with matching guarantees or an additional durable control boundary.
- Never infer a strict error bound solely from enabling replicas; repeated faults and network partitions can invalidate simple assumptions.

Reading replicas to draw charts may be fine. Reading stale state and using it to grant fresh privileges is a different decision.

## 9. Multiple limit dimensions do not automatically become one transaction

A recovery operation may simultaneously require budgets by source, recipient, tenant, and global provider. Those keys are often distributed across different places.

In Redis Cluster, multi-key operations must account for hash slots. Hash tags allow co-locating keys into the same slot to support this, though packing too much data into one slot can create hotspots. See [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/#hash-tags).

A layout suited for per-account counters might not suit service-wide budgets. You cannot assume one Lua script spans all keys across all shards.

Design options may include:

| Approach | Trade-off |
| --- | --- |
| A centralized decision-coordination service | Clear coordination point, but requires capacity and availability management |
| Independent limiter layers, allowing only when all layers pass | Earlier layer may deduct budget before a later layer rejects |
| Per-dimension reservations followed by confirmation | Must handle expiration, retries, and uncertain outcomes |
| Allocating small sub-budgets from center to regions | Reduces remote calls, but must bound total grants and allocation lifecycle |

If policy counts all attempts, having an early layer charge a request that a later layer rejects may be intentional. If policy counts permitted side effects, different accounting rules are needed.

Never refund budgets via an arbitrary decrement command. Only release the exact reservation belonging to that operation; otherwise concurrent retries can manufacture extra budget.

## 10. Timeout means unknown, not necessarily un-updated

A request to the limiter store may execute while the response is lost. A client seeing a timeout and retrying can be charged twice.

~~~text
Application sends acquire for operation X.
Data store deducts budget.
Response is lost.

Application does not know whether X was granted.
~~~

For operations needing duplicate-charge protection, use an operation ID bound to the scope and store decision outcomes for an appropriate window. When retrying the same operation, look up the matching outcome instead of automatically deducting again.

Client-supplied IDs must not allow bypassing all limits. Control size, scope, retention, and continuous minting of new IDs. A decision authorizing one send is also not a license to resend multiple times.

The limiter and side effects still have two separate states:

- Granted budget does not prove an SMS was sent.
- A provider timeout does not prove an SMS was not sent.
- Refunding budget too early can push total side effects past policy.

With queue-based workflows, reservations, job status, and execution-side idempotency must coordinate. You cannot infer "exactly-once execution" solely because a counter updated atomically.

## 11. Choosing behavior when state cannot be retrieved

Both extreme reactions carry risks:

**Always allow:** limiter-store errors can turn send or code-attempt endpoints into unlimited paths.

**Always block everything:** a single component outage can prevent someone holding a valid token from finishing, even when the token-verification store still works.

Behavior should be defined per operation:

| Operation | Illustrative fallback direction |
| --- | --- |
| Creating new costly sends | Temporarily reject or delay under a designed fallback budget |
| Short-code attempts when attempt counts cannot be controlled | Do not bypass anti-guessing conditions |
| Reading already-protected state | May continue within appropriate local resource limits |
| Using a valid high-entropy token | Proceed only if policy and authoritative security-state checks still pass |
| Replacing MFA or passkeys | Do not relax verification requirements just because the limiter failed |

This table is a classification guide, not automatic permission to wave a category of requests through.

If using local fallback budgets, know the total instance count and how long the fallback applies. Each instance having "a few attempts" alongside unconstrained autoscaling can create an uncontrolled total budget.

Network partitions must also not let every region initialize the full global budget independently. If prioritizing availability, explicitly define the tolerated overshoot or allocation split.

## 12. Policy rollouts and protecting the state store

A rolling deployment can have old and new versions handling requests simultaneously. If each version uses a separate namespace, an account can effectively receive two budgets at once.

A compatibility strategy is needed:

- Keep entity identifiers stable when code changes do not alter policy semantics.
- Record state schemas or versions when needed.
- Migrate data using rules that do not automatically reset history.
- Specify which version may write when algorithms change.
- Treat changes to capacity, window duration, and cost as semantic changes.

The limiter store itself must be protected from resource abuse. Bound input lengths, lock hold times, and generated value counts. For hot keys, evaluate coordination-point capacity; for arbitrary distributed keys, avoid unbounded cardinality.

Never give clients direct write access to counters or TTLs. Administrative deletion permissions must also be controlled because deleting state can re-grant budgets.

Observability metrics can include decision latency, timeouts, failover errors, bucket initializations, evictions, and legitimate recovery completion rates. Never place emails, OTPs, or tokens in metric labels or logs.

## 13. Example: resend across two instances and a delayed job

Mai loses her authentication device and requests a resend of instructions. Two retry requests arrive at instances A and B.

Both call the decision point for the same recipient and operation. The atomic mechanism grants only the appropriate budget share; if the two requests are genuinely the same operation with bound idempotency, they reference the same outcome rather than creating two independent send authorizations.

An authorized job is delayed in the queue. When it runs, the system checks reservation state and current conditions before calling the provider. A delayed job must not treat an expired reservation as a permanent send authorization.

Meanwhile, if the limiter store fails over and loses recent history, the system acts according to the guarantee level chosen for notification delivery. It does not use that missing history to reinitialize OTP attempt counts or make an already-used token valid again.

The example shows that limiter state is meaningful only when tied to the same entity, the same algorithm, and the same authorization boundaries. Shared storage, atomic operations, retention periods, and failure behavior must work together so limits retain their meaning when traffic flows across multiple processes.
