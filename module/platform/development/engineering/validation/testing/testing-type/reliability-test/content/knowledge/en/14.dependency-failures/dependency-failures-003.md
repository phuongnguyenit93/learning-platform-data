# Rate Limits, Quotas, and Rejection Behavior

In distributed systems, a service may remain operational while rejecting a portion of requests because the caller sends too fast, exceeds a per-tenant limit, exhausts its daily quota, or holds too many concurrent tasks. Rate limits and quotas protect finite resources, maintain fairness across callers, and prevent a dependency from becoming overloaded. However, if consumers mishandle rejection responses, the system can trigger retry storms, balloon queues, cause cascading failures, or prolong blocks against legitimate users.

Reliability testing must verify both sides of the contract: the provider enforces limits accurately, and the consumer responds appropriately when throttled. This lesson focuses on distinguishing rate limits from quotas, common limiting algorithms, representing rejection responses, retry and recovery strategies, fault injection scenarios, and SLI/SLO metrics. This material belongs to the reliability testing module and connects to dependency failures, overload, recovery capability, and RTO/RPO evidence.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish rate limits, quotas, concurrency limits, and capacity limits.
- Explain token bucket, leaky bucket, fixed window, sliding window, and concurrency limiters.
- Identify enforcement scopes by API key, user, tenant, IP, operation, or resource.
- Design and test rejection responses such as HTTP 429, 503, `Retry-After`, and business error codes.
- Build retries with backoff, jitter, retry budgets, and idempotency to avoid load amplification.
- Test fairness, distributed limits, bursts, quota resets, and counter skew.
- Evaluate behavior when providers exhaust quotas, rate limiters fail, or limit configurations change.
- Measure SLIs/SLOs, backlog, recovery time, and data consistency evidence after limits are lifted.

## 1. Distinguishing Rate Limits, Quotas, and Resource Limits

These terms are often used interchangeably, yet they protect different types of resources and time spans.

| Concept | Meaning | Example |
|---|---|---|
| Rate limit | Caps the speed of requests or operations within a time window | Maximum 100 requests/second per API key |
| Quota | Total allocation granted over a cycle or per resource type | 1 million calls per month per tenant |
| Concurrency limit | Caps the number of operations running simultaneously | Maximum 20 concurrent export jobs |
| Capacity limit | Physical or operational limit of the system | Maximum 500 database connections |
| Burst limit | Permits a short-term spike in requests | Can spend 50 tokens immediately, then refill at configured rate |
| Fair-use policy | Allocates resources across multiple callers by policy | Each tenant gets a minimum share and a maximum ceiling |

Rate limits are typically evaluated over short windows; quotas typically measure total usage over longer cycles. An API may enforce multiple limits simultaneously: 10 requests/second, 1,000 requests/hour, and 100,000 requests/month. A request must satisfy all conditions to be accepted.

Concurrency limits differ from rate limits: a caller may send few requests, yet each request runs for a long time and ties up resources. Conversely, very short requests can yield high throughput without significantly increasing active tasks. Tests must target the right limit type for the resource being protected.

### 1.1. Defining the Unit of Measurement

Before configuring limits, define precisely what constitutes one usage unit. Some systems count one HTTP request; others count records, tokens, CPU seconds, storage size, or a business operation. One endpoint may consume far more resources than another, so limiting solely by request count may be unfair.

For example, a lightweight search API call may count as one unit, while a large export consumes minutes of CPU and I/O. A system can use weighted quotas, where each operation deducts units matching its expected or actual cost. The calculation must be transparent, reconcilable, and consistent across API versions.

### 1.2. Enforcement Scope

Rate limits can be applied per:

- Entire system or deployment region.
- API key, account, user, or tenant.
- IP address, client application, or partner group.
- Endpoint, operation, resource type, or request weight.
- Multi-dimensional combinations, such as tenant + operation + region.

Do not limit solely by IP if many legitimate users may share NAT. Likewise, do not limit solely by API key if a tenant can create multiple keys to bypass quotas. Identify the identity responsible for consumption and how sub-keys/credentials belonging to the same customer are grouped.

## 2. Common Rate Limiting Algorithms

No single algorithm fits every traffic pattern. Each algorithm produces different burst behavior, accuracy, and state-storage overhead.

### 2.1. Fixed Window Counter

Fixed window counts requests within a fixed interval, such as per minute. When a new window begins, the counter resets.

