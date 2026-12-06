# Identifying Alert Storms and Common Causes

A major incident can generate hundreds or thousands of alerts within minutes. A disconnected node causes pods to become unready, requests to time out, queues to back up, dependency health checks to fail, and SLOs to burn simultaneously. If each signal is sent as a separate page, the on-call engineer must process a long stream of notifications when the root cause may be a single event. This situation is called an **alert storm**.

In **DEVOPS_ALERTING_STRATEGY**, identifying an alert storm is the first step to protecting the on-call team's ability to respond. It is necessary to distinguish between the number of alert instances, notifications, incidents, and independent causes. A large volume of alerts may be duplicates, cascading effects, rule flapping, or routing errors. The right response depends on the pattern and origin; turning off all alerts can hide critical signals reporting user impact.

## Learning Objectives

After this lesson, you can:

1. Identify an alert storm by alert growth rate, fingerprint count, notifications, and incidents.
2. Distinguish between duplicates, fan-out, flapping, cardinality explosion, and notification amplification.
3. Identify common causes from telemetry, rules, topology, dependencies, and the notification pipeline.
4. Analyze alert storms by time, service, cluster, team, and alertname.
5. Use grouping, deduplication, inhibition, and scoped silences to reduce noise.
6. Handle an ongoing storm while preserving critical pages.
7. Design metrics and test scenarios to prevent storms from recurring.

## 1. What Is an Alert Storm?

An alert storm occurs when the system generates or sends alerts at a rate, volume, or repetition level that exceeds the on-call engineer's capacity to receive and process them. It typically has one or more of the following characteristics:

- The number of firing alert instances spikes within a short period.
- Many different alerts appear together after a single root event.
- An alert repeats continuously due to oscillating firing/resolved states.
- Multiple duplicates of the same alert are sent from monitoring sources.
- A label change creates multiple fingerprints for the same symptom.
- Notifications are resent or fanned out to multiple receivers.
- On-call engineers receive many pages but cannot determine which signal requires action first.

An alert storm is not simply "having many alerts." A large deployment can generate many valid alerts across multiple independent services; those may be multiple real incidents rather than a single storm. Conversely, even a single alert repeating hundreds of times across multiple channels can create a notification storm despite a very small number of alert instances.

All three layers must be observed:

| Layer | What is being counted? | Example |
|---|---|---|
| **Alert instance** | An alert condition with a specific set of labels | PodNotReady for a pod |
| **Notification** | A single notification sent by Alertmanager or an integration | A notification group sent to chat or a pager |
| **Incident / root event** | An operational incident or event requiring action | A zone losing connectivity causing multiple services to degrade |

One alert instance can appear in multiple notifications; multiple alert instances can be grouped into one notification; and many different alerts can originate from the same root event. Do not use notification count to directly infer the number of incidents.

## 2. Common Alert Storm Patterns

### 2.1. Duplicate storm — multiple copies of the same alert

Two or more Prometheus replicas may evaluate the same rule and send alerts to Alertmanager. If labels differ due to `prometheus_replica`, fingerprints may differ and Alertmanager treats them as separate alert instances.

Signs:

- Multiple alerts have the same `alertname`, `service`, `environment`, and observed value.
- Differences are mainly in the replica label or monitoring source label.
- Many similar notifications appear at nearly the same time.
- The number of sending sources scales with the number of Prometheus replicas.

The cause is usually improper label normalization or Alertmanager HA not synchronizing state as expected. Check labels after `alert_relabel_configs`, external labels configuration, and cluster membership. Do not drop `region`, `cluster`, or `service` labels if they distinguish independent failure scopes.

### 2.2. Fan-out storm — one incident creates multiple dependent alerts

An infrastructure event can impact multiple layers simultaneously. For example, an availability zone losing connectivity can cause nodes to become unreachable, pods unavailable, service endpoints to drop, requests to time out, queue backlogs to grow, and SLOs to burn.

Signs:

