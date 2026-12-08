# Anomaly rule tuning: Tuning business anomaly detection rules

## 1. Objectives and scope

Within the **Anomaly Detection** chapter, anomaly rule tuning is the process of adjusting conditions, thresholds, observation windows, and signal handling to detect business logic abuse at an acceptable operational cost.

A request may be well-formed, carry a valid authentication token, and hit the right API yet still belong to an abusive sequence: repeatedly requesting refunds, brute-forcing promotion codes, splitting transactions to evade approval, or acting across many objects using overly broad permissions. Anomaly detection rules help uncover these sequences.

In business logic security, the goal is protecting business rules and reducing loss. A system generating more alerts does not necessarily protect the business better.

After this lesson, you will be able to:

- Distinguish mandatory business conditions from tunable suspicion thresholds.
- Define the exact events, unit of observation, time window, and denominator for a rule.
- Evaluate configurations using labeled data, chronological backtesting, and alert-handling capacity.
- Roll out changes via shadow mode, canary, monitoring, and rollback.
- Design test scenarios for retries, concurrency, late-arriving data, and threshold evasion.

The numbers in this lesson are **hypothetical for learning**, not universal thresholds for every system.

## 2. Critical boundary: invariants vs. anomaly rules

A **business invariant** is a condition that must always hold whenever the system accepts an operation. An **anomaly rule** is a signal indicating behavior worth further review.

| Scenario | Mandatory control | Role of anomaly detection |
|---|---|---|
| Refunding past the refundable amount | Balance check and atomic update | Detect sequences of attempts requesting over the limit |
| Bypassing approval steps | State machine and transition authorization | Detect repeated failed transition attempts |
| Price tampering from browser | Server determines prices and promotion eligibility | Spot unusual price or promo-code probing sequences |
| Accessing someone else's order | Server-side object-level authorization | Detect enumeration of many order IDs |
| Resubmitting the same payment request | Idempotency and transactions | Track unusual retries without doubling financial impact |

For example, the condition:

> A new refund amount must not exceed captured amount minus already refunded amounts and amounts currently reserved for other refund requests.

must be checked where the transaction is decided, using appropriate concurrency controls. Never replace this condition with "only alert when an account refunds many times."

Conversely, "an account requests refunds on at least five distinct orders within 24 hours" is merely a suspicion signal. A batch of defective deliveries could cause many legitimate customers to meet this condition at once.

**Tuning may adjust suspicion levels and response handling; it must never weaken object-level authorization, monetary limits, approval ordering, transactions, or idempotency.**

## 3. A rule consists of more than a single number

A useful rule must fully answer the following questions:

| Component | Question to answer |
|---|---|
| Objective | Which abuse pattern is targeted, and at which step does loss occur? |
| Events | Counting HTTP requests, business operations, or persisted state changes? |
| Aggregation entity | By account, organization, order, approver, or linked group? |
| Feature | Counting distinct orders, total amount, ratio, or state transition count? |
| Window | 10 minutes, 24 hours, or full object lifecycle? Measured by which timestamp? |
| Data sufficiency | Minimum samples required, and is data source fresh enough? |
| Segmentation | Should customers, products, or workflows with different behavior be separated? |
| Response | Log, open case, step-up verify, or route to review? |
| Operations | Who handles it, within what SLA, and how are changes rolled back? |
| Traceability | Which rule and config version produced the decision? |

A rule written merely as `"refund_rate > 0.8"` is not ready for deployment. It does not state whether `refund_rate` is an order ratio or amount ratio, whether rejected requests count, whether retries recount, or how a zero denominator is handled.

### 3.1. Expressing the objective as a testable hypothesis

Example:

> An account requesting refunds for most of the value across multiple distinct orders within a short time may be abusing refund policy. Qualifying cases should enter a review workflow before funds are disbursed, while business state still permits.

This hypothesis defines:

- A behavior: requesting refunds for most of the value of multiple orders.
- A subject: the requesting account.
- A time interval: a defined short window.
- An actionable response: review prior to payout.
- A boundary condition: the decision must arrive before the irreversible step.

An asynchronous detector receiving events after funds have moved can only aid investigation or gate subsequent operations. Never describe it as the primary control preventing already-completed transactions.

## 4. Running example: refund requests across multiple orders

Suppose the system already enforces baseline controls:

