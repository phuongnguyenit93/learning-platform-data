# Anomalous velocity pattern — Unusual activity velocity patterns

## 1. Velocity anomalies are more than sending many requests

A customer submitting a few refund requests over several days may be completely normal. If the same account suddenly submits many requests across multiple orders within a few minutes, that behavior deserves further evaluation. However, a high request count can also come from network-error retries, legitimate support tools, or a normal traffic surge.

An **anomalous velocity pattern** is an activity pattern whose rate, burstiness, or scale changes noticeably relative to a defined context. What is measured is not limited to requests per second. You can measure business intents, distinct objects, total requested value, failure rates, or intervals between sensitive steps.

In business logic protection, velocity detection helps identify transaction splitting, probing multiple objects, rapid state changes, or spreading operations to evade limits. This signal complements object-level authorization, state machines, transactions, idempotency, and invariants. It does not replace those controls.

After this lesson, you will be able to:

- Choose the right counting unit for a business behavior.
- Design features by time window, identity, and object.
- Distinguish baselines, anomaly thresholds, and mandatory hard limits.
- Handle retries, duplicate events, late-arriving events, and distributed behavior.
- Translate signals into scoped, explainable, and testable responses.

The main example in this lesson is refund requests in a multi-tenant system. All thresholds, durations, and policies are illustrative, not a universal fraud-detection rule set.

## 2. Distinguishing anomalies, limit violations, and fraud

### 2.1. Three non-synonymous concepts

| Concept | Question to answer | Example |
| --- | --- | --- |
| Anomalous velocity | How much does current behavior differ from expected context? | An actor going from about two to nine refund intents in five minutes |
| Limit violation | Does the action exceed a mandatory limit? | Total refunded and reserved amount exceeds captured amount |
| Verified fraud | Is there sufficient evidence to conclude fraud under process? | Independent investigation confirms abuse |

An actor can behave unusually yet still be legitimate. An action that looks completely normal can still violate authorization or business state. Therefore, never allow a low risk score to legitimize modifying a locked price, refunding past the remaining balance, or reusing an approval on the wrong object.

Hard limits require consistent checking and reservation at the command admission point. Analytical features can be approximate or delayed if used only for alerting; they should not be used to claim enforcement of an exact financial invariant.

### 2.2. Velocity patterns worth observing

| Pattern | Manifestation | What to distinguish |
| --- | --- | --- |
| Burst | Many actions concentrated in a short time | Retries, legitimate batches, authorized automation tools |
| Fan-out | One actor affecting many objects | Legitimate support assignment vs. probing unauthorized objects |
| Fan-in | Many actors converging on a linked resource | Legitimate sharing vs. coordinated abuse |
| Total value growth | Many small requests creating large impact | Low count does not mean low impact |
| High failure rate | Many rejections or conflicts | Rollout bugs, stale data, or probing behavior |
| Rapid step sequence | Sensitive change followed very quickly by next action | Valid automated workflow vs. suspicious sequence |
| Prolonged distribution | Each account slow, yet total linked activity high | Requires long windows and evidenced linkage |

Not every pattern can be caught by a per-IP or per-minute rate limit. Features must be chosen based on how the business logic can be abused.

## 3. Choosing the right events before choosing thresholds

### 3.1. Attempts, intents, and effects are three different units

Suppose a client sends a refund request, loses the response, and retries three times with the same idempotency key. The server creates only one intent and ultimately executes one refund. The numbers might be four attempts, one intent, and one effect.

| Event type | Meaning | Illustrative use |
| --- | --- | --- |
| `ACTION_ATTEMPT` | An action call recorded by the server under collection rules | Detecting spam, repeated probing, or rejection rates |
| `INTENT_CREATED` | A new business intent created | Measuring the rate of creating distinct requests |
| `INTENT_UPDATED` | Intent content modified per workflow | Detecting repeated edits or sensitive parameter changes |
| `ACTION_COMMITTED` | A business transition committed | Measuring local impact actually accepted |
| `EXTERNAL_EFFECT_CONFIRMED` | External side effect confirmed | Measuring funds or transactions completed at recipient |