- Many different `alertname`s start within the same time window.
- Alerts have topology or dependency relationships.
- An infrastructure-level alert typically appears before application-level alerts.
- Symptoms disappear together when the root event is resolved.

The cause is usually a shared failure domain, network path, DNS, storage, or dependency failing. Find the root alert using the timeline and topology; grouping can help present related alerts together, while inhibition can suppress secondary alerts known to be consequences.

### 2.3. Flapping storm — alerts continuously firing and resolved

Flapping occurs when a signal oscillates around a threshold. For example, CPU alternates between 79% and 81% with a threshold of 80%; the alert repeatedly transitions between firing and resolved.

Signs:

- The same `alertname` and labels appear repeatedly within a short period.
- Firing/resolved states change continuously.
- The metric sits close to the threshold or is affected by sampling/noise.
- On-call engineers receive many notifications even though the symptom has not changed significantly.

Common causes are a threshold too close to the noise floor, an evaluation window that is too short, sparse data, metric resets, or an inappropriate `for` duration. Mitigations include hysteresis, an appropriate evaluation window, multi-signal confirmation, and a stabilization period before resolving.

### 2.4. Cardinality explosion — too many alert instances due to labels

A misaggregated rule or one that retains high-variability labels can create an alert instance per pod, container, request path, user ID, or ephemeral instance.

Signs:

- A single `alertname` has a very large number of instances.
- Labels such as `pod`, `container_id`, `endpoint`, or dynamic IDs differ across instances.
- Aggregating by service shows a single shared symptom, yet the alert is split across individual resources.
- The number of fingerprints grows faster than the actual number of services or workloads.

The cause is usually a PromQL expression retaining more labels than needed for action, or putting dynamic values into labels. Aggregate along the dimensions the on-call engineer needs to act on; keep labels identifying the failure domain when they are truly necessary. Put measured values, timestamps, and dynamic descriptions into annotations.

### 2.5. Notification amplification — notifications are multiplied

An alert may be sent to multiple receivers, routes, or channels. Retries due to slow endpoints, unintended `continue`, duplicate receiver configurations, or overly short repeat intervals can sharply increase notification volume.

Signs:

- Alert instances do not increase much, but notifications surge.
- The same content appears in multiple channels or receivers.
- Notifications repeat periodically without any state change.
- Delivery failures and retries increase at the same time.

Check the route tree, receivers, `continue`, grouping, `repeat_interval`, integration retries, and receiver idempotency mechanisms. Distinguish delivery retries from reminders for still-firing alerts; they require different fixes.

### 2.6. No-data / monitoring failure storm

When scraping, remote write, rule evaluation, or the telemetry pipeline fails, many rules can lose data or enter an unknown state. If every target or service emits a separate no-data alert, a failure in the monitoring system itself can cause a storm.

Signs:

- Many targets lose samples at the same time.
- The `up` metric drops across a cluster or scrape pool.
- Rule evaluation failures or missed iterations increase.
- Many `NoData`, `TargetDown`, or similar alerts appear simultaneously.

Distinguish a service that is actually down from a monitoring system that can no longer observe the service. A telemetry pipeline or scrape pool alert may be the root signal; do not interpret missing data as 0 or conclude that the service is healthy.

## 3. Common Causes by System Layer

| Layer | Cause | Signs to look for |
|---|---|---|
| Instrumentation | Metric resets, label churn, scrape interval changes, missing series | Abrupt data jumps or many new series |
| Alert rule | Overly sensitive threshold, `for` too short, expression retaining extra labels, miscopied rule | One `alertname` with many instances or flapping |
| Topology | Loss of node, zone, network path, or control plane | Many dependent alerts sharing the same failure domain |
| Dependency | Shared database, cache, DNS, storage, or provider failure | Many services degrading with the same dependency |
| Prometheus HA | Replica label not stripped, inconsistent external labels | Nearly identical alerts with different fingerprints |
| Alertmanager | Overly granular grouping, route fan-out, cluster peer failure | Notification count rising rapidly or duplicate receivers |
| Integration | Webhook timeouts, retries, non-idempotent receiver | Delivery failures and repeated notifications |
| Release/configuration | Deploying rules, changing thresholds, changing label schema or routes | Storm starts close to the time of change |
| Monitoring pipeline | Scrape outage, remote write lag, rule evaluation errors | Many telemetry/no-data alerts at the same time |

