# Building dashboards and monitors for database health

A database dashboard full of charts can still miss the key questions: can the database serve the application, which instance has the problem, and what should the on-call engineer do next?

Similarly, a monitor firing on high CPU may not justify waking operations. It needs the right scope, fresh enough data, a condition tied to real risk, and an actionable next step.

This lesson belongs to the **Databases** section of the Datadog curriculum. You will design a database health dashboard and monitors combining integration metrics, Database Monitoring, infrastructure metrics, logs, and APM. The goal is detecting issues and entering investigation within the same context.

Examples use PostgreSQL for illustration. For MySQL, SQL Server, or other engines, substitute metrics, service checks, and capabilities supported in your actual environment.

## 1. Learning objectives

After this lesson, you can:

- Translate operational questions into widget groups and monitors.
- Identify the source, unit, tags, and aggregation of every chart.
- Design a dashboard flowing from application impact down to instance and query level.
- Choose metric monitors, integration check monitors, or DBM monitors based on data type.
- Configure evaluation windows, grouping, recovery, and missing-data behavior intentionally.
- Write notifications with scope, owner, and investigation steps.
- Verify queries, alerting logic, notifications, and recovery in distinct steps.

This is a design and hands-on guide for an authorized account. Example thresholds are learning values and must be calibrated from your system's baseline and goals.

## 2. Define health by ability to serve

Database health spans multiple dimensions:

| Dimension | Question to answer |
|---|---|
| Availability from observer | Can the Agent or app connect and run required work? |
| Application performance | Do requests or jobs meet expected latency? |
| Database workload | How are call volume, execution time, and activity changing? |
| Contention | Are locks, waits, or transactions blocking other work? |
| Capacity | Do connections, CPU, memory, and storage have safe headroom? |
| Replication and roles | Are replicas meeting read or recovery requirements? |
| Observability health | Is data arriving accurately and freshly enough to evaluate? |

A green status represents only the conditions actually checked.

For example, a passing connect check does not prove checkout endpoints are fast. Low CPU does not rule out lock contention. Zero error logs does not prove the log pipeline is working.

Write the scope directly on the dashboard:

> Dashboard monitoring databases serving production checkout, covering Agent connectivity, activity, and resources per instance. APM and DBM are used to investigate related workloads.

If a piece is not yet deployed, state that explicitly rather than leaving blank widgets and calling the dashboard complete.

## 3. Distinguish the roles of dashboards and monitors

| Dashboard | Monitor |
|---|---|
| Helps humans inspect context and trends over time | Automatically evaluates conditions per configuration |
| Allows switching variables and time windows | Has its own query, scope, and evaluation window |
| Uses multiple angles to form hypotheses | Requires explicit trigger and recovery criteria |
| May prioritize aggregate views or trends | Must decide how to handle missing data and new groups |
| Leads into DBM, APM, logs, or runbooks | Routes on-call responders straight into context |

A red line on a dashboard does not automatically alert. A green Query Value does not mean the monitor is OK either.

Dashboard template filters affect only widgets configured to reference them. They never alter the scope of an existing monitor.

When someone selects staging on a dashboard and clicks into a production monitor, the two screens may show completely different scopes. Titles, tags, and links must help viewers verify context immediately.

## 4. Inventory data before laying out widgets

For each data point, create a short specification:

```text
Operational question:
Source:
Metric/check or data type:
Instance and role:
Actual tags present:
Unit:
Metric type:
Aggregation:
Frequency/latency:
Conditions when data is expected to exist:
Owner:
```

Example:

| Question | Expected source | What to verify |
|---|---|---|
| Is it reachable? | Database integration service check | Origin, credentials, and check grouping |
| Are connections rising? | Database integration | Server/database scope and state tags |
| Are queries waiting? | DBM or activity metrics | Collection options and wait semantics |
| Which query drives load? | DBM Query Metrics | Signature, instance, and collection limits |
| Are resources strained? | Host Agent or cloud integration | Exact database host, not the collector host |
| Is the app affected? | APM and application metrics | Service, env, traffic, and instrumentation |
| What specific errors occur? | Database/application logs | Pipeline, timestamps, and queryability |

Datadog's graph editor lets you inspect metadata such as unit, type, interval, and metric tags. Use that metadata when picking data rather than guessing meaning from names alone. [Dashboard Querying](https://docs.datadoghq.com/dashboards/querying/).

