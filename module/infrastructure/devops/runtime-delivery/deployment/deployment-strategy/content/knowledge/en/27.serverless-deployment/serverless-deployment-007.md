# Observing Error Rates and Processing Duration by Version or Caller Group

In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, serverless enables releasing new function versions without managing servers manually. However, publishing a function version or updating an alias does not prove a release is safe. Operations teams need to know which version actually processed invocations, which caller groups are affected, how error rates change, and whether processing duration increases in the tail of the distribution.

Aggregated function-level observability can mask errors that appear only on the new version or a specific caller group. For example, a candidate receiving only 5% of invocations may cause timeouts for a partner group sending large payloads; the overall error rate may still appear low. Conversely, a sudden traffic surge from one caller group can raise average latency even though individual versions did not change.

This lesson guides building telemetry to analyze **by executed version** and **by caller group**. Learners will distinguish application errors from platform errors, measure error rates and latency with accurate denominators, recognize cold starts/throttling/retries, control label cardinality, compare stable and candidate under identical conditions, and use the results to decide whether to continue, hold, stop, or roll back a serverless rollout.

## 1. Observability Goals and Analytical Dimensions

A release-oriented serverless dashboard should answer:

1. Which version actually processed the request or event?
2. What is each version's error rate, based on how many requests/invocations?
3. Which caller group, route, region, or trigger type are errors concentrated in?
4. How do p50/p95/p99 durations change between stable and candidate?
5. Is latency growth coming from cold starts, handler code, queue wait, downstream dependencies, or the gateway?
6. Is there throttling, concurrency saturation, retries, or event backlogs?
7. Is the data fresh enough, properly labeled, and large enough in sample size to make a decision?

Core dimensions to include:

| Dimension | Meaning | Example |
|---|---|---|
| `function` | Function/service name | `checkout-authorizer` |
| `executed_version` | Version that actually processed the invocation | `41`, `42` |
| `alias` / `release_channel` | Alias or release channel invoked | `prod`, `candidate` |
| `caller_group` | Normalized caller group | `web`, `mobile`, `partner`, `internal` |
| `trigger_type` | Invocation source | `http`, `queue`, `schedule`, `stream` |
| `route` / `operation` | Business operation group | `/checkout`, `authorize_payment` |
| `region` | Deployment region | `region-a`, `region-b` |
| `environment` | Environment | `production`, `staging` |

Not every metric needs every dimension. Add a dimension only when it answers an operational question; avoid putting individual user, request, or payload identifiers into metric labels.

## 2. Distinguishing Function, Version, Alias, and Caller Group

### 2.1. Function and Published Version

A function is the unit of logic execution. A published version typically represents an immutable snapshot of code and select configuration at publish time. During releases, teams can keep the old version as stable and create a new version as candidate.

A published version does not mean it is receiving traffic. Multiple versions can exist while only one is invoked directly or pointed to by an alias.

### 2.2. Alias and Weighted Routing

An alias is a stable name called by clients, such as `prod`. An alias can point to a single version or distribute a share of invocations to an additional version if the platform supports weighted routing.

Example:

- Alias `prod` points primarily to version `41`.
- Candidate version `42` receives 5% of invocations via weighted routing.
- When guardrails pass, increase candidate share per checkpoint.

Do not infer which version processed a request solely from the current alias target. The alias may change after a request was routed; some platforms record the executing version in the invocation context or a metric dimension. Persist the **executed version** at execution time.

### 2.3. Caller Group

A caller group is a group of callers identified via trusted attributes with a bounded number of groups, such as:

- `web`, `ios`, `android`.
- `partner`, `internal-service`, `batch-worker`.
- `free-tier`, `business-tier`, `enterprise-tier` if this classification aligns with policy.
- API operation groups or registered integration types.

Caller groups should not be taken directly from arbitrary unauthenticated client-supplied headers. Map them from registered API keys/clients, authorizers, service identities, or gateway-verified metadata. For async events, normalized `producer_group` or `source_service` labels can be used.

