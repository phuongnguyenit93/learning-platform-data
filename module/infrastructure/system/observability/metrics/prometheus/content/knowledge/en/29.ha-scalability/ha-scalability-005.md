# Preventing Duplicate Alerts When Multiple Replicas Send to Alertmanager

## Lesson Objectives

In the **HA and Scalability** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, multiple Prometheus Servers typically scrape the same set of targets and run the same alerting rules to ensure high availability. When each replica sends firing alerts to one or more Alertmanagers, a single real incident can produce multiple **similar-looking** events. If labels, routing, or Alertmanager clustering are misconfigured, on-call engineers can receive two, three, or more notifications for **the same incident**, leading to alert fatigue and missed critical signals.

This lesson directly answers: **How can multiple Prometheus replicas evaluate and send alerts independently while Alertmanager recognizes them as the same incident so it does not page repeatedly—without dropping genuinely distinct incidents?**

After this lesson, you will be able to:

1. Distinguish **Prometheus replica HA** from **Alertmanager peer HA** and describe each layer's responsibilities.
2. Understand **alert identity** based on the **labelset**, not `alertname` alone, and why differing annotations are not the root cause of two fingerprints.
3. Understand the label construction pipeline: PromQL result → rule `labels` → `external_labels` → `alert_relabel_configs` → Alertmanager.
4. Normalize labels that solely identify the **HA replica** via `alert_relabel_configs`, while **preserving `cluster`, `namespace`, `job`, `instance`, and `severity`** when they distinguish incidents.
5. Configure Prometheus Servers to send to **all Alertmanager peers**, not solely through a load balancer.
6. Distinguish **deduplicating one alert instance** from **grouping multiple alerts**, `silence`, `inhibition`, `repeat_interval`, and routing.
7. Explain the role of Alertmanager **gossip** in syncing silences and the notification log, along with its **fail-open** behavior during network partitions.
8. Handle cases where two replicas fire at slightly different timestamps, staleness, `for`, and `keep_firing_for`.
9. Use Prometheus `/api/v1/alerts`, Alertmanager `/api/v2/alerts`, and `/api/v2/alerts/groups` to compare final labelsets and fingerprints.
10. Monitor notification send errors, Alertmanager peer health, and duplication risks from multiple routes/receiver integrations.
11. Practice configuring in staging and testing normal operation, one replica down, one Alertmanager peer down, and split-brain.
12. Apply a 15-step runbook, scenario exercises, and a pre-production HA alert checklist.

**Scope:** This documentation provides guidance and deployment examples strictly for authorized environments. Addresses, labels, incidents, and results shown **are not real measurements**. Reconfigure alert routing/dedup in production only after obtaining change approval, a rollback plan, and verifying with test notifications that do not trigger real pages. Never modify/delete active silences, data, or running configurations merely for demonstration.

## 1. Two HA Layers and Two Places Where Duplicates Can Arise

### 1.1. One Prometheus Differs from Multiple Prometheus Replicas

A **Prometheus HA pair** typically consists of two servers `prom-a` and `prom-b`:
- Scraping the same targets or the same logical target set.
- Running the same alerting rule files and equivalent `evaluation_interval`.
- Each server independently tracks rule `pending/firing` states; there is no shared in-memory rule state.
- Both are configured to send alerts to Alertmanager.
- If one server fails, the remaining server keeps scraping/evaluating/sending.

```mermaid
flowchart LR
  E["Applications / exporters"] --> P1["Prometheus A"]
  E --> P2["Prometheus B"]
  P1 -->|Alerts| AM1["Alertmanager 1"]
  P1 -->|Alerts| AM2["Alertmanager 2"]
  P2 -->|Alerts| AM1
  P2 -->|Alerts| AM2
  AM1 <-->|Gossip: silences + notification log| AM2
  AM1 --> N["Pager / Email / Chat"]
  AM2 --> N
```

Two independent Prometheus servers **must both be able to send an alert**. If one server stops, alerting must not break merely because the other server was blocked at the network layer.

### 1.2. Alertmanager Clustering Is a Separate Mechanism

Two or three **Alertmanager peers** can:
- Receive the same alerts independently from Prometheus servers.
- Route/group/silence/inhibit according to config.
- Sync **silences** and the **notification log** via gossip.
- Coordinate notification schedules so under normal conditions on-call is not spammed.
- Still notify when one peer fails or a network partition isolates peers.

**Key point:** Gossip does not directly replicate the entire active alert store like a leader-based database. Each Alertmanager still needs alerts delivered from the senders; shared state consists primarily of silences, the notification log, and membership info.

### 1.3. Two Distinct Deduplication Layers

| Layer | Input | Identity / Condition | Result |
| --- | --- | --- | --- |
| Alert instance inside one Alertmanager | Alert API payloads from Prometheus replicas | Identical alert labelset | Merged into one logical alert instance |
| Notification log across Alertmanager peers | Sent history, receiver/group, and alert set | Group key + gossiped notification log | Prevents resending the same notification under normal conditions |
| Grouping | Multiple alert instances | `route.group_by` | One message containing multiple distinct alerts |
| Silence | Alert matching defined labels | Silence matchers + time window | Temporarily mutes matching notifications |
| Inhibition | Source alert suppresses target alert | `source_matchers`/`target_matchers`/`equal` | Reduces secondary notifications when root cause is firing |

**Do not use `group_by` as a substitute for normalizing replica labels.** It can pack two alerts with different fingerprints into one message, yet Alertmanager still treats them as **two separate alert instances**.

### 1.4. HA Means Reducing Lost Notifications, Not Guaranteeing "Exactly Once"

Alertmanager HA is designed to **fail open**: when the cluster splits, each partition can send notifications independently to avoid missing alerts. Therefore:
- When peers are healthy, gossip/notification log suppresses duplicate notifications.
- During a network partition, duplicates can be **expected behavior**, not necessarily a bug.
- Downstream PagerDuty/Email/Chat integrations also have their own retries/dedup mechanisms to verify.
- Never promise an SLO of "exactly one notification under every network failure" if the platform does not guarantee it.

## 2. Label Model: How Does Alertmanager Know Two Alerts Are the "Same Incident"?

### 2.1. Fingerprints Depend on More Than Just `alertname`

Example of two payloads (illustrative):

```json
{
  "labels": {
    "alertname": "TargetDown",
    "cluster": "prod-a",
    "job": "api",
    "instance": "api-1:8080",
    "severity": "critical"
  },
  "annotations": {
    "summary": "API target unavailable"
  }
}
```

Both Prometheus replicas send alerts with the **identical labelset** above. Alertmanager treats this as **one logical alert instance**.

By contrast:

```json
{
  "labels": {
    "alertname": "TargetDown",
    "cluster": "prod-a",
    "job": "api",
    "instance": "api-1:8080",
    "severity": "critical",
    "prometheus_replica": "a"
  }
}
```

and the other carrying `prometheus_replica="b"` are **two distinct labelsets**, producing **two fingerprints/alert instances**. Even when `alertname`/`expr`/`summary` are completely identical, a difference in a single identifying label matters.

### 2.2. Which Labels Form Identity?

| Label | Meaning | Should It Be Stripped Before Sending? |
| --- | --- | --- |
| `alertname` | Alert rule type name | **No** |
| `cluster` | Cluster where the incident occurs | **No**, except under an approved special multi-cluster design |
| `namespace` | Namespace scope | Usually **no** |
| `job` | Target/service group | Usually **no** |
| `instance` | Failing target | **No** when multiple targets must be identified separately |
| `service` | Service name | Usually **no** |
| `severity` | Severity level, often affects routing | **No** |
| `team` | Owner/receiver routing | **No** when used by routes |
| `prometheus_replica` | Identity of the replica **evaluating** the same target/rule | Can be stripped in alert payload when confirmed to be a technical HA label |
| `replica` | Generic name; could be an **application** replica | **Do not** strip blindly; know its actual meaning first |
| `pod` | Application Pod or Prometheus Pod | Do not strip before verifying its provenance |

**Warning:** The name `replica` does not guarantee it refers to a Prometheus replica. It might be a database shard, Redis replica, or app pod. Design a clear identifier such as `prometheus_replica` to avoid losing business identity.

### 2.3. Matching `group_by` Does Not Mean Matching Labelset

Suppose a route sets:

```yaml
group_by: [cluster, alertname]
```

Two alert instances:
- `TargetDown{cluster="prod-a",instance="api-1:8080"}`
- `TargetDown{cluster="prod-a",instance="api-2:8080"}`

can enter **the same notification group** `(cluster=prod-a,alertname=TargetDown)`. Yet these are **two genuinely down targets**, not duplicates requiring removal of `instance`. One message containing two alerts makes sense; deleting `instance` would collapse two distinct incidents into an alert that no longer identifies which target failed.

### 2.4. Do Annotations Participate in the Fingerprint?

**No**: per the Alertmanager API, **labels** define alert identity; **annotations** carry descriptive information such as `summary`, `description`, and `runbook_url`.

For example, two replicas have:
- Identical `alertname`, `cluster`, `instance`, `severity`.
- Slightly different `description` annotation because `$value` differs slightly.

They can still be recognized as the same alert if **labels match**. However, the notification body pulled from one specific update can vary and confuse readers. Never template fluctuating measurements into a **label** if you want stable identity; put fluctuating measurements in **annotations**.

### 2.5. Do Differing Timestamps Produce Different Fingerprints?

The Alert API includes `startsAt`, `endsAt`, and `generatorURL`. These fields **are not labels** used to compute the alert fingerprint. Both replicas can report slightly different start timestamps due to scrape/evaluation skew, yet if alert labels match, Alertmanager assigns the same identity.

That does **not** guarantee identical notification timing, because pending/firing/resolved states on the two Prometheus instances are independent. Monitor `for`, staleness, and alert resolution timing to avoid resolved/firing "flapping" from unsynchronized senders.

## 3. Label Construction Order and Common Mistakes with `external_labels`

### 3.1. Lifecycle of an Alert Instance

```mermaid
flowchart TD
  Q["PromQL expression returns vector elements"] --> R["Rule creates alert per element"]
  R --> L["Apply rule labels: (overwrites on conflict)"]
  L --> E["Add missing external_labels"]
  E --> A["alert_relabel_configs after external labels"]
  A --> P["HTTP POST /api/v2/alerts"]
  P --> M["Alertmanager fingerprint from final labels"]
```

