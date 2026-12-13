# Velocity signal correlation — Correlating behavioral velocity signals

## 1. What can a single isolated counter miss?

A rewards program allows each account to submit at most a few requests within a time period. An abuser uses multiple accounts, rotates IP addresses, and splits submissions. Each individual account and each IP stays below the threshold, yet multiple accounts operate across one group of devices, direct payouts to the same recipient, and appear within the same short window.

**Velocity signal correlation** is the linking of signals regarding volume, cadence, outcomes, and entity relationships across defined time windows to detect behavioral patterns that are hard to see from a single counter. "Correlation" here refers to associating entities, time, and business context; it does not necessarily mean computing statistical correlation coefficients, nor does it prove causality or fraud on its own.

This lesson belongs to the **Rate Limit Abuse** chapter, module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`. The focus is combining signals to protect business rules while maintaining object-level authorization, state machines, transactions, and idempotency. All figures, thresholds, and schemas in this lesson are illustrative, not default configurations for production systems.

After this lesson, you should be able to:

- Define each velocity metric by exact event, entity, window, and unit.
- Correlate multiple signal dimensions without treating IPs or fingerprints as certain identities.
- Distinguish repeated requests, logical business operations, and redelivered events.
- Handle late-arriving events, stale snapshots, and concurrent updates.
- Choose scoped, explainable, and testable responses.

### Rate limiting and correlation solve two different problems

Rate limiting answers questions like "is this principal allowed to send another request in the current window?". Correlation asks further: "are multiple principals coordinating in a suspicious pattern?". A correlation analyzer can inform limit selection or verification prompts, but it does not replace atomic limit enforcement and business-service invariants.

For example, a low risk score does not permit claiming two rewards against the rules. Likewise, a high risk score does not automatically authorize locking every function of an account.

## 2. Invariants to protect

| ID | Invariant | Failure to prevent |
| --- | --- | --- |
| V1 | Entities and tenants used to attribute signals come from trusted context | Client modifies `userId` to attribute signals to a victim |
| V2 | Each feature has an explicit event, unit, window, and deduplication definition | Adding request counts with monetary amounts or sessions as one quantity |
| V3 | Replayed events do not automatically become new behavior | Consumer restart doubles reward claim counts |
| V4 | Network-layer retries remain distinct from unique business effects | Deduplicating all retries hides attack load, or counting one payout as multiple payouts |
| V5 | Missing, stale, or errored data is never defaulted to zero | Feature store failure causes the system to treat all activity as low risk |
| V6 | Correlation does not grant authorization or bypass state machines | Passing a challenge and directly calling a payout API in an invalid state |
| V7 | Decisions and actions are bound to a version, scope, and expiration | An old alert applies indefinitely to all of a principal's resources |
| V8 | Hard limits, budgets, and duplicate-grant prevention withstand concurrency | Two requests read a low counter simultaneously and both exceed the limit |
| V9 | Impact on legitimate users is controlled | Blocking an entire corporate network because multiple users share an IP |

Signals are inputs to policy. Final decisions also depend on confidence, freshness, impact level, permissions, and specific business rules.

## 3. Event collection and entity identification

### 3.1. Event contract

```text
VelocityEvent
  eventId, eventType, schemaVersion
  occurredAt, ingestedAt, sourceService
  tenantId, actionFamily
  actorSubjectReference, authenticationContext
  attemptId, logicalOperationId
  resourceType, resourceReference
  deviceReference, deviceConfidence
  networkReference, beneficiaryReference
  outcome, reasonCode
  correlationId
