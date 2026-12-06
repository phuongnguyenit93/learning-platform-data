# Keeping Alert Identity Stable When Scaling Replicas

When a service scales its replicas, pod or instance counts can change continuously due to autoscaling, rollouts, and node replacements. If alerts are generated per replica when the operational goal is protecting the entire service, every scaling event can multiply alert instances, change alert identity, or trigger new notifications even though the underlying issue is still one incident on the same service. On-call teams will struggle to tell whether a new alert is a new incident or simply another set of replicas experiencing the same problem.

In Prometheus, an alert instance's identity is tied to its label set, including `alertname` and remaining labels after expression evaluation and rule labels are applied. When a label or label value changes, the system may treat it as a different alert instance. Alertmanager then uses those labels to generate fingerprints, match routes, inhibit, and group. Thus, label design must reflect the exact unit requiring action: a service, a cluster, a region, or a specific replica.

The goal is not to eliminate every instance label. If responders need to act on individual replicas, per-replica identity is necessary. What matters is choosing the identity level that matches the intended action and keeping labels stable throughout the alert's lifecycle.

After this lesson, you will be able to:

- Explain how alert identity is formed from `alertname` and the label set.
- Distinguish alert instance identity from Alertmanager's grouping key.
- Choose between service-level alerts and replica-level alerts when replica counts change.
- Identify churn-causing labels such as pod names, container IDs, request IDs, or dynamic values.
- Use aggregation to produce stable alerts by service, cluster, or region.
- Place volatile values in annotations rather than labels when they only serve notification content.
- Test alert behavior during scale up, scale down, rollout, and instance replacement.

## 1. What Is Alert Identity?

A single alert rule can generate one or many alert instances. Each instance corresponds to a specific label set. For example, the same rule detecting a high error rate can create one alert per cluster if the expression retains the `cluster` label.

The label set typically includes:

- `alertname`: name of the alert rule.
- `service`: service or component being protected.
- `env`: environment such as `production` or `staging`.
- `team`: responsible team.
- `cluster` or `region`: deployment scope.
- `severity`: response level.
- Remaining labels preserved from the expression result, if any.

A stable label set lets the system recognize the same alert instance across evaluations. When the label set changes, identity changes too. For example, an alert with `service=checkout`, `cluster=prod-a`, and `severity=page` is a different instance from one with `service=checkout`, `cluster=prod-b`, and `severity=page`.

### Identity and Grouping Are Not the Same Concept

| Concept | Role | Example |
|---|---|---|
| Alert identity | Identifies a specific alert instance via its label set. | `alertname` + `service` + `cluster` + `severity`. |
| Fingerprint | Identifier computed from an alert's label set in the alerting system. | Two alerts with different label sets have different fingerprints. |
| Grouping key | Set of labels Alertmanager uses to bundle multiple alert instances into one notification group. | `group_by` containing `alertname`, `service`, and `cluster`. |
| Route labels | Labels used to choose receivers and routing policies. | `team=checkout`, `severity=page`. |
| Annotation | Descriptive content or remediation links; not used to determine alert identity. | Current value, dashboard URL, runbook URL. |

A notification group can contain multiple alert instances. Grouping does not merge alert instances into one identity; it only bundles them when sending notifications. Conversely, two alerts sharing the same grouping key can still have different fingerprints.

For example, two replicas emit alerts:

~~~text
alertname=HighMemory
service=checkout
cluster=prod-a
pod=checkout-7f9d-a1
severity=page

alertname=HighMemory
service=checkout
cluster=prod-a
pod=checkout-7f9d-b2
severity=page
~~~

These are two separate alert instances because their `pod` values differ. If Alertmanager groups by `alertname`, `service`, and `cluster`, both instances can appear in the same notification group.

## 2. Why Does Scaling Replicas Change Alert Identity?

A replica-based deployment typically exposes labels such as `instance`, `pod`, `container`, `endpoint`, or `node`. These labels can change when:

- Horizontal Pod Autoscaler increases or decreases replica count.
- Deployment rollouts create new pods and terminate old ones.
- Nodes are replaced or workloads are rescheduled.
- Containers restart and receive new container IDs.
- Service discovery adds or removes targets.
- Pod names have hash suffixes or ordinals that change across versions.