In practice:
1. The PromQL expression produces vector elements with labels.
2. The rule adds/overwrites `labels:` and `alertname`.
3. Prometheus attaches applicable `external_labels` when sending externally (labels already on the alert are not overwritten by matching external label keys).
4. `alert_relabel_configs` runs **after external labels**.
5. Alertmanager receives the **final labelset** and uses it to identify the alert.

Prometheus configuration docs explicitly state that `alert_relabel_configs` is designed for two HA replicas with differing `external_labels` that need to send **identical alerts** to Alertmanager.

### 3.2. Example of Two Replicas with Differing External Labels

Prometheus A:

```yaml
global:
  external_labels:
    cluster: prod-a
    prometheus_replica: a
```

Prometheus B:

```yaml
global:
  external_labels:
    cluster: prod-a
    prometheus_replica: b
```

These labels help when metrics are `remote_write`n or queried through Thanos/Mimir to distinguish replicas/dedup. Yet when sending alerts directly to Alertmanager, `prometheus_replica` gives the two alerts different fingerprints.

**Do not immediately remove `prometheus_replica` from `external_labels`** if remote storage relies on it for HA/dedup. Instead, use **alert-specific relabeling**.

### 3.3. What to Keep and What to Drop?

A safe pattern:

```text
Metrics for TSDB/remote_write:
  cluster="prod-a", prometheus_replica="a"/"b"
  → keep replica label so backend handles HA.

Alert payload sent to Alertmanager:
  cluster="prod-a", alertname="TargetDown", instance="api-1:8080"
  → drop only prometheus_replica on the alert outbound path.

Other alerts from cluster="prod-b":
  keep cluster="prod-b" so it is not confused with prod-a.
```

If an organization runs multiple Prometheus instances **scraping disjoint target sets** (sharding), never drop the shard-distinguishing label and lose incident provenance. Define identity by **logical incident**, not merely Prometheus process count.

### 3.4. When a Rule Hardcodes a Replica Label

A rule containing:

```yaml
labels:
  severity: critical
  prometheus_replica: a
```

produces an alert carrying the replica label **inside the rule itself**, potentially overriding external label intent and causing config drift between replicas. Although `alert_relabel_configs` could strip it, avoid putting replica-specific labels in rules when they do not describe the incident.

If `replica` denotes an **application replica**, stripping it can collapse two distinct failing database replicas. Verify label provenance first.

## 4. Distinguishing Multiple Requests from Multiple Notifications

### 4.1. Four HTTP POSTs Do Not Necessarily Equal Four Pages

Suppose:
- Two Prometheus replicas both send the same `TargetDown` alert.
- Two Alertmanager peers both receive alerts from both Prometheus instances.

You may observe **four deliveries** to Alertmanager for a single logical alert. That is normal HA fanout. When alert labelsets match and cluster gossip is healthy, typically only **one notification** is sent to on-call in the initial cycle.

```text
P1 -> AM1: TargetDown{cluster=prod-a,instance=api-1}
P1 -> AM2: TargetDown{cluster=prod-a,instance=api-1}
P2 -> AM1: TargetDown{cluster=prod-a,instance=api-1}
P2 -> AM2: TargetDown{cluster=prod-a,instance=api-1}

AM1 and AM2 agree on logical identity + nflog/gossip:
  1 group notification (normal healthy-cluster expectation)
```

Do not treat `prometheus_notifications_sent_total` or inbound HTTP POST count as final page count. To confirm notification spam, inspect **Alertmanager notification metrics**, routing, and downstream integration receipts.

### 4.2. Sources of Elevated Notification Counts

- Two alerts have **different labelsets** due to `prometheus_replica`.
- Alerts are routed to **two different receivers** pointing to the same webhook/email.
- Routes with `continue: true` pass an alert down multiple branches.
- Alertmanager peers **are not in the same gossip cluster** or suffer a network partition.
- `repeat_interval` is too short, causing frequent reminders.
- Downstream integration retries after timeouts/5xx.
- An alert flaps `resolved ↔ firing`; if `send_resolved` is enabled, resolved messages add volume.
- Multiple real alert instances are batched in one group, yet templating makes on-call think they are repeated alerts.

**Diagnostic rule:** Identify at which layer "duplication" occurs before editing configs.

## 5. Configuring Prometheus HA: Stripping Only the Replica Label on the Alert Path

### 5.1. Controlled Normalization Principle

On both Prometheus replicas, add:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
```

This is a **fragment of `prometheus.yml`**, with `alert_relabel_configs` placed **under `alerting:`**, at the same level as `alerting.alertmanagers`; never place it at top level, under `scrape_configs`, or under `remote_write`. `labeldrop` applies `regex` against **label names**, not label values. It removes the exact label named `prometheus_replica` from alerts **before sending to Alertmanager**.

**Key point:** This rule does not delete `prometheus_replica` from raw metrics in local TSDB or from `remote_write` samples. It transforms labels strictly on the alert notification path. Consequently, you retain the replica label for long-term storage HA dedup while sending identical alerts to Alertmanager.

### 5.2. Prometheus A: Complete Illustrative Config

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-a
    prometheus_replica: a

rule_files:
  - /etc/prometheus/rules/availability.yml

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - checkout-1.example.internal:8080
          - checkout-2.example.internal:8080

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
  alertmanagers:
    - static_configs:
        - targets:
            - am-1.example.internal:9093
            - am-2.example.internal:9093
```

This is a **lab example config**, omitting production TLS/auth/proxy/SD. In real environments, secure Prometheus→Alertmanager connections and handle secrets properly. Hostnames are placeholders; substitute your cluster's actual endpoints.

### 5.3. Prometheus B: Identical to A, Except Replica Identity

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-a
    prometheus_replica: b

rule_files:
  - /etc/prometheus/rules/availability.yml

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - checkout-1.example.internal:8080
          - checkout-2.example.internal:8080

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
  alertmanagers:
    - static_configs:
        - targets:
            - am-1.example.internal:9093
            - am-2.example.internal:9093
```

Items that must match:
- Rule expressions and **rule labels** describing the same incident.
- `cluster`/`job`/`instance` genuinely representing the same object.
- Identical `alert_relabel_configs`, without dropping critical labels on one replica.
- The same Alertmanager peer set, unless testing a deliberate canary change.
- Clocks/data freshness and target labels aligned without unexpected drift.

### 5.4. Shared Rule File

Example content of `/etc/prometheus/rules/availability.yml` (kept separate, not edited directly by workers):

```yaml
groups:
  - name: availability
    interval: 30s
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 5m
        keep_firing_for: 1m
        labels:
          severity: critical
          team: checkout
        annotations:
          summary: 'Checkout target unreachable: {{ $labels.instance }}'
          description: >-
            Target {{ $labels.instance }} has reported up=0 for at least 5 minutes.
            Check connectivity and exporter metrics at the source.
```

When a checkout target goes down:
- Prometheus A generates alert labels from `up{job="checkout"}` (`job`/`instance`) plus rule labels.
- Prometheus B does the same.
- External labels add `cluster` and `prometheus_replica`.
- `alert_relabel_configs` drops **only** `prometheus_replica`.
- Both deliver identical `alertname, cluster, job, instance, severity, team` to Alertmanager.

**Limitation:** With `up == 0`, the target must still exist in service discovery. A target **disappearing completely** from discovery leaves no `up` series; `up == 0` alone does not alert on missing inventory. That is a rule design issue, not dedup.

### 5.5. Demonstrating the Wrong Setup to See the Source of Duplicates

Without `alert_relabel_configs`:

```text
Prometheus A sends:
  alertname=CheckoutTargetDown
  cluster=prod-a, job=checkout, instance=checkout-1:8080
  severity=critical, team=checkout, prometheus_replica=a

Prometheus B sends:
  alertname=CheckoutTargetDown
  cluster=prod-a, job=checkout, instance=checkout-1:8080
  severity=critical, team=checkout, prometheus_replica=b

Alertmanager sees two different labelsets / alert fingerprints.
```

After dropping `prometheus_replica` **on both**, final labelsets match. When the AM cluster has no other issues, Alertmanager treats them as one logical alert.

### 5.6. Never Drop `instance` to Fix a Replica Label Mistake

Very dangerous example:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: instance
```

If `CheckoutTargetDown` alerts for `checkout-1:8080` and `checkout-2:8080` differ **only by `instance`**, stripping this label merges two real incidents into **the same fingerprint**. Results include losing visibility on one target, noisy resolved/firing transitions, or on-call not knowing which host to fix.

Nor should you ever use:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: '.*'
```

Dropping all labels removes `alertname`/severity/identity, producing invalid alerts and breaking routing. The goal is **removing one verified technical HA label**, not brute-forcing all alerts to look alike.

### 5.7. If the Replica Label Name Differs from `prometheus_replica`

Only after verifying the actual label name, update `regex`:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: 'prometheus_replica'
```

If your environment uses `replica`, verify it **denotes only the Prometheus replica**, not an application replica, before considering `regex: replica`. **Never** write overly broad regexes like `.*replica.*` without reviewing the full label schema.

### 5.8. Fixing on Prometheus Without Removing `external_labels`

Sometimes engineers propose deleting `prometheus_replica` from `global.external_labels` on both instances. That makes alert identities match, **yet** breaks HA replica identification in `remote_write`/Thanos/Mimir or causes sample collisions on fan-in.

`alert_relabel_configs` is specifically built for the alert path and documented officially by Prometheus. Remove from `external_labels` only if neither metric nor alert consumers need the label, following change approval and testing.

## 6. Why `alert_relabel_configs` Does Not Replace `relabel_configs`

### 6.1. Four Points in the Pipeline

| Configuration Location | Applies To | Directly Affects Outbound Alerts? |
| --- | --- | --- |
| `scrape_configs[].relabel_configs` | Target labels before scraping | Can indirectly change labels on metrics and alert expressions |
| `scrape_configs[].metric_relabel_configs` | Metric samples before local ingest | Can indirectly alter alert source metrics |
| `remote_write[].write_relabel_configs` | Samples on remote-write path | Not a solution for normalizing Alertmanager payloads |
| **`alerting.alert_relabel_configs`** | **Alerts after external labels, before Alertmanager** | **Exact place to handle HA replica labels** |
| `alerting.alertmanagers[].relabel_configs` | Discovery/routing to Alertmanager endpoints | Does not normalize alert instance labels |

