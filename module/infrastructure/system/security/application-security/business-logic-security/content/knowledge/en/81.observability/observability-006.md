# Dependency health metric

## 1. Dependency health in business logic security

A **dependency health metric** helps evaluate whether a dependent component provides sufficiently reliable, timely, and contract-compliant results for the system to execute business logic. Dependencies can include an authorization service, policy source, pricing service, inventory store, database, idempotency store, payment gateway, or audit-evidence persistence path.

In the **Observability** chapter of the business logic protection module, the question is not merely "is the dependency up?" You need to know how its degradation affects rules such as not bypassing approvals, not using wrong prices, not operating out of authorization scope, and not granting duplicate benefits.

For example, a policy source returns HTTP 200 very quickly yet serves an expired version. If the application uses that result to permit refunds, HTTP charts may stay green while business controls have weakened. Conversely, an authorization service returning a valid `DENY` for an unauthorized user is proper operation, not a dependency incident.

A design must distinguish three questions:

1. Does the dependency respond, and is that response usable per contract?
2. Does the business flow complete safely within the time budget?
3. Is the system weakening invariants to mask dependency failures?

Metrics provide aggregate signals for detection and operations. Metrics do not replace authorization checks, transactions, state machines, or per-action audit evidence.

## 2. Mapping dependencies to the invariants they protect

Do not start by lumping every dependency into a single `healthy` flag. First identify which rule each dependency protects or supports, and what the application is permitted to do when it fails.

| Dependency | Business role | Risk when degraded | Safe behavior to define |
|---|---|---|---|
| Object-level authorization service | Determines whether actor has permission on the exact resource and tenant | Failing open on timeout, using another object's decision | Perform no changes without valid authorization basis |
| Approval policy source | Provides limits, separation-of-duties rules, and revisions | Using stale rules to skip approval steps | Check version, validity, and cached-copy policy |
| Pricing service | Supplies server-side prices and discount conditions | Accepting client-sent prices when price source fails | Hold valid quotes per contract or disallow checkout |
| Inventory or quota store | Enforces allocation limits under contention | Overselling, granting duplicate quotas | Use conditional writes and invariants at authoritative source |
| Idempotency store | Binds command to payload and stored result | Retries create duplicate effects when dedup store is lost | Never rely on temporary cache as sole proof of processing |
| Payment gateway | Creates or confirms monetary effects | Timeout interpreted as unpaid, issuing a fresh command | Hold indeterminate state and reconcile by stable command |
| Mandatory audit path | Persists evidence bound to changes | Effects occur while policy-required evidence is lost | Distinguish source write failures from forwarding lag when durable original exists |

Criticality depends on the action. The same price source may only affect informational browsing on a catalog page while being mandatory at order confirmation.

OWASP emphasizes deriving security-relevant values on the server side, enforcing explicit workflows, and protecting business invariants. Therefore, replacing a failed dependency's trustworthy result with client-asserted prices or permissions destroys the very control being protected. See [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

## 3. Defining measurement units and outcomes before naming metrics

### 3.1. Distinguishing operation, attempt, and command

In this lesson, terms are used as follows:

| Unit | Meaning | Example |
|---|---|---|
| Business command | A command with its own identity and invariants | Approving `refund-42` |
| Dependency operation | One occasion where the caller needs a result from a dependency for a purpose | Fetching an authorization decision to approve a case |
| Attempt | One actual call to the dependency within an operation | Initial HTTP call or one retry |
| Fallback | An alternative path permitted by policy | Using a still-valid policy snapshot |
| Business effect | An actual change in entitlement or state | Recording approval or provider confirming refund |

One operation may include two attempts and one fallback evaluation. The operation counter must increment once when the operation finishes; the attempt counter may increment twice. Never treat total attempts as total commands or total granted benefits.

On a cache hit requiring no network call, the operation still exists while there may be zero network attempts. With an open circuit breaker, the operation may terminate immediately without making any attempts.

### 3.2. Classifying outcomes by usability

This lesson uses a custom outcome set:

| `outcome` | Definition |
|---|---|
| `usable` | Valid result for the exact scope and purpose, still valid, accepted within the operation's deadline |
| `unavailable` | No usable result; caller must not proceed with business logic based on that result |
| `indeterminate` | Unable to establish whether an external side effect occurred; requires reconciliation |

For side-effect-free policy reads, a timeout normally leads to `unavailable` if no valid fallback exists. For a refund command that may already have reached the provider, a timeout can lead to `indeterminate`. Do not apply the same conclusion to every kind of timeout.

Both `ALLOW` and `DENY` decisions can be `usable` if authenticated, targeting the right object and policy, and timely. Rising authorization denial rates may signal abuse or business changes, without proving the dependency is unhealthy.

An HTTP 200 response with invalid schema, missing revision, wrong tenant, or expired validity must be classified as unusable. Never use HTTP status codes as the sole definition of success.

### 3.3. Result sources and recording points

Operation metrics in this lesson use `source` from the set:

- `primary`: result accepted from the primary source.
- `cache`: stored copy accepted strictly under validity and scope contracts.
- `safe_default`: default value permitted by policy for that business operation type.
- `none`: no accepted result, including indeterminate outcomes.

`safe_default` never means defaulting to grant permission. A safe default for UI decorative data may be appropriate; "authorization source failed so allow" alters security controls.

Completed operations are counted at a single point. Duration uses a monotonic clock, covering queueing, network calls, retries/backoff, data validation, and fallback checks within the operation's scope. Measuring only the final attempt hides how long callers actually waited.

