# Testing Counter Resets, Label Changes, and Replica Scaling

In **DEVOPS_ALERTING_STRATEGY**, alert rules often rely on counter metrics to calculate request rate, error ratio, and throughput. When applications restart, pods are replaced, labels change, or replica counts scale up or down, the set of time series Prometheus collects also changes. If rules do not handle these situations properly, dashboards and alerts can show false spikes, lose part of the traffic, generate multiple alert instances, or miss real incidents.

Testing should simulate at least three changes: **counter resets**, **label churn**, and **replica scaling**. The goal is to ensure calculations remain accurate when a process restarts, a new pod appears with different labels, or workload replica counts change during rollouts or HPA scaling.

## 1. Understanding Counters and Resets

A counter is a metric that only increases or stays constant during a process's lifetime. Examples include `http_requests_total`, `jobs_completed_total`, `payment_failures_total`, and `bytes_sent_total`.

A counter can drop back to 0 when a process restarts. This is a valid reset of a time series, not necessarily decreasing data or service recovery. When Prometheus observes a new value lower than the previous value, `rate()` and `increase()` can detect the counter reset and adjust the calculation.

| Timestamp | Counter | Interpretation |
|---|---:|---|
| 10:00 | 1,200 | Process is running |
| 10:01 | 1,260 | Increased by 60 requests |
| 10:02 | 1,310 | Increased by 50 requests |
| 10:03 | 0 | Process restarted, counter reset |
| 10:04 | 45 | New process handled 45 requests |
| 10:05 | 105 | New process handled 60 more requests |

If you take the raw difference between 1,310 and 0, you might misinterpret the counter as dropping by 1,310. If you treat 105 as total requests since the beginning, you lose the previous process's activity. You must use counter-aware functions per individual time series.

- `rate(counter[5m])` estimates the per-second average rate of increase over a 5-minute window, handling resets and extrapolation.
- `increase(counter[5m])` estimates the total increase over the window, also handling resets and extrapolation. Results can be fractional even though the counter increments by integers.
- `resets(counter[15m])` counts the number of resets detected in the window, useful for investigating abnormal restarts.

For counters, do not use `delta()` or subtract two raw values as if the metric were a gauge. `delta()` is for gauges; counters require `rate()` or `increase()` to handle resets.

## 2. Applying Rate Before Aggregating Across Replicas

A common PromQL mistake is summing counters across multiple pods first and then calculating the rate. This loses per-series reset information: when one pod resets, the summed counter can drop even though other pods keep increasing.

