# Rate limit

## 1. Objective and scope

Rate limiting is a mechanism that restricts the number or cost of accepted actions within a time interval under a defined scope. A scope may be a network address, user, API key, tenant, API group, or entire service.

In security requirements design, the statement "the API must have rate limiting" does not specify what the system must protect. A per-instance limit may fail a cluster-wide budget; an IP-only limit can impact an entire organization behind NAT; a limit applied after an expensive query arrives too late to protect that resource.

A complete requirement must state the counted action, identity used for grouping, algorithm or limit characteristics, thresholds, denial behavior, and verification evidence under concurrency.

After this lesson, learners can:

- Translate API abuse and resource exhaustion risks into measurable limit policies.
- Distinguish request rate, burst, concurrency limits, long-term quotas, and request size limits.
- Choose counting keys from trusted sources and define cluster-wide scope.
- Understand characteristics of fixed window, sliding window, and token bucket.
- Specify over-limit responses, counter-failure behavior, and acceptance criteria.

Numeric values in this lesson are design examples illustrating how to write requirements. Real thresholds must derive from system capacity, legitimate behavior, risk level, and product commitments.

## 2. What does rate limiting protect?

### 2.1. Resources and service availability

A search API can trigger database queries, an export API can build huge files, and a notification API can consume provider quotas. If callers can invoke without bounds, permission to use a feature can become an ability to monopolize resources or generate unexpected costs.

Rate limits place a budget on behavior over time. This budget helps preserve availability for other user groups and keeps resource consumption explicitly bounded.

However, rate limits do not automatically make a single request cheap. An allowed request can still be very expensive if query complexity, payload size, or subtask counts remain unbounded.

### 2.2. Functional abuse

Behaviors such as repeated credential guessing, sending verification codes too frequently, bulk data scraping, or high-frequency automated task creation all involve time and volume dimensions.

Limits must bind to the actual business action. If the same code-sending operation can be invoked via multiple endpoints, placing separate counters on each URL lets callers stack budgets unintentionally.

### 2.3. Fairness

One high-volume tenant should not automatically consume all serving capacity from other tenants, unless that matches an accepted shared-resource contract.

Multiple budget layers may be required: per-user to prevent one account from monopolizing, per-tenant to uphold organizational commitments, and service-wide to protect overall capacity. These layers serve different goals and should not be collapsed into a single number.

## 3. Distinguish limits that are often conflated

| Mechanism | Question answered | Example |
| --- | --- | --- |
| Rate limit | Within a time interval, how many actions or cost units are accepted? | Max search call budget per user |
| Burst allowance | How large may a short traffic spike be? | Allow an immediate burst of requests, then throttle to sustained rate |
| Concurrency limit | How many tasks are running simultaneously? | Each tenant has at most two running export jobs |
| Quota | What is total usage over a long cycle? | Number of notifications sent per month |
| Size and complexity limits | How large or complex can one request be? | Limit IDs in a batch or query depth |
| Timeout and queue limits | How long can each job hold resources and wait? | Cancel overdue queries; do not queue unboundedly |

An API allowing one request per second can still have hundreds of concurrent running requests if each takes several minutes. Therefore, rate limits and concurrency limits must be designed together for long-running work.

Similarly, a limit of 10 requests per minute does not equal 10 records processed per minute if one request can carry a million records. When cost depends on input data, cap input sizes or use server-determined cost units.

## 4. Mandatory components of a policy

A policy can be described using this structure:

```text
Action + Principal/scope + Counting unit + Time-based budget
    + Burst + Enforcement point + Exceedance behavior + Failure behavior
```

### 4.1. Counted action

Clarify whether you are counting incoming requests, execution attempts, accepted requests, or successfully completed actions. These choices produce very different behaviors.

For example, for sending verification codes, counting actual dispatches handed off to the delivery system may align with cost budgets. For anti-brute-force on login, counting only successful logins misses the very behavior you need to restrict.

Do not automatically refund budget on every error response. An invalid or failing request may still have consumed resources; refunding budget can allow repeating expensive work without hitting thresholds.

### 4.2. Counting key and scope