All these fields contain "relabel" in their names, yet their data scopes differ completely. Editing `metric_relabel_configs` to drop `prometheus_replica` has no effect because `prometheus_replica` is added from external labels only on outbound export—and could harm stored metrics if the wrong label is targeted.

### 6.2. Execution Order Matters

**External labels first, alert relabeling second.** Thus, if A and B carry different `prometheus_replica` external labels, `alert_relabel_configs` can strip that differing value so outbound alert labels match.

If the rule expression itself carries a distinct label—such as differing `source_cluster` from two receivers—dropping `prometheus_replica` alone will not fix the remaining difference. Diff the full final labelsets and decide whether they are **genuinely distinct data** or a metadata mismatch safe to normalize.

### 6.3. Alert Relabeling Can Transform Other Labels, with Caution

Suppose two HA replicas scrape the same logical service, yet one target emits `environment="production"` while the other emits `environment="prod"`. Normalizing both to `environment="prod"` in alert relabeling may be acceptable **if confirmed by owners as a metadata naming mismatch**.

However, if `environment="prod"` and `environment="staging"`, normalizing both to one value **collapses two distinct environments** and hides incidents. Fix recurring mismatches at the **source label schema** whenever possible rather than arbitrarily deleting dimensions.

### 6.4. Risk of Turning Measurements into Dynamic Labels

Rule anti-pattern:

```yaml
labels:
  severity: critical
  measured_cpu_percent: '{{ printf "%.2f" $value }}'
```

If `$value` differs slightly between two Prometheus replicas or changes on every evaluation, `measured_cpu_percent` continuously mutates alert identity. This causes:
- Many fingerprints over time.
- Old alerts resolving and new alerts firing repeatedly.
- Alertmanager seeing seemingly brand-new alerts, defeating dedup.
- Silences matching inconsistently.

Better:

```yaml
labels:
  severity: critical
  team: platform
annotations:
  current_value: '{{ printf "%.2f" $value }}'
```

Put fluctuating values in **annotations**, never labels. This also keeps `ALERTS` time-series cardinality stable.

## 7. Configuring Alertmanager So Multiple Replicas Do Not Page Multiple Times

### 7.1. Alertmanager Routing Is Not an Automatic Label-Repair Layer

Alertmanager receives alerts with final labels already attached; it:
- Matches the right route (on `team`, `severity`, `cluster`).
- Builds groups via `group_by`.
- Applies silences/inhibition/mute windows.
- Checks the notification log and `repeat_interval`.
- Dispatches notifications to receivers (email, webhook, PagerDuty, etc.).

Label-based alert instance identity is already decided beforehand. Changing `group_by` does not turn two alerts with different labels into the same fingerprint.

### 7.2. Illustrative Routing Configuration

```yaml
global:
  resolve_timeout: 5m

route:
  receiver: sandbox-webhook
  group_by: [cluster, alertname, team]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: sandbox-webhook
      matchers:
        - severity="critical"

receivers:
  - name: sandbox-webhook
    webhook_configs:
      - url: http://notification-sink.example.internal:8080/alerts
        send_resolved: true
```

**This example sends to a test webhook**, not a production pager. Replace the hostname with a sandbox endpoint controlled by the operations team. In production, add TLS/auth, secret management, proper routing, and alert lifecycle controls. Never point lab tests at a production webhook that triggers real pages.

### 7.3. `group_wait`, `group_interval`, and `repeat_interval` Differ

| Parameter | Purpose | Example |
| --- | --- | --- |
| `group_wait` | Wait before sending the first notification for a **new group**, batching closely timed alerts and allowing time for inhibiting alerts | 30s |
| `group_interval` | Interval for checking changes in an already-notified group; new/resolved alerts can trigger subsequent notifications | 5m |
| `repeat_interval` | How long before repeating an unchanged notified group; constrained by `group_interval` and nflog retention | 4h |

**Precision note:** `repeat_interval` is evaluated on the `group_interval` cadence, so choose a **multiple** of `group_interval`. Otherwise, actual timing rounds up. If `repeat_interval` exceeds notification log retention, Alertmanager may re-notify early when nflog entries expire.

### 7.4. Grouping Can Mask Errors If Too Broad

Example:

```yaml
group_by: [alertname]
```

`DiskFull` alerts on `prod-a/node-1` and `prod-b/node-9` can land in the same notification group, making templates lacking cluster/site context hard to distinguish.

On the other hand:

```yaml
group_by: [alertname, instance]
```

creates a separate group per target, multiplying notifications when an infrastructure event downs many targets. This is a **trade-off between reducing message count and preserving context**; it does not fix fingerprint dedup.

**Rule of thumb:** Pick `group_by` around on-call actions and `route` boundaries, not merely to minimize notification count.

### 7.5. `group_by: ['...']` Is a Special Case

```yaml
group_by: ['...']
```

groups by **all labels**, effectively disabling multi-alert batching. When `prometheus_replica` is un-normalized, this makes duplicate groups/notifications immediately obvious.

It can fit very low-volume sources or downstream tools that handle grouping/dedup themselves, but is not the default way to reduce spam.

### 7.6. `continue: true` Can Send One Alert to Multiple Receivers

Example:

```yaml
route:
  receiver: default
  routes:
    - receiver: pager-primary
      matchers: [severity="critical"]
      continue: true
    - receiver: pager-secondary
      matchers: [team="platform"]
```

A critical `platform` alert matches **both routes**. If both receivers target the same email/webhook/chat channel (or two integrations forward to one mailbox), recipients get **two notifications**, even with a clean alert fingerprint.

This is **routing duplication**, not a Prometheus HA bug. When inspecting notification payloads, check `receiver`/routes/integrations, not just alert counts.

### 7.7. `silences` and `inhibition` Are Not Hacks for Dropping Replica Labels

- **Silence**: actively suppresses notifications for a defined time window when labels match.
- **Inhibition**: a source alert such as `ClusterDown` suppresses secondary alerts in the same `cluster`.
- **Dedup**: multiple events for **the same alert identity** do not trigger redundant notifications.

Never create a permanent silence on `prometheus_replica="b"` to "fix" duplicates: when replica A dies, B is your surviving alert path and would be silenced. Normalize identity properly instead.

## 8. Send to All Alertmanager Peers, Never Put an LB as the Sole Target

### 8.1. Why Fanout Is Required

Alertmanager HA docs require each Prometheus to send alerts to **all Alertmanager instances**, rather than pointing at a single load balancer in front of them. With two peers:

```yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - am-1.example.internal:9093
            - am-2.example.internal:9093
```

Each Prometheus sends firing alerts to both. This provides **redundancy**, not because two notifications are desired. Alertmanager HA gossip/notification logs coordinate notification delivery behind the scenes.

### 8.2. Anti-Pattern: Sending Only Through a Load Balancer

```yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - am-lb.example.internal:9093
```

This pattern can cause:
- One peer missing alerts if the LB favors the other peer.
- Individual Alertmanager peers **lacking the full set of active alerts**, degrading failover.
- The LB becoming an extra failure domain (depending on LB HA).
- A surviving peer having no alert when the previously chosen peer fails.

Do not assume an LB always causes duplicates: the bigger problem is **violating the expected Alertmanager HA operating model**.

### 8.3. When Using Kubernetes Service Discovery

Prometheus Operator typically discovers individual Alertmanager pods/endpoints for fanout. Ensure:
- Prometheus actually discovers individual **peer endpoints** (not solely a ClusterIP VIP).
- Discovered `alertmanager` targets match across Prometheus replicas.
- Network policies allow Prometheus HTTP traffic to **every peer**.
- Alertmanager peer networking allows gossip traffic (TCP/UDP per config/version).
- Proper auth/TLS when plain HTTP is not used.
- You do not accidentally deploy two independent Alertmanager CRs thinking they share one gossip cluster.

### 8.4. What Happens When One Alertmanager Peer Is Lost?

If AM-1 dies:
- Prometheus keeps sending to AM-2 as long as endpoints are configured.
- AM-2 continues routing/notifying based on its state; timing may shift briefly while membership/gossip settles.
- Monitoring must alert on the failed peer, **without** pausing all notifications waiting for AM-1 to return.
- When AM-1 recovers, it rejoins gossip and receives silences/nflog state with eventual consistency caveats.

Never promise 0 duplicates across every failover. HA prioritizes **delivering notifications** over strict exactly-once semantics.

### 8.5. Cluster Peer Port Differs from Web API Port

Typically:
- `9093`: Alertmanager HTTP/web/API (via `--web.listen-address`).
- `9094`: gossip/cluster communication (via `--cluster.listen-address`).

These ports are **common defaults**, not mandatory. Configure network policies for the actual configured addresses/transports. Opening 9093 while blocking 9094 leaves peers reporting UI healthy while failing to gossip, causing duplicate notifications and out-of-sync silences.

## 9. Alertmanager HA Gossip and When Duplicates Still Happen

### 9.1. Why Alertmanager Peers Must Talk to Each Other

After each peer independently receives alerts:
1. Each peer builds routes and alert groups.
2. Gossip syncs **silences**, the **notification log**, and **membership**.
3. Peers wait for gossip settle when needed, then stagger notification timing by peer position.
4. The first peer sends the notification and records it in the notification log.
5. Other peers see the updated notification log and normally suppress resending immediately.

Key point: **nflog** is a log of sent notification states. It is not a raw alert WAL or TSDB. Active alert objects themselves **are not gossiped as a queue replacing sender fanout**. Each Alertmanager must still receive alerts from Prometheus directly.

### 9.2. Alertmanager Clusters Do Not Use Leader/Quorum Like Raft

Alertmanager HA uses gossip/memberlist; there is no odd-number peer requirement for leader election quorum. Two or three peers can be chosen based on fault domains, capacity, and operations. Even if only one peer survives while still receiving alerts and holding routes, it can keep notifying.

