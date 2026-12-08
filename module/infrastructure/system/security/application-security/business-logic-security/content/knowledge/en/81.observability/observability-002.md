# Rule decision metric: measuring business rule decisions

## 1. What questions does this metric answer?

In the **Observability** chapter, a *rule decision metric* is an aggregate measurement of whether a business rule was evaluated and which decision it produced. It helps detect shifts in how the system permits or blocks activities such as refunding over limits, bypassing approvals, using invalid prices, or operating on objects outside the caller's authorization.

For example, a refund API returns HTTP 409 for multiple reasons: the order is ineligible, the data version changed, or an idempotency key was reused with a different payload. Looking only at the HTTP status does not reveal which rule blocked the request. Per-rule metrics can show that denials for `refund_approval_required` are spiking while `refund_object_access` remains steady.

A useful metric set should answer:

- Which rules are being evaluated, and in which operations and execution paths?
- How many times are rules allowing, denying, and unable to reach a reliable decision?
- Which denial reasons are rising or falling anomalously?
- Is evaluation slowing down because of a dependency?
- Is there a notable gap between allow decisions and business execution outcomes?

Metrics are aggregate operational signals. They do not by themselves prove a user committed fraud, an operation committed, or an invariant held. Define exactly what events are counted before using numbers for alerting.

## 2. Defining the measurement contract

### 2.1. One count unit is one completed evaluation

An easy-to-understand contract is:

> Each time a rule's evaluator finishes with a classified outcome or exception, instrumentation attempts to record one decision for that evaluation.

This unit is an **evaluation attempt**, not a unique user, unique request, or unique business transaction.

For example:

```text
Request A
  → evaluate object authorization
  → evaluate approval state
  → evaluate remaining refundable amount

Request A is retried
  → may re-evaluate one or more rules
```

One request can produce multiple count samples across multiple rules. A retry that actually re-evaluates rules produces additional evaluation attempts, even if idempotency later prevents creating a second refund transaction.

If a short-circuit flow stops at the first denied rule, subsequent rules that did not run have no decision. Do not record `ALLOW` for a rule merely because its evaluator was never called.

The code-level goal is to record once per completed evaluation. A process can crash before recording or before the next scrape, so in-memory counters cannot guarantee capturing every event. When complete evidence or exact reconciliation is needed, use transaction data and an appropriate audit mechanism.

### 2.2. Separating ALLOW, DENY, and ERROR

| Decision | Meaning | Example |
|---|---|---|
| `allow` | Facts at the checkpoint satisfy the rule | Requested amount is within the remaining refundable balance |
| `deny` | Determined that a business condition is not met | Order has not been approved for refund |
| `error` | Unable to evaluate reliably | State store failure, timeout, or evaluator threw an error |

`error` is not synonymous with `deny`, even though both may halt the protected operation. Folding timeouts into business denials hides dependency incidents on dashboards. Folding valid denials into system errors adds noise to availability alerts.

A "missing" fact must be interpreted per the rule contract:

- Read succeeded and determined no mandatory approval exists: `deny`.
- Could not read the approval store, so state is unknown: `error`.
- Malformed request blocked before the evaluator: do not emit a decision for a rule that did not run.

Do not default to `allow` when an outcome cannot be classified. Execution policy on `error` must be explicit; for protected actions, failing closed is usually required rather than treating a check failure as permission.

### 2.3. Reasons must be meaningful and bounded

Each decision carries a reason code from a defined set:

```text
allow: passed

deny: approval_missing
      remaining_exceeded
      ownership_mismatch
      invalid_state

error: dependency_unavailable
       evaluation_timeout
       unexpected_failure
```

The list above is illustrative; not every reason is valid for every rule. An authorization rule should not emit `remaining_exceeded`. The mapping table between rules, decisions, and reasons should belong to server-managed configuration or code.

