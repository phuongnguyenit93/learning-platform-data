# Tracking plan and performance changes after deployment

A release can keep the exact same SQL while changing parameter shapes, call counts, batch sizes, or transaction scope. A migration can add indexes, change statistics, or introduce a period of lock waits. Therefore, post-deployment tracking must connect three things: what changes actually happened, which plans the database used for the workload, and how operational outcomes shifted.

This lesson belongs to the **Databases** chapter, using Datadog Database Monitoring (DBM), APM, and deployment data to detect regressions, compare plans, and decide whether to proceed with or halt a rollout. Metric tables, change IDs, and plan labels in this lesson are synthetic examples. No deployments, migrations, or SQL statements are executed in this lesson.

## 1. Define success before releasing

"No new errors" is not enough to declare a release healthy. A query can gradually slow down without hitting timeouts yet; an index can speed up reads while noticeably slowing writes or consuming substantial storage.

Before the change, record concrete goals:

| Goal | Evidence to observe | Accompanying checks |
|---|---|---|
| Lower latency on an endpoint | End-to-end latency and related query groups | Errors, timeouts, and request counts |
| Lower database load | Query total time, call counts, and resources | Equivalent workload |
| Add an index for a query | Plan and work-volume changes | Write overhead, storage, build impact |
| Upgrade ORM/driver | Generated SQL, queries/request, and call patterns | Pooling, transactions, prepared statements |
| Shift workload | Instance/role actually serving | Replica lag, failover, and business correctness |

Define stop conditions alongside an appropriate observation window. For a daily batch job, a few minutes after deploy cannot prove stable performance. For high-volume APIs, early evidence helps, yet you still must watch load cycles and background work.

## 2. Separate distinct change types inside a single release

A release often bundles multiple operations that do not take effect at the exact same moment:

- The application begins serving on the new version.
- Migrations start/finish, or index builds start/finish and become usable.
- Connection pool, timeout, transaction, or feature-flag settings change.
- Database engine, resources, replicas, or topology are updated.
- Collector/instrumentation changes alter data coverage.

Record each meaningful timestamp. "Deploy at 10:00" might only be pipeline start; new pods might take traffic at 10:06, while a migration finishes at 10:12. Drawing a single vertical line at 10:00 makes plan relationships easy to misread.

Distinguish impact **during transition** from impact **after stabilization**. DDL locks or cold caches can create a brief spike; a suboptimal new scan path can persist afterward. The two situations demand different responses and acceptance criteria.

## 3. Prepare observability pipelines before the change

DBM needs data from the right instance with query metrics/plans configured. APM needs accurate `service`, `env`, and `version` tags if comparing versions. Deployment markers must reach the place the ops team uses for investigation.

Verify a normal query before release: locate metrics, open samples/plans if in scope, and confirm tags and identifiers. A broken collector right at deploy time turns "no regression seen" into an unfounded conclusion.

Record a baseline on completeness: which queries lack plans, which workloads sit outside scope, which sources are sampled or delayed. Never start collecting after an incident begins and expect to reconstruct every historical plan used earlier.

Track versions of the Agent, integrations, and tracers if they are also upgraded. A shift in normalization, metric definitions, or sampling can alter observed numbers without any underlying execution change.

## 4. Keep a traceable change record

Illustrative change record, suitable for your team's change-management system:

```yaml
change_id: release-orders-2026-11-29-b
service: orders-api
env: staging
old_version: 2026.11.28.2
new_version: 2026.11.29.1
application_rollout_started_at: '2026-11-29T03:00:00Z'
first_new_version_traffic_at: '2026-11-29T03:05:00Z'
migration:
  name: add_orders_lookup_index
  started_at: '2026-11-29T02:50:00Z'
  completed_at: '2026-11-29T02:58:00Z'
database_scope:
  instance: staging-orders-primary
  database: orders
expected_queries:
  - query_signature_recorded_from_dbm
```

This is a custom documentation schema, not a Datadog API payload. Substitute real identifiers in your environment and never put credentials, customer data, or sensitive SQL into change notes.