A sensible key might combine policy identifier, policy version, verified tenant, verified subject, and normalized action group.

```text
policy=requirement-search
tenant=tenant-A
subject=user-108
action-group=requirement.search
```

You do not have to store keys as raw strings like the example. What matters is that the same business scope maps to the same counter, while independent scopes never accidentally share a budget.

### 4.3. Threshold and time unit

"100 requests" lacks a time unit. "100 requests/minute" still needs to clarify whether it is a fixed calendar minute, any 60-second window, or a sustained rate with burst.

For token buckets, both bucket capacity and refill rate are required. Stating only the refill rate prevents deriving how many requests can be sent immediately when the bucket is full.

### 4.4. Deployment scope

Requirements must state whether limits apply per process, per instance, per region, or across the whole serving cluster. Scaling out instances must not unintentionally multiply the budget if the product commits to a cluster-wide limit.

If the design permits bounded overshoot due to distributed synchronization, state the allowed tolerance and applicable conditions. Do not describe an approximate limit as an absolute guarantee.

### 4.5. Over-limit and failure behavior

The system must specify whether to reject immediately, delay in a bounded queue, or apply another shaping mechanism. For interactive APIs, rejecting before running expensive work generally gives callers and systems better control than waiting.

When the counter store or decision service fails, behavior must be defined explicitly. Losing the ability to check limits must not silently turn into an unbounded budget outside the security contract.

## 5. Selecting the identity used for grouping

### 5.1. Unauthenticated callers

Before identifying a user, the system may need limits by network source and action group to protect authentication itself. However, an IP address is only a signal, not reliable identification of one person.

Many legitimate users can share an IP via NAT or proxies. Conversely, an abusive party can issue requests from multiple sources. Hence, IP-only policies must be evaluated for both bypass potential and impact on users sharing networks.

### 5.2. Authenticated callers

After authentication, budgets can be enforced per verified subject, API key, or tenant. User IDs sent in the body must not select someone else's counter or create unbounded new identities.

When keying on API keys, use a key identifier or appropriate representation rather than putting raw secrets into logs and operational keys. If each key gets its own budget, decide whether an owner can create multiple keys to stack budgets.

### 5.3. Forwarded headers from proxies

Do not trust a header like `X-Forwarded-For` merely because it is present. The system must know which proxies are trusted, how proxies write or replace headers, and how client addresses are extracted from forwarding chains.

If callers can spoof the address used for counting, they can rotate keys on every request. If the application sees only a reverse proxy's address, every user may unintentionally be lumped into one bucket.

### 5.4. Normalize endpoints and bound key cardinality

Do not use raw full URLs as policy names. Varying query values or different IDs in paths can create new counters even when executing the exact same action.

```text
/requirements/req-108
/requirements/req-109
```

Both paths typically belong to one normalized route or action group. Whether individual resources carry dedicated limits is a policy decision, not an accidental byproduct of string concatenation.

Counter stores also need budgets for memory, TTL, and key eviction. A limiter creating a never-expiring entry for every caller-chosen string can become a new resource exhaustion vector.

## 6. Algorithms and characteristics to understand

### 6.1. Fixed window

Fixed window counts actions inside fixed intervals, such as each minute from a defined boundary. Entering a new window resets the budget per policy.

Its strength is model simplicity. Its limitation is boundary bursting: at 100 requests/minute, a caller can send nearly 100 requests at the end of one minute and nearly 100 at the start of the next within a short span.

If the requirement is "no more than 100 in any consecutive 60 seconds," simple fixed windows do not uphold that guarantee. Merely renaming the window does not resolve algorithmic differences.

### 6.2. Sliding window

Sliding window evaluates a rolling interval relative to the current time. Storing timestamps of each action yields results close to the window contract at higher storage cost; using aggregated sub-counters can be approximate.

When selecting a variant, state the desired accuracy and resource budget. The label "sliding window" alone is insufficient to conclude all implementations provide identical guarantees.

### 6.3. Token bucket

A token bucket has maximum capacity `B` and refill rate `r` tokens per second. Each request consumes one or more tokens per policy. If insufficient tokens remain, the request is not accepted at that moment.

