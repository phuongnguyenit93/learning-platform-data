# Incident Runbooks, Diagnostic Evidence, and Actionable Alerts

When Elasticsearch experiences an incident, operations teams need to know what is broken, the blast radius, whether data remains safe, who owns the response, and what conditions permit reopening service. A dashboard packed with charts or an alert simply saying “cluster unhealthy” cannot answer those questions.

A strong runbook turns observability signals into an executable, verifiable procedure. Every alert should state the symptom, severity, scope, initial evidence, recipient, and first action. Every incident response should preserve timelines, API responses, logs, relevant configs, and post-change results so incoming responders can continue without repeating the entire investigation.

This lesson focuses on the Elasticsearch incident lifecycle: preparation, detection, triage, evidence collection, mitigation, recovery, verification, and continuous improvement. Search slow logs, indexing slow logs, and server logs are critical evidence sources; detailed configuration and reading of logs are covered separately in the system logging lesson.

## 1. Goals of an Incident Response Process

An incident workflow should achieve five goals:

1. **Early detection:** catch degradation before widespread user impact occurs.
2. **Accurate triage:** pinpoint affected clusters, nodes, indices, shards, tenants, and business flows.
3. **Evidence preservation:** capture diagnostic state before restarting, rerouting, changing settings, or deleting resources.
4. **Controlled recovery:** choose the smallest safe action that restores service without raising data-loss risk.
5. **Preventing recurrence:** document root causes, alerting gaps, remediation items, and owners.

Workflows must distinguish availability, data integrity, performance, write capability, security, and backup incidents. A `red` cluster missing a primary shard requires a different response than a `green` cluster suffering high search p99 latency. Never apply a single blanket command to every failure state.

## 2. Pre-Incident Preparation

Runbooks work only if on-call responders can access and use them while systems are failing. Prepare essential context and permissions ahead of time.

### 2.1. Cluster Operational Profile

Every production cluster should maintain a baseline profile:

| Information | Details to Store |
|---|---|
| Identity | Cluster name, cluster UUID, environment, deployment ID, and deployment region |
| Versions | Elasticsearch, Kibana, plugins, JDK/bundled JDK, and primary client versions |
| Topology | Node names/IDs, node roles, zones/racks, data tiers, and minimum node counts |
| Data | Critical indices/data streams, aliases, tenants, shard counts, and retention |
| Dependencies | Gateways, write apps, read apps, ingest pipelines, message brokers, object storage, and DNS |
| SLOs | Availability, search latency, indexing freshness, and recovery targets |
| Backups | Repositories, snapshot policies, latest recovery point, RPO/RTO, and owners |
| Access | Endpoints, auth methods, CAs/certificates, and break-glass procedures |
| Contacts | Service owner, on-call, platform team, security, and escalation contacts |

Never put passwords, API keys, or private keys directly in runbooks. Store references to secret managers or controlled retrieval procedures. Keep a copy of runbooks accessible even when Kibana or the investigated cluster is down.

### 2.2. Preparing Diagnostic Permissions

Create dedicated identities for monitoring and incident response. Grant sufficient read access to cluster, node, index, and task APIs; restrict cluster settings changes, reroutes, and index management to authorized roles.

Do not use `superuser` for dashboards, health checks, or background alert rules. In Elastic Alerting, rules use API keys to execute checks and run actions; maintain tracking for rule permissions and API key lifecycles. Whenever a rule owner or underlying permissions change, verify rule execution to ensure keys remain valid.

### 2.3. Preparing Read-Only Command Sets

Responders should keep baseline status APIs ready. The commands below are safe first steps runnable from Kibana Dev Tools or an authenticated HTTP client:

```http
GET /
GET _cluster/health?filter_path=cluster_name,status,timed_out,number_of_nodes,number_of_data_nodes,active_primary_shards,active_shards,relocating_shards,initializing_shards,unassigned_shards,delayed_unassigned_shards
GET _cat/nodes?v&s=name
GET _cat/shards?v&h=index,shard,prirep,state,node,unassigned.reason&s=state
GET _cat/thread_pool?v&h=node_name,name,active,queue,rejected,completed
GET _cluster/pending_tasks
```

These `GET` calls do not mutate cluster state. CAT APIs are meant for human reading and rapid triage; automation should prefer JSON APIs like Cluster Health, Nodes Stats, Index Stats, and Thread Pool Stats rather than parsing CAT tables.