Free-form error messages, request payloads, and `exception.getMessage()` are not reason codes. If an out-of-contract reason is encountered, normalize it to a bounded code such as `other_denial` in the right decision group while emitting sanitized diagnostics. Do not flip a denial decision into an allow simply because the reason was unrecognized.

## 3. Distinguishing rule decisions from business outcomes

An `allow` decision is scoped to the checkpoint and the facts available at that point. It does not by itself guarantee the subsequent transaction will commit.

```mermaid
flowchart TD
    A[Receive request] --> B[Authenticate and resolve trusted object]
    B --> C[Evaluate rules]
    C -->|deny| D[Business denial]
    C -->|error| E[Halt due to inability to evaluate]
    C -->|allow| F[Transaction and check at write point]
    F -->|commit| G[Complete internal side effect]
    F -->|conflict or rollback| H[Side effect not completed]
```

For example, two concurrent requests both read a remaining refundable balance of 1,000,000 VND. Each wants to refund 700,000 VND. Both can pass the preliminary check, yet the system must commit at most one if total refunds must not exceed 1,000,000 VND.

At least three signals must be distinguished:

| Signal | Question |
|---|---|
| Evaluator decision | Did the rule allow, deny, or fail to evaluate? |
| Enforcement conflict | Did conditions at the write point still hold? |
| Business attempt outcome | Did the attempt end in commit, denial, error, conflict, or returning an idempotency result? |

If the same rule is checked at multiple points, define how to distinguish them. You can use a `phase` label with a small fixed set such as `precheck` and `commit`, or use distinct rule IDs describing the two different checks.

The examples below use `refund_remaining_precheck` for the preliminary check. Conflicts at the write point are measured separately. Do not add them together and call that the number of refund transactions.

## 4. Designing metrics and labels

### 4.1. A starter metric set

The names below are illustrative conventions and must be standardized across the system before implementation:

| Metric | Type | Application labels | Meaning |
|---|---|---|---|
| `business_rule_decisions_total` | Counter | `rule`, `operation`, `entrypoint`, `decision`, `reason` | Completed evaluations by decision |
| `business_rule_evaluation_duration_seconds` | Histogram | `rule`, `operation`, `entrypoint` | Evaluator execution duration |
| `business_rule_enforcement_conflicts_total` | Counter | `rule`, `operation`, `reason` | Times enforcement conditions at the write point failed to apply |
| `business_operation_attempts_total` | Counter | `operation`, `entrypoint`, `outcome` | Completed business attempts by outcome |

Counters increment per event and can reset to zero on process restart. Use counter-aware query functions rather than arbitrarily taking differences between sums across multiple instances.

The histogram measures individual evaluation duration, such as from right before the evaluator starts until it returns a result or throws an exception. If the evaluator calls a dependency, that duration includes dependency wait time. It is not the total request time or queue wait time unless the measurement contract intentionally covers those steps.

`entrypoint` should be a small set like `api`, `worker`, `batch`. Worker class names, URLs containing IDs, and user-entered task names are unsuitable as label values.

For `business_operation_attempts_total`, an outcome set might be:

```text
accepted | committed | denied | conflict | error | replay
```

An API that only accepts and enqueues work records `accepted`, not `committed` for an effect a worker has not yet performed. The worker records the outcome of its own processing attempt. Returning a stored receipt or idempotency result records `replay` per the contract, rather than pretending a new commit occurred.

This counter remains an observed attempt count, not an exact transaction ledger. If the process crashes after commit but before recording the counter, the count can miss a sample.

### 4.2. Example counter sample

```text
business_rule_decisions_total{
  rule="refund_approval_required",
  operation="refund",
  entrypoint="api",
  decision="deny",
  reason="approval_missing"
} 42
```

The value 42 represents the counter of that time series at the current collection scrape. It does not mean 42 distinct users, 42 distinct orders, or that 42 events definitely occurred in the last 5 minutes.

Infrastructure labels such as service, environment, instance, or deployment region may be added at the collection layer. Account for them when estimating series counts and choosing query scopes.