Events must have clear definitions. For example, `ACTION_ATTEMPT` may apply after authenticating the actor and validating basic structure; unauthenticated or malformed traffic is measured separately. Do not attribute every request containing an `actorId` field to a client-asserted identity.

An HTTP retry is a new attempt if the server actually receives the request again. However, a broker redelivering an already recorded event must not become an extra attempt. Therefore, server-managed event IDs and intent identifiers must be kept distinct.

### 3.2. Illustrative event schema

```json
{
  "eventId": "evt-server-812",
  "eventType": "INTENT_CREATED",
  "tenantId": "tenant-A",
  "actorId": "actor-17",
  "canonicalAction": "refund.request",
  "intentId": "refund-71",
  "intentRevision": 1,
  "subjectType": "ORDER",
  "subjectId": "order-501",
  "amountMinor": 150000,
  "currency": "VND",
  "occurredAt": "2026-11-22T03:04:00Z",
  "recordedAt": "2026-11-22T03:04:01Z",
  "outcome": "CREATED"
}
```

This is illustrative data. Actor, tenant, canonical action, and state must be derived or verified on the server side. `occurredAt` is the business timestamp from an authoritative source, not a browser-submitted time; `recordedAt` reflects when the collection system recorded the event.

`canonicalAction` converges equivalent endpoints onto the same business action. If web APIs, mobile APIs, and admin tools all create refunds yet are counted in three separate buckets, an abuser can rotate call paths to dilute the feature.

Do not include tokens, passwords, raw card numbers, or authentication credentials in events. If linking by payment method is needed, use a managed reference identifier. Direct hashing of low-entropy data does not guarantee anonymity; tokenization or linkage identifiers must align with access permissions and purpose.

### 3.3. Total value must have clear semantics

Total requested amount differs from total reserved amount and total refunded amount. An intent edited from 100,000 to 150,000 VND does not automatically mean the current requested total is 250,000 VND. Decide whether you are measuring the current value of distinct intents or the sum of delta changes.

To measure the scale of new requests, you can count each intent once with clear value-update rules. To detect repeated parameter tampering, measure edit counts or edit magnitudes in a separate feature. Do not sum all revisions and label the metric "total pending amount."

Also distinguish gross total from net total. A sequence of creating and cancelling many requests may have a net value near zero while still showing anomalous activity. Do not erase attempt history merely because an intent was later cancelled.

Money must be calculated in integer minor units defined by the system and separated by currency. For example, VND may define one unit as one dong. Never add VND directly to USD, and never use binary floating-point numbers for exact monetary constraints.

## 4. Time windows and feature computation

### 4.1. Defining window boundaries

Given evaluation time `t` and length `W`, this lesson uses a sliding window:

```text
(t - W, t]
```

Events at the exact start of the window are excluded; events at evaluation time are included. Each implementation may choose another convention, but it must be consistent and boundary-tested.

Over properly deduplicated events, you can define:

```text
N(g, W, t) = distinct intents of group g in (t-W, t]
D(g, W, t) = distinct objects of group g in (t-W, t]
S(g, W, t) = total value per chosen semantics and same currency
R(g, W, t) = N(g, W, t) / W
```

`g` could be `(tenant, actor, canonical_action)`. If `W` is measured in minutes, `R` has units of intents per minute. Do not compare a per-second rate directly against a five-minute baseline.

### 4.2. Manual calculation example

Evaluate at 10:05 with a five-minute window. New refund intents:

| Timestamp | Intent | Order | Amount (VND) |
| --- | --- | --- | --- |
| 10:00 | I-0 | O-0 | 50,000 |
| 10:01 | I-1 | O-A | 100,000 |
| 10:02 | I-2 | O-A | 200,000 |
| 10:04 | I-3 | O-B | 100,000 |
| 10:05 | I-4 | O-C | 300,000 |

Under the `(10:00, 10:05]` convention:

- Four intents are counted; I-0 lies on the exact left boundary and is excluded.
- Three distinct orders: O-A, O-B, and O-C.
- Total value of counted intents is 700,000 VND.
- Average rate in the window is 0.8 intents per minute.

