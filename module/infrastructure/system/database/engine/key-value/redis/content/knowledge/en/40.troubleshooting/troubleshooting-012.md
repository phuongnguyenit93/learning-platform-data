# Evidence Collection and Service Recovery Workflow

When Redis runs into an incident, the first objective is restoring necessary functionality while preserving the ability to explain and verify data. A quick restart may quiet symptoms yet erase traces, trigger mass cache misses, or discard in-memory-only data. Conversely, waiting to gather every possible metric before shedding load can prolong impact needlessly.

A strong workflow combines two tracks: gathering minimal evidence to choose the right action while containing growing impact. Only then do you dig deeper, restore data if needed, and confirm the system operates strictly within business contracts.

This lesson applies to standalone Redis, primary/replica with Sentinel, and Redis Cluster, along with Java applications using them. Commands, permissions, and observability must be cross-checked against actual Redis, client, and platform versions. Numbers in illustrative scenarios are not universal thresholds.

## 1. What Counts as "Recovered"?

Distinguish four states:

| State | Meaning | What remains unproven |
| --- | --- | --- |
| Process running | Redis or container is alive | Whether it serves business commands |
| Service responsive | Required commands complete under tested conditions | Whether historical data is intact |
| Data verified | Contents, TTLs, and reconciliation meet criteria | Whether redundancy returned to prior levels |
| Stable operations | Load, replication, persistence, and redundancy match budget | Immunity to every future failure mode |

PING returning PONG only checks one operation over one connection path. It does not prove the account can write, all shards are reachable, a consumer group processes properly, or data recovered adequately.

Workflows require explicit exit criteria, for example:

~~~text
Function: order cache reads/writes from application network.
Service criterion: error rates and latency within function budget.
Data criterion: fixtures and TTLs accurate; source-of-truth reconciles cleanly.
Operational criterion: replication stable, queues no longer growing.
Scope limit: only shards and paths verified during this pass.
~~~

Never use a single word like "healthy" to span all four layers above.

## 2. Pre-Incident Preparation Cuts Guesswork

A runbook should prepare:

- Does Redis hold regenerable cache, sessions, quotas, coordination data, or message-processing state?
- Where lives the authoritative source of truth; what are RTO and RPO per function group?
- Where are topology, endpoints, node IDs, shards, and failure domains managed?
- How are Redis/JVM/client versions, TLS modes, usernames, and secret/CA sources determined?
- Who operates the application, Redis, networking, storage, and managed platform?
- How to pull logs, metrics, traces, and backups under proper permissions.
- Which changes are reversible, rollback limits, and data recovery procedures.
- Business fixtures or checks used to verify post-recovery.

Store baselines across load levels and times of day, not merely one idle snapshot. Baselines answer "is this number abnormal?" and "when did the anomaly start?".

A memory or connection threshold only has meaning tied to config, workload, and infrastructure caps. Two services sharing Redis can exhibit vastly different loads, key sizes, and staleness tolerances.

With managed services, prepare metrics/log access paths and support ticket templates ahead of time. If the platform hides an administrative command, use equivalent platform-provided evidence rather than arbitrarily escalating permissions.

## 3. Incident Handling Loop

~~~mermaid
flowchart TD
    A[Receive signal and scope impact] --> B[Gather minimal evidence]
    B --> C[Pick a testable hypothesis]
    C --> D[Run a small check or targeted change]
    D --> E{Result matches prediction?}
    E -->|No| C
    E -->|Yes| F[Recover via chosen plan]
    F --> G[Verify service, data, and load]
    G --> H{Criteria met?}
    H -->|No| C
    H -->|Yes| I[Hand off and monitor remaining items]
~~~

This is an iterative loop with checkpoints, not a rule forbidding load shedding until root cause is fully known. When blast radius grows, you may pause a background job or roll back an evidence-backed change while continuing collection. Document every action and expected effect so timeline clarity holds.

### Template for Logging an Action

~~~text
UTC timestamp:
Operator:
Instance/node/shard scope:
Pre-change evidence:
Hypothesis:
Exact action:
Expected outcome:
Stop or rollback trigger:
Actual outcome:
Conclusion and remaining unknowns:
~~~

One change coordinator and one shared timeline prevent two teams from concurrently tuning settings under conflicting hypotheses.

