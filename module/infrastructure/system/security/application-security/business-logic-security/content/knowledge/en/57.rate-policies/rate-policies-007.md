# Rate policy measurement

## 1. What Does Measurement Prove?

**Rate policy measurement** is the process of collecting, interpreting, and reconciling evidence of how rate policies make decisions, are enforced, and affect business operations.

A dashboard showing many `429` responses does not prove the system is well protected. Those responses might reflect blocked abuse, buggy client retries, legitimate accounts being double-charged, or multiple instances operating on inconsistent state. Conversely, few `429` responses might reflect low traffic, or it might mean an entry path is bypassing the limiter altogether.

In the **Rate Policies** chapter of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, the goal of measurement is to verify business invariants: right subject, right work unit, right rate, right count, and right enforcement point. Measurement must help detect authorization bypasses, skipped approval steps, duplicate processing, or policy evasion across alternative entry points.

Rate limits do not replace other invariants. An operation admitted within rate budgets must still satisfy object-level authorization, state, pricing, and business policies.

After this lesson, you will be able to:

- Define a measurement contract for each policy.
- Distinguish requests, rate-limit decisions, unique operations, and business effects.
- Choose appropriate counters, cost totals, histograms, and detailed evidence.
- Properly evaluate fixed windows, sliding windows, and token buckets.
- Detect over-admission, false rejections, bypass paths, and observability gaps.
- Design tests and evidence-driven policy iteration loops.

## 2. Write the Measurement Contract Before Building Dashboards

### 2.1. Every Policy Must Have Clear Semantics

A measurement specification should define:

| Component | Question to Answer | Illustrative Example |
|---|---|---|
| Subject | Who shares the budget? | Account within a tenant |
| Operation group | Which entry points share the limit? | Report creation from standard and batch APIs |
| Unit | Counting requests or work units? | One requested report page |
| Model | Which algorithm governs the limit? | Token bucket |
| Parameters | What are the burst, rate, or window? | Capacity 10, refill 2 units/second |
| Checkpoint | Controlling admission or execution? | Before admitting a new job |
| Counting rules | How are retries, errors, and rejections counted? | Replay of old idempotency result is not a new job |
| Mode | Actively blocking or not? | `ENFORCE` or `SHADOW` |
| Exceptions | Who is exempt and on what basis? | Authorized service exception |
| Version | Which rules applied at decision time? | Policy version 7 |

Do not compare "50/second" between two systems if one counts HTTP requests while the other counts items inside batches. Nor should admission metrics and execution metrics be collapsed into one shared rate when queues can skew the two quantities.

### 2.2. Metrics Must Map to a Verification Question

For example, "how many requests were blocked?" differs from:

- Was an account granted excess budget across multiple API keys?
- Did a 100-item batch actually cost 100 units per policy?
- Did rejected requests leave behind jobs or side effects?
- Did retries create new operations or charges?
- Did a new policy reduce legitimate work without reducing abuse?

Choose metrics from the questions you need to answer. An existing convenient counter should not become the definition of policy success by default.

## 3. Distinguishing Stages and Identifiers

### 3.1. A Request May Not Create New Work

```mermaid
flowchart TD
    A[Request arrives at system] --> B[Authentication and initial checks]
    B --> C[Call-attempt budget if applicable]
    C --> D[Object-level authorization and idempotency]
    D --> E{Operation exists?}
    E -->|Yes| F[Return stored result or reference]
    E -->|No| G[Check work-admission rate]
    G --> H{Decision}
    H -->|Allow| I[Check invariants and create job]
    H -->|Deny| J[Do not admit new work]
    I --> K[Queue and execution]
    K --> L[Business effect recorded]
```

This diagram is a reference flow, not a mandatory single order for every product. What matters is that counts know which stage they observe.

### 3.2. Identifiers Serve Different Purposes

| Identifier | Meaning | Do Not Confuse With |
|---|---|---|
| `request_id` | A specific call or intake attempt | A purchase or a unique job |
| `decision_id` | One decision at a single rate gate | An entire business retry chain |
| `operation_id` | Stably identified business operation | Every request sharing identical payloads |
| `execution_attempt_id` | One execution attempt | Final business effect |
| `business_effect_id` | Recorded effect per contract | Number of times a worker called a function |
| `policy_id`, `policy_version` | Policy and version applied | Account or API key identity |

A message delivered twice can cause the same `decision_id` to appear twice in the observability store. When aggregating event journals, proper deduplication is required; do not treat two telemetry copies as two admissions.

These IDs are useful for tracing in detailed stores, but are usually unsuitable as aggregated metric labels due to high cardinality.

### 3.3. Do Not Assume Totals Must Be Equal

