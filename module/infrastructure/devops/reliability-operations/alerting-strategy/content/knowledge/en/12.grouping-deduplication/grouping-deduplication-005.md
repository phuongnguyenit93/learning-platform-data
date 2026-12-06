# Deduplicating Notifications from Replicated Monitoring Systems

In production, a service is often monitored by multiple Prometheus replicas for high availability. When the same alert condition occurs across those replicas, each Prometheus may send an alert to Alertmanager. If those alerts carry different identities or Alertmanager instances do not coordinate state, the on-call team may receive multiple notifications for the same incident.

**Deduplication** helps the system recognize alerts with the same identity and avoid sending multiple identical notifications. However, deduplication differs from **grouping**: deduplication unifies submissions of the same alert instance, whereas grouping combines multiple alert instances into a notification group. In the **DEVOPS_ALERTING_STRATEGY** module, both must be designed alongside stable labels, Prometheus HA, and Alertmanager clustering so alerts reach the right on-call team without noise.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how an alert fingerprint is derived from the alert name and label set.
2. Distinguish deduplication, grouping, inhibition, silences, and notification delivery retries.
3. Configure Prometheus HA to drop replica-identifying labels before sending alerts.
4. Design an Alertmanager cluster so nodes coordinate notification and silence state.
5. Identify labels that break deduplication or mistakenly merge independent incidents.
6. Test the path from two Prometheus replicas to a single notification.

## 1. Why Can Replicated Monitoring Produce Duplicate Notifications?

Suppose two Prometheus replicas scrape the same set of services and evaluate the same `CheckoutErrorRatioHigh` rule. When the error ratio crosses the threshold, both `prometheus-a` and `prometheus-b` detect the condition and send alerts to Alertmanager.

If both alerts have the same `alertname` and the same label set, they produce the same fingerprint. Alertmanager recognizes them as two submissions of the same alert instance. If each alert carries an extra differing label such as `prometheus_replica="prometheus-a"` and `prometheus_replica="prometheus-b"`, their fingerprints differ. Alertmanager then treats them as two separate alerts, even though the cause and alert expression are identical.

An HA setup typically requires three coordinated layers:

1. **Prometheus replicas:** evaluate the same rules and send alerts to all Alertmanager nodes.
2. **Label normalization:** drop labels used solely to identify a Prometheus replica before sending alerts, so the same condition produces the same label set.
3. **Alertmanager cluster:** nodes share required state to coordinate silences and notification logs, preventing each node from sending an independent notification.

If only one of these layers is present, duplicate notifications can still occur. For example, replica labels might be dropped while two Alertmanagers run independently without exchanging state; or the Alertmanager cluster works properly, yet a `replica` label still gives the two alerts different fingerprints.

## 2. Alert Identity and Fingerprints

In Prometheus, an alert instance is identified by the alert name plus the label set produced after rule evaluation. Alertmanager uses the received label set to compute a fingerprint identifying the alert. The fingerprint remains stable as long as the label set remains stable.

For example, two Prometheus instances send alerts with these labels:

~~~yaml
# Alert from prometheus-a
alertname: CheckoutErrorRatioHigh
service: checkout
environment: production
team: commerce-platform
severity: page

# Alert from prometheus-b
alertname: CheckoutErrorRatioHigh
service: checkout
environment: production
team: commerce-platform
severity: page
~~~

Both alerts have identical label sets, so they share the same identity. If the alert from the second replica adds `prometheus_replica: prometheus-b`, the identity changes. Similarly, labels such as `instance`, `pod`, or `endpoint` can split the alert into multiple instances if they remain in the expression result.

Dynamic values like the current error ratio, latency, or timestamp belong in annotations. Putting measured values into a label can generate a new fingerprint every time the value changes. In HA setups, this is a common reason Alertmanager fails to recognize submissions as the same alert.

## 3. Distinguishing Deduplication from Other Noise-Reduction Mechanisms

The mechanisms below are often used together, yet they solve different problems:

| Mechanism | What Does It Handle? | Example |
|---|---|---|
| **Deduplication** | Multiple submissions sharing the same alert identity are treated as one alert instance | Two Prometheus replicas send `CheckoutErrorRatioHigh` with identical labels |
| **Grouping** | Multiple alert instances are combined into a single notification group | Alerts from multiple services in the same cluster sent in one grouped notification |
| **Inhibition** | Suppresses notifications for secondary alerts when a source alert meets conditions | Cluster connectivity loss suppresses dependent alerts in the same cluster |
| **Silence** | Temporarily mutes notifications for alerts matching label matchers for a set duration | Muting service alerts during an approved maintenance window |
| **Notification retry** | Resends when the receiver or network fails to respond successfully | Webhook temporarily fails to connect and Alertmanager retries |

Grouping does not perform deduplication on its own. If two alerts have different fingerprints while matching the same `group_by`, they may appear in the same notification, yet the payload may still contain two alerts. Inhibition and silences do not fix alert identity either; they only control notification delivery. Retries address delivery failures, not two sources emitting the same alert.

## 4. Dropping Replica Labels from Prometheus HA Alerts

Prometheus HA typically uses `external_labels` to identify the cluster and replica. A cluster label may be necessary to distinguish monitoring environments, whereas a replica label only identifies the Prometheus copy and generally should not participate in alert identity.

Example configuration for one replica:

~~~yaml
global:
  external_labels:
    cluster: prod-eu
    prometheus_replica: prometheus-a

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-a:9093
            - alertmanager-b:9093
~~~

The other replica uses the same `cluster: prod-eu` but sets `prometheus_replica: prometheus-b`. `alert_relabel_configs` drops the `prometheus_replica` label before sending alerts. Thus, both replicas send alerts with the exact same remaining label set.

Points to note:

- Drop only the label identifying the monitoring replica. Do not strip `region`, `service`, `cluster`, or labels distinguishing incident scope if they are required for routing and response.
- The `regex` name must match the actual external label name exactly.
- Configuration must be applied consistently across all Prometheus replicas.
- Do not drop a label if it represents two independent sources or failure scopes that require separate handling.
- After normalization, inspect the final labels Alertmanager actually receives rather than relying only on source configuration.

`alert_relabel_configs` applies to alerts before they are sent to Alertmanager. This is the right place to normalize HA labels. Do not try to work around replica labels by adjusting `group_by`, because grouping does not merge two fingerprints into one.

## 5. Aggregating Expressions to Avoid Per-Application-Replica Alerts

In addition to Prometheus replicas, target labels such as `instance` or `pod` can produce multiple alerts for a single service-level outage. If the goal is to alert on service-wide error ratio, the expression should aggregate instances and retain only required dimensions.

For example:

~~~promql
sum by (service, environment, region) (
  rate(http_server_requests_total{
    environment="production",
    outcome="bad"
  }[5m])
)
/
sum by (service, environment, region) (
  rate(http_server_requests_total{
    environment="production"
  }[5m])
)
~~~

The expression retains `service`, `environment`, and `region` while dropping `instance` or `pod` from the result. When the same condition is evaluated across Prometheus replicas, the alerts share the same identity after Prometheus replica labels are dropped.

If the goal is to alert on a specific pod or shard, keeping the corresponding label is appropriate. Do not strip every partitioning label solely to achieve a single notification. Decide alert identity granularity based on the action the on-call engineer needs to take: recover the entire service, handle a region, or inspect a single instance.

## 6. Configuring an Alertmanager Cluster

Prometheus should send alerts to all Alertmanager nodes within the same HA cluster. Alertmanager nodes must join the same cluster and exchange state via peer/gossip protocols to synchronize silence and notification log information.

Illustrative startup commands for two nodes:

~~~bash
# Node A
alertmanager \
  --config.file=/etc/alertmanager/alertmanager.yml \
  --cluster.listen-address=0.0.0.0:9094 \
  --cluster.peer=alertmanager-b:9094

# Node B
alertmanager \
  --config.file=/etc/alertmanager/alertmanager.yml \
  --cluster.listen-address=0.0.0.0:9094 \
  --cluster.peer=alertmanager-a:9094