This is a feature calculation; it does not assert that the requests are authorized or executed. Two intents on O-A must still pass amount invariants and business deduplication. If one intent has three retry requests, attempts increase while the intent count in the table does not.

### 4.3. Fixed windows, sliding windows, and multiple timescales

Fixed windows are easy to aggregate but suffer from boundary effects. For instance, heavy activity at the end of one minute and the beginning of the next can form a short burst where neither individual bucket crosses the threshold.

Sliding windows track recent time more closely but require appropriate storage structures and cost. Bucket or weighted approximations can be useful for alerts, provided error bounds are understood before using them for blocking.

Combining multiple timescales helps catch different behaviors: one minute for bursts, several minutes for fan-out, and longer durations for prolonged splitting. No single window fits every action; thresholds and baselines must share the same unit, scope, and event definition.

## 5. Choosing grouping dimensions to catch distributed behavior

### 5.1. A single dimension often sees only part of the picture

Groupings that can be used include:

| Grouping | Guiding question |
| --- | --- |
| Tenant and actor | Is one identity accelerating intent creation? |
| Tenant and object-owning customer | Are multiple actors targeting the same customer? |
| Tenant and original order or payment | Does one transaction have multiple consecutive refund requests? |
| Tenant and managed payment instrument ID | Are multiple accounts converging on the same linked resource? |
| Tenant and canonical action | Is a business path spiking across the entire tenant? |
| Admin actor and object set | Is bulk activity exceeding normal operational behavior? |

Grouping by IP can add signal, but an IP is not a unique identity. Shared networks can place many legitimate users behind one IP; changing IPs also must not erase an authenticated actor's history. Likewise, a client-mutable device ID cannot be the sole basis for reliable grouping.

Logging out, opening a new session, or switching endpoints should not reset features tied to a business identity. If counters are stored only per session, an abuser can dilute activity across multiple sessions.

### 5.2. Linkage does not mean indicting the entire group

Two accounts sharing a linked method, address, or device may have legitimate reasons. Use that relationship as a contextual signal rather than automatically labeling every member fraudulent.

In multi-tenant systems, preserve data boundaries by default. Cross-tenant aggregation requires a dedicated purpose, authorization, and data protection controls. Never let tenant A's dashboard expose tenant B's accounts or activity through linkage results.

High-cardinality data also creates resource pressure. Using arbitrary header strings or client-supplied IDs as keys lets attackers generate unbounded groups. Enforce schema validation, value domains, retention limits, and memory budgets, while maintaining visibility when granularity must be reduced.

## 6. Contextual baselines and illustrative heuristics

### 6.1. Comparing comparable activity types

A batch-processing specialist behaves differently from a self-service customer. A new tenant differs from a high-volume tenant; weekends, sales events, or operating hours can also shift legitimate traffic.

Baselines should be scoped by sufficiently relevant context, such as actor type, action, tenant tier, and time interval. However, slicing too finely can leave sparse data and unreliable baselines. Track sample counts, freshness, and stability rather than storing only a single average.

Do not exempt service accounts or administrators from all checks just because they have high volume. They may need different baselines and authorities, yet invariants around tenant, amount, state, and approval still hold.

### 6.2. Simple ratio formula

Let `N` be the number of distinct refund intents in five minutes, and `B` be the expected number of intents in the same window type for the chosen context. An illustrative ratio:

```text
velocity_ratio = N / max(B, 1)
```

The value 1 is an illustrative floor to avoid division by zero and exploding ratios when the baseline is very small. It is not optimal for all data. If the baseline is missing, do not replace it with 0 and apply the formula; missing data must be handled explicitly.

For example, an actor with `B = 2` and currently `N = 9` has a ratio of 4.5. Another actor with `B = 20` and currently `N = 30` has a ratio of 1.5. The second actor's absolute count is higher, yet their relative increase is lower.

This ratio is neither a fraud probability nor an indicator of statistical significance. It is simply an explainable feature in an illustrative heuristic.

### 6.3. Combining spike, absolute count, and spread

An illustrative rule might be:

```text
N = unique_refund_intents_5m
D = distinct_orders_5m
B = expected_unique_refund_intents_5m

If data is sufficiently reliable and baseline is suitable:
  burst = N >= 8 and N / max(B, 1) >= 4
  spread = D >= 4
  if burst and spread:
    require review per policy
```

