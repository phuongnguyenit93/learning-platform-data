# Deduplication Across Multiple Prometheus and Alertmanager Replicas

A high-availability monitoring system typically runs multiple Prometheus replicas and multiple Alertmanager replicas. Two Prometheus instances in an HA pair can scrape the same targets and evaluate the same alert rules; two Alertmanagers in an HA cluster can receive the same alert. While this architecture keeps detection and alerting working when an instance fails, it introduces the risk of sending duplicate notifications for the same incident.

To deduplicate properly, you must understand which layers an alert passes through and what each layer owns. Prometheus replicas must emit alerts with identical identities; Alertmanager peers must coordinate notification state across the cluster; and grouping configuration must reflect how the on-call team wants to receive information. Simply adding replicas without standardizing labels and delivery paths can trigger duplicate pages, mask independent incidents, or drop alerts when a node is isolated.

This lesson belongs to the **Prometheus and Alertmanager** chapter of the **DEVOPS_ALERTING_STRATEGY** module—designing actionable operational alerts grounded in service health, SLOs, and user impact.

After this lesson, operators will be able to:

- Distinguish alert deduplication across Prometheus HA replicas, notification coordination among Alertmanager peers, and notification grouping.
- Design external labels so replicas of the same cluster share a common identity while each replica remains identifiable.
- Drop replica labels from outgoing alerts when the architecture requires two Prometheus instances to produce the same alert fingerprint.
- Configure Prometheus to send alerts to all Alertmanager replicas in an HA cluster.
- Verify cluster gossip, notification logs, routes, receivers, and network partition scenarios.
- Distinguish alert deduplication from metric data deduplication in Thanos, Mimir, or equivalent systems.

## 1. Three Distinct Layers to Separate

From a metric to a notification, three separate problems exist:

1. **Alert identity deduplication:** two Prometheus instances evaluating the same rule for the same incident must emit alerts with identical identifying label sets. If each replica attaches a different label, Alertmanager treats them as two distinct alerts.
2. **Notification deduplication in Alertmanager HA:** multiple Alertmanager peers receive the same alert and coordinate to send only one notification based on synchronized state. Peers share cluster state and the notification log.
3. **Notification grouping:** multiple distinct alerts can be batched into a single notification based on chosen labels. Grouping cuts notification volume, but does not merge distinct alerts into one identical alert.

These three layers complement one another. Grouping cannot fix differing replica labels when the goal is an identical fingerprint. Alertmanager HA cannot guess that two alerts from two Prometheus instances represent one incident if their label sets differ. Inhibition is not a deduplication mechanism either; it suppresses target alert notifications when a qualifying source alert fires.

| Layer | Problem | Primary mechanism |
|---|---|---|
| Prometheus HA | Two evaluators emit alerts with different labels | Consistent external labels and alert relabeling |
| Alertmanager HA | Multiple peers receive the same alert | Cluster gossip and notification log |
| Notification grouping | Many valid alerts produce too many notices | `group_by`, `group_wait`, `group_interval`, `repeat_interval` |

## 2. Typical HA Architecture

A Prometheus HA pair typically runs identical rule files and scrapes the same target set. Each replica carries its own identifying label for queries or source diagnostics. Both replicas share a `cluster` label representing the same logical cluster.

Multiple Alertmanager replicas run as a cluster. Each Prometheus sends alerts to all Alertmanager peers rather than going through a load balancer that picks only one node. Alertmanager peers exchange state over gossip to synchronize silences and the notification log.

~~~mermaid
flowchart TB
  T["Targets / Exporters"] --> P1["Prometheus A"]
  T --> P2["Prometheus B"]
  P1 -->|Label-normalized alert| A1["Alertmanager A"]
  P1 -->|Label-normalized alert| A2["Alertmanager B"]
  P2 -->|Label-normalized alert| A1
  P2 -->|Label-normalized alert| A2
  A1 <-->|Cluster gossip / notification state| A2
  A1 --> N["Notification receiver"]
  A2 --> N
~~~

In this architecture:

- Prometheus A and B must share identical rule logic, target scope, and alert label definitions.
- The `cluster` label must match across both replicas because they represent the same logical cluster.
- The replica label must differ to identify the scrape source or support the query layer.
- Before sending alerts, drop the replica label if both copies must generate the same fingerprint at Alertmanager.
- All Alertmanager peers in the cluster must run compatible configurations and reach one another over the cluster network.
- Every Prometheus must know the addresses of all Alertmanager peers.