### 4.3. Controlling cardinality

Each distinct label combination creates a separate time series. High cardinality increases storage, memory, and query difficulty; attackers can also cause series explosions if labels come from arbitrary input.

| Good for bounded value sets | Avoid as metric labels |
|---|---|
| Stable server-defined rule IDs | `request_id`, `trace_id`, `order_id` |
| Operation types like `refund`, `change_price` | User IDs, emails, phone numbers |
| `api`, `worker`, `batch` | Full URLs, query strings |
| Decision and reason enums | Exception messages or request bodies |
| Small, managed phases | Arbitrary client-supplied rule names |

`tenant_id` can also produce a very large number of values. Do not add this label out of habit. If per-tenant investigation is needed, structured logs or a controlled analytics store are usually more suitable; any per-tenant metric requirement needs an explicit budget and cap.

Example of a simple upper bound:

```text
30 rules × 4 operations × 3 entrypoints × 3 decisions × 10 reasons
= 10,800 counter series per instance

10 instances → up to 108,000 series before additional dimensions
```

This is the theoretical product if all combinations exist. In practice, many combinations are invalid and should not be initialized. Manage valid tuples rather than generating the entire Cartesian product.

Histograms also create multiple bucket series plus sum and count. With B finite bucket boundaries configured, a classic histogram has B + 3 series per label combination: B finite buckets, `+Inf`, sum, and count. Therefore, do not copy every decision/reason label onto the histogram unless analyzing duration across those dimensions is truly needed.

Choose buckets in seconds matching the duration range to observe, especially around target thresholds. All aggregated instances must have compatible bucket boundaries.

## 5. Instrumentation in a Java service

### 5.1. Place at the evaluator boundary

If a controller increments a counter and a service or worker also increments the same counter for the same evaluation, numbers get double-counted. Placing instrumentation in a shared wrapper around the evaluator keeps call paths consistent.

Rule ID, operation, and entrypoint must originate from controlled code or internal context. Do not take an `X-Rule-Name` header or client query parameter as a label.

The Java pseudocode below illustrates the contract; the types and recorder are hypothetical components not tied to any specific library version:

```java
public RuleVerdict evaluateRefundRemaining(
        RefundContext context,
        EntryPoint entrypoint) {

    long started = System.nanoTime();
    RuleVerdict observedVerdict = null;

    try {
        RuleVerdict candidate = remainingRule.evaluate(context);

        // Verify result is non-null and satisfies the decision/reason contract.
        observedVerdict = verdictContract.requireValid(
            RuleId.REFUND_REMAINING_PRECHECK, candidate);
        return observedVerdict;

    } catch (RuleDependencyUnavailable ex) {
        observedVerdict = RuleVerdict.error(
            Reason.DEPENDENCY_UNAVAILABLE);
        throw ex;

    } catch (RuntimeException ex) {
        observedVerdict = RuleVerdict.error(
            Reason.UNEXPECTED_FAILURE);
        throw ex;

    } finally {
        double elapsedSeconds =
            (System.nanoTime() - started) / 1_000_000_000.0;

        if (observedVerdict != null) {
            // Update local meters only; no synchronous network calls.
            // Method contract: telemetry errors are not thrown outward.
            telemetry.recordLocalNoThrow(
                RuleId.REFUND_REMAINING_PRECHECK,
                Operation.REFUND,
                entrypoint,
                observedVerdict,
                elapsedSeconds);
        }
    }
}
```

In this example, `RuleDependencyUnavailable` is a runtime exception classified ahead of the general branch. An implementation may add timeouts or other known errors using a bounded set of reasons.

Points to uphold:

- Increment the decision counter at a single point per completed evaluation, rather than incrementing in both `catch` and `finally`.
- Use a monotonic clock to measure elapsed time; wall-clock adjustments will not cause negative durations or anomalous jumps.
- Preserve business return and exception behavior. The recorder must never turn an error into `allow`, mask the original exception, or alter transaction values.
- Update metrics locally with bounded overhead. A broken exporter or collector should not make a refund endpoint wait on an extra network call.
- Code cannot promise metric recording if the process is killed, runs out of memory, or suffers a fatal error before completion. Monitor telemetry health via an independent signal.

