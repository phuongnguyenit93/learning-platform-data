# Monitoring Agent Disconnections and Hosts Stopping Data Reporting

A system can keep serving requests while the Agent fails to send telemetry. The reverse happens too: the Agent still sends heartbeats while the application returns errors. Therefore, an alert for a host stopping reporting must accurately describe what is observed, have clear host scope, and include an independent health verification path.

This lesson guides you through designing alerts for Agent data continuity in Datadog, distinguishing Host monitors from metric missing-data checks, and running a test covering both signal loss and recovery. Durations used in examples are lab configs for learning and must be tuned to real collection intervals, latency, and operational requirements.

## 1. Distinguish four types of health

| Layer | Question | Example evidence |
| --- | --- | --- |
| Agent process | Is the collector process still running on the machine? | Service manager, container state, Agent status |
| Telemetry submission path | Does data reach Datadog at the right destination and on time? | Heartbeat, fresh metrics, submission errors |
| Host | Are the OS and machine resources functioning? | Cloud control plane, console, OS diagnostics |
| Application | Can users perform operations? | HTTP tests, request metrics, errors, and traces |

An alert that the Agent stopped reporting directly states that observation continuity is lost. Causes can include a stopped Agent, powered-off host, outbound network failure, DNS/proxy/TLS issues, invalid credentials, sending to the wrong site, or identity changes.

Do not write "server is dead" if your only evidence is a missing heartbeat. More accurate phrasing is "Agent heartbeat not received for host within configured window; verify host and collection pipeline".

Nor should you conclude "the application is healthy" just because `datadog.agent.up` is still OK. An integration can fail, a log source can stop being read, or the application can have business errors while the Agent runs normally.

## 2. Related signals do not carry the same meaning