Prometheus recommends tracking requests, errors, latency, and optionally in-progress counts, while keeping counting timing consistent. Compare guidance at [Prometheus Instrumentation](https://prometheus.io/docs/practices/instrumentation/). Names and label sets below are this lesson's illustrative design.

## 4. Reference metric set

### 4.1. Core metrics

| Metric | Type | Bounded business labels | Semantics |
|---|---|---|---|
| `business_dependency_operations_total` | Counter | `dependency, operation, outcome, source` | One increment per completed operation |
| `business_dependency_operation_duration_seconds` | Histogram | `dependency, operation, outcome` | Completed operation duration, including retries and fallback |
| `business_dependency_inflight` | Gauge | `dependency, operation` | Operations currently processing on the instance |
| `business_dependency_attempts_total` | Counter | `dependency, operation, outcome` | Outcome of each attempt calling the primary source |
| `business_dependency_fallback_total` | Counter | `dependency, operation, mode, outcome` | Each fallback evaluation, with mode and accepted/rejected outcome |
| `business_dependency_invalid_data_total` | Counter | `dependency, operation, reason` | Data rejected during validation, by bounded reason code |

The `outcome` label belongs to each metric's own contract. For attempts, you might use `usable_response, remote_error, invalid_response, timeout, transport_error, cancelled`. For fallbacks, use `accepted, rejected`; `mode` is `cache` or `safe_default`.

Do not add invalid-data counters onto operation counters to derive total operations: one operation may receive multiple invalid responses across retries. The counters describe different observation units.

Example of a timeout, a retry receiving an expired policy, then a valid cache hit:

```text
operations_total: +1 with outcome=usable, source=cache
attempts_total: +1 timeout, +1 invalid_response
invalid_data_total: +1 reason=expired
fallback_total: +1 mode=cache, outcome=accepted
operation_duration_seconds: observes total operation duration
```

A dashboard looking only at `usable` sees the flow still serving, yet attempt and source metrics reveal the primary source is degrading. Both conclusions are necessary.

### 4.2. Additional metrics by dependency type

| Metric | Type | Scope and meaning |
|---|---|---|
| `business_dependency_last_valid_refresh_timestamp_seconds` | Gauge | By `dependency, dataset`; timestamp of verified successful refresh of the defined snapshot or dataset |
| `business_dependency_circuit_state` | Gauge | By `dependency, operation, state`; one-hot 0/1 values for `closed, open, half_open` per instance |
| `business_dependency_pending_reconciliation` | Gauge | By `dependency, operation`; count of commands with undetermined effects, read from durable state |
| `business_dependency_oldest_pending_timestamp_seconds` | Gauge | By `dependency, operation`; timestamp of oldest command awaiting reconciliation; 0 when none |
| `business_dependency_pool_in_use` and `business_dependency_pool_capacity` | Gauge | Usage and capacity of the defined pool, not mixed with queue depth |
| `business_security_guardrail_violations_total` | Counter | By `workflow, control`; observed invariant violations, not every blocked request |

Example `control` values can be `authorization_bypass`, `expired_policy_used`, `approval_skipped`, or `duplicate_effect`. Increment only when the contractual violation condition is actually observed. An attempt to skip approval that was properly blocked is not a successful approval bypass.

Pending gauges must be restored from an authoritative source after restarts. Resetting them to 0 merely because the process started drops visibility into transactions needing reconciliation.

Refresh timestamps must not update on cache reads or when a job merely "ran." It describes a completed valid refresh. Nor does this metric prove every entry in a per-object cache is fresh; define the dataset accurately and still validate each decision upon use.

### 4.3. Labels, cardinality, and sensitive data

Use dependency and operation names from a controlled catalog, such as `policy/authorize_refund` or `payment/execute_refund`. Never take dependency names, URLs, tenants, or operations from arbitrary request fields.

Do not put `userId`, `orderId`, `refundId`, idempotency keys, access tokens, full URLs, or exception messages into labels. Identifiers needed for investigation belong in access-controlled logs/audits or traces; metrics keep only bounded aggregation dimensions.

Prometheus recommends avoiding labels with unbounded value sets and using consistent base units in metric names. See [Metric and label naming](https://prometheus.io/docs/practices/naming/).

Environment, job, cluster, or region labels can be attached at the collection layer per deployment design. When aggregating, retain dimensions needed to spot localized outages. System-wide averages can hide one region using out-of-policy fallbacks.

Initialize known valid label combinations to 0 where appropriate. Avoid generating pointless full Cartesian products, and do not assume an absent series equals 0 without knowing the collection pipeline is running.

## 5. Building SLIs with explicit numerators and denominators

### 5.1. Unusable outcome ratio

In a time window and matching dependency/operation scope:

```text
completed = usable + unavailable + indeterminate

unusable_ratio = (unavailable + indeterminate) / completed

usable_ratio = usable / completed
```

This is an SLI for completed operations, not the success rate of business commands. A valid `DENY` authorization decision still contributes to `usable`; a business action blocked properly for lack of permission is not necessarily an outage.

A denominator of 0 means zero completed operations in the measurement scope. Never conclude the dependency is 100% healthy. There may be no traffic, requests may be hung, or metrics may be missing; use inflight, deadlines, probes, and telemetry health to tell them apart.

Counting only completed operations can also let hung requests temporarily vanish from ratios. Enforce deadlines and monitor in-progress counts. Completion counters do not replace timeouts.

### 5.2. Measure primary health and fallback reliance separately

For example, in 5 minutes, a policy-read operation has:

| Outcome | Operations |
|---|---:|
| Usable from primary | 940 |
| Usable from valid cache | 40 |
| No usable result | 20 |
| Total completed | 1,000 |

The usable result rate is 98%. The share of usable results relying on cache is `40 / 980`, about 4.08%. The two figures describe different things.

The primary source may be failing even more often due to operations saved by retries or caches. Inspect attempts by outcome, retry counts, and fallbacks rather than inferring primary health solely from final operation rates.

For side-effecting commands, also check undetermined commands awaiting reconciliation. The `indeterminate` counter describes an observed event; the pending gauge describes persisting state. After reconciliation, the gauge may drop without retroactively editing historical counters.

### 5.3. Latency and freshness

Inspect both usable-outcome latency and the distribution across all outcomes. If all failing requests reject instantly, overall p95 can drop even as service quality worsens.

Histograms need buckets aligned with deadlines and operational goals. Never rely solely on averages because a slow tail can be hidden. Never average per-instance p95 values to treat as a system-wide p95.

Freshness has at least two distinct meanings:

- When the latest valid sync occurred.
- Whether the specific decision or data in use remains valid per contract.

A job that just refreshed successfully does not prove all revocations took effect if the sync protocol lacks that guarantee. TTL alone also does not prove stale permissions can safely be used after revocation. Guarantees around revisions, leases, revocations, and timing must be settled in the authorization design.

## 6. PromQL examples

Queries use the custom metrics from section 4 and **classic histograms**, assuming `job="refund-api"` and `environment="prod"` are configured at the collection layer. A 5-minute window is illustrative.

Queries aggregate by dependency and operation within that scope. To catch failures by region or cluster, preserve those dimensions or filter explicitly before aggregating.

### 6.1. Unusable operation ratio

```promql
sum by (dependency, operation) (
  rate(business_dependency_operations_total{
    job="refund-api",
    environment="prod",
    outcome=~"unavailable|indeterminate"
  }[5m])
)
/
sum by (dependency, operation) (
  rate(business_dependency_operations_total{
    job="refund-api",
    environment="prod"
  }[5m])
)
```

Valid outcome series must be exported consistently, including 0 values for known failure classes when appropriate. If a label group has never been emitted, the numerator may be absent instead of 0. Handle this via instrumentation and expected-series contracts rather than blindly adding `or vector(0)` and masking telemetry loss.

### 6.2. p95 of usable-outcome operations

```promql
histogram_quantile(
  0.95,
  sum by (dependency, operation, le) (
    rate(business_dependency_operation_duration_seconds_bucket{
      job="refund-api",
      environment="prod",
      outcome="usable"
    }[5m])
  )
)
```

Prometheus requires retaining the `le` label when aggregating classic histogram buckets; `rate` should be computed before summing to handle counter resets per series. `histogram_quantile` gives a bucket-estimated value, not an exact rank over all raw samples. See [Prometheus Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).

Read this query alongside error rates, inflight counts, and volume. Without usable outcomes, this p95 does not prove good latency. Nor does this query apply verbatim to native histograms because data types and aggregation differ.

### 6.3. Share of usable results from alternative paths

```promql
sum by (dependency, operation) (
  rate(business_dependency_operations_total{
    job="refund-api",
    environment="prod",
    outcome="usable",
    source=~"cache|safe_default"
  }[5m])
)
/
sum by (dependency, operation) (
  rate(business_dependency_operations_total{
    job="refund-api",
    environment="prod",
    outcome="usable"
  }[5m])
)
```

Rising fallback usage can indicate masked primary issues rather than an automatic violation. Check whether that fallback complies with the operation's contract. For certain security operations, valid configuration may forbid `safe_default` altogether.

### 6.4. Time since last valid refresh

```promql
time()
-
business_dependency_last_valid_refresh_timestamp_seconds{
  job="refund-api",
  environment="prod",
  dependency="policy",
  dataset="approval-policy"
}
```

Keep the instance dimension if each instance holds a local snapshot. Taking a cluster-wide max timestamp can hide instances failing to refresh.

A gauge of 0 is defined as no valid refresh yet, not fresh data at the epoch start. Display this state clearly and disallow using unvalidated snapshots. If a timestamp lies far in the future, investigate clock or data bugs; never clamp it to 0 and treat it as fresh.

### 6.5. Age of oldest command awaiting reconciliation

```promql
(
  time()
  -
  business_dependency_oldest_pending_timestamp_seconds{
    job="refund-api",
    environment="prod"
  }
)
and
(
  business_dependency_pending_reconciliation{
    job="refund-api",
    environment="prod"
  } > 0
)
```

Both gauges must share the same scope-identifying labels for the vector match above to work. The timestamp must come from when durable reconciliation waiting began, never resetting on restarts or retries.

Do not sum a gauge representing the same full set of commands exported by multiple replicas. Use one authoritative exporter, non-overlapping shards, or predefined aggregation rules.

### 6.6. Distinguishing scrape failures from missing metric series

```promql
up{job="refund-api", environment="prod"} == 0
```

This query detects failed scrapes for known targets. `up=1` only means the scrape succeeded, not that policy or payment is healthy.

Example detecting an entire metric group for a dependency/operation absent for 10 minutes:

```promql
absent_over_time(
  business_dependency_operations_total{
    job="refund-api",
    environment="prod",
    dependency="policy",
    operation="authorize_refund"
  }[10m]
)
```

This query only fires when zero matching series exist anywhere in the window. It does not detect a single missing instance or expected dependency if other series remain. To verify every dependency edge completely, maintain an expected-series inventory and check exact labels.

Zero traffic with counters exported at 0 differs from absent metric series. Dashboards should represent both cases.

## 7. Alerting tied to business impact

Do not use the same threshold for decorative UI data and refund-approval authorization sources. Thresholds must reflect deadlines, criticality, traffic, history, and accepted degradation behavior.

The Prometheus config example below is documentation, not a deployed configuration. Thresholds of 2%, 100 operations, and 10 minutes are illustrative only.

```yaml
groups:
  - name: business-dependency-health
    rules:
      - record: business_dependency:unusable_ratio5m
        expr: |
          sum by (dependency, operation) (
            rate(business_dependency_operations_total{
              job="refund-api",
              environment="prod",
              outcome=~"unavailable|indeterminate"
            }[5m])
          )
          /
          sum by (dependency, operation) (
            rate(business_dependency_operations_total{
              job="refund-api",
              environment="prod"
            }[5m])
          )

      - record: business_dependency:completed5m
        expr: |
          sum by (dependency, operation) (
            increase(business_dependency_operations_total{
              job="refund-api",
              environment="prod"
            }[5m])
          )

      - alert: BusinessDependencyDegraded
        expr: |
          (business_dependency:unusable_ratio5m > 0.02)
          and on (dependency, operation)
          (business_dependency:completed5m >= 100)
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Dependency is not providing enough usable results"

      - alert: BusinessSecurityGuardrailViolation
        expr: |
          sum by (workflow, control) (
            increase(business_security_guardrail_violations_total{
              job="refund-api",
              environment="prod"
            }[5m])
          ) > 0
        labels:
          severity: critical
        annotations:
          summary: "Business invariant violation detected"
```

The recording rules above pin one job and environment and keep only dependency/operation. Across multiple jobs or environments, preserve scope labels in recording rules and adjust alert matching accordingly to avoid mixing data. Values from `increase` are windowed estimates, not exact transaction tallies.

The minimum-traffic clause in the first alert avoids overreacting to tiny-sample ratios. It can also hide failures in low-volume flows, so supplement it with probes, state monitoring, and dedicated business signals. Never impose a 100-operation minimum on a confirmed authorization violation merely because availability rules use one.

Counter metrics can lose events between scrapes if processes stop or instrumentation fails to run. The guardrail alert above is an operational signal once data is collected; it does not guarantee catching every single violation. Critical events still require appropriate durable audits or detection.

In real systems, consider short and long windows, SLO targets, and acceptable degradation times. Avoid copying illustrative thresholds into universal security standards.

Google SRE distinguishes user-visible symptoms from internal signals that explain causes, using both external and internal observation. See [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/). In this lesson, dependency error rates help find causes; stalled commands, out-of-policy fallbacks, or reconciliation backlogs show impacts needing action.

## 8. Preserving controls when dependencies degrade

### 8.1. Metrics are not an authorization source

A green dashboard is not grounds to permit an action. Authorization must still be verified against the exact actor, object, tenant, action, and relevant version. Metrics can lag, miss scrapes, or aggregate across the wrong scope.

Never build logic like "if error rate is below threshold, skip missing checks." Proceeding or halting must rest on actual results and degradation policy enforced directly in the processing path.

| Observed state | Interpretation | Behavior to uphold |
|---|---|---|
| Primary healthy, valid data | Grounds to use result | Still enforce authorization, state, and invariants |
| Primary failing, cache permitted and still valid | System serving in defined degraded mode | Record cache source, check scope and validity on every use |
| No valid authorization result | Insufficient basis for change requiring that permission | Do not apply change; never fail open |
| External effect undetermined | Requires reconciliation, does not mean it did not occur | Keep command and provider keys stable, do not grant duplicate benefits |
| Telemetry unknown | Lost observability in that scope | Restore observability; never infer dependency health or disable controls |

Authorization caches must key by full scope and obey validity contracts aligned with revocation mechanisms. High cache hit rates do not prove safety; a cross-object cache hit is both fast and dangerous.

If policy changes between fetching a decision and committing, protect that gap—such as checking revisions in write conditions or enforcing a designed validity contract. Fresh timestamps and success metrics do not solve time-of-check to time-of-use races.

### 8.2. Circuit breakers and retries do not replace policy

Circuit breakers stop repeatedly calling a failing source; they do not decide what users are permitted to do. When a breaker opens, attempt metrics may drop to 0 while operations still fail. Count blocked operations and track breaker state accordingly.

Retries must stay within deadlines and load limits. Concurrent retry storms can multiply attempts, exhaust pools, and slow down all other requests. Distinguish eventual operation success rates from the cost paid to achieve them.

For side-effecting operations, do not retry merely because timeouts or error metrics rise. Maintain an idempotency contract with the provider, stable command content, durable state, and reconciliation. Reusing a key while changing amount or target is no longer a valid retry of the same command.

If the idempotency store fails, never swap in an in-memory map and assume deduplication still holds across multiple instances and restarts.

### 8.3. Reconciling indeterminate states

A refund command may have been executed by the provider while the response was lost. Keep a state like `PENDING_RECONCILIATION` per design rather than immediately flipping to "not refunded" and issuing a new command.

Signals to track include:

- Number of unique commands awaiting reconciliation.
- Age of the oldest pending command and age distribution if needed.
- Rate of newly entering and resolved indeterminate cases.
- Reconciliation outcomes: confirmed success, confirmed no effect, or still unknown.
- Invariant violations detected from business ledgers or provider data, such as over-refunds or duplicate effects.

HTTP 202 can only represent request acceptance per the API contract. Never increment a "refund succeeded" counter when you only have evidence the provider accepted the request.

## 9. Instrumentation example in a Java application

The example below is **Java-syntax pseudocode** for reading an authorization decision without external side effects. `ObservedDependency`, `Deadline`, and helpers are illustrative concepts, not APIs of a specific library.

```java
PolicyDecision loadApprovalDecision(
        PolicyQuery query,
        TrustedContext ctx,
        Deadline deadline
) {
    try (ObservedDependency observation =
            telemetry.start("policy", "authorize_refund")) {
        try {
            // Helper manages attempts, deadline, bounded retries,
            // and validates schema, subject, tenant, action, revision, and validity.
            PolicyDecision decision =
                    primary.readValidatedWithinBudget(query, ctx, deadline);

            // Both valid ALLOW and DENY are usable.
            observation.complete("usable", "primary");
            return decision;
        } catch (DependencyReadFailure failure) {
            // Catch only classified dependency read failures.
            // Never catch AccessDenied and try an alternate grant path.
            if (fallbackPolicy.mayUseCache(query.action(), failure.code())) {
                PolicyDecision cached = cache.findExactScope(query, ctx);

                if (cached != null) {
                    Validation validation =
                            validator.check(cached, query, ctx, deadline);

                    if (validation.isUsable()) {
                        observation.fallback("cache", "accepted");
                        observation.complete("usable", "cache");
                        return cached;
                    }

                    observation.invalidCandidate(validation.reasonCode());
                }

                observation.fallback("cache", "rejected");
            }

            observation.complete("unavailable", "none");
            throw new DependencyUnavailable(failure);
        }
    }
}
```

The helper contracts in this example must be explicit:

1. `telemetry.start` increments inflight; `close` always decrements inflight in a running process and records duration via a monotonic clock.
2. Each observation has a single final outcome. Calling `complete` across branches must never increment counters multiple times.
3. If the read ends in an unmapped exception, the helper finalizes an unusable outcome per the read contract while rethrowing the original exception to the caller.
4. The primary-source helper owns attempt and primary-response invalid-data counters; the cache branch records only invalid-data for cache candidates. Avoid double-counting one failure across two layers.
5. `validator.check` verifies deadline, actor/subject, tenant, object/action, revision, and policy validity. Having a cache entry does not equal having a usable result.
6. `fallbackPolicy` is server-controlled; requests must never toggle fallback or extend validity limits.
7. Instrumentation must never turn business failures into successes, swallow denial decisions, or create an authorization bypass when exporters fail.

After receiving a `PolicyDecision`, the caller must still enforce it. Returning a valid `DENY` disallows proceeding with case approval. If `ALLOW`, the system still needs state machine checks, version checks, and transactions for the mutation step.

Operation metrics here stop when a policy result or lack of usable result is determined. They do not assert the case was approved or the subsequent transaction committed. Separate workflow metrics and audits are required for those effects.

Do not apply this read-only `unavailable` finalization to every payment command: if external side effects may have occurred, exceptions may need `indeterminate` classification and routing into reconciliation.

Metric recording errors should follow the telemetry library's contract so they neither overwrite business outcomes nor skip permission checks. Telemetry loss needs an independent signal. Mandatory audit policies, if present, are a separate responsibility and should not be folded into metric exporter behavior.

## 10. Dashboards and investigation sequence

### 10.1. Organizing dashboards around questions

A useful dashboard can organize parallel groups:

| Group | Metrics to inspect | Question supported |
|---|---|---|
| Scope and telemetry | Job, environment, region, scrape health, expected-series | Are we looking in the right place and still receiving data? |
| Business impact | Delayed commands, reconciliation backlog, guardrails | How are users and invariants affected? |
| Result availability | Operation volume, usable/unavailable/indeterminate | Are usable results being delivered? |
| Primary source | Attempts by outcome, timeouts, breakers | Where is the primary source failing? |
| Wait cost | p95/p99 by outcome, inflight, pools, and queues | Is there congestion or retry amplification? |
| Degraded mode | Fallback accepted/rejected, result source, refresh age | Which path is the system relying on to keep serving? |
| Data correctness | Invalid-data by reason, expired-policy usage | Is HTTP success masking bad data? |

Do not collapse all dependencies and operations into a single ratio. Healthy catalog reads can hide a small number of payment operations losing control. Likewise, do not average one-hot circuit breaker states and present that as the probability a transaction will succeed.

### 10.2. Combining caller-side metrics with appropriate probes

Caller-side metrics reflect the application's real path—including DNS, network, pools, credentials, deadlines, and validators. A dependency reporting itself healthy does not guarantee callers can use it. Comparing both sides helps isolate fault boundaries.

External probes can supplement checks along a safe read path using controlled test data. An authorization probe hitting only a liveness endpoint does not prove object-level authorization works.

Probes can verify both allowed and denied decisions on defined test resources. Probes need distinct source labels or separate synthetic paths so they do not artificially inflate real-traffic success rates.

Do not periodically generate real payments or real benefits just to keep a chart green. For side-effecting flows, use environments or verification methods designed for that purpose, with proper idempotency and cleanup controls.

Degraded dependencies also do not automatically mean application processes should restart. Tying every external failure to liveness probes can trigger restart loops and wipe valid caches. Readiness, load shedding, and degraded responses must fit the instance's role and serving policy.

### 10.3. Sequence for handling an alert

Example alert for rising policy errors:

1. Identify environment, region, operation, and timestamp; check scrape health and expected metric series.
2. Inspect unusable operation ratios alongside counts, inflight, and deadlines to tell completion errors apart from hung requests.
3. Compare attempts, timeouts, breakers, result sources, and snapshot age. If primary fails while cache remains usable, check remaining validity window per contract.
4. Inspect data errors like wrong tenant, missing revision, or expiration. These may need security handling, not just network triage.
5. Inspect guardrails and affected commands via access-controlled audits/traces. Use metrics only to narrow scope; never infer transaction identities from aggregate ratios.
6. Restore the source or apply defined degraded modes; never fix an alert by failing open or extending permission validity outside policy.
7. After recovery, verify fresh data, reconciliation backlogs, fallback levels, and business outcomes. A healthy primary does not prove older commands were resolved.

For payment timeouts, reconciliation is central: keep commands stable, query provider sources per contract, and transition states only with sufficient evidence. Never "fix" error rates by recording success before confirmation.

## 11. Testing metric usefulness and safety

The table below describes test criteria for a real implementation. Examples in this document have not been executed against a concrete application.

| Scenario | Business behavior to preserve | Signal to verify |
|---|---|---|
| Policy returns valid DENY | No unauthorized modification allowed | Operation `usable`; separate authorization-denial metric if present |
| Policy returns HTTP 200 with wrong tenant or object | Decision not used | Invalid-data has bounded reason; primary `usable` not recorded |
| Policy response expired | HTTP 200 not treated as grounds to grant permission | Invalid-data increments; fallback evaluated strictly by policy |
| Primary times out, cache matches scope and permitted | Cache used only after validation | Attempt `timeout`; fallback `accepted`; operation `usable/cache` |
| Primary times out, cache expired | No skipping checks or extending validity arbitrarily | Fallback `rejected`; operation `unavailable/none` |
| Circuit breaker open | No unnecessary attempts sent, controls remain intact | Operation finalized; breaker `open`; attempts can be 0 |
| Two retries then success | Does not distort command counts | Multiple attempts, one operation; duration covers entire elapsed time |
| Request hangs or cancelled | Does not hold resources indefinitely | Deadline/cancellation handled; inflight decrements on finish |
| Payment times out after possibly being sent | No uncontrolled new command issued | `indeterminate`; `pending_reconciliation` persisted durably |
| Restart with commands still undetermined | Do not forget those commands | Pending gauge restores cleanly; waiting age does not reset |
| Zero real traffic | Do not conclude healthy from ratio alone | Zero counters, no-sample state, probes, or other signals |
| Exporter/scrape failure | Never turn authorization decisions into allows | Telemetry alert; missing data not confused with 0 errors |
| One region fails, others healthy | Do not mask local failure via aggregation | Per-region queries detect exact scope |
| Client sends highly diverse IDs/URLs/exceptions | No unbounded labels or secret leaks | Label set remains bounded, detailed data stays in proper channel |
| Idempotency store lost | Do not create duplicate effects to keep serving | Dependency unusable and workflow impact signals appear |
| Fallback observed skipping permission check | Do not treat as ordinary availability degradation | Guardrail and durable evidence per design |
| Primary recovers | Do not assume backlog cleared | Fresh counters recover while pending, cache, and refresh are checked separately |

Instrumentation tests must verify exact counter increment sites, per-metric owners, labels, deadlines, and exception paths. Alert tests must cover counter resets, missing numerators, zero denominators, disappearing targets, single missing instances, and low traffic.

Do not write just one test asserting an `increment` function was called. The goal is that when the system degrades or is abused, metrics cleanly separate dependency failures, legitimate denials, and invariant violations.

## 12. Design mistakes to avoid

| Mistake | Consequence |
|---|---|
| Monitoring only dependency `/health` | Misses bad credentials, caller-side timeouts, or semantically invalid data |
| Treating every HTTP 2xx as business success | Accepts expired policies or confuses intake with completed effects |
| Counting valid DENY as dependency failure | Creates pressure to loosen permissions to make charts look green |
| Looking only at post-retry/fallback outcomes | Hides primary degradation and load-amplification costs |
| Adding attempts and operations together | Corrupts denominators and business execution counts |
| Replacing missing data with 0 in every query | Destroys ability to distinguish quiet periods, missing instrumentation, and lost scrapes |
| Using cluster-wide refresh timestamp to assume all caches are fresh | Hides instances or entries serving stale data |
| Auto-disabling security checks on bad metrics | Turns dependency outages into authorization bypass paths |
| Using metrics as a transaction ledger | Lacks durability and detail to prove individual effects |
| Putting all business IDs in labels | Inflates cardinality, cost, and data exposure risk |

A dependency health metric set is valuable when it tells operators which dependency is degrading, which results remain trustworthy, which flows are impacted, and which invariants need verification. Final protection must still live in the execution path: object-level authorization, version and state checks, transactions, idempotency, and reconciliation for undetermined effects.