Calculate the rate per individual time series first, then aggregate:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total[5m])
)
```

Key rule: for multi-instance counters, apply `rate()` or `increase()` to each series before using `sum`, `avg`, or other aggregation operators.

Example calculating a service-level error ratio:

```promql
sum by (cluster, namespace, service, region) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (cluster, namespace, service, region) (
  rate(http_requests_total[5m])
)
```

Both sides must use the same label scope and the same window. Add a minimum traffic condition or handle zero denominators; do not let a ratio over a few requests trigger false pages.

## 3. Counter Reset vs. Label Change

Prometheus identifies a time series by its metric name and complete label set. When any label changes, it becomes a new time series. For example:

```text
http_requests_total{service="checkout",pod="checkout-abc"}
http_requests_total{service="checkout",pod="checkout-xyz"}
```

Two pods create two distinct series, even though both serve the same service. When the old pod is deleted and the new pod is created, the old series stops appearing and the new series begins with its own counter. This is not a single counter resetting; it is the lifecycle of two separate series.

Label changes can come from pod name/UID or IP changes, `version`/`revision` changes after deployments, `job`/`namespace`/`service` renames, or instrumentation/relabeling schema changes.

When labels change, the old series typically becomes stale after the target stops providing it; the new series needs enough samples for range functions like `rate()` to compute. During the transition period, queries may observe both old and new series within the historical window. This is a time series identity change, not a continuous single counter.

## 4. Avoiding Uncontrolled Label Churn and Cardinality

Labels should describe stable, operationally meaningful dimensions. Values that vary per request or have short lifetimes can generate huge numbers of series.

| Label | Usually Suitable? | Reason |
|---|---|---|
| `service` | Yes | Service identifier, useful for routing |
| `environment` | Yes | Distinguishes production/staging |
| `region` or `cluster` | Yes | Infrastructure scope needed for investigation |
| `namespace` | Yes | Relatively stable workload scope |
| `pod` or `instance` | Selectively | Useful for diagnosing replicas, but changes with scaling |
| `version` | Selectively | Useful for rollout analysis; must limit concurrent values |
| `request_id` | No | Nearly one value per request, massive cardinality |
| `user_id` or email | No | High cardinality and potentially sensitive data |
| Timestamp or random ID | No | Continuously creates new series with no stable aggregation value |

You do not necessarily have to remove `pod` from every metric. Per-pod metrics are necessary for diagnosing a failing replica. However, service-level alerts should aggregate over stable labels such as `cluster`, `namespace`, `service`, and `region` instead of creating a separate page per pod.

When renaming labels or schemas, treat it as a data change requiring a migration plan. Do not simultaneously change metric names, label keys, label values, and alert rules without compatibility testing.

## 5. How Does Scaling Replicas Up or Down Affect Metrics?

When a Deployment scales replicas from 3 to 8, the number of per-pod/instance series increases; each new pod starts its own counter; total request rate may rise; average request rate per pod may drop even if total traffic is unchanged. When scaling down, old series disappear from instant vectors, though range-window queries may still see old samples until the window slides past.

For service-level throughput, you usually want the sum of rates across replicas:

```promql
sum by (cluster, namespace, service, region) (
  rate(http_requests_total[5m])
)
```

For average load per pod, you can divide the total rate by the number of ready pods, but the denominator must share the same scope and reflect replicas that are truly Ready. Do not use desired replicas when pods are not ready or not yet scraped. Do not use `clamp_min` to mask zero available replicas; a zero available replicas alert is still essential.

## 6. Distinguishing Total Traffic, Per-Replica Traffic, and Error Ratio

| Measurement | Question | Aggregation Method |
|---|---|---|
| Total request rate | How many requests per second does the service receive? | `sum(rate(counter[window]))` by service |
| Request rate per replica | How many requests does an average replica handle? | Total rate divided by appropriate replica count, or analyzed per pod |
| Error ratio | What is the service's failing request ratio? | Total error rate divided by total request rate in the same scope |

Do not use the average of raw counters to compute service throughput. When traffic across replicas is uneven, `avg(rate(...))` by pod is the average across series, not total traffic, and can mask an overloaded replica. Use percentiles or max per pod to spot imbalances, while keeping service-level aggregates to evaluate overall impact.

Example error ratio:

```promql
sum by (service, region) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service, region) (
  rate(http_requests_total[5m])
)
```

As replicas increase, both numerator and denominator sum across all series with data. The ratio remains meaningful if all replicas use the same instrumentation and labels. If new pods emit a different metric version or lack labels, verify that numerator and denominator cover the same set of requests.

## 7. Testing Counter Reset Scenarios

Simulate a process restart while the service continues receiving traffic. Verify:

1. A counter dropping to 0 or a lower value is recognized as a series reset.
2. `rate()` and `increase()` do not produce negative spikes or false traffic drops.
3. Post-aggregation total rate still reflects the activity of remaining replicas.
4. Restart count or process start time is used for diagnosis without mistaking a single reset for a user-facing incident.
5. Alerts do not flap between firing and resolved merely due to counter resets.

Investigation query:

```promql
resets(http_requests_total{service="checkout"}[15m])
```

Counting resets per service:

```promql
sum by (service, region) (
  resets(http_requests_total[15m])
)
```

A single reset can be the normal outcome of a rollout. Alert only when restart/reset frequency exceeds expected limits or coincides with impact such as pod crash loops, rising request errors, or capacity degradation. `resets()` is a diagnostic signal; it does not by itself tell you why a restart occurred.

## 8. Testing Label Changes During a Rollout

Label changes must be tested like schema changes:

- Deploy a new version with added or modified labels.
- Run old and new version pods concurrently during a rolling update.
- Verify old and new series are properly distinguished.
- Check whether service-level aggregations preserve the same output label set.
- Check whether alert fingerprints become unintentionally fragmented.
- Verify dashboards do not lose data simply because a label key changed.
- Evaluate cardinality and active series counts after the rollout.

For example, before a rollout the metric has `app="checkout"`, and after the rollout it changes to `service="checkout"`. If dashboards and alerts query only the `app` label, new series will be excluded. During a rolling update, queries may observe only part of the traffic.

If label migration is needed, you can emit both old and new labels concurrently during a compatibility period, update consumers/rules to support both, and then retire the old label on schedule. Avoid maintaining two label sources long-term without clear precedence rules.

## 9. Testing Replica Scale-Up and Scale-Down

| Scenario | What to Verify |
|---|---|
| Scale from 3 to 8 replicas | Total rate does not drop falsely; new series are counted once enough samples exist |
| Scale from 8 to 3 replicas | Old series disappear cleanly; total rate is not double-counted or kept stale indefinitely |
| Rolling update with old and new pods | Aggregation does not double-count requests; labels/version are preserved intentionally |
| One pod restarting repeatedly | Resets are handled; restart/crash alert provides a separate signal |
| New pod not yet scraped | Distinguish no data from a counter equal to 0 |
| Pod terminates mid-rate window | Queries do not create false spikes from old/new series |
| Scheduled scale-to-zero | Does not page falsely if expected; still detects when a required service has zero replicas |
| HPA reaches max replicas while queue age grows | Saturation/capacity alerts fire rather than looking only at replica count |

Do not check replica count alone. Check request distribution, readiness, scrape coverage, service SLIs, queue age, and node resources after every scaling event.

## 10. PromQL Patterns to Use and Avoid

| Purpose | Recommended | Avoid |
|---|---|---|
| Total throughput | `sum by (service) (rate(requests_total[5m]))` | `rate(sum by (service)(requests_total)[5m])` |
| Total errors | `sum by (service) (rate(requests_total{status=~"5.."}[5m]))` | Summing raw counters across pods before calculating rate |
| Error ratio | Total error rate divided by total request rate in same scope | Unweighted average of per-pod error ratios when traffic is skewed |
| Reset count | `sum by (service) (resets(requests_total[15m]))` | Treating every reset as an incident |
| Load per replica | Total rate divided by Ready replicas in same scope | Using desired replicas when pods are not Ready or not scraped |
| Detecting missing telemetry | `up == 0` and rules for missing targets/series | Treating absent series as value 0 |

`rate()` requires enough samples in the range vector; a window too short relative to the scrape interval may lack two samples. A window too long slows reaction time and smooths out spikes. Choose the window based on scrape interval, traffic, detection goals, and desired stability.

After a restart or when a new pod appears, time is needed to gather enough samples. Do not treat an empty vector during the first few seconds as zero throughput without considering target health and startup grace periods.

## 11. Example Service-Level Alert Rule Tolerant to Replica Churn

Example rule calculating error ratio after computing rate per series:

```yaml
groups:
- name: checkout-service
  interval: 30s
  rules:
  - alert: CheckoutHigh5xxRate
    expr: |
      (
        sum by (cluster, namespace, service, region) (
          rate(http_requests_total{
            service="checkout",
            environment="production",
            code=~"5.."
          }[5m])
        )
        /
        sum by (cluster, namespace, service, region) (
          rate(http_requests_total{
            service="checkout",
            environment="production"
          }[5m])
        )
      ) > 0.05
    for: 3m
    labels:
      team: commerce
      severity: page
      alert_scope: service
    annotations:
      summary: "Checkout 5xx ratio exceeded 5% in {{ $labels.region }}"
      description: "Check error ratio, rollout, pod readiness, and dependencies."
      runbook_url: "https://runbooks.example.invalid/checkout-high-5xx"