~~~

The addresses and flags above are examples. In real deployments, configure peer discovery or peer lists per platform requirements, ensure nodes can communicate over the cluster port, and verify cluster status after startup.

Prometheus can be configured to send alerts to multiple Alertmanager endpoints:

~~~yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-a:9093
            - alertmanager-b:9093
~~~

Do not deploy two independent Alertmanager clusters and expect them to coordinate notification deduplication automatically. If nodes do not share state, each cluster may deliver the same notification to receivers. Check cluster membership, networking, notification logs, and peer status when testing HA.

## 7. Grouping Still Needs Design After Deduplication

After removing replica labels and ensuring identical alerts share the same fingerprint, grouping decides which distinct alerts are bundled into a notification.

For example:

~~~yaml
route:
  receiver: default-notifications
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Parameter meanings:

- `group_by`: set of labels used to define the notification group.
- `group_wait`: wait time before the first notification so related alerts can be grouped.
- `group_interval`: wait period before sending an update for an existing group.
- `repeat_interval`: duration before repeating a notification if the group stays firing.

Do not include the Prometheus replica label in `group_by`. If that label persists, grouping can split by replica. Also avoid setting `group_by: ["..."]` by default if your goal is to combine related alerts; that setting preserves every label and turns each alert into its own group.

Choose grouping based on the recipient's workflow. If a team handles service-level incidents, grouping by `service` and `environment` is typically helpful. If each region has an independent on-call rotation or recovery procedure, keeping `region` in `group_by` may fit better.

## 8. Cases Where Two Alerts Should Not Be Deduplicated

Not every pair of alerts with the same name is a duplicate. Two regions may suffer independent outages; two operations may have different SLOs; or two clusters may share the same failure type while requiring different teams to respond.

Deliberately retain distinguishing labels when:

- Each region has its own SLO, owner, or recovery action.
- Each cluster is an independent failure domain.
- Each operation requires a separate threshold, severity, or runbook.
- One alert reflects the state of a service while the other reflects a different dependency.
- On-call needs to know exactly which instance/shard requires attention.

For example, two alerts with `alertname=ServiceUnavailable`, where one has `region=eu-west` and the other has `region=ap-southeast`, represent two distinct scopes. Dropping the region label could cause Alertmanager to treat them as one alert and mask an independent outage.

The principle is to remove identifiers of monitoring replicas while preserving identifiers of service or incident scope requiring action. Deduplication should only merge alerts that genuinely represent the same operational condition.

## 9. Receivers and Retry Handling

Even when Alertmanager properly deduplicates alerts, receivers still need to handle notifications resent due to timeouts or network failures. Internal webhook/ticket systems should implement idempotency so a retry does not create multiple identical incidents or tickets.

Recommended practices:

- Store `groupKey`, notification state, and individual alert fingerprints if the receiver needs reconciliation.
- Use a stable idempotency key based on the notification group and processing state, per the receiver's contract.
- Upon receiving the same event again, update the existing record rather than creating a new ticket.
- Distinguish firing, resolved, and reminder notifications; each type may require a different action.
- Log delivery outcomes, response codes, and retry attempts to investigate delivery issues.

Do not assume the notification system guarantees end-to-end exactly-once delivery. Design receivers to tolerate duplicate payload deliveries without ignoring new states like `resolved` or another alert joining the same group.

## 10. Checking Labels Before Enabling HA Deduplication

Before rollout, sample an alert from each Prometheus replica and compare full label sets after relabeling. Verify:

1. `alertname` matches across replicas.
2. `service`, `environment`, `cluster`, `region`, `team`, and `severity` match when representing the same condition.
3. Replica labels such as `prometheus_replica` have been dropped from outgoing alerts.
4. Labels like `instance`, `pod`, or `endpoint` remain only when separate per-instance alerts are intended.
5. Dynamic values like `$value`, timestamps, and descriptions reside in annotations.
6. Independent alerts in different regions or clusters still carry distinguishing labels.
7. All Prometheus replicas send to the exact same set of Alertmanager endpoints.
8. Alertmanager nodes share a cluster and can exchange state.
9. Receivers handle notification retries idempotently.