A useful record also names the owner, rollout scope, feature flags, stop conditions, and rollback path. Record absolute timestamps with time zones. Relative notes like "ten minutes ago" lose meaning when teammates revisit an investigation another day.

## 5. Understand the identifiers that must be joined

| Identifier | Represents | Do not infer automatically |
|---|---|---|
| App version | Application build serving requests | Schema/database version |
| Database instance | Physical/managed DB resource collected | That all nodes in a cluster are one |
| Query signature | Normalized SQL group | Identical parameters and row counts |
| Observed plan | Plan structure captured in context | That every run used that plan |
| Migration/change ID | One managed change | That effect time equals pipeline start |

In Query Metrics, use `query_signature` to filter for a normalized query rather than relying on query text that can be truncated. Plans collected and normalized by DBM can appear as multiple variants for the same query. [Datadog: Exploring Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/).

If new SQL alters query structure, it may receive a new signature. Pair old and new queries by shared business intent rather than watching only the old signature and concluding load fell. If a query is removed or split into multiple queries, sum the business work accurately so one disappearing row does not hide growth elsewhere.

## 6. APM version does not automatically attach to all DBM data

Unified Service Tagging and Deployment Tracking let you view application behavior by `version`. Use them to confirm which build receives traffic and each version's request and error rates. [Datadog: Deployment Tracking](https://docs.datadoghq.com/tracing/services/deployment_tracking/).

DBM reads statistics at the database; an aggregate query metric can include calls from both old and new versions. Do not assume filtering DBM by `version:new` cleanly splits the two request sets unless that tag/correlation is actually collected on the source.

Connecting DBM and APM requires a supported combination of engine, driver, and tracer, plus proper propagation settings. Verify with an actual trace linked to database data. SQL comment propagation also affects metadata and database visibility rules. [Datadog: Correlate Database Monitoring and Traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/).

Where per-version correlation is unavailable, you can still monitor DBM at the instance/query level and use timelines or controlled tests to narrow scope. Document that limitation; never blame every shift on a shared database on the new application release.

## 7. Select a representative baseline

A baseline must span enough pre-change data and one or more intervals with comparable workload. Save both measurements and context:

- Request volume, endpoint mix, queries/request, and concurrency.
- Parameter distributions or data tiers such as small/large tenants.
- Primary/replica roles, resources, and background workloads.
- Observed plans, query metrics, waits, and resource metrics.
- Cache warmth, statistics freshness, indexes, and connection pools where evidenced.

Do not pick a very quiet period as the baseline and compare it against post-deploy peak hours. Comparing same hour/day helps for periodic traffic, yet still check holidays, batch jobs, or data growth.

For percentile metrics, verify whether the source supports that aggregation and which source owns it. Do not average p95 values across windows and call that an overall p95. If only average query latency is available, label it accurately as average and use another source for tail latency when needed.

## 8. Build a timeline connecting the signals

```mermaid
flowchart LR
    A[Pre-change baseline] --> B[Migration or config change]
    B --> C[New version takes traffic]
    C --> D[Canary and transition phase]
    D --> E[Steady-state load post-rollout]
    E --> F[Verify next load cycle]
```

On the same time axis, read application latency/errors, query requests/total time, plan samples, waits, CPU/I/O, and change events. Cloud data can arrive delayed; historical backfill on a chart does not prove an on-call responder could see it live during the incident.

Note two distinct timestamps when needed: "plan first observed" and "related sample timestamp." These are observation evidence, not proof the plan was never used earlier. Sampling gaps or collector outages can obscure prior history.

Break the timeline into phases for analysis, yet never ignore the transition phase. Even a ten-minute slowdown during rollout can cause real business impact despite a healthy steady state afterward.

## 9. Watch per-call load and total load together

Before/after example for one query:

| Phase | Calls/min | Average/call | Estimated total time/min |
| --- | --- | --- | --- |
| Before | 1,000 | 40 ms | 40 seconds |
| After | 3,000 | 45 ms | 135 seconds |