1. The server authenticates the caller and checks object-level authorization on the order.
2. The state machine allows refund requests only from valid states.
3. The server computes the maximum refundable amount from trusted data.
4. Transactions protect reserving the amount and creating the request.
5. Retrying the same business operation returns the saved result via idempotency.

Then, the detector observes validly admitted refund requests to look for suspicious behavioral patterns.

### 4.1. Exact feature definitions

At evaluation time `t`, consider refund requests whose admission timestamp falls within:

```text
t - 24 hours < admitted_at <= t
```

Conventions in the example:

- Each request is identified by a server-managed business operation ID; event replays do not create additional requests.
- Include only active or completed requests; cancelled or rejected requests do not enter this set.
- State, amount, and payment info are read from the same consistent snapshot point.
- Each valid partial refund is a distinct operation. Retries of that same partial refund remain the same operation.
- Aggregate only amounts in the same currency. This example uses VND only.

Let:

```text
S = set of distinct order IDs with refund requests in the observation set

distinct_orders_24h = |S|

requested_amount_24h
  = sum of amounts of refund requests in the observation set,
    after operation deduplication

captured_amount_for_S
  = sum of captured amounts of orders in S,
    counting each order only once

requested_share
  = requested_amount_24h / captured_amount_for_S
```

The denominator must sum over **the exact set of orders S**. Do not re-add an order's entire captured amount each time it gets another partial refund.

`requested_share` expresses the share of value requested for refund across the observed order set. It is **not** the proportion of all the account's purchased orders refunded, nor is it the probability the account is fraudulent.

An illustrative rule:

```text
distinct_orders_24h >= 5
AND captured_amount_for_S >= 2,000,000 VND
AND requested_share >= 0.80
=> create or update review case
```

The order count condition dampens impact from a single isolated incident. The monetary exposure condition reduces low-economic-value alerts. The ratio condition captures the proportion of value being requested back.

These conditions do not prove fraud. A customer receiving five simultaneously defective items could meet all three.

### 4.2. When must the system refuse to output "normal"?

Never silently substitute zero for missing data so that a rule evaluates to no match.

| Data issue | Required handling |
|---|---|
| Missing captured amount for an order | Flag missing data and follow fallback policy |
| Zero denominator | Do not divide; investigate data or business flow |
| Mixed VND and USD | Separate currencies or apply defined conversion policy |
| Total amount snapshot from inconsistent state points | Rebuild snapshot before concluding |
| Stream lagging beyond SLO | Flag quality; do not treat "not yet seen" as "none" |
| Requested total exceeds captured in this model | Check features, data, or invariant violation; do not raise thresholds to hide bugs |

"Rule did not match" and "insufficient data to evaluate" must be represented as separate outcomes.

## 5. Event quality determines tuning quality

Clean thresholds cannot compensate for bad data.

### 5.1. Recommended fields

| Field | Meaning |
|---|---|
| `event_id` | Identifies an event to deduplicate redeliveries |
| `operation_id` | Identifies a business operation across retries |
| `account_id`, `tenant_id` | Identifies exact principal and organizational boundary |
| `order_id` | Groups orders and prevents denominator inflation |
| `occurred_at`, `ingested_at` | Distinguishes business timestamp from system receipt time |
| `amount`, `currency` | Server-determined value with explicit currency |
| `state`, `entity_version` | Supports state reconstruction and ignoring stale updates |
| `schema_version` | Interprets event structure across changes |
| `correlation_id` | Links processing and investigation under appropriate access control |

`event_id` and `operation_id` solve two distinct problems. One operation can emit multiple state events; one event can be delivered multiple times.

Relying solely on caller-supplied idempotency keys is insufficient. The system must bind keys to principal, operation type, and request content per API contract; reusing a key with different content must be handled explicitly. When business-level deduplication is needed, enforce corresponding server-side identifiers or constraints.

### 5.2. Sources of truth and trustworthiness

Never take prices, order ownership, or approval roles from browser payloads as truth. These fields must be determined or verified from authoritative systems.

When emitting events from database transactions, a transactional outbox links business changes to recording events to publish. Consumers still need to handle redeliveries and out-of-order updates.

Traceability designs should provide enough detail to explain decisions while minimizing sensitive data. Never put tokens, card numbers, or full customer payloads into alerts. Case access permissions and retention must fit the processing purpose.

### 5.3. Event time, windows, and late-arriving events

If a request happens at 10:00 yet reaches the detector at 10:07, using `ingested_at` instead of `occurred_at` can alter window membership and outcomes.