The numbers 8, 4, and five minutes are purely illustrative. The rule requires both an absolute count and a relative increase to avoid small fluctuations near a zero baseline creating huge ratios. The multi-order condition indicates broadening scope, though it does not by itself prove abuse.

Java-style pseudocode:

```java
// Assumes values have already been domain-validated with aligned semantics.
static VelocitySignal evaluate(VelocityFeatures features) {
    if (!features.hasTrustedData() || !features.hasUsableBaseline()) {
        return VelocitySignal.INSUFFICIENT_DATA;
    }

    double ratio = features.uniqueRefundIntents5m()
            / Math.max(features.expectedRefundIntents5m(), 1.0);
    boolean burst = features.uniqueRefundIntents5m() >= 8
            && ratio >= 4.0;
    boolean spread = features.distinctOrders5m() >= 4;

    return burst && spread
            ? VelocitySignal.REVIEW_CANDIDATE
            : VelocitySignal.NO_RULE_MATCH;
}
```

The types in the example are illustrative, not a ready-made library. `NO_RULE_MATCH` only states this rule did not match; it does not conclude the transaction is safe. `INSUFFICIENT_DATA` must never be interpreted as "velocity equals 0." All outcomes still go through appropriate authorization, state, limit, and response policies.

### 6.4. Cold start and skewed baselines

New actors or tenants may lack sufficient history. The system can use a peer-group baseline, a conservative starter policy, or appropriate additional requirements. Record the baseline source and confidence so operators understand the decision.

If the baseline updates too quickly from the very activity being evaluated, a prolonged abusive sequence can gradually become "normal." Use lag buffers, verified datasets, or baseline update rate caps. Conversely, discarding every alerted transaction without checking outcomes can skew samples. Evaluate the impact of data selection rather than merely raising or lowering thresholds when alerts pile up.

## 7. Integrating velocity into business processing paths

### 7.1. Distinguishing post-event detection from pre-action control

An analytical pipeline typically consists of:

```text
Trusted event
  -> schema validation and event deduplication
  -> group by identity, action, and window
  -> compute features, baseline, and signal
  -> generate alert or update risk profile
```

This pipeline can detect patterns after actions have already occurred. If a transaction must be held before execution, a synchronous checkpoint or proper admission protocol is needed on the business path. You cannot emit an event after payment and treat a late alert as a mechanism that blocked the payment.

A pre-action flow may look like:

1. Authenticate actor, check schema, and verify basic permissions.
2. Identify existing intent via idempotency and business identifiers.
3. Fetch relevant features, knowing freshness timestamp and confidence level.
4. Evaluate the impact of the current intent under no-double-counting rules.
5. Apply policy: proceed, require step-up verification, hold for review, or reject.
6. When proceeding, accept the command using a transaction protecting state, amount, and limits.
7. Write durable events for analysis and reconciliation.

If a request is held, blocking the execution gate and creating the review record must be consistent. An alert queue without authority to halt execution is purely observational, not a business control gate.

### 7.2. Is the current intent already counted?

A common bug is adding 1 to a feature on every retry when that intent is already in the dataset. Know whether the snapshot already includes the current intent, or maintain a per-intent ledger to update only once.

For example, the feature currently holds seven intents; a new intent brings the expected value to eight. If the client resends the same intent, it must not become nine simply from re-evaluating the rule. Conversely, a different intent with a different identifier must not be merged merely because it came from the same session.

If intents are recorded upon accepting a valid submission and then placed in pending or rejected states, clearly define whether `INTENT_CREATED` features include those states. Do not change metric meanings across services. Attempt count remains a separate feature and can increment on retries.

### 7.3. Race conditions between concurrent requests

Two requests can concurrently read a snapshot with seven intents and both conclude they are the eighth intent. If the threshold is only a soft analytical signal, know and measure this observation limitation. If the rule strictly forbids accepting more than a fixed number, it is a hard limit and requires atomic admission.

Locks, conditional updates, or per-intent reservation ledgers can be used. Reservations must have a stable identifier, expiration, state, and exactly-once confirmation or release. If multiple limit dimensions must hold simultaneously, checking separate counters independently can accept commands past limits or leave partial reservations.