## 3. Severity Classification

Severity should reflect service and data impact rather than a single metric. For instance, a `yellow` cluster may be normal for a single-node replica-free environment, whereas an unassigned primary shard on a payments index is a critical incident.

| Level | Description | Examples | Response |
|---|---|---|---|
| SEV-1 / Critical | Critical service down or significant risk of data loss | `red` cluster losing primary shards of critical indices; total search/ingest failure; repository or credential compromise | Immediately engage incident commander and specialists; continuous updates; preserve evidence and invoke DR if required |
| SEV-2 / High | Major functionality or user group severely impacted | Critical index loses replicas persistently; p99 breaches SLO; continuous indexing rejections; disk near flood stage | Urgent on-call handling, notify owners, monitor through recovery |
| SEV-3 / Medium | Bounded degradation with workarounds and no immediate data-loss risk | One node overloaded while shards remain replicated; low-traffic queries slow; one snapshot policy fails while valid recovery points remain | Assign within shift, track trends, set remediation deadline |
| SEV-4 / Low | Early warning or no direct user impact | Rapid disk growth with headroom left; deprecation warnings; secondary dashboard missing non-critical data | File ticket, assign owner, address on schedule |

Each organization must define acknowledgment SLAs, update cadences, incident declaration authority, and escalation thresholds per its on-call schedule. Table tiers are templates for policy design, not default Elasticsearch SLAs.

## 4. Incident Lifecycle

```mermaid
flowchart TD
    A[Alert or user report] --> B[Validate signal and scope]
    B --> C[Assign severity and owner]
    C --> D[Collect initial evidence]
    D --> E[Form hypotheses and test]
    E --> F{Ongoing data or service impact?}
    F -->|Yes| G[Mitigate per approved runbook]
    F -->|No| H[Continue controlled investigation]
    G --> I[Verify recovery state]
    H --> I
    I --> J[Monitor stability and close incident]
    J --> K[Post-incident review and action items]
```

### 4.1. Acknowledging and Validating Alerts

The first responder confirms the alert is real and identifies which cluster is affected. Check environment, cluster UUID, timestamp, rule name, query window, and rule data source. An alert can stem from stale metrics, a disconnected collector, or failed rule execution.

Never close an alert simply because one immediate check looks normal. Review state history, breach duration, and related alerts in the same window. If an alert is a false positive, document evidence and create an action item to fix the rule or input data.

### 4.2. Assigning Roles

For SEV-1/SEV-2 incidents, separate these roles:

- **Incident commander:** coordinates response, sets priorities, decides escalations, and drives status updates.
- **Technical lead:** investigates Elasticsearch, proposes and executes technical changes.
- **Communicator:** updates application teams, business stakeholders, and partner groups.
- **Scribe:** logs timeline, executed commands, evidence, decisions, and outcomes.

In small teams, one person may wear multiple hats, yet authority for data-risking operations must still be explicit.

### 4.3. Maintaining a Unified Timeline

Record all timestamps in UTC or one agreed timezone. Each entry should include:

- Timestamp and actor.
- Initial symptom or alert.
- Affected cluster/node/index/shard.
- API or tool run, request type, and key parameters.
- Before/after operation results.
- Decisions, rationale, approver, and next steps.

Do not write vague entries like “restarted node” or “rerouted shard.” Record which node, which shard, prior state, rationale, and post-execution verification results.

## 5. Diagnostic Evidence to Collect

Evidence must suffice to reconstruct conditions at the moment of failure. Gather it as early as possible before restarting nodes, cancelling tasks, altering settings, or rerouting shards mutates observable state.

### 5.1. Cluster and Node Info

```http
GET /
GET _cluster/health?level=indices
GET _cluster/stats
GET _nodes?filter_path=nodes.*.name,nodes.*.roles,nodes.*.attributes,nodes.*.version,nodes.*.jvm
GET _nodes/stats/os,process,jvm,fs,thread_pool,indices,breaker
GET _cluster/pending_tasks
```

Key checks:

- Cluster UUID and versions confirm the right target and catch node version mismatches.
- Node roles and attributes show which tiers or zones can hold shards.
- Health at `level=indices` pinpoints which indices drive cluster health.
- Node Stats provides CPU/load, heap/GC, filesystem, thread pools, index metrics, and breakers.
- Pending tasks catch slow or backed-up cluster state updates.

