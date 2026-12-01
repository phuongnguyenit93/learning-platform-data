# Environment Configuration, Parameters, and Controlled Change Management

A NoSQL cluster can run stably for months and then suffer an outage after a seemingly minor change: raising the application's connection count overloads the database; lowering a timeout triggers a flood of SDK retries; enabling a compaction parameter without realizing it only takes effect after a node restart; or accidentally applying a staging configuration to production. With multiple hosts, regions, services, and hundreds of parameters, changing configuration becomes a problem of **correctness, availability, and risk governance**, not merely editing a YAML file.

This lesson belongs to the **Cluster Operations** chapter of the **Database No SQL** module, guiding you through designing per-environment configurations, classifying parameters, versioning, controlled rollouts, and verifying outcomes. These practices are framed around distributed NoSQL systems: replica sets, shards, partitions, consistency levels, cache/storage engines, managed databases, and applications accessing clusters via drivers.

> **Core Principle:** Every configuration change needs a **goal**, **impact scope**, **safety limits**, **accountable owner**, **rollout/rollback plan**, and **post-change measured evidence**. The effective configuration on a running server can differ from what sits in Git; verify both.

Parameters and values in examples are **illustrative for learning only** and must never be copied directly to production. Parameter names, hot-reload support, restart requirements, rolling updates, consistency, and admin APIs vary by engine, version, and topology. In real operations, consult the documentation for your exact version and verify cluster preconditions.

## 1. What Is Environment Configuration?

**Configuration** is the set of values governing how an application or database behaves without necessarily changing source code:

- Endpoints/seed nodes, database/cluster names, topology, and region.
- Connection counts, timeouts, retries, concurrency, and pool limits.
- Cache sizes, memory limits, and compaction/flush/tombstone policies.
- Replication, consistency, and write concern/read preference where applicable.
- Authentication, TLS/mTLS, permissions, key references, and network policies.
- Logging, metrics, tracing sampling, and auditing.
- Retention, TTL, backups, snapshots/restores, and CDC.
- Feature flags and rollout rates.
- Quotas, rate limits, maintenance jobs, and capacity budgets.

An **environment** is a set of resources and deployment policies serving a distinct purpose—such as local, development, test, staging, production, or disaster recovery (DR). An environment is never just `ENV=prod`. Environments differ in **permissions**, **networking**, **resilience**, **data**, **scale**, **SLOs**, and **change procedures**.

A production config is bad even if it is "syntactically valid" when it exceeds the memory budget or breaks quorum preconditions.

## 2. Configuration Layers in a NoSQL System

An API accessing NoSQL typically spans at least these layers:

| Layer | Contents | Example |
|---|---|---|
| Application | Business flags, pagination, overall timeout | `checkout.requestDeadlineMs` |
| Driver/SDK | Connection pool, retries, read/write policies | `maxConnections`, `requestTimeout` |
| Database | Storage engine, memory, compaction, replication | Cache, replica/member settings |
| Cluster/topology | Node roles, rack/AZ, sharding, routing | Replica placement, seeds/discovery |
| Infrastructure | CPU/memory/disk/network, process/container | Resource limits, storage class |
| Security | Identities, certs, policies, KMS refs | TLS, service accounts, permissions |
| Data/pipeline | TTL, CDC, index mappings, data retention | Backup frequency, consumer lag |
| Operations | Metrics, log levels, alert/rate limits | Slow query sampling, job concurrency |

A driver-layer change can create server-side impact; a container memory change can OOM the cache engine even when DB config did not change. **Evaluate configuration across the end-to-end path, not file by file.**

## 3. Desired State, Observed State, and Effective State

Three critical states:

1. **Desired state**: the intended configuration, reviewed and stored in the management system.
2. **Deployed/observed state**: the artifact/file/ConfigMap/parameter group currently attached to the workload.
3. **Effective runtime state**: the values actively applied by the running process or cluster.

Example:

~~~text
Git desired:
  maxConnections = 50

ConfigMap deployed:
  maxConnections = 50

Running JVM:
  maxConnections = 20 (started before the config was updated)
~~~

This is **configuration drift or pending reload**. Therefore, merging to Git does not prove a change has taken effect. You need a way to read or verify **effective config** via admin APIs, controlled startup logs, runtime metrics, or provider-reported state.

Conversely, an operator editing production directly to 100 while Git still says 50 can cause the next deployment to unexpectedly revert the value to 50.

## 4. Configuration Values Are Never Arbitrary

Parameters carry constraints:

- **Type**: integer, duration, boolean, enum, URL, list.
- **Range**: non-negative TTL, valid pool size, minimum rate limit.
- **Unit**: ms vs s; bytes vs MiB.
- **Dependency**: total memory budget cannot exceed container limits.
- **Compatibility**: parameter names or semantics may change across versions.
- **Scope**: per-request, per-client, per-node, per-cluster, per-tenant.
- **Lifecycle**: dynamic reload, process restart, rolling restart, cluster migration.
- **Security**: public config value vs secret reference.
- **Invariants**: quorum, replica placement, unverified backup state.

For example, a timeout of `200` without units leaves unclear whether it means 200 ms or 200 s, and retries can push total duration past the request budget. **A configuration system must record type, unit, default, and scope.**

## 5. Configuration Differs from Feature Flags and Business Data

| Category | Purpose | Managed by | Example |
|---|---|---|---|
| Static deployment config | Bound to deployment/process lifecycle | Platform/ops | DB endpoint, memory limit |
| Dynamic runtime config | Modifiable while running if supported | Ops/automation | Rate limit |
| Feature flag | Controlled adjustment of app flows | Product/engineering | Enable new read model |
| Business reference data | Domain data with versions/owners | Domain team | Tax tables, shipping regions |
| Secret | Credential/key needing dedicated protection | Security/platform | DB password, API token |
| Schema/index definition | Describes data and access paths | DBA/engineering | Index keys, TTL index |
| Infrastructure as Code | Desired topology/infra | Platform/SRE | Cluster capacity, network |

Separate these categories so a feature-flag UI does not become a place to swap credentials, nor a business table an uncontrolled cluster-tuning panel.

## 6. Configuration Inventory: Know Where Parameters Live and Who Owns Them

A **configuration inventory** should record:

| Field | Purpose |
|---|---|
| Name/key | Canonical parameter name |
| Layer/component | App, driver, node, cluster, infra |
| Owner | Accountable team |
| Type/unit/default | Prevents unit mistakes and guesswork |
| Allowed values/range | Validity checks |
| Effective scope | Node, cluster, tenant, request |
| Change method | Git/IaC/API/console/secret rotation |
| Application mode | Hot reload, restart, rolling, migration |
| Dependencies | Related parameters/resources |
| Security classification | Public/internal/secret |
| Risk tier | Impacts data, quorum, or SLOs? |
| Evidence source | How to verify effective config |
| Rollback approach | Logical/infra/data reversal |
| Last-reviewed | Age of assumptions |

The inventory need not be a single manual spreadsheet; it can combine schema validation, IaC, an internal catalog, and runtime discovery. The key is **no "ownerless parameters" affecting production**.

## 7. Classifying Changes by Blast Radius

| Tier | Characteristics | Example | Typical controls |
|---|---|---|---|
| Low | UI/debug only, easily reversible | Time-bounded log level increase | Review/monitor |
| Medium | Potential localized performance impact | Driver pool limit on one canary | Canary, metrics, rollback |
| High | Impacts multiple services/nodes | Compaction settings, global cache size | Change plan, maintenance window |
| Very high | Can impact data, security, or cluster availability | Replication layout, cert rotation, destructive index/data migration | Approval, backups, recovery rehearsal |

Never assign risk tier by parameter name alone. Raising logging from `INFO` to `DEBUG` can be high risk if it floods disk I/O or exposes PII. An "application-only flag" can still route all requests onto an expensive full scan.

**Blast radius** covers affected nodes, tenants, requests, regions, data, and privileges if the change goes wrong.

## 8. Why Staging Must Resemble Production Without Copying Everything

Staging is useful when it matches production on **critical semantics**:

- Compatible engine and driver versions.
- Topology and replication class close to what is being tested.
- TLS/authentication and policy shape.
- Schemas, indexes, and partition keys.
- Default feature flags and config loading mechanisms.
- Query and update patterns.
- Memory/disk/network boundaries at an appropriate ratio.
- Monitoring/alerts and rollback mechanisms.

