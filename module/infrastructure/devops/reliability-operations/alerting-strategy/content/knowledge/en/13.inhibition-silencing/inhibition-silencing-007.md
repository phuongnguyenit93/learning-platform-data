# Maintaining Fault Detection Outside the Maintenance Scope

In **DEVOPS_ALERTING_STRATEGY**, silences and inhibition help reduce unnecessary notifications during maintenance or when a lower-level alert is already explained by a higher-level incident. However, reducing noise does not mean stopping service observation. Throughout maintenance, the system must still detect faults in out-of-scope components, cascading failures, loss of redundancy, and symptoms directly affecting users.

The operational principle is to **pause notifications only for the approved targets and approved time window while continuing to evaluate all remaining signals**. Achieving this requires defining a clear maintenance scope, using narrow matchers, preserving independent checks, and re-verifying once the window closes.

## 1. Distinguishing Notification Suppression from Monitoring Shutdown

These mechanisms are often confused:

| Mechanism | Primary effect | What continues |
|---|---|---|
| Alertmanager silence | Suppresses notifications for alerts matching matchers while the silence is active | Prometheus keeps evaluating rules; alerts can still be `firing` and visible in the UI |
| Alertmanager inhibition | Suppresses target alert notifications when a source alert satisfies conditions and related labels match | Source and target alerts continue to be evaluated and can be displayed |
| Disabling alert rules or removing scrape targets | Stops generating or collecting part of the monitoring telemetry | Only separate independent checks can detect problems in that scope |
| Closing dashboards or manually ignoring alerts | Degrades operator visibility or responsiveness | No guarantee any remaining check will catch an incident |

For planned maintenance, it is usually best to keep rules and telemetry running and use a precisely scoped silence to suppress expected notifications. Never disable entire rules or stop scraping merely to avoid pages; doing so can mask unexpected faults and make recovery verification harder.

A silence does not erase alerts from monitoring data. Operators still need to watch dashboards, alert states, and logs throughout maintenance.

## 2. Precisely Define the Maintenance Scope

Before creating a silence, explicitly record what is actually undergoing maintenance:

- **Service or component:** e.g., `checkout-worker`, a database replica, or an ingress controller.
- **Environment:** `production`, `staging`, or a specific test environment.
- **Region/cluster/instance:** Only the zones or nodes included in the plan.
- **Expected alert types:** e.g., restart or no-data alerts for the node being upgraded.
- **Time window:** Start time, expected end time, and timezone.
- **Owner:** Silence creator, approver, and the team responsible for monitoring.
- **Accepted impact:** Which functions may degrade during the window and which thresholds must still page.

Do not use a vague description like "production maintenance" if only one cluster or a small group of instances is changing. The more specific the scope, the easier it is to keep out-of-scope alerting active.

### Scope Example

Suppose the Platform team upgrades two nodes in `prod-a`, while `prod-b` and other services continue serving users:

| Target | Within maintenance scope? | Monitoring approach |
|---|---|---|
| The two nodes upgraded in `prod-a` | Yes | May silence expected restart/no-data alerts for just those two nodes |
| Remaining nodes in `prod-a` | No | Continue paging on unexpected errors |
| `prod-b` | No | Keep all alerts and independent checks active |
| Service-level checkout error rate | Not automatically in scope | Continue evaluating and page if user impact exceeds threshold |
| External synthetic checks | No | Continue verifying real reachability |
| Alerts for total scrape loss in Prometheus or Alertmanager | No | Keep alerting as this indicates loss of observability |

Even if a plan permits partial capacity reduction, that does not allow ignoring all service errors. SLO thresholds, minimum replica counts, and paging criteria must still be upheld.

## 3. Use Narrow Matchers for Silences

In Alertmanager, a silence applies to alerts whose labels match the declared matchers. Include enough labels to identify the maintenance target precisely.

Example: silencing only `NodeExporterDown` for two nodes in cluster `prod-a` in `production`:

```text
alertname = NodeExporterDown
environment = production
cluster = prod-a
instance =~ (node-17|node-18)
```

Meaning of these matchers:

- `alertname` restricts the alert type allowed to be silenced.
- `environment` prevents accidentally applying to `staging` or another environment.
- `cluster` restricts the deployment cluster.
- `instance` selects only the two approved nodes.

Avoid creating a silence with only `environment=production` or `service=checkout` when the plan affects only a single node. Overly broad matchers can hide newly emerging faults in components not under maintenance.

If multiple expected alert types must be silenced for the same nodes, explicitly list those `alertname` values or create separate silences sharing the same duration and owner. Do not use a broad regex like `alertname=~".*"` solely for convenience.

### Matcher Comparison Examples

| Matcher | Scope | Notes |
|---|---|---|
| `instance="node-17"` and `cluster="prod-a"` | One node in one cluster | Narrow, easy to verify |
| `service="checkout"` | All alerts carrying `service=checkout` | Likely too broad if maintaining only one worker |
| `environment="production"` | Multiple production services | Too broad for nearly any localized maintenance |
| `alertname=~".*"` | Every alert type capable of matching | Should not be used for routine maintenance silences |

Matchers only work if alerts actually carry those labels. Before creating a silence, inspect the label set on active alerts and confirm exact values, including case sensitivity and environment naming conventions.

## 4. Keep Service-Level and SLO Alerts Active

A component under maintenance may produce expected infrastructure alerts, but service-level alerts must still detect impact exceeding acceptable bounds.

For example, when upgrading a checkout worker node:

- You may silence `NodeRestarting` or `NodeExporterDown` for that specific node during the upgrade.
- Continue monitoring checkout transaction success rate, latency, and SLO burn rate.
- Continue monitoring remaining capacity, healthy worker counts, and backlog.
- Page if remaining workers become overloaded, transaction errors rise, or the error budget burns rapidly.

Do not silence all alerts labeled `service=checkout` just because one checkout component is under maintenance. User-facing SLO alerts serve as the critical guardrail for catching unintended impact.

If an SLO has a published maintenance exception in its service agreement, excluding that window from SLO reporting must be defined separately in SLO policy. Silencing notifications does not automatically alter SLI, SLO, or error budget calculations.

## 5. Maintain Independent Out-of-Scope Checks

During maintenance, retain at least the following check layers where appropriate for your service architecture:

1. **External user checks:** Synthetic checks from independent regions or networks verifying public endpoints stay functional.
2. **Service-level SLIs:** Request success rate, latency, completed transactions, or key business signals.
3. **Capacity and redundancy:** Healthy replica/node count, failover capability, CPU/memory headroom, and remaining workers.
4. **Dependencies:** Databases, queues, caches, DNS, ingress, or external services outside the maintenance plan.
5. **Data integrity:** Transaction counts, checksums, reconciliation, processing order, and data state whenever operations risk integrity.
6. **Telemetry pipeline:** Scrape success, exporters, rule evaluation, Alertmanager, and notification delivery paths.

These checks should have separate owners and routes. If one check layer is intentionally silenced, another independent signal must verify the same objective. Never rely solely on metrics emitted by the node being shut down or restarted to conclude the system is healthy.

## 6. Use Inhibition for Cause-and-Symptom Relationships

Inhibition fits when an active higher-level alert explains a group of lower-level alerts. For example, if the entire `prod-a` cluster loses network connectivity, individual `NodeUnreachable` alerts need not notify separately while `ClusterNetworkDown` is already paging.

Conceptual configuration example:

```yaml
inhibit_rules:
- source_matchers:
  - alertname="ClusterNetworkDown"
  target_matchers:
  - alertname="NodeUnreachable"
  equal: [environment, cluster]
```

This rule inhibits node alerts only when source `ClusterNetworkDown` is firing and both `environment` and `cluster` labels match identically. Adjust matchers and labels to match your real config; without required equality labels or matching source/target scope, inhibition may fail to behave as expected.