For a request costing one token:

```text
new tokens = min(B, current tokens + r × elapsed time)

if new tokens >= 1:
    accept and subtract 1
else:
    reject at current time
```

A full bucket allows bursts up to `B` units. Once spent, budget recovers at rate `r` without waiting for a shared reset tick.

In an ideal token bucket model, accepted work over a long duration `Δt` is upper-bounded by initial budget plus refills, at most `B + r × Δt`. This is a different guarantee from "at most B requests in any fixed window."

### 6.4. Requirement comparison table

| Model | Key characteristic | What to specify |
| --- | --- | --- |
| Fixed window | Counts per tick; boundary bursts possible | Window alignment, limit, and acceptable burst |
| Event-level sliding window | Evaluates actions in the latest window | Window size, boundary handling, event storage cost |
| Aggregated sliding window | More state-efficient in some designs | Acceptable error or overshoot |
| Token bucket | Decouples sustained rate from burst capacity | Capacity, refill rate, cost per action, initial state |
| Queue-based shaping | Can smooth processing rate | Queue capacity, wait timeout, cancellation, full-queue response |

Algorithm selection should match the product guarantee required. Do not pick solely by familiar algorithm name and then write requirements matching a different model.

## 7. Specifying security requirements for a sample API

Suppose a security requirements search API has relatively stable cost and needs to permit short bursts of consecutive calls when a user opens the screen.

### 7.1. A concrete specification

```text
REQ-RATE-01 — Per-principal search budget

For valid search requests with verified subject and tenant,
the system applies a token bucket per tenant/subject pair within the
requirement.search action group across the entire serving cluster.

Bucket capacity: 20 tokens.
Refill rate: 10 tokens/second.
Cost per accepted request: 1 token.
Initial state: full bucket.

Accept a request only when checking and deducting a token succeeds.
Do not refund tokens based on business outcomes of accepted requests.
Requests rejected for insufficient tokens must not run search queries.
```

This specification explicitly states burst and counting behavior. It does not claim "at most 20 requests in any second": a full bucket plus refills arriving during that second can accept more than 20 depending on arrival timing.

### 7.2. Supplementary requirements

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| REQ-RATE-02 | Counting keys use verified tenant and subject; altering self-declared fields in requests creates no extra budget | Key-construction flow and requests varying self-declared values |
| REQ-RATE-03 | Instances share the same budget scope per cluster-wide contract | Concurrent requests routed across multiple instances |
| REQ-RATE-04 | Allow decisions and budget consumption have atomicity matching published guarantees | Scenarios with multiple requests racing for the final unit of budget |
| REQ-RATE-05 | Over-limit responses follow a consistent error contract without executing protected work | Responses and invocation counts on the search component |
| REQ-RATE-06 | State store has bounded resources, TTLs, and eviction rules that do not reset budgets early outside contract | Bucket lifecycle policy and resource observation |
| REQ-RATE-07 | Counter failures do not fall back to granting an unlimited budget | Timeout or disconnect scenarios on the state store |
| REQ-RATE-08 | Threshold changes have versions, owners, and defined counting-state transitions | Policy configs and version-transition outcomes |

If additional tenant-wide or service-wide limits are needed, add separate policies. When one request passes through multiple budgets, specify evaluation order and whether an outer layer's budget is consumed when an inner layer rejects.

Do not assume multiple independent counters form a transaction together. If the product requires "deduct only when every condition allows," execution must satisfy that exact guarantee.

## 8. Java example: single-process token bucket

The example below illustrates one bucket costing one token per call. It uses a monotonic clock for elapsed time and synchronizes refilling, checking, and deducting within the same object.