If Prometheus A and B actually scrape different shards or evaluate different rules, they are not equivalent replicas for the same alert set. Never drop a label that distinguishes data scope mechanically; doing so can merge two independent incidents or hide unscraped shards.

## 3. Understanding Fingerprints and External Labels

Alertmanager identifies an alert by its label set. Alerts with the same `alertname` that differ by even one label are treated as two distinct alerts. Annotations such as `summary` or `description` provide explanatory text and do not define alert identity.

For example, two replicas generate the same alert with differing labels:

~~~yaml
# Alert from Prometheus A
labels:
  alertname: ApiErrorRateHigh
  cluster: prod-ap-southeast-1
  service: checkout
  severity: critical
  prometheus_replica: prometheus-a
~~~

~~~yaml
# Alert from Prometheus B
labels:
  alertname: ApiErrorRateHigh
  cluster: prod-ap-southeast-1
  service: checkout
  severity: critical
  prometheus_replica: prometheus-b
~~~

These two alerts differ on `prometheus_replica`, giving them different fingerprints. Alertmanager cannot treat them as the same alert merely because `alertname`, `cluster`, and `service` match.

External labels attach metadata to data or alerts sent out of Prometheus. In an HA pair, use:

- **`cluster`:** identical across replicas of the same logical cluster.
- **`prometheus_replica`:** unique per replica.
- Other labels such as `environment`, `region`, or `tenant`: consistent with actual scope.

Example configuration on Prometheus A:

~~~yaml
global:
  external_labels:
    cluster: prod-ap-southeast-1
    prometheus_replica: prometheus-a
~~~

On Prometheus B, keep `cluster` identical and change the replica label:

~~~yaml
global:
  external_labels:
    cluster: prod-ap-southeast-1
    prometheus_replica: prometheus-b
~~~

Never give two replicas of the same HA pair different `cluster` labels. If A uses `prod-a` while B uses `prod-b`, alerts still have different fingerprints even after dropping the replica label.

Conversely, two independent clusters must have distinct `cluster` labels. For example, production in `ap-southeast-1` and `eu-west-1` are separate logical clusters and should keep separate `cluster` labels. Dropping the `cluster` label as well would merge alerts with matching `alertname`/`service` across independent clusters.

## 4. Normalizing Alerts Before Sending to Alertmanager

In Prometheus, `alert_relabel_configs` applies relabel rules to alerts prior to sending them to Alertmanager. This is the right place to drop replica-only identification labels while keeping `cluster` and incident-scoping labels.

Complete example on Prometheus A:

~~~yaml
global:
  external_labels:
    cluster: prod-ap-southeast-1
    prometheus_replica: prometheus-a

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica

  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-1:9093
            - alertmanager-2:9093
            - alertmanager-3:9093
~~~

Prometheus B uses the same configuration, changing only `prometheus_replica` to `prometheus-b`. Both drop `prometheus_replica` before dispatching alerts. After relabeling, the emitted alerts share an identical identifying label set:

~~~yaml
labels:
  alertname: ApiErrorRateHigh
  cluster: prod-ap-southeast-1
  service: checkout
  severity: critical
~~~

Do not drop `cluster`, `service`, `region`, or business labels required to distinguish incident scope. If rules generate labels like `replica`, `pod`, or `instance` that should not fragment alert identity, evaluate and normalize them in the same pipeline. High-cardinality or continuously changing labels belong in logs/traces rather than alert identities.

Key notes when using alert relabeling:

- Relabel rules run before dispatch, so verify the actual label set received at Alertmanager or a staging receiver.
- The `labeldrop` regex must match only the intended replica label; never use an overly broad pattern like `.*`.
- Never drop `cluster` when multiple independent clusters report to the same Alertmanager.
- Both Prometheus replicas must share identical relabel rules so one replica never skips normalization.
- Annotations should come from the same rule logic; avoid embedding the replica name in `summary` if you do not want notification text to vary by source.

If your stack uses Mimir or Cortex with a dedicated HA tracker, follow that platform's cluster/replica label model and leader election mechanism. In architectures with an HA tracker, never drop the replica label before the tracker uses it to identify replicas and elect a leader. The `alert_relabel_configs` example above applies to standard Prometheus-to-Alertmanager direct delivery.

## 5. Configuring the Alertmanager HA Cluster

Alertmanager replicas must join the same gossip cluster. Each instance needs a cluster address reachable by all other peers. Typically the cluster port is `9094`; allow both TCP and UDP between peers as required by your deployment.

