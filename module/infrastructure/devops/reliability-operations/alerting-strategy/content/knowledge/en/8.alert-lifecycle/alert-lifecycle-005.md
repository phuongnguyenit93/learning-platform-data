# Managing Active Alerts Across System Restarts

Restarts of Prometheus, Alertmanager, or a component in the notification pipeline can happen while alerts are in the Pending or Firing state. Once the system comes back up, the on-call team needs to know which alerts are still active, which have recovered, which silences still apply, and whether notifications were duplicated or dropped. If lifecycle state is not managed across restarts, routine maintenance can unleash a flood of duplicate pages or make an ongoing incident look like it has ended.

In the DEVOPS_ALERTING_STRATEGY module, managing alerts across restarts is part of operational reliability. Distinguish rule evaluation state in Prometheus, notification state in Alertmanager, and incident handling state of the on-call team. Each layer has its own stored data, recovery mechanisms, and limitations. This lesson covers preparing persistence, safe restarts, verifying alerts after restart, and testing state-loss scenarios.

## 1. Distinguishing Rule, Alert, and Incident State

An alert passes through multiple components. Each component manages one piece of the lifecycle:

| Layer | State or Data | Question After Restart |
|---|---|---|
| Prometheus rule evaluation | Inactive, Pending, Firing; when condition first became true | Does the rule resume calculating accurately and preserve appropriate Pending time? |
| Alert payload | Labels, annotations, startsAt, endsAt, and send state | Does the alert keep the same identity and remain valid? |
| Alertmanager | Alert groups, silences, notification log, and send schedule | Do silences still exist? Are notifications duplicated? |
| On-call / incident process | Assignee, acknowledgment, owner, timeline, and actions taken | Does on-call still know who owns the incident and what the next step is? |

Prometheus decides whether the alert condition is true based on rules and metrics data. Alertmanager receives alerts, groups them, applies silences/inhibition, and sends notifications. The incident management or on-call process tracks who took ownership and what step the incident is in.

Firing state in Prometheus does not mean on-call received a page. A sent notification does not mean the incident is resolved. On restart, inspect each layer separately rather than merely seeing a green dashboard or a running process.

## 2. Pending, Firing, and Resolved Lifecycle

A typical alert rule passes through these states:

1. **Inactive:** the expression does not satisfy the condition or has no matching alert instance.
2. **Pending:** the expression is true, but the hold duration in `for` has not elapsed yet.
3. **Firing:** the condition has persisted for the full duration and the alert is sent to Alertmanager.
4. **Resolved:** the condition is no longer true; the alert is marked ended and resolved status may be sent to Alertmanager per configuration.

Example:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum(rate(http_requests_total{
            service="checkout",
            outcome="bad"
          }[5m]))
          /
          clamp_min(
            sum(rate(http_requests_total{
              service="checkout",
              outcome=~"good|bad"
            }[5m])),
            0.000001
          ) > 0.02
        for: 10m
        labels:
          severity: page
          service: checkout
          team: payments
~~~

In this example, the condition must remain continuously true for 10 minutes before moving to Firing. If Prometheus restarts while the alert is Pending, the post-restart outcome depends on state restoration capabilities, TSDB data, and the running configuration/version. If Pending state is not restored, the `for` duration may restart from scratch, delaying the alert longer than expected.

If an alert was Firing before restart, the rule is re-evaluated once Prometheus resumes. If the condition is still true, the alert should continue appearing with the same identity. If the condition recovered during the downtime, post-restart evaluation may yield Resolved. Verify actual behavior in your deployed version and configuration rather than assuming all states restore identically.

## 3. Which Data Must Be Persisted?

### Prometheus

Prometheus stores metric data in its TSDB and uses internal state data to support alert rule restoration. The internal `ALERTS` series reflects alert state; `ALERTS_FOR_STATE` is used in the mechanism that restores alert state across restarts in supported versions.

Restoration depends on TSDB data surviving, restart timing, outage duration, and the alert-state recovery options of your Prometheus version. If a container is recreated without mounting the TSDB directory on a persistent volume, required data and state can be lost. Pending alerts may then reset their `for` timers, and local TSDB metric history may be incomplete.