### 4.1. Do not use collector CPU as database CPU

With managed databases, the Agent may run on a separate host connecting remotely. System metrics of the Agent host do not represent the database server's resources.

Label sources explicitly, such as:

- Database instance CPU from cloud integration.
- Collector host CPU.
- Connections from PostgreSQL integration.
- Query time from DBM.

A generic "CPU" widget lacking source and scope easily misleads responders.

### 4.2. Do not assume every tag exists on every source

DBM may use database identity, cloud metrics carry cloud resource IDs, and APM uses `service`. Never assume a custom tag is present across all three.

Before creating a shared variable, inspect one data point from each source and view its actual tags.

If mapping is needed, document the mapping. Do not add non-existent filters just to make queries look uniform.

## 5. Design dashboards along the investigation path

An effective layout can organize six sections:

```text
1. Scope and guidance
2. Application impact and alert status
3. Connections, waits, and transactions
4. Resources and capacity
5. Query workload and replication
6. Logs, changes, and investigation links
```

This sequence guides responders from "is there user impact?" toward "which scope and failure class should we check?"

Not every system needs all six sections. Add widgets only where there is a question, data, and a next action.

### 5.1. Scope and guidance section

Use a text widget to record:

- Dashboard purpose and owner.
- Engine and hosting type.
- Meaning of template variables.
- Notable latency on cloud data sources.
- Unimplemented data sections.
- Links to runbooks and relevant DBM/APM views.

Someone joining an on-call shift for the first time should immediately grasp which databases the dashboard covers.

### 5.2. Impact and alert status section

Suggestions:

| Widget | Purpose |
|---|---|
| Monitor Summary | Show which monitors or groups need attention |
| Request latency by related service | Check application impact |
| Error rate alongside request volume | Distinguish errors under load from idle periods |
| Check status | Confirm connectivity from designated observer |