If an alert rule keeps those labels, each replica can generate a separate alert instance. This fits when individual replicas need fixing, but is unsuitable when the real action is investigating a service-level incident.

### Example of Alert Churn During Scaling

Suppose the `checkout` service currently has three replicas. A high-memory rule retains the `pod` label:

~~~promql
container_memory_working_set_bytes{container="checkout"}
/
container_spec_memory_limit_bytes{container="checkout"}
> 0.9
~~~

If all three pods exceed the threshold, the rule can generate three alert instances. When the autoscaler scales up to six replicas, three new pods can spawn additional instances. When a rollout replaces old pods, the label sets change and old alert instances resolve while new instances are created.

If the root cause is a configuration causing every replica to consume excessive memory, the on-call team may receive multiple notifications for the same issue. If the goal is protecting all of checkout, a single alert aggregated by `service` and `cluster` may be more appropriate.

However, if only one pod has a memory leak, a replica-level alert helps pinpoint the exact workload. A sound design can maintain both perspectives: a service-level alert for overall impact and an instance-level alert for diagnosis, with different severities and routing.

## 3. Choosing Identity Level by Required Action

Before deciding whether to keep or drop instance labels, ask: what must the recipient do when the alert fires?

| Unit of Action | Appropriate Identity Level | Labels Usually Needed |
|---|---|---|
| Recover a service | Service-level | `service`, `env`, `team`, `severity` |
| Investigate an affected cluster | Cluster-level | `service`, `env`, `cluster`, `team`, `severity` |
| Handle a region | Region-level | `service`, `env`, `region`, `team`, `severity` |
| Restart or drain a specific replica | Instance-level | `service`, `env`, `cluster`, `instance` or `pod`, `severity` |
| Fix a shared dependency | Dependency-level | `dependency`, `env`, `region` or `cluster`, `owner` |

There is no single identity level right for every alert. Choose according to action boundaries, ownership, and blast radius.

### When to Create a Service-Level Alert

Service-level alerts fit when:

- SLIs or SLOs are computed at the service level.
- Remediation applies to the entire service or a cluster.
- Multiple replicas exhibit the same symptom together.
- Replica counts change frequently.
- Responders need a single signal for overall impact.

For example, HTTP 5xx ratio by service and cluster:

~~~promql
sum by (service, cluster) (
  rate(http_requests_total{service="checkout", status=~"5.."}[5m])
)
/
sum by (service, cluster) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Aggregation strips `instance` or `pod` labels from the result while keeping `service` and `cluster`. As replica counts change, alert identity remains stable as long as `service`, `cluster`, and other labels do not change.

### When to Create a Replica-Level Alert

Replica-level alerts fit when:

- Action must be taken on a specific pod or instance.
- One failing replica could be masked by healthy replicas.
- The fault affects only a slice of traffic or a single workload.
- You need to spot an instance with a memory leak, crash loop, or stalled queue consumer.

Example alert targeting pods with high memory usage:

~~~promql
(
  container_memory_working_set_bytes{container="checkout"}
  /
  container_spec_memory_limit_bytes{container="checkout"}
) > 0.9
~~~

Here the `pod` or `instance` label is preserved so responders can identify the exact replica. Filter out containers without memory limits, `pause` containers, and series not belonging to the monitored workload.

Another option is creating a service-level alert to page and a pod-level alert as a ticket or dashboard indicator. This combination detects overall impact while preserving granular diagnostic visibility.

## 4. Using Aggregation to Stabilize Identity During Scaling

Aggregation is the standard way to produce results at the service or cluster level instead of per replica.

Suppose a request counter metric has labels `service`, `cluster`, `pod`, and `status`. Error ratio aggregation query:

~~~promql
(
  sum by (service, cluster) (
    rate(http_requests_total{service="checkout", status=~"5.."}[5m])
  )
  /
  sum by (service, cluster) (
    rate(http_requests_total{service="checkout"}[5m])
  )
) > 0.02
~~~

Key points to watch:

1. Compute `rate` on each counter series before aggregating so per-replica counter resets are handled accurately.
2. Aggregate both numerator and denominator by the exact same labels.
3. Keep `service` and `cluster` because that is the actionable level.
4. Drop `pod` and `instance` from the result because they are not the identity unit for this alert.
5. Guard against low traffic and zero denominators; an absent result does not mean a 0% error rate.