Never use `user_id`, email, phone number, session ID, access token, or customer ID as a metric label. When investigating a specific request, use access-controlled logs/traces with appropriate retention.

## 3. Distinguishing Error Types in Serverless

Not all invocation errors share the same cause or remediation:

| Error Type | Examples | Operational Meaning |
|---|---|---|
| Handler/application error | Unhandled exception, validation failure, dependency error response | Code or business logic failed to complete the invocation as expected |
| Timeout | Handler exceeded execution timeout or downstream call timed out | Could stem from code, dependencies, payloads, cold starts, or timeout config |
| Initialization error | Module import, extension, or init hook failure | Function failed to finish initializing the execution environment |
| Platform/runtime error | Runtime crash, execution environment error | May involve runtime, package, extension, or platform issues |
| Throttle | Execution capacity denied due to concurrency/quotas | Invocation rejected or retried depending on trigger |
| Resource exhaustion | Memory limit, out-of-memory, file descriptors, or ephemeral storage | Resource sizing or workload mismatch |
| Dependency error | Database, API, DNS, secret manager, or broker failure | Function may be healthy yet unable to complete business work |
| Retry/duplicate effect | Event redelivered after error or timeout | One event may spawn multiple invocations; needs idempotency |
| Mapping/batch failure | One record fails batch/stream processing | Can trigger retries or block shard/partition progress |

Keep both normalized `error_class` and `error_code`. Never use full exception messages as labels because free-form text can leak sensitive data and blow up cardinality.

### 3.1. Handler Errors vs. Platform Errors

For synchronous invocations, distinguish requests rejected before the handler runs from errors returned by the handler. For asynchronous invocations, an event may enqueue successfully yet fail during subsequent processing; the original producer request does not necessarily receive the processing error.

Some platforms report `Errors` per failed invocation, though metric definitions and retry counting vary by trigger. Reconcile provider metrics against application outcomes. Never treat `Throttles = 0` as proof the handler has no errors, and never treat handler success as proof the event was processed correctly for business rules.

### 3.2. Throttling Differs from Application Errors

Throttling usually occurs before or outside handler code. Counting only in-application exceptions causes dashboards to miss unexecuted invocations. Track separately:

- Throttle counts and throttle rate over request/invocation attempts.
- Concurrent executions and reserved/provisioned concurrency usage.
- Queue age, event age, or retry counts for async triggers.
- Wait/retry time and final caller-facing request failure rates.

## 4. Defining Error Rates and Choosing the Right Denominator

Error rates are meaningful only when numerator and denominator are consistently defined.

### 4.1. Invocation Error Rate

\[
InvocationErrorRate=\frac{FailedInvocations}{TotalInvocations}\times100\%
\]

Where `FailedInvocations` is failed invocations per platform semantics and `TotalInvocations` is total invocations counted in the same window and function/version/trigger scope.

Always display both the error count and total invocations. For example, `2/40 = 5%` differs greatly in confidence from `200/4,000 = 5%` despite identical ratios.

### 4.2. Caller Request Failure Rate

For HTTP/APIs, error rates on the caller side can be computed over requests seen by clients:

\[
RequestFailureRate=\frac{FailedClientRequests}{EligibleClientRequests}\times100\%
\]

This metric can diverge from invocation error rate due to gateway retries, function retries, cache hits, requests rejected before reaching the function, or single requests spawning multiple invocations.

### 4.3. Event Processing Failure Rate

For queues/streams/schedules, distinguish invocation attempts from events that ultimately fail processing:

\[
EventFailureRate=\frac{UniqueEventsNotCompleted}{UniqueEventsAccepted}\times100\%
\]

If an event retries 3 times and succeeds, invocation attempts record 2 failures while the event itself is not a failed event. If events are delivered multiple times, event IDs and idempotency are needed so one business event is not counted multiple times.

### 4.4. Splitting Errors by Type

Do not collapse everything into a single error rate. Dashboards should include `application_error_rate`, `timeout_rate`, `throttle_rate`, `init_error_rate`, `platform_error_rate`, `dependency_error_rate`, and `event_final_failure_rate` for async triggers.