### 5.2. Shards and Allocation

```http
GET _cat/shards?v&h=index,shard,prirep,state,node,unassigned.reason&s=state
GET _cat/recovery?v&active_only=true
GET _cluster/allocation/explain
```

When explaining a specific shard, explicitly supply index, shard, and primary/replica:

```http
POST _cluster/allocation/explain
{
  "index": "orders-2026.11",
  "shard": 0,
  "primary": false
}
```

Allocation Explain details allocation deciders and why a shard stays unassigned or fails to move. Save the full response—including `node_allocation_decisions`—rather than copying only the first `NO` line.

### 5.3. Thread Pools and Tasks

```http
GET _cat/thread_pool?v&h=node_name,name,active,queue,rejected,completed
GET _tasks?detailed=true&human=true
GET _nodes/hot_threads
```

Compare `queue`, `rejected`, `active`, and `completed` across nodes and over time. A single snapshot can miss a queue that spiked and drained. For long-running tasks, record task ID, action, node, running time, and parent task ID if present.

Hot Threads samples at the time of the call; running it several times over a short span separates sustained CPU work from brief spikes. Never treat one stack trace as definitive root cause.

### 5.4. Indices, Mappings, and Workloads

```http
GET _cat/indices?v&s=store.size:desc
GET orders-2026.11/_stats/indexing,search,merge,refresh,flush,store,segments
GET orders-2026.11/_mapping
GET orders-2026.11/_settings?flat_settings=true&include_defaults=true
```

Collect document counts, store sizes, indexing rates, search rates, merges, refreshes, segment counts, mappings, and index settings. When an issue hits only one index, compare it against a healthy peer index.

### 5.5. Logs and External Telemetry

Correlate API responses with:

- Server logs, deprecation logs, search/indexing slow logs, and audit logs.
- Application logs, gateway access logs, distributed traces, and request IDs.
- Host/container metrics: CPU throttling, memory limits, RSS, disk latency, IOPS, network drops, and restart counts.
- Storage, snapshot repository, message broker, and upstream service metrics.
- Deployment schedules, config changes, rollovers, ILM, snapshots, maintenance, and certificate rotations.

Align timestamps and timezones. A deployment right before a latency jump is a clue, yet must be confirmed with before/after evidence.

## 6. Saving and Sharing Diagnostic Bundles

For complex issues, the Elasticsearch Support Diagnostic tool captures a support-oriented snapshot of cluster metadata, most settings, node stats, and logs. It relies primarily on `GET` calls without mutating cluster state, though clusters with huge index counts may take longer to gather stats.

Before sharing a diagnostic archive:

1. Verify the archive came from the right cluster and time window.
2. Inspect the diagnostic log for collection errors.
3. Review hostnames, IPs, domains, index names, and sensitive metadata.
4. Share only via organization-approved support channels; never upload archives to public forums.
5. Record checksums, collector, timestamp, and storage location.

When not using Support Diagnostic, save API responses, log excerpts, dashboard exports, and host metrics under a shared incident ID. Store evidence in access-controlled storage with clear retention rules.

## 7. Designing Actionable Alerts

A useful alert must answer: what condition fired, on which resource, for how long, who is impacted, how severe it is, and what the responder should do first.

### 7.1. Alert Payload Template

Every alert should carry:

| Field | Example |
|---|---|
| Name | `prod-es-primary-shards-unassigned` |
| Severity | `SEV-1` or `SEV-2` depending on index impact |
| Environment | `production` |
| Cluster | `orders-prod` and cluster UUID |
| Resource | Affected index, shard, node, tenant, or data stream |
| Condition | `unassigned_primary_shards > 0` across 2 consecutive checks |
| First seen / Last seen | UTC timestamps and duration |
| Impact | Which search/indexing flows may fail or degrade |
| Evidence | Links to dashboards, queries, allocation explain, and logs |
| First action | Exact runbook and read-only APIs to run first |
| Owner / Escalation | On-call team and next escalation group |
| Recovery condition | Clear criteria to mark the alert recovered |

Keep the alert header concise, followed by details and links to dashboards/runbooks. Never dump full stack traces or sensitive query bodies into chat channels; link to access-controlled log stores instead.

