# Inhibiting Consequence Alerts When a Suitable Cause Alert Exists

An infrastructure-layer incident can trigger many symptoms across dependent services. For example, a database outage can cause connection timeouts to spike, checkout requests to fail, latency to increase, and queues to back up. If each symptom sends its own page, the on-call team may receive multiple notifications describing the same incident. Inhibition in Alertmanager temporarily suppresses notifications for consequence alerts when a suitable cause alert is firing within the same scope.

Inhibition is useful for reducing noise, but an overly broad rule can mask an independent incident. Proper design requires clearly defining the source alert, target alerts, and the labels that must match identically. You must test behavior when the cause appears, when the cause resolves, when labels are missing, and when two incidents occur in different regions.

After this lesson, you will be able to:

- Explain the roles of source alerts, target alerts, and `equal` labels in inhibition.
- Distinguish inhibition from grouping, deduplication, and silencing.
- Write inhibition rules scoped by `service`, `environment`, `region`, or `cluster`.
- Identify risks when labels used for matching are missing or empty.
- Predict notification behavior when the source begins firing or transitions to resolved.
- Test rules to ensure inhibition reduces duplicate notifications without masking independent incidents.

## 1. When Is Inhibition Needed?

Inhibition is appropriate when a high-confidence, high-severity alert already describes the root cause or primary condition, and several other alerts are merely predictable consequences within the same scope.

For example:

~~~text
DatabaseUnavailable (page)
       |
       +--> CheckoutDatabaseTimeout (warning)
       |
       +--> OrdersQueryLatencyHigh (warning)
       |
       +--> WorkerRetryRateHigh (warning)
~~~

When a region's database is genuinely unavailable, the on-call team needs to prioritize resolving the primary alert. Timeout, latency, and retry alerts still hold diagnostic value, but sending separate notifications for each adds noise while the root cause is already clear.

Inhibition keeps consequence alerts in the `firing` state inside the observability system while preventing their notifications from being sent as long as the inhibition condition holds. This allows operators to inspect symptom states and data whenever needed.

### Signs That Inhibition May Be Appropriate

- A reliable cause alert fires before or alongside multiple known symptoms.
- Consequence alerts do not require independent action while the root cause is being handled.
- Source and target can be identified via stable `alertname`, `severity`, and labels.
- A shared scope exists—such as `environment`, `region`, `cluster`, or `dependency`—to prevent cross-scope inhibition.
- Once the source resolves, targets should be allowed to notify if they remain firing.

Do not use inhibition simply because two alerts often appear together. There must be a clear operational relationship explaining why addressing the source makes separate target notifications unnecessary.

## 2. Source, Target, and Equal Labels

An inhibition rule in Alertmanager has three main parts:

| Component | Meaning | Design question |
|---|---|---|
| Source matchers | Select cause alerts permitted to inhibit others. | Which alert is reliable and severe enough to act as the source? |
| Target matchers | Select consequence alerts that may be inhibited. | Which symptoms do not need separate notifications while the source is active? |
| Equal labels | Labels that must share identical values between source and target. | Which shared scope must two alerts belong to before inhibition applies? |

Inhibition takes effect only when a matching source alert is firing, a matching target alert is also firing, and the labels in `equal` match in value. A source that has resolved or stopped being active no longer inhibits targets.

### Choosing the Source Alert

The source should be a signal reflecting a clear root condition or scope of outage. Examples:

- `DatabaseUnavailable`.
- `ClusterUnreachable`.
- `RegionNetworkPartition`.
- `QueueBrokerUnavailable`.
- `PaymentProviderUnavailable`.

A standalone high-CPU alert is usually not a good source for inhibiting a suite of latency alerts. High CPU may simply reflect normal load growth and does not prove a shared root cause.

A source should have:

- Tested trigger conditions with low false-positive rates.
- A `severity` reflecting impact level.
- Stable scope labels such as `env`, `region`, `cluster`, or `dependency`.
- Clear ownership and a runbook so responders know what action to take.

### Choosing Target Alerts

Targets are consequence alerts whose separate notifications add noise while the source is firing. Examples:

- `CheckoutDatabaseTimeout`.
- `OrdersQueryLatencyHigh`.
- `WorkerDatabaseRetryHigh`.
- `DatabaseConnectionPoolWaitHigh`.

Include in targets only alerts that genuinely relate to the source. Do not use a blanket matcher like `severity=warning` to inhibit all warning alerts in an environment, as independent issues could be masked.

### Choosing Equal Labels

`equal` defines the scope to which both source and target must belong. Examples:

- `env`: same `production` or `staging`.
- `region`: same deployment region.
- `cluster`: same cluster.
- `dependency`: same database or broker.