In particular, a velocity counter does not by itself protect refund amounts. Business transactions must still enforce:

```text
refunded_minor >= 0
refund_reserved_minor >= 0
refunded_minor + refund_reserved_minor <= captured_minor
```

A successful analytical update does not mean the monetary transaction committed; a failed transaction does not mean an attempt never occurred. Separate those states in data and recovery workflows.

### 7.4. How to handle feature store failures

Missing data, stale data, read errors, and zero values are distinct states. Policy may require holding for review on sensitive actions or merely logging on low-impact actions. The choice must be defined by risk and operational capacity, not emerge implicitly from a swallowed exception.

Regardless of the fallback chosen, never skip mandatory checks like tenant authorization, valid state, and remaining balance. Never silently turn a hard limit into an allow when a counter store is temporarily unavailable.

## 8. Duplicate events, late events, and replay

### 8.1. Deduplication without losing real attempt signals

Event deduplication uses an event ID from a trusted source. Broker redelivery of the same event must not increment counts. Meanwhile, a genuine new request reaching the server can be a new attempt even with the same idempotency key. Separating these two layers keeps intent counts accurate while preserving visibility into spam behavior.

Deduplication receipt scope and retention must cover the replay window supported by the system. If receipts have been evicted yet a very old event is redelivered, have a policy to avoid injecting it into the current window as a fresh event.

### 8.2. Event time and processing time

`Event time` is when the activity occurred at the source; `processing time` is when the analytics system processes it. Be explicit about which is used. If a broker backs up for an hour and then flushes many events at once, counting by processing time creates an infrastructure-driven burst rather than a user burst.

Event-time computation needs rules for late data, wait bounds, and revising historical results. Very late data can aid investigation but should not automatically become a new blocking command against an already completed intent without an appropriate workflow.

Faulty source clocks or implausible timestamps must be detected. Do not let clients push timestamps into the future to keep events out of windows or pull them into the past to evade current features. Across multiple server sources, document clock-sync assumptions and how skew is handled.

### 8.3. Replaying to recompute differs from re-executing

When changing rules or recovering a feature store, events can be replayed to rebuild features and evaluate history. This mode must be isolated from producing live business effects. Never let a backfill automatically trigger verification prompts, create duplicate cases, or re-send monetary commands.

Alerts can be grouped by subject, action, window, or incident fingerprint and policy version. Grouping reduces duplicate notifications but must not lose event counts, severity, or new developments. An open alert is not a reason to stop evaluating subsequent intents.

## 9. Scoped and explainable responses

Depending on the action and signal, options include:

| Response | Purpose | Conditions to maintain |
| --- | --- | --- |
| Observe only | Gather more data and evaluate rules | Do not describe as having blocked the behavior |
| Throttle | Slow down submission or intent creation | Scoped properly; do not punish an entire group over a shared IP |
| Step-up verification | Better verify who is acting | Do not grant extra object permissions or bypass approvals |
| Hold for review | Await evaluation before protected effect | Business gate actually halts execution, with deadline and resolution path |
| Reject action | Prevent impact per clear policy | Store reason; do not write partial data |
| Post-event investigation | Inspect related sequences or completed effects | Do not pretend to reverse transactions by relabeling |

A good internal reason might state: actor created nine distinct intents across four orders in five minutes, contextual baseline is two, which rule version matched, and when data was updated. Never log just an unsourced score.

For public responses, return appropriate status and next steps without leaking threshold details or other users' data. For authorized operators, provide enough evidence to understand and review the decision.

## 10. Signal-dilution techniques to test