A storm can stem from multiple combined causes. For example, a zone losing connectivity is the root event; a per-pod rule creates hundreds of alert instances; a route sends each instance to both chat and pager; webhook timeouts trigger retries. Fixing grouping alone reduces notification count but does not address the underlying topology failure or cardinality.

## 4. Identify Storms with Data, Not Gut Feeling

Track at least four types of metrics:

1. **Current firing instances:** how many alert instances are currently firing.
2. **New alert rate:** how many new alert instances appear within a window.
3. **Notification rate:** how many notifications are sent per receiver/integration.
4. **Distinct fingerprint / alertname count:** how many distinct alert identities exist and how spread out they are by service.

You can use Prometheus's `ALERTS` metric to count firing alert instances:

~~~promql
count by (cluster, service, alertname) (
  ALERTS{alertstate="firing"}
)
~~~

To view the total firing alert instances per cluster:

~~~promql
count by (cluster) (
  ALERTS{alertstate="firing"}
)
~~~

If the deployed Alertmanager version exposes the `alertmanager_notifications_total` metric, you can track the notification rate by receiver and integration:

~~~promql
sum by (receiver, integration) (
  rate(alertmanager_notifications_total[5m])
)
~~~

Specific metrics and labels may vary by version or integration. Check the metrics endpoint of the running Alertmanager before adding queries to a dashboard. If you need to measure new alerts or new fingerprints, instrument the alert ingestion pipeline with a counter using bounded labels such as `cluster`, `service`, and `alertname`; do not use fingerprint as a Prometheus label because it creates high cardinality.

A storm dashboard should place these series side by side:

- Firing alert instances.
- New alert events per minute.
- Notifications per receiver/integration.
- Delivery failures/retries.
- Number of affected services and `alertname`s.
- Rule evaluation failures and scrape health.
- SLO impact or number of degraded user journeys.

Metrics help distinguish between "many alerts but few notifications," "few alerts but repeated notifications," and "many independent alerts because multiple services are genuinely impacted."

## 5. Use a Timeline to Find the Root Event

Arrange events by timestamp:

- Most recent deploy/configuration change.
- First alert firing.
- Time when node/zone/dependency changed state.
- Time when latency, error ratio, or queue age began deteriorating.
- Time when secondary alerts appeared.
- Time when notification rate spiked.
- Time when receivers started failing or retrying.

The first alert to appear is not necessarily the root cause. Scrape intervals, rule evaluation intervals, and notification delays can make the observed order differ from the actual order. Cross-check logs, traces, topology events, and change history.

Example:

| Time | Event | Interpretation |
|---|---|---|
| 02:14 | Network path to zone-a disconnected | Candidate root event |
| 02:15 | NodeNotReady and EndpointUnavailable firing | Infrastructure consequences |
| 02:16 | API timeouts and queue age rising | Service/dependency consequences |
| 02:17 | SLO fast-burn firing | User-impact signal |
| 02:18 | Notification rate spikes | Alerts fanning out to multiple receivers |

In this example, `NetworkPathUnavailable` or the zone-loss event may be the root signal; the other alerts describe impact across different layers. Do not delete all secondary alerts: the SLO fast-burn alert remains important to confirm user impact and prioritize response.

## 6. Quick Triage Decision Tree

When alert volume spikes abnormally, use the following sequence:

~~~mermaid
flowchart TD
    A[Alerts or notifications spike] --> B{Notifications rising while firing instances stay stable?}
    B -- Yes --> C[Check retries, receivers, route fan-out, and repeat interval]
    B -- No --> D{Multiple alerts share nearly identical labels?}
    D -- Yes --> E[Check HA replica labels and deduplication]
    D -- No --> F{Many different alertnames appear together?}
    F -- Yes --> G[Check topology, dependencies, and root event]
    F -- No --> H{Same alertname repeatedly firing/resolved?}
    H -- Yes --> I[Check threshold, for, window, and metric noise]
    H -- No --> J{One alertname has too many label combinations?}
    J -- Yes --> K[Check PromQL aggregation and label cardinality]
    J -- No --> L[Investigate rules, telemetry, and recent changes]
~~~

This is an initial triage tree, not a proof of root cause. A storm can have both fan-out and notification amplification at the same time. After initial classification, still verify with evidence and a timeline.

## 7. Handling an Ongoing Alert Storm

The first priority is protecting the ability to detect severe incidents and reducing load on the on-call engineer.

1. **Confirm scope:** identify affected clusters, services, regions, alertnames, and receivers.
2. **Find the root event:** cross-reference the timeline with topology, deployments, dependencies, and the telemetry pipeline.
3. **Protect critical signals:** keep SLO/user-impact pages and actionable root alerts; confirm who holds incident command.
4. **Classify the storm:** duplicate, fan-out, flapping, cardinality, notification amplification, or no-data.
5. **Reduce noise with narrow scope:** use grouping/inhibition or short silences for identified secondary alerts; record owner and expiration.
6. **Verify results:** monitor notification rate, firing instances, delivery failures, and SLIs after each change.
7. **Restore configuration:** remove temporary silences/mutes once conditions end; verify routes and alerts have returned.
8. **Record root cause:** create follow-ups to fix rules, labels, topology, integrations, or the monitoring pipeline.

Do not shut down all of Alertmanager, do not silence all `severity="page"` alerts, and do not bulk-delete alerts just to quiet the dashboard. If you must mute a group, choose narrow matchers by `service`/`cluster`/`alertname`, set an explicit expiry, and ensure a replacement root signal exists.

## 8. Grouping to Bundle Related Alerts

Grouping combines multiple alert instances into a single notification group based on selected labels. Example:

~~~yaml
route:
  receiver: central-oncall
  group_by: ["cluster", "service"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

With `group_by` above, alerts sharing the same `cluster` and `service` can be sent together in one notification. The on-call engineer still needs to see individual alerts in the payload so symptom differences are not missed.

Parameters:

- **group_by:** defines which labels form notification group boundaries.
- **group_wait:** wait time before the first notification so additional alerts can be batched together.
- **group_interval:** wait time before sending an update for an existing group.
- **repeat_interval:** interval before reminding about a group that is still firing.

There is no single `group_by` configuration that fits every team. Grouping by `cluster` and `service` may work when one team handles the whole service; if each region has an independent owner or action, keep `region`. If grouping is too broad, payloads may combine unrelated incidents; if too granular, storms still generate many notifications.

Grouping does not merge alerts with different fingerprints into a single alert instance. It only groups how notifications are presented.

## 9. Inhibition to Suppress Dependent Alerts

Inhibition suppresses notifications for a target alert when a source alert satisfies the matchers and the labels listed in `equal` match. For example, when a cluster is genuinely unavailable, some node/pod warning alerts may be known consequences:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="ClusterUnavailable"
      - severity="page"
    target_matchers:
      - alertname=~"NodeNotReady|PodUnavailable"
      - severity="warning"
    equal:
      - cluster
~~~

The rule above only illustrates a known relationship: `ClusterUnavailable` in the same cluster can inhibit certain node/pod warning alerts. Verify that matchers match actual alertnames and labels. Do not inhibit SLO/user-impact alerts if they still provide independent information about impact.

A good inhibition rule must answer:

- Which source alert proves the root condition?
- Which target alerts are dependent symptoms that may cause noise?
- Which labels must be equal to bound the scope?
- Does the target alert carry independent actionable information?
- When the source alert resolves, are target alerts allowed to notify again if still firing?

Inhibition does not delete alerts and does not stop rules from being evaluated. It controls notification delivery. If the source alert is wrong or too broad, inhibition can hide many necessary signals.

## 10. Use Silences Only Temporarily and with Narrow Scope

Silences are appropriate for known maintenance, controlled tests, or a group of secondary alerts under investigation that need short-term noise reduction. A silence must include:

- Specific matchers for the relevant cluster, service, alertname, or labels.
- Creator and responsible owner.
- Clear reason.
- Expiration time.
- Replacement signals to monitor critical impact.
- Plan to remove the silence and verify alerts afterward.

For example, during maintenance on node pool `pool-a`, a specific alert for that pool can be silenced during the approved maintenance window. Do not silence all alerts for a cluster if SLOs or security/critical paths still need monitoring.

Silences do not fix the cause of a storm. If the same alert continues causing noise after the silence expires, fix the rule, labels, or topology.

## 11. Causes in Prometheus and Alert Rules

Common rule mistakes that trigger storms:

| Mistake | Consequence | Fix |
|---|---|---|
| Threshold too close to noise floor | Alert flapping | Choose threshold based on baseline/SLO, add hysteresis |
| `for` too short | Brief spikes trigger pages | Use confirmation duration aligned with impact speed |
| Retaining `pod`/`instance` on service-level alerts | One incident creates many alert instances | Aggregate PromQL by actionable `service`/`region` |
| Dynamic labels or unique IDs | Fingerprint churn and growing cardinality | Keep labels stable; put dynamic data in annotations |
| Broad `absent()` or no-data usage | One telemetry source failure alerts on many objects | Scope by scrape pool/service and have a high-level pipeline alert |
| Miscopied rule labels | Fragmented routing or wrong owner | Validate labels and run rule unit tests |
| Overloaded rule evaluation | Missed iterations and delayed alerts | Reduce query cost, adjust intervals and Prometheus capacity |

For example, if the goal is alerting on the service-wide error ratio, aggregate along the routing dimensions:

~~~promql
sum by (service, environment, region) (
  rate(http_requests_total{outcome="error"}[5m])
)
/
sum by (service, environment, region) (
  rate(http_requests_total[5m])
)
~~~

If `pod` is retained, a service with 100 pods can create 100 alert instances for the same service-level issue. If detecting a specific pod is needed, create a separate rule with an appropriate severity and action.

## 12. Causes in Alertmanager and the Notification Pipeline

Check the following points:

- `group_by` is too granular, including replica or ephemeral labels.
- `group_wait` is too short, causing closely timed alerts to be sent as separate notifications.
- `repeat_interval` is too short compared to response/handling time.
- Child routes have unintended `continue`, sending one alert to multiple receivers without an explicit fan-out requirement.
- Multiple receivers integrate with the same channel.
- Alertmanager nodes are not in the same cluster or gossip/networking is broken.
- Webhook timeouts cause notification retries; the receiver does not handle requests idempotently.
- The receiver creates a new ticket for every re-delivery of the same payload.
- Alert resolved/firing mapping is broken in the integration.

Do not increase `repeat_interval` to hide delivery failures or missed acknowledgements. If on-call engineers did not receive a page, lengthening the reminder interval can delay response. Fix the cause of retries/duplicates and keep escalation policies in the on-call platform.

## 13. Use Metrics to Identify the Amplified Layer

A quick analysis method is comparing ratios:

| Observation | Likely cause | Investigation direction |
|---|---|---|
| Firing instances rise, notifications rise proportionally | Alert rule or root-event fan-out | Check `alertname`, labels, topology, and dependencies |
| Firing instances stable, notifications rise | Repeat/retry/receiver fan-out | Check Alertmanager routes and delivery |
| One `alertname` has very many label sets | Cardinality or per-instance rule | Check PromQL aggregation and labels |
| Many `alertname`s at the same time | Root event or telemetry pipeline | Build timeline and dependency map |
| One `alertname` changes state repeatedly | Flapping | Check threshold, window, `for`, and metric freshness |
| Same content in multiple channels | Receiver duplication or intentional fan-out | Check integrations, routes, and channel policy |

If there are multiple Alertmanager clusters, distinguish per-cluster metrics from total notifications hitting the same receiver. If an integration receives events from multiple sources, the dedup key must be stable per incident/group and the receiver must handle retries safely.

## 14. Preventing Alert Storms by Design

Before releasing a new rule:

1. Identify the action the on-call engineer needs to take.
2. Choose the alert identity level: service, region, cluster, or instance.
3. Keep only labels needed for identity and routing.
4. Put metric values, timestamps, URLs, and dynamic descriptions in annotations.
5. Choose thresholds based on SLI/SLO and baseline.
6. Choose `for`/window to filter noise without excessive delay.
7. Check grouping and route fan-out.
8. Define inhibition source/target if there is a clear dependency relationship.
9. Test firing, resolved, flapping, HA duplicates, and multiple instances.
10. Verify that receivers are idempotent and can handle large group payloads.

Use rule review or CI to validate required labels, severity, owner/team, runbook, and cardinality. Alerts without an owner or clear action should be fixed before enabling paging.

## 15. Testing Storms and Noise-Reduction Behavior

Use staging or simulated data to exercise these scenarios:

| Scenario | How to simulate | Expected result |
|---|---|---|
| HA duplicates | Two Prometheus replicas send the same alert | One alert identity after normalization and notifications are not duplicated |
| Dependency fan-out | Make a test dependency unavailable | Root alert and impact alerts are grouped; inhibition suppresses only the right secondary alerts |
| Flapping | Oscillate a metric around the threshold | Hysteresis/`for` reduces repeated notifications while still firing on sustained degradation |
| Cardinality | Create multiple pods/instances with the same symptom | Service-level rule aggregates properly; instance-level alert exists only when separate action is needed |
| Route fan-out | Enable a test route with multiple receivers | Receiver count matches policy, no unintended sends |
| Receiver retry | Cause a test webhook to time out then recover | Retries are recorded; receiver does not create duplicate tickets/incidents |
| No-data | Stop scraping one pool in test environment | Telemetry pipeline alert has clear scope, does not hide independent SLO alerts |
| Silence expiry | Create a silence with a short TTL | Alert notifies again after the silence expires if still firing |

Measure alert instances, notifications, delivery failures, incidents created, and time to page the on-call engineer. A test that only checks YAML validity does not prove the notification path works properly.

## 16. Alert Storm Handling Checklist

- [ ] Identify start time and affected cluster/service/receiver scope.
- [ ] Count alert instances, notifications, and incidents separately.
- [ ] Classify as duplicate, fan-out, flapping, cardinality, retry, or no-data.
- [ ] Build a timeline with deploy, topology, dependency, and telemetry events.
- [ ] Identify the root event and keep critical user-impact/SLO alerts.
- [ ] Use grouping to bundle notifications by response context.
- [ ] Use inhibition only for verified dependent alerts.
- [ ] Create silences with narrow matchers, owner, reason, and expiration.
- [ ] Check labels, `for`, threshold, route, `continue`, and repeat interval.
- [ ] Check Alertmanager HA, receiver retries, and idempotency.
- [ ] Monitor notification rate and SLIs after each change.
- [ ] Remove temporary suppression and confirm alerts recover.
- [ ] Create follow-ups to fix the root cause and add regression tests.

## Conclusion

Alert storms can arise from duplicates across monitoring replicas, fan-out from a root incident, flapping around thresholds, label cardinality, notification amplification, or telemetry pipeline failures. Count alert instances, notifications, and incidents separately; use a timeline and topology to locate the root event. Grouping bundles related alerts, inhibition suppresses verified secondary symptoms, and silences should only be used temporarily with clear scope and expiration. Keep actionable SLO and user-impact signals, then fix the rules, labels, routing, or integrations so the storm does not recur.