If labels differ unexpectedly, determine which labels genuinely denote incident scope and which merely identify monitoring copies. Never bulk-drop labels arbitrarily just to force identical fingerprints.

## 11. End-to-End Deduplication Test Scenarios

Testing should take place in staging or a controlled test environment.

| Scenario | How to Reproduce | Expected Result |
|---|---|---|
| Same alert from two Prometheus replicas | Trigger the same rule and labels on both replicas | Alertmanager sees identical fingerprints; receiver gets one notification for the same group/state |
| Replica label not dropped | Temporarily test config with `prometheus_replica` in alert labels | Two distinct fingerprints; two alert instances appear in the same or separate notification groups |
| Two regions failing independently | Trigger alerts with different `region` values | Two alerts kept separate if `region` represents an actionable scope |
| Multiple distinct alerts in same service | Trigger two `alertname`s in the same service | Grouping bundles per `group_by`, yet payload still lists each alert |
| Alertmanager node disconnects | Stop one node or isolate a peer in test | Verify delivery continues via remaining node and cluster state recovers |
| Temporary receiver failure | Make webhook fail temporarily, then recover | Retries do not create duplicate tickets/incidents thanks to idempotency |
| Alert transitions to resolved | Clear the alert condition | Resolved status is processed accurately, not confused with duplicate firing |

Measure actual notifications arriving at the receiver rather than just counting alerts in the UI. Inspect fingerprints, group keys, firing/resolved statuses, and payload contents. After testing, restore configuration and confirm peers converge to a stable state.

## 12. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Keeping replica label on alerts | Two Prometheus replicas generate different fingerprints | Use `alert_relabel_configs` to drop the exact replica label |
| Using grouping alone to handle replicas | One notification group can still contain duplicate alert instances | Normalize labels to deduplicate first, then group |
| Alertmanager nodes not clustered | Each node sends separate notifications and silences do not sync | Check peer discovery, networking, and notification logs |
| Dropping `region` or `cluster` labels too | Independent incidents get merged | Drop only labels identifying monitoring replicas |
| Keeping `instance` for service-level alerts | One incident creates alerts per instance | Aggregate in PromQL if action is service-level |
| Putting measured values in labels | Fingerprint changes on every evaluation | Move dynamic values into annotations |
| Non-idempotent receiver | Retries create duplicate tickets or incidents | Use idempotency keys and update existing records |
| Not testing resolved alerts | Receiver keeps incidents open or closes them incorrectly | Test firing, reminder, and resolved states |

## 13. Pre-Release Checklist

- [ ] Prometheus replicas evaluate identical rules with clear `external_labels` configuration.
- [ ] Replica-identifying labels are stripped before sending alerts.
- [ ] Post-relabel labels for the same alert match across replicas.
- [ ] Labels denoting independent failure scopes such as `service`, `cluster`, or `region` are preserved.
- [ ] PromQL expressions aggregate at the service level or retain `instance` only when separate handling is needed.
- [ ] Prometheus sends to all Alertmanager nodes in the same HA cluster.
- [ ] Alertmanager nodes exchange cluster state and notification logs.
- [ ] `group_by` is chosen to match how the on-call team handles alerts.
- [ ] Receivers tolerate notification retries and process idempotently.
- [ ] Tested duplicates, independent alerts, firing, resolved, and node failures.

## Conclusion

Deduplicating notifications from replicated monitoring systems starts with a stable alert identity. Prometheus HA must strip labels used solely to identify replicas before sending alerts, while keeping labels that distinguish genuine incident scopes. Alertmanager nodes must run in the same cluster to coordinate notification logs and silences; grouping then bundles distinct alerts according to handling context. Receivers must tolerate retries using idempotency. By properly separating deduplication from grouping and testing both independent and replicated scenarios, the on-call team receives a single notification for the same condition while retaining full visibility into issues needing separate attention.