The advantage is simplicity, ease of implementation, and minimal state. The drawback is request clustering at window boundaries. If the limit is 100 requests/minute, a caller can send nearly 100 requests at the end of one minute and nearly 100 more right at the start of the next, creating a large burst in a very short span.

Tests should send requests straddling window boundaries to verify whether the system permits bursts as designed or requires another algorithm.

### 2.2. Sliding Window

Sliding window evaluates request counts over a rolling interval measured backward from the current time. It can store individual request timestamps or use smaller sub-buckets to approximate.

This approach is more accurate at time boundaries than fixed windows, though it may require more state or computation. For bucket-based sliding windows, accuracy depends on bucket size and interpolation method.

Tests should compare accepted request counts at various points within the window, especially during sharp traffic spikes and drops.

### 2.3. Token Bucket

Token bucket maintains a maximum pool of tokens. Tokens are replenished at a fixed rate; each request consumes one or more tokens. While tokens remain, callers can burst; once empty, requests are delayed or rejected.

Two key parameters:

- **Capacity:** maximum token count, determining allowed burst size.
- **Refill rate:** speed at which tokens are added, determining sustained consumption rate.

For instance, a bucket with capacity 60 and refill 10 tokens/second permits a burst up to 60 tokens when full, followed by a long-term rate around 10 tokens/second. Heavy operations consuming 5 tokens deplete the bucket faster than lightweight requests.

Tests must verify that tokens are never created past capacity, refills do not exceed configured rates, and multiple instances do not double-issue tokens past the global limit.

### 2.4. Leaky Bucket

Leaky bucket processes requests at a steady output rate. Requests can be queued and drained at a fixed cadence. This smooths bursts, though it can increase latency and requires a queue-full policy.

If the system cannot delay requests, leaky bucket can reject immediately when the queue has no remaining room. Tests must measure queue age, wait duration, and queue-full behavior—not merely rejected request counts.

### 2.5. Concurrency Limiter

A concurrency limiter allows only a fixed number of tasks to execute simultaneously. When the limit is reached, the system may wait for a slot within a deadline, queue, or reject. This limit type is useful when each operation holds expensive connections, threads, or resources for extended periods.

Tests must verify that slots are released when tasks succeed, fail, time out, or are cancelled. If a task hangs without returning its slot, the concurrency limiter can stall the service even after the dependency recovers.

### 2.6. Choosing an Algorithm by Goal

| Goal | Potentially Suitable Algorithm | What to Test |
|---|---|---|
| Simple periodic counting | Fixed window | Bursts at window boundaries |
| Accurate limiting over rolling intervals | Sliding window | Accuracy, memory, and update overhead |
| Allow bursts while capping sustained rate | Token bucket | Capacity, refill, and cross-instance token sharing |
| Smooth processing rate | Leaky bucket | Queue delay, queue full, and fairness |
| Protect resources for long-running tasks | Concurrency limiter | Slot leaks, timeouts, and cancellation |

## 3. Quotas and Limit Lifecycle

Quotas are typically allocated by cycle or contract. Clearly specify when quotas are granted, consumed, refunded, reset, and reconciled.

### 3.1. Cycles and Reset Timing

Quotas may reset daily, monthly, per billing cycle, or on a rolling basis. Reset timing must define timezones, leap-year handling, and rules when a tenant changes timezone or service tier.

Tests should cover requests right before and after reset, duplicate reset job execution, delayed reset jobs, and concurrent resets across multiple instances. Quotas must never reset twice or skip a cycle.

### 3.2. Quota Consumption and Refunds

A request may consume quota upon receipt, upon starting processing, or upon completion. Each approach involves trade-offs:

- Deduct on receipt: simple and prevents oversubscription, yet requires refunds if requests are rejected after reservation.
- Deduct on start: reflects actual work more closely, yet must prevent concurrent workers from exceeding quota before recording.
- Deduct on completion: suitable for usage metering, yet does not protect resources ahead of processing.

Multi-step operations may require reserving quota and then committing usage on success or releasing the reservation on failure. Reservations must carry a stable ID, expiration, and cleanup mechanism for abandoned reservations.

### 3.3. Hierarchical Quotas

A request may be checked across multiple tiers: account-wide quota, tenant quota, API quota, and operation quota. The system must define check order and behavior when a tier rejects.

If quota is deducted at the first tier and a later tier rejects, the reserved portion must be refunded idempotently. If multi-tier quotas reside in separate systems, the design must handle partial outcomes and network errors between updates.

### 3.4. Distributed Quotas