Requirements to ensure:

- The TSDB directory resides on a persistent volume with a lifecycle independent of the container.
- Ownership and write permissions for the Prometheus process user are preserved after mounting.
- Capacity, retention, and write throughput meet operational requirements.
- Snapshots and backups are tested for restore capability.
- Alert state restoration options are checked for the specific deployed Prometheus version.
- Do not delete or recreate the data directory during a routine restart.

### Alertmanager

Alertmanager must persist silence state and the notification log (nflog) on durable storage. The notification log lets the system know which notifications have already been sent so it can control repeats per repeat interval and grouping policies. Silences store creator, matchers, start/end times, and suppression reason.

If Alertmanager runs in a container without its data directory on a persistent volume, replacing the container can wipe silences and the notification log. Consequences can include:

- Active maintenance silences disappear, causing active alerts to re-notify.
- Notification log loss causes already-sent notifications to fire again after restart.
- State across replicas diverges if each replica lacks its own stable storage.
- On-call responders struggle to explain why the same alert reappeared after restart.

In HA deployments, each replica needs its own persistent storage following a supported model. Do not mount the same concurrent-write data directory across multiple replicas unless your version and storage backend documentation explicitly confirm it is supported. HA gossip/clustering syncs state across nodes but does not replace per-node persistence.

## 4. Distinguishing Process Restart, Node Restart, and Storage Loss

Different restart scenarios carry different risks:

| Scenario | Data Likely Preserved | Primary Risk |
|---|---|---|
| Process restart, data directory kept | TSDB, silences, and notification log depending on component | Evaluation gap or notification delivery gap |
| Container replacement, persistent volume kept | Data preserved if mounted at the right path | Wrong permissions, wrong mount path, or version mismatch |
| Node replacement, volume reattached | Recoverable if volume is intact and consistent | Attach time, filesystem recovery, staleness of latest data |
| Data directory deleted or recreated | Local state may be lost | Alert state, silences, and notification dedup lost |
| All HA replicas lost | Depends on storage and per-node recovery | Delivery outage, split state, and duplicate notifications |
| Old snapshot restored | State reverts to snapshot timestamp | Alerts/notifications newer than snapshot may re-send |

Do not call all of these "a normal restart." Replacing a process with an intact volume is completely different from creating a fresh data directory. Runbooks must state which actions are allowed and how to verify storage is mounted properly before the service accepts traffic.

## 5. Keeping Alert Identity Stable Across Restarts

Alertmanager identifies alerts by their label set. If labels change after restart, the system may treat the alert as a new alert instance. For example, adding pod name, container ID, or timestamp to labels gives the same issue a new fingerprint whenever the workload is recreated.

Principles:

- Keep identifying labels stable, such as alertname, service, region, environment, and team.
- Do not put timestamps, request IDs, pod UIDs, or random values into labels.
- Use annotations for values that change over time, such as current metric value, dashboard links, or investigation details.
- Ensure service/region labels are attached consistently before and after restart.
- Check Prometheus external labels for identifying alert sources in multi-cluster environments.

A stable alert identity lets Alertmanager continue recognizing the same issue and applying grouping, inhibition, silences, and notification logs as expected. If label schemas change during a restart, treat that as a configuration change affecting the alert lifecycle and test it separately.

## 6. Restarting Prometheus While Alertmanager Stays Up

When only Prometheus restarts, Alertmanager can keep running and retain received alerts until they are updated or expire according to alert timestamps and related configuration. While Prometheus is not sending updates, Alertmanager's observed state may lag behind the latest service state.

Recommended operational sequence:

1. Verify Prometheus has a persistent volume and current rule files.
2. Record currently Pending/Firing alerts and critical SLOs before restarting.
3. Confirm Alertmanager is running and Prometheus can reach Alertmanager endpoints.
4. Restart Prometheus using your deployment mechanism.
5. Wait for readiness and rule evaluation completion.
6. Verify targets, rule health, query health, and active alerts.
7. Confirm ongoing alerts retain the same labels and reasonable start times.
8. Verify Alertmanager receives updates and notifications are not unexpectedly duplicated.
9. Cross-check against real SLIs and service dashboards.