### 7.2. Rules, Alerts, and Actions

In Elastic Alerting, a **rule** defines the condition and evaluation schedule; an **alert** represents the active condition state; an **action** sends notifications or triggers integrations through connectors. Rule runs can succeed, alert, or fail. A rule failing due to permissions, API keys, or query errors needs its own operational signal; “no alerts” does not mean the cluster is healthy if rules stopped executing.

Available rule types depend on version, deployment, and Kibana apps. Options include Observability threshold rules, Logs/Metrics rules, Elasticsearch query rules, or SLO-linked rules. Confirm the rule type matches your data source and execution account privileges.

### 7.3. Alert Flapping and Maintenance Windows

A metric oscillating around a threshold can trigger endless active/recovered cycles. Use evaluation windows, consecutive breach counts, recovery windows, or flapping detection to cut noise. Do not set delays so long that they hide critical outages.

During planned maintenance, use scoped, time-bound maintenance windows or snoozes. Record approver, change ID, start/end times, and affected rules. Avoid permanently disabling rules for brief maintenance.

### 7.4. Impact- and Trend-Based Alerting

Prioritize signals tied to user impact and data risk:

- Search availability/error rates and p95/p99 latency.
- Indexing rejections, ingest lag, and time-to-searchable freshness.
- Unassigned primary/replica shards and nodes leaving the cluster.
- Disk free/headroom, flood-stage blocks, and space growth rate.
- Post-GC heap, GC pauses, CPU throttling, and memory pressure.
- Thread pool queues/rejections, pending tasks, and task durations.
- Snapshot freshness, SLM failures, and repository access errors.
- Audit/security events or unscheduled configuration changes.

Strong alerts combine absolute levels, sustained duration, baselines, and resource scope. For instance, 15% free disk growing 1% per hour means something very different from a huge node holding steady at 15%.

## 8. Reference Alert Matrix

The thresholds below are starting points for rule design. Tune them to your SLOs, cluster size, workload, topology, and data traits. Never apply identical numbers across every deployment.

| Signal | Suggested Alert Condition | Starting Severity | Initial Evidence / Action |
|---|---|---|---|
| Cluster red | Unassigned primary shard persists across confirmation checks | SEV-1 if critical index affected | Health, CAT shards, allocation explain; identify primary and data scope |
| Cluster yellow | Replicas unassigned beyond expected time, hurting fault tolerance | SEV-2/3 by index | Node availability, allocation explain, disk/tier/awareness |
| Node disconnected | Data node leaves cluster or restarts abnormally | SEV-1/2 by shard and zone count | Node logs, host/container events, network, and shard recovery |
| Search latency | p95/p99 exceeds SLO across multiple windows | SEV-2/3 | APM, query/slow logs, tasks, thread pools, and node stats |
| Search error rate | Timeouts/rejections/5xx jump above baseline | SEV-1/2 by error ratio | Gateway and app logs, shard failures, breakers, queues |
| Indexing rejection | Sustained write rejections or ingest lag breaching SLO | SEV-2 | Bulk responses, write queues, indexing pressure, pipelines, disk |
| Disk pressure | Projected to hit high/flood watermark before remediation time | SEV-2/3 | FS stats, shard allocation, growth rate, retention, capacity |
| JVM pressure | Sustained high post-GC heap with GC pauses/latency | SEV-2/3 | JVM stats, GC logs, heap pools, request concurrency |
| Snapshot freshness | No recent successful snapshot within RPO | SEV-1/2 by data criticality | SLM status/history, repository access, shard failures, restore readiness |
| Rule execution failure | Rule fails to run or action fails repeatedly | SEV-2/3 for monitoring gap | Rule execution history, API key, privileges, connector status |

Avoid alerting strictly on `cluster health != green`. On single-node clusters or indices intentionally configured without replicas, `yellow` may be expected. Alerts must evaluate primaries/replicas, critical indices, duration, and remaining fault tolerance.

## 9. Runbook A: Cluster Red or Yellow

### Symptoms

Cluster health shifts to `red` or `yellow`, unassigned shards rise, or Kibana/applications report read errors.

### Collect Evidence

```http
GET _cluster/health?level=indices
GET _cat/shards?v&h=index,shard,prirep,state,node,unassigned.reason&s=state
GET _cluster/allocation/explain
GET _cat/nodes?v
GET _cluster/pending_tasks
```