```

Fields may be optional depending on event type, but their semantics must be unambiguous. `actorSubjectReference` comes from authentication; tenant and resource are resolved by the server against actual scope. An unauthorized request must not be recorded as an action performed by the resource owner.

`actionFamily` groups endpoints serving the same business purpose, such as different API versions for claiming a reward. If each endpoint has an isolated counter, callers can split requests across paths to evade limits. Conversely, do not merge operations with vastly different costs and impacts merely because they share a URL prefix.

| Identifier | What does it identify? | Duplicate handling |
| --- | --- | --- |
| `attemptId` | One specific server request intake | Replayed events for the same attempt do not create a new attempt |
| `logicalOperationId` | One server-managed business operation | Multiple retried requests may point to the same operation |
| `eventId` | One immutable event emitted by a producer | Duplicate deliveries keep the same ID for consumer deduplication |
| `correlationId` | Links steps within a flow | Aids tracing; does not guarantee uniqueness or deduplication |

Clients may supply idempotency keys, but the server must bind the key to the principal, action type, and valid payload. Rotating keys must not mint new identities, bypass per-account limits, or break reward uniqueness constraints.

### 3.2. Confidence levels of linkages

| Linkage dimension | Utility | Limitations to remember |
| --- | --- | --- |
| Authenticated account | Groups actions of the same account | One person may hold multiple accounts; accounts can be compromised |
| Device token/fingerprint | Identifies shared or changing device patterns | Can be reset, emulated, or shared; signed tokens do not prove a single human |
| IP or network group | Reveals bursts and source dispersion | NAT, VPNs, proxies, and mobile networks make linkage uncertain |
| Recipient/payout instrument | Detects concentration of benefits | Requires server-managed tokens; legitimate sharing cases exist |
| Target object | Multiple sources probing one resource | Avoid blaming the owner for traffic sent by others |
| Campaign/tenant | Tracks consumption rate and coordination | Does not authorize sharing data across tenants |

OWASP notes that distributing requests across proxies can keep per-IP traffic low even during a large attack. Therefore, IP addresses must be evaluated alongside other context rather than serving as a sole identifier. See the [Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html); in this lesson, the multi-dimensional principle is applied to business behavior.

Network addresses must be derived from a configured trusted proxy chain. Never accept arbitrary client-set header values as canonical IPs. Unauthenticated requests need dedicated keys and limits; do not assign all unauthenticated visitors to one synthetic principal and treat them as a single account.

## 4. Defining velocity before writing rules

For entity `x`, action family `a`, evaluation time `t`, and window length `W`, we can define:

```text
C_attempt(x, a, W, t)
  = count of distinct qualifying attempts in interval (t - W, t]

C_committed(x, a, W, t)
  = count of distinct qualifying operations committed successfully in the defined interval

D_account(device, W, t)
  = count of distinct accounts with qualifying events linked to the device

S_amount(beneficiary, currency, W, t)
  = monetary sum of qualifying committed operations, per currency
```

Explicitly specify which timestamp defines the window: request intake time or commit time. Never alternate between the two across producers. The interval `(t - W, t]` is one convention; implementations may choose another, provided it is consistent and tested at boundaries.

Monetary amounts must use the smallest currency unit and never be summed directly across different currencies. If conversion is needed, the exchange-rate source, timestamp, and rounding method must be part of the feature definition. Reversals or refunds are separate business events; never erase prior spend history to make velocity look lower.

Failure rates must use the right denominator. For example, rejected operations over finalized operations in the same evaluation cohort; track in-flight operations and latency separately rather than treating them as successes or failures. With small sample sizes, high failure ratios can be highly unstable.

## 5. Combining signals across multiple dimensions

### 5.1. Fan-out, fan-in, and behavioral sequences

| Pattern | Question to verify | Counter-context to consider |
| --- | --- | --- |
| One device -> many accounts | Are multiple accounts performing the same action within a short period? | Shared devices, kiosk support, computer labs |
| Many accounts -> one recipient | Are benefits concentrating abnormally on one destination? | Authorized representatives or shared receiving accounts |
| One account -> many recipients | Is someone probing many targets or splitting transactions? | Corporate accounts with legitimate distribution activity |
| Many IPs -> same account/device group | Is network rotation masking aggregate velocity? | Corporate VPNs, mobile carrier handoffs |
| Many sources -> same target object | Is there a coordinated probe against one resource? | Legitimate public activity or traffic spikes |
| Sensitive profile change -> payout request | Does the sequence fit valid state and permissions? | Legitimate user just updated details; still verify within proper scope |

Behavioral sequences require valid relationships between events. "A login and a payout request occurred in the same minute" is not enough to link them. Verify the exact account, session, or related operation, along with clock source and ordering reliability. When ordering matters to an invariant, use business state/versioning rather than inferring from nearby timestamps.

Do not apply unbounded transitive closure. A sharing an IP with B, and B sharing a device with C, does not prove A and C are the same person. Linkage graphs must bound time windows, edge types, confidence levels, and hop depth to avoid collapsing an entire public network into one suspect cluster.

### 5.2. Example where individual limits remain untouched

Suppose within a 10-minute window, the system observes:

| Observation | Illustrative value |
| --- | --- |
| Total reward claim requests | 48 distinct attempts |
| Authenticated accounts | 24 accounts, 2 attempts each |
| IPs | 5 IPs, with 10, 10, 10, 9, 9 attempts respectively |
| Device reference | Single device reference, with documented linkage quality |
| Recipient | Single server-resolved beneficiary reference |

If illustrative limits are 3 attempts/account/10 minutes and 12 attempts/IP/10 minutes, every individual key remains below its limit. However, `D_account(device, 10m) = 24`, total attempts per device is 48, and expected benefits all point to one recipient. Correlation exposes the pattern needing review.

An illustrative rule can require multiple conditions simultaneously:

```text
Within the same tenant and actionFamily:
  distinctAccountsByDevice10m >= 12
  AND claimAttemptsByDevice10m >= 40
  AND high concentration toward a server-verified beneficiary
  AND data is sufficiently fresh, has enough samples, and linkage meets quality requirements