Datadog describes the `datadog.agent.up` service check as the Agent heartbeat reporting OK when connected to Datadog. The `datadog.agent.running` metric reports 1 while the Agent is running and reporting; `datadog.agent.started` helps identify startups. [Getting Started with the Agent documentation](https://docs.datadoghq.com/getting_started/agent/).

| Signal | Use in investigations | Limitation |
| --- | --- | --- |
| `datadog.agent.up` | Basis for Host monitors tracking reporting | Not an application HTTP health check |
| `datadog.agent.running` | View reporting metric by host/time | When Agent dies, points typically stop rather than emitting 0 |
| `datadog.agent.started` | Correlate restarts with data-loss timestamps | Does not prove why the restart happened |
| System metrics | Check whether system checks are still sending | One missing metric may be a check/scope error |
| Cloud metrics/state | Cross-check via another source | Has its own cadence/latency; does not replace Agent heartbeat |
| Logs/traces | Check corresponding pipeline/signal | May have different sampling, buffering, or scope |

Do not expect a stopped Agent to reliably send a final CRITICAL status. Monitoring design must detect the absence of a signal that was expected to arrive.

That is the difference between "measured value is 0" and "no measurement exists". Those two states must stay distinct in how you read graphs, queries, and alert policies.

## 3. Choose a Host monitor for Agent reporting

A Host monitor is designed to check whether hosts continue sending `datadog.agent.up`. In the current UI, you can create one under Monitors → New Monitor → Host, select hosts/tags, and use Check Alert for hosts stopping reporting or Cluster Alert for the percentage of hosts stopping reporting. [Host Monitor documentation](https://docs.datadoghq.com/monitors/types/host/).

A simple lab design:

```text
Target: one test host that has already sent valid heartbeats
Type: Host monitor, Check Alert
Scope: verified lab host and lab tag if appropriate
Heartbeat timeout: 3 minutes, test value only
Name: [LAB] Agent stopped reporting on test host
Notification: test channel approved by the team
```

Keep scope narrow at first so every state transition is explainable. Only after testing succeeds should you expand via tags to a group of hosts sharing the same uptime policy and owners.

Check the monitor preview before saving. A filter returning no matching hosts can create the illusion a monitor is configured when in reality it watches nothing.

Do not copy query/service-check options from another monitor type and assume they behave identically in a Host monitor. Check the fields supported by the selected type's UI/API and verify behavior via a controlled signal loss.

## 4. Scope must match your expected host inventory

Alert coverage starts with a question outside telemetry: which hosts must continuously exist and send data?

Example organization tag convention:

| Group | Illustrative tags | Intent |
| --- | --- | --- |
| Always-on production machines | `env:prod`, `telemetry_policy:continuous` | Missing reporting requires investigation |
| Test machines shut down after hours | `env:lab`, `telemetry_policy:scheduled` | Scheduled; do not page all night by default |
| Short-lived autoscaling workers | `workload_class:ephemeral` | Monitor capacity/replicas rather than permanent identities |
| Decommissioned machines | Infrastructure management state updated | Removed from expected inventory per process |

These tag names are team-managed examples, not default tags supplied automatically by Datadog.

In Host monitors, include uses AND logic across conditions; exclude uses OR. Verify against real hosts, especially when adding multiple tags or exceptions. [Host Monitor scope documentation](https://docs.datadoghq.com/monitors/types/host/#pick-hosts-by-name-or-tag).

Common errors:

```text
Host needing alerting lacks the tag so it falls outside the monitor
Wrong environment tag causes monitor to watch the wrong environment
Overly broad exclusion drops critical hosts
A lifecycle tag changes and monitor stops matching the old object
Hostname changes after deployment, breaking link to initial expectations
```

Use an expected inventory managed by IaC/cloud/CMDB or deployment workflows for reconciliation. Do not treat "currently reporting hosts" as proof no machines are missing, because a machine that never reported will never appear in that set.

## 5. A host that never reported is a different gap

A monitor over dynamic data needs known groups/series to evaluate. Datadog notes that a monitor must have previously had evaluable data before alerting on missing data; scoping a service that has never reported does not guarantee detecting it. [Configure Monitors documentation](https://docs.datadoghq.com/monitors/configuration/#no-data).

For example, the team plans to deploy three machines A, B, and C. A and B reported heartbeats; C had a broken Agent install from the start and never sent a point. A successful test stopping Agent A only proves alerting works for already-recognized group A. It does not prove an alert will fire for "C missing" if C was never seen.

Therefore, enforce two requirements:

| Requirement | How to verify |
| --- | --- |
| Onboarded hosts cannot vanish silently | Test reporting loss on hosts that already sent heartbeats |
| New hosts must onboard successfully | Reconcile expected inventory/deployment against received data |

A rollout criterion could be "each machine must have identity and fresh data within a defined window after provisioning". When unmet, provisioning/pipelines fail onboarding rather than waiting on a monitor that may lack a group to evaluate.

Do not treat a blank monitor page as green for the entire fleet. Distinguish "no groups found" from "groups evaluated as OK".

## 6. Pick signal-loss timeouts per operational requirements

Short thresholds detect faster yet are more sensitive to latency/jitter. Long thresholds reduce noise yet extend the blind spot when visibility is lost.

To pick durations, note:

```text
Actual heartbeat/metric cadence
Normal latency on the ingest path
Brief normal interruptions during restarts/updates
Maximum detection time acceptable to the team
Evaluation frequency and delays applied to the monitor
Time to deliver notifications to the on-call engineer
```

For example, a lab sets a 3-minute missing-heartbeat threshold. Stopping the Agent at 10:00 does not guarantee a notification arrives at exactly 10:03:00. The final OK point may land before/after stopping due to collection cadence and delivery; the monitor evaluates on schedule; notifications also have their own processing path.

A good way to measure:

```text
t_last_ok: timestamp of the last valid heartbeat used
t_stop: timestamp of stopping the Agent
t_state: timestamp when monitor transitioned state
t_notify: timestamp when test channel received notification
```

Compare `t_state - t_last_ok` with configuration and `t_notify - t_stop` with end-to-end detection needs. Record timezones so you do not compare two timestamps in different zones.

Do not shrink thresholds down to a single report interval just to make a test run faster. A threshold is only meaningful once you understand natural data freshness and gaps.

## 7. Per-host and fleet-percentage solve two needs

Check Alert fits when each individual host matters. Cluster Alert helps detect multiple hosts losing reporting by percentage within a chosen group.

Mathematical examples to see percentage meaning:

| Comparison set | Hosts missing reporting | Percentage |
| --- | --- | --- |
| 20 hosts | 1 | 5% |
| 20 hosts | 3 | 15% |
| A 3-host group | 1 | ~33.3% |

Losing one host looks small fleet-wide yet huge for a three-machine group. Grouping by cluster, zone, or role can therefore help if metadata is trustworthy and the group actually shares the same policy.

Do not pick a percentage without understanding the denominator the monitor uses: which hosts are included, excluded, grouped, and whether lifecycles change. A dynamic group's denominator does not automatically equal your system's desired replica count.

A practical design can combine alerts for critical individual hosts with fleet alerts to catch shared outages. Proper routing/correlation is needed so one shared proxy failure does not trigger hundreds of identical independent pages.

If many hosts lose signal simultaneously, prioritize checking shared causes such as egress, DNS, proxy, Agent rollout, or credential configuration before restarting machines one by one.

## 8. Metric monitors with missing data serve a specific question

Host monitors are the direct choice for Agent heartbeats; metric monitors are useful when tracking continuity of a specific metric or another collector lacking an equivalent heartbeat.

An observation query, not a complete alert configuration:

```text
avg:datadog.agent.running{env:lab} by {host}
```

When the Agent stops, the series may have no new points. A condition "value below 1" does not replace a missing-data policy. Queries must address both when values exist and when no results arrive.

For metric monitors, choose missing-data behavior explicitly—such as displaying NO DATA and notifying if the goal is spotting gaps. Holding the last state or auto-resolving has a different meaning. Use options supported by your monitor type and current UI. [Metric Monitor documentation](https://docs.datadoghq.com/monitors/types/metric/).

Separate two questions:

```text
Does the metric value cross a threshold?
Is a metric that should be continuous still being sent?
```

For example, a CPU monitor detecting high CPU does not protect you when all CPU metrics stop arriving. Conversely, a traffic metric of 0 can be valid on a service receiving no requests; using it as a heartbeat easily causes false alarms.

If the goal is detecting loss of a specific integration, choose signals/checks belonging to that integration rather than relying solely on the Core Agent heartbeat to claim all checks are healthy.

## 9. Avoid hiding missing data with query formulas

A formula that makes a graph look pretty can make an alert hard to understand. For instance, filling all gaps with 0 turns "data missing" into "zero value calculated".

| Operation | What to evaluate |
| --- | --- |
| `default_zero()` | Does the missing-data policy still reflect absence of data? |
| Carry last value / interpolation | Is a stale value creating the illusion of active reporting? |
| Merging all hosts into one series | Are live hosts masking a lost host? |
| Multi-metric formula | Does one missing component prevent evaluating the result? |
| Large rollup | Does the bucket match the evaluation window and required freshness? |

If ten Agents send 1 and a query averages across existing points, one disappearing Agent does not necessarily pull the average down to 0.9. Hosts without points may simply drop out of the calculation contrary to what you expect.

Datadog provides guides for diagnosing missing data across evaluation windows, delays, full-window requirements, tags, and rollups. Inspect the source query over the same time window before adjusting thresholds. [Troubleshooting No Data in Monitors documentation](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/).

For heartbeat goals, favor simple expressions, clear grouping/identity, and tested missing-data policies. Avoid stacking transformations just to make charts look continuous.

## 10. Delays and lifecycles can alter expected outcomes

Check the options active on the monitor:

| Option | Question to answer |
| --- | --- |
| Evaluation window | Over which window is data evaluated? |
| Evaluation delay | Does the monitor look further back to wait for data arrival? |
| New group delay | Is a new group given startup wait time before evaluation? |
| Full-window requirement | Does a window missing points skip evaluation? |
| Auto-resolve | Can status resolve without new data arriving? |
| Group retention | How long is a stopped-reporting group kept in status? |

Not every option exists on every monitor type. Read the configuration of the monitor under inspection rather than copying settings wholesale from another example.

Cloud data typically has different latency from the Agent; Datadog guides recommend configuring delays and full-window settings suited to sparse/backfilled data. Do not copy long cloud-metric delays onto Agent heartbeats without checking detection latency impact. [Adjusting No Data Alerts guide](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/).

A group disappearing from the status page after its retention window is not proof the host recovered. Likewise, auto-resolve is a configured behavior; recovery must be confirmed via fresh signals if your goal is restoring visibility.

Per documentation, monitor groups can remain displayed after stopping reporting, and retention behavior depends on type/configuration. [Monitor groups and settings changes guide](https://docs.datadoghq.com/monitors/guide/why-did-my-monitor-settings-change-not-take-effect/).

## 11. Notifications must point to a verification action

A useful alert states host/group, scope, time signal was lost, and first steps. Never send a bare "No data" without a target or an unverified root-cause assertion.

Template text to adapt in the UI:

```text
Monitor goal: Agent heartbeat continuity.
Target: host/group for this state transition.
Scope: configured environment and host group.

When heartbeat is lost:
- Check whether the host should still exist or is under maintenance/decommission.
- Check the Agent process/container and submission path to Datadog.
- Cross-check cloud state or run an independent application check.

When reporting resumes:
- Confirm fresh heartbeat and metrics under the right identity.
- Document the visibility gap and root cause if known.

Runbook: internal documentation link managed by the team.
Owner: team responsible for this environment.
```

Use host/group variables supported by the editor and preview with real data before saving. If using conditional blocks, handle all possible alert/no-data/recovery states properly; do not put all recipients inside a branch that fails to match the state being sent. [Notification variables documentation](https://docs.datadoghq.com/monitors/notify/variables/).

Distinguish monitor state transitions from notifications sent. Wrong routing, downtimes, conditional blocks, or broken integration channels can prevent on-call engineers from receiving messages even when the monitor transitions.

In the lab, pick an approved test channel, note the responsible owner, and state expectations for both alert and recovery. The "test notification" button tests part of the delivery path; it does not replace a real heartbeat-loss test.

## 12. Lab: stop only the Agent, keep the application running

Use a reporting lab host already visible to the monitor. Do not test on production hosts or shared collectors without an appropriate test plan.

Preparation:

```text
One Agent with verified identity and fresh data
Host monitor scoped accurately to the lab host
Missing heartbeat duration recorded
Test notification channel not unintentionally muted by downtime
Predetermined way to restart the Agent
An independent app/check if demonstrating difference from downtime
```

First record Agent version, hostname, and latest data timestamp. For a Docker Agent named `dd-agent` in the lab:

```bash
docker context show
docker ps --filter name=dd-agent
docker exec dd-agent agent status
```

The status command provides Agent and check state; use the command matching your real installation method. [Agent Commands documentation](https://docs.datadoghq.com/agent/configuration/agent-commands/).

After verifying the exact container, stop only the Agent:

```bash
docker stop dd-agent
```

Do not stop the Docker daemon or the whole Compose application if the goal is testing Agent reporting loss. A supervisor/orchestrator may recreate the Agent; if it recovers before the threshold, no alert firing may be the accurate outcome for that test.

Record operation time, final heartbeat, monitor transition, and notification. Run the independent application check during the same window if prepared. A valuable learning outcome is seeing the application continue responding while the monitor reports lost Agent telemetry.

## 13. Recover and prove data truly returned

For the stopped lab container above:

```bash
docker start dd-agent
docker exec dd-agent agent status
```

Wait for necessary collection/submission and evaluation cycles, then verify:

| Milestone | Required evidence |
| --- | --- |
| Agent running again | Process/container and matching status |
| Correct identity | Hostname/aliases did not accidentally switch to another host |
| Heartbeat returned | New check/point after start timestamp |
| Data recovered | A fresh host metric with exact timestamp and scope |
| Monitor recovered | Transition matching configured policy |
| Recovery notification | Received in test channel if configured |

A green cell caused by auto-resolve is not enough. Old metrics on a graph are not enough either. You need fresh points after recovery under the right identity.

Illustrative timeline template for practicing recording, not a fixed SLA:

```text
10:00:00  Stopped lab Agent
10:00:xx  Identified final OK heartbeat from data
10:03:xx  Monitor transitioned per chosen threshold
10:04:00  Restarted Agent
10:04:xx  Heartbeat and fresh metrics arrived
10:05:xx  Monitor/recovery notification confirmed
```

After testing, confirm no lab container remains stopped, test monitors do not route to production by mistake, and temporary edits are cleaned up. If the test behaves unexpectedly, keep the timeline and investigate config rather than repeatedly stopping and starting.

## 14. Investigating when the Agent runs yet data is missing

Use an evidence-based decision tree:

```text
Should the host still exist?
  If no: reconcile lifecycle workflow.
  If yes: is the host reachable via an appropriate management channel?
    Is the Agent process/container still running?
      No: inspect startup errors, restarts, OOM, service manager.
      Yes: read Agent status/logs and submission status.
        All signals missing: check submission path/site/key/identity.
        Only one integration missing: check that specific check and endpoint.
        Only logs/traces missing: check the corresponding pipeline.
```

Cause categories to inspect:

| Category | Example evidence |
| --- | --- |
| Host lifecycle | Cloud instance terminated, autoscaling event, maintenance |
| Agent lifecycle | Container Exited, rising restarts, startup errors |
| Resource pressure | OOM or full disk preventing normal Agent operation |
| Egress | DNS failure, timeouts, proxy errors, TLS trust issues |
| Authentication/config | Revoked key, wrong site/org, new config not applied |
| Identity/tags | Hostname or scope changed, data landing in another group |
| Specific check | Check erroring while Core Agent still reports |
| Backend/view | Wrong timeframe, filters, delayed ingestion, or status lag |

Datadog guides checking internet/proxy, API key, site, Agent count, and status/logs when troubleshooting. Use secret-redacted output when sharing diagnostics. [Agent Troubleshooting documentation](https://docs.datadoghq.com/agent/troubleshooting/).

Do not restart the Agent before capturing needed errors if doing so destroys evidence. Restarting can provide temporary recovery without revealing why the error recurs or whether data is still routed to the wrong place.

## 15. Cross-checking with independent sources

A second observation source avoids mislabeling every telemetry gap as downtime. The independent source needs a collection path separate from the Agent losing signal.

| Agent telemetry | App/cloud check | Inference direction |
| --- | --- | --- |
| Missing | Application still responds properly | Prioritize Agent/collection path failure; still note lost coverage |
| Missing | Application also unresponsive | May be host/network/workload; gather more evidence |
| Present | Application failing | Investigate app/dependencies; do not close incident because Agent is healthy |
| Missing on many hosts | Cloud resources still running | Check shared paths like proxy/egress/rollout |

Datadog HTTP tests can check response, status, or latency from managed/private locations. Choose locations matching user paths and measurement goals. [Synthetic HTTP Testing documentation](https://docs.datadoghq.com/synthetics/api_tests/http_tests/).

However, a probe hosted on the same host as the Agent is not independent of a host outage. A probe sitting behind the same broken proxy shares network-path risk. Document dependencies explicitly instead of merely counting monitoring tools.

ICMP/SSH/cloud state also have limits: host reachability does not prove business requests succeed; cloud state "running" does not prove the Agent is sending data. Use each signal to narrow hypotheses rather than treating it as a substitute for all health layers.

## 16. Maintenance, autoscaling, and decommissioning

Ephemeral hosts need clear lifecycle policies. You should neither page endlessly for every hostname replaced cleanly by an autoscaler nor exclude an entire dynamic group so capacity vanishes unnoticed.

Distinguish:

| Situation | Design to review |
| --- | --- |
| Agent upgrade with brief interruption | Appropriate thresholds and rollout windows |
| Scheduled maintenance | Downtime targeting exact monitor/group with an end time |
| Normal autoscaling | Track desired/available capacity alongside workload health |
| Unintended host deletion | Reconcile inventory/lifecycle and desired capacity |
| Approved decommission | Update expected inventory, keep audit trail |

Datadog Downtimes mute alerts/notifications within scope; monitors can still transition state. Select exact monitor targets and group scope, preview impact, and set time bounds. [Downtimes documentation](https://docs.datadoghq.com/monitors/downtimes/).

Monitor tags (for selecting monitors) and host/group tags (for scoping objects) are two different scopes. Do not slap a tag onto a host expecting it to select every relevant monitor in a mute schedule.

After maintenance, verify fresh reporting and that the downtime ended. "No messages during the maintenance window" is expected notification behavior, not proof monitoring is healthy.

## 17. Criteria for evaluating a useful alert

An Agent reporting-loss monitor is useful when it can answer:

```text
Which objects must keep sending data?
Have those objects ever sent valid data?
Which signal proves reporting?
What absence duration is acceptable?
Could a group drop out while the query still looks normal?
Who gets notified and what is their first action?
Is recovery proven by fresh data or only by configuration?
Where are new/un-onboarded hosts and decommissioned hosts handled?
```

The test matrix should include:

| Case | Meaningful expected outcome |
| --- | --- |
| Agent running normally | Fresh data, monitor evaluates right scope |
| Stop only lab Agent | Detects reporting loss per policy |
| Restart Agent | Fresh data under right identity and recovery confirmed |
| Wrong scope or missing tag | Coverage gap spotted before rollout |
| Host never reported | Onboarding process catches omission rather than relying on nonexistent group |
| Maintenance with downtime | State remains observable, notifications muted within scope |
| Many hosts lost together | Way to investigate shared causes and coordinate notifications |

You do not need to block egress with a firewall to complete the initial exercise. Stopping the Agent in the lab suffices to test one heartbeat-loss path; network failure modes can be tested separately in an environment with clear recovery controls.

Record actual results rather than just marking "test passed": final timestamp, transition, notification, recovery data, and untested gaps. This lets others assess the exact scope proven.

## 18. Mistakes to avoid

| Mistake | Correct understanding |
| --- | --- |
| Agent loses heartbeat means server is definitely off | Assert reporting loss only, then verify with independent sources |
| Agent reporting means all services are healthy | Check each application layer and integration |
| Waiting for `datadog.agent.running` to drop to 0 | Separate missing points from measured values |
| CPU monitor automatically alerts when Agent dies | Configure dedicated missing-data/heartbeat checks |
| Using fleet average to spot one lost host | Preserve group/identity and understand aggregation |
| Having a monitor covers hosts that never reported | Verify onboarding and expected inventory |
| Using cloud-delay thresholds for all heartbeats | Pick timing per data source and detection needs |
| Recovery means root cause is gone | Confirm fresh data and investigate cause when needed |
| Group leaving status page means host recovered | Check retention and timeline |
| Test notification replaces missing-data test | Test both evaluation and notification delivery |
| Muting entire fleet for one host under maintenance | Scope to specific monitor/group and time window |
| Bulk-restarting when many Agents drop | Investigate shared causes first |

Final practice: create a Host monitor for one reporting lab host, record scope and threshold, stop only the Agent, and record the alert timeline. Restart it, prove fresh heartbeats and metrics returned to the right host, and confirm recovery. Then explain one scenario where this alert is insufficient to conclude downtime and one way you would cross-check with independent data.