Do not delete the TSDB to "clean up" state during a restart. If replacing a data directory or restoring a snapshot is needed, treat that as a dedicated data-recovery operation with a plan, owner, and post-restore verification.

## 7. Restarting Alertmanager While Prometheus Stays Up

When Alertmanager restarts, Prometheus can keep evaluating rules and sending alerts once the endpoint becomes ready. In HA setups, ensure remaining nodes can handle notifications and cluster state stays synchronized.

Recommended sequence for a replica:

1. Confirm other replicas are healthy and able to receive traffic.
2. Verify the storage volume of the replica to be restarted is mounted properly.
3. Inspect cluster status and critical silences/notification logs.
4. Restart one replica at a time.
5. Wait for the replica to rejoin the cluster and peer status to stabilize.
6. Confirm Prometheus sends alerts to the replica's endpoint.
7. Verify silences remain intact, the notification log was read, and alert groups are rebuilt.
8. Observe notifications long enough to catch duplicates or dropped messages.
9. Proceed to the next replica only after the current replica is healthy.

Do not restart all replicas simultaneously if your goal is uninterrupted notification delivery. For a single Alertmanager instance, schedule a notification gap, verify persistence, and ensure Prometheus keeps retrying/resending alerts per your version's behavior.

## 8. Restoring Silences and Maintenance Windows

Silences suppress notifications for alerts matching label matchers over a time window. They do not stop rule evaluation and do not move alerts to Inactive. After a restart, verify silences still exist and matchers still align with current labels.

A silence should include:

- Narrow matchers, such as service=checkout and environment=production.
- Creator or accountable owner.
- Maintenance or investigation reason.
- Clear start and end times.
- Related ticket/change or incident link if applicable.

Do not use open-ended silences to mask unhandled alerts. If storage is lost, silences can disappear and alerts re-send. If an old snapshot is restored, expired silences or silences created after the snapshot may have wrong states. After restart, inspect the silence list and expirations.

Creating scoped silences via Alertmanager UI or API must follow proper permissions and organizational process. Do not copy an old silence and extend its duration without confirming the incident or maintenance is still active.

## 9. Notification Log, Grouping, and Duplicate Risk

Alertmanager grouping combines alerts sharing group labels into one notification group. The notification log records sent notifications to decide when to re-send under group interval and repeat interval. When Alertmanager restarts, groups are reconstructed from incoming alerts; subsequent sending behavior depends on the notification log, storage, restart timing, and pipeline state.

Common causes of duplicate notifications:

- Notification log lost due to non-persistent data directory.
- Alert labels changed, changing the fingerprint or group key.
- Grouping labels changed during a config rollout.
- Restoring an old snapshot wiped recent notification records.
- Receiver retries or timeouts left the sender uncertain whether the receiver processed the earlier notification.
- Multiple replicas lacked proper HA state or supported storage consistency.

Exactly-once delivery cannot be guaranteed by Alertmanager alone. A receiver may have processed a request while the response was lost, triggering a sender retry. Notification receivers should support idempotency or deduplication by alert fingerprint, group key, and appropriate timestamp/event. On-call responders should also check alert identity and incident IDs to avoid opening multiple incidents for the same issue.

## 10. Handling Pending/Firing Alerts During Data Gaps

During a Prometheus restart or telemetry outage, rules may not evaluate for a period. After startup, distinguish:

- Condition is still true and the alert must stay Firing.
- Condition recovered during the outage.
- No data is available to evaluate the condition.
- Rule or query errors prevent determining state.
- Pending alerts must restore their hold time or restart per policy.

Never treat a query returning an empty vector as zero. For an error-ratio rule, having zero requests can leave the expression empty. When metrics vanish completely, the rule may fail to alert on a telemetry failure. Maintain independent alerts for scrape failures, missing targets, missing heartbeats, and rule evaluation failures.

Options such as `for` and `keep_firing_for` have distinct effects:

- `for` requires the condition to persist long enough before moving Pending to Firing.
- `keep_firing_for` keeps an alert Firing briefly after the condition clears, reducing flapping or brief data drops.
- State restoration across restarts is a separate Prometheus mechanism depending on state data, version, and configuration.