Specify:

- Whether windows use event time or processing time.
- Allowable lag before closing window results.
- Whether late events update cases, emit supplements, or serve reconciliation only.
- How decision version history is kept upon recomputation.

Watermarks only express configured stream progress assumptions; they do not guarantee all real-world events have arrived.

For synchronous blocking actions, you cannot wait indefinitely for complete data. Mandatory controls must therefore rely on authoritative transaction state; detectors add signals within the system's latency budget.

## 6. Choosing the right aggregation unit and baseline

### 6.1. A single system-wide threshold is usually too coarse

Groups have different legitimate behaviors:

- Individual shoppers vs. bulk corporate buyers.
- New customers vs. customers with stable history.
- Categories with low return rates vs. categories with frequent exchanges.
- Regular days vs. product recall periods.
- Self-service users vs. authorized staff processing bulk queues.

Segmentation, or cohorts, compares similar behaviors. However, only split cohorts when there is a clear business reason, sufficient data, and maintainability.

An overly small cohort yields unstable baselines. When data is sparse, fall back to a vetted baseline and flag confidence; never default to treating new accounts as safe.

### 6.2. Never let subjects pick privileged cohorts

If "enterprise accounts" receive higher thresholds, that attribute must come from controlled data. Never use a self-reported field in the request to choose thresholds.

Likewise, an account hijacker taking over a long-standing account does not become safe merely due to account age. Signals on permission changes, payout methods, or credential updates may need to be combined in other rules.

### 6.3. Baselines require provenance and versioning

When using percentiles like P95 or P99:

1. Select a clear reference population and time horizon.
2. Exclude or tag incidents, campaigns, and known abuse data.
3. Inspect distributions by cohort and seasonality.
4. Cap automatic threshold increases.
5. Monitor threshold shifts and require review when crossing bounds.

A high percentile does not mean "high fraud probability." In data with many tied values, it also does not guarantee a fixed alert rate.

Continuously learning from all new data without controls lets a prolonged abuse wave push the baseline upward and dull rule sensitivity.

## 7. Evaluating with labels and business costs

### 7.1. Choose the evaluation unit before computing metrics

Suppose the evaluation unit is an **account case needing investigation**. Ten alerts on the same case must not count as ten independent detections.

Conversely, if evaluating per transaction, explain why the same account can appear in multiple units and how loss is computed to avoid double counting.

Definitions:

- **True positive (TP):** rule flags a unit verified as abusive.
- **False positive (FP):** rule flags a unit verified as legitimate.
- **False negative (FN):** abusive unit missed by the rule.
- **True negative (TN):** legitimate unit not flagged by the rule.

```text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
FPR       = FP / (FP + TN)
```

FPR does not equal `1 - Precision`: the two metrics have different denominators.

### 7.2. Example comparing two configurations

Suppose an evaluation set has 10,000 reliably labeled cases, consisting of 100 abusive cases and 9,900 legitimate cases. Labels come from evidence independent of whether the rule fired.

| Metric | Config A: more sensitive | Config B: stricter |
|---|---:|---:|
| TP | 80 | 60 |
| FP | 320 | 60 |
| FN | 20 | 40 |
| TN | 9,580 | 9,840 |
| Total alerted cases | 400 | 120 |
| Precision | 20% | 50% |
| Recall | 80% | 60% |
| FPR | approx. 3.23% | approx. 0.61% |

B achieves higher precision yet misses 20 more abusive cases. You cannot decide from a single metric alone.

Assume:

- Each case takes 5 minutes to review.
- Each missed abusive case causes an average loss of 500,000 VND.
- Staffing cost translates to 2,000 VND/minute.

Simple estimate on the same evaluation set:

```text
A:
  Review cost = 400 × 5 × 2,000 = 4,000,000 VND
  Missed loss = 20 × 500,000    = 10,000,000 VND
  Total       = 14,000,000 VND

B:
  Review cost = 120 × 5 × 2,000 = 1,200,000 VND
  Missed loss = 40 × 500,000    = 20,000,000 VND
  Total       = 21,200,000 VND
```

Under these assumptions, A has lower total cost despite lower precision. Yet A also demands 2,000 review minutes versus B's 600 minutes. If the review queue lacks capacity, A's loss-prevention effectiveness drops because cases get handled too late.