However, staging should never copy raw production secrets or unmasked PII. It may also be smaller and have different traffic, so **passing staging does not prove production will behave identically under load or failure**.

A practical distinction is **functional parity** (semantics) vs **capacity parity** (scale/load). Never accept "tested in staging" for a 10 TB compaction change when staging holds only 1 GB of data.

## 9. Environment Differences Matrix

Example:

| Attribute | Local | Test/Staging | Production | DR |
|---|---|---|---|---|
| Dataset | Small synthetic | Anonymized/representative | Controlled real data | Replicated/backup |
| Authentication | Limited dev accounts | Mirrors prod policies | Least privilege + audited | Dedicated recovery identity |
| Database endpoints | Local/emulator | Staging cluster | Production cluster | DR endpoint |
| Replication | May be simplified | Matches test target | Per availability contract | Per RPO/RTO |
| TLS | Matches test boundary | Enabled/validated | Mandatory per policy | Mandatory per policy |
| Backups | Per use case | Restore drills | Per verified policy | Restore/failover plan |
| Quotas | Small | Sufficient for target load test | From capacity plan | From recovery plan |
| Debug logs | May be verbose | Limited | Redacted, rate-limited | Per incident policy |
| Change approval | Developer | Engineering review | Controlled approval | Incident/recovery workflow |

Never use the production DB as a development sandbox for convenience: it endangers data and makes test jobs compete for production resources.

## 10. Configuration Precedence Rules

An application can load config from multiple sources:

~~~text
1. Built-in defaults
2. Versioned base config
3. Environment-specific overlay
4. Deployment parameters
5. Secret references
6. Runtime overrides / operator settings
~~~

This is an **illustrative order**, not a universal precedence rule across all frameworks. Know the exact precedence of your Java/Spring setup, CLI flags, containers, cloud parameter groups, or database engine.

Common pitfalls:

- An environment variable accidentally overrides a config file.
- A CLI flag retains an old value even though Git changed.
- The secrets manager returns a different version than expected.
- Node A reloads while Node B keeps the old value.
- Defaults change after a driver or DB version upgrade.
- An operator override lasts only until the next restart.

Emit a safe startup record of **config name, hash/version, and applied status**—without ever logging raw secrets.

## 11. Configuration as Code and GitOps: Versioning, Review, Traceability

A logical structure:

~~~text
config/
  base/
    order-api.yaml
    db-client.yaml
  environments/
    dev/
      overrides.yaml
    staging/
      overrides.yaml
    production/
      overrides.yaml
  schemas/
    app-config.schema.json
  policies/
    allowed-parameters.yml
~~~

Benefits:

- Full change history: who proposed/approved, and why.
- Clear old→new diffs.
- Automated validation of types, units, and policies.
- Reproducible desired state.
- Clean commit-based rollbacks for reversible changes.
- Eliminates "secret config living only on an operator's laptop."

Limitations:

- Git is **not a place for plaintext secrets**.
- Merging does not mean deployment succeeded or effective config changed.
- Some changes involve data migrations or quorum and cannot be rolled back by reverting a commit.
- Config drift can still occur via console hotfixes.
- Approval in Git does not replace production monitoring.

## 12. Secrets Must Have a Separate Lifecycle from Regular Parameters

Sensitive values include passwords, tokens, private keys, client certificates, and encryption credentials.

Avoid:

~~~yaml
database:
  password: "production-secret-here"
~~~

Use an **authorized secret reference** via the appropriate mechanism:

~~~yaml
database:
  endpoint: "orders-db.internal.example"
  credentials:
    source: "managed-secret-reference"
    reference: "orders-api/prod/db-auth"
~~~

This YAML is conceptual; key names and resolution mechanisms are not standardized across all applications.

Secret management requires defining:

- Who can read, modify, rotate, and revoke secrets.
- Expiration and versioning.
- Runtime refresh mechanisms while processes are running.
- Overlap windows when two credentials are simultaneously valid.
- Logging/auditing without printing secrets.
- Compromise response and break-glass procedures.
- Ensuring DR/backups have the matching decryption keys.
- Never exposing tokens in command-line arguments, crash dumps, or metric labels.

**Secret rotation is a production change** that can drop connections or break authentication; use canaries, monitor auth failures, and prepare explicit rollback/recovery steps.

## 13. Schema Validation: Catch Errors Before Production

Invalid configurations should be blocked **before** starting services or altering the database:

- Nonexistent or misspelled keys.
- Durations missing units.
- Numbers outside allowed ranges.
- Parameters incompatible with the current engine version.
- Conflicting limits: max heap plus off-heap exceeding container memory.
- TLS enabled without valid trust material.
- Retry attempts × request timeout exceeding the business deadline.
- A production endpoint wired into staging.
- Duplicate or contradictory settings across CLI, env, and files.
- Settings violating security, retention, or replication policies.

Example file **for practice exercises**:

~~~yaml
service:
  name: order-api
  environment: staging
database:
  clusterRef: orders-staging
  connectTimeout: 2s
  requestTimeout: 700ms
  maxPoolConnections: 40
resilience:
  maxAttempts: 2
  totalDeadline: 1200ms
observability:
  slowOperationThreshold: 400ms
~~~

Policy validation can verify `maxPoolConnections` is a positive integer, `environment` is in the allowed enum, `totalDeadline` fits within the request budget, and `clusterRef` matches `environment`. **Do not assume this snippet is valid syntax for a specific framework**; it illustrates constraints to enforce in real configs.

## 14. Static, Dynamic, and Rolling-Change Parameters

Classification:

| Type | Characteristics | Verification method |
|---|---|---|
| **Static/startup** | Read when the process starts | Check deployment/restart and runtime settings |
| **Dynamic/hot-reload** | Modifiable while running | Runtime introspection, metrics, audit |
| **Node-local** | Affects a single node | Inspect each node; do not infer from cluster averages |
| **Cluster-wide** | Requires coordination/agreement across topology | Inspect all members and consensus/control plane |
| **Persistent** | Value survives restarts per engine | Compare state after restart |
| **Ephemeral override** | May be lost on restart/redeploy | Document lifetime and mechanism |
| **Data-coupled** | May require migration, reindexing, or rebuild | Track data state, not just config state |

A parameter can be both "dynamic" and "cluster-wide," or "node-local" and "persistent." Do not treat the table rows as mutually exclusive buckets.

### 14.1. Never Guess Hot-Reload Behavior

Updating a mounted file in a container does not mean the application reloaded it. Some frameworks watch files; others read only at startup. Some cloud DB parameter groups flag parameters requiring a reboot; others apply immediately yet manifest side effects later.

Before changing a parameter, verify: **update mechanism, connection impact, restart requirement, and runtime signal proving the new value is active**.

## 15. Timeout Budgets Across Application, Driver, and Database

A typical stack layers multiple timeouts:

~~~text
Client HTTP deadline
  -> API request budget
      -> service queue/acquire
          -> DB driver request timeout
              -> network and server execution
      -> retries/backoff
  -> response serialization
~~~

If the API deadline is 900 ms while the SDK allows 3 attempts × 800 ms plus two backoffs, workers may keep executing work after the client has already abandoned the request (depending on cancellation semantics), creating wasted load.

A hypothetical budget:

~~~text
Total HTTP budget:           1000 ms
Auth/validation:              100 ms
DB pool + attempts + retry:   650 ms
Serialization/downstream:     150 ms
Reserved margin:             100 ms
~~~

Do not blindly sum abstract worst-case numbers assuming every protocol finishes cleanly at 1,000 ms; network jitter, cancellation, and failover alter actual timings. The goal is a **bounded, observable end-to-end budget**, rather than uncoordinated timers producing runaway tail latency.

### 15.1. Idempotency When Changing Retry Configuration

A timed-out write may already have committed. Raising retries from 1 to 5 without a stable business ID / idempotency key can create duplicate charges or orders. A purely SDK-side config tweak can break business invariants.

For conditional conflicts, retries are valid only if business rules allow them. Under throttling, use jittered backoff and a retry budget—never enable unlimited retries to "boost availability."

## 16. Connection Pools and Total Cluster Pressure

An API runs 12 pods, each with up to 60 connections:

\[
C_{\mathrm{potential}}=12\times60=720.
\]

If autoscaling expands to 36 pods:

\[
C_{\mathrm{potential}}=36\times60=2160.
\]