When multiple instances serve a tenant, local per-instance counters can allow total traffic to exceed the limit. For example, three instances each allowing 100 requests/minute may accept nearly 300 requests/minute in total.

Options include:

- Centralized counters with atomic operations.
- Pre-allocating quota slices to individual instances.
- Approximate algorithms with defined error bounds.
- Synchronizing state through a distributed store with appropriate consistency.

Each choice trades off latency, availability, and accuracy. Tests must measure maximum overshoot under concurrent multi-instance traffic, network partitions, and instance restarts.

## 4. Behavior When Rejected

Rejecting a request is an intentional outcome, not necessarily a system bug. Consumers must distinguish rejections due to rate limits, exhausted quotas, concurrency limits, authentication errors, business errors, and provider outages.

### 4.1. HTTP 429 and 503

HTTP 429 Too Many Requests generally indicates the caller is sending too fast over an interval or exceeding a rate-limit policy. HTTP 503 Service Unavailable generally indicates the service is temporarily unable to handle requests, such as during overload or maintenance. Some systems use 503 for admission control or internal quotas; if so, document the contract and detailed error codes clearly.

Do not rely solely on status codes if the provider returns meaningful error codes. For example, two 429 responses may correspond to `rate_limit_exceeded` and `monthly_quota_exhausted`; the first can be retried after a brief pause, whereas the second requires waiting for the reset cycle or upgrading the quota tier.

### 4.2. Retry-After

`Retry-After` may express wait duration in seconds or as an HTTP-date. Consumers must parse both formats accurately, handle malformed values safely, and combine them with the request's deadline and retry budget.

If the provider asks to wait 30 seconds while a synchronous request has only 200 ms remaining, the consumer must not hold the request open to wait. It can return a retryable error to the caller or move the work to a durable queue if business rules allow.

Never ignore `Retry-After` and retry immediately. Nor should it be treated as a guarantee that the provider will accept the request afterward; quota exhaustion or outages may persist.

### 4.3. What Information Should Rejection Responses Include?

A well-designed rejection response may include:

- A stable error code distinguishing rate limit, quota, and concurrency limit.
- Limit scope details where safe to expose publicly.
- Retry delay or quota reset timestamp if determined.
- Correlation/request ID for lookup.
- Usage or remaining quota information if permitted by contract.
- Actionable guidance for callers, such as backing off, waiting for the cycle, or contacting an administrator.

Do not expose internal details such as limiter configuration, secret keys, or another tenant's usage. Quota headers must also follow consistent semantics and avoid leaking sensitive information.

### 4.4. Classifying Errors to Determine Behavior

| Result | Meaning | Appropriate Consumer Behavior |
|---|---|---|
| 429 rate limit | Current rate exceeds limit | Honor Retry-After, slow down, and perform bounded retry if budget remains |
| 429 quota exhausted | Cycle allocation depleted | Do not continuously retry; wait for reset or request quota increase |
| 503 overload | Provider temporarily lacks capacity | Backoff, circuit breaker, queue, or fallback |
| 401/403 | Invalid authentication or permissions | Do not retry blindly; fix credentials or permissions via workflow |
| 400/422 | Invalid request or business rule violation | Do not retry with unchanged payload |
| Timeout/connection reset | Outcome may be unknown | Verify idempotency/state before resending write operations |

## 5. Safe Retries Under Rate Limiting

Improper retries can worsen the situation. When many callers are rejected and retry simultaneously, the provider receives a fresh burst right as it recovers. This is a retry storm.

### 5.1. Exponential Backoff and Jitter

Exponential backoff increases the wait interval between attempts. Jitter adds random variation so callers do not synchronize retries.

Example capped backoff formula:

\[
T_n = \min(T_{max}, T_{base} \times 2^n) + J
\]

Where `J` is jitter within a policy-defined range. When the provider returns `Retry-After`, the consumer should respect that value and may add positive jitter to spread load, never retrying earlier than requested.

### 5.2. Retry Budget

Limiting attempts per individual request is insufficient under high concurrency. A retry budget caps total traffic generated by retries over an interval or as a ratio of original requests.

For example, a service may cap retry traffic at a small percentage of original traffic within a measurement window. Once the budget is exhausted, new requests are not retried and must fail or route to alternative handling. Specific thresholds must match provider capacity and SLOs.

### 5.3. Idempotency and Write Operations

A 429 response usually indicates the request was rejected prior to processing, though not every provider guarantees this in all cases. With timeouts, connection resets, or errors occurring after the provider received the request, the outcome may be unknown.