Categories can overlap if one invocation both times out and logs a dependency error. A taxonomy must specify which primary category gets assigned and where secondary causes are stored.

## 5. Measuring Processing Duration Meaningfully

Serverless involves multiple latency milestones. Looking solely at handler duration misses cold starts, queue waits, and gateway overhead.

| Duration | What It Measures | When Useful |
|---|---|---|
| Client end-to-end latency | From caller sending request to receiving result | Measuring caller experience |
| Gateway/integration latency | Time gateway spends processing and waiting for function/backend | Separating gateway from function |
| Invocation duration | Time function spends processing an invocation per provider definition | Comparing code performance |
| Initialization/cold-start duration | Time initializing execution environment/runtime/package | Analyzing cold starts |
| Queue/event age | Time an event waits before processing starts | Analyzing async/stream backlogs |
| Downstream latency | Time spent calling databases/APIs/brokers | Pinpointing dependency bottlenecks |

Some platforms report `Duration` separately from initialization; some APM tools measure init or end-to-end time combined. Document metric definitions explicitly and verify provider semantics before comparing.

### 5.1. Percentiles Matter More Than Averages

Latency typically follows a right-skewed distribution: most requests are fast while some are very slow. Averages hide the tail.

- p50: typical experience of requests at the middle of the distribution.
- p95: 5% of requests are slower than this threshold.
- p99: 1% of requests are slower than this threshold.
- max: sensitive to single outliers; useful for investigation but not representative of trends.

When comparing stable and candidate, display p50/p95/p99 alongside sample counts and histograms. Never average per-instance p99 values to compute service-wide p99; when using histograms, merge buckets first and then compute percentiles over the combined distribution.

### 5.2. Separating Cold Starts from Warm Invocations

Cold starts can include allocating execution environments, runtime initialization, loading packages/extensions, and init code. A candidate might improve warm handler duration while worsening p95 cold starts, raising client latency.

Separately track cold-start count/rate, initialization duration, warm invocation duration, client end-to-end latency, provisioned concurrency utilization/spillover, and runtime restore duration if supported.

Do not infer cold starts solely from high duration; slow downstream services or throttling also prolong requests. Correlate init logs/traces, concurrency, and downstream spans to identify causes.

## 6. Attaching Executed Version and Caller Group Properly

A request hitting alias `prod` can route to either stable or candidate. If logs only capture the alias, the team does not know which version ran.

Record the alias/channel called by the caller, the actual version that handled the invocation, release/build ID, region/environment, trigger type, and verified caller group. Use request IDs/trace IDs only in logs/traces, not as metric labels.

In AWS Lambda, version context or the `ExecutedVersion` metric dimension can break down executing versions; other platforms offer equivalent fields or require instrumentation. Always verify this dimension is present on active metrics.

Caller groups should be assigned at the gateway/authorizer or service identity layer. For instance, registered API keys map to `partner`, authenticated OIDC clients map to `mobile`, and workload identities map to `internal-service`. Never trust unverified client-set headers directly.

### 6.1. Controlling Cardinality and Privacy

Metric labels should have bounded value sets. Use `caller_group=partner` rather than `caller_id=partner-19384` if there are tens of thousands of callers. Avoid user IDs, emails, individual tenant IDs, request IDs, trace IDs, session IDs, full URLs, exception messages, arbitrary payloads, tokens, and secrets.

Detailed context belongs in logs/traces with appropriate access controls, redaction, and retention. Use exemplars or trace links to drill down from aggregate metrics to diagnostic samples where supported.

## 7. Comparing by Version and Caller Group

A baseline breakdown table should include two primary dimensions:

| Version | Caller Group | Invocations | Errors | Error Rate | p95 Duration | Cold-Start Rate |
|---|---|---:|---:|---:|---:|---:|
| 41 (stable) | web | 12,000 | 24 | 0.20% | 180 ms | 1.2% |
| 42 (candidate) | web | 650 | 4 | 0.62% | 205 ms | 4.5% |
| 41 (stable) | partner | 2,000 | 10 | 0.50% | 420 ms | 1.0% |
| 42 (candidate) | partner | 110 | 8 | 7.27% | 1,100 ms | 5.0% |