Do not use `keep_firing_for` as a substitute for persistence or Pending state restoration. Test both real alert recovery and missing-telemetry scenarios.

## 11. Safe Restart Sequence for Multi-Component Systems

A restart can affect Prometheus, Alertmanager, exporters, service discovery, notification receivers, and dashboards. Break the operation into verifiable steps:

~~~text
Before restart
   |
   v
Record alerts, silences, rules, and storage
   |
   v
Verify HA / receivers / volumes
   |
   v
Restart components one by one per plan
   |
   v
Wait for readiness and reconnection
   |
   v
Check rule evaluation and active alerts
   |
   v
Check silences, grouping, notification log
   |
   v
Send test alert and verify receiver
   |
   v
Cross-check real SLIs, close change
~~~

No single restart order fits every architecture. If Alertmanager is standalone, schedule a notification gap and verify Prometheus resumes sending alerts when it returns. With HA, keep enough healthy replicas throughout. If restarting Prometheus, verify Alertmanager retains active alert state and does not treat a brief update pause as a new incident.

At each step, define go and stop conditions. For example, do not restart the next replica until cluster peers stabilize; do not end maintenance if the notification receiver has not received a test alert; do not mark complete if a Firing alert disappeared without evidence of SLI recovery.

## 12. Checking Readiness and Health After Startup

A running process does not prove the alerting system is ready. Verify each layer:

| Component | Check | Signals to Confirm |
|---|---|---|
| Prometheus | HTTP readiness/health, TSDB status, targets | Queries and rule evaluations are working |
| Rule engine | Rule health, evaluation duration, evaluation failures | No errors loading or executing rules |
| Alertmanager | Health endpoint and cluster status | Replicas healthy, peers stable |
| Storage | Volume mount, write permissions, capacity | Prior data intact and new writes succeed |
| Notification receiver | Test endpoint or synthetic notification | Notification received and acknowledged properly |
| On-call integration | Acknowledgment or test event | Right team and right on-call schedule |
| Dashboard | SLI queries and alert state | Fresh data and sufficient history to compare |

Some health endpoints only check that the process or HTTP handler is alive. They do not confirm rules have finished evaluating, Alertmanager has joined its cluster, or receivers can deliver notifications. Combine technical health checks with an end-to-end test alert.

## 13. Persistence Configuration Example

The example below illustrates mounting persistent data directories for Prometheus and Alertmanager with Compose. Paths, users, retention, versions, and resources must be adapted to your deployment environment:

~~~yaml
services:
  prometheus:
    image: prom/prometheus:VERSION_PINNED
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
      - "--storage.tsdb.retention.time=15d"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    restart: unless-stopped

  alertmanager:
    image: prom/alertmanager:VERSION_PINNED
    command:
      - "--config.file=/etc/alertmanager/alertmanager.yml"
      - "--storage.path=/alertmanager"
    volumes:
      - ./alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
      - alertmanager-data:/alertmanager
    restart: unless-stopped

volumes:
  prometheus-data:
  alertmanager-data:
~~~

`VERSION_PINNED` is a placeholder, not a valid image tag to run verbatim. Pin a tested version, manage backups, and verify upgrade compatibility. Named volumes outlive containers, but you still need backups and restore procedures. Never treat a single host's local volume as protection against total host loss.

In Kubernetes, use StatefulSets and appropriate persistent volume claims for stateful components. Verify storage classes, reclaim policies, access modes, snapshots, and volume reattachment when pods reschedule onto different nodes. Avoid `emptyDir` for data that must survive pod replacement.

## 14. Post-Restart Alert Handling Runbook

When alerts reappear or vanish after a restart, on-call responders should follow this order:

1. **Identify what restarted:** Prometheus, Alertmanager, receiver, or the entire node.
2. **Check timing:** compare restart time against `startsAt`, `endsAt`, notification timestamps, and maintenance schedules.
3. **Verify storage:** is the volume mounted properly, does the data directory have pre-restart data, and were there permission or restore errors?
4. **Check rules:** are rules loaded, do evaluations succeed, and do queries return data?
5. **Check identity:** did alert labels change before/after restart, generating a new fingerprint?
6. **Check Alertmanager:** do silences, alert groups, peer status, and the notification log look reasonable?
7. **Check receivers:** did notifications arrive, and are there retries or deduplication on the receiving side?
8. **Cross-check SLIs:** verify whether the incident is genuinely active or recovered using metrics, logs, traces, and user checks.
9. **Update incident:** keep owner, acknowledgment, and timeline current in the incident/on-call system.
10. **Close the change:** close the change only after the alert path is working and all alert states are accounted for.