Numbers are illustrative, with totals multiplied for clarity. Load growth may come mainly from call volume. An unchanged plan does not rule out a regression: a new ORM build can introduce N+1 queries or extra retries.

Another example: call counts stay stable, per-call time multiplies several-fold, and waits do not explain it. Comparing plans and rows processed becomes higher priority then. If the plan stayed identical while input volume jumped, inspect parameter classes and row counts before blaming an optimizer plan switch.

Cross-check total time against business request counts and database resources. Concurrent queries can push cumulative total time past wall-clock window seconds; it is not CPU seconds and cannot be read directly as CPU utilization.

## 10. Do not let shifting data mix skew your conclusion

Suppose a query group serves two data segments. Hypothetical figures:

| Segment | Before: time/call | After: time/call |
| --- | --- | --- |
| Small tenant | 40 ms | 35 ms |
| Large tenant | 400 ms | 350 ms |

Both segments got faster. Yet if small tenants were 95% of calls before, the overall average was 58 ms; if traffic shifts to 50/50 afterward, the overall average jumps to 192.5 ms. Overall average worsened even though every segment improved.

Conversely, overall average can drop simply because traffic shifted to easy cases while large tenants regressed. Track meaningful bounded workload groups. Do not put raw tenant IDs into metric tags just to solve this; use size tiers or controlled analysis in traces/logs within allowed data policies.

Normalized queries collapse parameter values, so plans and durations in the same group must be interpreted alongside distribution. If parameters are obfuscated, explicitly state that segment breakdown is unavailable and design lab tests with representative synthetic data.

## 11. Confirm what actually changed in the plan

In DBM query details, open the plans section and related samples if collected. Compare operator trees, indexes used, join orders, filter predicates, sorts/aggregates, and row estimates. Use JSON plans or detailed views to document structural differences rather than screenshotting a single cost number.

Example log entry:

```text
P1: Index Scan by tenant -> Nested Loop small lookup
P2: Wide-range Scan -> Hash Join -> Sort
```

`P1` and `P2` are labels used in this lesson, not required Datadog field names. Identify actual plans via the identifiers provided by the product and store them alongside query/instance/time.

Do not classify P2 as bad merely because it uses a scan or hash join. For appropriate data volumes, P2 can outperform P1. Check runtime, row counts, I/O, memory, and parameter types. If only an estimated plan is available, never infer actual rows or node timings from estimate fields.