=> require step-up verification or route to review per policy
```

These thresholds merely illustrate rule expression. Do not conclude "48 requests equals 48 rewards granted"; attempt counts and committed operation counts are separate features. Correlation results also do not prove the device reference represents a single physical device or confirm fraud.

If a corporate network has many users where each account has distinct history, devices, and recipients, a high aggregate IP signal should be interpreted differently. Resource protection against heavy traffic may still be needed, but load-management decisions should not be recorded as a conclusion that everyone on the network is abusive.

### 5.3. Avoid double-scoring the same evidence

`requestsPerDevice1m`, `requestsPerDevice10m`, and `requestsPerDevice1h` contain many overlapping events. Account counts and session counts can also rise from the same underlying source. Summing scores from each feature as if they were independent inflates confidence.

Group signals by meaning—such as intensity, entity dispersion, benefit concentration, outcomes, and context. Policy should explain which groups support a decision and which merely provide context. A rule with multiple conditions drawn from the same event set does not automatically represent multiple independent sources of evidence.

Multiple windows can be used to capture both bursts and sustained behavior, such as 1 minute, 10 minutes, and 24 hours. Do not simply add counts from nested windows. Slow-and-steady abuse may require longer windows; longer windows in turn require accounting for time-of-day variance, campaigns, and account types.

## 6. Time, late data, and freshness

### 6.1. Three distinct timestamps

- **Event time**: when the event occurred according to an authoritative server source.
- **Ingestion time**: when the collection system received the event.
- **Processing time**: when the processor actually updates aggregates or emits outputs.

An event occurring at 10:00 that reaches the processor at 10:04 must not be arbitrarily shifted to 10:04 in an event-time feature. User-device timestamps are purely informational unless verified; callers must not supply past timestamps to drop new requests outside the window.

In stream processing, watermarks estimate event-time progress; data can still arrive late. This concept is explained in the [Apache Beam Programming Guide — Watermarks and late data](https://beam.apache.org/documentation/programming-guide/#watermarks-and-late-data). A watermark is not absolute proof that all past events have arrived.

The design must specify how late an event may arrive and still update aggregates, when late data routes to reconciliation, and how replays avoid double counting. State retention must cover the longest window plus supported lateness; deduplication retention also depends on actual replay horizons. Evicting state too early can cause old events to be counted again or vanish from required features.

### 6.2. Snapshots must carry quality metadata

```text
VelocitySnapshot
  tenantId, entityScope, actionFamily
  featureSchemaVersion, aggregationVersion
  windowDefinition, featureValues
  asOfEventTime, computedAt, observedLag
  sampleCounts, missingFeatures, sourceHealth
  exactOrApproximate, snapshotVersion