Not all of those connections are active simultaneously, yet they represent a **potential ceiling** that can exceed resource budgets. Increasing pool size can relieve local wait times while pushing the DB into queueing and saturation.

When tuning pools:

- Compare pod/instance counts against server-side connection limits.
- Measure pool acquire p95/p99, active/idle counts, and waiting requests.
- Check for slow connection holds, long transactions, or connection leaks.
- Enforce concurrency caps at the API/job layer.
- Monitor network/TLS handshakes and connection churn.
- Verify driver multiplexing/pooling semantics for your exact version.

**Pool size is not an independent throughput knob.** Capacity budgets must jointly consider workload replicas and database topology.

## 17. Consistency, Replication, and Durability Are High-Risk Changes

Consistency, read-preference, and write-concern settings affect more than latency; they can alter **data visibility guarantees and fault tolerance**.

Examples by engine:

- MongoDB: read concern, write concern, read preference, and replica set topology.
- Cassandra/ScyllaDB: consistency levels and keyspace replication strategy/RF.
- DynamoDB: strongly consistent reads where supported, eventual reads, and Global Table semantics.
- Redis: persistence, replication, and failover settings if used as a durable state store.
- Search/read models: refresh intervals, replicas, and index update visibility (usually distinct from transactional sources).

A change meant "to make requests faster" can switch from fresh reads to stale reads or weaken write acknowledgments. Before approving, answer:

1. Which business invariants must be preserved?
2. Are read-your-writes, monotonic reads, or conditional updates required?
3. When a replica fails, do quorum/failover conditions still hold?
4. When a write ACK succeeds, what is durably persisted per the engine?
5. Does this change increase unknown write outcomes?
6. Would rolling back require data reconciliation?

**Never weaken consistency just to fix p99** if the business operation requires stronger guarantees.

## 18. Replication Factor and Placement: Not Just Changing One Number

In a NoSQL cluster, replication factor (RF) and rack/AZ placement affect:

- Copies available when a node or zone fails.
- Write/read quorum under the engine's model.
- Storage capacity and replication network traffic.
- Recovery, rebalancing, and streaming duration.
- Partition placement and hot-spot skew.
- Cost and maintenance windows.

Suppose policy requires surviving an AZ loss. Raising RF while stacking replicas in the same AZ **fails that goal**. Changing RF or placement may require streaming/repair, not just a metadata update.

Rolling updates must ensure **available replicas still meet consistency requirements** while a member is under maintenance. Compute fault tolerance from the actual topology rather than applying a generic formula across all engines.

## 19. Cache, Memory, and Disk: Resource Budgets Must Be Calculated Together

Example NoSQL engine inside a 16 GiB container:

~~~text
Application/DB heap:           8 GiB
Off-heap/direct memory:        2 GiB
Thread stacks/native overhead: 1 GiB
OS page cache and buffers:     3 GiB
Safety margin:                 2 GiB
Total:                        16 GiB
~~~

This is an **illustrative allocation**, not a mandatory memory layout. Different engines rely on `mmap`, OS page cache, or block caches differently. Raising cache from 3 to 8 GiB without budgeting off-heap, native, and compaction memory can trigger OOM kills or heavy swap/reclaim.

Memory parameter changes require:

- Measuring RSS, working set, heap, and off-heap usage beforehand.
- Preserving headroom for peak workloads.
- Checking process and cgroup/container limits.
- Monitoring GC pauses, allocations, and page faults.
- Monitoring cache hit/eviction rates and disk read pressure.
- Testing cold-cache behavior after restarts and failovers.
- Confirming whether shrinking cache takes effect live or needs a restart.

Similarly, compaction, index builds, and backups can consume more disk I/O than foreground traffic; storage budgets must include background maintenance.

## 20. Retention, TTL, CDC, and Backups Have Data Consequences

These changes can produce irreversible effects:

- Shortening TTL causes premature data deletion.
- Shortening event/CDC retention drops history for lagging consumers.
- Changing backup policies can create RPO gaps.
- Changing compaction/tombstone settings can raise recovery cost or read amplification.
- Disabling audit logs loses forensic evidence.
- Rotating snapshot/backup encryption keys carelessly can break restores.
- Shortening search/report retention deletes active reports.

**Rolling back a config change does not restore deleted data.** If TTL drops from 30 days to 2 days and records expire and get purged, setting TTL back to 30 days will not bring them back. You need valid backups/restores/replays—or explicit policy acceptance of the loss.

Data-coupled changes require a **dedicated data migration/recovery plan**, not just a commit revert.

## 21. Schema and Index Config Changes Can Generate Heavy Workloads

Adding an index, changing a partition key, enabling a TTL index, or editing a search mapping can:

- Scan the entire dataset to build.
- Increase write amplification.
- Generate heavy disk and network traffic.
- Alter execution plans for existing queries.
- Cause blocking, queueing, or failover interference.
- Break reader/writer compatibility during rolling upgrades.
- Require backfills, reindexing, or read-model rebuilds.

Treat a **schema/index change** as having a data phase and a traffic phase: first deploy compatible readers/writers, run a throttled build/backfill, verify results, and then switch queries. "Index created successfully" does not prove p99 meets SLO or that readers are safe from schema mismatches.

## 22. Human Error Prevention: Guard Against Wrong Environments

Common mistakes:

- Using a production connection string inside a staging job.
- Running a CLI whose context points to the wrong cluster.
- Running a script with a wildcard instead of a tenant scope.
- Executing a command across all nodes instead of one canary.
- Exporting real data to an unauthorized local folder.
- Temporarily disabling audit/TLS and forgetting to re-enable it.
- Opening a `0.0.0.0/0` firewall rule "just to debug."
- Leaving temporary admin credentials without expiration.

Controls:

- Environment isolation via separate accounts, projects, networks, and identities.
- Clearly displaying target environment, cluster ID, and region before execution.
- IaC policy guardrails that reject prohibited configs.
- Temporary access with TTL and automatic revocation.
- Privileged changes routed through JIT/approval workflows where appropriate.
- Scripts enforcing explicit scope, dry-run mode, and safety bounds.
- Auditing action, actor, diff, change ticket, and timestamp.

**A confirmation prompt does not replace authorization or scope checks.** A syntactically valid command can still hit the wrong cluster if context is unverified.

## 23. Change Management: Request, Approval, Execution, and Verification

A controlled change typically transitions through these stages:

~~~mermaid
flowchart TD
    P["Proposed: goal and scope"] --> R["Review: impact/dependencies"]
    R --> A{"Approved?"}
    A -->|No| H["Revise / reject"]
    A -->|Yes| V["Validate staging/policy"]
    V --> C["Canary / small scope"]
    C --> G{"Guardrails met?"}
    G -->|No| B["Pause / rollback / mitigate"]
    G -->|Yes| W["Rolling/full rollout"]
    W --> O["Observe and verify"]
    O --> D["Document effective state"]
~~~

Steps can be automated, but they need **audit trails and stop gates**. A minimal change request includes:

- **What:** which parameter, old→new values, and node/tenant/region scope.
- **Why:** problem/SLI to improve and hypothesis.
- **Risk:** availability, durability, consistency, security, and cost.
- **When:** schedule, expected traffic, and maintenance window.
- **How:** commands/automation and rollout order.
- **Verify:** metrics, probes, and acceptance criteria.
- **Stop:** which guardrails trigger pause/rollback.
- **Recovery:** rollback, restore, rebuild, or failover plan.
- **Owner:** executor, approver, and incident contact.

Emergency changes may expedite approval per policy, yet still require recording rationale, safety controls, and post-change review.

## 24. An Illustrative Change Proposal

Suppose you lower driver max pool size from 120 to 60 to protect the NoSQL backend during autoscaling:

~~~yaml
changeId: CHG-2026-0114-01
service: order-api
environment: production
target: database-driver-client
parameter: maxPoolConnections
from: 120
to: 60
scope:
  initial: 1-canary-instance
  next: 10-percent-traffic
  final: all-order-api-instances
reason: reduce-source-connection-pressure
owner: backend-platform
risk: medium
expected:
  - source-connections-not-increasing
  - api-p99-within-slo
guardrails:
  - pool-acquire-p99-within-approved-threshold
  - no-error-budget-burn-regression
rollback:
  - restore-previous-config-version
  - progressive-redeploy
evidence:
  - runtime-effective-config
  - canary-vs-control-dashboards
~~~