However, never promise **exactly-once delivery**. The design is **fail open**: accepting possible duplicate notifications during network partitions to avoid dropping critical alerts.

### 9.3. Split-Brain: Both Partitions Page

```text
Before failure:
  AM-1 <--> AM-2 <--> AM-3  [shared gossip/nflog]

After network partition:
  Group A: AM-1             [cannot see group B]
  Group B: AM-2 <--> AM-3  [cannot see AM-1]

Both groups receive the same logical alert.
AM-1 sends a notification.
AM-2 sends a notification; AM-3 inside B can dedup with AM-2.

On-call may receive two notifications.
```

This is **intended fail-open behavior**, not necessarily a bug in `alert_relabel_configs`. Once networking heals, gossip state converges and duplicate suppression resumes on future cycles.

### 9.4. Causes of Peers Failing to Gossip

- Cluster port `9094` (typically TCP/UDP) blocked by firewall/NetworkPolicy.
- `--cluster.advertise-address` unroutable across peers.
- Wrong peer hostname/IP, or Service discovery pointing to one pod only.
- Incompatible cluster TLS/mTLS or invalid certificates.
- AM peers belong to **two separate deployments** rather than one cluster.
- Rollouts/restarts leaving peers mid-gossip-settle.
- Clock skew/membership churn disrupting notification timing.
- Differing routing configs/secrets across peers.

**Do not** "fix" by shutting down a production peer or deleting the notification log arbitrarily. Inspect topology, networking, logs, and configs.

### 9.5. Cluster Members Do Not Necessarily Hold Identical Alert Stores

Gossip syncs silences/nflog/membership, yet does not fully replicate active alert lists from AM-1 to AM-2. That is why pointing Prometheus solely through a load balancer does not fit this HA model. When AM-1 dies, AM-2 may lack full active alert state if senders never delivered to it.

Prometheus must send **the same firing alerts** to all peers; Alertmanager does not backfill a missing upstream feed.

### 9.6. Restarts and Persistent State

Alertmanager can save snapshots of silences/nflog under `--storage.path`. On restart, a peer loads persisted state, rejoins gossip, and syncs with peers. A brief notification pause during gossip settle does not mean rules were lost, though outages/restarts can affect notification timing.

Never delete `silences`/`nflog` to "reset dedup": doing so can trigger resends of already-sent notifications or erase operator-created silences.

## 10. `for`, `keep_firing_for`, `group_wait`, and `repeat_interval`

### 10.1. Each Prometheus Replica Maintains Its Own State

For example, P-A scrapes at 10:00:00 and P-B at 10:00:08, both observing `up=0`. With `for: 5m`, P-A and P-B may transition to firing one evaluation cycle apart. That is normal for independent scraping/evaluation.

Alert fingerprints depend on labels, **not `startsAt`/`endsAt`**; hence slight timing differences do not create two alert identities. However, skew can affect notification timing and resolved/firing transitions.

### 10.2. Parameters at Their Proper Layers

| Parameter | Component | Effect |
| --- | --- | --- |
| `for` | Prometheus rule | Condition must persist before firing |
| `keep_firing_for` | Prometheus rule | Keeps firing after condition stops holding to reduce flapping |
| `group_wait` | Alertmanager route | Waits for a new group before first notification |
| `group_interval` | Alertmanager route | Checks group changes and sends subsequent notifications |
| `repeat_interval` | Alertmanager route | Re-notifies an unchanged group after interval elapses |
| `--data.retention` | Alertmanager storage/nflog | Bounds retention duration of notification history |

Increasing `group_wait` batches alerts arriving close together, yet **does not fix differing fingerprints**. Raising `for` too high can hide brief outages that should page. `keep_firing_for` curbs false resolves, without stripping replica labels.

### 10.3. Repeating After Four Hours Is Intentional

An alert firing since 10:00 that sends its first notification after `group_wait` and reminds around 14:00 with `repeat_interval: 4h` is working as designed. Do not mistake configured reminder intervals for an HA duplicate bug.

`repeat_interval` is checked on the `group_interval` tick, so pick a multiple of it. If it exceeds notification log retention, re-sends may arrive earlier than `repeat_interval` due to nflog eviction.

### 10.4. Out-of-Sync Resolved/Firing Across Two Sources

One Prometheus replica sees the target recover and sends resolved while the other keeps firing. Causes include differing scrape paths, clock skew, staleness, or delayed rule updates. Cross-check:
- `/api/v1/alerts` on P-A and P-B.
- `ALERTS{alertstate="firing"}` on **each server individually**; do not sum both replicas and call it two incidents.
- `up` and target discovery/`lastError` on each Prometheus.
- `startsAt`/`endsAt`/`updatedAt` in Alertmanager, depending on API version.

Never silence one replica to paper over prolonged divergence; investigate the data source or rule evaluation.

### 10.5. Is Only One Replica Firing a Duplicate?

No. When P-A sees a target down while P-B scrapes cleanly, an alert from P-A may reflect a network partition isolated to P-A's path. HA exposes observational differences between vantage points; it does not force both into identical states. Alertmanager dedup does not fix source inconsistency.

## 11. Inspecting Labels and Fingerprints via API (Read-Only)

### 11.1. On Both Prometheus Replicas

```bash
curl -sS 'http://prom-a.example.internal:9090/api/v1/alerts'
curl -sS 'http://prom-b.example.internal:9090/api/v1/alerts'
```

The response lists active alerts with `labels`, `annotations`, `state`, and timestamps. `pending`/`firing` state may differ between replicas due to evaluation skew.

**Important limitation:** Labels returned by Prometheus's local API or recorded in the `ALERTS` metric **do not necessarily match the final labelset after external labels + alert relabeling**. Therefore, inspecting the **Alertmanager API** is the decisive step to see how AM will deduplicate.

### 11.2. On Alertmanager: Alerts Received

```bash
curl -sS 'http://am-1.example.internal:9093/api/v2/alerts'
```

With `jq`, you can extract:

```bash
curl -sS 'http://am-1.example.internal:9093/api/v2/alerts' |
  jq -c '.[] | {
    labels,
    fingerprint,
    startsAt,
    endsAt,
    receivers,
    status
  }'
```

Depending on API/schema, an alert object carries fingerprint, receiver, status, and timestamps. Compare **all `labels`**, not just `alertname`, to catch differing labels like `prometheus_replica`, `region`, `prometheus`, or `environment`.

### 11.3. Before/After Label Normalization

Before `alert_relabel_configs`:

```json
[
  {
    "labels": {
      "alertname": "CheckoutTargetDown",
      "cluster": "prod-a",
      "instance": "checkout-1:8080",
      "prometheus_replica": "a",
      "severity": "critical"
    }
  },
  {
    "labels": {
      "alertname": "CheckoutTargetDown",
      "cluster": "prod-a",
      "instance": "checkout-1:8080",
      "prometheus_replica": "b",
      "severity": "critical"
    }
  }
]
```

After normalization, both send the same alert identity:

```json
{
  "labels": {
    "alertname": "CheckoutTargetDown",
    "cluster": "prod-a",
    "instance": "checkout-1:8080",
    "severity": "critical"
  }
}
```

These JSON snippets are **minimal illustrative schemas** to explain labels, not full API responses. The API displays one logical alert when data matches, though observed record counts depend on state/lifecycle. Never hardcode fingerprint hashes.

### 11.4. Alert Groups and Cluster Status

```bash
curl -sS 'http://am-1.example.internal:9093/api/v2/alerts/groups'
curl -sS 'http://am-1.example.internal:9093/api/v2/status'
curl -sS 'http://am-2.example.internal:9093/api/v2/status'
```

Groups reveal **routes/receivers**; status and peer metrics reveal gossip membership. If an alert shares one fingerprint yet still produces two pages, suspect `continue` routes, two receivers pointing to the same destination, or separate AM clusters/split-brain rather than immediately editing labels.

GET endpoints are read-only when authorized; verify exact API schema/version against your Alertmanager deployment. Alertmanager `/api/v1/alerts` was removed in 0.27.0; do not confuse it with **Prometheus's** `/api/v1/alerts`.

### 11.5. Fingerprints and Differing Annotations

Alertmanager uses **labels** for identity. If only `summary`/`description` differs due to `$value`, the fingerprint stays identical. Move fluctuating values out of labels into annotations so every evaluation does not spawn a new identity.

If fingerprints differ, diff labels and trace each label's provenance: expression label, rule label, external label, or alert relabeling.

## 12. Metrics for Monitoring Alerting HA

### 12.1. Prometheus Notifier Metrics Differ from Alertmanager Notifier Metrics

| Group | Example Metrics | Purpose |
| --- | --- | --- |
| Prometheus sending to Alertmanager | `prometheus_notifications_sent_total`, `prometheus_notifications_errors_total`, `prometheus_notifications_dropped_total` | Monitors delivery pipeline health, **not** page count received by humans |
| Prometheus rule evaluation | `prometheus_rule_evaluation_failures_total`, `prometheus_rule_group_iterations_missed_total` | Detects a replica failing or lagging on rules |
| Alertmanager receiving alerts | `alertmanager_alerts`, `alertmanager_alerts_received_total` (if present) | Tracks active/received alerts per version |
| Alertmanager notification sends | `alertmanager_notifications_total`, `alertmanager_notifications_failed_total` | Notification volume/errors across integrations |
| Alertmanager cluster | `alertmanager_cluster_members`, `alertmanager_cluster_failed_peers`, `alertmanager_cluster_peer_info` | Detects peers failing to see each other |
| Alertmanager notification latency | `alertmanager_notification_latency_seconds` | Delivery latency to integrations |

Metric names/labels vary by version/feature flags. Always verify `/metrics`/HELP/TYPE on the live server rather than assuming every label exists. Specifically, **never** divide `prometheus_notifications_sent_total` by `alertmanager_notifications_total` to claim a duplicate ratio: they measure two different operations.

### 12.2. Dashboard of Prometheus Sends/Errors per Replica

```promql
sum by (job, instance) (
  rate(prometheus_notifications_sent_total[5m])
)

sum by (job, instance) (
  rate(prometheus_notifications_errors_total[5m])
)

sum by (job, instance) (
  rate(prometheus_notifications_dropped_total[5m])
)
```