Write operations require stable idempotency keys or operation IDs so resending does not create duplicate side effects. Tests should cover scenarios where the provider commits the operation yet drops the response, followed by the caller retrying with the same key. The outcome must yield only one business effect.

### 5.4. Do Not Retry Exhausted Long-Cycle Quotas

If a monthly quota is depleted, retrying every second will not succeed and only generates load. Consumers must distinguish long-term quotas from short-term rate limits. The consumer can cache the quota-exhausted state until the confirmed reset time while allowing state refreshes if the provider increases the quota.

Do not assume `Retry-After` is always present. When reset details are absent, apply a bounded fallback policy—for instance, disabling automatic retries and prompting callers to retry later or surfacing quota status.

## 6. Fairness, Tenant Isolation, and Prioritization

Rate limiting not only protects total capacity but also allocates capacity across callers. If only a single global limit exists, one high-traffic tenant can consume all capacity and starve other tenants.

### 6.1. Limits by Tenant and User Group

You can combine:

- System-wide limits to protect the provider.
- Per-tenant limits so one customer cannot monopolize capacity.
- Per-operation limits so heavy endpoints do not impact light endpoints.
- Service-tier limits if contracts specify priority tiers.
- Burst and concurrency limits to handle workloads with differing characteristics.

Fairness testing should generate concurrent traffic from multiple tenants with varied distributions. Measure acceptance rate, latency, and rejection rate per tenant. An over-limit tenant must not cause another tenant to be rejected outside global policy.

### 6.2. Prioritization and Reserved Capacity

Some systems reserve capacity for critical operations such as health checks, completing in-flight transactions, or recovery flows. Reserved capacity must be strictly scoped to prevent abuse for bypassing rate limits.

Do not let health checks consume the same quota as business requests if doing so prevents status checks near exhaustion. Conversely, health checks must not exceed provider capacity or mask outages.

### 6.3. Noisy Neighbor

Noisy neighbor occurs when one caller consumes the majority of shared resources. Tests must simulate a tenant sending bursts or sustained heavy tasks, then verify per-tenant limits, fairness, and capacity protection for other callers.

If the system uses hierarchical quotas, also test tenants with multiple API keys, users, or instances to ensure child identities cannot combine to bypass the quota.

## 7. Failing Rate Limiters and Quota Stores

Rate limiters often depend on Redis, a database, an API gateway, or a usage-management service. The limiting component itself can become a failing dependency.

### 7.1. Fail-Open and Fail-Closed

When the limiter store is unreachable, the system must choose a behavior:

- **Fail-open:** temporarily allow requests through when limits cannot be checked. Increases availability at the risk of overloading the provider or letting tenants exceed quotas.
- **Fail-closed:** reject requests when limits cannot be verified. Protects resources but may render features unavailable.
- **Degraded/local limit:** use local counters or stricter fallback limits. Improves availability at the cost of aggregate inaccuracy across multiple instances.

The choice depends on the operation type and the consequences of exceeding limits. A public read API may accept a degraded local limit; billing operations or quota-metered actions may require fail-closed or durable reservation mechanisms.

No single choice suits every system. The decision must be documented in the contract, have an owner, and be tested under limiter-store failure conditions.

### 7.2. Inconsistent Counters

In distributed systems, counter updates can be lost, duplicated, or applied out of order due to retries and network partitions. If counters are non-atomic, two concurrent requests may both read a value below the threshold and both be accepted.

Tests must generate high concurrency near the threshold and reconcile actual usage against counters. Define acceptable overshoot bounds, if any, and verify atomicity or idempotency on increment/reserve operations.

### 7.3. Clocks and Window Resets

Time-window limiters can suffer from clock skew across instances or stores. If one node considers the cycle reset while another does not, quota may be granted erroneously.

Prefer consistent time sources or algorithms not dependent on multi-node wall clocks. Test clock skew, delayed reset jobs, retried resets, and limiter restarts to verify counters do not reset early or multiple times.

### 7.4. Limit Configuration Changes

When quotas or rate limits change, instances may receive different configuration revisions. Some nodes reject at the old threshold while others enforce the new threshold. Version configurations, track active revisions, and verify rollout convergence.

If lowering a quota while usage already exceeds the new cap, define the policy: reject all new requests until usage drops, allow in-flight operations to finish, or apply a grace period. Clarify this behavior to avoid surprises for callers and operations.

## 8. Designing Rate Limit and Quota Tests