If the source is a database shared across multiple services, a `dependency` label may be a better shared key than `service`. The `service` label on source and target may differ, so you should not require `equal` on `service` if the two alerts describe different components sharing a single database.

## 3. Example: Database Outage Inhibits Consequence Alerts

Suppose the `checkout` and `orders` services both depend on the `orders-db` database. When the database goes down, the `DatabaseUnavailable` alert fires at `page` severity. Timeout and query latency alerts for both services are direct consequences.

The alerts must carry consistent labels:

~~~yaml
# Source alert
labels:
  dependency: orders-db
  env: production
  region: ap-southeast-1
  severity: page

# Target alert
labels:
  dependency: orders-db
  env: production
  region: ap-southeast-1
  severity: warning
~~~

Illustrative inhibition rule:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="DatabaseUnavailable"
      - severity="page"
    target_matchers:
      - alertname=~"CheckoutDatabaseTimeout|OrdersQueryLatencyHigh|WorkerDatabaseRetryHigh"
      - severity="warning"
    equal: ['dependency', 'env', 'region']
~~~

When `DatabaseUnavailable` fires with `dependency=orders-db`, `env=production`, and `region=ap-southeast-1`, targets sharing those three values have their notifications inhibited. Targets in another region or depending on another database can still send notifications.

This is a configuration example; `alertname`, labels, and matchers must match your actual rules. Receivers and routing are configured separately in the `route` section of Alertmanager.

### Why Not Use `equal` on `service`?

The source describes the database, whereas targets may describe `checkout`, `orders`, or `worker`. If `service` differs, requiring `equal` on `service` will fail to match and inhibition will not occur. The `dependency` label represents the shared relationship more accurately.

Conversely, if both source and target belong to the same service and the outage should only inhibit within that service, adding `service` to `equal` narrows the scope appropriately.

## 4. Choosing a Safe Inhibition Scope

The `equal` scope must be narrow enough that the source only inhibits targets within the same blast radius.

| Scenario | Labels to consider in `equal` |
|---|---|
| Shared database in one region | `dependency`, `env`, `region` |
| Broker deployed per cluster | `dependency`, `env`, `cluster` |
| Full cluster connectivity loss | `env`, `cluster` |
| Single-service outage in one region | `service`, `env`, `region` |
| Multi-tenant dependency isolated by tier | `dependency`, `env`, `tenant_tier` |

There is no single `equal` list that fits every rule. Choose labels representing the boundary that a source alert actually covers.

### Scope Too Broad

Suppose a `DatabaseUnavailable` source fires only in region A, while the inhibition rule only specifies `equal` on `env`. If a `CheckoutDatabaseTimeout` target in region B also has `env=production`, that target can be inhibited even though the database in region B is healthy and the timeout has a different cause.

This is a dangerous bug because an independent incident can lose its notifications. Add `region` or `cluster` to `equal` if that defines the boundary of the source.

### Scope Too Narrow

If a database source and a checkout target share a dependency, but the source does not have the same `service` label as the target, using `equal` on `service` causes the rule to never match. Similarly, if the source lacks a `cluster` label that the target carries, matching may fail to work as intended.

Design label schemas upfront for both source and target. If a shared relationship is needed, attach a label like `dependency` or `failure_domain` to both alert types.

## 5. Risks When Labels Are Missing or Empty

This requires special care in Alertmanager: when a label listed in `equal` is absent on both source and target, its value is treated as an empty string on both sides. Thus, two alerts both missing the label can be considered equal for that label.

For example, if a rule uses:

~~~yaml
equal: ['env', 'region']
~~~

If both source and target lack `region`, they can satisfy the `equal` condition for `region` because both have an empty value. This can allow a source in an undetermined scope to inhibit a target in an undetermined scope unintentionally.

Preventive measures:

- Ensure source and target always carry required scope labels.
- Standardize values such as `production`, `staging`, and region names.
- Never treat a missing label as an intentional wildcard.
- Enforce rules or data-quality checks to catch alerts missing `env`, `region`, `cluster`, or `dependency`.
- Explicitly test both the case where labels are missing on both sides and missing on only one side.

Do not include labels in `equal` unless instrumentation guarantees their presence. If a dimension does not apply to that alert type, design different matchers and scopes rather than relying on empty values.

## 6. Behavior Across the Source and Target Lifecycle

Inhibition depends on the current state of alerts, so you must understand what happens when a source begins firing, a target arrives late, or a source resolves.

| Scenario | Expected behavior |
|---|---|
| Source firing, target firing, `equal` matches | Target notifications are inhibited. |
| Source firing, target firing, `equal` does not match | Target is not inhibited by this rule. |
| Source resolved, target still firing | Target is no longer inhibited by that source and may notify. |
| Source fires first, target appears later | Target can be inhibited immediately once matchers and `equal` match. |
| Target fires first, source appears later | Once the matching source starts firing, the target can transition to inhibited state. |
| Source and target both lack an `equal` label | May be treated as matching empty values; must test and prevent via label schema. |
| One alert matches both source and target matchers | That alert does not inhibit itself under inhibition rules. |