One replica sending more alert events than the other can indicate differing rules/scrapes. Do not use `sum` without grouping and hide which server is failing.

### 12.3. Dashboard of AM Notifications per Peer/Integration

```promql
sum by (instance, integration) (
  rate(alertmanager_notifications_total[5m])
)

sum by (instance, integration) (
  rate(alertmanager_notifications_failed_total[5m])
)
```

Check actual `integration` labels on `/metrics`; environments can differ. If both AM-1 and AM-2 send notifications for the same group near-simultaneously, check gossip health and route equality. If only one AM sends yet on-call gets two emails, inspect downstream distribution lists/gateways first.

### 12.4. Dashboard of AM Cluster Members

```promql
alertmanager_cluster_members

alertmanager_cluster_failed_peers
```

In a three-peer cluster, each instance should observe the matching membership count (barring approved rollouts/updates). If AM-1 reports 1 and AM-2 reports 2, do not take `sum()=3` and declare everything healthy; **each peer must observe the full topology**.

Combine with `up{job="alertmanager"}` and expected inventory. `No data` is not `0 failed peers`; if Alertmanager itself stops being scraped, dashboards can mislead.

### 12.5. Sample Alert When Peer Count Differs from Expected

```yaml
groups:
  - name: alertmanager-ha
    rules:
      - alert: AlertmanagerClusterMembersUnexpected
        expr: alertmanager_cluster_members != 3
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: 'Alertmanager {{ $labels.instance }} sees unexpected peer count'
          description: >-
            Expected 3 peers. Check gossip port 9094,
            cluster peers, advertise address, and rollout.
```

Threshold **3** applies only when your deployment explicitly expects three peers. Adjust expected counts when changing topology/autoscaling to avoid false alerts during approved rolling updates. Ensure an alert route **independent of the failing Alertmanager cluster** exists if required by SLO.

### 12.6. Missing Metrics Must Not Be Filled with 0

If an AM peer dies and its metrics disappear, `alertmanager_cluster_failed_peers` has no series from that peer. **Never** turn No data into 0 to keep dashboards green. Also monitor:
- `up` and target reachability.
- Expected inventory from Kubernetes/VM discovery.
- API health/readiness of each peer.
- Cluster members/failed peers reported by surviving peers.

## 13. Prometheus Operator/Kubernetes: Avoid Duplicate Configs or Editing the Wrong Place

### 13.1. Operator Handles Replica Labels by Default

Prometheus Operator typically:
- Deploys `Prometheus` with `spec.replicas` for HA replicas.
- Attaches default external label `prometheus_replica` per replica.
- Generates `prometheus.yml` and appropriate `alert_relabel_configs` to drop the replica label on **the alert path** in standard versions/deployments.
- Configures Alertmanager endpoint discovery and Alertmanager HA when `Alertmanager.spec.replicas > 1` per its settings.

**Important operational note:** Never blindly add a `labeldrop prometheus_replica` rule across clusters without checking **the Operator-rendered Prometheus configuration**. Operator/Helm charts often generate that rule already; redundant configs add clutter and maintenance risk.

### 13.2. Distinguish `prometheus` and `prometheus_replica`

Operator API exposes:
- `spec.prometheusExternalLabelName`: external label name identifying a **Prometheus resource** (defaults to `prometheus`).
- `spec.replicaExternalLabelName`: external label name for **replica** (defaults to `prometheus_replica`).

Two replicas of **the same Prometheus resource** normally share `prometheus` and differ in `prometheus_replica`. Do not drop `prometheus` if it distinguishes two distinct Prometheus installations.

Across multiple clusters:
- `cluster="prod-a"` and `cluster="prod-b"` must be preserved if both sites have distinct incidents.
- `prometheus_replica` should be normalized **only within a true HA pair sharing targets/rules**.
- `prometheus` may need to stay to separate stacks, depending on your alert identity contract.

### 13.3. Referencing Additional Config via Secret

Prometheus Operator API exposes `spec.additionalAlertRelabelConfigs` (Secret key selector). Structural example:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform-observability
  namespace: monitoring
spec:
  replicas: 2
  externalLabels:
    cluster: prod-a
  additionalAlertRelabelConfigs:
    name: alert-relabel-extra
    key: alert-relabel.yml
```

The `alert-relabel.yml` content inside the Secret is solely **a list of relabel rules**, for example:

```yaml
- action: labeldrop
  regex: '^prometheus_replica$'
```

**Do not apply this example verbatim if Operator already emits an equivalent rule.** `additionalAlertRelabelConfigs` **appends** to Operator-generated config. It is an extension point that can affect upgrade compatibility. Review the exact API schema/Operator version, scope Secret permissions properly, inspect rendered config, and avoid dropping any newly needed label.

### 13.4. Places to Inspect in an Operator Stack

1. `Prometheus` CR: `spec.replicas`, `externalLabels`, `replicaExternalLabelName`, `additionalAlertRelabelConfigs`.
2. `PrometheusRule` CR: selectors, labels, rule files, and expressions.
3. `Alertmanager` CR: replicas, storage/network/peer configs.
4. `AlertmanagerConfig` or Secret config: routes/receivers/inhibition, `continue`, and grouping.
5. Rendered Prometheus config/`/api/v1/status/config` when authorized.
6. Running pods: config-reloader logs, startup warnings, `/metrics`.
7. Discovered targets: whether Alertmanager endpoints list individual peers or a single VIP.
8. Alertmanager `/api/v2/alerts` and `/api/v2/status`.

Never edit `prometheus.yml` inside a running pod and assume it is fixed, because Operator reconciles it away. Update CRDs/Secrets/GitOps and roll out under controlled change management.

### 13.5. Sharding Differs from HA Replication

`spec.replicas: 2` on one shard creates two overlapping scrape sources **for HA**. `spec.shards: 2` splits the target set so each shard owns different targets. Do not merge alerts across **shards holding different data** by stripping labels until they match.

With multiple shards, `cluster/prometheus/shard` labels may be required for identity. Inspect effective labels and expected alerts rather than thinking "multiple pods always need dedup."

### 13.6. Remote Storage HA Labels Are a Separate Concern

A Mimir/Thanos backend may rely on `cluster` and a replica identifier to deduplicate metrics. Mimir may expect `__replica__` rather than `prometheus_replica` depending on config. Operator can adjust label names or `writeRelabelConfigs`.

**Never alter `remote_write` metric configs to fix duplicate notifications** if only `alert_relabel_configs` is missing, as doing so can break remote sample dedup. Review the two label surfaces separately.

## 14. Pre-Deployment Testing: PASS Must Prove **Completeness** and **No Duplicates**

### 14.1. Two Seemingly Conflicting Requirements

A sound configuration must simultaneously prove:

**A. No spam during normal operation**
- Both Prometheus replicas send to the same Alertmanager HA cluster.
- One logical incident produces **the same final labelset**.
- Under healthy gossip, expect one initial notification group per route/receiver policy.

**B. No missed alerts during failure**
- When one Prometheus dies, the other still creates/sends alerts.
- When one Alertmanager peer dies, the remaining peer still receives and notifies.
- Two genuinely distinct targets/tenants/clusters **are not** merged mistakenly by overly broad label drops.
- During split-brain, the system may send duplicates to ensure alerts still arrive.

A test requiring only "one webhook call when both replicas are healthy" **is insufficient**, because you could pass it by blocking all alerts from replica B—destroying HA.

### 14.2. Validating Config Before Running

In staging, you can run:

```bash
promtool check config /etc/prometheus/prometheus-a.yml
promtool check config /etc/prometheus/prometheus-b.yml
promtool check rules /etc/prometheus/rules/availability.yml
amtool check-config /etc/alertmanager/alertmanager.yml
```

`promtool check config` validates Prometheus config; `check rules` validates rule syntax. `amtool check-config` validates Alertmanager config. These steps **do not prove** networking, gossip, notification delivery, or label equality. With Operator, inspect the **rendered** YAML or live running config, not just local templates.

### 14.3. Unit Testing Rule Logic Separately

You can use `promtool test rules` to verify `up==0` over `for: 5m`, `keep_firing_for`, and rule labels. However, `promtool test rules` **does not test Alertmanager gossip/notification dedup**; it is a unit test for the rule evaluator.

Integration tests require **two Prometheus instances** and **two Alertmanagers**, a sandbox webhook, and counting actual notifications without paging production.

### 14.4. Mandatory Test Matrix

| Test | Condition | Expected Outcome |
| --- | --- | --- |
| T1 | P-A/P-B, AM-1/AM-2 all healthy, one target down | Equivalent final labels; normal case produces no duplicate notifications |
| T2 | Only P-A running | Alert still fires and reaches on-call |
| T3 | Only P-B running | Alert still fires and reaches on-call |
| T4 | AM-1 down, AM-2 alive | Continues receiving and sending alerts |
| T5 | AM-2 down, AM-1 alive | Continues receiving and sending alerts |
| T6 | Two distinct targets down simultaneously | Preserves two alert instances; grouping may combine into one message |
| T7 | Two clusters with identical target names experience incidents | Preserves two distinct identities via `cluster` |
| T8 | Replica A/B annotation values differ | Identity stays intact when labels match |
| T9 | Replica B carries extra label `region` | Mismatch detected; do not drop label before understanding why |
| T10 | One Alertmanager peer isolated from gossip | Duplicates possible per fail-open; alert is not dropped |
| T11 | Receiver webhook timeout/retry | Investigate downstream idempotency/notification retries |
| T12 | Route with `continue: true` matches two receivers | Document intentional routing or remove duplicate integration |
| T13 | Alert still firing after 4h with `repeat=4h` | Reminder by design, not a dedup regression |
| T14 | One Prometheus stops scraping target due to differing SD | Report mismatch/failure domain; never mask via labeldrop |
| T15 | One AM peer restarts/rejoins | Silences/nflog reconcile via gossip, alerts not lost; temporary duplicate possible |

For T10, **never induce split-brain in production**. Use an approved staging test harness, or architectural verification if no suitable environment exists. Record `NOT_RUN` rather than faking `PASS`.

### 14.5. Evidence Fields to Collect

```text
TEST_ID:
PROMETHEUS_VERSIONS:
ALERTMANAGER_VERSION:
OPERATOR_VERSION (if any):
LOGICAL_INCIDENT_LABELS:
PROM_A_LOCAL_ALERT_LABELS:
PROM_B_LOCAL_ALERT_LABELS:
PROM_A_EXTERNAL_LABELS:
PROM_B_EXTERNAL_LABELS:
ALERT_RELABEL_CONFIGS:
AM_RECEIVED_FINAL_LABELSETS:
AM_FINGERPRINTS:
AM_GROUP_KEY / RECEIVER:
GOSSIP_MEMBERS_AM1 / AM2:
NOTIFICATION_COUNT_PER_INTEGRATION:
NOTIFICATION_TIMESTAMPS:
CONDITIONS: healthy | P-A down | P-B down | AM-1 down | AM-2 down | partition
EXPECTED_BEHAVIOR:
ACTUAL_BEHAVIOR:
PASS / FAIL / NOT_RUN:
EVIDENCE_LINKS (redacted):
OWNER:
```

**Do not** blame `alert_relabel_configs` for two webhook messages during a split-brain if labels already match and two independent partitions fired. Still record any deviation from normal notification noise expectations.

### 14.6. Check Both Alertmanager APIs

Querying only AM-1's `/api/v2/alerts` can miss that AM-2 never received alerts because Prometheus only targeted AM-1 or a NetworkPolicy blocked it. In HA, compare alerts/groups/status across **each peer** and against expected Prometheus send targets.

### 14.7. Never Test by Silencing Production Globally

A broad silence like `alertname=CheckoutTargetDown` in production suppresses every real incident matching that name. Use a webhook sandbox and distinct test labels (e.g., `environment="staging"`) so tests never interfere with live on-call integrations.

## 15. Case Study: Two Notifications for the Same `CheckoutTargetDown`

### 15.1. Symptoms

After scaling Prometheus replicas from 1 to 2:
- On-call receives two emails within seconds for `CheckoutTargetDown` on the same `checkout-1:8080`.
- Both P-A and P-B show the rule firing.
- Alertmanager cluster still has both peers healthy with `notification_failures=0`.
- The two messages differ in the displayed label `prometheus_replica`.

### 15.2. Evidence-Driven Investigation

1. Query `/api/v1/alerts` on P-A and P-B: expression/rule outputs match.
2. Query `/api/v2/alerts` on AM-1: two alert records appear with `prometheus_replica=a/b`.
3. Check `global.external_labels`: A and B have distinct replica labels as designed.
4. Check rendered `alert_relabel_configs`: no rule drops the replica label.
5. Check route `group_by: [cluster, alertname]`: both may land in the same group yet remain **two alert instances**.
6. Confirm `prometheus_replica` is strictly the Prometheus replica identity, not an application replica.
7. Decide to drop only this label from outbound alert payloads.

### 15.3. Proposed Change

On **both** Prometheus configs:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
```