Identify whether primaries or replicas are unassigned, affected indices, whether shards were previously allocated, whether the last holding node is alive, and which allocation decider is blocking.

### Check Causes

- Node left the cluster due to crash, restart, GC pause, or network partition.
- Disk watermarks or shard allocation filters prevent placement.
- Awareness, tier preferences, or node roles fail topology checks.
- Replica count exceeds eligible nodes/zones.
- Shard recovery failed or shard data is unreadable.
- Cluster state updates are slow or pending tasks are backing up.

### Actions

1. If a node disconnected briefly, resolve host/network issues and monitor node rejoin and shard recovery.
2. If disk blocks allocation, free space safely or add capacity; never delete business data just to turn the cluster green without approval.
3. If allocation filters/tiers are wrong, verify topology intent and fix the identified setting.
4. If a primary shard cannot recover from any existing copy, evaluate snapshots and DR procedures.
5. Use reroute or force-allocation operations only after understanding shard state and data-loss risks.

Never treat `allocate_empty_primary` or `allocate_stale_primary` as routine fixes. They can destroy data or overwrite newer shard copies. If unavoidable, require explicit data-loss sign-off, confirm snapshot/recovery options, and obtain incident approval.

### Recovery Criteria

- Primary shards of critical indices are `STARTED`.
- Replicas are allocated per fault-tolerance targets or covered by an owner-approved exception.
- No new shard failures occur and unassigned shard count stabilizes.
- Read/write/query smoke tests succeed.

## 10. Runbook B: Rising Search Latency or Error Rates

### Symptoms

Search p95/p99 climbs, timeouts or `429`/`5xx` rise, even while cluster health may stay green.

### Collect Evidence

```http
GET _cluster/health
GET _cat/thread_pool?v&h=node_name,name,active,queue,rejected,completed
GET _tasks?detailed=true&human=true
GET _nodes/stats/os,process,jvm,thread_pool,indices,breaker
GET _nodes/hot_threads
```

Correlate application request IDs/trace IDs with query logs or search slow logs. Record query, index, user/service account, timestamps, `took`, shard count, timeouts, partial results, and response sizes if available.

### Triage Categories

- **Queueing:** high client latency yet low query execution time; thread pool or gateway queues grow.
- **Query execution:** slow query phase, high CPU, heavy aggregations, wide shard fan-out, or cache misses.
- **Fetch/response:** slow fetch phase, many hits, oversized `_source`, or heavy network transfer.
- **Resource pressure:** heap/GC, disk I/O, CPU throttling, or saturated network.
- **Cluster coordination:** pending tasks, master instability, or node disconnects.

### Actions

1. Identify affected endpoints, queries, indices, and user scope.
2. If one abnormal query is responsible, throttle or pause its caller via designed gateway/app controls; avoid cluster-wide changes before identifying the load source.
3. Reduce caller concurrency or batch/aggregation load when queues/rejections show backpressure.
4. Optimize queries, routing, shard fan-out, sorting, and hit counts backed by Profile/slow-log evidence.
5. If one node is a hotspot, verify shard distribution, hardware, and network before relocating shards.
6. Track p95/p99, error rates, queues, and throughput after each change.

### Recovery Criteria

- Search error rate returns to baseline/SLO.
- p95/p99 meets target across the verification window.
- Thread pool queues/rejections stop growing.
- Critical business queries return accurate results, not merely HTTP 200.

## 11. Runbook C: Slow Indexing, Rejections, or Ingest Lag

### Symptoms

Bulk API latency climbs, items get rejected, the write thread pool queue backs up, or new documents fail to become searchable within freshness targets.

### Collect Evidence

```http
GET _cat/thread_pool?v&h=node_name,name,active,queue,rejected,completed
GET _nodes/stats/indices,indexing_pressure,thread_pool,jvm,fs,process
GET _cat/recovery?v&active_only=true
GET _cluster/health
```

In the application, record Bulk responses per item: status, error type, index, document ID, and retry count. Do not track only total request time, since Bulk calls can succeed partially.

### Check Causes