### Avoid Over-Aggregating Too Early

If you strip all labels:

~~~promql
sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

the query returns only a single ratio across the entire selected scope. If `checkout` runs across multiple clusters or regions, errors in a smaller cluster may be diluted by normal traffic elsewhere.

Keep every dimension meaningful for routing, blast radius, or recovery decisions. Stable identity does not mean overly broad identity.

### Using Recording Rules to Standardize Aggregation Levels

If multiple alerts need request rates by service and cluster, you can create a recording rule:

~~~yaml
groups:
  - name: checkout-recording
    interval: 30s
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service, cluster) (
            rate(http_requests_total{service="checkout"}[5m])
          )
~~~

Recording rules produce new series with standardized labels. Alerts consuming these series depend less on pod labels fluctuating during autoscaling. Create recording rules only when calculations are reused or offer clear operational benefit; they consume resources and require freshness monitoring.

## 5. Avoid Putting Dynamic Values in Alert Labels

Alert labels are used to identify, route, group, and inhibit. Putting continuously changing values in labels causes alert identity to change continuously too.

Approach to avoid:

~~~yaml
labels:
  service: checkout
  severity: page
  current_error_ratio: '{{ $value }}'
  observed_at: '{{ $labels.pod }}-{{ $value }}'
~~~

`$value` can change on every evaluation. When placed in labels, the label set changes and creates new fingerprints. This causes alert churn, resets pending states, and repeats notifications.

Place changing information in annotations instead:

~~~yaml
labels:
  service: checkout
  team: checkout
  env: production
  severity: page
annotations:
  summary: "Checkout error ratio exceeds threshold"
  description: "Current error ratio is {{ $value }}."
  runbook_url: "https://runbooks.example.internal/checkout/high-error-ratio"
~~~

Annotations provide context for recipients without altering the alert instance's identity. Annotation content can update across evaluations while the alert retains the same identity.

Values that generally belong in annotations:

- Live measurements such as CPU, memory, latency, or error ratio.
- Effective thresholds and deviation from threshold.
- Timestamps, durations, or sample counts.
- Dashboard, query, and runbook URLs.
- Diagnostic info that varies per evaluation.

Labels that should stay stable:

- `service`, `team`, `env`.
- `cluster`, `region`, or `workload tier` when they represent operational boundaries.
- `severity` and alert class.
- `dependency` or `component` with bounded value sets.

## 6. Distinguishing Labels from Expressions vs. Labels Added by Rules

PromQL results carry labels from input series. When an alert rule evaluates an expression, the result's labels contribute to identity. Rules can add or overwrite labels via the `labels` block.

For example, if an expression returns series by `service`, `cluster`, and `pod`, and the rule only adds `severity`, the alert still includes `pod` in its identity. To achieve a service-level alert, aggregation must remove `pod` from the result before the rule creates instances.

~~~promql
sum by (service, cluster) (
  rate(http_requests_total{service="checkout", status=~"5.."}[5m])
)
~~~

You cannot simply add `service` or `team` labels in the rule to automatically strip `pod`, `instance`, or other labels already present in the expression. Shape the PromQL output intentionally using `by()` or `without()`.

### Be Careful with `without()`

Example:

~~~promql
sum without (pod, instance, container) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

`without()` preserves every label except those listed. This can be convenient when schemas are stable, but if instrumentation introduces a new label, grouping output can change unexpectedly. `by()` is usually clearer when you need exact identity with a known label set.

Choose `by()` or `without()` according to organizational label conventions. What matters is inspecting actual results and verifying the final label set.

## 7. How Identity, Grouping, Deduplication, and Inhibition Work Together

These mechanisms solve different problems:

- **Identity:** defines a single alert instance.
- **Grouping:** bundles related alert instances into one notification group.
- **Deduplication:** prevents resending identical notifications while group and state remain unchanged per policy.
- **Inhibition:** suppresses notifications for lower-tier alerts when a higher-tier source alert matches on shared labels.
- **Silence:** pauses notifications matching matchers for a specified duration.