Decision counters and histograms are not transactionally atomic with each other. If the recorder records partially and then fails, they can diverge. Never treat "two metrics are always strictly equal" as a business invariant.

### 5.2. Rule results must still be enforced

Instrumentation does not block requests by itself. Callers must handle each branch explicitly:

```text
allow → proceed to controlled execution step
 deny → halt with appropriate business error
error → halt or handle per defined failure policy
```

A dangerous bug is incrementing a `deny` counter and then continuing anyway due to a missing `return`, or converting all exceptions into a permissive default. Dashboards may appear to detect violations while unauthorized effects still take place.

In multi-rule pipelines, record decisions only for evaluators that actually ran. If skipped rules need to be observed, use a separate signal meaning `skipped` with bounded reasons; do not mix it into `allow` or `deny`.

## 6. How transactions, conflicts, and idempotency affect counts

### 6.1. Two ALLOWs, one commit

In the example of two 700,000 VND refund requests against 1,000,000 VND remaining, the write point can use locks or conditional updates to protect the total amount. An illustrative statement:

```sql
UPDATE refund_budget
SET refunded_amount = refunded_amount + :requested_amount,
    revision = revision + 1
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND revision = :expected_revision
  AND refund_approved = TRUE
  AND :requested_amount > 0
  AND refunded_amount + :requested_amount <= refundable_amount;
```

Monetary values must use exact types and units per design; do not use approximate floating-point numbers to protect limits. Object authorization and related state must also be protected consistently if they can change concurrently.

Updating the budget, writing the refund record, and storing the idempotency result must be coordinated within an appropriate transaction. If calling an external payment system, a local transaction does not automatically guarantee cross-service atomicity.

If the statement affects 0 rows, you only know the combined condition did not apply. Do not automatically assign `remaining_exceeded`: the revision may have changed, approval may have been revoked, or the object may not exist in that scope. Use a reason like `conditional_update_not_applied`, or classify via an authoritative read/check mechanism.

Observed counts for a racing run might be:

| Metric | Observed increment |
|---|---|
| Rule `refund_remaining_precheck`, decision `allow` | +2 |
| Enforcement conflict, reason `conditional_update_not_applied` | +1 |
| Operation attempt, outcome `committed` | +1 |
| Operation attempt, outcome `conflict` | +1 |

This is not a contradiction. Two preliminary evaluations used the same stale state; the monetary invariant was protected at the write point. Investigate if both transactions commit beyond the limit, not merely because there were two `allow` samples.

### 6.2. Retries and idempotency

Idempotency prevents a repeated request from creating repeated business effects. It does not automatically make every counter a unique count of logical operations.

- If a retry re-evaluates rules, increasing the evaluation metric is correct per contract.
- If an idempotency result is returned before the evaluator, rules must not be counted as having run.
- If authorization or current conditions must be re-checked before returning cached results, evaluators that actually run are still counted.
- Two consumers receiving the same message can have multiple attempts, while data constraints must prevent duplicate effects.

Do not place idempotency keys into labels to deduplicate metrics. If you need the count of committed logical operations, query a data source with unique identifiers or build durable aggregations with a dedicated deduplication contract.

Record `committed` metrics after knowing the transaction committed; do not increment before commit and try to decrement on rollback. Even when recording after commit, a gap remains if the process crashes before updating the counter. Diagnostic counters do not replace a transaction ledger.

## 7. PromQL queries with matching denominators

The queries below illustrate the Prometheus model. When applying them, add appropriate environment/service selectors so data from different systems is not accidentally mixed.

Ratios assume valid decision tuples are initialized to 0, or that the query layer handles missing numerator series for the exact label set. An uncreated series is not automatically interpreted as 0.