```

This example assumes `service`, `environment`, `code`, `cluster`, `namespace`, and `region` exist on the metric. Verify that numerator and denominator share the same labels, the denominator is non-zero, and minimum request volume is checked. If labels do not exist on the raw metric, standardize instrumentation or relabeling; do not assume PromQL will invent missing labels.

Because the expression aggregates after `rate()`, adding or removing pods does not alter how resets are handled on individual counters. However, if a new pod does not yet have enough samples, the total rate may temporarily omit that pod's share of traffic; monitor scrape coverage and readiness to explain the warm-up period.

## 12. Writing Rule Tests with `promtool`

Prometheus supports rule unit tests to supply input sample series and verify expression/alert outcomes. This is useful for reproducing resets and changes in series counts without creating production incidents.

Example test file:

```yaml
rule_files: []
evaluation_interval: 1m

tests:
- interval: 1m
  input_series:
  - series: 'http_requests_total{job="api",instance="pod-a"}'
    values: '0 10 20 5 15 25'
  - series: 'http_requests_total{job="api",instance="pod-b"}'
    values: '0 10 20 30 40 50'
  promql_expr_test:
  - expr: resets(http_requests_total{job="api"}[5m])
    eval_time: 5m
    exp_samples:
    - labels: '{instance="pod-a",job="api"}'
      value: 1
    - labels: '{instance="pod-b",job="api"}'
      value: 0
  - expr: count by (job) (count by (job, instance) (http_requests_total{job="api"}))
    eval_time: 5m
    exp_samples:
    - labels: '{job="api"}'
      value: 2