Monitor Summary supports monitor view, group view, or combined view. For multi-alerts, viewing by group helps isolate affected instances instead of seeing only an aggregate monitor state. [Monitor Summary Widget](https://docs.datadoghq.com/dashboards/widgets/monitor_summary/).

Never label a summary of three incomplete monitors "All databases healthy."

### 5.3. Activity and contention section

Use timeseries for:

- Connections by state or appropriate group.
- Active waiting queries.
- Transaction age where collected.
- Application pool pending if collected.
- Supported blocking indicators.

Place charts on a shared time axis to read sequence of events. Connections rising after lock waits tells a different story from app replicas scaling up first and exhausting slots.

### 5.4. Resources section

Pick data matching hosting model:

| Type | What to show |
|---|---|
| CPU | Utilization alongside workload or throughput |
| Memory | Available/freeable, swap, or pressure signals per source |
| Storage | Free capacity and rate of change |
| I/O | Relevant latency, IOPS, throughput, or queue |
| Limits | Configuration or capacity ceiling of the exact resource |

Never plot just a percentage alone. Having 10% free on two volumes of different sizes and growth rates creates vastly different risks.

### 5.5. Query workload and replication section

DBM links into query metrics, samples, and execution context when configured. Query tables are not complete logs of every run; keep collection limits in mind when interpreting. [Database Monitoring Data Collected](https://docs.datadoghq.com/database_monitoring/data_collected/).

Suggestions:

- Call count trends.
- Total time across appropriate dimensions.
- Links to top queries on the exact instance.
- Replication metrics matching roles and topology.

Do not plot replication lag for every host without knowing which hosts are replicas or where the metric originates.

### 5.6. Logs and changes section

If logs exist, add a scoped link or widget alongside deployment/change context where configured.

Keep timestamps and time zones consistent. Events near a latency spike are clues, not proof of root cause.

## 6. Pick widgets by question

| Widget | Best when | Must specify |
|---|---|---|
| Timeseries | Viewing trends and time correlation | Scope, unit, rollup, and grouping |
| Query Value | Highlighting a single summary value | Last, avg, max, or other window aggregation |
| Top List/Table | Comparing prominent instances or workloads | Ranking criteria and result limit |
| Monitor Summary | Checking monitor/group states | Monitor filter and group display mode |
| Text/Note | Explaining scope, limits, and investigation steps | Owner and current validity |

Query Value can display the latest point or an aggregate over the window; it is not inherently an instantaneous measurement. Conditional colors also evaluate against the raw value, even if the UI auto-formats display units. [Query Value Widget](https://docs.datadoghq.com/dashboards/widgets/query_value/).

For instance, a widget auto-formatting to seconds does not mean color thresholds are entered in seconds if the underlying metric uses nanoseconds.

Timeseries also bucket data according to resolution. Expanding from 15 minutes to several days can alter how brief spikes appear. [Timeseries Widget](https://docs.datadoghq.com/dashboards/widgets/timeseries/).

### 6.1. Write self-contained titles

Instead of:

```text
Connections
CPU
Time
```

Use:

```text
PostgreSQL connections by state — selected instance
Database instance CPU from cloud — %
Max observed transaction age — seconds
```

If a widget overrides the global timeframe, label it explicitly. If showing the window maximum, never label it "current."

### 6.2. Start from a built-in dashboard and tailor deliberately

Datadog lets you clone dashboards to create independent copies and customize widgets. This is a practical starting point when an integration dashboard already has fitting data. [Getting Started with Dashboards](https://docs.datadoghq.com/getting_started/dashboards/).

After cloning:

1. Verify every data source.
2. Remove out-of-scope widgets.
3. Fix titles and units.
4. Add application context.
5. Build variables matching actual tags.
6. Validate everything against a known instance.

A successful clone does not prove every widget in the new dashboard pulls accurate data.

## 7. Template variables and scope consistency

A starter set of variables might include:

- `env`: environment.
- `host` or matching identity: database host/instance per source.
- `db`: logical database where data carries that dimension.
- `service`: application, applied only to supporting sources.

Example timeseries query for metrics confirmed to carry those tags:

```text
sum:postgresql.connections{$env,$host} by {state}
```

This is an illustrative query once `env` and `host` variables exist and the metric's tags are verified. Test results in your real environment before relying on it.

If the Agent reports `host` as a different identity than expected, adapt the design based on real data and fix configuration; never assume the collector machine name is always the database instance.

Template variables filter/group only widgets that reference them. Different sources also follow different query syntax; monitor summaries or logs need separate configuration per data type. [Template Variables](https://docs.datadoghq.com/dashboards/template_variables/).

### 7.1. Test variables with control resources

Pick two resources A and B that both have data.

1. Select A in the variable.
2. Confirm every intended widget narrows to A only.
3. Confirm B is not leaking in because a query omitted the variable.
4. Repeat with B.
5. Check behavior when selecting a value with no data.

Never use `*` to validate scoping. It hides widgets that forgot to reference the variable.

### 7.2. Monitor tags differ from data tags

Monitor tags manage monitors, for example:

```text
team:payments
env:production
component:database
purpose:health
```

They do not automatically inject `env:production` into the data query. The query itself must include the proper scope.

Similarly, Monitor Summary can filter by monitor tags while timeseries filter by metric tags. Check both mechanisms independently.

## 8. Pick a minimal, actionable starter monitor set

A starter set might cover:

| Goal | Monitor type | Responder |
|---|---|---|
| Agent cannot reach database | Integration check monitor | Database/integration team |
| Connections approaching budget | Metric monitor | Database and related app teams |
| Active query waits rising persistently | Metric or DBM monitor per source | Database team and workload owner |
| Low storage space | Metric monitor from exact storage source | Database/platform |
| Replication falling behind requirements | Metric monitor per topology | Database team |
| Monitoring data stopped arriving | Monitor on appropriate heartbeat signal | Observability/platform team |

Do not turn every metric into a monitor. For each monitor, ask:

> When this alert fires, who needs to do what, and how fast?

If there is no answer, that signal belongs on a dashboard or report rather than a page.

Severities and routing channels should follow organizational standards. Page urgently only when urgent human response is required.

## 9. Sample monitor 1: PostgreSQL connectivity check

The Postgres integration provides the `postgres.can_connect` service check: CRITICAL when the Agent fails to connect to the monitored instance, OK when it connects. [Postgres Service Checks](https://docs.datadoghq.com/integrations/postgres/#service-checks).

Its exact claim is:

> From the Agent's location, using the check's config and credentials, did connecting to the instance succeed?

It does not directly prove every application can connect from every network.

### Design steps

1. Go to **Monitors → New Monitor → Integration**.
2. Pick Postgres and the appropriate service check.
3. Restrict environment and instances to monitor.
4. Confirm the check's actual groups.
5. Choose consecutive failures before alerting.
6. Choose consecutive successes before recovering.
7. Configure missing-check handling and recipients per UI capabilities.
8. Preview and save within practice scope.

Integration check monitors support conditions based on consecutive statuses; check grouping must be verified, such as the dimensions reported by the Postgres check. [Integration Monitor](https://docs.datadoghq.com/monitors/types/integration/).

A learning configuration is alerting after 3 consecutive CRITICALs and recovering after 2 consecutive OKs. That is an example, not a default recommendation for all systems.

If the actual check interval differs from expectations, detection time differs too. Do not call "3 checks" "45 seconds" without verifying the check interval and data cadence.

### Interpreting failures

Hypotheses include database unavailability, wrong credentials, network/TLS failure, or altered check permissions/config.

Never title a message "Database is down" from this check alone. State the exact evidence and guide the responder to check connectivity.

## 10. Sample monitor 2: rising active query waits

Suppose you confirmed:

- `postgresql.active_waiting_queries` is collected.
- Summed series are valid distinct groups, not duplicate collections.
- The test instance carries `host:db-staging-01`.
- Data arrives consistently at an expected cadence.

Sample query:

```text
avg(last_5m):sum:postgresql.active_waiting_queries{env:staging,host:db-staging-01} by {host} > 5
```

How to read it:

- Scope restricts to staging and the named host.
- `sum` aggregates series within each host group.
- `avg(last_5m)` evaluates the 5-minute average.
- Example condition is greater than 5.

This condition does **not** mean every point in the 5 minutes exceeded 5. If the goal is "all points are high," choose an evaluator matching that intent and check data density.

Threshold 5 is a learning example. Small versus large instances and interactive versus batch loads have different baselines.

### Do not sum gauges over time like transaction counts

This metric is a gauge of waiting queries at observation time. Summing points across a window does not produce the number of unique queries that waited.

Do not write in an alert:

> Exactly 500 distinct queries were blocked.

if the monitor merely aggregates snapshots.

### Investigation steps

The notification should guide toward:

1. Exact instance and alert timeframe.
2. Wait types and active connections.
3. Blocking activity.
4. Resource-holding transactions.
5. Application pools and impact.

High waits need classification. They do not automatically prove adding CPU or connections will fix the issue.

## 11. Sample monitor 3: connection utilization and storage

### 11.1. Connections: verify the denominator first

Use an integration-provided fraction metric if it matches your question. If computing a ratio yourself, verify numerator and denominator scopes match.

Conceptual model:

```text
Connection utilization
  = connections in selected scope
    / corresponding limit in same scope
```

Pitfalls to avoid:

- Summing `max_connections` repeatedly across logical databases.
- Using one database's connections as total server connections.
- Mixing writers and replicas.
- Ignoring reserved slots or budgets for other clients.
- Comparing a 0.85 fraction against a mistakenly entered threshold of 85.

Example design using a verified fraction metric:

| Attribute | Illustrative value |
|---|---|
| Window | 10-minute average |
| Warning | Above 0.75 |
| Alert | Above 0.85 |
| Recovery for alert | At or below 0.75 if condition is `>` |
| Group | Appropriate instance dimension |
| Action | Check connection sources, pools, and workloads |

Replace illustrative numbers with real budgets. When an instance serves multiple pools and overlapping rollouts, check capacity before blindly raising limits.

### 11.2. Storage: separate urgency and trend

A storage monitor must know whether the metric tracks free space, used space, percentage, or a logical limit.

Example definitions:

- Urgent monitor: free space below the buffer operations needs to act safely.
- Trend monitor: forecast or growth rate showing expansion planning is needed.

Pick data for the exact volume or managed instance. `postgresql.database_size` is database size, not directly how much space remains on the filesystem.

Never set a "10%" threshold without inspecting absolute bytes and growth rate. Do not treat autoscaling storage as infinite either; check actual service caps and provisioning lag.

## 12. Sample monitor 4: DBM waiting or long running queries

When appropriate DBM data exists:

1. Go to **Monitors → New Monitor → Database Monitoring**.
2. Select a preset such as Waiting Queries or Long Running Queries, or select needed data.
3. Restrict engine, instance, environment, and real facets.
4. Confirm what entity is being counted or aggregated.
5. Choose window and grouping matching the responder.
6. Inspect history alongside evaluated data.
7. Write investigation steps and configure missing-data behavior.

DBM monitors can evaluate Query Samples or Explain Plans per configuration; do not treat snapshot counts as total query executions. [Database Monitoring Monitor](https://docs.datadoghq.com/monitors/types/database_monitoring/).

### 12.1. Wait metrics and DBM monitors do not always ask the same question

A gauge metric can describe waiting operations at check time. A DBM monitor can evaluate sampled events and selected facets.

Both can help catch contention without necessarily returning identical numbers. Before comparing them, check sources, collection methods, and formulas.

Keep both only when they serve clearly distinct purposes. If both fire identical notifications to the same responder with no extra insight, simplify to cut duplicate noise.

### 12.2. Query signatures need lifecycle management

If a monitor pins a specific signature, changing SQL shape after a rollout can create a new query identity.

Track those changes during releases. A vanished old signature can mean workload shifted, collection changed, or the query was replaced—not necessarily successful optimization.

For instance-wide health alerting, avoid splitting alerts by every signature if responders actually triage by instance.

## 13. Evaluation windows, grouping, and recovery

### 13.1. Space aggregation differs from time aggregation

Metric monitors aggregate across series and across time windows. Avg, min, max, or sum carry distinct meanings. [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/).

Examples:

| Condition | Meaning to understand |
|---|---|
| High 5-minute avg | Window average exceeded threshold |
| High 5-minute max | At least one high value occurred in the window |
| High 5-minute min | Evaluated values stayed consistently high |
| Sum count over window | Total activity per how count metrics are handled |

A fleet-wide average can hide one bad instance. A max can be overly sensitive to brief spikes. Choose based on risk and response.

### 13.2. Simple alert versus multi-alert

| Mode | Best when | Risk |
|---|---|---|
| Single status for whole scope | Team triages aggregate workload | One bad instance hidden by aggregation |
| Multi-alert by instance | Each instance requires separate triage | Many groups can generate many notifications |
| Group further by database/user | Ownership or issues diverge at that level | Increases group count and management overhead |

Group only by dimensions that exist and aid action. Do not add user, app, query signature, and every tag merely because the UI allows it.

### 13.3. Recovery thresholds reduce flapping

For a metric monitor alerting at `value > 0.85`, setting recovery at `value <= 0.75` creates a hysteresis band between triggering and resolving.

A recovery threshold is an extra requirement to exit alert state; it is not proof the database is healthy in every aspect. [Recovery Thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/).

For check monitors, consecutive OK counts can be used. For other monitor types, use supported options rather than assuming every monitor shares identical recovery mechanics.

After a database alert clears, still verify requests, backlogs, and lingering workloads. A metric dropping below threshold does not guarantee user errors have ended.

## 14. Missing data and delayed data

### 14.1. Zero differs from missing

| State | Meaning |
|---|---|
| Value 0 | Source explicitly reported zero |
| No data points | Insufficient evidence about actual value |
| No groups | Query found no groups to evaluate |
| Delayed data | Most recent window may be incomplete |

Do not blindly wrap every metric in `default_zero()` to make charts look neat. For capacity or CPU, turning missing data into 0 can produce false alerts or false healthy states.

Interpolation and `default_zero` functions change how gaps are rendered or evaluated; they never restore uncollected measurements. [Interpolation](https://docs.datadoghq.com/dashboards/functions/interpolation/).

### 14.2. Choose missing-data behavior by expectation

Examples:

- Metrics regularly reported from an always-on instance: missing data warrants investigation.
- Slow-query samples: having zero matching samples can be completely normal.
- Scheduled-only replica: needs scope and expectations matching its schedule.
- Planned decommissioned instance: follow lifecycle and downtime procedures.

Options like Show NO DATA, notify, keep last state, or treat as zero depend on monitor type and config. Decide the desired behavior in plain words first, then match the UI setting. [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/).

A brand-new monitor that has never seen a group does not prove its missing-data alert will catch every un-onboarded instance. Keep an inventory or target list to verify coverage.

### 14.3. Evaluation delay differs from new group delay

- **Evaluation delay:** shifts evaluation back to wait for data arrival.
- **New group delay:** defers evaluating newly appeared groups for a configured period.

For example, with a 10-minute delay and 5-minute window, at 10:30 the monitor evaluates 10:15–10:20. This arithmetic example illustrates detection latency.

For cloud metrics, check provider lag and inspect real data arrival. Do not copy Agent metric settings blindly to every crawler metric.

### 14.4. Require full window must match data sparsity

If data is sparse while requiring a full window, evaluations can be skipped. Inspect both source data and evaluated data to see what the monitor actually evaluated. [Troubleshooting No Data in Monitors](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/).

Do not crank up delays across the board to mask collection failures. First verify data exists at the source and collection is running.

## 15. Write notifications so responders can start immediately

A notification should answer:

1. What crossed the condition?
2. Which instance and environment?
3. Over what window?
4. What is the impact or risk?
5. Where to start checking?
6. Who owns it?
7. What defines recovery?

Example template for a host-grouped monitor:

```text
{{#is_alert}}
Database active waits exceeded condition on {{host.name}}.
Evaluated value: {{value}}. Threshold: {{threshold}}.

Check:
1. Confirm instance and time range.
2. Open active connections and blocking activity.
3. Cross-check pool pending, request errors, and long transactions.

Dashboard: <DASHBOARD_URL>
Runbook: <RUNBOOK_URL>
Owner: database team and related service team.
{{/is_alert}}

{{#is_recovery}}
Active waits condition recovered on {{host.name}}.
Verify request successes and that backlogs have drained.
{{/is_recovery}}

{{#is_no_data}}
Insufficient data to evaluate condition.
Check Agent/check, tags, and data freshness.
{{/is_no_data}}
```

URL placeholders must be replaced with real resources. Tag variables must be tested against actual monitor groups; never assume a host variable exists on every monitor type.

Datadog supports variables, conditional blocks, and recipient targeting for contextual notifications. [Monitor Notifications](https://docs.datadoghq.com/monitors/notify/).

Recipients must use valid routing mechanisms and handles for your organization. Mentioning a team name in prose does not route the notification to that team.

Never instruct "kill blocker" or "restart database" as an automatic step. Guide responders to verify scope and impact before intervening.

## 16. Verify dashboards and monitors across four layers

### 16.1. Verify data

For each widget/monitor:

- Does the query return real data points?
- Are tags and instances accurate?
- Are units and metric types accurate?
- Are two collectors or duplicate sources being summed?
- Are timestamps and latency as expected?

Compare at least one positive resource against a control resource. A query returning points is not enough to prove scope.

### 16.2. Verify evaluation logic

Use preview to inspect how the monitor computed values and changed state over available history.

Datadog separates Source Data and Evaluated Data; evaluated data reflects the query, threshold, and evaluation logic rather than raw source series alone. [Monitor Configuration Preview](https://docs.datadoghq.com/monitors/configuration/#preview-graphs).

Test known historical slices:

| Scenario | Expected verification outcome |
|---|---|
| Normal | No false alerts |
| Threshold breach | Right group transitions state |
| Return to recovery zone | Recovers as designed |
| Missing data | State and notification match intent |
| New group | Delay and scope apply properly |
| One bad instance among many | Not masked by aggregation |

Do not drag thresholds arbitrarily just to make a preview turn red. Keep rationale for chosen thresholds grounded in history.

### 16.3. Verify notifications

Test Notifications verify message formatting and delivery routing. They do not prove a metric crossed threshold or that the monitor detects real incidents.

When testing in an authorized environment, choose a safe test channel, verify recipients, and mark it as a test. Never send test alerts to live production on-call channels just to check formatting.

Check links, variables, ALERT, RECOVERY, and NO DATA blocks. A clean message linking to the wrong instance still fails acceptance.

### 16.4. Verify operationally

In a lab environment, use historical data or controlled conditions to validate the full path.

Never induce a production incident by filling disks, exhausting connections, or holding locks just to trigger an alert. You may use a scoped test monitor with dedicated test thresholds, recording results and cleanup steps.

Separate verification status lines:

```text
Query returns data:
Logic checked via preview:
Notification tested:
Actual condition verified:
Recovery verified:
Unverified items:
```

Never write "monitor fully tested" if only one line above was completed.

## 17. Maintenance, downtimes, and coverage

### 17.1. Downtimes do not make a database healthy

Downtimes suppress notifications for selected scopes and timeframes, without stopping monitors from evaluating state transitions. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

During maintenance:

- Pick exact monitors and groups.
- Set a clear end time.
- Preview affected scope.
- Retain visibility into status and underlying data.
- Afterward, verify collection and monitors resume cleanly.

Never mute all database monitors indefinitely because one incident is noisy.

### 17.2. Manual resolve is not proof of resolution

Manual resolve flips current status; the next evaluation cycle still uses live data. It does not fix metrics, queries, or the database. [Monitor Status Page](https://docs.datadoghq.com/monitors/status/).

When closing an incident, record evidence of actual recovery rather than merely a manually reset OK state.

### 17.3. Coverage requires an inventory

Maintain a target database inventory:

| Instance | Role | Integration | DBM | Dashboard | Core monitors | Owner |
|---|---|---|---|---|---|---|
| Writer A | Write | Verified | Verified | Yes | Yes, verified | Team A |
| Replica B | Read | Verified | As needed | Yes | Matches topology | Team A |
| Instance C | Newly onboarded | Unverified | Not deployed | No | No | Team B |

A Monitor Summary cannot know Instance C exists if it is absent from data and monitor scope. An inventory surfaces those blind spots.

When hostnames, endpoints, tags, or topology change, re-check scope. When decommissioning an instance, clean up orphaned monitors/groups rather than leaving stale alerts behind.

## 18. Scenario: green dashboard while users fail

Suppose an initial dashboard only showed CPU, memory, and one connections Query Value. All three widgets were green.

Meanwhile, checkout experienced heavy timeouts.

The team adds context:

1. Confirmed CPU belonged to the actual database.
2. Added request errors and pool pending.
3. Inspected active waits, transactions, and blocking.
4. Opened DBM on the exact writer.
5. Correlated release versions with rollout timestamps.

They discovered a transaction holding resources and blocking checkout requests. Low CPU made complete sense because work was stalled rather than running.

### Design after the investigation

| Component | Change |
|---|---|
| Dashboard | Added application impact, waits, and links to blocking |
| Monitor | Active waits condition with baseline and runbook action |
| Notification | Points to instance, pool, and transaction context |
| Coverage | Verified both writer and replicas have role-appropriate monitors |
| Verification | Reviewed incident history and recovery transitions |

The team did not create alerts for every metric they looked at. They chose signals that detect issues early with clear responders.

After fixing, they verified request success, drained pool pending counts, and cleared backlogged work. A single metric returning under threshold does not replace those checks.

## 19. Lab exercise and completion criteria

### Task

Pick a staging database or an authorized dataset.

1. Write the dashboard's scope and purpose.
2. Inventory sources, units, and tags.
3. Clone a built-in dashboard or build one matching chosen sections.
4. Add at least one drill-down path from overview to DBM/APM/logs as appropriate.
5. Test template variables against two resources.
6. Design one integration check monitor.
7. Design one metric monitor with explained scope and math.
8. If DBM is available, design one monitor on supported DBM data.
9. Document warning/alert/recovery and missing-data behavior.
10. Write a notification including owner, links, and investigation steps.
11. Verify data, preview, notification, and recovery within permitted scope.
12. Build a coverage table noting uncompleted items.

If no account or environment is available, produce the design document and mark status as "not deployed/unverified." Never claim a monitor was created when only draft queries exist in notes.

### Monitor specification template

```text
Name and purpose:
Database/engine/hosting:
Monitor type:
Source and query:
Scope:
Group:
Unit and aggregation:
Evaluation window:
Data latency/evaluation delay:
New group behavior if applicable:
Warning:
Alert:
Recovery:
Missing-data behavior:
Owner and notification destination:
Dashboard/runbook:
Data evidence:
Logic evidence:
Notification test:
Recovery test:
Limits/unverified items:
Date and reviewer:
```

### Completion criteria

The lab passes when:

- Each widget answers a specific question.
- Infrastructure and database sources are cleanly distinguished.
- Scope is consistent and dashboard variables genuinely filter widgets.
- Monitors carry independent queries unaffected by whatever a user selects on a dashboard.
- Units, grouping, and evaluation windows are explained.
- Missing data is never confused with zero or healthy status.
- Notifications link to the right context and name accountable owners.
- Preview, test sends, and live condition verification are logged as separate evidence items.
- Coverage identifies which resources still lack protection.

The result is an investigative dashboard and an actionable set of monitors: knowing what is watched, where, when to act, and what evidence confirms the system has recovered.