- Bulk batches too large or concurrent requests exceeding node capacity.
- Mapping explosion, dynamic fields, or document parse failures.
- Slow ingest pipelines, CPU-heavy processors, or slow external dependencies.
- Refresh/merge, translog, replicas, or recovery generating I/O contention.
- Disk watermarks, heap pressure, or indexing pressure.
- Unthrottled retries creating feedback loops that amplify load.

### Actions

1. Capture item errors and separate non-retryable data errors from retryable overload errors.
2. Apply exponential backoff with jitter for 429/rejected executions; cap retries and route permanent failures to a dead-letter/reconciliation flow.
3. Tune bulk size and concurrency incrementally based on throughput and rejection rate.
4. Fix mappings or ingest pipelines after reproducing errors on sample payloads.
5. If merges, recovery, or disk are bottlenecks, fix capacity and job scheduling before increasing write rates.
6. Verify source events/offsets are reconciled to prevent data loss or duplicates.

### Recovery Criteria

- Rejection rate returns to normal levels.
- Ingest lag drops within freshness SLO.
- Dead-letter queue has an owner and stops growing uncontrollably.
- Reconciling source event counts against indexed data reveals no unexplained gaps.

## 12. Runbook D: Disk Pressure and Flood-Stage Blocks

### Symptoms

Free disk drops, allocation warnings appear, or indices receive `read_only_allow_delete` once the flood-stage watermark is breached.

### Collect Evidence

```http
GET _nodes/stats/fs
GET _cat/allocation?v
GET _cat/shards?v&s=store:desc
GET _cluster/health
GET */_settings?flat_settings=true&filter_path=*.settings.index.blocks.*
```

Record disk usage per node and mount, shard sizes, growth rate, index lifecycles, snapshot repositories, and host log files. Compare OS disk usage against Elasticsearch `store.size`, as they are not identical metrics.

### Actions

1. Pinpoint nodes and filesystems near watermarks and estimate time remaining until breach.
2. Check ILM/retention and data approved for deletion under policy.
3. Add disk or data nodes matching the tier; verify allocation awareness and shard placement.
4. Throttle ingest or pause data-generating workloads if needed to protect nodes.
5. Once disk drops below the version's auto-unblock threshold, verify index blocks have cleared.
6. Clear blocks manually only after confirming sufficient headroom and resolving the cause of disk pressure.

Never manually delete segment files, translogs, or snapshot repository blobs from the filesystem. Never delete indices via wildcards to free space without verifying scope and data owners.

### Recovery Criteria

- All nodes hold enough headroom for normal growth and shard recovery.
- No unexpected index blocks remain.
- Allocation and merges function normally.
- Capacity projections show sufficient runway before the next traffic peak.

## 13. Runbook E: Heap, GC, and Memory Pressure

### Symptoms

Post-GC heap remains high, GC pauses lengthen, nodes drop from the cluster, requests time out, or containers are OOM-killed.

### Collect Evidence

```http
GET _nodes/stats/jvm,process,os,breaker,thread_pool
GET _cat/nodes?v&h=name,heap.percent,ram.percent,cpu,load_1m
GET _tasks?detailed=true&human=true
```

Capture GC logs, container/cgroup memory events, RSS, direct/mapped buffer pools, thread counts, and timestamps of heavy requests/aggregations. Distinguish heap used from process RSS and page cache.

### Actions

1. Determine whether post-GC heap rises due to long-lived objects or high allocation rates.
2. Identify involved queries, aggregations, fielddata, bulk batches, mappings, or shard counts.
3. Lower concurrency or cap load-producing workloads while preserving critical flows.
4. Review mappings/aggregations and caches before raising heap.
5. If containers are OOM-killed, compare total memory usage against cgroup limits and native memory.
6. Adjust heap sizing only after ensuring adequate RAM remains for native memory, page cache, and OS overhead.

### Recovery Criteria

- GC pauses and post-GC heap return to safe baselines.
- No new node restarts or OOM events occur.
- Search/indexing latencies and thread pools remain stable under representative load.

## 14. Runbook F: Snapshots or Backups Missing RPO

### Symptoms

SLM policies fail, the latest snapshot is too old, repositories are unreachable, or snapshots complete in `PARTIAL` status.

### Collect Evidence

```http
GET _slm/status
GET _slm/stats
GET _slm/policy/*
GET _snapshot
GET _snapshot/<repository>/<snapshot>?verbose=true
```