Inhibition is not a way to create maintenance windows. If a cluster is under maintenance without a matching source alert firing, inhibition rules may not suppress expected alerts. Conversely, fabricating a synthetic source alert solely to inhibit alerts during maintenance risks masking real out-of-scope errors. For planned maintenance, silences with exact matchers and time bounds are much easier to control.

Even when a target alert is inhibited, it continues to be evaluated and can remain visible. When the source resolves, still-firing target alerts may resume notifying according to alert state and notification policy. Test this behavior before enabling inhibition in production.

## 7. Managing Silence Duration and Accountability

Every maintenance silence must specify:

- **Start time and end time:** Explicit timezone matching the approved change window.
- **Created by:** Person creating the silence.
- **Approved by/owner:** Person accountable for the maintenance plan.
- **Comment:** Change/ticket ID and rationale for silencing.
- **Matchers:** Exact scope of alerts permitted to have notifications blocked.
- **Review point:** Checkpoint to verify whether the silence is still needed.

Prefer silences that expire automatically. Never create open-ended silences for short maintenance. If work extends, the owner must re-evaluate impact and deliberately extend it; never auto-extend every silence.

Example comment content:

```text
Change: CHG-4821
Purpose: Upgrade node-17 and node-18 in prod-a
Owner: Platform On-call
Approved window: 2026-12-01 22:00-23:00 UTC
Scope: NodeExporterDown and NodeRestarting on the two named nodes only
Review: Verify cluster capacity and checkout SLI every 10 minutes
```

When creating a silence, inspect the preview or matching alert list before confirming. If the platform lacks preview, query active alerts with the exact matchers to estimate scope. Afterward, record the silence ID in the change record so it can be located, inspected, and expired early.

## 8. Operations Workflow Before, During, and After Maintenance

### Before Maintenance

1. Confirm change approval, node/service/region scope, and time window.
2. List alerts expected from the work and alerts that must still page.
3. Verify independent checks: synthetics, SLOs, capacity, dependencies, and telemetry.
4. Create the silence using narrow matchers, owner, comment, and time limit.
5. Inspect silenced alerts to ensure no out-of-scope components are included.
6. Record pre-change baseline: healthy replica count, request success rate, latency, backlog, and dependency health.

### During Maintenance

1. Keep dashboards and alert evaluation running.
2. Monitor out-of-scope checks and non-negotiable thresholds.
3. Periodically inspect remaining capacity, error rate, latency, and backlog.
4. If an out-of-scope fault appears, handle it at normal severity; do not assume it is maintenance noise.
5. If scope changes, pause and re-evaluate the silence before widening matchers.
6. If work finishes early, expire the silence early instead of waiting for natural expiration.

### After Maintenance

1. Verify nodes/services are running and telemetry has returned.
2. Check SLIs/SLOs, synthetic checks, capacity, and data integrity.
3. Expire any active silence if no longer needed.
4. Inspect firing alerts suppressed during maintenance; evaluate whether any fault requires an incident or follow-up.
5. Confirm normal routes and notifications are working again.
6. Record outcomes, actual timings, and any deviations from plan.

## 9. Example: Silence Only Maintained Nodes, Keep Service Faults Paging

Suppose the Platform team maintains `node-17` and `node-18` in `prod-a` from 22:00 to 23:00 UTC. Checkout must continue serving traffic on remaining nodes.

| Signal | Handling during maintenance window | Rationale |
|---|---|---|
| `NodeRestarting` on `node-17`/`node-18` | Time-bounded silence | Expected per plan |
| `NodeExporterDown` on `node-17`/`node-18` | Time-bounded silence if expected consequence | Avoid paging on known state |
| `NodeExporterDown` on `node-21` | Continue alerting normally | Out-of-scope node; could be a new fault |
| Checkout 5xx rate exceeds threshold | Continue paging | Direct user symptom |
| High checkout burn rate | Continue paging | Error budget still reflects service quality |
| Synthetic checkout fails from two regions | Continue paging | Independent check detecting real impact |
| Queue backlog spikes unusually | Continue alerting per threshold | May indicate insufficient remaining capacity |
| All scrape targets disappear | Page telemetry/platform team | Risk of unintended observability loss |