For instance, each `checkout` pod fires a `HighMemory` alert. Alertmanager can group by `alertname`, `service`, and `cluster`:

~~~yaml
route:
  receiver: checkout-oncall
  group_by: ['alertname', 'service', 'cluster']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Alert instances that differ by `pod` are still grouped together if their `group_by` labels match. Notifications can list all member instances depending on template and receiver.

If you want a single alert instance for the entire service, aggregate in PromQL to remove `pod` from labels. Grouping does not replace that step.

### Example Inhibition Within the Same Scope

Suppose a `page`-level `CheckoutUnavailable` alert confirms an entire cluster cannot serve traffic. `ticket`-level alerts for individual pods in the same cluster can be inhibited to reduce duplicate notifications:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="CheckoutUnavailable"
      - severity="page"
    target_matchers:
      - service="checkout"
      - severity="ticket"
    equal: ['env', 'cluster']
~~~

Rules must be adapted to your Alertmanager version and actual labels. If `equal` omits `cluster`, a source alert in one cluster could suppress target alerts in another cluster. Ensure inhibition applies only within the same blast radius.

## 8. Selecting Stable Labels for Each Alert Level

A label set can be standardized by level:

| Level | Example Labels | When to Use |
|---|---|---|
| Service | `service`, `team`, `env`, `severity` | Service-level SLO or symptom. |
| Cluster | `service`, `cluster`, `team`, `env`, `severity` | Incident isolated to a single cluster. |
| Region | `service`, `region`, `team`, `env`, `severity` | Partitioning by deployment region. |
| Instance | `service`, `cluster`, `instance`, `pod`, `team`, `severity` | Direct action on a specific replica. |
| Dependency | `dependency`, `env`, `region`, `owner`, `severity` | Failures in databases, queues, or external APIs. |

Do not add every label to every alert. Retain only labels necessary to identify, route, group, or investigate. High-cardinality labels can generate excessive alert instances and increase Alertmanager load.

Label names must also be consistent. For example, if one rule group uses `env` while another uses `environment`, routes and inhibition may fail to match as intended. Maintain a shared naming convention and value catalog.

## 9. Example Two-Tier Alert Design for Checkout

Suppose `checkout` scales between 3 and 20 replicas. On-call responders need a single page when the service-wide error ratio breaches threshold, while the platform team needs to know which pod exhibits abnormal memory usage.

### Service-Level Alert