Retain `global.external_labels.prometheus_replica` for `remote_write` HA metrics. If using Operator, inspect rendered config first: Operator may already generate this rule, in which case another label caused the mismatch and must be found.

### 15.4. Expected Outcome After Canary

- P-A and P-B keep scraping/evaluating alerts independently.
- Both send alerts to all AM peers.
- Both AM-1 and AM-2 receive **identical final labelsets** for one downed target.
- Alertmanager collapses them into one logical alert identity for that target.
- Sandbox receiver gets one initial notification group per policy, no longer two emails caused by `prometheus_replica`.
- When one Prometheus dies, the remaining replica keeps sending alerts.
- When one AM peer dies, the sibling peer keeps sending notifications.
- Two distinct targets `checkout-1` and `checkout-2` remain separate.

**Still never claim "zero duplicates ever"** because network partitions or downstream retries can still cause repeats.

### 15.5. Verify No Unintended Side Effects

- Remote storage HA dedup: `prometheus_replica` stays intact on remote samples.
- Grafana query labels/legends: `cluster`/`instance` do not disappear from alerts.
- Alertmanager `team`/`severity` routing still works.
- Existing silences matching `prometheus_replica`: after dropping this label, **those silence matchers will no longer match**. Audit/update silences per policy rather than deleting silences blindly.
- Receiver templates: ensure templates do not depend on `.CommonLabels.prometheus_replica` after the change.
- Alert grouping/notification timing: fundamentally unchanged when dropping only a technical identity label.
- If other teams relied on `prometheus_replica` for diagnostic routing, notify them and migrate to alternative metadata (logs/sender metrics) instead of preserving the duplicate-inducing label.

## 16. Layered Runbook for Diagnosing Duplicate Notifications

### 16.1. Identify the Layer First

Ask at which layer "duplication" occurs:
1. **One logical incident creates two alert instances?** Diff final labels/fingerprints in the AM API.
2. **One alert instance hits two routes/receivers?** Check `/alerts/groups`, receiver names, and `continue`.
3. **One route/group is sent by two AM peers?** Check HA membership/nflog/gossip.
4. **One AM sends once yet humans receive twice?** Check downstream integrations/email forwarding/retries.
5. **Notifications repeat after a few hours?** Check `repeat_interval`/`group_interval` and alert lifecycle.

Pinpointing the layer prevents mistakenly tweaking `labeldrop`, `group_by`, or silences.

### 16.2. 15-Step Runbook

1. Record **UTC timestamp**, alertname, service, target, cluster, receiver, and two redacted notification payloads.
2. Confirm **it truly is the same incident** by target identity, not two different hosts.
3. Compare **full final labels** in `/api/v2/alerts` across AM peers.
4. If fingerprints differ, diff label names/values (especially `replica`, `region`, `namespace`, `instance`).
5. Trace label provenance through rule expression, `labels:`, `external_labels`, and `alert_relabel_configs`.
6. Identify which technical replica label may be dropped without losing app identity.
7. Verify Prometheus A and B run matching rules/configs and targets via `/api/v1/alerts`/`ALERTS`.
8. Verify Prometheus sends to **all Alertmanager peers**, not behind a VIP hiding topology.
9. Check Alertmanager `/api/v2/status` and `alertmanager_cluster_members`/`failed_peers`.
10. If fingerprints match yet notifications duplicate, check routes/`continue`/receivers/grouping/silences.
11. Check `group_wait`, `group_interval`, `repeat_interval`, and nflog retention.
12. Inspect integration logs (receiver/webhook/email) for retries/fanout downstream of Alertmanager.
13. Apply a **small, controlled change** in staging/canary; validate Prometheus/AM configs before rollout.
14. Test **no duplicates in normal operation**, **single-replica/peer failover**, and **two distinct targets**.
15. Roll out under observation and roll back if alerts are dropped, routes misfire, or HA health degrades.

### 16.3. Do Not Fix Spam by Destroying Redundancy

Mistakes to avoid:
- Disabling rule evaluation on P-B without another alerting ownership architecture.
- Permanently silencing all alerts with `prometheus_replica=b`.
- Cutting one Alertmanager peer off the network so only one destination remains.
- Dropping `instance` or `cluster` from all alerts.
- Disabling all resolved notifications solely to lower message volume (review incident lifecycle policy first).
- Setting `repeat_interval` excessively high without an escalation policy.
- Sending alerts only through a load balancer to one arbitrary AM peer.
- Deleting Alertmanager's notification log without understanding resend effects.
- Turning off health monitoring because alerts "look quieter."

**Fixes must preserve incident accuracy and redundancy**, not merely reduce notifications/s.

## 17. Staging Lab: Verifying Dedup and Failover Without Paging Production

### 17.1. Lab Goals

Build or use an authorized staging environment containing:
- Two Prometheus Server replicas with identical targets/rules.
- Two Alertmanager peers in **the same gossip cluster**.
- An isolated test **webhook capture** endpoint not connected to real on-call.
- A test target that can safely simulate a down state.
- Read access to HTTP APIs/metrics; authorized staging config write access.

The lab never requires breaking production networks. Commands below are examples for learners to execute in staging; **not run** while authoring this lesson.

### 17.2. Step 1 — Record Versions and Config Paths

```bash
prometheus --version
promtool --version
alertmanager --version
amtool --version
```

If using Operator, record `Prometheus.spec.replicas`/`Alertmanager.spec.replicas`, CRD names, Operator version, and GitOps source. Check rendered `alerting.alert_relabel_configs` before editing.

### 17.3. Step 2 — Validate YAML Configs

```bash
promtool check config /etc/prometheus/prom-a.yml
promtool check config /etc/prometheus/prom-b.yml
promtool check rules /etc/prometheus/rules/availability.yml
amtool check-config /etc/alertmanager/alertmanager.yml
```

If file paths differ in staging, use real paths; examples do not auto-create files. `promtool` and `amtool` verify syntax/types only and do not prove alerts deduplicate over the network.

### 17.4. Step 3 — Compare Rules and Labels at Both Sources

```bash
curl -sS 'http://prom-a.example.internal:9090/api/v1/rules'
curl -sS 'http://prom-b.example.internal:9090/api/v1/rules'
curl -sS 'http://prom-a.example.internal:9090/api/v1/alerts'
curl -sS 'http://prom-b.example.internal:9090/api/v1/alerts'
```

Verify:
- Both hold `CheckoutTargetDown` with identical expression, `for`, and labels.
- Test target `checkout-1:8080` shares the same `job`/`instance` on both servers.
- Before `for` elapses, state may be `pending`; do not treat that as an error.
- If one fires and the other does not, inspect scrape paths/clocks/rule evaluation.
- Record `external_labels`, especially `cluster` and `prometheus_replica`.

### 17.5. Step 4 — Verify All Alertmanager Peers Are Discovered

On **each** Prometheus:
- Open Status → Configuration or `/api/v1/status/config` if authorized.
- Verify `alerting.alertmanagers` targets/discovery list **both AM-1 and AM-2**, not an arbitrary VIP.
- Inspect notifier error counters after rule firing.
- Verify URLs/TLS/auth point to the right cluster.

On **each** AM:
- Query `/api/v2/status` and inspect `alertmanager_cluster_members`.
- Verify gossip ports/connectivity and route/sandbox webhook.
- You do not need to wait for alerts to fire before checking config.