| Dilution technique | Why a simple rule might miss it | Protective approach |
| --- | --- | --- |
| Activity straddling bucket boundaries | Each fixed bucket stays under threshold | Sliding windows or multi-window combination with known error bounds |
| Splitting into many small requests | Each request below amount threshold | Measure counts, total value, and enforce exact cumulative limits |
| Rotating endpoints | Counters split per URL | Normalize to canonical business actions |
| Switching sessions or re-logging in | Data tied only to session | Use authenticated business identities for appropriate purposes |
| Spreading across linked actors | Each actor has low rate | Also group by evidenced and authorized linked resources |
| Repeatedly creating and cancelling | Net sum drops near zero | Measure attempts, new intents, and gross totals separately |
| Changing attributes before acting | Step-by-step counters look unremarkable | Track event sequences and object revisions |
| Sustaining shift over long period | Adaptive baseline learns it as normal | Control baseline updates and monitor long windows |
| Generating arbitrary group keys | Memory exhaustion or dilution via fake IDs | Validate attributes, bound cardinality, and verify event sources |

These measures complement each other; none guarantees catching every behavior. Do not widen blocking across an entire linked group merely to compensate for imprecise features. Responses must match confidence, impact, and system authority.

## 11. Operations, data, and quality evaluation

### 11.1. Measure feature health before trusting scores

Metrics to monitor include:

- Latency from source event to feature update.
- Rates of duplicate, late, schema-invalid, or untrusted-identity events.
- Rates of feature read errors, stale snapshots, or missing baselines.
- Number of active groups, storage size, and data evicted under retention policies.
- Drift between online features and recomputation over deduplicated reference data.
- Alert counts, held intents, wait times, and impact on legitimate users.

A burst can appear when a broker recovers from congestion; a sudden drop can result from pipeline event loss. Monitor both ingestion quality and business activity to avoid interpreting every shift as user behavior.

If approximations are used for distinct counts or windows, verify error bounds on representative data. An approximation useful for triage may not be suitable for blocking right at a threshold. Invalid values such as negatives, non-finite numbers, or unknown currencies must be handled explicitly rather than passing through rules as normal data.

### 11.2. Evaluating the right detection objective

"Different from baseline" and "verified business abuse" are two distinct labels. A detector may accurately spot rare behavior yet create wasteful work if those behaviors are all legitimate. Clarify whether you are optimizing for detecting anomalous patterns, reducing abuse impact, or assisting reviewers.

On an evaluation set with sufficiently reliable independent labels for the target objective, you can use:

```text
precision = TP / (TP + FP)
recall    = TP / (TP + FN)
```

Where TP is target cases detected; FP is non-target cases detected; FN is target cases missed. When the denominator is 0, the metric is undefined by this formula; never arbitrarily set it to 100%.

Label sets and sampling matter greatly. If you only investigate alerted cases, you lack grounds to estimate misses across overall traffic. A reviewer's `REJECT` outcome is also not automatically an independent fraud label. Account for verification source, unresolved cases, and label maturity lag.

Beyond precision and recall, measure real operational impact: hold time for legitimate transactions, users prompted for step-up, review cost, and business effects prevented in time. A highly accurate alert arriving after the effect does not carry the same value as a pre-action control.

### 11.3. Controlled rule and baseline changes

Rules, windows, data sources, and baselines should be versioned to explain decisions. Before enabling user-impacting responses, run in observation mode, replay on appropriate data, and inspect affected cohorts. Observation mode must produce no hidden blocking effects.

When alerts spike, do not blindly raise thresholds just to cut volume. First inspect schema changes, infrastructure-driven retries, business campaigns, new actor cohorts, and potential real abuse. Policy changes must follow appropriate authorization and workflow—never let evaluated subjects alter their own baselines.

Audit logs for a decision should store actor and relevant scope, action, intent ID and revision, evaluation timestamp, key features, baseline source, data freshness timestamp, rule version, response, and command or case links. Do not copy secrets or unnecessary customer data into logs.

## 12. Testing logic attacks and data faults

Tests must validate both feature values and business behavior. A rule returning the right label while the command still executes instead of waiting for review is a control bug.