This YAML is only a **change-description template**, not an executable tool config. If shrinking the pool increases wait times, halt the canary; if the server stays overloaded, the culprit may be queries or retries rather than pool size alone.

## 25. Diffs Are Not Enough: Understand Dependency Chains

One change can trigger a cascade:

~~~text
Increase app replicas
 -> multiply total driver connections
 -> increase concurrent DB reads
 -> increase source queue/disk/network pressure
 -> increase timeout/retries
 -> increase p99
~~~

Or:

~~~text
Reduce CDC retention
 -> consumer backlog may exceed shorter retention
 -> missing historical events
 -> search/report rebuild becomes incomplete
~~~

Review table:

| Change | Dependencies | Risks to evaluate |
|---|---|---|
| Driver pool | Pod replicas, DB connection limit | Pool wait / source saturation |
| Retry/timeout | HTTP deadline, idempotency, throttle budget | Retry storms / duplicates |
| Cache/heap | Cgroup memory, native/OS page cache | OOM / GC / disk misses |
| Replica factor/placement | AZ/rack topology, quorum, streaming | Availability / recovery |
| TTL/CDC retention | Consumer lag, archives, backups | Data loss / unrecoverable gaps |
| Index build | Data size, disk headroom, write amplification | Tail latency / disk space |
| TLS/cert rotation | Client trust stores, overlap | Authentication outage |
| Engine upgrade | Mixed-version and format compatibility | Rolling availability |

Reviews should include people who understand **the data store, clients, and operational constraints**. Checking YAML syntax alone is not enough.

## 26. Canary Rollout: Change a Small Scope First

A canary can be one application pod, a slice of traffic, a bounded region, or a topology-chosen node—never "pick a random primary/leader and restart it."

Procedure:

1. Capture a baseline for the same operations, traffic mix, and time window.
2. Keep an unchanged control group where feasible.
3. Choose a small yet representative scope.
4. Monitor p95/p99, errors, retries, pool waits, and correctness.
5. Watch server-side resources and replica health too.
6. Define sufficient sample sizes and observation windows before concluding.
7. Expand if healthy; halt/revert if any guardrail trips.

Zero errors over one minute proves nothing if issues only surface at peak load, during compaction, on node failover, or upon TTL expiry.

## 27. Rolling Updates: Node Order Affects Quorum

A rolling change flow:

~~~text
Precheck quorum, replicas and disk/network health
  -> drain/coordinate node A
  -> apply config/restart A if required
  -> wait A healthy and caught up
  -> verify reads/writes/replica state
  -> proceed node B
  -> ...
  -> verify all members and effective config
~~~

Verify per engine and topology:

- When one member is offline, do enough replicas/quorum remain to serve traffic?
- Is a controlled primary step-down / leader handoff required?
- How many members in a rack/AZ can undergo maintenance at once?
- How long does a returning node take to resync and warm caches?
- Are mixed configs/versions compatible mid-rollout?
- Must you wait for replica lag, repair, or streaming to finish?
- Is there an explicit disruption budget / redundancy contract?
- Which criteria force stopping before touching the next node?

**A rolling update does not guarantee zero downtime** if the topology lacks spare redundancy or read/write policies require missing quorum.

## 28. Change Budgets: Do Not Change Everything at Once

If you simultaneously upgrade the driver, alter read preference, raise pool size, start an index build, and enable compression, attributing a post-deploy p99 spike becomes guesswork—and rolling back becomes far riskier.

A sound policy: **make one significant risky change per failure domain at a time**, unless changes are tightly coupled and reviewed together. Small changes can be bundled only if each part's impact and rollback remain clear.

Change freezes may be needed during peak seasons, paired with an approved emergency-exception path. Never turn process into a barrier that blocks fixing an active incident.

## 29. Maintenance Windows: Low Traffic Does Not Mean Safe

A low-request hour is not necessarily a low-work hour:

- Backups/snapshots often run overnight.
- Compaction, repair, and TTL cleanup can spike disk I/O.
- CDC replays/backfills may be draining backlogs.
- ETL/batch analytics may be scanning the source.
- Region A may be quiet while Region B is at peak on a shared cluster.
- Flash sales or external events can shift normal cycles.

Before deploying, inspect **live load**, scheduled jobs, node health, replica lag, and failover readiness. A maintenance window must be long enough for canary, rollout, resync, verification, **and rollback** if needed—not just running one command.

## 30. Production Change Preflight

Operational checks:

1. Change request, owner, approval, and schedule are valid.
2. Target cluster, region, environment, and node roles are verified.
3. Current desired, observed, and effective configs are recorded.
4. Syntax, types, ranges, and schemas are validated.
5. Version compatibility and hot-reload/restart semantics are clear.
6. Quorum/replica health, lag, and disk/memory headroom meet thresholds.
7. Source CPU/I/O/network, app pools/queues, and retries are at normal baseline.
8. Backups/snapshots and restore prerequisites match the risk tier.
9. No conflicting unplanned maintenance jobs are running.
10. Dashboards, probes, alerts, and incident contacts are ready.
11. Canary scope, rollout order, and stop thresholds are explicit.
12. Recovery commands/runbooks are prepared and permissions verified.
13. JIT admin access and auditing are ready.
14. A contingency plan exists if a node fails to return or catch-up stalls.

Not every item applies to low-risk tweaks; for cluster changes affecting data or quorum, **preflight matters more than speed of parameter edits**.

## 31. Guardrails: Criteria to Proceed and to Stop

| Signal | What it protects | Typical policy |
|---|---|---|
| API error-budget burn | End users | Halt if burn spikes past threshold |
| Read/write p95/p99 | Tail latency | Compare against SLO and control group |
| DB throttling/rejections | Capacity | Pause if sustained |
| Replica lag / CDC age | Freshness / recovery | Do not restart next member until caught up |
| Quorum / member health | Availability | Halt if cluster becomes degraded |
| Memory / GC / OOM | Runtime stability | Halt if safety budget exceeded |
| Disk free / I/O queue | Storage | Halt index/builds if pressure climbs |
| Pool wait / retry amplification | Client load | Halt if queues/retries climb |
| Business invariants | Correctness | Halt if duplicates/oversells/unknown outcomes climb |
| Security / auth failures | Access & secrets | Halt on TLS/auth/audit regressions |

**Never use generic defaults like "70% CPU" or "200 ms p99" as universal production thresholds.** Derive thresholds from baselines, SLOs, and risk budgets, using proper sample counts, windows, and hysteresis so noise does not flap policies.

## 32. Rollback: Easy for Config, Not Always for Data

| Change type | How to revert | Limitations |
|---|---|---|
| App flag/timeout | Revert config, redeploy | Must verify processes pick up old value |
| Driver pool | Restore setting, controlled restart | Connection churn / cold start |
| Static DB parameter | Change and restart per topology | Quorum / replica health |
| Index/schema | Backfill/rebuild or switch schema path | Not all operations are reversible |
| Reduced TTL/retention | Restore/replay if data was lost | Source history may be gone |
| Replica placement | Data streaming/migration | Disk/network load and time |
| TLS/key rotation | Adjust trust/keys during overlap | Compromise may force immediate revocation |
| Engine upgrade | Per upgrade/downgrade support | Storage format may be irreversible |

A rollback plan must specify **trigger conditions, steps, expected effective state, owner, verification time, and fallback if rollback fails**.

**`git revert` does not bring back data purged by TTL.** Data-coupled changes need their own recovery plan.

## 33. Roll Forward and Repair When Rollback Is Unsafe

Common scenarios:

- Storage files have already been written in a newer engine format.
- A schema migration deleted or altered field meanings.
- TTL has already purged records.
- Old keys were revoked after a compromise.
- CDC log retention dropped part of the history.
- Business writes have already committed under the new application version.

In these cases, you may need to **roll forward** with a compatibility patch, data reconciliation/rebuild, or backup restore per RPO/RTO and policy rather than forcing an old binary to run.

Classify changes before deployment as **reversible config**, **reversible with data repair**, or **potentially irreversible**. A runtime flag does not magically make a data migration reversible.

## 34. Post-Change Verification: Prove the Change Actually Works

After deployment, never stop at "exit code 0" or "pod Running."

Steps:

1. Read back the effective runtime config across all targets in scope.
2. Check node, replica, quorum, and leader state.
3. Verify authentication/TLS and client connections.
4. Run synthetic reads/writes matching permissions and consistency contracts.
5. Compare p50/p95/p99, errors, retries, and pool waits against baseline.
6. Compare CPU/disk/memory/network and hot-partition signals.
7. Watch for background tasks, compaction, or repair triggered by the change.
8. Verify business outcomes, data freshness, and replication lag.
9. Confirm the audit log recorded the change, actor, and timestamp.
10. Compare observed state to desired state and archive evidence.
11. Monitor long enough to catch delayed side effects.
12. Update the change record to succeeded, rolled back, or partial with rationale.

**A healthy pod does not mean efficient queries; an online replica does not mean caught-up data; a deployed config does not mean an effective config.**

## 35. Configuration Drift: Detect and Reconcile Safely

**Drift** happens when observed or effective config diverges from desired state.

Sources of drift:

- Hotfixes applied via cloud console or DB admin commands.
- A node restarting with a stale local config file.
- Manual CLI overrides never committed back to Git.
- Provider changing service defaults after an upgrade.
- Wrong parameter group attached to a cluster.
- Secret rotation updating only a subset of clients.
- ConfigMap updated without reloading the service.
- Old DR/region environments missing new policies.

Handling flow:

~~~text
Inventory desired state
  -> observe deployed/runtime state
  -> compute safe diff (redact secrets)
  -> classify intended temporary override vs unexpected drift
  -> alert/approval if risk high
  -> reconcile in controlled rollout
  -> verify effective state
~~~

Never blindly "force all nodes back to Git" if Git is missing an intentional emergency hotfix; reconcile ownership and preserve audit trails first. For security-critical drift (disabled auth, public endpoint), emergency containment may be required per policy.

## 36. MongoDB: Replica Set and Sharding Configuration

MongoDB layers to review together:

- Driver URI, read preference, retries, pool size, and timeouts.
- Authentication/TLS, permissions, and cluster member identities.
- Replica set membership, elections, priorities, and sync status.
- Read/write concerns per the business contract.
- WiredTiger/cache/storage settings supported by the version.
- Sharding, routing, balancer, and chunk migrations.
- Index builds, query plans, and profiler/logging.
- Oplog, change streams, and backups/restores.

Lowering request timeout can cause queries hitting a distant-AZ secondary to retry repeatedly, driving up source QPS. Measure **logical calls vs physical attempts**, pool acquire time, server selection, p99, and replication lag.

### 36.1. Rolling Member Restarts Must Protect Quorum

~~~text
Precheck:
  healthy members, replication caught up, enough voting capacity

Canary:
  select node by role/topology
  apply supported setting and restart if required
  wait for healthy state and sync completion

Continue:
  one safe member at a time
  handle primary step-down/election explicitly if needed
  stop if cluster becomes degraded
~~~

This is a **logical procedure**, not verbatim commands for every MongoDB version. In particular, never restart multiple voting members simultaneously when read/write operations depend on majority availability.

**Changing read/write concern is not just latency tuning**; it alters durability and consistency. Validate business invariants before accepting.

## 37. Cassandra / ScyllaDB: Nodes, Keyspaces, and Topology

Parameter groups to model:

- Seeds/discovery, rack/DC metadata.
- Replication strategy and factor (RF) per keyspace.
- CQL consistency levels and token-aware driver routing.
- Memtables, commitlogs, SSTables, compaction, and repair.
- Read/write concurrency and backpressure.
- Client-to-node and node-to-node TLS/auth.
- Engine-specific memory/GC/runtime settings.
- Tombstone thresholds, TTL, and partition sizes.
- Streaming, rebalance, and repair network capacity.

**Cassandra and ScyllaDB do not share identical server parameters or hot-reload behavior**, even though they share CQL and data-model concepts. Follow guidance for your exact product and version.

Changing RF can require data streaming/repair and affect quorum/consistency. Ask:

1. How many healthy replicas remain in each DC?
2. Which consistency levels do clients use?
3. How many nodes/racks can go offline while still meeting SLOs?
4. How much extra disk and network load will streaming create?
5. Are there pending compactions, repairs, or hot partitions?
6. After raising RF, has data been streamed and verified everywhere?

Seeing a new RF in config **does not prove all replicas yet hold the corresponding data**.

## 38. DynamoDB: Managed API, Capacity, and SDK Settings

In managed NoSQL like DynamoDB, users do not tune OS daemons; instead you control:

- Capacity mode and provisioned capacity / autoscaling where used.
- API/SDK timeouts, retries, and HTTP connection limits.
- Table/GSI/index design and partition key distribution.
- Backup, PITR, and restore policies.
- Streams consumer capacity and retention.
- IAM/KMS, endpoints, and network controls.
- TTL and data expiration contracts.
- Global replication / multi-region semantics if deployed.
- Monitoring throttles, consumed capacity, and error rates.

Spare table-wide capacity does not prove a hot partition can absorb bursts. A change plan should inspect **throttle reasons, key skew, and retry amplification** rather than just raising capacity or retries.

Never invent a "DynamoDB OS cache size" to tune through the SDK; that knob does not exist in a managed service.

## 39. Redis: Memory, Eviction, and Persistence by Role

Redis can serve as a rebuildable cache or as a stateful store requiring durability. The exact same change carries very different risk depending on role.

Key groups:

- `maxmemory`, eviction policy, TTL.
- ACL/TLS, service identities, network access.
- RDB/AOF/persistence semantics per deployment.
- Replication, failover, and client reconnection.
- Network buffers and connected clients.
- Cluster hash slots and hot keys.
- CPU, slow commands, and memory fragmentation.

Example:

~~~text
Before: cache memory near limit, few evictions
Change: lower maxmemory by 20%
Result: more evictions -> source misses spike
        -> NoSQL read QPS rises -> API p99 worsens
~~~

Canaries must track Redis evictions **alongside source DB p99/QPS**, not just Redis memory after the change. If Redis holds non-reconstructible state, eviction or persistence changes can cause data loss.

## 40. Search / Analytics: Refresh, Mappings, and Derived Data

A read model such as Elasticsearch/OpenSearch exposes knobs for:

- Shard/replica layout and routing.
- Indexing/search queues, bulk sizes, and concurrency.
- Refresh/visibility delay.
- Caches, heap, and circuit breakers.
- Index lifecycle, mappings, and analyzers.
- Snapshots, reindexing, and restores.
- Tenant ACLs and source-to-index CDC freshness.

Lowering refresh frequency can boost indexing throughput while making new documents visible later. Adding replicas increases storage and network indexing work during sync.

**Never use an eventually consistent search index as the authority for stock or payment decisions.** Derived-data SLOs must include freshness, not just query latency.

## 41. Kubernetes: ConfigMaps, Secrets, and Runtime Config

A ConfigMap or Secret may be mounted as a file or injected as environment variables. Processes may not hot-reload when values change.

Illustrative Deployment for a hypothetical app:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      containers:
        - name: api
          image: example.invalid/order-api:v12
          env:
            - name: DB_ENDPOINT
              value: orders-db.internal.example
            - name: DB_SECRET_REF
              value: orders-api/prod/db-auth
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              memory: "1Gi"
~~~

This YAML shows structure only; **it omits logic to resolve `DB_SECRET_REF`, full RBAC, secret injection, and probes**. In production, use real secret management and verify image provenance.

Updating a ConfigMap does not mean the JVM has read the new value. Environment variables are captured at process start; mounted files may update on disk while the application still needs a reload signal. Embed a config version/hash into the Pod template to trigger a controlled rollout, then verify effective config.

## 42. Kubernetes and Quorum: Avoid Simultaneous Restarts

A 3-pod StatefulSet does not guarantee quorum if:

- Pods share a node or AZ.
- External automation restarts too many pods at once.
- Readiness probes check only a TCP port instead of data catch-up.
- Volume detach/attach stalls.
- A pod reports Running before node bootstrapping finishes.
- A PodDisruptionBudget does not cover certain disruption types.

You need topology-aware scheduling, explicit disruption budgets, and **cluster-level replica/quorum health checks before updating the next member**. Pod `Ready` is one signal—not a substitute for NoSQL cluster semantics.

## 43. Infrastructure as Code and Policy as Code

~~~mermaid
flowchart TD
    PR["Config/IaC PR"] --> V["Type/schema validation"]
    V --> S["Security/cost/availability policy"]
    S --> D["Plan/diff"]
    D --> A["Review and approval"]
    A --> E["Apply staging"]
    E --> C["Production canary"]
    C --> M{"SLO guardrails pass?"}
    M -->|Yes| R["Controlled rollout"]
    M -->|No| B["Pause/rollback"]