The candidate shows clear degradation for the `partner` group: both error rate and p95 jumped. Looking only at aggregate function metrics would let high-volume `web` traffic obscure the impact on `partner`.

To compare fairly, keep the same caller group, route/operation, region, trigger type, and time window. Inspect payload size/workload classes if they have significant effects; display both aggregate and stratified results.

### 7.1. Avoiding Simpson's Paradox

If stable receives most requests from fast `web` traffic while candidate happens to receive more from slow `partner` traffic, aggregate numbers can make candidate appear slower even if candidate is faster within every individual group. The reverse can also occur.

Always inspect function-wide aggregates, per-caller-group, per-route/operation, and per-region breakdowns when needed, along with each group's traffic share per version. If aggregate and stratified conclusions contradict, identify which group shifted traffic mix before promoting.

## 8. Metrics, Logs, and Traces to Collect

### 8.1. Minimum Metrics

| Illustrative Metric | Suggested Labels | Purpose |
|---|---|---|
| `serverless_invocations_total` | function, executed_version, caller_group, trigger_type, region | Invocation denominator |
| `serverless_errors_total` | function, executed_version, error_class, caller_group, region | Count failed invocations |
| `serverless_duration_seconds_bucket` | function, executed_version, caller_group, route, le | Duration histogram |
| `serverless_throttles_total` | function, region, alias if applicable | Detect throttling |
| `serverless_cold_starts_total` | function, executed_version, runtime, region | Count cold starts |
| `serverless_init_duration_seconds` | function, executed_version, runtime | Analyze startup |
| `serverless_concurrent_executions` | function, region, version if provider supports | Monitor concurrency |
| `serverless_event_age_seconds` | function, trigger_type, source_group, region | Async/stream delay |
| `serverless_retries_total` | function, executed_version, trigger_type, error_class | Track retries |
| `serverless_events_dropped_total` | function, trigger_type, region | Detect dropped events |

These are illustrative Prometheus-style metric names, not mandatory names across cloud providers. When using native metrics, document the mapping between provider metrics and internal definitions.

### 8.2. Structured Logs

```json
{
  "timestamp": "2026-11-30T10:15:22.481Z",
  "function": "checkout-authorizer",
  "executed_version": "42",
  "alias": "prod",
  "release_id": "rel-checkout-20261130-0042",
  "caller_group": "partner",
  "trigger_type": "http",
  "route": "/checkout/authorize",
  "region": "region-a",
  "outcome": "error",
  "error_class": "dependency_timeout",
  "duration_ms": 1100,
  "cold_start": false,
  "trace_id": "trace-id-from-tracing-system"
}
```

Never log access tokens, API keys, sensitive payloads, or unnecessary personal data. Trace IDs are for trace lookup, not metric labels.

### 8.3. Traces and Downstream Dependencies

Traces decompose end-to-end latency into API gateway, queue wait/event source polling, function invocation/init, database/cache/broker/external API, and retries/compensation. For async triggers, pass trace context in message metadata per system conventions.

Trace sampling can miss successful requests or rare errors. Use full metrics as the basis for rates; use error/high-latency biased trace sampling for investigation. Never compute error rates from sampled trace counts.

## 9. Sample Analytical Queries

The PromQL examples below use illustrative metric names. Substitute your actual metrics and verify exporter semantics before production use.

### 9.1. Invocation Error Rate by Version and Caller Group

```promql
sum by (executed_version, caller_group) (rate(serverless_errors_total[5m]))
/
sum by (executed_version, caller_group) (rate(serverless_invocations_total[5m]))
```

If a group has no invocations in the window, the denominator is 0 or the series is absent; dashboards must display `no data` rather than rendering a 0% error rate.

### 9.2. p95 Duration by Version and Caller Group

```promql
histogram_quantile(
  0.95,
  sum by (le, executed_version, caller_group) (
    rate(serverless_duration_seconds_bucket[5m])
  )
)
```