Verify the latest snapshot's status, included indices/shards, capture time, repository, error reasons, and business watermarks. Never treat a `PARTIAL` snapshot as a full recovery point if missing shards belong to mandatory scope.

### Actions

1. Check repository health, storage quotas, network, TLS, credentials, and permissions.
2. Isolate whether the failure comes from the policy, repository, or specific shards/indices.
3. Restore SLM/repository health per the backup runbook and run a controlled test snapshot.
4. If RPO is already breached, evaluate event replay or alternative source backups and notify the business owner.
5. Confirm snapshots list cleanly and run a restore drill in an appropriate environment.

### Recovery Criteria

- A fresh successful snapshot exists within the RPO limit.
- Shard coverage and feature states satisfy committed scope.
- The repository is accessible from all required nodes.
- Recent restore test evidence exists and the owner confirms recovery readiness.

## 15. Designing Dashboards Around Operational Questions

Dashboards should be organized by operational questions, not solely by metric category. An overview page can include:

| Area | Content |
|---|---|
| Service health | Cluster status, availability, error rates, and SLO burn rate |
| Search | Request rate, p50/p95/p99, timeouts, partial results, query failures |
| Indexing | Documents/sec, bytes/sec, bulk latency, rejected items, ingest lag |
| Cluster | Node count, shard states, relocations, pending tasks, and master stability |
| Resources | CPU, heap/GC, RSS, disk free, I/O latency, network, and thread pools |
| Data safety | Snapshot age, SLM failures, repository status, and last restore drill date |
| Alerts | Active/flapping/recovered alerts, rule execution failures, and owners |
| Change context | Deployments, config changes, rollovers, ILM, certificates, and maintenance events |

Every panel should display cluster/environment, timezone, time range, units, and metric source. Add annotations for deploys and maintenance so responders can easily compare before and after changes.

## 16. Building SLOs and Error Budget Burn-Rate Alerts

For application-facing search services, define SLIs such as:

- Availability: ratio of valid requests receiving results within allowed bounds.
- Latency: ratio of requests completing under latency thresholds by endpoint or query class.
- Freshness: time from source event creation until searchable in Elasticsearch.
- Data integrity: reconciliation ratio of source documents/events with no unexplained discrepancies.

An SLO defines the target over a time window—for example, 99.9% availability over 30 days. The error budget is the permissible error/downtime margin in that window. Burn-rate alerts flag when a service consumes its error budget faster than sustainable rates.

Do not collapse all signals into one monolithic SLO. Strong search latency does not prove healthy indexing freshness; a `green` cluster does not prove applications run valid queries. Each SLI needs a clear definition, measurement point, filters excluding invalid traffic, and a business owner.

## 17. Preventing Alert Fatigue and Ensuring Rule Health

Principles to reduce alert noise:

- Create alerts only when a person or automated system can take a concrete action.
- Group by cluster/index/node so one fault does not trigger hundreds of notifications.
- Require sustained breach durations and explicit recovery criteria.
- Separate symptom alerts from cause alerts; avoid paging repeatedly for cascading effects of one fault.
- Set severity by user and data impact, not metric name.
- Periodically prune alerts lacking owners, actions, or producing frequent false positives.
- Monitor rule execution failures, connector failures, expired/invalid API keys, and evaluation lag.
- Use time-bound maintenance windows/snoozes with clear owners.

Monitor alert flapping as its own state. When an alert oscillates continuously, tune thresholds, evaluation windows, recovery conditions, or investigate unstable upstream metrics. Never simply mute notifications to mask instability.

## 18. Post-Incident Review

Once service stabilizes, hold a review focused on systems and processes. Never turn reviews into blame exercises targeting individuals.

### 18.1. Required Documentation

- Impact: affected users, tenants, endpoints, indices, regions, and duration.
- Timeline: start, detection, acknowledgment, mitigation, recovery, and closure timestamps.
- Direct root cause and contributing conditions.
- Why monitoring/alerts missed early detection or paged the wrong team.
- Actions taken, effectiveness, and side effects introduced.
- Actual RPO/RTO if data or backups were affected.
- Evidence: API responses, logs, dashboards, traces, change records, and checksums.

### 18.2. Trackable Action Items

Every action item requires:

| Field | Requirement |
|---|---|
| Action | Specific, verifiable change |
| Owner | Accountable individual or team |
| Due date | Target completion date |
| Priority | Risk-based priority level |
| Verification | Test, metric, or drill proving resolution |
| Related incident | Incident ID and supporting evidence |