The model above omits losses on detected cases that still weren't stopped in time, wait times for legitimate customers, complaints, reputational damage, or per-case value variance. In production, fold relevant factors into the selection objective.

### 7.3. Beware of label bias

If you only investigate alerted cases, you do not know the full FN count. You cannot treat detected fraud cases as all actual fraud when computing recall.

Ways to improve:

- Sample non-alerted traffic for inspection on a controlled schedule.
- Incorporate post-audit outcomes, customer disputes, and verified reconciliations.
- Wait long enough for labels to mature per business type.
- Keep "unverified" separate from "legitimate."
- Record sampling probabilities when estimating population-wide metrics.

"Agent closed the alert" also does not automatically mean a legitimate label. Require documented reasoning and evidence.

## 8. A repeatable tuning process

### Step 1: Lock down the objective and operational limits

Example:

> Reduce loss from refund abuse, bounded by at most 150 new cases per day and review wait times within the agreed SLO.

Setting only "increase precision" may push operators to raise thresholds until almost nothing is detected. Setting only "increase recall" can overwhelm the review queue.

### Step 2: Save the current configuration as a comparison benchmark

Record:

- Rule version, feature definition, and cohort definition.
- Evaluation time range.
- Data health and label version.
- Detection metrics, case volume, handling time, and customer impact.

If the feature changed semantics, do not treat results as a simple threshold tweak.

### Step 3: Create a small set of justified candidate configs

Example:

| Candidate | Min distinct orders | Min captured amount | Min ratio | Hypothesis |
|---|---:|---:|---:|---|
| C0 | 5 | 2,000,000 VND | 0.80 | Reference config |
| C1 | 7 | 2,000,000 VND | 0.80 | Reduce alerts from a few small orders |
| C2 | 5 | 2,000,000 VND | 0.90 | Focus on near-full-refund cases |
| C3 | 5 | 5,000,000 VND | 0.80 | Prioritize higher economic value cases |

You can explore many dimensions offline, yet when deploying to production keep changes narrow enough to explain cause and effect.

### Step 4: Chronological backtest

Split data chronologically into baseline-building, config-selection, and held-out evaluation periods.

Never randomly shuffle row by row when data contains account sequences, events from the same case, or multiple rows of the same transaction. Random splits leak information and yield overly optimistic results.

Replays must simulate what the detector actually knew at each point in time:

- State and data available at that moment.
- Event lag, redeliveries, and out-of-order arrival.
- Sufficient warm-up history before the evaluation start.
- Rule version, allowlists, and cohorts active then.
- Alert grouping policies and repeat-notification suppression windows.

Post-hoc labels may score outcomes, but future labels or future state updates must never build past features.

### Step 5: Inspect concrete error cases

For FPs, distinguish:

- Legitimate behavioral differences of a cohort.
- Business incidents such as a batch of defective goods.
- Retries or double-counted events.
- Missing denominators or mis-grouped orders.
- Rule flagged the right signal yet response was overly aggressive.

For FNs, examine:

- Behavior sitting just below current thresholds.
- Splitting actions across multiple windows.
- Spreading across multiple accounts or objects.
- Exploiting an unprotected approval step.
- Detector receiving data too late to prevent loss.

Invariant, authorization, or transaction bugs must be fixed in those respective controls. Never try to patch them by tuning the detector.

### Step 6: Validate on data not used to pick thresholds

Evaluate the chosen config on the held-out period. If you iterate further based on that held-out data, you need a fresh independent holdout or controlled rollout evaluation.

Report metrics by cohort and loss-value tier. Strong overall metrics can hide high miss rates on large transactions.

## 9. Adjusting responses and managing noise

### 9.1. Tiered actions

| Action tier | Example use |
|---|---|
| Log | New rule needing signal quality observation |
| Create or enrich case | Need a human to investigate action sequence |
| Step-up verification | Need extra proof of authorization or intent |
| Route to review | Financial impact still awaiting decision |
| Policy-based reject | Established rejection conditions and authority exist |

Routing to review must be a valid, authorized, and audited business state transition. An alert must never arbitrarily overwrite transaction state.

If the detector and refund system run separately, a review command may arrive twice or arrive after state has already moved. The receiver must enforce idempotency and verify current state before transitioning.

### 9.2. Grouping alerts and suppressing duplicate notifications

An account with an open case does not necessarily need a brand-new case for every new event. You can group by:

```text
tenant_id + account_id + rule_family + review_episode
```