## 4. First Minutes: Lock Impact and Gather Minimal Evidence

### 4.1. Ask by Function, Not Just by Component

Instead of "is Redis down?", establish:

| Question | Useful details example |
| --- | --- |
| What do users experience? | Checkout failures, lost sessions, stale lists |
| Which operations fail? | Writes only, blocking commands only, all GETs, or one key group |
| What is the blast radius? | One Java instance, one network zone, one shard, or system-wide |
| Since when? | Before/after deploy, secret rotation, failover, reshard, snapshot |
| What is the root error? | NOAUTH, OOM, CLUSTERDOWN, PKIX, pool wait timeout |
| What data class does Redis hold? | Droppable cache vs. deduplication state |

Dropping traffic can make error ratios look better even while features stay broken. Record request volume, success rate, latency, and fallback behavior together.

### 4.2. Minimal Evidence Kit

Prioritize preserving before evidence-wiping changes:

~~~text
- Incident ID and UTC timestamp
- Symptom, affected function, and scope
- Representative root error/trace with sensitive data masked
- Endpoint, topology, app/client/Redis versions
- Config, secret, and CA versions; never record secret values
- App and Redis metric snapshots from the same time window
- Redis logs and infra events near onset
- Recent deployment/operational changes
~~~

If Redis stops responding, record which checks failed, from where, and for how long. Never hammer an overloaded node with endless diagnostic loops. Gather evidence from existing monitoring, replicas, or platform metrics while noting source differences.

## 5. Take Purposeful, Bounded Redis Snapshots

### 5.1. Connect to the Right Endpoint with Authorized Accounts

Example opening a CLI session to a TLS endpoint:

~~~powershell
redis-cli -h cache.example.internal -p 6379 --tls --cacert C:\redis-certs\ca.pem --user ops-observe --askpass
~~~

With Redis Cluster, use Cluster mode when testing data commands needing redirects; when reading a single node's state, record the exact queried node. Observation accounts may differ from application accounts, so their success does not verify application permissions.

Never paste passwords into URIs shared in reports. Endpoint, port, TLS, and secret prompts must fit the environment; do not assume identical ports across deployments.

### 5.2. Pick INFO Sections Serving Your Hypothesis

In CLI, a starting snapshot set can include:

~~~text
INFO server
INFO clients
INFO memory
INFO stats
INFO persistence
INFO replication
~~~

When classifying by command/error, add:

~~~text
INFO commandstats
INFO errorstats
~~~