For example: “Add an alert when write rejections exceed baseline for 5 minutes” must name a rule owner, data source, connector, dashboard, and a staging test triggering rejections. “Improve monitoring” is too vague to verify.

## 19. Incident Ticket Template

Use this template for any Elasticsearch incident:

```text
Incident ID:
Severity:
Environment / Cluster / UUID:
Service owner:
Incident commander:
Technical lead:
Start time (UTC):
Detected time (UTC):
Acknowledged time (UTC):
Recovered time (UTC):

Symptoms:
User / tenant / index impact:
SLI / SLO impact:
Data integrity risk:
Latest successful snapshot / RPO impact:

Initial evidence:
  - Cluster health:
  - Unassigned shards:
  - Nodes affected:
  - Thread pool / tasks:
  - JVM / disk / network:
  - Logs / traces / request IDs:

Hypotheses and checks:
Actions and approvals:
Before / after evidence:
Recovery validation:
Customer / stakeholder updates:
Root cause:
Contributing factors:
Action items / owners / due dates:
Evidence archive / checksum:
```

## 20. Incident Closure Checklist

- [ ] Alerting conditions returned to normal across the confirmation window.
- [ ] Business search/read/write smoke tests passed using actual service accounts.
- [ ] Primary and replica shards meet fault-tolerance criteria or have owner-approved exceptions.
- [ ] No queues/rejections, pending tasks, or memory/disk pressures continue climbing.
- [ ] Data reconciled; source events or watermarks show no unexplained gaps.
- [ ] Snapshots/repositories and RPO verified if the incident touched backups or data.
- [ ] Dashboards, alert rules, connectors, and log shippers are healthy.
- [ ] Timeline, API responses, logs, and diagnostic archives are stored properly.
- [ ] Stakeholders received final status communications.
- [ ] Root cause, contributing factors, and action items have owners and due dates.

## 21. Periodic Operational Checklist

- [ ] On-call responders can reach runbooks, dashboards, and secret references even if Kibana/clusters fail.
- [ ] Cluster inventories, node topologies, index owners, and dependency maps are current.
- [ ] Alert rules have owners, severities, actions, recovery criteria, and test cases.
- [ ] Rule execution failures and connector/API key failures are monitored.
- [ ] Flapping alerts, false positives, and unactionable alerts are reviewed regularly.
- [ ] SLOs cover availability, latency, freshness, and integrity as appropriate.
- [ ] Read-only diagnostic command sets are tested against the active Elasticsearch version.
- [ ] Diagnostic evidence capture and protection workflows are practiced.
- [ ] Runbooks for red/yellow, search latency, indexing rejections, disk, JVM, and snapshots have assigned owners.
- [ ] Incident drills are run and runbooks updated after topology changes or major upgrades.

## References

- [Elastic Docs: Alerting in Elastic Observability](https://www.elastic.co/docs/solutions/observability/incident-management/alerting)
- [Elastic Docs: Create and manage rules](https://www.elastic.co/docs/solutions/observability/incident-management/create-manage-rules)
- [Elastic Docs: View and manage alerts](https://www.elastic.co/docs/solutions/observability/incident-management/view-alerts)
- [Elastic Docs: Stack monitoring alerts](https://www.elastic.co/docs/deploy-manage/monitor/monitoring-data/configure-stack-monitoring-alerts)
- [Elastic Docs: Red or yellow cluster health status](https://www.elastic.co/docs/troubleshoot/elasticsearch/red-yellow-cluster-status)
- [Elastic Docs: Cluster allocation API troubleshooting](https://www.elastic.co/docs/troubleshoot/elasticsearch/cluster-allocation-api-examples)
- [Elastic Docs: Capture Elasticsearch diagnostics](https://www.elastic.co/docs/troubleshoot/elasticsearch/diagnostic)
- [Elastic Docs: Elasticsearch REST APIs](https://www.elastic.co/docs/reference/elasticsearch/rest-apis)

An incident is handled well when service recovers, data is verified, evidence is preserved, and preventive action items have accountable owners. Design alerts to specify clear next actions, keep runbooks tied to concrete symptoms, and use drill outcomes to strengthen both system resilience and team response readiness.