`review_episode` must have explicit open, close, and reopen rules. Within the same investigation episode, continue saving and updating new evidence.

Distinguish:

- **Processing deduplication:** the same event or operation never increments features twice.
- **Case grouping:** related signals roll up into one case.
- **Cooldown:** reducing notification frequency.
- **Halting evaluation:** stopping detection of new signals; usually an unintended consequence.

Cooldowns must not mask a sudden value spike, a new high-risk object, or a mandatory control violation.

### 9.3. Hysteresis

If a case opens when a score crosses a threshold and closes immediately upon a tiny dip, state can oscillate rapidly.

For example, on a defined metric:

- Open a case when the metric reaches 0.80.
- Consider the signal subsided only when it drops below 0.60 with no severe new evidence over a defined period.

That is hysteresis: distinct entry and exit conditions. Actually closing a case or clearing review still follows business workflow; a dropping metric alone does not mean the case is resolved.

### 9.4. Controlled exceptions

A sound exception requires an owner, reason, scope, expiration, and change history.

For instance, a product recall may require a dedicated handling flow for affected orders. Do not place all involved accounts on a permanent exemption list.

Exceptions may only affect the specified rule or handling path. They never grant access to another user's orders and never permit refunding past captured funds.

## 10. Illustrating the evaluator in Java

The following example focuses on evaluating a prepared snapshot. It does not build a stream processor, update transactions, or move money.

`windowReady` indicates the snapshot meets the agreed freshness and data-progress contract. It is not an absolute guarantee that no late event will ever arrive.

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class RefundAnomalyRule {
    public enum Outcome {
        NO_MATCH,
        REVIEW,
        DATA_ISSUE
    }

    public record Config(
            String version,
            int minDistinctOrders,
            BigDecimal minCapturedVnd,
            BigDecimal minRequestedShare) {

        public Config {
            Objects.requireNonNull(version);
            Objects.requireNonNull(minCapturedVnd);
            Objects.requireNonNull(minRequestedShare);

            if (version.isBlank()
                    || minDistinctOrders < 1
                    || minCapturedVnd.signum() <= 0
                    || minRequestedShare.signum() <= 0
                    || minRequestedShare.compareTo(BigDecimal.ONE) > 0) {
                throw new IllegalArgumentException("Invalid rule config");
            }
        }
    }

    public record WindowFacts(
            boolean windowReady,
            String currency,
            int distinctOrders,
            BigDecimal capturedForObservedOrders,
            BigDecimal requestedAmount) {
    }

    public record Decision(
            Outcome outcome,
            String ruleVersion,
            String reason) {
    }

    public static Decision evaluate(Config config, WindowFacts facts) {
        Objects.requireNonNull(config);

        if (facts == null
                || !facts.windowReady()
                || !"VND".equals(facts.currency())
                || facts.distinctOrders() < 0
                || facts.capturedForObservedOrders() == null
                || facts.requestedAmount() == null) {
            return new Decision(
                    Outcome.DATA_ISSUE,
                    config.version(),
                    "INCOMPLETE_OR_UNSUPPORTED_SNAPSHOT");
        }

        BigDecimal captured = facts.capturedForObservedOrders();
        BigDecimal requested = facts.requestedAmount();

        if (captured.signum() <= 0
                || requested.signum() < 0
                || requested.compareTo(captured) > 0) {
            return new Decision(
                    Outcome.DATA_ISSUE,
                    config.version(),
                    "INCONSISTENT_AMOUNT_SNAPSHOT");
        }

        if (facts.distinctOrders() < config.minDistinctOrders()
                || captured.compareTo(config.minCapturedVnd()) < 0) {
            return new Decision(
                    Outcome.NO_MATCH,
                    config.version(),
                    "BELOW_MINIMUM_EXPOSURE");
        }

        // requested / captured >= threshold
        // Compare via multiplication to avoid rounding the ratio.
        BigDecimal requiredAmount =
                captured.multiply(config.minRequestedShare());

        boolean matched = requested.compareTo(requiredAmount) >= 0;

        return new Decision(
                matched ? Outcome.REVIEW : Outcome.NO_MATCH,
                config.version(),
                matched ? "HIGH_REFUND_CONCENTRATION" : "BELOW_SHARE_THRESHOLD");
    }
}
```

Illustrative configuration:

```java
var config = new RefundAnomalyRule.Config(
        "refund-concentration-v3",
        5,
        new BigDecimal("2000000"),
        new BigDecimal("0.80"));