Request count can exceed operation count due to retries. Worker execution attempts can exceed business effects due to error recovery. An allowed admission might not create a job if downstream business conditions fail, depending on chosen architecture.

Therefore, noticing a discrepancy is the starting point for investigation. A clear contract is needed to know which gaps are expected and which indicate defects.

## 4. Decision Vocabulary and Foundational Counts

### 4.1. Non-Overlapping Outcome Classification

For example, each entry into a rate gate maps to exactly one outcome:

```text
ALLOW:  policy permits at this gate
DENY:   policy rejects due to rate conditions
ERROR:  unable to determine a reliable decision or processing failed
EXEMPT: authorized and explicitly recorded exception applied
```

Within the same scope, mode, and observation window:

```text
checks = allow + deny + error + exempt
```

A request rejected by authentication before reaching the gate is not counted in `checks` for that gate. A path where the policy is not applied is not automatically `EXEMPT`; exemptions require justification, whereas bypassing the gate belongs to coverage measurement.

`ERROR` does not guarantee tokens were not spent. If the state store updated before the response was lost, the outcome may be uncertain. Detailed evidence should distinguish states such as `APPLIED`, `NOT_APPLIED`, or `UNKNOWN` when recovery is needed.

### 4.2. Separate Enforcement Mode from Observation Mode

In `SHADOW` mode, the limiter can compute that it would have rejected without actually blocking. Record `would_deny` or an equivalent mode-tagged field; do not add it to actually blocked requests.

Similarly, a `429` response from a different gateway does not prove the rate gate under study returned `DENY`. Distinguish the decision source from the final HTTP outcome.

### 4.3. Counting Events and Summing Costs

Illustrative metrics:

```text
rate_checks_total
rate_requested_cost_total
rate_admitted_cost_total
rate_denied_cost_total
rate_decision_duration_seconds
rate_state_error_total
rate_fallback_total
```

These are conceptual names, not a mandate for a specific library or platform. `requested_cost` is summed only once valid cost is determined; malformed requests belong in a separate bucket rather than fabricating costs into the sum.

Counters must use the same policy units. "10 admitted requests" may correspond to 10 or 1,000 work units, depending on batching and weights.

### 4.4. Measuring Coverage Using a Proper Reference Source

One possible definition is:

```text
coverage = operations at a mandatory boundary with a valid decision
           / total operations at that boundary required to be checked
```

The denominator must draw from a sufficiently independent and reliable source, such as the set of admitted operations combined with entry-path rules. Taking only total events emitted by the limiter to prove "every operation goes through the limiter" misses the exact operations that never emitted an event.

Replays of old idempotency results may not need a new admission decision. Do not flag every retry lacking a new work decision as a gap; evaluate against the exact defined boundary.

## 5. Collecting Evidence at the Decision Point

### 5.1. Structured Measurement Events

An illustrative event for a token bucket:

```json
{
  "decisionId": "decision-812",
  "operationId": "operation-420",
  "accountRef": "account-ref-A",
  "policyId": "REPORT_CREATE",
  "policyVersion": 7,
  "mode": "ENFORCE",
  "stage": "WORK_ADMISSION",
  "decision": "ALLOW",
  "costUnit": "REPORT_UNIT",
  "cost": 4,
  "capacity": 10,
  "refillRatePerSecond": 2,
  "availableAfterRefill": 6,
  "availableAfterDecision": 2,
  "bucketVersionBefore": 37,
  "bucketVersionAfter": 38,
  "stateResult": "APPLIED"
}
```

The numbers show the request took 4 of the 6 tokens determined to be available. Verifying the refill process also requires timestamps, prior state, and semantics of the authoritative store.

Not every event needs to store all fields above. Detail levels depend on audit needs and operational cost, but measurements must suffice to answer the chosen questions.

### 5.2. Capture Numbers from the Same Atomic Decision

If the limiter updates the bucket and telemetry reads the bucket again afterward, another request may already have mutated state. That subsequent read is not reliably the original request's `availableAfterDecision`.

Before/after values used for verification should be returned or emitted from the same authoritative arbitration point. Log arrival order at the observability system is not automatically bucket update order; state versions or reliable ordering help during replay.

Account info, cost, and policy version must come from verified data. Client-declared `cost` headers, tenant labels, or timestamps do not become truth merely by being logged.

### 5.3. Metrics, Logs, and Audit Journals Have Different Guarantees

- Aggregate metrics suit trends, ratios, and distributions.
- Traces connect stages of a flow, but may be sampled.
- Structured logs aid detailed investigation, but can be dropped or duplicated.
- Durably designed journals can support fuller reconciliation if paired with appropriate write mechanisms.