Example startup for `alertmanager-1`; list the other peers without listing the node itself as a peer:

~~~bash
alertmanager \
  --config.file=alertmanager.yml \
  --cluster.listen-address=0.0.0.0:9094 \
  --cluster.peer=alertmanager-2:9094 \
  --cluster.peer=alertmanager-3:9094
~~~

In real deployments, each node must advertise a reachable address and configure the remaining peers to match topology. For instance, `alertmanager-2` lists `alertmanager-1` and `alertmanager-3`. Never list addresses unresolvable from peers. Verify firewalls, DNS, network policies, TCP/UDP ports, and cluster logs as nodes join or leave.

Operational principles:

- All replicas in the cluster run compatible route, receiver, inhibition, and grouping configurations.
- Peers must communicate over the cluster network, even when notification receivers remain reachable.
- Silences and notification state must synchronize across peers.
- Never run separate, unclustered Alertmanager groups targeting the same receiver while expecting them to coordinate deduplication.
- Monitor active peer count and cluster health after every deploy, restart, or network policy change.

Alertmanager HA does not provide strict exactly-once delivery. During network partitions, unconverged gossip, node restarts, or unshared notification logs, duplicate notifications can occur. For receivers that create tickets or trigger workflows, use an idempotency key derived from alert identity and group context to prevent duplicate side effects.

## 6. Sending Alerts to All Alertmanager Peers

Prometheus must deliver each alert to every Alertmanager instance in the HA cluster. Endpoint lists are either configured statically or returned in full by service discovery.

Example:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica

  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-1:9093
            - alertmanager-2:9093
            - alertmanager-3:9093
~~~

Do not place a load balancer that forwards each request to only a single Alertmanager node when every peer needs to receive alerts. When Prometheus sends to the full peer list, every Alertmanager can participate in notification handling and share state with the others.

When using service discovery, verify discovery returns all active endpoints. Also test what happens when one Alertmanager becomes unreachable: Prometheus must continue reaching the remaining peers, and the cluster must retain enough healthy members to keep coordinating.

Do not confuse Alertmanager's HTTP port (typically `9093`) with its cluster gossip port (typically `9094`). Prometheus sends alerts to the HTTP endpoint; Alertmanager peers exchange state over the cluster port. Opening one port does not substitute for the other.

## 7. Grouping and Notification Deduplication

Alertmanager grouping creates a group from alerts matching the same values for labels declared in `group_by`. The group dispatches as a single notification that may contain multiple distinct alerts.

Example:

~~~yaml
route:
  receiver: platform-oncall
  group_by:
    - alertname
    - cluster
    - service
    - severity
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

This configuration groups alerts sharing the same name, cluster, service, and severity. Alerts from different regions can enter the same group when `region` is omitted from `group_by`. That works well when one notification summarizes a service-wide multi-region outage. If responders act separately per region, include `region` in `group_by`.

Grouping is not the same as deduplication:

- Two Prometheus replicas generating identical alert label sets after dropping the replica label: one alert identity, eligible for deduplication.
- Two regions firing the same `alertname`/`service` with differing `cluster` or `region`: two distinct alert identities.
- Multiple distinct alerts placed into one group: one notification containing multiple alerts, not a single collapsed alert.
- If `group_by` is `'...'`, every full label set becomes its own group, losing grouping benefits and multiplying notifications.

Choose `group_by` based on responder action. If alerts across multiple clusters should combine into one global notice, omit `cluster` from `group_by` while retaining `cluster` in alert labels. That groups notifications while preserving each alert's distinct identity and origin. Only drop `cluster` from `group_by` when responders handle those regions together as a single incident.

Timing parameters also govern notification volume:

- **`group_wait`:** pause before the initial notification so related alerts in the group can arrive.
- **`group_interval`:** interval between update sends for an existing group.
- **`repeat_interval`:** reminder interval while a group remains firing.

Too-short values amplify repeated notifications; too-long values delay fresh updates. Tune them to detection targets and responder policies.

## 8. Alertmanager Deduplication and Cluster Limits

When Alertmanager peers receive the same alert, the cluster uses shared state to coordinate notification delivery. The notification log tells peers when a group was last sent and when it is next due. When the cluster is healthy and configurations match, peers avoid resending duplicate notifications just because multiple nodes received the same alert.

Even so, do not treat this as an exactly-once guarantee. Duplicates can occur when:

- A network partition prevents peers from exchanging notification logs.
- A newly started node has not yet synchronized state.
- Two independent Alertmanager clusters receive the same alert and target the same receiver.
- Route or receiver configurations differ across peers.
- Prometheus replicas emit differing label sets due to inconsistent replica, region, or cluster labels.
- Slow receivers or timeouts trigger retries.

When building receivers, enforce idempotency if the destination system supports it. For example, an incident-creation workflow can check the alert fingerprint alongside group context and existing open incidents before opening a new ticket. Idempotency keys must retain dimensions distinguishing `cluster`, `alertname`, and `service`; never strip meaningful scope labels merely to shorten keys.

If two independent Alertmanager clusters are deployed for separate environments or regions, they do not share notification logs. To produce a single cross-cluster notification, use a centralized Alertmanager architecture or an integration layer with deduplication logic. Never expect two standalone clusters to coordinate solely because they share a receiver URL.

## 9. Distinguishing Alert Deduplication from Metric Data Deduplication

Systems may run Thanos, Mimir, Cortex, or similar solutions to query metrics across multiple Prometheus replicas. The query layer can recognize the replica label and merge equivalent series so dashboards do not plot two identical lines.

That is metric data deduplication at the query layer. It does not automatically guarantee that alerts sent to Alertmanager share identical fingerprints. Direct alert paths from Prometheus to Alertmanager may still carry the replica label.

Verify each path separately:

- **Metrics query:** the replica label identifies HA series and is handled properly by the query layer.
- **Alert evaluation:** verify which replicas evaluate the rule and whether they use identical data and config.
- **Alert delivery:** verify label sets after external labels and alert relabeling are identical across replicas.
- **Notification:** verify Alertmanager peers share cluster state, routes, and receivers.

With Mimir/Cortex HA trackers, the replica label typically selects the active replica for a Prometheus HA group. That differs from two Prometheus instances dispatching alerts directly to Alertmanager. Follow your platform's HA tracker configuration; never apply `labeldrop` from direct-Prometheus examples if doing so removes the label the tracker needs to distinguish leader from follower.

## 10. Safe Deployment Workflow

When adding replicas or modifying deduplication rules, roll out layer by layer so faults are easy to isolate:

1. **Confirm topology:** document which Prometheus pairs belong to the same cluster, which Alertmanager peers form each cluster, and which independent clusters merely share destinations.
2. **Standardize labels:** align `cluster`, `prometheus_replica`, `region`, `environment`, and routing labels.
3. **Verify rules:** ensure Prometheus replicas share identical rule files, identical external labels except the replica label, and identical evaluation logic.
4. **Add alert relabeling:** drop the replica label on outgoing alerts in direct-delivery setups while keeping `cluster` and scoping labels.
5. **Mesh Alertmanager peers:** configure cluster gossip, DNS, ports, and network policies.
6. **Connect Prometheus:** point every Prometheus replica to all Alertmanager endpoints.
7. **Review grouping:** confirm whether grouping should key on `cluster`, `region`, `service`, or `owner_team`.
8. **Test notifications:** trigger a test alert with matching labels from both Prometheus replicas and verify the receiver gets a single notification under healthy cluster conditions.
9. **Test HA failures:** stop one Prometheus, stop one Alertmanager, and simulate peer disconnects in staging; verify alerts still deliver and observe duplicate behavior during partitions.
10. **Roll out progressively:** watch notification counts, delivery errors, peer health, and responder feedback before expanding cluster-wide.

Avoid changing external labels, alert relabeling, grouping, and peer topology all at once unless you can isolate causes when outcomes break. Keep before/after configs and a rollback plan for every change.

## 11. Deduplication Test Matrix

| Scenario | Expected outcome | What to inspect |
|---|---|---|
| Two Prometheus replicas fire the same alert | Identical label set after alert relabeling | Fingerprint, `cluster` label, and replica label dropped |
| Two replicas have different `cluster` external labels | Not merged as one HA pair | Catch cluster config mismatch |
| Two independent clusters fire same `alertname`/`service` | Two separate alerts preserved | `cluster` label remains intact |
| Two Alertmanager peers receive the same alert | Single notification under healthy cluster | Notification log and peer membership |
| One Alertmanager node stops | Remaining peers keep receiving and processing | Prometheus targets all endpoints, peer health |
| Cluster gossip partitioned | Duplicate notices possible; cluster health alert fires | Network partition, logs, and receiver idempotency |
| `group_by` omits `region` | One notification can hold alerts from multiple regions | Individual alerts preserved inside the group |
| `group_by` includes `region` | Notifications split per region | Per-region recovery actions |
| Receiver timeout | Retries or resends may occur | Idempotency and delivery failures |
| Rule edited on only one replica | Alerts may differ in labels or firing conditions | Rule file sync and rollout |