Compute p99 similarly by changing `0.95` to `0.99`. Interpret percentiles only when observation counts are adequate and histogram buckets have suitable resolution.

### 9.3. Throttle Rate

```promql
sum by (function, region) (rate(serverless_throttles_total[5m]))
```

To obtain throttle rates relative to request attempts, you need an appropriate denominator from the gateway or trigger. Do not divide throttle counts by invocation counts if the two metrics count different event types without verified semantics.

### 9.4. Comparing Candidate vs. Stable

Build dashboard panels sharing the same time window and caller group for both versions. You can display deltas:

\[
ErrorRateDelta=ErrorRate_{candidate}-ErrorRate_{stable}
\]

\[
LatencyRegression=\frac{p95_{candidate}-p95_{stable}}{p95_{stable}}\times100\%
\]

When baseline p95 is near 0 or sample sizes are tiny, percentage regression can be unstable; display both absolute differences and raw values.

## 10. Serverless-Specifics: Concurrency, Cold Starts, and Retries

### 10.1. Concurrency and Throttling

Serverless platforms can cap concurrency by function, account, region, or provisioned/reserved allocation. A new candidate can raise memory/CPU demand, processing time, or concurrent executions.

Monitor concurrent executions and quota utilization, throttles by function/region, duration alongside concurrency, provisioned concurrency utilization/spillover if used, and downstream connection counts/rate limits.

Raising concurrency can shrink queue waits yet overload databases or downstream services. Place guardrails on both functions and dependencies.

### 10.2. Cold Starts and Provisioned Concurrency

Cold starts vary by runtime, package size, dependency initialization, memory, extensions, and region. A candidate adding libraries or init code can worsen cold starts even if warm duration stays flat.

When using provisioned concurrency, track provisioned environment count, utilization, spillover, and remaining cold-start rate. Provisioned concurrency changes capacity/cost; do not treat it as a substitute for optimizing code or dependency startup.

### 10.3. Retries and At-Least-Once Delivery

With async invocations or event source mappings, errors can trigger retries. One event can produce multiple invocation attempts; if a handler executes side effects before timing out, retries can create duplicates.

Design handlers to be idempotent using event IDs/operation keys, persist processing state, and verify side effects. For batches/streams, consider partial batch responses, bisect batches, retry policies, visibility timeouts, checkpoints, and dead-letter/on-failure destinations per platform.

Separately observe invocation attempts, unique events accepted, unique events completed, retry attempts/age, events sent to DLQ, and event age/iterator age. Never use invocation count as completed business event count when triggers retry or batch.

## 11. Designing Canaries by Version and Caller Group

A serverless canary can use weighted aliases, API gateway routing rules, stage/route versions, or platform traffic-splitting mechanisms. The goal is bounding candidate exposure and evaluating quality before expanding.

Workflow:

1. Publish an immutable version and store artifact/build metadata.
2. Verify metrics/logs/traces record executed version and caller group.
3. Capture stable baselines by route, region, trigger, and caller group.
4. Configure the candidate for a small share; record desired weight and observed invocation share.
5. Wait for sufficient data window, freshness, and sample size.
6. Compare error rate, p95/p99, cold starts, throttles, event age, and business outcomes per group.
7. Promote, Hold, or Abort per defined guardrails.
8. After each weight increase, run a fresh analysis; never reuse old results for a different traffic mix.

Illustrative alias configuration following AWS Lambda's model:

```json
{
  "FunctionVersion": "41",
  "RoutingConfig": {
    "AdditionalVersionWeights": {
      "42": 0.05
    }
  }
}
```

In this example, version 41 is primary and version 42 receives an additional 5% weight. This is desired routing configuration; measure actual invocations by executed version to verify observed exposure. Other platforms use different alias/traffic-split models.

### 11.1. Weighted Alias Is Not Exact Exposure

Setting a 5% candidate alias weight does not guarantee every caller group sends exactly 5% of invocations to the candidate. With low traffic, random variance can be large; retries, sticky routing, or per-client rules can also skew observed ratios from configuration.