```java
public final class LocalTokenBucket {

    public record Decision(boolean allowed, long retryAfterNanos) {
    }

    private final int capacity;
    private final double refillPerSecond;

    private double tokens;
    private long lastRefillNanos;

    public LocalTokenBucket(int capacity, double refillPerSecond) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }

        if (!Double.isFinite(refillPerSecond) || refillPerSecond <= 0) {
            throw new IllegalArgumentException("invalid refill rate");
        }

        this.capacity = capacity;
        this.refillPerSecond = refillPerSecond;
        this.tokens = capacity;
        this.lastRefillNanos = System.nanoTime();
    }

    public synchronized Decision tryAcquire() {
        long now = System.nanoTime();
        long elapsedNanos = now - lastRefillNanos;

        if (elapsedNanos > 0) {
            double elapsedSeconds = elapsedNanos / 1_000_000_000.0;
            tokens = Math.min(
                    capacity,
                    tokens + elapsedSeconds * refillPerSecond);
            lastRefillNanos = now;
        }

        if (tokens >= 1.0) {
            tokens -= 1.0;
            return new Decision(true, 0);
        }

        double waitSeconds = (1.0 - tokens) / refillPerSecond;
        long retryNanos = (long) Math.ceil(waitSeconds * 1_000_000_000.0);

        return new Decision(false, Math.max(1L, retryNanos));
    }
}
```

A caller in the same process can use it:

```java
LocalTokenBucket bucket = new LocalTokenBucket(20, 10.0);
LocalTokenBucket.Decision decision = bucket.tryAcquire();

if (!decision.allowed()) {
    // Return over-limit result per API contract.
    // Do not invoke business work protected by this bucket.
    return;
}

// Execute exactly one accepted unit of work.
```

The bucket instance in this usage must be retained and reused across the proper scope. Creating a new full bucket per request gives every request a fresh budget and renders the limit meaningless.

### 8.1. Meaning of choices in the example

- `System.nanoTime()` measures elapsed time within the process rather than wall-clock time that can jump.
- `synchronized` protects reading and updating a single bucket's state from contention across threads in that process.
- The bucket initializes full because that is the chosen contract. Another policy may require different initialization.
- Rejected requests deduct no additional tokens in this model; accepted requests consume one token regardless of subsequent business outcome.
- `retryAfterNanos` is only an estimated wait until one token is available assuming no other request consumes it first.

### 8.2. Limitations of the example

This is a local bucket without a shared store, key lifecycle, post-restart state recovery, or multi-tenant policies. `synchronized` does not create atomicity across two instances or processes.

The example uses floating-point arithmetic to explain token refilling. For strict accounting or exact boundary requirements, pick numeric representations and rounding rules carefully and verify against the contract. Do not infer strict distributed guarantees from an illustrative in-memory class.

Real applications also need configuration bounds within sane operational ranges. Being a finite number does not automatically make a rate sensible relative to time resolution, resources, or product commitments.

## 9. Enforcing within API architecture

### 9.1. Place checks before the work being protected

A flow might include:

```text
Preliminary edge limit by source and action group
    → validate request size and structure per contract
    → authenticate and establish subject/tenant
    → apply budget by verified identity
    → check permissions for action and resource
    → execute work within remaining resource limits
```

This is an illustrative diagram, not the sole order for every API. Some decisions must run early to protect authentication; others require knowing permissions or objects before computing cost. Design must state which portion of work each layer protects and how requests rejected at each layer are counted.

If rate limiting runs only after an expensive search query, it failed to protect the resources consumed by that query. If limits exist only after authentication, unauthenticated traffic can still overload the authentication component.

### 9.2. Check and update must happen together

A two-step read-then-update pattern allows concurrent requests to observe the last remaining unit and both proceed.

```text
Request A reads: 1 token left.
Request B reads: 1 token left.
A accepts.
B accepts.
```

To meet published limits, an atomic operation or protocol suited to budget evaluation and deduction is required. Specific implementation depends on the state store; atomicity of a single command alone does not guarantee atomicity across a multi-command sequence.

Clocks are also part of distributed design. `System.nanoTime()` values from two processes do not form a common reference for direct storage and comparison. A distributed limiter needs a defined time model and time source of its own.

### 9.3. Scaling, restarts, and bucket lifecycle

If each instance holds a full 20-token bucket, three instances can grant a combined budget larger than one 20-token bucket. Load distribution does not turn those buckets into a cluster-wide bucket.

