# Simple Alert and Multi Alert by Group

A monitor can track many hosts, queues, regions, or services. The questions to answer are not only "what is the threshold?" but also "is each target evaluated separately or together?" and "when multiple targets have issues, does the operations team need one shared notification or separate alerts?".

Datadog uses simple alert and multi alert to control alert grouping granularity. Understanding both helps detect localized incidents while keeping notification volume manageable. Crucially, do not confuse notification grouping with changing the calculation on the data.

All metric names, target names, numbers, and thresholds in this lesson are hypothetical examples. No real notifications are sent and no monitors are created in an account from this lesson content.

## 1. Three Configuration Layers to Distinguish

Before choosing simple or multi alert, separate these three layers:

| Layer | Question answered | Example |
|---|---|---|
| Data scope | Which data enters the query? | Select only `env:prod` and `service:checkout-worker` |
| Grouping and calculation | Which target does each numeric result represent? | Compute separate results by `region,queue` |
| Alert grouping | Which unit needs its own alert and notification? | Each `region,queue`, only each `region`, or one shared alert |

A query group is a combination of values from the grouping dimensions that actually appear in the data. Example:

```text
region:ap-southeast-1, queue:payment
region:ap-southeast-1, queue:refund
region:eu-west-1, queue:payment
```

If the query groups by `region` and `queue`, the three combinations above are three distinct groups. They are not three separately configured monitors. One monitor can share thresholds, windows, and messages across all three.

Tags attached to the monitor object for management, search, or ownership do not automatically replace filters in the query. For example, attaching management tag `env:prod` to a monitor does not guarantee the query excludes staging. To restrict data, check the actual filters of the evaluated source.

Also do not confuse `group by` with time aggregation. In a metric query, "average over the last 5 minutes" refers to the time window; "per host" refers to which targets get separate results. Both decisions together determine the detection condition.

## 2. Where Simple Alert and Multi Alert Differ