Record desired candidate weight, observed invocation counts/shares by executed version, and observed shares by caller group/region/route. If the `partner` group sees only 20 invocations in the window, weighted routing may not accumulate enough candidate samples to evaluate. Never declare the candidate safe for `partner` solely because `web` accumulated thousands of samples.

### 11.2. Routing Candidates by Cohort

If testing fixed caller groups, you need deterministic, traceable routing—for example, grouping by registered client or normalized cohort key. Keep assignments stable during the test window so callers do not bounce between stable and candidate and introduce noise.

Never put raw personal identifiers directly into metric labels. You can use low-cardinality cohort codes or assignment IDs in logs/experiment stores with proper access control.

## 12. Sample Size and Conclusion Confidence

Error rates fluctuate sharply with small denominators. One error in 20 invocations is 5%; one error in 2,000 invocations is 0.05%. Dashboards must display numerator and denominator alongside ratios.

For binary proportions, display appropriate confidence intervals such as Wilson intervals, especially when error counts are low or rates near 0. Never conclude "0 errors means zero risk"; if zero errors appear in `n` samples, the approximate 95% upper bound by the rule of three is:

\[
p_{upper}\approx\frac{3}{n}
\]

For p95/p99 latency, sufficient tail observations are needed. Estimate tail samples:

\[
TailSamples\approx n\times(1-q)
\]

Where `q` is the percentile as a proportion, e.g., `q=0.99` for p99. With 100 invocations, p99 effectively hinges on a single observation and is highly unstable.

Never increase candidate weight merely to hit sample size if serious error signals already appear. Hold current traffic or abort per hard guardrails; protecting users outweighs finishing a measurement.

## 13. Quality Gates and Rollout Decisions

Before promoting a serverless candidate, evaluate four layers:

| Gate | Example Criteria | If Failed |
|---|---|---|
| Error | Error rate, timeouts, throttles, and dependency failures within thresholds | Hold or Abort depending on hard/soft thresholds |
| Latency | p95/p99 and end-to-end latency do not regress beyond limits | Hold, investigate cold starts/downstream, or Abort |
| Data quality | Version/caller labels complete, freshness met, samples sufficient | Insufficient Data; never treat as Pass |
| Business | Completed transactions, duplicates, reconciliation, or conversions pass | Stop promotion; handle business and data state |

Example decision states:

- **PROMOTE:** guardrails pass, data quality passes, and samples are sufficient across critical caller groups.
- **HOLD:** data is still arriving slowly, samples are insufficient, or one group needs more observation; keep current exposure.
- **PAUSE:** metric pipeline or attribution is broken, making reliable comparison impossible.
- **ABORT:** hard error/latency/business guardrails breached or data/security risk detected.

Do not enforce a single global threshold if caller groups have different SLOs. For example, internal batch jobs can tolerate higher latency than synchronous APIs; a partner payment route may require stricter hard guardrails than a regular read route.

## 14. Recommended Dashboards and Alerts

Dashboards should provide filters for function, executed version, caller group, alias, trigger type, route, region, and environment.

Key panels:

1. Invocations and observed traffic share by version.
2. Error count and error rate by version/caller group.
3. Error breakdown: handler, timeout, init, throttle, platform, dependency.
4. p50/p95/p99 invocation duration and client end-to-end latency.
5. Cold-start rate/init duration by version/runtime/region.
6. Concurrency, throttles, provisioned concurrency utilization, and spillover.
7. Retry counts, event age, DLQ/on-failure counts, and backlogs.
8. Business outcomes by caller group/route.
9. Data freshness, missing version/caller labels, and sample counts.
10. Candidate vs. stable deltas and Promote/Hold/Abort status.

Alerts should distinguish hard alerts (payment/data corruption, authorization failures, dropped events), SLO alerts (error budget burn, latency regressions), capacity alerts (concurrency near quota, spillover, downstream saturation), and data quality alerts (missing labels, stale telemetry, insufficient samples).

For low-traffic groups, use longer windows or alert on absolute error counts for severe failures. Never let minimum sample thresholds delay alerting on hard failures.

## 15. Practical Example: Candidate Fails on Partner Group