Restarts can also replenish bursts if state lives only in memory. If that violates the contract, persist state or pick a suitable recovery approach. If the design accepts budget resets on restart, define that explicitly instead of leaving it unstated.

Bucket TTLs must not let budgets recover faster than policy allows. For example, evicting a depleted bucket and recreating a full one grants extra tokens before refill time permits. Eviction mechanisms must know when dropping state preserves chosen guarantees.

### 9.4. Weighted costs

If one request can generate varying amounts of work, policies can count in cost units rather than raw request counts. Costs must be computed or verified server-side.

Do not let callers send `cost=1` for a huge batch and treat it as trustworthy. Cap batches, compute cost from verified size, and decide when to reserve budget before execution.

If estimating cost upfront and settling afterward, specify budget reservation, refunding unused portions, and failed request handling. Simple request-count rate limits do not provide those guarantees automatically.

## 10. Contracts when over limit or when the limiter fails

### 10.1. Over-limit responses

For HTTP APIs rejecting callers exceeding applied limits, a response like this may be used:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Cache-Control: no-store
Retry-After: 2

{
  "code": "RATE_LIMITED",
  "message": "Request rate exceeds the allowed limit.",
  "requestId": "req-example-108"
}
```

`Retry-After: 2` in the example indicates wait duration in seconds. If choosing this representation, round computed durations appropriately to avoid encouraging callers to retry prematurely. APIs need not expose user identifiers, tenants, other principals' balances, or counter-store structures.

The wait duration is guidance at decision time, not a promise holding a token reserved for the next attempt. Other requests or other policies can still cause the subsequent call to be rejected.

### 10.2. Clients need controlled retries

If many clients retry immediately once the wait period expires, the system can suffer a secondary traffic spike. Client contracts can require honoring wait guidance, using backoff with jitter, and capping total retries.

For write operations, clients also need to know whether retrying could duplicate side effects. Rate limiting does not replace idempotency or business-operation deduplication.

Do not handle limit exceedance by sleeping HTTP threads until tokens refill. If a product chooses queueing, queues need capacity limits, wait timeouts, cancellation, and full-queue responses.

### 10.3. Limiter failures differ from budget exhaustion

A timeout reading counters does not prove the caller exceeded the threshold. The API may return an availability error per contract rather than labeling every outage as 429 and misleading callers about the cause.

For high-risk or irreversible-cost actions, requirements may forbid execution when budget cannot be confirmed. For other functions, designs may allow bounded fallbacks, such as a conservative local budget for a defined interval.

Every fallback requires limits, trigger conditions, and recovery back to normal state. If a fallback temporarily breaks cluster-wide guarantees during outages, document it explicitly as an accepted-risk exception.

### 10.4. Avoid turning limits into arbitrary account lockouts

A party could try draining another identity's budget if counting keys derive from unverified inputs, such as a login username in requests. Do not conclude all per-account policies are wrong; assess denial-of-service impact and combine multiple suitable signals.

Requirements for login or code-sending flows should balance abuse prevention against recovery for legitimate users. Avoid responses accidentally revealing whether accounts exist or prolonged lockouts anyone can trigger.

## 11. Measurable acceptance criteria

### 11.1. Verify against the exact timing model

With capacity 20 and refill 10 tokens/second, under a controlled time model:

| Scenario | Expectation |
| --- | --- |
| Fresh full bucket, 20 calls with zero elapsed refill time | 20 units accepted |
| Next call at the exact same timestamp | Rejected for insufficient tokens |
| After 50 ms since bucket depletion | Insufficient for a new token |
| After 100 ms since depletion, no other consumption | Budget suffices for one unit |
| Idle for a long time | Token count never exceeds capacity 20 |
| Requests with another verified tenant or subject | Applies respective bucket per contract |

In algorithm verification, control time or the time source to avoid false conclusions from execution latency. Sending 21 real-world requests sequentially allows refill time between them; you cannot assume the 21st request must always fail.

### 11.2. Concurrency and multiple instances

```text
Given:
  One tenant/subject scope has exactly one token left.
  Token refills during the verification window are controlled or accounted for.
  Multiple requests arrive simultaneously across serving instances.