A process can update the bucket and crash before emitting telemetry. Never treat missing metrics as proof that no admission occurred.

If complete evidence is required, design durable recording or emission tied to the decision point, such as a journal or outbox in a supporting store. Do not assume console logging is atomic with a database transaction or a counter in another system.

Observability failures must not silently disable rate limiting either. Handle evidence gaps and operational behavior by design rather than allowing all requests whenever metrics fail.

## 6. Verifying Strictly Against the Policy Model

### 6.1. Fixed Window: Check Exact Window Boundaries

For a fixed window allowing up to 100 units per calendar minute, sum admitted cost by exact subject key and server-defined window.

100 units near the end of one minute and 100 units at the start of the next can be valid under that model. Do not run a 60-second sliding window on a dashboard and conclude the fixed window broke, if the policy never promised a limit over every 60-second span.

However, if the product needs to block bursts across boundaries, measurement can prove the chosen model fails the objective. In that case the issue is the policy or design, not just a counter bug.

### 6.2. Sliding Window: Lock Down Accuracy

For an exact sliding window, check total cost of admissions within the applicable span. If the algorithm uses approximation, evaluation must account for the error bounds the system actually guarantees.

Sampled trace data is insufficient to prove a hard limit was never exceeded. It only reflects the subset of traffic retained by that sampling mechanism.

### 6.3. Token Bucket: Account for Bursts

With capacity `B`, constant refill `r`, and interval length `dt`, a general upper bound for admitted amount is:

```text
admitted_cost in interval <= B + r × dt
```

This bound assumes the same logical bucket, preserved state, and no policy changes or out-of-model top-ups. If starting tokens for the interval are known, a tighter bound applies; verifying step-by-step decisions also requires tracking refills and capacity caps along history.

For example, `B = 100`, `r = 10 units/second`: an almost instantaneous spike of 100 units can be valid when the bucket is full. Seeing a short-term rate above 10 and calling it a breach misunderstands burst semantics.

Conversely, a low hourly average does not prove every short burst was valid. Overly coarse dashboards can hide multiple instances each granting separate bursts to the same account.

### 6.4. Replays Require Sufficient Evidence

To verify step-by-step, you need a verified initial state or checkpoint, costs, decision ordering, time source, and active policy versions. When configuration changes mid-interval, apply the exact effective timestamp rather than applying current parameters retroactively to all history.

Do not use log ingestion timestamps to refill if the limiter used a different time source. When events, checkpoints, or reliable ordering are missing, the verdict should be insufficient evidence rather than claiming certainty of violation or compliance.

## 7. Ratios, Distributions, and Reading Numbers

### 7.1. Rejection Ratios Must Have Clear Denominators

In enforcement mode, a common ratio is:

```text
denial_ratio = deny / (allow + deny)
```

It excludes `ERROR` and `EXEMPT`, so report those two groups separately as well. Folding errors into denials can make it look like the policy is blocking abuse when the state store is actually disconnected.

Cost-weighted ratio is a different quantity:

```text
weighted_denial_ratio
  = denied_cost / (admitted_cost + denied_cost)
```

Use the formula only when both sums share the same units and scope. A zero denominator should be rendered as no applicable data, not turned into a 100% success rate.

### 7.2. Arithmetic Example

A call-attempt gate in a measurement window shows:

```text
ALLOW  = 8,000
DENY   = 1,800
ERROR  =   100
EXEMPT =   100
Total checks = 10,000

Admitted cost = 24,000 units
Denied cost   = 12,000 units
```

Here the denial ratio among definitive allow/deny decisions is about 18.37%; error rate across all checks is 1%; exemption rate is 1%. Cost-weighted denial ratio is about 33.33%.

Reporting only "18.37% of requests were limited" can cause readers to miss that rejected items represented a larger share of workload than request count. Neither figure yet proves those decisions were right or wrong without verifying the policy.

Among the 8,000 calls passed by the attempt gate, 1,200 might only return old idempotency results, 600 might fail downstream business conditions, and 6,200 might create new jobs. Allows at this gate do not have to equal job count.

### 7.3. Latency and Resource Impact

Measure decision duration distributions, state-store call counts, errors, timeouts, queue depth, and downstream resource usage. A limiter that protects budgets accurately yet adds heavy latency can still degrade legitimate business completion.

Histograms summarize distributions when bucketed and unitized properly. Never average per-instance p95 values and call it the system-wide p95; percentiles cannot be aggregated that way.

Cumulative counters must be interpreted over time intervals and handle process restarts. Directly comparing two totals with different lifetimes can yield false conclusions about traffic growth or decline.