Suppose function `checkout-authorizer` has stable version `41` and candidate version `42`. Alias `prod` is configured with a 5% candidate weight in Region A. After 15 minutes, the dashboard displays:

| Version | Caller Group | Invocations | Errors | Error Rate | p95 Duration |
|---|---|---:|---:|---:|---:|
| 41 | web | 12,000 | 24 | 0.20% | 180 ms |
| 42 | web | 650 | 4 | 0.62% | 205 ms |
| 41 | partner | 2,000 | 10 | 0.50% | 420 ms |
| 42 | partner | 110 | 8 | 7.27% | 1,100 ms |

The candidate clearly regresses on `partner`. Yet 110 invocations is a small sample; the team must inspect the errors and payloads/routes before quantifying exact regression severity.

Handling procedure:

1. **Verify attribution:** check logs/context to confirm version 42 actually executed the candidate invocations and `caller_group=partner` was verified by the gateway.
2. **Check error taxonomy:** classify the 8 `partner` errors as timeouts, dependency errors, or handler exceptions; inspect traces and downstream spans.
3. **Inspect latency:** review p95 by operation and payload class; separate init/cold starts from warm handler duration.
4. **Check retries/side effects:** if the trigger retries, reconcile unique event/operation IDs and business state to avoid duplicates.
5. **Hold exposure:** do not increase candidate weight; if errors breach hard payment/auth guardrails, Abort immediately per runbook.
6. **Fix and test:** build a new candidate version, reproduce `partner` payloads/routes, and run regression tests.
7. **Re-canary:** roll out the fixed candidate at a small share, monitor `partner` and `web` separately, and promote only when error/latency/data quality all pass.

Looking solely at overall function error rate would let high-volume `web` traffic hide the `partner` outage. Tables segmented by version and caller group expose the exact impacted cohort.

## 16. Serverless Observability Checklist by Version and Caller Group

### Attribution and Data

- [ ] Record actual executed version, not just alias or current config version.
- [ ] Record release/build ID to tie versions back to artifacts.
- [ ] Caller group derived from trusted identity/registration.
- [ ] Include trigger type, route/operation, region, and environment as needed.
- [ ] Never use user ID, request ID, tokens, or free-form payloads as metric labels.
- [ ] Metrics/logs/traces share consistent schemas and timestamps.

### Error Rates and Latency

- [ ] Distinguish invocation errors, caller request failures, and final event failures.
- [ ] Display numerator/denominator alongside error rates.
- [ ] Separate handler, timeout, init, throttle, platform, and dependency errors.
- [ ] Display p50/p95/p99 alongside sample counts and histograms.
- [ ] Separate invocation duration, cold starts, queue age, and end-to-end latency.
- [ ] Compare stable/candidate within identical caller group, route, region, and time window.

### Serverless Capacity and Retries

- [ ] Monitor concurrency, throttles, provisioned concurrency, and downstream saturation.
- [ ] Monitor cold-start rates/init duration by version/runtime/region.
- [ ] Monitor retries, event age, backlogs, and DLQ/on-failure destinations.
- [ ] Handlers implement idempotency for triggers with retries/at-least-once delivery.
- [ ] Never confuse invocation attempts with unique business events.

### Release Decisions

- [ ] Candidate weight and observed exposure recorded separately.
- [ ] Quality gates include error, latency, data quality, and business criteria.
- [ ] Sample sizes and confidence checked for every critical caller group.
- [ ] Promote/Hold/Pause/Abort states and responsible owners/automation defined.
- [ ] Hard guardrails can halt rollouts even before sample minimums are met.
- [ ] Rollback/roll-forward runbooks and data/side-effect compatibility checks exist.

Observing error rates and processing duration by version or caller group catches regressions that function-wide averages hide. Tag the true executed version, classify callers at trust boundaries, define explicit denominators for each trigger type, and measure both execution duration and end-to-end experience. When comparing stable against candidate, stratify by caller group/route/region, display sample counts and freshness, and track cold starts, concurrency, throttles, and retries. Promote only when data is trustworthy and all critical caller groups stay inside guardrails.