```

The `pod-a` series drops from 20 to 5, simulating a counter reset; `resets()` must detect one reset. The two series simulate two coexisting replicas. This is an expression test and does not replace testing the full alert rule and notification routing.

Run the tests:

```bash
promtool test rules counter-scaling.test.yml
```

For production rules, set `rule_files` pointing to the rule file under test and write `alert_rule_test` entries to verify firing/resolved states, labels, and annotations. Store test files in the appropriate repository and run them with a `promtool` version compatible with your Prometheus deployment.

## 13. Integration Testing in Staging

Execute a controlled rollout scenario:

1. Record baseline: replica count, request rate, error ratio, scrape coverage, and active series.
2. Start additional replicas; confirm new series appear with correct labels.
3. Send controlled synthetic traffic; verify total rate rises in line with actual request volume.
4. Restart one replica; verify counter reset does not produce false spikes or negative rates.
5. Perform a rolling update with new labels/version; check that queries and alerts cover both versions.
6. Scale down; confirm old series become stale and are no longer included in instant aggregations.
7. Check alert states, grouping, and notifications to ensure they are not duplicated per pod.
8. Compare Prometheus against access logs or an independent request generator.
9. Monitor HPA, readiness, and service SLIs throughout the process.
10. Document discrepancies, fix rules, and re-run unit/integration tests.

Do not run tests that trigger restarts or scaling in production without an approved change, bounded scope, and an active supervisor.

## 14. Discrepancies to Look For When Testing

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Throughput drops sharply right after restart | Query uses raw counter or rate over pre-aggregated sum | Compare `sum(rate(counter[5m]))` against old query and `resets()` |
| Rate spike after rollout | Label set changed, old/new series mis-aggregated, or instrumentation reset | Inspect raw series by pod/version and scrape timeline |
| Service rate lower than actual traffic | New pod lacks samples, scrape target missing, or metric label mismatch | Check target health, sample count, access logs, and request generator |
| Alert creates one instance per pod | Grouping/aggregation retains pod/instance labels | Check output labels and drop volatile labels in service-level rules |
| Sudden cardinality surge | Added request/user/random labels or version churn | Inspect active series and top labels by cardinality |
| Error ratio jumps on scale-up | Numerator/denominator cover different series sets or low denominator | Compare label sets, traffic volume, and metric coverage |
| Alert resolves when a pod terminates | Series vanished and query stopped returning results | Check no-data semantics, workload/service SLIs, and replica availability |
| `rate()` returns empty vector after pod start | Insufficient samples in window | Check scrape interval, startup time, and range window |

## 15. Pre-Deployment Checklist

- [ ] Counters are properly identified and use `rate()`/`increase()` rather than raw differences.
- [ ] Rate is computed per individual series before aggregation.
- [ ] Resets due to restarts do not generate false spikes or error ratios.
- [ ] Separate signals exist for restarts/crash loops where needed.
- [ ] Label sets are stable and contain no request/user/random IDs.
- [ ] Label migrations have a compatibility period and tested dashboard/alert consumers.
- [ ] Service-level queries aggregate over stable labels without fragmenting by pod.
- [ ] Queries handle scrape gaps, no-data, zero denominators, and minimum traffic.
- [ ] Replica scaling does not distort total throughput or error ratio.
- [ ] Per-pod load is distinguished from service-wide totals.
- [ ] Unit tests simulate resets and multiple series.
- [ ] Integration tests cover rollouts, restarts, scale-up/down, and label changes.
- [ ] Alert grouping/routing does not send duplicate pages per replica.
- [ ] Dashboards exist for active series, scrape coverage, replica count, and service SLIs.
- [ ] Rollback exists if label/schema changes lose data or rules stop matching.

## 16. Post-Deployment Monitoring

After rolling out new rules or instrumentation, monitor:

- **Counter reset rate:** resets per service/pod and corresponding restart frequency.
- **Active time series:** total series count and growth rate after label/schema changes.
- **Scrape coverage:** percentage of targets/replicas scraped successfully.
- **Series churn:** new and disappearing series per window.
- **Replica count:** desired, ready, and available replicas.
- **Service throughput:** total request rate by service/region.
- **Per-replica load:** request rate distribution across pods to catch imbalances.
- **Error ratio and latency:** SLIs/SLOs before, during, and after rollout.
- **Alert cardinality:** number of alert instances per service and duplicate pages caused by pod labels.

If active series surge while traffic stays flat, investigate label churn before increasing Prometheus resources. If service throughput is wrong after scaling, verify aggregation and scrape coverage. If reset counts climb alongside crash loops, investigate process health rather than just tweaking PromQL.

## 17. Process for Reviewing a Deployment Change

When changing instrumentation, labels, or replica counts:

1. Identify which metrics are counters, gauges, or histograms; document their semantics.
2. Document the current label schema and expected labels after the change.
3. Identify which rules/dashboards depend on those labels.
4. Write or update unit tests for resets, series replacement, and aggregation.
5. Validate PromQL against representative data, especially rate-before-sum.
6. Run a staging rollout and observe series churn, scrape coverage, and replica counts.
7. Compare metrics against an independent verification source like access logs or a request generator.
8. Verify alert fingerprints, grouping, routing, and notifications.
9. Deploy to production only after discrepancies are explained and a rollback is ready.
10. Monitor post-deploy and update runbooks/ownership as needed.

Counter resets, label changes, and replica scaling are normal events in the lifecycle of a continuously deployed service. Alerts are only trustworthy when rules understand the time series lifecycle: handling resets per series, using stable labels for aggregation, computing rates before summing replicas, and distinguishing missing data from zero. Testing these scenarios prior to rollout helps prevent false pages, reduce missed detections, and keep SLIs/SLOs accurately reflecting service behavior.