```

A recent `computedAt` does not guarantee the underlying data is fresh if the pipeline is lagging. Check `asOfEventTime`, lag, and source health. Never turn `missingFeatures` into 0 or use an expired snapshot as if there were zero activity.

Distinct counts may be exact or approximate. When using approximate sketches, document error bounds and uncertainty zones around thresholds. An approximate metric can support routing decisions; it cannot replace strict invariants like ensuring monetary totals stay within budget.

Late events can alter current evaluations or trigger re-review. They do not rewrite history to pretend "the system already knew those facts when making the earlier decision." Retain the exact snapshot and reasoning actually used at the prior evaluation, while recording supplemental evaluation results separately.

### 6.3. Checking window boundaries

Fixed windows can allow a cluster of requests at the end of one window and the start of the next to create a large short-term burst. Sliding windows and token buckets behave differently; policy must know which window type a counter measures.

When using small sub-buckets to approximate a sliding window, document boundary errors. Never call an approximate bucket sum an exact sliding window. Across multiple machines and regions, account for clock skew, replication lag, and snapshot consistency; client timestamps do not solve any of those issues.

## 7. Architecture combining fast-path enforcement and stream analytics

```mermaid
flowchart TD
    R[Request] --> I[Trusted ingress]
    I --> L[Fast rate limiter]
    L --> A[Authentication and object authorization]
    A --> P[Policy evaluation for action]
    P --> B[Business service and invariants]
    I --> E[Attempt events by source and scope]
    B --> O[Business transaction and outcome outbox]
    O --> E
    E --> S[Normalize, deduplicate, aggregate]
    S --> F[Feature snapshot with freshness]
    F --> P
    P --> D[Scoped and time-bounded decision record]