When:
  Concurrent requests race for that final budget unit.

Then:
  Accepted units do not exceed the budget permitted by the model.
  Rejected requests do not invoke work protected by the limiter.
  Aggregate outcomes across all instances satisfy the published scope.
```

If the design is approximate, criteria must specify explicit error margins. Observing merely zero exceptions or non-negative counters does not prove accepted request counts are accurate.

### 11.3. Scenarios required in the matrix

| Category | Representative scenarios | What to observe |
| --- | --- | --- |
| Budget boundary | Sufficient, just depleted, under-refilled, refilled | Accepted units and retry timing |
| Window boundary | Calls straddling reset tick if using fixed window | Actual burst matches contract |
| Identity | Altered self-declared fields, API keys, or source headers | Cannot mint unauthorized budgets |
| Scope | Different users, different tenants, multiple instances | Independent or shared per design |
| Side effects | Rejected requests targeting expensive APIs | Zero prohibited work or side effects created |
| State store | Timeouts, disconnects, recovery | Correct failure mode and chosen fallback |
| Lifecycle | Restarts, scaling, bucket eviction | No out-of-contract budget replenishment |
| Client | Retries after 429 and repeated writes | No infinite retry loops or unintended duplicate effects |

### 11.4. Evidence linked to requirements

Evidence can include policy configurations, key-construction flows, timing and concurrency test results, invocation counts of business components, and state-store observations.

A unit test of a bucket proves only the local algorithm under tested conditions. It does not prove every route passes through the limiter, identity is extracted properly, or multiple instances share one budget.

Receiving a 429 also does not prove the system is protected. Confirm the response came from the intended policy and the protected work did not run prior to rejection.

## 12. Operational observability and policy changes

### 12.1. Useful metrics

Track accepted requests, rejected requests, decision latency, state-store errors, active key counts, and limiter resource usage. Metrics should separate callers genuinely exceeding budgets from infrastructure failures.

Do not attach every `userId`, raw URL, or arbitrary request value as metric labels. Unbounded label cardinality can spike observability system cost and resource consumption.

Detailed request logs or traces require data-protection policies, volume limits, and retention periods. Do not log access tokens, API secrets, or full identifying info just to investigate a 429 response.

### 12.2. Assessing impact on legitimate users

High 429 rates can indicate abuse, miscalibrated thresholds, buggy client retry loops, or many users sharing one key. Simply raising thresholds without investigating causes can mask design flaws.

Monitor user groups sharing networks, large tenants, and legitimate burst patterns. The goal is maintaining risk-driven budgets while meeting service contracts, not maximizing blocked request counts.

### 12.3. Configuration changes must not accidentally grant fresh budgets

When changing capacity or refill rate, decide how existing bucket states transition. Renaming a policy so every key appears new and full can trigger an unexpected burst reset.

If the product intentionally wants to reset budgets on policy updates, make that explicit. Rolling deployments across versions must avoid letting callers draw separate budgets from each version during rollout if the contract forbids it.

## 13. Sample requirement profile

A profile usable for designing and accepting the search API:

```text
Asset to protect:
  Query capacity and fair availability across principals.

Action:
  requirement.search across all routes mapped to this action group.

Counting scope:
  Per verified tenant/subject, across the entire serving cluster.

Budget:
  Token bucket full at init; capacity 20; refill 10 tokens/second.
  Each accepted request consumes one token with no outcome-based refund.

Enforcement:
  Check and consume budget prior to executing search queries.
  Decision operation guarantees atomicity per cluster-wide contract.
  Rejections must create zero search jobs.

Responses:
  Over-budget returns 429 per error schema; retry guidance when computable.
  Limiter errors follow a dedicated contract without granting unbounded budget.

Evidence:
  Configuration, identity provenance, timing boundaries, concurrency, multi-instance,
  state-store failures, bucket lifecycle, and business-work invocation counts.
```

Rate limiting fulfills its goal when budgets apply accurately to the published action, identity, and scope, even under concurrency or failures. Verifiable security requirements must describe both accepted work volumes and what must not happen once budget runs out.