~~~

Policies can block or require exceptions when:

- A database endpoint is exposed publicly against policy.
- TLS, auth, or auditing is disabled.
- Backup/retention falls below mandatory minimums.
- Production topology lacks fault-domain redundancy.
- Admin permissions are overly broad.
- Memory/disk limits appear infeasible.
- Keys/secrets appear in plaintext in state or logs.

**IaC state can contain secrets and requires encryption, RBAC, and auditing.** Policy as code stops recurring misconfigurations, yet cannot replace load, failover, and correctness testing.

## 44. Auditing Changes: Record Evidence Without Leaking Secrets

A deployment event might look like:

~~~json
{
  "changeId": "CHG-2026-0114-01",
  "environment": "production",
  "component": "order-api",
  "configVersion": "git-a1b2c3d",
  "effective": true,
  "appliedAt": "2026-11-14T10:00:00Z",
  "actorType": "pipeline",
  "result": "SUCCESS",
  "scope": {"region": "region-A", "instances": 12}
}
~~~

Record:

- Executing actor or workload identity.
- Redacted config diff and from→to versions.
- Cluster, region, and tenant scope.
- Approval/ticket reference.
- Preflight, canary, and post-change evidence.
- Application timestamps and any nodes still pending.
- Rollback reasons and incident links.
- Active manual overrides or temporary grants.

Lock down audit log read access, enforce retention, and alert if auditing stops; never log passwords, tokens, or raw connection strings. A successful API command **does not prove asynchronous application has finished**; verify effective runtime state.

## 45. Metrics and Alerts for Change Rollouts

Annotate dashboards with deployment events:

- Config, release, driver, and engine versions.
- Node restarts and elections.
- Index, compaction, repair, and backup jobs.
- Canary step and traffic percentage.
- Feature flags and TLS/secret rotations.
- Autoscaling and capacity changes.

| Group | Metrics to monitor |
|---|---|
| Users | API p95/p99, error-budget burn, business outcomes |
| Driver | Pool wait/active, retry amplification, timeouts |
| NoSQL | Query p99, read/write QPS, hot keys/partitions, throttles |
| Replication | Health, quorum, lag, elections |
| OS/runtime | Per-core CPU, memory/GC, disk I/O, network drops |
| Data | Invariant violations, stale reads, CDC backlog |
| Security | Auth/TLS failures, permission denies, audit pipeline |
| Cost | Capacity consumption, storage, network egress |

A change can improve p50 while worsening p99 or unknown write outcomes. Never declare success just from average latency or "zero errors."

## 46. Client Configuration Rollouts Can Overload the Server

Example:

~~~text
Before:
  10 pods, 30 max connections per pod
  potential client connections = 300

After:
  HPA scales to 40 pods, config max pool = 80
  potential client connections = 3,200
~~~

Not all connections are active simultaneously, yet drivers can trigger reconnect storms, driving up TLS handshakes, server memory, and request queues. If every pod also retries, physical DB attempts surge further.

Controls:

1. Coordinate app scaling and DB capacity plans together.
2. Set global DB concurrency and rate limits appropriately.
3. Bound pool acquire wait time and pending work.
4. Canary changes before rolling out across all pods.
5. Watch per-node connections, retries, and server throttling.
6. Use jitter and staggered rollouts to avoid synchronized reconnects.
7. Separate pools/budgets for foreground vs background jobs where needed.

Do not optimize one tier by pushing all contention onto the next.

## 47. Config Toggles and Circuit Breakers When the DB Is Overloaded

Dynamic levers to shed load in an emergency:

- Throttle report scans or CDC backfills.
- Disable expensive optional read/compute features.
- Lower max concurrent analytics queries.
- Enable circuit breakers / backpressure when the backend is saturated.
- Pause refresh-ahead / cache warm-up jobs.
- Reduce retry budgets while throttled.
- Shift traffic routing toward healthy nodes **if allowed by the consistency/routing contract**.

Every toggle requires:

- Owner, expiration, and audit trail.
- Documented user/business impact.
- Signal confirming toggle state took effect.
- Fallback behavior if the control plane is unreachable.
- Cooldown/hysteresis to avoid oscillation.
- Guarantees that it does not drop durable writes or mask unknown outcomes.

**Feature flags must be tested in both states.** A kill switch never tested in staging cannot be trusted during a live production incident.

## 48. Disaster Recovery: Configuration Must Recover Alongside Data

Data backups alone fail if you cannot also restore:

- Compatible database engine and driver versions.
- Cluster topology, users/roles, and network routes.
- KMS keys and trust stores for backups.
- Secrets and service identity references.
- CDC/connector checkpoints where needed.
- Index and schema definitions.
- Storage class and retention settings.
- Application endpoints and read/write policies.
- Alerting and operational access.

A restore drill should pair **versioned config + data backups in one recovery plan**. If data restores cleanly yet the app points to the old primary or drivers hold stale credentials, the service still fails.

Evaluate RPO/RTO including config dependencies. Store infrastructure configs and required permissions in secure version control, while never committing plaintext private keys to Git.

## 49. Regional Configuration and Multi-Region Deployments

Multi-region adds dimensions to config:

- Primary/secondary endpoints and routing preferences.
- Replica/write propagation or conflict resolution.
- Regional capacity quotas and traffic weights.
- Network latency and egress cost.
- Cross-region certs, identities, and trust.
- Data residency and retention policies.
- Region-specific maintenance windows and dashboards.
- Failover, failback, and read-your-writes semantics.

Identical config across all regions can break when AZ topologies, quotas, or data residency rules differ. Conversely, too many ad-hoc overrides invite drift. Use a **shared base policy + justified regional overrides**.

Changing regional routing requires checking user-visible consistency: writes newly committed in Region A may not yet appear in Region B. Never point DNS or driver read endpoints solely for lower latency when stronger freshness is required.

## 50. Dynamic Parameters vs Per-Tenant Policies

Some systems allow per-tenant rate limits:

~~~text
tenant standard:
  maximum report jobs = 2
tenant enterprise:
  maximum report jobs = 10
~~~

This is a **business/application policy** that may be dynamic, distinct from cluster-wide max connections. When modifying it:

- Check effective limits and burst behavior.
- Enforce fairness so large tenants cannot starve or overload the backend.
- Restrict who can edit tenant policies.
- Audit changes and attach expirations to temporary overrides.
- Ensure tenant overrides cannot exceed hard cluster safety caps.
- Separate tenant metadata from environment secrets.

A misconfigured per-tenant policy can become a security or availability incident even when the database topology is untouched.

## 51. Safety Automation: Auto-Halt Rollouts When Metrics Breach Thresholds

A deployment controller can enforce:

~~~text
for each rollout step:
  apply scoped desired change
  wait until new instances/replicas ready
  check effective config version
  observe SLI and resource metrics for defined window
  if guardrails violated:
      stop rollout
      execute approved rollback or safe pause
      alert incident owner
  else:
      expand to next scope
~~~

This is **policy pseudocode**, not a production-ready controller. Checks should separate:

- Hard safety: lost quorum, excessive write errors, unauthorized access.
- Soft/performance: p99, pool wait, CPU/disk/GC regressions.
- Data: lag, mismatches, or lost CDC checkpoints.
- Confidence: sufficient request volume, adequate window, representative traffic.

Auto-rolling back on a single noisy metric sample can cause rollout/revert flapping. Require evaluation windows, minimum sample volume, hysteresis, and a manual override path.

## 52. Incident Runbook: A New Config Spikes p99

Hypothetical scenario:

~~~text
At 10:00, driver config changed.
API p99:            120ms -> 900ms
Pool acquire p99:    10ms -> 600ms
Pool waiting:         0 -> 350
Server query p99:    20ms -> 24ms
Retry count:       1.0x -> 1.1x
~~~

Investigation:

1. Confirm the config version and rollout timestamp.
2. Compare canary vs control group under matching traffic.
3. Inspect pool max/active/waiting counts and server-side connections.
4. Confirm whether the config is effective or merely deployed.
5. Identify requests holding connections long, slow transactions, or leaks.
6. Assess app concurrency and pool headroom.
7. If guardrails are breached, pause the rollout.
8. Roll back via the plan with a controlled redeploy.
9. Verify pool waits, p99, and server load recover post-rollback.
10. Document root cause in the change record, not just "reverted and fixed."