### 7.1. Evaluation rate

```promql
sum by (rule, operation, entrypoint) (
  rate(business_rule_decisions_total[5m])
)
```

The result is completed evaluations per second over the observation window, handling counter resets. Computing `rate` on each series before summing preserves per-instance reset information.

### 7.2. Denial share among decided evaluations

```promql
sum by (rule, operation, entrypoint) (
  rate(business_rule_decisions_total{decision="deny"}[5m])
)
/
sum by (rule, operation, entrypoint) (
  rate(business_rule_decisions_total{decision=~"allow|deny"}[5m])
)
```

The denominator here is `allow + deny`, excluding `error`. Dashboard titles should reflect that meaning clearly. With 60 allow, 20 deny, and 20 error, the denial share among valid decisions is 25%, while the evaluation error share is 20%.

Do not look solely at the deny ratio and conclude the system is healthy; high errors can shrink the valid decision denominator. Always display traffic volume and error rates alongside it.

When the denominator is 0, the ratio is undefined. Do not force all no-data cases to 0% or 100%. If using `or` to supply a 0 numerator, match the remaining labels and preserve the no-traffic denominator condition.

### 7.3. Evaluation error share across all completed evaluations

```promql
sum by (rule, operation, entrypoint) (
  rate(business_rule_decisions_total{decision="error"}[5m])
)
/
sum by (rule, operation, entrypoint) (
  rate(business_rule_decisions_total[5m])
)
```

This signal reflects evaluator operability. It does not replace checks for mid-flight process crashes, since an evaluation that failed to record an outcome appears in neither the numerator nor the denominator.

### 7.4. Top denial reasons

```promql
topk(5,
  sum by (rule, reason) (
    rate(business_rule_decisions_total{decision="deny"}[15m])
  )
)
```

The query intentionally aggregates across operation and entrypoint. During investigation, split those dimensions again to avoid confusing traffic-mix shifts with rule behavior changes. `topk` at query time does not reduce cardinality already written to storage.

### 7.5. Evaluation latency quantiles

With classic histograms:

```promql
histogram_quantile(0.95,
  sum by (le, rule, operation, entrypoint) (
    rate(business_rule_evaluation_duration_seconds_bucket[5m])
  )
)
```

The `le` label must be preserved to compute quantiles from buckets. Do not average per-instance p95 values and treat that as an overall p95.

Quantiles are estimated from buckets and are only useful with enough observations. Also inspect counts, traffic rate, and buckets near target thresholds, especially when rules run infrequently or durations far exceed the largest finite bucket.

## 8. Alerting to detect incidents and abuse

### 8.1. Error spikes with sufficient sample size

An illustrative expression: error rate exceeds 2% with at least 100 evaluations in 5 minutes for the same rule, operation, and entrypoint:

```promql
(
  sum by (rule, operation, entrypoint) (
    rate(business_rule_decisions_total{decision="error"}[5m])
  )
  /
  sum by (rule, operation, entrypoint) (
    rate(business_rule_decisions_total[5m])
  )
) > 0.02
and on (rule, operation, entrypoint)
(
  sum by (rule, operation, entrypoint) (
    increase(business_rule_decisions_total[5m])
  ) >= 100
)
```

A sustained duration, such as 10 minutes, can be required before paging. These numbers are only examples; tune them to traffic volume, criticality, and desired response time.

`increase` on a counter is calculated from scrape samples and may extrapolate; it is not an exact integer event count for reconciliation. Minimum thresholds reduce noise from tiny samples, but can also miss incidents on rarely invoked rules. For high-criticality operations, use audit signals or dedicated alerts suited to low traffic.

### 8.2. Rising denies do not automatically mean an attack

Rising denies can happen because:

- Clients send invalid state after a UI change.
- A new policy rightly blocks cases that were previously allowed.
- An internal job is retrying stale records.
- Object probing, approval bypassing, or limit-exceeding attempts.