Testing must use dedicated test environments or test tenants with well-defined limits. Never induce bursts or intentionally exhaust quotas on customer-impacting production accounts.

### 8.1. Boundary Testing

For a limit of N requests per window, verify:

1. The first N requests are processed per policy.
2. Requests exceeding the threshold are rejected or queued appropriately.
3. Requests after the refill/reset period are accepted again.
4. Bursts at window boundaries follow the published algorithm.
5. Concurrent requests near the threshold do not overshoot beyond permitted bounds.

### 8.2. Fault Injection Matrix

| Scenario | Controlled Fault Injection | What to Verify |
|---|---|---|
| Rate limit exceeded | Send traffic above configured rate in test tenant | Correct rejection code returned; provider remains stable |
| Valid burst | Generate burst within token bucket capacity | Burst accepted within limits; refill matches configured rate |
| Fixed window boundary | Send requests near end and start of windows | Burst behavior matches published semantics |
| Cycle quota exhausted | Deplete test tenant's quota | No futile retries; reset/usage status displayed accurately |
| Retry-After | Provider returns wait duration | Consumer does not retry early and safely handles malformed headers |
| Retry storm | Multiple callers receive 429 and retry | Backoff, jitter, and retry budget spread load |
| Write response lost | Provider commits then drops connection | Retry with same idempotency key creates no duplicate side effects |
| Limiter store outage | Make store unreachable | Fail-open/closed/degraded matches policy and triggers alerts |
| Counter race | Send high concurrency near quota limit | Atomicity and overshoot stay within criteria |
| Multi-instance | Route traffic across multiple nodes | Aggregate limit does not multiply beyond allowed margin |
| Noisy neighbor tenant | One tenant bursts heavily while another sends normal traffic | Fairness and isolation protect the other tenant |
| Config drift | Deliver different limit revisions across instances | Drift detected; rollout halts or converges |
| Repeated reset | Re-run reset job in test environment | Usage is not wiped or mis-accumulated multiple times |
| Concurrency slot leak | Task hangs after acquiring slot | Timeout/cancellation releases slot; other callers recover |
| Provider recovery | Clear fault after rejection period | Traffic resumes controllably without backlog spike |

### 8.3. Example: Provider Returns 429 to Notification Service

Suppose the Notification Service calls an email provider capped at 50 requests/second. When traffic rises, the provider returns 429 and some responses include `Retry-After`.

1. Record baseline throughput, latency, queue age, send success rate, and per-tenant usage.
2. Use a test tenant/sandbox to ramp traffic past the threshold in steps.
3. Verify the Notification Service distinguishes rate limits from authentication and payload errors.
4. Test `Retry-After` parsing with integer seconds, HTTP-dates, missing headers, and malformed values.
5. Verify retries use backoff/jitter, stay within retry budgets, and do not hold HTTP requests open too long.
6. Have the provider commit email delivery while dropping the response; retries must use idempotency or deduplication to prevent uncontracted duplicate sends.
7. Make the limiter store unavailable; verify fail-open/closed/degraded modes per policy.
8. Clear the fault and allow the queue to resume processing at a bounded rate; monitor queue drain and success rate.
9. Reconcile accepted, sent, rejected, expired, and duplicate messages; record RTO/RPO if the incident impacted delivery progress.

Pass criteria: the provider is not further overloaded by retries; rejected callers receive actionable status; quotas are not mis-deducted; messages are neither lost nor duplicated outside policy; and the backlog drains within target time.

## 9. SLIs/SLOs for Rate Limits and Quotas

Do not optimize by driving the 429 rate to 0. Timely rejection is a protective mechanism. Measure whether limits protect the provider and allocate resources properly while legitimate callers are served according to contract.

Useful SLIs:

- Accepted and rejected request rates by tenant, operation, and reason.
- Count of rate-limit and quota breaches per window.
- Overshoot relative to limits under concurrency or multiple instances.
- Retry rate after 429/503, attempt counts, and retry traffic ratio relative to original traffic.
- Retry success rate after `Retry-After`.
- Queue depth, oldest message age, and drain time after provider recovery.
- Usage counters vs. confirmed actual operations.
- Limiter store unavailability duration and requests handled via fail-open/closed.
- Rate of false rejections for callers within quota or tenants impacted by noisy neighbors.
- Count of duplicate side effects, leaked quota reservations, and reconciliation mismatches.