If checkout 5xx errors spike at 22:20, the on-call engineer must investigate it as a real incident. Never assume the fault stems from maintenance without evidence linking it to the two changing nodes.

## 10. Handling Maintenance Scope Changes or Overruns

Actual scope can diverge from plan: another node gets added, failover fails, or the window runs long. In such cases:

- Do not immediately widen the silence just to quell new pages.
- Verify whether the new alert truly stems from the maintained components and actions.
- Assess user impact and remaining capacity.
- Update the change record, owner, and new end time.
- Create or adjust silences with narrow matchers only after approval.
- Keep service-level, cross-region, and independent-dependency alerts active.

If an out-of-scope fault occurs during maintenance, you may need to halt the change to restore redundancy or mitigate risk. Silences must never be used to justify pushing ahead with a change once a service has breached safety thresholds.

## 11. Testing Silence and Inhibition Policies

Before applying, test at least the following scenarios:

| Scenario | Expected outcome |
|---|---|
| Alert for an in-scope maintained node fires | Notification is silenced within the exact window; alert remains visible and evaluated |
| Same alert type fires on an out-of-scope node | Notification is still delivered normally |
| Service-level SLI breaches threshold during maintenance | Page is still delivered to on-call |
| Synthetic check from an independent region fails | Alert is still routed per severity |
| Silence expires | Notifications for still-firing alerts are permitted per current policy |
| Work completes early and silence is expired | Both out-of-scope and target alerts resume notifying normally |
| Overly broad matchers | Testing catches unintended alerts matched prior to rollout |
| Inhibition source alert resolves | Still-firing target alerts are re-evaluated per notification policy |
| Entire telemetry system fails | Independent scrape/monitoring alerts still detect the outage |

Operational checklist:

- [ ] Change has an explicit owner, approval, scope, and time window.
- [ ] Silence matches only the exact `alertname` and targets under maintenance.
- [ ] Silence has a comment, creator, and automatic expiration.
- [ ] Verified actual list of alerts matching the matchers.
- [ ] Rule evaluation and telemetry remain active.
- [ ] Service-level SLIs/SLOs and synthetic checks are not unintentionally silenced.
- [ ] Out-of-scope regions, nodes, tenants, and dependencies continue to be monitored.
- [ ] Someone is assigned to watch dashboards and run periodic checks during the window.
- [ ] Process exists to expire the silence early and re-verify post-maintenance.
- [ ] Concurrent out-of-scope fault scenarios have been rehearsed.

## 12. Measuring Monitoring Quality During Maintenance

After each maintenance window, review:

- **Silence scope accuracy:** Ratio of silenced alerts that matched the approved scope.
- **Out-of-scope detection:** Count of out-of-scope incidents detected and time to detect.
- **Missed alerts:** Critical alerts blocked erroneously or noticed only after silence expiration.
- **Silence duration:** Actual silence duration versus the approved maintenance window.
- **Unexpected impact:** Number of SLI, synthetic check, or capacity threshold breaches during the window.
- **Post-maintenance recovery:** Time until telemetry and service signals return to normal.

If an out-of-scope alert was accidentally silenced, review matchers and label design. If a user-facing fault went undetected, identify which check layer was disabled or lacked independence. If silences frequently outlast the plan, improve early-expiration procedures and prompt owners to re-assess.

The goal of silences and inhibition is to cut unnecessary notifications while preserving observability. When scope is constrained, durations are managed, and independent checks keep running, operations teams can execute controlled maintenance while still catching unexpected incidents promptly.