| Scenario | How to test | Result to guarantee |
| --- | --- | --- |
| Left window boundary | Place event at exact `t-W` | Excluded under `(t-W, t]` convention |
| Right window boundary | Place event at exact `t` | Counted exactly once |
| Broker redelivery | Replay same event ID | Does not increment corresponding features |
| Real HTTP retry | Resend same intent multiple times | Attempts measured per definition; intents and effects not doubled |
| Current intent already present | Re-evaluate after intent entered feature | Does not add 1 on every evaluation |
| Two distinct intents | Send two similar yet valid distinct intents | Not merged merely for sharing session or time |
| Edited intent | Change amount from 100,000 to 150,000 | Current total does not accidentally become 250,000; edit count tracked separately |
| Multiple currencies | Mix VND and USD events | Not summed directly into a meaningless monetary total |
| Cancel after create | Create and cancel multiple intents | Creation rate and attempt history not erased |
| Switch endpoints | Rotate web, mobile, and internal tools | Converges into appropriate canonical action |
| Switch sessions | Re-login mid-sequence | History not reset if policy groups by actor |
| Shared IP | Multiple legitimate users on same IP | Not collapsed by default into one fraudulent identity |
| Distributed actors | Multiple actors affecting authorized linked resource | Group feature reflects relationship without leaking out-of-scope data |
| Different tenants | Query or view tenant B features using tenant A rights | No data leakage or wrong-scope application |
| Near bucket boundary | Cluster events before and after boundary | Verifies bucket limits and detection via supplementary windows |
| Late events | Flush old backlog at same processing time | Not mistaken for current burst when rule uses event time |
| Forged timestamp | Client sends past or future time | Cannot manipulate trusted timestamps used for computation |
| Missing baseline | New actor without history | Returns clear insufficient-data or fallback state, not fake baseline of 0 |
| Faulty feature data | Timeout, stale, negative, or non-finite | Responds per policy; does not silently allow via defaults |
| Two concurrent requests | Both read value just below threshold | Hard limits still atomically admitted; soft signal limits understood |
| Low feature, invalid invariant | Submit refund exceeding remaining balance | Business service still rejects |
| Review gate | Rule requires hold, yet execution API called directly | Held action does not execute |
| Historical replay | Run backfill after rule change | Does not create monetary effects or duplicate cases outside policy |
| Open alert | Emit further more serious activity | Still updates severity and evaluates new intents |
| Many fake groups | Send client attributes creating high cardinality | Arbitrary keys cannot exhaust resources unchecked |

Use controllable clocks to test time boundaries without waiting in real time. For concurrency, create overlap using barriers or test synchronization primitives. Two sequential requests cannot verify atomic admission.

After tests, reconcile attempts, intents, commands, confirmed effects, reservations, audits, and outbox entries if present. These counts do not necessarily equal one another; what matters is that each matches its definition and no effects violate invariants.

## 13. Applied exercise

Design refund request velocity detection for a multi-tenant platform. There are self-service customers, support agents, and a batch-processing tool. Requests may retry; events may arrive late or be delivered multiple times.

Produce the following deliverables:

1. Event definitions and counting units for attempts, new intents, intent edits, and confirmed effects.
2. A feature set including at least intent count, distinct orders, total amount in the same currency, and failure rate, with clear windows and scopes.
3. Baselines for appropriate actor groups; handling for cold start and stale data.
4. An explainable heuristic distinguishing `NO_RULE_MATCH`, `REVIEW_CANDIDATE`, and `INSUFFICIENT_DATA` or equivalent statuses.
5. Handling for idempotency and current intents to avoid double-counting upon re-evaluation.
6. The boundary between analytical signals and atomic admission for hard limits.
7. Responses when review is needed, when the feature store fails, and when findings arrive post-effect.
8. Audits, data quality metrics, and at least eight tests covering time, concurrency, retries, and distributed identities.

Apply the lesson's illustrative rule to the following three cases:

| Case | N in 5 minutes | Distinct orders | Baseline B | Illustrative rule result alone |
| --- | --- | --- | --- | --- |
| Actor A | 9 | 4 | 2 | REVIEW_CANDIDATE since absolute count, ratio, and spread all match |
| Actor B | 30 | 8 | 20 | NO_RULE_MATCH since ratio 1.5 does not meet burst condition |
| Actor C | 1 | 1 | None yet | INSUFFICIENT_DATA if no eligible fallback exists |

These results do not replace the final business decision. Actor B could still violate limits or permissions; Actor A could still be a legitimate user. A sound design both detects the target patterns accurately and preserves object, state, amount, and effect invariants when data arrives late or concurrent requests execute.