When the source resolves, the target may send notifications if still firing. Actual delivery timing is also governed by `group_wait`, `group_interval`, `repeat_interval`, and notification group state. On-call teams should know they may receive a delayed notification for a symptom that persists after the root cause clears.

Inhibition does not delete the target alert, transition the target to `resolved`, or stop Prometheus from evaluating rules. It only governs Alertmanager notifications.

## 7. How Inhibition Differs from Grouping, Deduplication, and Silencing

These noise-reduction mechanisms serve different purposes:

| Mechanism | Question | Behavior |
|---|---|---|
| Grouping | Which alerts should appear in the same notification? | Combines alert instances according to `group_by`. |
| Deduplication | Does the same notification state need to be sent again? | Limits repeated sending for a group based on state and timing. |
| Inhibition | Is an eligible source alert firing that makes the target less needful of a separate notification? | Suppresses target notifications when source and `equal` match. |
| Silence | Should notifications matching certain matchers be paused temporarily? | Skips notifications per operator-created matchers and time window. |

Examples:

- Grouping combines 12 checkout pod alerts into one notification by `service` and `cluster`.
- Deduplication avoids resending an identical notification right after the first delivery if the group has not changed.
- Inhibition suppresses `CheckoutDatabaseTimeout` while `DatabaseUnavailable` for the same `dependency` and `region` is firing.
- Silencing pauses alerts for a cluster during an approved maintenance window.

Do not use silences to replace inhibition when a source-target relationship can be expressed by rule. Do not use grouping to assume alerts in the same group share a root cause.

## 8. Common Inhibition Patterns

### Cluster Outage Inhibits Node and Workload Alerts

When a cluster control plane or cluster connectivity fails completely, numerous nodes and workloads may report scrape failures. A `ClusterUnreachable` source can inhibit `NodeNotReady` and `WorkloadUnreachable` targets within the same cluster.

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="ClusterUnreachable"
      - severity="page"
    target_matchers:
      - alertname=~"NodeNotReady|WorkloadUnreachable"
    equal: ['env', 'cluster']
~~~

Use this only when the source truly covers the entire cluster. If only a single node is lost, the source should not inhibit alerts from other nodes.

### Broker Outage Inhibits Consumer Backlog Alerts

An unavailable broker can cause consumer retries and queue age to rise. Consequence alerts can be inhibited if they share the same broker, cluster, and environment:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="QueueBrokerUnavailable"
      - severity="page"
    target_matchers:
      - alertname=~"ConsumerLagHigh|QueueAgeHigh|ConsumerRetryHigh"
    equal: ['dependency', 'env', 'cluster']
~~~

Do not inhibit every consumer alert. An individual message-processing failure or dead-letter queue growth caused by invalid data may be an independent incident that still requires notification.

### Network Partition Inhibits Same-Region Reachability Alerts

A reliable network partition alert can inhibit certain reachability alerts for dependencies within the same failure domain. Use `region`, `availability_zone`, or `network_segment` matching your topology. If the source only reflects one subnet, do not use it to inhibit targets across the entire region.

## 9. Step-by-Step Inhibition Rule Design

1. **Identify the failure mode:** Determine which root cause generates multiple consequence alerts.
2. **Select the source:** Find an alert capable of proving the root cause or primary condition.
3. **List targets:** Select only consequence alerts that do not need separate notifications while the source is active.
4. **Define the failure domain:** Determine which `region`, `cluster`, `dependency`, `service`, or environment must match.
5. **Audit labels:** Ensure both source and target have all required `equal` labels with identical names and standardized values.
6. **Write narrow matchers:** Use specific `alertname`, `severity`, and conditions; avoid overly broad matchers.
7. **Verify lifecycle behavior:** Test source firing, target arriving before/after, source resolving, and lingering alerts.
8. **Verify independent incidents:** Targets in another region, another dependency, or a different failure mode must still notify.
9. **Monitor post-deployment:** Track inhibited alerts and verify no critical incidents are masked.

### Sample Review Questions

- Is the source genuinely the root cause or primary condition?
- Can the source fire during a normal condition or due to noise?
- Which targets are direct consequences, and which could be independent?
- Do the `equal` labels accurately represent the failure domain?
- If a label is missing or empty, could the rule inhibit too broadly?
- When the source resolves, do still-firing targets send notifications?
- Are there an accountable owner and runbook for the source alert?

## 10. Testing Inhibition