If server query p99 remains low while pool wait skyrockets, do not blame "slow NoSQL queries." You likely need to tune client pools or reduce upstream contention.

## 53. Incident Runbook: Rolling Restart Breaks Cluster Quorum

Scenario:

~~~text
Cluster starts healthy with multiple replicas.
Node A restarted for config.
Node A has not caught up.
Automation restarts Node B.
Write requests requiring quorum start failing.
Driver retries and client timeouts increase.
~~~

Priority response:

1. **Halt further restarts immediately** and block automation from advancing the rollout.
2. Assess real health, roles, sync lag, and quorum per engine/topology.
3. Protect data: never lower write concern or consistency to force writes through.
4. Identify which node can recover safely using the engine-specific runbook.
5. Throttle retry storms and noncritical background jobs.
6. Flag `UNKNOWN` write outcomes requiring reconciliation.
7. As members recover, wait for sync/repair and verify data/leader state.
8. Verify client topology discovery, pool reconnection, and auth.
9. Run read/write probes matching the consistency contract.
10. Resume rollout only after re-verifying headroom and quorum.
11. Record incident timeline, config version, and rollback/recovery steps.
12. Fix automation so it no longer relies solely on `Pod Running`.

Never reinitialize the cluster, delete replica data, force-reconfigure, or force-failover without following product guidance and confirming which data copy is authoritative.

## 54. Incident Runbook: Unexpected TTL or Retention Reduction

Scenario:

~~~text
Production records expected retention: 30 days
New config applied:            2 days
Expiration starts before issue is noticed
Some records already deleted
CDC consumer had unprocessed backlog
~~~

Response:

1. Pause deletion/retention cleanup jobs wherever safely supported by the product.
2. Confirm effective setting, scope, and time applied.
3. Use audit logs to identify actor/process and change ID.
4. Determine which records/events were lost and the affected time window.
5. Never declare recovery complete simply because TTL was raised back to 30 days.
6. Evaluate valid backups, snapshots, and archives within retention.
7. If consumers lost CDC history, determine the bootstrap/reconciliation path.
8. Prevent replaying records that were legitimately deleted under privacy policies.
9. Perform recovery in an isolated environment first if risk is high.
10. Reconcile counts, versions, and business invariants against the cutoff.
11. Restore production using the approved runbook.
12. Add policy-as-code blocking retention below minimum bounds.

This is a classic **config change with data consequences** that cannot be fixed by a simple key-value rollback.

## 55. Incident Runbook: TLS / DB Secret Rotation Breaks Connections

Credential/cert changes can cause:

- App instances still using old keys.
- Some nodes holding the new trust store while others have not reloaded.
- Certificate chain, SAN, or hostname mismatches.
- Secrets manager holding a new version while processes serve cached values.
- Driver pools keeping existing connections alive until a later restart fails.
- DR regions or backup agents missing updated identities.

Procedure:

1. Scope impact by service, region, node, and credential version.
2. Halt further rollout and preserve still-valid client connections per policy.
3. Inspect TLS handshake and auth failure classes without logging private keys.
4. Check cert chain, trust anchors, hostnames, expirations, and clock sync.
5. Confirm whether old/new credential overlap is permitted; if compromised, immediate revocation may be required.
6. Rotate/redeploy in the exact sequence supported by the service.
7. Probe reads/writes plus backup, CDC, and monitoring connectors.
8. Check secondary service accounts and batch jobs using old credentials.
9. Restore availability without disabling TLS verification or opening public access.
10. Record audit logs, revoke temporary privileges, and update the rotation runbook.

**Never resolve certificate validation errors by disabling certificate checks in production.** Doing so turns an availability incident into a security breach.

## 56. Common Mistakes

| Mistake | Why it is dangerous | Better practice |
|---|---|---|
| "Merged to Git means config is live" | Apps may not have reloaded | Runtime effective-state checks |
| "Valid YAML means safe change" | Can violate SLO, quorum, or data | Policy + staging/canary |
| "Same config in every environment" | Topology, IAM, and data differ | Shared base + scoped overrides |
| "Copy prod secrets to staging" | Leaks privileges and data | Separate identities / synthetic data |
| "Larger pools always raise throughput" | Pushes load onto the DB | Capacity + global concurrency |
| "Shorter timeouts always speed up APIs" | Increases retries and unknown outcomes | End-to-end deadline budgets |
| "More retries improve reliability" | Storms and duplicate side effects | Retry budgets, jitter, idempotency |
| "Restarting one node at a time can't hurt" | Can still break quorum | Topology-aware rolling updates |
| "Pod Running means replica ready" | Replica may still be catching up | DB-level readiness |
| "Raising RF replicates data instantly" | Streaming/repair takes time | Verify physical placement |
| "Consistency level is just a speed knob" | Alters correctness guarantees | Business contract review |
| "Set heap to container limit" | Native/off-heap triggers OOM | Memory headroom |
| "Lower retention, then revert to recover" | Data may already be purged | Restore/replay plan |
| "Index build is a minor config tweak" | Heavy scan and write amplification | Bounded backfill / measure |
| "Staging pass proves production peak" | Data and traffic shapes differ | Representative load + canary |
| "Pick a random pod as canary" | Could be a leader or hot owner | Topology-aware canary selection |
| "Rolling updates guarantee zero downtime" | Quorum/placement may be fragile | Preflight and stop gates |
| "Nighttime deploys are always safe" | Backups/ETL may be saturating I/O | Check actual load |
| "Bundling many knobs saves time" | Hard to attribute or roll back | Controlled change budget |
| "Rollback is always just `git revert`" | Data/state/formats may have changed | Recovery plan |
| "No audit needed for internal SREs" | Breaks traceability and accountability | Change records and logs |
| "Git is convenient for storing secrets" | Plaintext leaks and broad access | Secret managers and references |
| "Auto-overwrite drift without checking" | May wipe out emergency hotfixes | Classify, reconcile, and audit |
| "Managed DBs expose self-hosted OS knobs" | Different API surface | Provider-specific docs |
| "Shrinking cache only affects the cache" | Miss storms hit the backend | End-to-end monitoring |
| "Debug logs only help observability" | Leaks PII, spikes CPU/disk/cost | Redaction, TTL, sampling |
| "Change succeeds when API returns 200" | Async apply may still be pending | Effective state and probes |
| "SLO only tracks average latency" | Hides tail errors and bad data | SLIs by operation/p99/outcome |
| "Lower durability to stop timeouts" | Risks permanent data loss | Preserve business invariants |

## 57. Lab A — Designing a Configuration Matrix

Given three environments—development, staging, and production—and an order API reading MongoDB/DynamoDB or an equivalent NoSQL engine:

1. Identify 12 settings spanning app, driver, DB, OS/network, and security.
2. Classify each value as secret, dynamic, static, or data-coupled.
3. Design base config and environment overrides.
4. Document type, unit, default, allowed range, and owner for every parameter.
5. Define identities and network rules differing across environments.
6. For production, mark parameters requiring elevated approval.
7. Write a policy preventing staging from pointing at production endpoints.
8. Define how secret references enter the app without committing plaintext.
9. Define how to inspect effective runtime config.
10. Propose one drift alert and one reconciliation runbook.

Expected output is an **inventory table with owners, constraints, and evidence**, not just three YAML files with different numbers.

## 58. Lab B — Connection Pools and Autoscaling

Assumptions:

~~~text
Before:
  10 application pods
  max pool 40 connections/pod
  DB recommended operational concurrency budget = 300 active calls

After HPA scaling:
  24 pods
  proposed pool = 80 connections/pod
~~~

Tasks:

1. Compute total potential connections before and after.
2. Distinguish potential connections from active queries.
3. If all pods open connections rapidly, what risks does the server face?
4. Design a canary changing only three pods.
5. Select metrics for driver pool waits, retries, source p99, and throttling.
6. Evaluate whether a request-level concurrency cap is needed.
7. Propose a policy preventing batch reports from exhausting pool checkouts.
8. If pool wait is high while the server sits idle, which hypotheses should you test?
9. If the server is already saturated, should you increase the pool?
10. Write canary stop/rollback triggers and post-rollback verification steps.

A sound plan protects both sides: the app does not stall indefinitely on pools, and the database is not flooded past capacity.

## 59. Lab C — Rolling Restarts and Quorum

A cluster has 3 data-bearing replicas across 3 AZs. The application executes a write class requiring acknowledgments from multiple replicas per policy.