```

The fast path protects against bursts and enforces limits requiring immediate response. Stream processing supports multi-entity relationships, long windows, and post-event analytics. A pipeline lagging by several seconds cannot be assumed to reflect all current requests for enforcing an immediate hard limit.

Pre-authentication events have their own event type and confidence level. Only after authentication does the system attach the verified actor and in-scope objects. Never take an unauthenticated username entered by an outsider and record it as authenticated behavior by the victim.

A feature snapshot may not yet include the request currently being evaluated. Policy must specify whether evaluation uses pre-request state or includes the current request. If adding a direct delta to reduce latency, identify whether the attempt already appears in the snapshot to avoid double counting.

### 7.1. Atomic boundary for deduplication and aggregate updates

If a consumer marks an event as processed before updating counters, a crash in between loses the signal. If it updates counters before marking processed, a crash can double-count the signal on replay. Both steps must be protected within the same transaction or an equivalent atomic state/checkpoint mechanism.

Java pseudocode illustrating **single-partition** processing, not a specific library API:

```java
void processPartitionEvent(PartitionEvent input) {
    VerifiedEvent event = sourcePolicy.verifyAndNormalize(input);
    PartitionKey key = routing.deriveAuthorizedPartition(event);

    partitionStore.atomic(key, state -> {
        if (state.hasSeen(event.eventId())) {
            return; // Duplicate delivery, not a new action
        }

        Instant eventTime = timestamps.requireTrustedTime(event);
        retention.requireSupportedEvent(eventTime, state);

        state.updateDefinedWindows(event, eventTime);
        state.markSeen(event.eventId(), retention.dedupPolicy());

        VelocitySnapshot snapshot = state.buildSnapshot(
            aggregationVersion, processingClock.now(), sourceHealth.current()
        );
        state.persistSnapshot(snapshot);
        state.appendOutbox(snapshotChanged(snapshot.id(), snapshot.version()));
    });

    input.acknowledgeAfterDurableCommit();
}
```

Deduplication keys should include a producer namespace if needed to prevent collisions, paired with contractually stable event IDs. Schema changes must not turn a replayed event into a new event. This does not replace logical operation keys: two distinct events can describe the same operation. Operation-level features must track operations already counted while still allowing valid state-transition events for that operation to be processed as defined.

One event may update partitions keyed by account, device, and recipient. If these reside on different shards, a local single-partition transaction does not update all dimensions atomically. Durable fan-out, per-destination deduplication, retry/reconciliation mechanisms, and per-dimension lag visibility are required. Acknowledging an event at the router before work for all destinations is durably persisted can lose part of the signal.

Events that are invalid or too old under the contract must be recorded and handled separately while reflecting source health. Never silently drop data and still publish a snapshot marked complete.

### 7.2. An atomic counter is not an entire limiter

An atomic increment command does not automatically make an application's read–decide–update sequence atomic. Similarly, incrementing a counter and setting a TTL in two separate commands can leave corrupt state if the process stops in between. The [Redis documentation on INCR](https://redis.io/docs/latest/commands/incr/) discusses this issue in the rate-limiter pattern and server-side coordination techniques.

The enforcement layer must uphold the quota consumption contract, result checking, and key lifecycle. Across multiple keys or shards, never assume a local script or transaction spans everything. Define the actual consistency guarantees, partial-failure handling, and acceptable error bounds.

Per-instance counters make total limits scale with instance count if uncoordinated. Across multiple regions, eventually consistent snapshots may miss activity in other regions. When the invariant is a strict global cap, use an authoritative decision point or controlled quota allocation; do not rely solely on lagging analytical aggregates.

Monetary budgets and duplicate-reward locks must be enforced by the business service using appropriate transactions and database constraints. A Redis signal counter does not replace a ledger and does not turn business database updates into part of a cache transaction.

## 8. Turning correlation into scoped decisions

### 8.1. Order of checks

An evaluation flow can proceed as follows:

1. Validate request, authenticate, and check object-level authorization; unauthorized requests must never proceed due to a low risk score.
2. Enforce fast rate limits for the appropriate scope; passing a challenge does not automatically grant extra quota outside policy.
3. Read the feature snapshot along with freshness, source health, sample sizes, and linkage quality.
4. Apply policy to choose allow, increased observation, step-up verification, temporary restriction, or review routing for the action under evaluation.
5. The business service re-verifies state, version, and invariants at the moment mutations occur.
6. Record the actual outcome for subsequent evaluation and reconciliation; never record "payout succeeded" merely because the request passed admission.

Each decision should store entity scope, action, related resource/operation, policy version, snapshot version, supporting signal groups, missing-data status, timestamp, and expiration. If an action alters permissions or state, store a separate plan/scope and verify authorization to execute it.

### 8.2. State machine for risk-based responses

```mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> OBSERVE: Signals warrant monitoring
    OBSERVE --> CHALLENGE_REQUIRED: Verification conditions met
    CHALLENGE_REQUIRED --> NORMAL: Valid verification for granted scope
    OBSERVE --> TEMP_RESTRICTED: Policy permits specific restriction
    CHALLENGE_REQUIRED --> TEMP_RESTRICTED: Escalation conditions met
    TEMP_RESTRICTED --> OBSERVE: Expired or review alters measure
    OBSERVE --> NORMAL: Re-evaluation meets recovery conditions