### 17.6. Step 5 — Trigger a Test Alert Safely as Authorized

On a staging-only target, use a **test-fixture simulated target-down condition** or a dedicated test exporter. Never shut down production exporters/Ingresses.

If lacking an environment with sufficient privileges:
- Unit-test rules with `promtool test rules`.
- Analyze alert fingerprints theoretically using illustrative JSON payloads.
- Record `NOT_RUN` for notification integration tests rather than faking `PASS`.

### 17.7. Step 6 — Observe Before Fixing Labels

If the environment currently experiences duplicates:
1. Let A and B fire concurrently over a controlled window.
2. Query `/api/v2/alerts` on AM-1 and AM-2.
3. Save both labelsets and fingerprints.
4. Confirm they differ **only** on technical label `prometheus_replica`; if `cluster`/`instance` also differ, investigate separately.
5. Inspect how many notification groups and labels the sandbox webhook received.
6. Record `group_wait`/`repeat_interval` and receiver names to distinguish repeats from duplicates.

### 17.8. Step 7 — Normalize Labels

Once the technical HA replica label is confirmed as the cause, deploy via the config source for **both replicas**:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
```

If Operator already creates this rule, **do not add it again**; hunt for the other mismatched label. After validation, reload/roll out via approved workflow. Never patch a single pod directly expecting Operator to keep it.

### 17.9. Step 8 — Compare Final Identity and Notification Count

After the change:
- AM-1 and AM-2 receive identical final labels for the incident on `checkout-1:8080`.
- `prometheus_replica` is absent from alert payloads.
- `cluster`/`job`/`instance`/`severity`/`team` remain intact.
- One logical alert instance exists with a stable fingerprint inside each Alertmanager.
- Sandbox webhook receives one incident/group notification per route policy.
- Senders still produce multiple HTTP POSTs: that is **redundancy**, not four pages.

Declare duplicate reduction verified only after observing both the webhook and final labels, not merely aggregate notification counters.

### 17.10. Step 9 — Failover of P-A and P-B

In staging, following approved procedure:
1. Simulate P-A unavailable (never deleting production data).
2. Confirm P-B continues evaluating and sending alerts to AM-1/AM-2.
3. Restore P-A, watching notification noise and fingerprint stability.
4. Repeat with P-B unavailable and P-A running.
5. Check whether resetting rule `for` causes an SLO regression.

**If dropping `prometheus_replica` leaves only P-A able to alert**, HA is broken; check for a bad silence/route/filter targeting P-B.

### 17.11. Step 10 — Failover of Each Alertmanager Peer

Test in staging:
- AM-1 temporarily unavailable: AM-2 keeps receiving firing alerts and webhook receives notifications.
- AM-2 temporarily unavailable: AM-1 keeps receiving firing alerts and webhook receives notifications.
- Rejoining gossip restores cluster members to expected count.
- No outbound notifications are silently dropped due to a single VIP hiding an `Alertmanager target`.

Do not treat one brief duplicate notification during recovery as the sole verdict; evaluate **zero missed alerts** and recovery time too.

### 17.12. Step 11 — Two Real Targets Must Remain Two Alerts

Bring down both `checkout-1:8080` and `checkout-2:8080`. Verify:
- Two alert instances carry **different fingerprints** because `instance` differs.
- Alertmanager can batch them into **one group** by `cluster,alertname,team`.
- Webhook template clearly displays both affected targets.
- No rule accidentally drops `instance`/`cluster`.

This ensures **no incident is dropped** while optimizing against spam.

### 17.13. Step 12 — Lab Record

```text
LAB_ID:
PROMETHEUS_VERSIONS:
ALERTMANAGER_VERSION:
OPERATOR_VERSION:
PROM_A / PROM_B:
AM_PEERS:
TEST_TARGETS:
PROM_A/B_RULE_LABELS:
EXTERNAL_LABELS:
EFFECTIVE_ALERT_RELABEL:
AM1_FINAL_LABELS:
AM2_FINAL_LABELS:
FINGERPRINTS:
GROUP_BY / RECEIVER:
GOSSIP_MEMBERSHIP:
NORMAL_NOTIFICATION_COUNT:
P-A_DOWN_FAILOVER:
P-B_DOWN_FAILOVER:
AM-1_DOWN_FAILOVER:
AM-2_DOWN_FAILOVER:
TWO_TARGETS_IDENTITY:
SPLIT_BRAIN_RESULT: NOT_RUN / EXPECTED_FAIL_OPEN / INVESTIGATE
NO_ALERT_LOSS_CHECK:
VERDICT: PASS / NEEDS_FIX / INSUFFICIENT_DATA
```

**PASS** is valid only with real staging evidence. If lacking permission to test failover, record `NOT_RUN` rather than claiming success.

## 18. Common Real-World Mistakes and How to Read Root Causes

### 18.1. Two Different Alert Fingerprints Landing in the Same Group

**Symptom:** `group_by: [alertname,cluster]`, `/api/v2/alerts` holds two records with `prometheus_replica=a/b`. On-call receives one message listing two entries for the same incident.

**Cause:** Grouping batches two alert instances with differing labels; it **does not dedup**. Fix by normalizing the replica label in `alerting.alert_relabel_configs`, not merely tweaking `group_by`.

### 18.2. One Fingerprint Yet Two Webhook Notifications

Possible causes:
- Alertmanager peers sit in two gossip clusters/partitions.
- Routes with `continue: true` send to two receivers sharing an endpoint.
- Webhook integration retries after a timeout.
- One notification is `resolved` and the other is `firing`.
- One notification is a reminder per `repeat_interval`.

Check `/api/v2/status`, `/api/v2/alerts/groups`, notification log metrics, and webhook request IDs/timestamps. **Do not delete `instance`**, because identity is not the culprit.

### 18.3. An Alert "Disappears" After Stripping the Replica Label

If two genuinely distinct targets end up with identical remaining labels, you may have mistakenly dropped:
- `instance`/`pod`/`cluster`/`namespace`.
- An **application** `replica` label instead of Prometheus's.
- Another label alerts rely on for differentiation.

Roll back the broken `labeldrop` rule, restore the label schema, and verify per-target identity and alert correctness. Reducing alert counts by erasing identity is a critical bug.

### 18.4. Expecting Zero Duplicates During Split-Brain

Alertmanager HA is designed to **fail open**. If the gossip cluster splits 1+2 and both partitions still receive alerts, two notifications may be sent. That is the trade-off to avoid dropping critical alerts. Monitor cluster health and heal gossip rather than searching for a nonexistent `--no-duplicates-ever` flag.

### 18.5. Two Prometheus Replicas Do Not Actually Share Targets

If P-A scrapes `checkout-1:8080` while P-B scrapes `10.0.0.11:8080` without a canonical identity label, Prometheus can generate two alerts with different `instance` labels for the same physical server. Fix target relabeling/service discovery and establish a consistent canonical `instance` label; **never** strip `instance` globally just to make two alerts match.

### 18.6. `prometheus_replica` Dropped Yet Alerts Still Differ on `prometheus`

In Operator, external label `prometheus` denotes the **Prometheus resource/installation**. Two distinct Prometheus resources may scrape overlapping targets and run the same rules. If they belong to separate teams/stacks, keeping `prometheus` may be right to avoid confusion. If they are truly one logical HA pair, design ownership/labeling cleanly rather than deleting labels indiscriminately.

### 18.7. Existing Silences Stop Matching After Normalization

If a silence matches `prometheus_replica="a"`, once alert payloads drop that label the matcher stops matching. On-call may think silences "disappeared." Audit and update silences to valid remaining labels with proper audit/time bounds; avoid creating overly broad silences.

### 18.8. Short `group_wait` Causes Back-to-Back Notifications

A group receives alert A, sends after `group_wait: 0s`, and alert B arriving moments later waits for the next `group_interval`; if `group_interval` is small, notifications arrive closely spaced. Raising `group_wait` appropriately batches related alerts, though it will not fix differing label fingerprints.

### 18.9. `repeat_interval` Exceeds `data.retention`

If `repeat_interval: 24h` while notification log retention is shorter, Alertmanager may resend earlier once nflog entries expire. Inspect actual config/`--data.retention` and logs/restarts. Do not mistake a post-restart reminder following lost send history for an HA duplicate bug.

### 18.10. Alertmanager Failover with Differing Route Configs

AM-1 has `receiver=team-a` and AM-2 has `receiver=team-b` pointing to the same paging address. When AM-1 dies, AM-2 may emit differently formatted notifications; while both peers live, duplicates may arise from differing receiver identities. The fix is **synchronizing route/receiver configs** across peers, not gossip alone.

### 18.11. One Prometheus Errors on Send Yet On-Call Still Gets the Alert

That is HA doing its job: P-A failed to reach AM-1, while P-B and AM-2 delivered. Still, P-A's notifier failure must be fixed to restore redundancy; never mark the stack **healthy** merely because a page arrived.

### 18.12. `ALERTS` Metric Count Exceeds Page Count

Both Prometheus replicas record `ALERTS{alertstate="firing"}=1` for the same target, so federated totals may show 2. That **does not** mean Alertmanager sent two notifications; inspect final labelsets/fingerprints and notification metrics.

## 19. Scenario Exercises with Answers

The sample data and responses below are **hypothetical** for diagnostic practice; they are not verified benchmark or production measurements.

### Exercise 1 — Two Replicas, One Target

P-A and P-B run the same `TargetDown` rule for `instance="api-1:8080"`, same `cluster="prod-a"`, same severity/team. P-A sends `prometheus_replica="a"`, P-B sends `prometheus_replica="b"`. How many identities does Alertmanager see?

**Answer:** Two fingerprints/alert instances, because final labelsets differ on `prometheus_replica`. Place an exact `labeldrop` rule for this technical label in `alerting.alert_relabel_configs` on both Prometheus instances.

### Exercise 2 — Changing Only `group_by`

An engineer sets `group_by: [cluster,alertname]`, yet the Alertmanager API still displays two alerts with `prometheus_replica=a/b`. Is this proper dedup?

**Answer:** No. Grouping can batch two alerts into one notification message, yet they retain **two identities**. Final alert labels must be normalized; do not rely on `group_by` to hide duplicates.

### Exercise 3 — Should `instance` Be Dropped?

Two alerts differ on `instance="api-1"` and `instance="api-2"`, with all other labels identical. Should `instance` be dropped so only one page fires?

**Answer:** Not if they are two genuinely distinct targets. Those are two valid incidents/alert instances. You may group them by cluster/alertname into one message while keeping per-target identity.

### Exercise 4 — Preventing Two Clusters from Merging

Both `prod-a` and `prod-b` have `instance="api-1"` down. What happens if `cluster` is dropped?

**Answer:** Two incidents from separate clusters can merge into one fingerprint, hiding an outage or misrouting to the wrong team. Keep `cluster` to distinguish failure domains.

### Exercise 5 — Varying Annotations

P-A has `description="CPU 93%"`, P-B has `description="CPU 95%"`. Labels are identical. Does this create two fingerprints?

**Answer:** No, because annotations do not define alert identity. However, message text can shift based on whichever update arrives most recently; avoid putting fluctuating measurements into labels.

### Exercise 6 — `$value` in Labels

A rule sets `labels.current_cpu='{{ $value }}'`. Why does this cause spam?

**Answer:** Each differing value alters the alert labelset/fingerprint, spawning a "new" alert. Move numeric readings into `annotations` and keep identifying labels stable.

### Exercise 7 — When Are External Labels Added?

Two replicas have `external_labels.prometheus_replica=a/b`, and `alert_relabel_configs` drops that name. What is the execution order?

**Answer:** Rule expression + rule labels → external labels added when sending alert → **alert relabeling** → Alertmanager. Therefore, the rule can drop labels added by `external_labels`.

### Exercise 8 — Proper Placement of Config

Someone places `alert_relabel_configs` at the top level of `prometheus.yml`. Is that schema-valid?

**Answer:** No. It belongs under **`alerting.alert_relabel_configs`**. Run `promtool check config` on the rendered config; never treat YAML with right contents in the wrong block as usable.

### Exercise 9 — Deleting Replica Label from `global.external_labels`

Can you drop this label from both Prometheus instances' `external_labels` to cut duplicate alerts?

**Answer:** Doing so can impact HA `remote_write`/Thanos/Mimir dedup because backends need to distinguish replicas. Prefer normalizing **alert payloads** via `alert_relabel_configs`, keeping metrics external labels if the architecture needs them.

### Exercise 10 — Multiple HTTP Sends

Two Prometheus replicas send to two Alertmanager peers, yielding four HTTP sends for one logical alert. Does that guarantee four notifications to on-call?

**Answer:** No. That is valid HA fanout. Alertmanager identity/gossip/nflog normally produce one notification group under healthy conditions.

### Exercise 11 — Single Alertmanager Endpoint Behind a Load Balancer

Each Prometheus sends only to `am-lb:9093`, backed by two AM peers. Why does this violate HA recommendations?

**Answer:** Each peer is not guaranteed to receive all active alerts; failover can lose alert state if the previous peer dies. Alertmanager docs recommend Prometheus send **directly to every peer** or via equivalent discovery.

### Exercise 12 — Blocking Port 9094

AM-1 and AM-2 are both healthy on 9093 yet fail to gossip because 9094 is blocked. Can duplicate pages happen?

**Answer:** Yes. Peers cannot share silences/nflog and may notify independently. Check cluster members/failed peers, NetworkPolicies, advertise addresses, and transports.

### Exercise 13 — Split-Brain

A 3-peer AM cluster splits 1+2 while the same logical alert fires. On-call gets two notifications. Is `labeldrop` broken?

**Answer:** Not necessarily. During split-brain, Alertmanager **fails open**, prioritizing sending at least one notification from each functional partition. Check final labels first, then cluster membership before modifying rule labels.

### Exercise 14 — Do Silences Replicate?

Create a silence on AM-1; can AM-2 see it too?

**Answer:** Yes, in a healthy gossip cluster under eventual consistency. If both peers do not see identical silences, inspect peer connectivity/split-brain rather than assuming instant synchronous replication.

### Exercise 15 — Do Active Alerts Gossip Instead of Prometheus Fanout?

Prometheus sends only to AM-1. AM-1 dies while AM-2 stays alive. Can gossip guarantee AM-2 holds all active alerts?

**Answer:** No. Active alerts are not used as a replicated queue replacing sender fanout; Prometheus must send directly to **all Alertmanager peers**.

### Exercise 16 — `for=5m` and Two Sources Skewed by Seconds

P-A fires 15 seconds before P-B. Must both share identical `startsAt` to deduplicate?

**Answer:** No; fingerprints rely on labels. Timing differences can still affect notification/resolution timing; check datasets and rule configs.

### Exercise 17 — `group_wait` Set to 0

Two related alerts arrive 10 seconds apart with `group_wait=0`. Why might multiple messages arrive?

**Answer:** The group notifies immediately on the first alert, and the second arriving later can trigger another notification at the next `group_interval`. Use an appropriate `group_wait` to batch, alongside proper identity.

### Exercise 18 — Repeat After 4 Hours

`repeat_interval=4h`, an incident lasts six hours, and on-call is paged twice roughly four hours apart. Did HA dedup fail?

**Answer:** No. This may be an intentional **notification reminder**. Verify timestamps, repeat policy, and group changes.

### Exercise 19 — Repeat Exceeding Retention

`repeat_interval=24h`, while Alertmanager nflog retention is shorter. Why do repeats fire sooner than expected?

**Answer:** Notification repeats are bounded by notification log retention per docs. Check `--data.retention` and whether state persisted/restored properly across restarts.

### Exercise 20 — Route `continue: true`

A critical alert for `team=platform` matches both `pager-primary` and `pager-secondary`, and both receivers email the same mailbox. How do you fix it?

**Answer:** Inspect the routing tree and fanout intent. If two integrations should not both receive the same incident, adjust `continue`/matchers/receivers. This is routing duplication, not a reason to drop more labels.

## 20. Duplicate-Alert Prevention Acceptance Checklist

### 20.1. Incident Identity

- [ ] Both Prometheus HA replicas scrape the same targets and evaluate the same rules.
- [ ] **HA replication** distinguished from target **sharding**.
- [ ] Incident identity defined: `alertname`, `cluster`, `job`, `instance`, `namespace`, `service`, `severity` as needed.
- [ ] Fluctuating measurements/`$value`/timestamps are never placed in alert **labels**.
- [ ] **Final labels/fingerprints inspected on Alertmanager**, not only local `ALERTS`.
- [ ] Only the verified technical `prometheus_replica` label is dropped after confirming provenance.
- [ ] `instance`, `cluster`, and pod/app replica labels are not dropped where needed to separate incidents.
- [ ] Verified that two genuinely different targets still produce two alert identities.

### 20.2. Prometheus and Operator

- [ ] `alert_relabel_configs` placed properly under **`alerting.alert_relabel_configs`**.
- [ ] `labeldrop` regex matches the exact label name, never `.*`.
- [ ] Understood that alert relabeling runs **after `external_labels`**.
- [ ] Metric/`remote_write` labels are not modified when only alert payloads need normalization.
- [ ] Rule files and external labels on P-A/P-B reviewed for consistency.
- [ ] If using Operator, **rendered config** inspected since rules dropping `prometheus_replica` may already be auto-generated.
- [ ] `promtool check config` and `check rules` pass on the actual deployed version.

### 20.3. Alertmanager HA and Notification Routing

- [ ] Each Prometheus sends alerts to **every Alertmanager peer**, not through a single LB.
- [ ] Peers belong to the same gossip cluster with working cluster port and advertise address.
- [ ] `alertmanager_cluster_members`, `failed_peers`, `up`, and expected inventory monitored.
- [ ] Understood that gossip syncs **silences/nflog** and does not replace Prometheus sending alerts to every peer.
- [ ] Accepted **fail-open** behavior allowing possible duplicate pages during split-brain.
- [ ] `group_by` only batches alerts and does not replace fingerprint dedup.
- [ ] `group_wait`/`group_interval`/`repeat_interval` match SLOs and notification-log retention.
- [ ] `continue: true` routes and receivers do not unintentionally double-deliver downstream.
- [ ] Silences/templates no longer depend on the dropped replica label.
- [ ] Downstream webhook/email/PagerDuty retries and dedup verified separately.

### 20.4. Correctness and Redundancy Testing

- [ ] Both Prometheus firing one incident → **identical final labels**.
- [ ] Staging gossip healthy → no notification spam for one incident.
- [ ] P-A down → P-B still sends alerts; P-B down → P-A still sends alerts.
- [ ] AM-1 down → AM-2 still notifies; AM-2 down → AM-1 still notifies.
- [ ] Distinct targets/clusters are never merged mistakenly.
- [ ] One replica is never permanently silenced to "fix" duplicates.
- [ ] Test webhook, redaction, change approval, and rollback exist.
- [ ] Unexecuted tests recorded as **NOT_RUN**, never declared PASS.
- [ ] Clear verdict **PASS / NEEDS_FIX / INSUFFICIENT_DATA** backed by labels, timestamps, versions, and evidence.

## 21. Official References

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `alerting.alert_relabel_configs` schema, external labels, and Alertmanager discovery.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, labels/annotations, `ALERTS`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/alerts`, `rules`, and `status/config`.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): validating configs, rules, and unit tests.
- [Alertmanager — Overview](https://prometheus.io/docs/alerting/latest/alertmanager/): dedup, grouping, silences, inhibition.
- [Alertmanager — High Availability](https://prometheus.io/docs/alerting/latest/high_availability/): gossip/nflog, fail-open, sending to all peers.
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/): routing, group/repeat intervals, and receivers.
- [Alertmanager — Alerts API](https://prometheus.io/docs/alerting/latest/alerts_api/): labels/fingerprints, annotations, APIv2.
- [Prometheus Operator — HA](https://prometheus-operator.dev/docs/platform/high-availability/): HA replicas, shards, and gossip.
- [Prometheus Operator — API](https://prometheus-operator.dev/docs/api-reference/api/): replica labels, `additionalAlertRelabelConfigs`.
- [Grafana — Meta monitoring](https://grafana.com/docs/grafana/latest/alerting/set-up/meta-monitoring/): notification and peer health metrics.