Alerts should combine ratio, count, reason, and deployment context. For example, a spike in `ownership_mismatch` on an API path warrants different investigation than `invalid_state` rising in a batch job after a workflow change.

Deny can be completely expected blocking behavior. Do not lump all denies into system error SLOs, and do not loosen rules just to make deny graphs go down.

### 8.3. Unexplained drops in denies also warrant attention

If a rule that normally blocks some traffic suddenly stops being evaluated while the business operation still proceeds, possibilities include:

- A new execution path bypassed the evaluator.
- Instrumentation broke or a rule ID was renamed.
- Traffic composition legitimately changed.
- Short-circuiting stopped at an earlier rule.

You cannot conclude a bypass from a chart line alone. Cross-check business outcomes, deployment changes, and logs/traces of execution branches.

### 8.4. Missing metrics are not zero violations

Monitor scrape, exporter, target, and storage pipeline health separately. Example check for missing series of a known rule:

```promql
absent_over_time(
  business_rule_decisions_total{
    rule="refund_remaining_precheck",
    operation="refund",
    entrypoint="api"
  }[10m]
)
```

Use this alert only when that series is expected to always exist, such as being initialized at service startup. For metrics created only on events, zero traffic can also mean the series never existed.

This query detects when the entire group of matching series is absent; it does not automatically detect a single missing instance if other instances still export metrics. Combine per-target health signals with expected target inventories.

## 9. Measuring rule coverage without creating false ratios

A misleading idea is dividing total rule decisions by total requests and expecting 1. That only holds if you have proven every request in the denominator must evaluate that rule exactly once.

Valid reasons the ratio differs from 1:

- Malformed requests rejected before the evaluator.
- A batch request evaluating the rule across multiple objects.
- A request blocked at an earlier rule so later rules do not run.
- Internal retries re-evaluating the rule.
- Idempotency replays taking a path that returns stored results.

To measure coverage, define the set of eligible attempts for a specific gate, count at an independent boundary, and determine exactly when the gate is mandatory. Do not increment both "entered operation" and "checked rule" inside the same wrapper; if the wrapper is bypassed, both disappear and the ratio still looks good.

Adding evaluation-started counters or in-progress gauges can help detect hung evaluations. However, starts and finishes need not match at any instant due to in-flight work, process resets, and scrape timing skew. Interpret over windows and lifecycles rather than forcing them into a strict equality.

Coverage metrics are drift-detection signals; ensuring every business path upholds invariants must be protected via service structure, data constraints, and entry-path testing.

## 10. Linking metrics with logs, traces, and audits

Metrics answer "what is changing"; logs and traces help reach a specific execution. A structured decision log may contain:

```json
{
  "event": "business_rule_decision",
  "rule": "refund_approval_required",
  "operation": "refund",
  "entrypoint": "api",
  "decision": "deny",
  "reason": "approval_missing",
  "correlationId": "req-801",
  "ruleRevision": "approval-policy-3",
  "durationMs": 4
}
```

`correlationId` and detailed revisions are useful in logs, without becoming metric labels. Validate format, length, and generation source for correlation IDs; do not record arbitrary raw inputs and treat them as trusted identifiers.

Logs can add redacted object references per investigation needs and access policies. Do not include tokens, passwords, full payloads, payment details, or unnecessary personal data just to explain a decision.

An illustrative investigation flow:

1. Dashboard shows `approval_missing` spiking on `refund` operation.
2. Break down by entrypoint to see only `worker` is affected.
3. Correlate deployment timestamps and trace several matching correlation IDs.
4. Identify that a new worker enqueued tasks before the approval step, or is retrying old records.
5. Inspect business data to confirm no unapproved refunds committed.

Traces may be sampled; diagnostic logs may be rate-limited. If mandatory audit evidence is required, design durable audits with dedicated access control and retention. Do not treat aggregate counters or a sampled trace as complete proof for a specific refund.

When policy edits change rule semantics, manage before/after comparability. Annotate deployment times and look up revisions in logs rather than adding an unbounded version label to every metric series.