var facts = new RefundAnomalyRule.WindowFacts(
        true,
        "VND",
        5,
        new BigDecimal("3000000"),
        new BigDecimal("2700000"));

var decision = RefundAnomalyRule.evaluate(config, facts);
// outcome = REVIEW; requested_share = 0.90
```

Points to maintain during integration:

- `NO_MATCH` only means this rule did not match; it is not an authorization to refund.
- `REVIEW` is a request to follow the review policy, not a fraud conclusion.
- `DATA_ISSUE` must route to a dedicated fallback policy with measurement.
- Empty snapshots must be represented explicitly in the feature-building layer. In the example, a snapshot without positive captured amount returns `DATA_ISSUE` without dividing.
- `BigDecimal` receives values from strings or exact monetary types; avoid constructing monetary values via `double`.
- The function assumes state filtering, window selection, order-set grouping, and deduplication have already been performed accurately.
- Snapshot consistency checks do not replace invariants inside the refund transaction.

The example uses Java 17 record syntax. A production implementation must bound input size and complexity before running aggregations.

## 11. Configuration rollout and rollback

### 11.1. Configurations must be versioned

A deployment configuration may look like:

```yaml
rule_id: refund-concentration
version: 3
feature_definition_version: 2
cohort_policy_version: 1
window: PT24H
currency: VND
min_distinct_orders: 5
min_captured_amount: "2000000"
min_requested_share: "0.80"
action_policy: manual-review-v2
owner: refund-risk-team
```

This is a detector configuration example, not lesson metadata.

Every decision should trace back to the rule, feature, and action policy used. Before activation, validate value domains, required fields, and compatibility across versions.

If a feature definition changed, rolling back thresholds alone may not restore old behavior. Rollback plans must cover schemas, window state, and ability to read the previous feature version.

### 11.2. Shadow mode

Run the candidate on live data while only logging comparison results. Active controls continue enforcing as before.

Observe:

- New case count after grouping.
- Cases caught only by the old rule or only by the candidate.
- Breakdown by cohort and monetary tier.
- Rate of missing or late snapshots.
- Estimated review workload and customer impact.

Shadow mode cannot produce counterfactual labels: if the candidate acted differently, subsequent customer behavior might also differ. Combine evidence inspection with controlled rollout.

### 11.3. Canary

Select a small slice using stable criteria—such as hashing `tenant_id + account_id`—so an entity does not flip configurations across retries.

Choose a canary unit matching the blast radius. If accounts within an organization interact closely, splitting individual accounts can cause noise; consider assigning by organization.

Enable new actions only within the defined canary scope. Mandatory controls remain active everywhere.

Stop or rollback conditions may include:

- Case volume exceeding handling capacity.
- Legitimate customer wait times or complaints exceeding limits.
- Misses or losses exceeding acceptable bounds.
- Detector latency, error rate, or feature quality breaching SLOs.

### 11.4. Rollback does not automatically reverse business state

Switching back to an old config affects only subsequent evaluations by design. It does not automatically release held funds, close open cases, or reverse executed transactions.

Affected cases and states require their own handling process, with proper authorization and audit. Never bulk-release all transactions under review merely because a configuration rolled back.

## 12. Essential test scenarios

Tests must verify both rule outputs and surrounding business behavior.

| Scenario | Expected outcome |
|---|---|
| 4 orders, sufficient amount, ratio 0.90 | No match due to insufficient distinct orders |
| 5 orders, sufficient amount, ratio exactly 0.80 | Matches because condition uses greater-than-or-equal |
| 5 orders, sufficient amount, ratio 0.7999 | No match; not rounded up to 0.80 |
| Enough orders and ratio, below minimum captured amount | Does not match illustrative rule |
| Redelivery of same `event_id` | Features and cases are not duplicated |
| Retrying same operation over multiple HTTP calls | Does not create extra refunds or increment order count |
| Two valid partial refunds on the same order | Sums requested amounts properly, counts order only once |
| Two concurrent requests drawing on same refund balance | Transaction protects invariant independently of detector |
| Cancellation arriving after request creation event | Reconstructs state accurately using version and timestamp |
| Out-of-order events | Old state never overwrites newer state |
| Event on the 24-hour boundary | Strictly obeys window boundary convention |
| Missing captured amount or overly late stream | Routes to data-quality branch |
| Mixing data from different currencies | Prevented or separated before computation |
| Legitimate customer during product recall | Evaluated under evidenced policy |
| Splitting requests near thresholds or across accounts | Assesses detection gaps and supplementary rules |
| Detector unavailable | Never skips authorization, state machine, or monetary limits |
| Review command arrives after transaction completed | Does not perform illegal state transition; logged for handling |
| Version swap between retries | No duplicate financial effect; decision history preserved |

Do not force every abuse pattern into a single rule. For example, multi-account abuse may require evidenced linkage signals and proper data access authorization. A shared IP address alone is insufficient to conclude accounts belong to one person.

Beyond unit cases, replay an entire end-to-end sequence: create order, pay, request refund, retry, review, cancel or disburse, redeliver events, and re-evaluate.

## 13. Post-deployment monitoring

### 13.1. Metrics to monitor

| Group | Suggested metrics |
|---|---|
| Detection | TP, FP, FN where labeled; precision and recall with evaluation scope |
| Economic impact | Confirmed abuse value, losses, value actually prevented |
| Operations | New cases, backlog, queue wait time, and handling time |
| Customer | Share of valid requests held for review, delay duration, complaints |
| Data | Lag, duplicate events, missing fields, inconsistent snapshots |
| System | Evaluation latency, errors, config freshness, window storage cost |
| Stability | Feature distributions, match rate by cohort, exception usage |

For alert rates, always state the denominator: HTTP requests, business operations, active accounts, or grouped cases. Two dashboards using different denominators can point to opposite conclusions.

A drop in alert rate might mean less abuse, or it might mean dropped events, cold windows, or unloaded config. Cross-check multiple signals.

### 13.2. Runbook when alerts spike suddenly

A practical triage sequence:

1. Check event streams, deduplication, currencies, and data freshness.
2. Check recent config, feature, or business workflow changes.
3. Inspect representative cases and cohort breakdown.
4. Determine whether it is real abuse, a business incident, or a detector bug.
5. Apply a scoped, time-bounded adjustment if needed.
6. Reconcile affected decisions and add tests for the root cause found.

If the detector fails, fallback policy must balance loss against availability. A high-value payout flow might hold for review; an observation-only signal might temporarily pause alerting. Define this fallback upfront without compromising mandatory invariants.

## 14. Common tuning mistakes

| Mistake | Why it is dangerous | How to fix |
|---|---|---|
| Raising thresholds solely to cut alert counts | Can hide real abuse | Read FP/FN samples and evaluate loss |
| Counting each HTTP retry as a business event | Causes FPs during network or client glitches | Group by appropriate operation identifier |
| Applying one threshold to all cohorts | Mistakes one group's normal behavior for an anomaly | Split cohorts with clear justification and sufficient data |
| Labeling unverified cases as legitimate | Makes precision and recall unreliable | Keep an unverified status |
| Optimizing accuracy on rare-fraud data | Ignoring all fraud still yields high accuracy | Use detection metrics and cost modeling |
| Using future state in backtests | Overstates performance relative to live ops | Build features using only information available then |
| Permanent allowlists | Creates blind spots for hijacked accounts or abused permissions | Limit scope, expiration, and review periodically |
| Changing rules without versioning | Cannot explain past decisions | Version configs, features, and action policies |
| Treating fewer alerts as automatic success | May be caused by detector data loss | Monitor data quality and business outcomes |
| Using detectors instead of authorization or balance checks | Detection windows can miss immediate violations | Keep mandatory controls at the execution point |

## 15. Applied exercise

You own a refund workflow with three customer segments: individuals, high-volume enterprise buyers, and customers affected by a product recall.

Design a tuning proposal by answering:

1. Which event set computes the rule? How are retries and partial refunds distinguished?
2. What are the aggregation unit and denominator? Which cohorts should be split, using attributes managed by whom?
3. How much minimum data is needed before evaluating? Where does the flow go when data is missing?
4. How do three candidate configurations differ, and what hypothesis does each change test?
5. How can labels be collected for non-alerted traffic?
6. How would you choose a configuration based on precision, recall, loss, and review capacity?
7. Which metrics will shadow and canary monitor? What are the rollback triggers?
8. If refunds exceeding balance are found due to two concurrent requests, where must the fix go?

A solid proposal explains why each threshold exists, which data drives decisions, and who handles downstream impacts. If feature correctness has not yet been proven, the next step is fixing data or business definitions before retuning thresholds.