~~~yaml
groups:
  - name: checkout-service-alerts
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          (
            sum by (service, cluster) (
              rate(http_requests_total{service="checkout", status=~"5.."}[5m])
            )
            /
            sum by (service, cluster) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.02
        for: 5m
        labels:
          service: checkout
          team: checkout
          env: production
          severity: page
        annotations:
          summary: "Checkout error ratio exceeds 2%"
          description: "Current error ratio is {{ $value }} in cluster {{ $labels.cluster }}."
          runbook_url: "https://runbooks.example.internal/checkout/high-error-ratio"
~~~

The expression aggregates by `service` and `cluster`, so scaling replicas does not multiply service-level alert instances per pod. With multiple clusters, each cluster still maintains its own alert to preserve remediation scope.

### Replica-Level Alert

~~~yaml
groups:
  - name: checkout-replica-alerts
    rules:
      - alert: CheckoutReplicaMemoryHigh
        expr: |
          (
            container_memory_working_set_bytes{container="checkout"}
            /
            container_spec_memory_limit_bytes{container="checkout"}
          ) > 0.9
        for: 10m
        labels:
          service: checkout
          team: platform
          env: production
          severity: ticket
        annotations:
          summary: "Checkout replica memory usage is high"
          description: "Pod {{ $labels.pod }} is using {{ $value }} of its memory limit."
          runbook_url: "https://runbooks.example.internal/platform/container-memory"
~~~

This alert retains the `pod` label because responders must pinpoint the specific replica. Alerts can be grouped by `service` and `cluster` to cut notification count, while group details still identify affected pods. In real deployments, filter out containers lacking memory limits, verify `pod`/`container` labels, and pick an appropriate receiver.

Both alerts share `service` yet differ in `severity` and `team`. They serve distinct actions and therefore maintain distinct identities. If the service-level alert fires alongside many pod alerts, grouping and inhibition can keep responders from getting flooded by redundant notifications.

## 10. Testing When Replicas Change

Identity testing should simulate scaling and workload lifecycles, not only static replica counts.

| Scenario | Expected Outcome |
|---|---|
| Scale replicas from 3 to 10 while SLI is healthy | Service-level alert does not spawn extra instances solely due to pod growth. |
| Scale replicas from 10 down to 3 | Service-level alert retains identity if `service`, `cluster`, and condition remain unchanged. |
| Rollout replaces all pods | Service-level alert does not churn by pod name; old replica-level alerts resolve and new ones fire if condition holds. |
| One pod has a memory leak | Replica-level alert keeps `pod`/`instance` to identify the exact target. |
| Multiple pods fail simultaneously | Grouping creates appropriate notifications; alert instances remain distinguishable by labels. |
| One cluster fails, another stays healthy | Cluster-level alert preserves the affected cluster; scope is not merged away. |
| Error ratio value changes continuously | Identity stays unchanged if value lives only in annotations. |
| Team or severity changes | Confirm intentional identity change and accurate new routing. |
| Pod replaced while alert is pending | Verify pending/resolved behavior under new identity and evaluate whether a service-level alert is needed. |

### Practical Testing Steps

1. Record the alert's label set with 3 replicas.
2. Scale up replicas and inspect alert instances and fingerprints.
3. Perform a rollout so pod names change, then observe old instances resolving and new instances appearing.
4. Compare service-level alerts against replica-level alerts.
5. Verify Alertmanager `group_by`, receivers, and notification payloads.
6. Verify routing and inhibition within the same `service`, `cluster`, and `environment`.
7. Confirm alerts do not re-trigger solely because annotations updated.

Inspect alert states in the Prometheus and Alertmanager UIs or query APIs matching your deployed version. Save full label sets of each instance for comparison; reading only the alert name on notifications may hide which label caused an identity change.

## 11. Common Design Mistakes

- Retaining `pod` or container ID in service-level alerts when action happens at the service level.
- Dropping all labels to force a single alert, losing essential `region` or `cluster` context.
- Putting `$value`, timestamps, or dynamic URLs in labels, causing constant identity churn.
- Assuming Alertmanager grouping merges the underlying identities of alert instances.
- Using identical severity and receiver for both service-level and replica-level alerts despite differing actions.
- Aggregating counters before calling `rate()`, corrupting calculations during replica resets.
- Configuring inhibition missing `cluster` or `region`, allowing an incident in one location to suppress alerts elsewhere.
- Using inconsistent labels across rules, breaking route and inhibition matches.
- Generating excessive per-pod alert instances when nobody acts on individual instances.
- Testing only with fixed replica counts and ignoring autoscaling, rollouts, or rescheduling.

## 12. Pre-Production Alert Checklist

- [ ] Determined whether action happens at the service, cluster, region, or instance level.
- [ ] Alert identity uses a stable, bounded label set.
- [ ] `pod`/`instance` is retained only when recipients act on specific replicas.
- [ ] Service-level alerts aggregate away unnecessary replica labels.
- [ ] `cluster`/`region` dimensions needed for blast radius remain preserved.
- [ ] Numerator and denominator are aggregated over the same labels and scope.
- [ ] Counters have `rate()` applied prior to aggregation.
- [ ] Dynamic values reside in annotations rather than labels.
- [ ] `service`, `team`, `env`, and `severity` labels are consistent across rules.
- [ ] Grouping keys reflect desired notification groups.
- [ ] Inhibition `equal` conditions are narrow enough not to mask independent incidents.
- [ ] Scale up, scale down, rollout, and replica replacement have been tested.
- [ ] Fingerprints/labels and pending, firing, and resolved states have been verified.
- [ ] Notifications contain actionable information and appropriate runbook links.

## Conclusion

Alert identity is determined by the label set, whereas Alertmanager grouping determines which alert instances are delivered together in one notification. When a service scales or replaces replicas, select the identity level matching the required action. Use aggregation to build service- or cluster-level alerts, retain `pod`/`instance` for per-replica remediation, and place changing values in annotations. Testing autoscaling and rollouts ensures alerts do not churn unexpectedly while maintaining accurate incident scope and context for on-call teams.