Tasks:

1. List state/health checks needed before touching the first node.
2. Explain why you must not restart 2 nodes simultaneously.
3. Select a canary node considering role/leadership.
4. When the first node comes back up with large replication lag, may you proceed to the next node?
5. Which transient server-selection errors might the driver encounter?
6. What must the retry policy protect?
7. If one AZ is already degraded before the rollout, how should you proceed?
8. Which metrics and probes prove quorum holds?
9. If a node fails to return, how do you preserve availability and open an incident?
10. Describe rollback if the setting requires a restart during peak traffic.

Do not assume a single quorum formula fits every engine; read the specific replica/consensus/read-write policies of your system.

## 60. Lab D — Retention and CDC

A reporting pipeline consumes CDC slowly:

~~~text
Current CDC retention:    72 hours
Oldest unprocessed age:   30 hours
Proposed new retention:   24 hours
Peak consumer outages:    can last 18 hours
Daily backup:             available
~~~

Tasks:

1. Why is cutting retention from 72 hours to 24 hours unsafe given these numbers?
2. How much headroom is needed before even considering a reduction?
3. Does retention alone guarantee replaying all business history?
4. If a consumer misses a log segment, can a snapshot restore a history-based report?
5. Define a policy-as-code condition for minimum retention.
6. Propose a test for pausing consumers and recovering.
7. Once records expire, can rolling back retention bring them back?
8. Under what conditions can backups rebuild a current-state projection?
9. Which monitoring alerts are needed before the oldest event exceeds the window?
10. Given deletion/privacy requirements, what conditions apply to archive replays?

## 61. Lab E — Config Changes with GitOps and Canaries

A team wants to increase database cache heap from 6 to 10 GiB, yet the Pod memory limit is 12 GiB, and the process uses native/off-heap memory plus data pages.

Tasks:

1. Write a change proposal with goal, scope, owner, and risk.
2. Calculate the memory budget including native/off-heap/OS cache.
3. Explain why heap = 10 GiB can still trigger OOM under a 12 GiB limit.
4. Create a validation policy checking config ranges against Pod limits.
5. How would you test in staging with a representative workload?
6. Pick a topology-appropriate canary node.
7. Which GC, RSS, page fault, cache hit, and disk I/O metrics must be watched?
8. If effective config does not change after updating the ConfigMap, what should you check?
9. Set OOM, p99, and replication lag guardrails.
10. Write rollback steps and how to verify runtime reverted.
11. How can a cache change affect source read QPS?
12. Which change audit evidence should be stored?

## 62. Lab F — Admin Accounts and Certificate Rotation

An application runs 15 pods across 2 zones, with drivers using TLS against an old root CA. The team plans to migrate to a new CA.

Tasks:

1. Diagram the client→DB and node→node TLS paths that must stay protected.
2. List app, backup, CDC, reporting, and admin clients using the trust store.
3. Determine whether a trust-overlap window is supported.
4. Sequence trust store and certificate updates per engine version.
5. Design a canary using a subset of app instances.
6. Choose metrics for TLS handshake failures, auth errors, connections, and p99.
7. What risks arise if the DR region is not updated?
8. How does rotation/revocation change if the old key was compromised?
9. Why must you never disable hostname verification to fix an outage?
10. How will you log the audit trail and verify effective credential/cert versions?

A complete plan covers **rarely used connection paths** (backups, DR, admin) as well as the main API.

## 63. Self-Check Checklist Before Closing a Change

A change owner should be able to answer:

| Question | Minimum evidence |
|---|---|
| Did we change the right environment/node/region? | Target identity + inventory |
| Who requested, approved, and executed it? | Change/audit record |
| Was a restart or migration needed? | Engine/version-specific plan |
| Do desired and effective configs match? | Runtime readback/introspection |
| Was cluster/quorum healthy after each step? | Member health/lag |
| Is client behavior still sound? | SLIs, retries, pool wait, auth |
| Is business correctness intact? | Synthetic/real invariant metrics |
| Did any hot partition or throttling appear? | Per-node/partition metrics |
| Were storage/backups/CDC impacted unexpectedly? | Capacity, lag, restore policy |
| Did the canary receive enough traffic/samples? | Comparative dashboard |
| Is rollback/recovery still viable? | Tested runbook, prerequisites |
| Were exceptions and residual risks recorded? | Ticket/owner/due date |

This is an **operational checklist within the lesson**, not an instruction for learners to run Content QA. These checks reflect real production change validation when operating live systems.

## 64. Self-Assessment Questions

1. How do desired, deployed, and effective configs differ?
2. Why does every parameter need a type, unit, scope, and lifecycle?
3. How does runtime config differ from business reference data?
4. What are static, dynamic, cluster-wide, and node-local parameters?
5. Why can't hot reload be assumed simply because a file on disk changed?
6. Which fields belong in a configuration inventory?
7. Why should staging never copy production secrets?
8. How does functional parity differ from capacity parity?
9. How can config precedence cause drift?
10. What does GitOps help with, and what are its limits?
11. Why should plaintext secrets never be stored in an IaC repository?
12. How can secret rotation spike p99 or auth failures?
13. How should API deadlines and driver timeouts be coordinated?
14. How does retry configuration relate to idempotency?
15. Why does raising pool size not guarantee higher throughput?
16. How does HPA scaling pods affect total database connections?
17. How can consistency and durability knobs alter the business contract?
18. How must RF and replica placement be evaluated alongside topology?
19. Why does changing RF not finish when metadata updates?
20. Which memory pools must be budgeted when increasing heap or cache?
21. How do retention/TTL changes differ from reversible configs?
22. Why can schema/index changes amount to data migrations?
23. What approvals and guardrails does a high-blast-radius change require?
24. Under what conditions can a canary be an app pod, a tenant, or a DB member?
25. Does a rolling restart guarantee zero downtime?
26. Why does `Pod Running` not prove the DB is healthy?
27. Which background jobs might be active during a maintenance window?
28. How must distributed-cluster preflight inspect quorum and replication?
29. Should guardrails measure end-user SLIs or only CPU?
30. What rollback/repair plan does a data-coupled change need?
31. Should drift from a console hotfix be overwritten automatically?
32. What risks can changing MongoDB read/write concern introduce?
33. How do Cassandra/ScyllaDB RF and CL relate?
34. Does DynamoDB capacity mode solve every hot partition?
35. Can changing Redis `maxmemory`/eviction impact the NoSQL source?
36. Do search refresh/indexing settings alter data freshness?
37. Do Kubernetes ConfigMap environment variables hot-reload automatically?
38. Does a PDB replace quorum health checks?
39. Can IaC state contain sensitive data?
40. What should a change audit record without exposing secrets?
41. Which metrics indicate a driver change caused a retry storm?
42. Which consistency/endpoint contracts matter during region failover?
43. What is the difference between rollback and roll forward?
44. Why are data backups insufficient without compatible configs and keys?
45. After a bad change, how do you prove the effective state was restored?

## 65. Summary: Configuration Is Part of NoSQL System Correctness

Configuration governs how the application, driver, database, cluster, storage, and operating system work together. A few changed lines can alter quorum, read freshness, connection counts, recoverability, data retention, or security boundaries. Therefore, **configuration management is change management for the entire distributed system**, not just storing files in a repository.

A safe lifecycle:

~~~text
1. Define goals, SLIs, environments, and failure domains.
2. Inventory parameters: type/unit/default/scope/lifecycle/owner.
3. Separate secrets, feature flags, schemas, and runtime config.
4. Store versioned desired state with policy-as-code.
5. Check dependencies, capacity, quorum, and data consequences.
6. Review risks, approvals, rollout/canary, and rollback plans.
7. Run preflight on node health, traffic, backup/CDC, and operator permissions.
8. Apply changes in small scopes; roll across topology safely.
9. Read back effective runtime config, not just Git/deploy status.
10. Monitor p99, errors, retry amplification, replica lag, and disk/CPU.
11. Stop/roll back or roll forward if guardrails trip.
12. Record audit/evidence and reconcile configuration drift.
13. Update runbooks, policies, and post-incident lessons.
~~~

**Core principle:** *A configuration change is truly complete only when the intended targets hold the right effective values, the system preserves its data guarantees and serving availability, and measured evidence plus a recovery path exist in case the initial hypothesis fails.* This is the foundation for operating NoSQL clusters reliably as they grow, span regions, and ship frequent releases.