```

This represents the response state for a specific scope, not a permanent good/bad label on a user's identity. Separate trigger and recovery thresholds (hysteresis) may be needed to avoid flapping, but all durations and recovery rules must be explicit.

A completed challenge must be bound server-side to the actor, action, target object or operation, nonce, and expiration per design. Clients must never supply `challengePassed=true` or `riskScore=0` to unlock actions. Verification for claiming a reward must not automatically authorize changing recipients or withdrawing funds in a separate flow.

If snapshot or resource state changes before a sensitive action commits, re-check validity against policy and invariants inside the resource-owning service. Never let an old allowance decision become an indefinite execution pass.

### 8.3. When signal sources fail

Missing features do not mean zero risk. Degradation policies should be tiered by impact and time-bounded: low-impact actions may proceed under fallback limits; sensitive actions may require verification or wait for further inspection. These choices must be pre-defined, observable, and must never bypass mandatory authorization or invariants.

Conversely, a pipeline failure is not sufficient evidence to treat every account as abusive. Temporary restrictions must be properly scoped, time-bounded, recoverable, and reconciled. A late event or consumer restart must not keep resetting restriction timers indefinitely.

## 9. Cost, data authorization, and signal poisoning

### 9.1. Controlling cardinality and hot keys

API callers can generate countless distinct device, session, or parameter values to explode key cardinality. Canonicalize inputs, bound sizes, and verify sources before using attributes as aggregation dimensions. Never place raw query strings or arbitrary client-supplied values directly into cache keys or metric labels.

Low-confidence dimensions may need state budgets, TTLs, sampling, or suitable approximate structures. When resource caps truncate counts or yield only lower bounds, snapshots must reflect that status; never treat truncated counts as exact values. Missing dimensions must not be replaced with one shared dummy device ID for everyone.

A very popular beneficiary or campaign can create a hot key. Load partitioning must preserve aggregate semantics and committed consistency guarantees. Sharding a counter while reading only one shard loses total velocity. Hard caps and approximate analytics need distinct strategies.

Correlation graphs must bound edge counts, traversal depth, latency, and query cost. An account with many edges must never cause a normal request to load an entire history or entire tenant into memory.

### 9.2. Tokenization and authorization

Collect only attributes necessary for control purposes. Use system-managed references or tokens for recipients and payment instruments, avoiding raw sensitive data in counter keys, logs, or dashboards.

If stable pseudonymous keys are required, use HMAC with proper canonicalization and scoping rather than plain hashes of guessable values. Pseudonymization does not automatically make data anonymous; access control, retention, and key management still apply. Rotating keys or changing canonicalization can split window history, requiring versioning and migration plans.

Tenant features must be tenant-namespaced by default. Cross-tenant correlation, if genuinely authorized for a specific purpose, requires dedicated design and authorization; a technical rule does not automatically grant permission to share data across customers.

Investigation consoles must allow authorized reviewers to see only entities, sources, and evidence within their scope. User-facing APIs must never return details about other accounts simply because they share a cluster. Correlation queries and exports also require object-level authorization checks.

### 9.3. Preventing signal poisoning and false lockouts

If failed attempts against a stranger-supplied username automatically lock the account owner, attackers can trivially cause denial of service against victims. Separate the request-submitting actor, the targeted object, and the authentication strength of the link; choose resource-protective responses without misattributing blame.

Self-learning baselines can also be gradually drifted upward by sustained abusive traffic. Never raise thresholds automatically just because recent traffic is higher. Calibration datasets must account for source, labels, seasonality, product changes, and bias introduced by existing blocks.

Do not treat multiple signals generated by the same weak source as multiple independent confirmations. For example, a caller can freely alter user-agent, cookie, and self-reported device ID; those three values do not constitute three trustworthy pieces of evidence.

## 10. Policy calibration and operational observability

### 10.1. Evaluable rollouts

Before enabling high-impact responses, run in shadow mode to log prospective decisions without enforcing them. Shadow mode never means disabling existing authorization checks, hard limits, or core invariants protecting the system.

Data replays must run in a dedicated evaluation environment or namespace without re-emitting real side effects. To evaluate a decision at time `t`, use only information the system could actually know at `t`; feeding late data or future outcomes into historical features makes evaluation quality look artificially better.

Version schemas, feature definitions, aggregation algorithms, and policies. When changing rules or counting logic, compare across appropriate cohorts and traffic segments with a rollback plan. Never silently reset all counters on deployment and claim abuse dropped.

### 10.2. Metrics to monitor

| Metric group | Operational question |
| --- | --- |
| Event lag, late rate, schema error rate | Is the system evaluating on missing or stale data? |
| Dedup hits, attempt/operation/outcome discrepancies | Are replays, retries, or producers distorting counts? |
| Cardinality, hot keys, state evictions, snapshot misses | Are costs rising or is state being lost unexpectedly? |
| Decisions by reason code and scope | Which rules are driving challenges, restrictions, or reviews? |
| Verification outcomes and independent reviews | Are signals separating patterns of interest? |
| Actions blocked by state/version checks | Are correlation decisions frequently going stale before execution? |
| Recovery latency and overdue restrictions | Are legitimate users remaining restricted for too long? |

Challenge pass rates, alert counts, or appeal approval rates are not equivalent to precision or false-positive rates. Each metric is affected by sampling, user ability to respond, and existing mitigations. Reliable labeled evaluation sets and clear measurement caveats are essential.

Multiple rules may fire alerts for the same cluster. Alerts can be grouped by scope, time window, and policy version to avoid overload, while preserving fresh evidence and avoiding masking differences between tenants or independent behaviors.

## 11. Testing abuse scenarios and data failures

Tests must verify feature values, policy decisions, and business effects together—not merely assert that a function returns `HIGH_RISK`.

| Scenario | Expected observable outcome |
| --- | --- |
| 24 accounts, 5 IPs, same device/beneficiary from example | Multi-dimensional features detect the event cluster even though individual counters stay below threshold |
| Many legitimate users sharing an IP | Shared IP is not treated as shared identity or automatic abuse |
| Client alters actor, tenant, or device reference | Authoritative actor unchanged; self-reported fields handled at proper trust level |
| Client spoofs network address headers | Canonical address derived via trusted proxy configuration |
| Switching API endpoints/versions for the same action | Action family mapped accurately without splitting total limits unintentionally |
| Same event delivered twice | Aggregate does not increment twice for that event |
| One operation with multiple retry attempts | Attempt count reflects intake calls; committed-operation count counts valid effects per definition |
| Rotating idempotency keys continuously | Does not create new identities, evade account quotas, or break business uniqueness |
| Two consumers updating one partition | Deduplication and aggregates stay accurate without lost updates or duplicate side effects |
| Fan-out succeeds on one dimension, fails on another | Retries/reconciliation recover missing parts; snapshot reflects actual lag/quality |
| Out-of-order events or outcome arrives before attempt | Does not fabricate invalid causality; outcome calculations handle incomplete state |
| Event right on window boundary | Counted per published boundary convention without off-by-one errors |
| Late event within supported horizon | Aggregate updated by event time and deduplicated properly |
| Replay beyond deduplication/state retention | Follows rebuild/reconciliation contract; does not treat old events as new behavior |
| Missing or stale snapshot | Never substituted with zeros; degradation policy triggered and reason logged |
| Identical identifier values across two tenants | Data is never linked across tenant scope |
| Approximate distinct count near threshold | Decisions handle uncertainty zones per policy rather than treating estimates as exact |
| Random device IDs causing cardinality spike | State budget protected; errors/saturation observable |
| Passing challenge for one action then calling another | Challenge authorization is not reused outside its scope |
| Stale allow decision when resource state/version changed | Business service blocks the now-invalid action |
| Concurrent requests at quota/budget threshold | Hard limits and invariants enforced by authoritative service |
| Late events or restarts replaying alerts | Does not create duplicate mitigations or extend restrictions endlessly |

For concurrency tests, use barriers or controlled coordination to align requests at contention points rather than random `sleep` calls. For time windows, use controllable test clocks instead of waiting in real time.

Crash points worth testing include: after aggregate update but before acknowledgment, after business commit but before outbox emission, and after a restriction takes effect but before consumers receive the result. The goal is recovery without losing signals or duplicating effects within published guarantees.

## 12. Checklist when designing a correlation rule

- Is it explicitly stated whether the feature counts attempts, operations, outcomes, or monetary amounts, along with the exact unit and denominator?
- Where are entities attributed from, what confidence do they carry, and how could clients manipulate them?
- Do windows, timestamps, deduplication, late data, and retention share a single consistent contract?
- Does the rule double-score the same body of evidence?
- Are snapshots fresh enough, adequately sampled, and transparent about missing or approximate sources?
- Are responses scoped to the exact action, object, and duration, with a recovery path?
- Do retries and fan-out preserve accurate counts, while monetary, authorization, and state invariants remain independently protected by the business service?
- Can every decision be explained using the exact snapshot used and verified against business-logic attack scenarios?