Do not ship inhibition rules to production based solely on valid YAML syntax. Test the matrix of source, target, and labels.

| Scenario | Source | Target | Equal labels | Expected outcome |
|---|---|---|---|---|
| Same database, same region | Firing | Firing | Match | Target is inhibited. |
| Different region | Firing | Firing | `region` mismatch | Target is still notified. |
| Different dependency | Firing | Firing | `dependency` mismatch | Target is still notified. |
| Source resolved | Resolved | Firing | Match | Target is no longer inhibited by source. |
| Source absent | None | Firing | N/A | Target is notified per route. |
| Source and target both lack `region` | Firing | Firing | Both empty | Must detect the risk and prevent via schema/validation. |
| Target is an independent fault | Firing | Firing | May match some labels | Matchers must ensure independent targets are not selected. |
| Alert matches both source and target | Firing | Same alert | Match | Alert does not inhibit itself. |

### Practical Testing Procedure

1. Use staging or synthetic alerts with simulated labels.
2. Fire the source alert and confirm it is firing.
3. Fire a target sharing the same `dependency`, `env`, and `region`.
4. Confirm the target still appears in the alert list while its notifications are inhibited.
5. Fire a target in a different `region` or `dependency` and confirm notifications are delivered.
6. Resolve the source while the target continues firing; confirm the target is allowed to notify again per group timing.
7. Test missing `equal` labels on both source and target.
8. Check receivers, notification logs, and audits to confirm exactly which alerts were inhibited.

With Alertmanager, you can validate config using `amtool check-config` for your running version. Config validation only verifies syntax; live state testing is still required to prove matchers and `equal` labels behave properly.

## 11. Monitoring Inhibition Quality Post-Deployment

A drop in notification volume is not enough to conclude a rule is good. Monitor:

- Count of target alerts inhibited per source alert.
- Rate of source alerts classified as false positives after incidents.
- Number of incidents where critical targets were unexpectedly inhibited.
- Count of target notifications sent after the source resolved.
- Time from source firing to target inhibition.
- Count of targets not inhibited during the same incident due to label mismatches.
- Rate of alerts missing `env`, `region`, `cluster`, or `dependency` labels.
- On-call team feedback on noise reduction and diagnostic clarity.

If targets frequently notify right after the source resolves even though the incident is over, check whether the targets are resolving properly. If targets keep firing after the root cause clears, examine thresholds, evaluation windows, and metric recovery lag.

If an incident is missed due to inhibition, prioritize narrowing `source_matchers`/`target_matchers` or adding failure-domain labels. Do not expand inhibition solely to cut notifications further without proving a causal relationship.

## 12. Common Mistakes

- Choosing too weak a source, such as high CPU, to inhibit unrelated symptoms.
- Choosing too broad a target, such as all `severity=warning` alerts.
- Omitting `region` or `cluster` from `equal`, causing a source in one place to inhibit targets elsewhere.
- Using `equal` on `service` when source and target describe different services sharing a dependency.
- Relying on `equal` labels that may be missing or empty.
- Failing to standardize label names or values across rules.
- Assuming inhibition deletes alerts or transitions targets to `resolved`.
- Assuming targets will never notify after the source resolves.
- Using inhibition instead of fixing thresholds, telemetry, or unowned alerts.
- Failing to test independent targets and false-positive source firing.

## 13. Pre-Production Checklist

- [ ] Source is a reliable root-cause alert with an appropriate severity.
- [ ] Targets include only genuine consequence alerts safe to inhibit.
- [ ] Source and target share labels representing the failure domain.
- [ ] `equal` includes sufficient scope labels (`env`, `region`, `cluster`, or `dependency`).
- [ ] `equal` labels are always present and carry standardized values.
- [ ] Matchers are not overly broad and do not catch independent alerts.
- [ ] Source and target cannot inadvertently self-inhibit under the configuration.
- [ ] Tested source firing, source resolved, and target arriving before/after.
- [ ] Tested different regions/dependencies and missing labels.
- [ ] Verified targets remain visible in the alerting UI while notifications are inhibited.
- [ ] Verified targets resume notifying if still firing after the source resolves.
- [ ] Owner, runbook, and review process exist for the inhibition rule.
- [ ] Monitoring is in place for inhibited alert counts and unintended masking.

## Conclusion

Inhibition reduces notifications for consequence alerts when a suitable source alert is firing within the same failure domain. Safe design requires a reliable source, specific targets, and `equal` labels accurately reflecting `environment`, `region`, `cluster`, or `dependency`. Pay special attention to missing or empty labels, because two alerts missing an `equal` label can be treated as matching. Inhibition only controls notifications; target alerts still exist and can notify once the source resolves. Testing both shared-cause and independent incidents ensures noise drops without hiding issues that require action.