One query can have multiple plans; Datadog provides paths to view plans and related samples, though not every query gets a plan. [Datadog: Explain plans](https://docs.datadoghq.com/database_monitoring/query_metrics/#explain-plans).

## 12. Cost changes differ from performance changes

Cost is an optimizer metric for comparing choices within an engine context, not milliseconds. Lower cost does not prove faster user responses; higher cost can accompany doing more legitimate work.

When comparing costs, hold engine, configuration context, and query/data class constant. Never compare absolute cost numbers between PostgreSQL and MySQL or across servers with different cost models to rank performance. [Datadog: Explain plan cost](https://docs.datadoghq.com/database_monitoring/query_samples/#explain-plan-cost).

Regression evidence should combine a shifted plan path, degraded runtime/latency metrics, comparable workload, and a plausible mechanism. If only two signals happen near each other in time, report it as a correlation awaiting verification.

An unchanged plan with rising runtime still needs investigation: cache state, locks, I/O contention, CPU, parameter-driven row counts, or transaction length can all shift without producing a different visible plan tree.

## 13. List changes that can influence the optimizer

Post-deploy, check factors with real connections to planning:

| Change group | Examples | Evidence to capture |
| --- | --- | --- |
| SQL | Altered predicates, joins, LIMIT, projections | Old/new queries and result correctness |
| Driver/ORM | Bind types, prepared statements, batching | Versions, modes, and traces |
| Index/schema | Added/dropped indexes, changed data types | Migrations and object states |
| Statistics/data | Large batch loads, distribution shifts | Data milestones and stats |
| Config/engine | Engine upgrades, memory/cost settings | Effective values before/after |
| Topology | Replica switches, failover, resources | Actual serving instance and role |

In PostgreSQL, prepared statements can use generic or custom plans. Running manually with literals can differ from application bind behavior. Reproduce the same mode and parameter types when tests require it. [PostgreSQL 16: PREPARE](https://www.postgresql.org/docs/16/sql-prepare.html).

Planners rely on approximate statistics; shifting data distributions or column correlations can degrade estimates. Review evidence and appropriate maintenance windows before running `ANALYZE` or changing statistics targets. [PostgreSQL 16: Statistics Used by the Planner](https://www.postgresql.org/docs/16/planner-stats.html).

## 14. Canaries on a shared database have limits

Comparing old and new versions simultaneously reduces time-of-day load variation. Yet if both share one database, they also share CPU, I/O, cache, locks, and indexes. A new version overloading the database can slow down the old version too, shrinking the apparent gap between them.

Migrations altering indexes or statistics affect both builds even when only a slice of pods runs new code. The old group is no longer an isolated control then. Record migration timestamps separately and do not attribute all differences to code version.

Monitor the **actual** traffic share of each build, not merely the intended rollout ratio. Sticky routing, tenant targeting, and endpoint mix can create unequal groups. Do not assume 5% new pods means exactly 5% of database queries come from the new build.

A replay environment or database clone can help validate changes, yet check parity in data distribution, cache, and hardware. Too-small synthetic datasets can hide the exact plan issues that show up in production.

## 15. Scenario: new build is slow, yet the new plan may not be the culprit

Suppose you monitor `orders-api` after a rollout:

| Observation | What is known | What is not yet proven |
| --- | --- | --- |
| Version B has slower endpoints | Impact visible in versioned traces | Whether time goes to SQL or outside SQL |
| DBM shows new plan P2 | Sample exists with different structure | Whether P2 belongs to B across all calls |
| Queries/request increased | B calls the database more in sampled traces | Whether that ratio holds on all endpoints |
| Lock waits rose post-migration | A period of contention occurred | That the plan caused the locks |

The next investigative step is picking representative B traces, linking SQL where correlation exists, identifying queries with rising calls, and plotting locks on the timeline. Three things can happen simultaneously: a plan fitting a different parameter group, an N+1 bug in B, and a lock spike during DDL.

Do not use "rolling back B lowered latency" as the sole proof that P2 was bad. Rolling back also reduced query volume and concurrency. Attributing cause to the plan requires tests or additional evidence holding key variables equal.

An accurate conclusion can stop at: "B raised queries/request and has evidence of contributing to overload; insufficient data to confirm P2 caused a regression." A bounded conclusion is still actionable for halting a rollout and designing the verification test.

## 16. Design a post-deploy dashboard

A focused dashboard can group four areas:

1. **Application impact:** requests, errors, timeouts, latency, and business outcomes by version where supported.
2. **Database work:** query requests, average latency, total time, and rows by query/instance.
3. **Explanations:** plans/samples, waits, blocking, CPU/I/O, connections, and temp usage when available.
4. **Changes:** rollout markers, migrations, config changes, feature flags, engine, and collectors.

Label sources and units, keeping filters consistent. If APM slices by version while DBM aggregates per instance, explicitly note those two scopes differ. Never plot two series on one axis and assume per-request linkage.

Use absolute time ranges to compare baseline, transition, and steady state. Save links/views so others open the same scope. Also verify fresh data keeps arriving; a flat line from a stopped collector is not a performance win.

Do not cram every query onto an unreadable dashboard. Pin critical query groups and link into DBM for everything else; keep group dimensions aligned with resource counts.

## 17. Impact monitors and plan monitors serve two distinct roles

Alerts on errors, timeouts, latency, and backlogs answer whether the system violates operational objectives. Plan/cost alerts surface changes worth reviewing, which may appear before or without user-facing impact.

Datadog provides DBM monitors on Query Samples or Explain Plans, including examples tracking explain-plan cost shifts against a historical baseline. Groups and windows can be tuned to the goal. Because this is collected data, interpret it alongside sampling scope. [Datadog: Database Monitoring Monitor](https://docs.datadoghq.com/monitors/types/database_monitoring/).

Illustrative design:

| Signal | Role | Interpretation condition |
| --- | --- | --- |
| Errors/timeouts rise | Fast stop decision per criteria | Sufficient traffic or low-traffic rules |
| Per-call query latency rises | Isolate regressed group | Same workload and adequate sample size |
| Total query time rises | Detect new load | Read alongside call counts and business requests |
| Plan cost diverges from baseline | Open plan review | Compare same query/instance; do not convert to latency |
| Missing observability data | Warn evaluation coverage is lacking | Never translate silently into healthy status |

Calibrate urgency to action. A slightly shifted plan cost does not merit the same paging severity as an API outage. Define owners, group scope, and runbooks so every sample does not spawn unowned busywork.

## 18. Choose comparisons carefully and handle missing data

When comparing against an hour/day/week ago, verify the reference window had a similar load pattern. A host-wide average cost line can shift simply because query mix shifted; when tracking one query, group/scope must reflect that query.

With percentage changes, near-zero baselines easily produce huge or undefined ratios. Pair percentages with absolute deltas, minimum data thresholds, and business relevance. Do not backfill missing baselines with a constant just to keep a chart populated.

Cloud metrics may need evaluation delays matching collection latency; plan samples and application metrics have their own timing traits too. A wider window does not guarantee delayed data has arrived. Verify monitor evaluation settings and history during testing.

Historical previews help check queries and thresholds, yet backfilled charts later can differ from data the monitor saw live at evaluation time. Observe live behavior when designing rollout gates; test notifications confirm delivery paths, not detection logic.

## 19. Decide to proceed, hold, or roll back

Prepare a decision framework beforehand:

```text
Proceed:
  Impact within limits, data sufficient for current phase,
  no unexplained regression exceeding criteria.

Hold rollout and investigate:
  Abnormal signs or insufficient data,
  no condition yet requiring an immediate stop.

Stop/roll back per plan:
  Errors, latency, load, or correctness violate agreed criteria.
```

These statements are planning logic, not a universal automated policy. For a real system, fill in thresholds, durations, scope, owners, and execution authority. "No new plan seen" does not replace checking errors and correctness; "plan cost increased" does not mandate an automatic rollback unless criteria say so.

If critical data is lost, never treat "no alert" as permission to advance the rollout. Hold per your prepared procedure or rely on verified fallback signals. Time passing does not turn missing data into valid evidence.

After deciding, record rationale and timestamps. Continue monitoring afterward because stopping a rollout or rolling back does not guarantee the database immediately returns to its prior state.

## 20. Application rollback differs from database rollback

Old code may work with a new schema if backward compatibility was designed in; other times it may break. Existing indexes, backfilled data, or contract-breaking migrations are not automatically undone by switching application images.

Before releasing, review compatibility and phased plans: can a feature flag turn off, can the old build read/write new rows, and which actions must roll forward rather than revert? Never drop an index or reverse a migration just to "restore a plan" without weighing other workloads and altered data.

DDL carries cost and locks too. In PostgreSQL, standard index builds versus `CONCURRENTLY` have distinct behaviors, limits, and failure modes; do not treat concurrent builds as zero-impact. [PostgreSQL 16: CREATE INDEX](https://www.postgresql.org/docs/16/sql-createindex.html).

Rollbacks can leave warm/cold cache shifts, open connections, running transactions, or load ripples for a while. Keep before/after plan and runtime evidence around rollback, verifying actual system health instead of trusting a green pipeline status.

## 21. Lab exercise: track a change

Prepare a test database, synthetic workload with representative data groups, and two application versions or two query shapes. Ensure DBM metrics exist; if testing plans, verify plan config/permissions first. Do not run migrations or test load on production.

### Step 1: Record baseline

Record query/signature, instance, call counts, latency, total time, and observed plans. Collect enough samples across small/large groups. Note missing data sources and baseline limits.

### Step 2: Pick exactly one primary change

For example, modify SQL per a hypothesis, add one lab index, or change batching. Record the change ID and effective timestamp. If the test forces simultaneous schema and code changes, keep both timestamps distinct and acknowledge attribution limits.

### Step 3: Run the transition phase

Keep request rates and resources bounded. If running two builds, record actual traffic share, queries/request, and overall database load. Watch errors/timeouts, waits, and new plans appearing.

### Step 4: Compare after stabilization

Compare matching parameter classes, windows, and sources. Treat plan structure, cost, and runtime as distinct evidence types. If actual execution stats are needed, use well-understood lab commands only; `EXPLAIN ANALYZE` executes the query.

### Step 5: Test stop conditions and rollback path

Use a controlled condition to validate decision criteria and runbooks. Do not page live on-call channels; use designated test targets. Verify monitor logic with real data, not notification tests alone.

### Step 6: Close with a report

Record impact, plans, confidence level, limits, and decision. Stop load generators, clean up unneeded test settings, and confirm no stray background jobs remain. Without enough samples, the verdict is insufficient evidence—never automatic pass or fail.

## 22. Deployment comparison table template

| Item | Baseline | Transition phase | Post-stabilization |
| --- | --- | --- | --- |
| Version and actual traffic | Old build | Old/new and share | Serving build |
| Business query | Signature/query pair | New queries appearing | Full scope |
| Call counts and queries/request | Measured values | Measured values | Measured values |
| Runtime/latency and errors | Same source | Same source | Same source |
| Observed plan | Structure and samples | New variants if any | Plans still appearing |
| Waits/resources | Load context | Locks/builds/caches | Remaining bottlenecks |
| Missing data | Known limits | Collection gaps if any | Unverified portions |
| Correctness/cost | Prior contract | Violations if any | New outcomes and costs |

Leave annotated blanks or mark "not applicable" when a source lacks data. Never enter zero for uncollected plans/samples. This table preserves per-phase evidence instead of letting an hourly average hide a broken migration window or cherry-picking the cleanest few minutes after rollout.

## 23. Pitfalls that distort post-deploy evaluation

- **One deploy marker represents every change:** ignores when migrations and traffic actually take effect.
- **New plan equals regression:** skips verifying workload and runtime.
- **Unchanged plan means no regression:** misses call counts, locks, and non-SQL waits.
- **Lower cost equals lower latency:** confuses optimizer numbers with wall-clock time.
- **App version appears on every DBM metric:** fails to verify tags/correlation.
- **Canary is an independent control:** both builds can suffer together on a shared database.
- **Sample counts used as execution counts:** ignores sampling mechanics and coverage.
- **Old signature gone means optimized:** the query may have changed shape or moved elsewhere.
- **Code rollback automatically reverts schema/plans:** ignores compatibility and database state.
- **No alerts means ready for sign-off:** misses data outages or unexercised workloads.

## 24. Recording conclusions by evidence level

```text
Change:
  App version, migration/config, scope, and effective timestamps:

Impact:
  Latency/errors/load/correctness, affected entities, and timeframe:

Database evidence:
  Query signature or old/new query pair:
  Instance, plans/samples, structure, and cost:
  Runtime, call counts, waits, and resources:

Comparability:
  Parameters/workload, rollout share, cache, and missing data:
  Did canary share resources with old build:

Conclusion:
  Confirmed findings, correlations, and insufficient-data items:
  Proceed/hold/stop decision, owner, and rationale:

Ongoing monitoring:
  Load windows to verify, thresholds, and rollback plan:
```

Post-deployment tracking succeeds when it links actual changes to observed impact, separates estimated plans from runtime measurements, and states comparison boundaries clearly. Operational decisions should rest on workload correctness and performance alongside a prepared rollback path; explain plans supply supporting evidence to explain those decisions.