SLOs should reflect product contracts. For example, the limiter must keep overshoot below a defined threshold under concurrent load; in-quota callers must achieve service-level success rates; usage/quotas must reconcile within a time limit; and post-incident backlogs must drain within targets. Never set a target of "zero 429s," as that may force the system to accept overload.

Metrics should carry labels such as tenant tier, operation, provider, and reason at appropriate cardinality. Never put API keys, tokens, or sensitive identities in labels. Use hashed IDs or classification buckets if per-caller queries are needed.

## 10. RTO, RPO, and Recovery Evidence

Rate limits and quotas directly affect recoverability. When a provider exhausts quota or the limiter store fails, the service may need to fail over to a backup provider, queue work, or wait for quota reset.

**RTO** is the time from triggering recovery procedures until the feature returns to defined operational levels. Measure time to detect the limit, select fallback/provider, restore the limiter store, update quota/config, and controllably drain backlogs.

**RPO** concerns usage records, quota reservations, and accepted-but-incomplete work. After restarts or network partitions, determine which operations consumed quota, which were reserved but uncommitted, which messages were processed, and which require retry. Never wipe usage to "clear quotas" without reconciliation.

Evidence to retain:

- Algorithm configuration, limits, quota cycles, and active revision.
- Logs of accept/reject decisions, reason codes, request/operation IDs, and timestamps.
- Counters before/during/after the incident alongside authoritative data sources.
- `Retry-After`, backoff, retry counts, and retry traffic volume.
- Reservation, commit, release, and deduplication states.
- Queue age, dead-letter, expired messages, and reprocessing results.
- Timestamps of provider/limiter recovery, backlog drain, and SLI stabilization.
- Actual RTO/RPO, deviations from targets, and approved exceptions.

A test passes when the limiter protects capacity, rejected callers receive accurate information, eligible callers are unaffected outside policy, usage and operations reconcile, and the system recovers within defined RTO/RPO.

## 11. Common Design and Testing Mistakes

- **Treating every 429 as transient:** an exhausted monthly quota cannot be fixed by continuous retries.
- **Ignoring `Retry-After`:** consumers retry immediately and add pressure to the provider.
- **Synchronized retries:** lacking jitter or retry budgets causes retry storms.
- **Limiting solely by IP:** many legitimate callers sharing NAT are impacted.
- **Per-instance local counters multiplying by instance count:** aggregate traffic exceeds global quotas.
- **Non-atomic quota boundary checks:** concurrent requests are simultaneously accepted past the threshold.
- **Failing to refund reservations:** quotas leak after mid-flight errors.
- **Resetting counters at wrong times:** clock skew or duplicate jobs inflate or clear quotas erroneously.
- **Uncontrolled fail-open:** the provider keeps receiving load while the limiter store is down.
- **Fail-closed without fallback:** entire features break even when safe capacity remains.
- **Measuring only 429 counts:** overlooking fairness, queue age, retry traffic, and actual usage.
- **Skipping backlog recovery testing:** the provider recovers, yet the queued backlog creates a new burst exceeding limits.

## 12. Comprehensive Practice Workflow

Before testing:

1. Identify resources to protect and distinguish rate limits, quotas, and concurrency limits.
2. Document algorithms, measurement units, caller scopes, reset cycles, and rejection semantics.
3. Define reservation handling, usage commit/release, and idempotency.
4. Establish baselines, SLIs/SLOs, acceptable overshoot bounds, and stop conditions.
5. Prepare test tenants/sandboxes, test limits, and recovery plans.

During testing:

1. Generate steady, burst, high-concurrency, and multi-tenant traffic.
2. Verify window boundaries, refills, resets, and distributed counters.
3. Inject 429, 503, `Retry-After`, limiter store outages, and config drift.
4. Verify backoff, jitter, retry budgets, cancellation, and idempotency.
5. Measure accept/reject rates, usage, overshoot, fairness, queue age, and side effects.

After testing:

1. Clear faults and verify stable provider/limiter operation.
2. Drain backlogs at permitted rates; do not replay all messages simultaneously.
3. Reconcile quotas, reservations, messages, and committed operations.
4. Compare actual SLIs/SLOs and RTO/RPO against targets.
5. Store config revisions, logs, traces, experiment IDs, and update runbooks.

Rate limits and quotas are reliable when limits are enforced consistently, callers understand why they were rejected and when they may retry, retries avoid overloading dependencies further, and usage plus side effects reconcile after incidents. Testing must prove both proper rejection and controlled recovery once limits are lifted or providers return to service.