Simple alert consolidates alerts into a single shared alert. Multi alert can create separate alerts for each chosen group combination. Datadog also lets you reduce the dimensions used for notifications in a multi-dimensional query. [Alert aggregation](https://docs.datadoghq.com/monitors/guide/alert_aggregation/)

| Configuration | Meaning to understand |
|---|---|
| Ungrouped query, simple alert | One aggregated result evaluated and one shared alert |
| Grouped query, simple alert | One shared alert when one or more groups satisfy the condition |
| Grouped query, multi alert across all dimensions | Separate alert for each violating group combination |
| Grouped query, notify by a subset of dimensions | Keeps query granularity while grouping alerts by chosen notification dimensions |

According to configuration documentation, ungrouped queries default to simple alert; queries with grouping dimensions switch to multi alert. Check the alert aggregation section of the monitor type you are using, as UI presentation can vary. [Configure Alert Aggregation](https://docs.datadoghq.com/monitors/configuration/#set-alert-aggregation)

"Simple" does not mean sending only one message over the monitor's entire lifetime. After recovery, a new violation can generate a new notification. Renotify settings, state transitions, warnings, or missing data can also affect which notifications are sent.

"Multi" does not mean every evaluation sends a new message for every failing group. Distinguish group state, transition timing, and notification policy. What is being designed here is the **unit with its own alert**, not a guarantee on absolute message count.

## 3. Do Not Drop `group by` to Replace Notification Grouping

Suppose a custom gauge `learning.worker.busy_pct` exists, in percentage units 0 to 100. Each host reports a value with the same meaning and cadence. In the illustrative window, three hosts have steady values:

| Host | Example value |
|---|---:|
| worker-a | 95 |
| worker-b | 35 |
| worker-c | 20 |

The illustrative threshold is greater than 80.

### 3.1. Aggregating data into an overall average

```text
avg(last_5m):avg:learning.worker.busy_pct{env:prod} > 80
```

Under the simplified conditions of the example, the three-host average is 50. Because the query does not group by `host`, it answers a question about the overall average. It does not exceed 80 even though `worker-a` is at 95.

That result may fit the goal "average busyness of the entire worker pool," but it fails the requirement "any overly busy worker must be detected."

### 3.2. Evaluating per host

```text
avg(last_5m):avg:learning.worker.busy_pct{env:prod} by {host} > 80
```

The query keeps separate results for each host. In the example, `worker-a` violates while `worker-b` and `worker-c` do not.

Then you can choose:

- Multi alert by `host` if each host needs its own alert.
- Simple alert on the grouped query, where supported by UI and monitor type, if one shared alert is needed whenever any host violates.

In the second option, there is no need to turn the calculation into a fleet-wide average just to reduce notifications. "Some host violates" and "the average across all hosts exceeds the threshold" are two different requirements.

### 3.3. Aggregating data can also fit the goal

Not every ungrouped query is risky. For example, if the goal is total failed tasks across the whole service over 5 minutes, aggregating corresponding sources can be appropriate. Check counting and avoid duplicates, though per-host alerts may be unnecessary.

A quick sanity check is to rewrite the question:

```text
A. Does any target exceed the threshold?
B. Does the quantity of the whole set exceed the threshold?
C. Do we need to know which specific target and handle it independently?
```

Question A affects keeping groups and evaluation; question B affects data aggregation; question C affects alert organization. They are related, not interchangeable.

## 4. End-to-End Example: Queue Depth by Region and Queue

Suppose the system has a metric `learning.checkout.queue_depth` whose unit is pending task count. The metric carries tags `env`, `region`, and `queue`, with one authoritative emitter per queue in each region.

Illustrative query:

```text
avg(last_5m):max:learning.checkout.queue_depth{env:prod} by {region,queue} > 500
```

The query keeps results for each `region,queue` pair. `max:` combines series belonging to the same pair at a timestamp; `avg(last_5m)` aggregates over time. If multiple emitters exist, verify whether they are duplicate copies of the same metric or distinct slices of work; `max` does not automatically resolve every type of duplicate data.

Suppose the following results were computed for the same window:

| Region | Queue | Evaluated result | Compared to 500 |
|---|---|---:|---|
| ap-southeast-1 | payment | 850 | Violating |
| ap-southeast-1 | refund | 720 | Violating |
| eu-west-1 | payment | 630 | Violating |
| eu-west-1 | refund | 140 | Not violating |

This same data table can support different alerting policies. The choice depends on who receives the work and how finely remediation must be split.

### Option A: one shared alert

The central operations team receives one alert when at least one `queue/region` pair violates. They open the monitor status or dashboard to see all affected groups.

This option fits when the same team responds and the first action is assessing overall incident scope. However, do not expect a single message to list every failing group completely. Message content should point readers to the group list or investigation view.

### Option B: separate alert per `region/queue` pair

The three violating combinations have three separate alert units. One queue can be resolved and recover while another queue remains backed up.

This option helps when each queue is an independent remediation unit. Conversely, if a shared fault spikes dozens of queues at once, many groups may transition nearly simultaneously.

### Option C: alert by `region`

Keep the query detailed by `region,queue`, but select only `region` as the notification dimension. The two violating queues in `ap-southeast-1` are grouped under one region-level alert scope; `eu-west-1` is another scope.

This fits when owning teams operate at the region level yet still need queue detail for investigation. Query dimensions not used for notification grouping appear as subgroups in the UI. [Notification grouping](https://docs.datadoghq.com/monitors/configuration/#notification-grouping)

## 5. Using `notify_by` to Express Notification Policy

When managing monitors via API or configuration tools, `notify_by` controls the alert granularity of a grouped monitor. Dimensions in `notify_by` must be a subset of the query's grouping dimensions. The special value `["*"]` configures simple alert notification behavior. [Monitor API Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/)

For the query grouped by `region,queue` above, the three snippets illustrate the **options section**, not full monitor-creation payloads:

```json
{
  "options": {
    "notify_by": ["*"]
  }
}
```

One shared alert across violating groups.

```json
{
  "options": {
    "notify_by": ["region", "queue"]
  }
}
```

Separate alert for each `region/queue` pair.

```json
{
  "options": {
    "notify_by": ["region"]
  }
}
```

Region-level alert, with `queue` as the underlying detail dimension.

Do not set `notify_by: ["host"]` if the query only groups by `region,queue`. Having a `host` tag in the data or monitor metadata does not make it a valid query grouping dimension. Similarly, merely filtering `env:prod` does not mean `env` is in the `group by` list.

The `*` here is a special value of the **notification option**. It is not a command to clear query filters, not a request to include all environments, and does not change `avg` or `max` inside the query.

When editing an existing monitor, inspect query, notification groups, and message together. If you drop `queue` from notification grouping while the message still reads "the only failing queue is ...", the wording becomes misleading even though the config is accepted.

## 6. Preserve Ratio Meaning When Changing Grouping

For a queue depth metric, each result is a task count. For an error rate, changing aggregation can also alter numerator and denominator.

Consider a separate example of two queues in the same region:

| Queue | Failed requests | Total requests | Error rate |
|---|---:|---:|---:|
| payment | 1 | 10 | 10% |
| refund | 9 | 990 | Approx. 0.91% |

The region-wide error rate is:

```text
(1 + 9) / (10 + 990) × 100 = 1%
```

The average of the two per-queue rates is roughly 5.45%. That is a different calculation because the two queues receive equal weight despite vast traffic differences.

With an illustrative threshold of 5%:

- Per queue, `payment` exceeds the threshold.
- By region-wide total request ratio, 1% does not exceed the threshold.
- Keeping per-queue evaluation while grouping notifications by region still aims to detect any violating queue in that region; it does not turn the math into a region-wide error rate.

Clarify the goal explicitly:

```text
A. Detect any queue with a high error rate.
B. Detect a high error rate across all requests combined in the region.
```

If the goal is A, keep the required groups and pick appropriate notification granularity. If the goal is B, design numerator and denominator for the whole region. Do not change `notify_by` and assume ratio semantics shifted with it.

When a monitor uses multiple queries or formulas, check that components share consistent filters, grouping, units, and windows. Dividing a `region/queue` numerator by a service-wide denominator needs explicit justification; it is not by default each queue's error rate.

## 7. Choose Grouping Dimensions by Actionable Unit

A grouping dimension is useful when its results correspond to identifiable, actionable targets. Common choices include service, region, cluster, queue, or host; the right choice depends on architecture and ownership.

| Candidate dimension | When helpful | Considerations |
|---|---|---|
| `service` | Teams own by service | Tag must exist on actual data sources |
| `region` | Need regional impact visibility | Can combine targets with differing behavior |
| `queue` | Queue is an independent processing unit | Queue names must be stable and bounded |
| `host` | Can intervene per machine | Autoscaling can make groups appear and vanish constantly |
| `pod` or `container` | Short-lived resource investigation | High churn; may not suit dedicated urgent paging |
| `request ID` or `trace ID` | Tracing one specific record | Too ephemeral and high-cardinality for ongoing alert groups |

One monitor by `host` can replace many identical monitors differing only by hostname. This keeps thresholds and messages consistent as host counts change. Still, only group targets that genuinely share goals, thresholds, and response paths. Two services with completely different limits should not necessarily share one monitor just to cut config count. [Multi-Alert Best Practices](https://docs.datadoghq.com/monitors/guide/monitor_best_practices/)

### 7.1. Estimate group count before saving

With 2 regions, 20 queues, and 10 shards, up to 400 combinations can exist if every combination occurs. Actual group count depends on emitted combinations, not just the product of each tag's value counts.

Look at all of:

- Groups currently having data at one moment.
- New groups appearing within a day.
- Groups likely to violate together during a shared dependency outage.
- Alert scopes after grouping via `notify_by`.

Keeping 400 evaluation groups while notifying by 2 regions can reduce alert units, yet does not remove the need to understand 400 data groups. If 400 groups stem from unnecessary ephemeral IDs, fix the grouping design rather than just collapsing notifications.

### 7.2. Missing tags can hide targets needing monitoring

If the query needs `region` and `queue`, verify emitters include both. For metric monitors, `N/A` groups from missing tags are not evaluated in the monitor like they appear on some dashboard charts. Seeing data on a dashboard does not guarantee the monitor evaluates all those targets. [Troubleshooting Missing Tags and No Data](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/)

For instance, a new collector emits queue depth but omits the `region` tag. Adding `region` to `group by` for more detail can unintentionally shrink the observed group set. Before concluding the system is healthier, reconcile expected targets against groups actually appearing.

A group that has never sent data also differs from one that reported and then stopped. Monitors relying on observed data do not automatically know every queue value an organization intends to exist. If you need to detect absence of a fixed set of targets, you need a corresponding catalog or expected signal to check coverage.

### 7.3. Group limits differ by monitor type

Do not assume a single numeric limit across all monitor types. Logs monitors have top-values mechanics and group limits depending on grouping setup; when adding dimensions, do not assume every combination is evaluated. [Group by in Log Monitors](https://docs.datadoghq.com/monitors/types/log/#define-the-search-query)

For instance, you need to protect a low-traffic yet critical queue. If the query selects only top groups by log volume, that queue may fall outside the observed set at some point. Preview returned groups and consider carving out an explicit scope for critical targets rather than trusting a large total result limit.

## 8. Track State Transitions at the Right Group Level

A monitor may be alerting because a subset of groups is violating. Reading just the summary "Alert" banner is not enough to know whether every host or queue has an issue.

With multi alert, track each alert group. With simple alert, state is tracked on one shared group. Evaluation outcome and monitor state are also not always identical concepts, especially with missing data or recovery options. [How Datadog Tracks Monitor State](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/)

Consider a hypothetical progression with only two queues in the same region. The table illustrates reasoning about remediation scope, not predicting exact notification counts when renotify, warning, downtime, or missing data apply:

| Time | payment | refund | What to understand |
|---|---|---|---|
| T0 | Normal | Normal | Neither group is violating |
| T1 | Violating | Normal | One group needs handling |
| T2 | Violating | Violating | Affected group count increased; simple alert stays one shared scope |
| T3 | Normal | Violating | `payment` recovering does not prove `refund` recovered |
| T4 | Normal | Normal | Verify recovery condition of the chosen alert scope |

Choosing multi alert by `region,queue` lets responders track `payment` and `refund` lifecycles independently. Choosing by `region` requires inspecting subgroups to see which queue remains affected. Choosing simple alert requires the shared message to link to the group list to avoid concluding "everything is fine" when one target recovers.

When inspecting state, keep the same window and group as the incident under investigation. The monitor status page provides views for evaluated data, source data, and state transitions to aid reconciliation. [Monitor Status Page](https://docs.datadoghq.com/monitors/status/status_page/)

A target vanishing from the group list does not prove it was fixed. It may have stopped reporting and been evicted from state after group retention elapsed. Explicitly distinguish "reporting normal data," "no data," and "no longer tracked in the current list."

## 9. New Groups, Missing-Data Groups, and Renotify

Autoscaling systems create and destroy targets frequently. When grouping by host, pod, or container, check how new groups and groups that stop reporting behave before putting the monitor into use.

### 9.1. New group delay

`new_group_delay` waits before alerting on a newly appeared group, e.g., to give an application startup time. It is a per-group option; it differs from `evaluation_delay`, which shifts the evaluated data range backward. [Monitor Delay Options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/)

For example, a new worker may spike in busyness during startup. If that behavior is normal and harmless, an appropriate delay can cut unhelpful alerts. Yet if every failure spawns a new host, an overly long delay can blunt detection of short-lived failures.

Do not keep switching group dimensions and judge monitor quality simply by "notifications stopped." Check which groups became new groups, which lost data, and which targets stopped being evaluated as before.

### 9.2. Group retention is not metric retention

Group retention governs how long a group stays in monitor state after it stops reporting data; it is not the retention of metrics, logs, or traces. Configurability depends on monitor type and missing-data choices. [Group retention time](https://docs.datadoghq.com/monitors/configuration/#group-retention-time)

If a queue disappears from the source, determine whether that is a valid change or lost telemetry. Whether the group stays visible, gets removed from state, or auto-resolves must be interpreted according to actual configuration. Do not treat UI group cleanup as proof that queued work finished.

### 9.3. Renotify is a separate decision from simple vs. multi

Renotify controls reminders when an alert remains unresolved. Thus, reducing notification groups does not automatically eliminate all repeat messages; a shared alert can still renotify as configured. [Renotify Option](https://docs.datadoghq.com/monitors/guide/monitor_api_options/)

Design around response needs: which groups need separate alerts, when reminders are warranted, and who is accountable. If nobody can act per queue, generating hundreds of queue alert units and renotifying often will not resolve incidents any faster.

## 10. Notification Content Must Match Alert Grouping

With multi alert, the notification should indicate which target is violating and the next check step. Tag/attribute variables pull context from the configured groups; use variables provided in the UI list and verify real rendered values. [Datadog Notification Variables](https://docs.datadoghq.com/monitors/notify/variables/)

### 10.1. Message per `region/queue`

Assuming both query and notification grouping keep `region,queue`, an illustrative template could be:

```text
{{#is_alert}}
Queue {{queue.name}} in {{region.name}} has backlog exceeding condition.

Check:
- Enqueue rate vs. consumer processing rate.
- Oldest job age and consumer errors.
- Related dependencies within the same window.
{{/is_alert}}

{{#is_recovery}}
Scope queue {{queue.name}} in {{region.name}} transitioned to recovery
in this monitor. Re-check data window and remaining queued work.
{{/is_recovery}}
```

This template contains no recipient addresses or fake links. In a real config, add the team's runbook and dashboard once available. Message conditionals do not replace configuring thresholds, missing data, or notification routing.

### 10.2. Message when notifying only by `region`

If keeping only `region` as the alert group, phrase accordingly:

```text
One or more queues in {{region.name}} are violating the backlog condition.
Open monitor status to view affected queue subgroups.
Assess overall region scope before handling individual queues.
```

Do not write "the single failing queue is" in a grouped notification. Nor promise to always display one specific queue when the current context represents multiple queues. To list all affected groups, check the status page rather than inferring from one rendered message value.

For a scope-wide simple alert, the message could say "One or more queue/region groups are violating; see the group list and evaluation window." Recipients must know it is an aggregated alert, not a claim that every target is failing.

### 10.3. Test recovery and missing-data notifications too

A polished Alert-state message is not enough. If a monitor recovers when matching data is absent, payload data accompanying the notification can differ from alert time. Test group variables and phrasing on recovery too; Datadog documentation notes recovery messages triggered by missing data do not carry the same event payload as when records exist. [Group Variables and Recovery](https://docs.datadoghq.com/monitors/notify/variables/#attribute-and-tag-variables)

Do not use a "recovered" message to claim root cause is verified. It only reflects state per monitor logic and chosen settings. Operators still need to verify real impact and supporting data.

## 11. Choosing Grouping Level by Question and Responder

You can decide via three sequential questions:

1. **How finely must results stay separated to avoid hiding impact?** This decides query grouping.
2. **Which targets need independent remediation?** This guides alert grouping.
3. **What details do recipients need to start acting?** This decides message content and investigation links.

| Situation | Consideration |
|---|---|
| Multiple queues share one owning team and first action | Keep evaluation groups if needed; consolidate alerts globally or by region |
| Each queue has its own owning team and remediation lifecycle | Multi alert by queue with necessary identifying dimensions |
| Localized incidents must be caught despite small traffic | Avoid relying solely on global sums or averages |
| Groups are short-lived, high-cardinality IDs | Redesign grouping before tuning renotify |
| Targets have completely different thresholds or workflows | Consider separate monitors with clear scopes and goals |
| Need to track one region independently | Filter or group by region; keep only genuinely needed detail dimensions |

Simple alert fits when one shared scope can represent the operational work. Multi alert fits when groups sharing evaluation logic must be distinguished and handled independently. Picking the right granularity cuts noise while preserving necessary evidence.

For example, when one shared dependency backs up ten queues at once, grouping by region can fit coordinated response. Yet if one queue holds tasks with a strict dedicated deadline, it may need its own monitor or policy. Do not use one generic setup to mask critical business differences.

## 12. Practice with the Same Data and Three Notification Modes

Practice in a learning environment with existing metrics or prepared synthetic data. You do not need to break production or send alerts to real on-call channels.

### Step 1: Define the data contract

Use a gauge metric with stable tags such as `env`, `region`, and `queue`. Record explicitly:

```text
Actual metric:
Unit:
Authoritative source per target:
Mandatory tags:
Expected region/queue set:
Observed emission frequency and latency:
```

If using the lesson's illustrative metric name, you must have an emitter producing it in the lab environment; pasting a query alone will not generate data.

### Step 2: Lock query semantics

Choose scope, window, aggregation, and grouping by `region,queue`. Pick a window containing both healthy and violating groups, or prepare a simulated result table similar to Section 4.

Record how many groups actually appear. Reconcile against expected targets, including missing-tag cases. Until coverage is verified, do not cite "zero alerts" as proof the system is healthy.

### Step 3: Compare three policies

Keeping the query unchanged, describe or test in a learning monitor:

| Policy | Expected alert units for Section 4 data |
|---|---|
| Simple alert | One shared scope in violation |
| Multi alert by `region/queue` | Three violating combinations as separate alert units |
| Multi alert by `region` | Two regions as alert scopes; `queue` remains investigation detail |

These are **alert units per the illustrative data**, not the message count guaranteed in every test. When running real test notifications in an agreed environment, record initial state, transitions, renotify, and relevant mute/downtime settings.

### Step 4: Verify partial recovery

Use history or synthetic data to test when one queue returns to normal while another remains in violation. Answer:

- Which scope recovered?
- Which scope still needs attention?
- Does the message accurately express the active grouping level?
- Can readers locate affected subgroups?

One successful test message send only verifies the delivery path and template at one level. It does not prove the monitor evaluates every group accurately or recovers properly from data.

### Step 5: Test group changes

Analyze three additional cases in the learning environment:

1. A new group appears and is in startup.
2. An existing group stops sending data.
3. An emitter omits a mandatory tag.

Record how the monitor is expected to behave and what is actually observed if testable. If modeled only on paper, mark it as an unverified prediction rather than logging it as an observed Datadog measurement.

### Step 6: Save the operational decision

```text
Question to detect:
Data scope:
Query grouping:
Aggregation and window:
Alert grouping / notify_by:
Why this grouping level is needed:
Verified notification variables:
New group and missing-data handling:
Recipients and first action, if agreed:
Coverage and group-count limits:
Test results by scenario:
```

## 13. Signs That Grouping Needs Review

| Sign | What to check first |
|---|---|
| One host is very bad yet overall monitor stays normal | Is the query averaging across the whole fleet instead of per host? |
| Many nearly identical notifications arrive | Are notification dimensions finer than how teams remediate? |
| Adding `group by` makes some targets vanish | Are emitters missing tags, hitting group limits, or excluded by filters? |
| One group recovers yet the incident is not over | Are you looking at a subgroup state or the entire consolidated scope? |
| No groups appear despite dashboard data | Do filters, time ranges, and mandatory tags match; are there `N/A` groups? |
| Message omits queue name | Do variables match alert grouping and transition context? |
| Switching to simple alert still sends repeat messages | Check renotify, state transitions, and overlapping monitors |
| Reducing dimensions changes numeric values | Did you change query grouping instead of only notification grouping? |

A solid configuration keeps the evaluation unit accurate and delivers information at a level recipients can act on. Start from data semantics, retain groups necessary to detect impact, then select simple or multi alert with fitting notification grouping. When reducing noise, inspect all three config layers separately so you do not blind yourself to localized incidents.