## 11. Protecting the measurement system itself

Instrumentation can become an abuse surface if uncontrolled data enters labels or if blocked requests trigger heavy work.

Recommended constraints:

- Accept rule IDs, operations, entrypoints, and reasons only from managed catalogs.
- Bound dynamically created tuples; never create new rules from user-supplied IDs.
- Keep local metric recording overhead small and constant even when deny traffic surges.
- Control access to metric endpoints and dashboards because they can reveal business structure and system activity.
- Sanitize data in logs; separate diagnostic sampling policies from higher-completeness audit requirements.
- Monitor collection health via a channel not wholly dependent on the failing recorder itself.

Do not arbitrarily sample decision counters and still present them as full counts. If estimation is necessary, document the method and error bounds. For most rule sets with small label catalogs, aggregate counters per evaluation and selective logs/traces serve two different purposes.

A high deny rate alone is also insufficient to automatically lock out callers. Automated response decisions need additional context and a dedicated policy; aggregate metrics can be skewed by someone intentionally generating many blocked requests.

## 12. Testing metric contracts and logic attack scenarios

Tests must prove both counting semantics and business behavior, not just the existence of a counter name.

| Scenario | What to verify |
|---|---|
| Rule allows | One completed evaluation records `allow` with correct reason; not treated as committed |
| Rule denies missing approval | Records `deny/approval_missing`; protected operation does not occur |
| Dependency failure | Records appropriate `error`; not flipped to business `deny` or defaulted to `allow` |
| Evaluator returns invalid result | Fails safely, records contract error; does not emit arbitrary labels |
| Malformed request before evaluator | No decision created for rule that did not run |
| Earlier rule denied | Later rules not counted as evaluated |
| Controller and worker call same wrapper | Each evaluation recorded at only one boundary |
| Retry actually re-evaluates | Evaluation counter increments per run, business effect remains deduplicated |
| Replay short-circuits without evaluation | Replay outcome recorded properly; no fabricated decision |
| Two concurrent requests exceed total limit | Distinguish preliminary allow, conflict, and commit; data does not violate invariant |
| Transaction rollback | No uncommitted commit recorded; evaluated decision may still exist |
| Recorder or exporter fails | Business behavior not falsely permitted or original error masked by telemetry |
| Client sends thousands of arbitrary reasons/IDs | Label set does not grow with input; sensitive identifiers do not appear |
| Process restarts | Dashboards handle counters properly without negative deltas or bad-addition spikes |
| Zero traffic vs. missing data | Both states displayed and alerted differently |

For concurrency, use controlled coordination between two transactions to reproduce passing prechecks simultaneously and contending at the write point. Check both counters and durable data rather than treating `allow` counts exceeding commit counts as a system bug.

For dashboard and alert queries, test with sample data featuring zero denies, spiking errors, zero denominators, counter resets, and missing series. That catches bad divisions or disappearing expressions instead of only checking dashboards when every series has data.

## 13. Questions to answer before operating

1. Does one metric sample represent an evaluation attempt, a request, or a logical operation?
2. Do `allow`, `deny`, `error`, and every reason have a clear contract?
3. Are any rules checked across multiple phases being conflated under the same meaning?
4. Which labels are server-controlled, and what is the time-series budget?
5. Do API, worker, and batch share consistent instrumentation boundaries?
6. Could an allow metric be mistaken for committed transaction counts?
7. Are deny and error rates using matching denominators, service scopes, and sufficient traffic?
8. Can telemetry loss be detected instead of interpreting missing data as zero violations?
9. When anomalies appear, is there a path from metrics to investigative facts and business state?
10. Does the system preserve invariants if metrics are delayed, lost, or the recorder fails?

Rule decision metrics are valuable when they observe a clearly enforced business contract. Measurements must preserve evaluation semantics, while transactions, object-level authorization, state machines, and idempotency remain responsible for preventing invalid effects.