INFO exposes numerous sections with version-dependent fields. Use it to record server, client, memory, stats, persistence, and replication states; cross-check field definitions with [INFO](https://redis.io/docs/latest/commands/info/).

You do not need every section polled aggressively. Ask first: do we suspect rising connections, memory pressure, broken persistence, or interrupted replication? One small targeted bundle beats dozens of un-timestamped dumps.

### 5.3. Separate Gauges from Cumulative Counters

| Metric type | Examples | Interpretation |
| --- | --- | --- |
| Point-in-time gauge | Connected clients, current memory used | Compare against baseline and limits at that moment |
| Cumulative counter | Total connections received, evicted keys, error counts | Compute windowed deltas |
| State | Role, replication state, persistence status | Read alongside transition logs and topology |
| Latency distribution | App-side p50/p95/p99 | Compare against request volume and operation types |

Example from two snapshots of the same process:

~~~text
T0: total_connections_received = 100000
T1: total_connections_received = 106000
Window = 60 seconds

Observed connection creation rate = (106000 - 100000) / 60
                                  = 100 connections/second
~~~

The figure 106,000 alone does not mean 106,000 open connections. If counters reset or the process changed, never subtract across that boundary. Record run ID, uptime, and reset events to spot discontinuities.

Likewise, hit/miss ratios must be windowed with non-zero denominators. Redis-side lookup counters also do not necessarily equal application-tier "cache hit rate" due to differing command usage and cache tiers.

## 6. SLOWLOG, Latency, and Client List: Bounded Evidence

### 6.1. SLOWLOG Measures Redis-Side Execution Time

~~~text
SLOWLOG GET 16
~~~

SLOWLOG records commands exceeding the configured execution threshold. That duration excludes full client I/O transit. Thus, an empty SLOWLOG does not rule out slow networks, pool waits, blocked client event loops, or queuing before Redis executes commands. See [SLOWLOG GET](https://redis.io/docs/latest/commands/slowlog-get/).

Entry capacity is capped and old logs get overwritten. Record timestamp, entry ID, and active threshold if accessible under permissions. Never run `SLOWLOG RESET` before saving evidence.

Output can expose key names, arguments, and client info. Mask unneeded details when sharing; never assume it is payload-free by default.

### 6.2. Latency Monitor Logs Only Threshold-Meeting Events

~~~text
LATENCY LATEST
~~~

Returns latest latency spikes for recorded events. Match timestamps and event names to the incident. See [LATENCY LATEST](https://redis.io/docs/latest/commands/latency-latest/).

Latency monitoring relies on a threshold that may be disabled by default. Empty output does not prove zero spikes. Changing the threshold is a configuration mutation requiring purpose and bounds, not a harmless read. See [Redis latency monitoring](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/).

Events tied to fork, AOF, or processing cycles suggest investigation tracks. Correlate with infra logs and metrics; one concurrent event does not automatically explain the application's entire p99.

### 6.3. CLIENT LIST Needs Appropriate Scope

CLIENT LIST surfaces open connections, connection age, states, and buffer fields. It carries cost proportional to connection count and output can be huge. Version-dependent type or ID filters help narrow once clues exist. See [CLIENT LIST](https://redis.io/docs/latest/commands/client-list/).

Client addresses behind NAT can represent multiple instances. App-supplied client names are merely labels, not trustworthy identities. Cross-check with deployment metadata and instance metrics.

### 6.4. Never Use MONITOR as a Default Step

MONITOR streams real-time commands with substantial operational cost and exposes command data. Use only for specific questions under controlled scope and short duration when lighter tools fall short. See [MONITOR](https://redis.io/docs/latest/commands/monitor/).

Similarly, avoid dumping all keys/values to "preserve evidence". Diagnostic collection does not mean copying business datasets.

## 7. Inspect Targeted Data Instead of Full Scans

When a suspect key is known and metadata reads are authorized:

~~~text
TYPE "checkout:{order-7001}:state"
PTTL "checkout:{order-7001}:state"
MEMORY USAGE "checkout:{order-7001}:state" SAMPLES 5
~~~

PTTL returns remaining TTL in milliseconds; since Redis 2.8, `-1` means key exists with no expiration and `-2` means key does not exist. Never read all negatives as "expired". See [PTTL](https://redis.io/docs/latest/commands/pttl/).

MEMORY USAGE estimates key footprint; for nested structures, sample counts trade accuracy for work. Avoid running `SAMPLES 0` across huge keys while under heavy load. See [MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/).

When needing to find a key group, SCAN splits work via cursor yet still carries total cost and never yields a consistent snapshot. COUNT is a work hint, not a guarantee of element count or latency per call. See [SCAN](https://redis.io/docs/latest/commands/scan/).

In Cluster, scanning one node does not cover the entire keyspace; client APIs may offer multi-node scanning. Record tools and scopes to avoid concluding "key absent" from a single shard.

Even read-only commands consume CPU, network, and output buffers. Cap sample sizes, key counts, and durations; stop once hypotheses are separated.

## 8. Connect Redis Evidence to Java Applications and Infrastructure

User-perceived latency can comprise many segments:

~~~text
Application request duration
  = app resource/queue wait
  + connection borrow wait if pooled
  + client/codec processing
  + network and TLS if used
  + Redis wait and execution
  + response transfer/decoding
  + remaining business work
~~~

This is a measurement decomposition, not a formula to sum percentiles directly. Never add each layer's p99 and call it total p99, because different requests populate each percentile.

### What to Preserve from Java

| Evidence | Question answered |
| --- | --- |
| Full exception cause chain | Pool timeout, DNS, TCP, TLS, or real Redis error? |
| App/client versions and effective config | Did client lifecycle, secrets, endpoints, or timeouts change? |
| Per-step trace/timing | Was time lost before or after sending the command? |
| Pool/queue/in-flight metrics | Is there resource contention or backpressure? |
| JVM GC, threads, and event loop | Are pauses or blocked I/O threads occurring? |
| Target endpoint/node when present | Is only one shard or discovered node affected? |

Never log all command arguments just to get traces. Log command names, feature groups, and bounded scope tags; avoid full keys or user IDs as high-cardinality metric labels.

### What to Cross-Check from Infrastructure

Per-core CPU and quotas, memory limits/RSS, OOM events, disk space/inodes, I/O latency, packet errors, restarts, and volume changes can all matter. Multi-core systems with modest total CPU can still bottleneck on one main execution thread.

Redis latency sources span slow commands, fork, paging, and AOF/disk I/O. Use these categories as investigation tracks rather than concluding from overall CPU alone. See [Diagnosing latency issues](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/).

## 9. From Observations to Falsifiable Hypotheses

Separate four statement types:

~~~text
Observation:
  04:12–04:14 UTC, new instances show rising connection-wait errors.

Hypothesis:
  The new deploy creates/closes clients per request, causing connection churn.

Prediction:
  Only new instances exhibit abnormal client/connection creation rates;
  rolling back a small group will drop that metric and matching errors.

Conclusion:
  Recorded only after checking the prediction against real results.
~~~

An investigation table:

| Hypothesis | Supporting evidence | Falsifying evidence | Next check |
| --- | --- | --- | --- |
| Redis executes commands slowly | SLOWLOG/events match timing and commands | Client waits long before sending; Redis shows no matching load | Separate client vs. server timing |
| Network to one shard fails | Timeouts tied to that endpoint from same source | Same path stable with equivalent config | Test directly from app runtime |
| New secret not loaded | New connections report WRONGPASS post-rotation | Secret version matches and new logins succeed on that instance | Inspect refresh mechanism |
| Memory rejects writes | OOM replies with matching memory metrics/config | Actual error is NOPERM or different keyspace | Capture root error and memory snapshot |
| Persistence fails on storage | Storage/I/O logs match write status | Filesystem healthy yet path/permissions wrong | Inspect paths and storage events |

Never treat "happened after deploy" as sufficient proof that the deploy caused the fault. Yet when impact is high and rollback is low-risk by design, temporal correlation plus technical signs can justify rollback as a controlled recovery step.

Record unknowns openly. "Not yet isolated between network and TLS" is far more useful than baseless certainty.

## 10. Choose Mitigation and Recovery Actions

Every action must specify scope, expected result, and rollback triggers. Never pick an action simply because it feels easy.

| Action | When justified | What to verify |
| --- | --- | --- |
| Shed load / pause background tasks | Non-essential traffic degrades primary functions | Queues preserved, catch-up path exists |
| Roll back an app change | Evidence points to new release and old artifact remains compatible | Secret/schema/codec and written data compatibility |
| Fix connection/secret/CA config | Wrong effective config confirmed | New connections succeed with application identity |
| Fix networking/endpoints | Specific path has failure evidence | Client, peer, and required replication paths all work |
| Switch primary / failover | Eligible replica and topology conditions hold | Post-switch roles, data, clients, and redundancy |
| Restore backup | Live copies lack sufficient data | Recovery point, TTLs, loss window, and reconciliation |
| Rebuild cache | Authoritative source exists and refill rate is bounded | Refill load will not topple source of truth |

### Actions Whose Real Effects Must Be Understood

- Restarting can clear a process state yet cannot fix ACLs, advertised endpoints, or lost quorum.
- Raising timeouts can reduce observed timeout counts while extending user waits and holding resources longer.
- Growing pools can raise connection load or concurrent commands without speeding up slow commands.
- Flushing caches can trigger stampedes; deleting coordination data alters business state.
- Disabling persistence or coverage guards can let commands pass while altering safety/service contracts.
- Aggressive retries can slow systems further and duplicate uncertain write effects.

When multiple teams collaborate, log every mutation before/after with timestamps. If a change worsens metrics or misses expected results within bounds, stop and revert per plan; avoid piling unrelated tweaks on top.

## 11. Data Recovery Differs from Process Recovery

RDB captures point-in-time snapshots while AOF logs operations for reconstruction; loss exposure depends on settings and actual state. Starting cleanly from a file does not prove that file holds the required business checkpoint. See [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

A data recovery path needs:

1. **Identify sources.** Surviving primaries/replicas, RDB/AOF sets, or backups, mapped to exact nodes/shards.
2. **Preserve originals.** Work on recovery copies to keep retry and comparison options intact.
3. **Restore in isolation.** Block consumers/automations that might emit business side effects during verification.
4. **Verify data.** Sample keys, structures, TTLs, checkpoints, and reconciliation against authoritative sources.
5. **Introduce into target topology deliberately.** Never mix roles or metadata across unrelated nodes arbitrarily.
6. **Reopen traffic by scope.** Monitor reads/writes, replication, and load post-recovery.

Never run AOF repair/truncation directly against the sole live copy just to make Redis boot. Discarded tails represent a recovery-point shift requiring evidence and reconciliation.

### TTLs and Processing State Need Separate Checks

A key missing after restore may have legitimately expired by wall-clock time. Do not assume the file was corrupted. Conversely, keys missing TTLs after flawed reconstruction can outlive contracts.

With Streams, "messages still exist" does not mean business side effects have not run. Inspect consumer groups, pending entries, and replay strategies. For dedup keys, losing records can allow side effects to run twice. Verify against application contracts.

With Cluster, full slot coverage does not guarantee full data inside each slot. With replication, an elected primary does not guarantee all writes acknowledged by the old primary reached it.

## 12. Verify Post-Change Using Real Application Paths

### 12.1. Layered Verification

| Layer | Example criteria |
| --- | --- |
| Connectivity | DNS/TCP/TLS/AUTH verified from application network |
| Permissions | Application account performs exact commands and key scopes |
| Topology | Paths to needed primaries/shards/replicas work |
| Data | Values, types, and TTLs match fixtures/reconciliation |
| Performance | Errors, latency, throughput, and queues fit observed load |
| Redundancy | Replication/catch-up and persistence reach expected state |
| Business | End-to-end user functions finish, not just endpoint status codes |

Testing fresh connections is vital after secret, CA, or failover changes. Long-lived existing connections can mask broken new-connection configuration.

### 12.2. Write Fixtures Require Clear Bounds

If a write check is permitted, use a dedicated key with a unique ID and short TTL rather than borrowing live business keys:

~~~text
SET "ops:probe:{probe-unique-id}:value" "probe-unique-value" NX PX 60000
GET "ops:probe:{probe-unique-id}:value"
PTTL "ops:probe:{probe-unique-id}:value"
~~~

Proceed reading as a freshly created fixture only when SET returns OK; if NX declines to create, pick another ID instead of overwriting. Verify the distinct value and remaining TTL. TTL automates cleanup; probe frequency must stay low enough to fit load budgets.

Fixtures verify only that specific path and operation. If the probe account differs from the application account, application ACLs remain unverified. Testing one slot leaves other shards unverified.

Never wrap probes in infinite retries and declare success when one finally passes. Record failures and completion times to reflect true service quality.

### 12.3. Observe After Reopening Traffic

A successful canary under light load is insufficient for full workload. Ramp by designed cohorts or percentages while monitoring queues and authoritative data sources. Cold caches, reconnects, and replication catch-up create distinct load waves.

Pick observation windows matching the original fault. Idle bugs need idle/reconnect coverage; shard bugs need full shard coverage; rotation fixes need new connections. Never apply a generic "wait five minutes" rule to close every incident type.

## 13. End-to-End Scenario: Post-Deploy Timeouts with No Slow Redis Commands

### Initial Timeline

~~~text
04:00 UTC: new Java release rolled out to a subset of instances.
04:04 UTC: timeouts and resource-wait times rise.
04:06 UTC: Redis sees surging new connections; CPU/disk show no matching spike.
04:07 UTC: SLOWLOG shows no commands matching app-side slowness.
~~~

Do not immediately conclude "Redis is fine because SLOWLOG is empty". What is proven is merely that command execution duration lacks evidence explaining the full symptom.

### Evidence Collected

- Compare new vs. old instances serving identical functions and load.
- Two-point snapshots of total connections received alongside open connections.
- Traces breaking out resource wait, connection creation, and command wait.
- Config versions and client lifecycle in the new release.
- Redis/TLS logs and network events in the same window.

Evidence shows the new instances instantiate clients/connections per request instead of sharing application-scoped resources as designed. Prove this via code/config and per-instance metrics, not global counters alone.

### Recovery and Verification

The team rolls back a subset of new instances under a compatible procedure. Expected outcome: client/connection creation rate and wait times drop on that subset while throughput recovers. If errors only drop because traffic dried up, the criterion is unmet.

Once the prediction holds, expand rollback or deploy a lifecycle fix per plan. Verify fresh connections, live traffic, and queues, retaining the timeline as evidence.

### Proper Conclusion

~~~text
Confirmed:
  Client lifecycle in the new release caused connection churn and resource waits
  across the inspected instances.

Mitigation:
  Rolled back to a compatible artifact.

Follow-up:
  Fix resource lifecycle, add metrics, and load-test request paths.

Do not overgeneralize:
  Empty SLOWLOG does not prove all forms of Redis latency are absent.
~~~

## 14. Two Scenarios Requiring Different Tracks

### Writes Rejected Alongside Storage Errors

If write failures align with persistence/I/O logs and full volumes or unwritable paths, fix permissions/paths/capacity at the root cause and verify persistence. Merely disabling write protection to let requests pass alters data risk without fixing storage.

Preserve RDB/AOF files and error evidence before cleaning up. Separate disposable temporary files from live data files or active manifests; never delete by guesswork during an incident.

### Cluster Failing to Serve Part of the Keyspace

If errors cluster by slot or report CLUSTERDOWN, pull topology from involved nodes and inspect peer/client paths. Raising timeouts or restarting applications creates neither slot owners, quorum, nor data copies.

Recovery must build from surviving nodes/replicas/backups. Afterward, verify per-shard data, application routing, and redundancy rather than stopping at `cluster_state` or PING.

## 15. Post-Incident Handoff Package

A concise yet verifiable report should include:

~~~text
1. Impact:
   affected features, user scope, duration, degradation level.

2. Timeline:
   changes, first signal, decisions, and recovery milestones.

3. Evidence:
   sources, nodes/instances, timestamps, scopes, and observation limits.

4. Root cause:
   confirmed findings, contributing factors, remaining unknowns.

5. Mitigations:
   specific changes, rationale, before/after results.

6. Data:
   recovery points, reconciliation, known or undetermined data loss.

7. Current state:
   service, data, redundancy, temporary settings, and ongoing monitoring.

8. Next actions:
   owners, completion criteria, and verification methods.
~~~

Evidence links should point to preserved artifacts under proper permissions with source manifests and timestamps. When artifact immutability matters, record hashes of frozen snapshots; hashes do not replace knowing provenance and scope.

Avoid vague action items like "improve monitoring". Write concretely: add per-instance pool-wait metrics, alert on abnormal client creation rates, or drill losing a primary whose replica sits in another domain. Every item needs observable verification.

Temporary workarounds require owners and removal triggers. If serving resumed with reduced replicas or pending data reconciliation, hand off that exact status transparently.

## 16. Practice Building a Usable Runbook

Pick a lab application with real Redis and isolated fixtures. Prepare baselines, logs, and a reversible fault such as misconfiguring an endpoint on one test instance or inducing client-side resource waits.

Produce these deliverables:

1. Function description and recovery criteria.
2. Minimal evidence kit with timestamps and sources.
3. Two hypotheses plus one discriminating test separating them.
4. One recovery action with stop/rollback triggers.
5. Verification results using application paths and fixtures.
6. A brief report separating facts, inferences, and unknowns.

You do not need irreversible data corruption to practice the workflow. The value lies in using evidence to pick actions and prove outcomes.

Self-check questions:

- Why does a restart clearing errors not prove the root cause was addressed?
- What does an empty SLOWLOG rule out, and what does it fail to rule out?
- When deriving rates from INFO, how do you handle counter resets or process restarts?
- Why does PING from an ops account fail to verify application write features?
- When can cache fallbacks overload authoritative data sources?
- How does a post-write timeout differ from a pre-send auth error regarding outcome certainty?
- What evidence is needed to state post-restore data is complete within verified bounds?
- What must reports record if service returned yet redundancy remains degraded?

High-quality recovery is an explainable outcome: impact dropped through targeted changes, features were verified on real paths, and remaining data bounds are documented explicitly. An evidence-collection workflow achieves this without turning every incident into random trial and error.