If an alert vanished while SLIs are still bad, treat the issue as unresolved. If alerts re-sent with the same fingerprint for the same incident, deduplicate per process; do not disable alerts just to clean up notifications. If a silence was lost, recreate a narrowly scoped silence with a clear expiration after verifying authorization.

## 15. Testing Restarts Before Production Rollout

A test plan should cover every state layer:

| Scenario | How to Test | What to Verify |
|---|---|---|
| Prometheus restarts while alert Pending | Hold condition true for part of `for`, then restart | Pending duration restores or resets per policy |
| Prometheus restarts while alert Firing | Keep error active across restart | Alert continues evaluating and sending with stable identity |
| Alert recovers during outage | Return SLI to normal while Prometheus is stopped | After restart, alert resolves per new state |
| Alertmanager restarts, volume kept | Create silence and send notification before restart | Silence and notification log are restored |
| Alertmanager restarts, volume lost in test env | Controlled test in staging | Confirm silence/dedup loss risk and re-send behavior |
| One HA replica restarts | Stop one node at a time | Remaining nodes keep receiving alerts and cluster converges |
| Receiver timeout | Simulate slow or unresponsive receiver | Retries do not create duplicate incidents beyond policy |
| Label change | Controlled label change in staging | Recognize new alert fingerprint/group key |
| Missing telemetry | Cut scrape or heartbeat | Independent missing-telemetry alert triggers |

Use synthetic data and test receivers to avoid waking production on-call unexpectedly. Never delete production volumes to test state loss. If storage-loss testing is needed, use staging or a recoverable data copy.

With Prometheus, use `promtool check rules` and `promtool test rules` to verify rules, then run restart tests in a representative environment. With Alertmanager, verify config, silence lifecycle, notification log, and HA behavior for your running version. Document both expected results and known limitations.

## 16. Monitoring Health of the Alerting System Itself

The alerting system needs its own monitoring so operations teams know when the alert pipeline breaks. Signals to monitor:

- Prometheus scrape failures and target availability.
- Rule evaluation failures and evaluation duration.
- Pending/Firing alert counts by service and severity.
- Alertmanager notification failures, retries, and successful deliveries.
- Cluster peer health and convergence time.
- Storage volume usage, write errors, and snapshot age.
- Time from alert firing to receiver acknowledgment.
- Duplicate or receiver-deduplicated notification counts.

Do not monitor Alertmanager solely with an alert sent by Alertmanager itself over the exact same pipeline. Use an independent check, such as external synthetic notifications or platform health checks. If the entire primary pipeline goes down, alerts about that outage must have an alternate channel.

## 17. Pre- and Post-Restart Checklist

**Before restart:**

- Record currently Pending/Firing alerts and related incidents.
- Verify Prometheus TSDB and Alertmanager data directories are on persistent storage.
- Verify volumes, write permissions, capacity, and backups.
- Record active silences, owners, and expirations.
- Check HA replicas, receivers, and on-call schedules.
- Pin versions and prepare rollback in case config or binary issues arise.

**After restart:**

- Verify process, readiness, and storage mounts.
- Verify Prometheus targets and rule evaluations are healthy.
- Check active alerts for reasonable labels and states.
- Verify Alertmanager peers, silences, and notification log.
- Send a test alert through the intended receiver and confirm acknowledgment.
- Cross-check real SLIs against alert states.
- Check for duplicate/missing notifications and update incident timelines.
- Close the change only after the alerting pipeline is verified.

Managing alerts across restarts requires protecting state data, keeping alert identities stable, and inspecting each layer of the pipeline separately. When Prometheus restores rule state properly, Alertmanager preserves silences and the notification log, receivers support deduplication, and on-call cross-checks against real SLIs, system restarts create far less noise and never lose track of ongoing incidents.