Useful configuration validation commands:

~~~bash
promtool check config prometheus.yml
promtool check rules rules.yml
amtool check-config alertmanager.yml
~~~

If rule unit tests exist, run `promtool test rules` with sample data to verify alert conditions and output labels. Then inspect live alerts in Alertmanager or a staging receiver to confirm alert relabeling drops the replica label while retaining `cluster`.

Operational checks to monitor:

- Number of Alertmanager peers joined to the cluster and gossip health.
- Firing alert counts, notifications sent, and notification failures.
- Notification send queue length and firing-to-notification latency.
- Duplicate notification rate at receivers or ticketing systems.
- Alerts missing `cluster`, `service`, or owner labels.
- Rule and external label drift across Prometheus replicas.

Exact metric names and status endpoints can vary by version. Check the `/metrics` endpoint and documentation for your deployed version to choose matching metrics; never take the absence of visible duplicates as proof of cluster health if peer membership or delivery queues are broken.

## 12. Common Mistakes and Fixes

- **Leaving replica labels on alerts:** two Prometheus instances produce different fingerprints. Use `alert_relabel_configs` to drop only the replica label before direct delivery to Alertmanager.
- **Differing `cluster` labels across HA replicas:** alerts fail to match as one HA pair. Sync `cluster` labels and vary only the replica label.
- **Dropping `cluster` labels across independent clusters:** alerts from separate clusters merge erroneously. Keep `cluster` to distinguish blast radius.
- **Pointing Prometheus at only one Alertmanager:** backup nodes miss alerts and failover fails. List all peers.
- **Putting a load balancer in front of Alertmanager:** each alert reaches only one node, undermining peer receipt. Send directly to every peer per HA guidance.
- **Alertmanager peers not meshed in the same cluster:** each unclustered node fires independently. Check peer discovery, TCP/UDP ports, and cluster identity.
- **Configuration drift across Alertmanager peers:** differing routes or receivers create inconsistent notifications. Manage configuration centrally and roll out together.
- **Confusing grouping with deduplication:** one notification can wrap multiple distinct alerts. Inspect label sets and group keys instead of merely counting messages.
- **Using inhibition to hide duplicates:** inhibition can block valid alerts or hide independent incidents. Fix identities first, and reserve inhibition for true cause/symptom relationships.
- **Assuming exactly-once delivery:** network partitions or retries can duplicate notices. Make receivers idempotent and monitor cluster health.
- **Applying `labeldrop` to Mimir/Cortex HA trackers:** stripping replica labels too early breaks leader/follower detection. Follow the platform's HA tracker guidance.

## 13. Checklist Before Enabling HA Deduplication in Production

- [ ] Clearly identified which Prometheus replicas form an HA pair scraping identical scope.
- [ ] External `cluster` label matches within each pair; `prometheus_replica` differs per instance.
- [ ] Alert relabeling drops only the replica label before direct Alertmanager delivery.
- [ ] `cluster`, `region`, `service`, and labels distinguishing independent incidents are preserved.
- [ ] Prometheus replicas run identical rule logic and alert delivery configs.
- [ ] Each Prometheus sends alerts to all Alertmanager peers in the cluster.
- [ ] Alertmanager peers have healthy cluster gossip and identical route/receiver configs.
- [ ] HTTP alert ingestion ports and cluster gossip ports are distinct and open per topology.
- [ ] Grouping is designed around action; grouping is not confused with deduplication.
- [ ] Receivers implement idempotency where target workflows must prevent duplicate actions.
- [ ] Tested duplicates, node failures, network partitions, cluster label drift, and resolution.
- [ ] Metric query deduplication and alert delivery deduplication are verified as separate paths.
- [ ] Dashboards and alerts monitor peer health, delivery errors, queues, and duplicate notifications.

Effective deduplication starts with consistent alert identities across Prometheus replicas, continues with sending alerts to every Alertmanager peer and synchronizing notification state across the cluster. By preserving `cluster` labels to separate independent clusters, dropping only replica labels on direct alerts, tailoring grouping to responder workflows, and testing network partitions, an HA monitoring stack reduces duplicate pages without hiding independent incidents that demand action.
