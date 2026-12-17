# Capacity Planning and Resolving Cluster Bottlenecks

A **Bitbucket Data Center** cluster can feel sluggish even when application nodes still have spare CPU. Concurrent Git clones can spike Git process CPU and memory; the database can exhaust connections; shared home over NFS can stall on latency or IOPS; the SCM cache can auto-disable when disk space runs low; inter-node networking can trigger Hazelcast timeouts; and CI runners can unleash heavy clone bursts during peak hours.

Consequently, capacity planning must trace the **entire path of a development operation**: developers or CI call Bitbucket through the load balancer, an application node authenticates and spawns Git processes, repositories are read from shared storage or Mesh, the database handles metadata and permissions, caches eliminate repeated work, runners execute builds/tests, and webhooks and integrations receive results. Adding application nodes helps only when the application tier itself is the actual bottleneck.

This lesson teaches how to measure load, classify content volume and Git traffic, forecast growth, allocate resources across components, read JMX/Prometheus metrics, diagnose slowdowns, and choose between workload optimization, scaling up, or scaling out. Content applies to collaborative workflows on Bitbucket: workspaces/projects/repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and team releases.

> **Scope:** Focused on **self-managed Bitbucket Data Center**. Load profile thresholds and example configurations are initial indicators, not sizing guarantees for every version or architecture. Check documentation for your exact version, benchmark on representative workloads, and test in staging before modifying production. Hardware figures in exercises are synthetic data, not procurement specifications.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish capacity planning, performance monitoring, bottleneck diagnosis, and scaling.
2. Quantify workloads from user counts, repositories, pull requests, repo sizes, and Git hosting calls.
3. Separate **content profile** from **traffic profile** to distinguish data-heavy versus traffic-heavy systems.
4. Forecast clone/fetch/push concurrency and parallel CI build bursts.
5. Allocate CPU, RAM, JVM heap, disk IOPS, filesystem capacity, database connections, and network bandwidth to the right components.
6. Explain the roles of application nodes, load balancers, databases, shared home, local caches, Bitbucket Mesh, and search services if present.
7. Monitor CPU, memory, garbage collection, disk, network, database pools, JMX ticket buckets, and request latency.
8. Recognize saturation signatures in CPU, Git processes, NFS, databases, Hazelcast, SCM caches, runners, or plugins.
9. Decide when to optimize CI/caches, scale up a component, or scale out application nodes.
10. Design load tests, N+1 tests, and growth plans complete with alert thresholds, owners, and review cadences.

## 2. Capacity Planning Differs from Simply Adding Hardware

**Capacity planning** answers: given current and projected workloads, how many resources does the system need to satisfy performance and fault-tolerance targets?

**Performance monitoring** answers: how is the system consuming resources over time?

**Bottleneck diagnosis** answers: which component is capping throughput or inflating latency?

**Scaling** is the action of adjusting capacity after identifying the root cause.

A common mistake is seeing slow PR pages and immediately adding RAM to application nodes. Yet if the root cause is an exhausted database connection pool, elevated NFS latency, or a plugin making slow REST calls, adding RAM fixes nothing.

### 2.1. Decision Principles

- Capture baselines before making changes.
- Separate off-peak hours, peak hours, and short bursts.
- Measure layer by layer, not merely aggregate dashboards.
- Correlate latency, throughput, saturation, and error rates.
- Change one controlled variable group at a time to isolate effects.
- Retain headroom for peak hours, rolling maintenance, and losing one node.
- Re-test after changes using a baseline-equivalent workload.
- Never raise ticket limits, thread pools, or connection pools merely to silence alerts.

## 3. Understanding Architecture and Workload Paths

A Data Center deployment may include these components:

~~~mermaid
flowchart TD
    U["Developer / CI clients"]
    LB["Load balancer"]
    A1["Application node 1"]
    A2["Application node 2"]
    AN["Application node N"]
    DB["Shared external database"]
    SH["Shared home / NFS"]
    C1["Local SCM cache node 1"]
    C2["Local SCM cache node 2"]
    M["Bitbucket Mesh (if deployed)"]
    ES["Remote search service (if deployed)"]
    RUN["CI runners"]
    U --> LB
    LB --> A1
    LB --> A2
    LB --> AN
    A1 --> DB
    A2 --> DB
    AN --> DB
    A1 --> SH
    A2 --> SH
    AN --> SH
    A1 --> C1
    A2 --> C2
    A1 --> M
    A2 --> M
    A1 --> ES
    A2 --> ES
    RUN --> LB
~~~

### 3.1. Component Roles and Resource Types

| Component | Work Performed | Resources Typically Monitored |
| --- | --- | --- |
| Load balancer | Distributes HTTP/SSH, sticky sessions, TLS | CPU, connection counts, queues, bandwidth, 4xx/5xx, latency |
| Application nodes | Web/API, permission checks, orchestration, Git processes | CPU, RAM, JVM heap/GC, thread pools, process counts, local disk |
| Git processes | Generates packs for clones/fetches, handles pushes/diffs | CPU, resident memory, process concurrency, disk reads |
| Database | User/project/PR/metadata, transaction and permission data | CPU, RAM, IOPS, query latency, locks, active connections |
| Shared home | Repository data, attachments, avatars, plugin/config data | NFS latency, throughput, IOPS, queue depth, availability |
| Local SCM cache | Stores pre-built packs to serve repeat clones | Disk free, read/write latency, cache hits/evictions |
| Bitbucket Mesh | Serves Git hosting from Mesh nodes when deployed | CPU, RAM/page cache, disk latency, network |
| Search service | Indexing and search queries if remote search deployed | CPU, heap, index size, query latency, disk |
| CI runners | Builds/tests/deployments; triggers clone/fetch bursts | Job concurrency, queues, CPU/RAM, network, workspace disk |
| Webhook consumers | Receive PR/push events and drive automation | Delivery latency, retries, queues, downstream API limits |

### 3.2. Cluster Baseline Prerequisites

In a supported cluster:
- Every application node runs the identical Bitbucket Data Center version.
- Nodes have comparable specs for balanced load distribution.
- Nodes communicate over high-speed LAN with high bandwidth and low latency.
- The database is shared and reachable by all nodes.
- Shared filesystem delivers high I/O performance and is mounted consistently per requirements.
- Load balancer supports HTTP for web, TCP for SSH, and session affinity.
- Clocks/NTP and timezones match across nodes.
- Hazelcast port permits connections strictly from authorized cluster nodes.
- Only the load balancer needs a public URL; database, shared filesystem, and internal nodes need no direct public exposure to developers.

If deploying Mesh or remote search, include them explicitly in diagrams and separate capacity budgets. Never assume adding application nodes scales capacity for the database, NFS, Mesh, or search service.

Source: [Bitbucket Data Center requirements](https://confluence.atlassian.com/bitbucketserver103/bitbucket-data-center-requirements-1822722535.html).

## 4. Measuring Workload: Content Profile and Traffic Profile

Atlassian analyzes Bitbucket scale from two angles:
- **Content profile:** volume of data and metadata managed by the system.
- **Traffic profile:** volume of Git hosting operations served by the system.

An instance with few repositories yet heavy CI cloning can exhibit a large traffic profile. Conversely, an instance holding many aged repositories/PRs with light daily activity can exhibit a large content profile and small traffic profile.

### 4.1. Content Profile

The load profile guide uses three metrics: repository count, active/licensed user count, and pull request count.

The table below shows reference thresholds from Atlassian's guide updated January 26, 2024:

| Profile | Repositories | Active Users | Pull Requests |
| --- | ---: | ---: | ---: |
| Small | Up to 6,200 | Up to 3,000 | Up to 118,000 |
| Medium | 6,200–21,000 | 3,000–10,000 | 118,000–350,000 |
| Large | 21,000–52,000 | 10,000–25,000 | 350,000–850,000 |
| XLarge | Over 52,000 | Over 25,000 | Over 850,000 |

An instance's metrics may span different profile tiers. Do not force everything under a single label and ignore the largest dimension. Record each dimension separately to see whether repositories, users, or PRs are growing fastest.

How to gather:
- Repository count: **Administration → Troubleshooting and Support → System Information**.
- Licensed users: **Administration → Licensing**.
- PR count: use approved stats sources, such as APIs or read-only queries per DBA/Atlassian guidance.

If running database queries, avoid write operations or heavy queries during peak hours. Confirm schema alignment for your running version.

### 4.2. Traffic Profile

Traffic profiles rely on **Git hosting calls per hour**. Atlassian advises enabling JMX and tracking two hosting statistics objects:

~~~text
com.atlassian.bitbucket:name=SshHostingStatistics
com.atlassian.bitbucket:name=HttpHostingStatistics
~~~

Sum SSH and HTTP hosting calls. Measure across a workday, then average across the **8 busiest hours**.

| Profile | Git Hosting Calls per Hour |
| --- | ---: |
| Small | Up to 5,200 |
| Medium | 5,200–14,500 |
| Large | 14,500–32,700 |
| XLarge | Over 32,700 |

These thresholds categorize workload scale; they are not technical caps or fixed hardware prescriptions.

Source: [Bitbucket Data Center load profiles](https://confluence.atlassian.com/enterprise/bitbucket-data-center-load-profiles-962360410.html).

### 4.3. Do Not Count Users Alone

One thousand users logging in daily does not equal one thousand concurrent requests. Also track:
- Peak concurrent active users.
- Clone/fetch/push calls per minute and per hour.
- Concurrent clone/fetch operations.
- Median and percentile repository sizes.
- Count of multi-gigabyte repositories.
- Branch/ref counts on large repos.
- Concurrent open pull requests and diff sizes.
- Builds per hour, parallel stages, and checkouts per build.
- Git LFS traffic and artifact downloads.
- Webhook event rates and downstream processing speed.
- Maintenance tasks: backups, indexing, garbage collection, migrations.

## 5. Establishing Baselines and Forecasting Growth

### 5.1. Minimum Baseline

Collect:
- Per-node CPU usage and separate Java/Git process CPU.
- Available RAM, swap, JVM heap used/max, GC pauses/counts.
- Disk throughput, IOPS, latency, queue depth, and free space.
- NFS latency/throughput and mount errors.
- Network throughput, packet loss, retransmits, and latency.
- Database active/idle connections, query latency, lock waits, CPU, and I/O.
- Request latency p50/p95/p99 and error rates.
- JMX ticket usage/free/timeouts.
- Clone/fetch/push counts and concurrent hosting operations.
- Runner queue depth, job duration, and clone fan-out.
- SCM cache size, free space, evictions, and disabled states.
- Search query/index latency if using remote search.

Record both per-node and cluster-wide totals. Cluster averages can mask a single hot node or a node absorbing disproportionate clone traffic.

### 5.2. Measurement Windows

A useful baseline spans:
1. Normal business hours.
2. Peak hours with heavy developer and CI activity.
3. Bursts such as releases, migrations, or mass clones.
4. Maintenance/backup cycles.
5. Typical workdays and special high-activity days.

Retain historical daily/weekly metrics to spot growth trends. A single point-in-time capture cannot support capacity forecasting.

### 5.3. Scenario-Based Forecasting

| Scenario | Question |
| --- | --- |
| Current | How does the system handle current peak loads? |
| Organic growth | How much will users, repos, PRs, and Git calls grow in 6–12 months? |
| Release peak | Do builds/clones spike sharply during releases? |
| Onboarding | Are bulk repo imports or new teams planned? |
| N+1 | If one application node stops, can remaining nodes carry the load? |
| Maintenance | Do backups, indexing, and garbage collection contend with working hours? |

A simple projection formula can help:

~~~text
Projected load = Current peak load × (1 + growth rate) ^ number of periods
~~~

This is an estimation model. With Git, growing repo sizes and concurrency can scale load non-linearly; validate with load tests.

### 5.4. Headroom and N+1

Never size a cluster so nodes run near 100% on normal days. Reserve headroom for:
- Short traffic bursts.
- Node maintenance or failure.
- Rolling restarts/upgrades.
- Growing CI concurrency.
- Unusually large repos or heavy Git operations.

In an N+1 test, drain one node from the load balancer and run representative load across remaining nodes. If latency breaches targets or database/storage hits limits, the cluster lacks adequate spare capacity.

## 6. Sizing Application Nodes: CPU, RAM, and JVM

### 6.1. Clones/Fetches Are Typically the Heaviest Workload

When developers or CI clone a repository, server-side Git builds a pack file of objects needed by the client. This consumes CPU, memory, and disk I/O. Git processes run outside the JVM; hence looking solely at JVM heap misses the memory required by clones.

Factors making clones heavier:
- Large repositories or deep histories.
- Many refs/objects.
- High clone concurrency.
- CI pipelines running parallel stages that each re-clone the repo.
- Low cache hit rates.
- High-latency shared storage.

Atlassian offers rough initial sizing rules for clone workloads:
- Estimate typical concurrent clones.
- Start with roughly **1 CPU per 2 concurrent clone operations**.
- Estimate memory at roughly **1.5 × concurrent clone operations × min(average repository size, 700 MB)**.

This is a very rough starting rule of thumb, not a mandatory production configuration. It does not replace benchmarking against real repositories, Git versions, caches, topologies, and traffic. Specifically, never treat this memory figure as JVM heap RAM; Git processes and OS page cache need RAM too.

### 6.2. Heap Is Not Total RAM

An application node needs RAM for:
- JVM heap.
- JVM native memory, metaspace, thread stacks.
- Forked Git processes.
- Search/plugin processes if co-located per architecture.
- OS page cache.
- Network buffers and filesystem caches.

**Do not assign an oversized JVM `Xmx` simply because the host has abundant RAM.** Excessive heap starves Git processes and OS page cache, slowing clones down.

### 6.3. Heap and Cache Sizing Hints

Atlassian's *Scaling guide 10.2* offers starting thresholds for user cache sizing hints:

| `sizing-hint.cache.users` | Reference Maximum JVM Heap |
| --- | ---: |
| Up to 5,000 | 1 GB |
| 5,000–14,999 | 2 GB |
| 15,000–24,999 | 3 GB |
| 25,000 and above | 4 GB |

These figures are **starting points per that version's docs**, not universal sizing laws. Plugins, cache sizes, app versions, and workloads can demand more. Analyze GC logs and heap metrics before raising `Xmx`.

Two documented sizing hints:
- `sizing-hint.cache.users`
- `sizing-hint.cache.groups`

They size caches for user/group selectors and permission checks, reducing database queries. Raising these values requires evaluating heap and memory budgets; changing properties requires restarts per version docs.

### 6.4. When Does the App Tier Need More CPU/RAM?

Valid grounds include:
- Sustained high app/Git CPU during peak hours.
- Growing clone/fetch queues and ticket waits paired with CPU saturation.
- Git processes starving web/API requests of CPU.
- Low available RAM, swapping, or OOM events.
- Heap/GC metrics proving genuine heap exhaustion.
- N+1 tests failing latency targets.

If CPU sits low while requests crawl, investigate database, NFS, locks, plugins, networking, and external services before scaling up app nodes.

## 7. Database Capacity

The database stores metadata, users/groups, project/repository config, pull request records, and related app data. **Git repository objects reside on the filesystem/Mesh, not in the database.** Multi-gigabyte repos do not automatically bloat the database by matching gigabytes.

### 7.1. Metrics to Measure

- CPU utilization and run queues.
- RAM and cache hit ratios.
- Storage IOPS/latency.
- Active/idle connections.
- Connection pool utilization on each application node.
- Query latency and slow queries.
- Lock waits/deadlocks.
- Transaction durations.
- Replication lag or HA failover metrics if present.
- Database size and growth rate.

Atlassian's *Scaling guide 10.2* cites a rough formula:

~~~text
Estimated database size (MB)
  ≈ 100 + (total Git commits across repositories / 2500)
~~~

Example with 20 repositories averaging 25,000 commits each:

~~~text
100 + (20 × 25,000 / 2,500) = 300 MB
~~~

This is merely an old heuristic to conceptualize metadata footprint. Plugin data, PR history, audit records, user directories, and real usage can enlarge the database. Base production decisions on observed database growth, supported-platform guidance, and DBA sizing.

### 7.2. Connection Pools

Every application node opens connections to the shared database. Adding nodes increases total potential connections.

Verify:
- Pool active/max per node.
- Aggregate connections across the cluster.
- Database `max_connections` and other connected clients.
- Idle connections held unnecessarily long.
- Slow queries holding connections open.
- Connection timeouts and retries.

Sample alert from *Application metrics reference*: active connections exceeding **90% of max pool for 5 minutes**. Treat this as a starting example to tune against your database and usage patterns.

### 7.3. Signs the Database Is the Bottleneck

- App nodes have idle CPU while requests wait on the database.
- Connection pools sit near max with timeouts appearing.
- Slow queries or lock waits spike.
- Transaction latency rises alongside PR/permission/API requests.
- Multiple nodes exhibit symptoms simultaneously.
- Adding application nodes raises DB connection counts without boosting throughput.

Never enlarge connection pools when the database is already CPU/I/O-saturated. Doing so pushes more concurrent queries onto the DB and worsens contention. Fix queries, locks, connection leaks, and DB sizing first.

## 8. Shared Filesystem, Local Disk, and SCM Cache

### 8.1. Shared Home

Bitbucket Data Center uses a shared filesystem for data such as:
- Git repositories depending on storage architecture.
- Attachments and avatars.
- Plugin/configuration data per layout.
- Data shared across application nodes.

Shared filesystems require high throughput and low latency, typically served via NFS in traditional topologies. Per the requirements guide, the filesystem should sit in the same data center on dedicated hardware, accessed over high-speed LAN via identical mount points.

Measure:
- NFS read/write latency.
- IOPS and throughput.
- Queue depth and saturation.
- Retransmits, packet loss, and network latency.
- NFS server CPU/memory/disk.
- Filesystem free space and inode utilization.
- Mount stability and permission consistency.

A filesystem boasting high sequential throughput yet high latency can still slow Git operations because Git performs numerous tiny random accesses.

### 8.2. Local Home and Local Cache

Each application node also maintains local data such as:
- SCM cache.
- Application logs.
- Temporary files.
- Node-local caches and state.

Never assume local caches are shared across nodes. Measure per-node capacity and I/O independently.

### 8.3. SCM Clone Pack Cache

Bitbucket can cache pack files generated for clones at:

~~~text
$BITBUCKET_HOME/caches/scm
~~~

Benefits:
- Repeated clones of the same repository reuse pre-built packs.
- Saves CPU, memory, and I/O spent generating packs.
- Valuable when CI repeatedly clones the same repo within short windows.

Constraints and operations:
- Caches are stored **locally on each Data Center node**, not shared across nodes.
- Uses LRU eviction to reclaim space.
- If free disk space drops below threshold, pack caching can auto-disable until space returns.
- Pack files for **`git fetch` are not cached** per scaling guidance.
- Single-branch clones can generate distinct packs and lower cache hits; full clones often achieve higher pack reuse if workload suits it.

Monitor cache hits/evictions, free disk, and clone latency. Consider dedicating a separate volume to `$BITBUCKET_HOME/caches` so cache growth cannot fill filesystems holding other data/logs, checking version layout and supported config first.

### 8.4. Mesh and Repository Storage

If deploying Bitbucket Mesh:
- Monitor Mesh nodes as a distinct tier.
- Measure CPU, RAM/page cache, random disk read/write, inodes, and networking.
- Account for repository locations and Git hosting traffic in capacity budgets.
- Check Mesh node availability, replica placement, and health per architecture.
- Never apply CPU/RAM specs from one Mesh version to another without checking supported requirements.

The *Requirements guide 10.3* notes Mesh hardware minimums such as 4 CPU/vCPU and 8 GB RAM alongside notes on page cache, filesystems, and inodes. Treat these as version-specific guidelines and re-verify before provisioning.

Source: [Scaling Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver102/scaling-bitbucket-data-center-1791788601.html), [Bitbucket Data Center requirements](https://confluence.atlassian.com/bitbucketserver103/bitbucket-data-center-requirements-1822722535.html).

## 9. Network and Load Balancer

Network latency can impact:
- Application node ↔ database.
- Application node ↔ shared home/NFS.
- Application node ↔ application node (Hazelcast).
- Application node ↔ Mesh/search service.
- Load balancer ↔ application nodes.
- Runner ↔ Bitbucket Git hosting.
- Webhook consumers ↔ downstream applications.

### 9.1. What to Measure

- Round-trip latency across nodes and to the database.
- Bandwidth and packet loss.
- Retransmits and connection resets.
- NFS network throughput.
- Hazelcast heartbeats/operation timeouts.
- Load balancer queues, connection limits, and response times.
- TLS termination CPU if proxies lack sufficient offload.
- Runner network egress and artifact transfers.

### 9.2. Cluster Conditions

- Use high-speed, low-latency LAN across components inside the same data center.
- Synchronize NTP/timezones across nodes.
- Restrict the Hazelcast port strictly to authorized cluster nodes.
- Configure the load balancer in HTTP mode for web and TCP mode for SSH.
- Enable sticky sessions per guidance.
- Verify backend health and traffic distribution.
- Never place databases or shared storage at distant sites if latency rises noticeably.

### 9.3. Signs of Network/Hazelcast Congestion

- `OperationTimeoutException` or unresponsive nodes.
- Rising Hazelcast operation latency.
- Packet loss or retransmits between nodes.
- A node repeatedly leaving/rejoining the cluster.
- PR/web requests slowing across multiple nodes simultaneously.
- Database and CPU look normal while cluster coordination lags.

Inspect firewalls, routing, MTU, congestion, NTP, and NIC settings. Never inflate timeouts to mask network instability without finding the root cause.

## 10. CI, Runners, and Clone Fan-Out

CI typically generates heavier load than human developers because one commit can trigger multiple pipelines, each spawning parallel stages that each clone or fetch the repository.

Example:
- One push triggers 8 pipelines.
- Each pipeline runs 4 parallel stages.
- Each stage clones the repository.
- This creates up to 32 clone operations in one short burst, aside from other concurrent builds.

### 10.1. Measuring CI Workload

Monitor:
- Builds per hour and peak builds per minute.
- Parallel steps per pipeline.
- Concurrent clone/fetch operations.
- Checked-out repository sizes.
- Full clone vs. shallow/single-branch strategies.
- Runner queue depth and job durations.
- Cache hit rates on runners and Bitbucket SCM cache.
- Artifact uploads/downloads.
- Retry storms when jobs fail.

### 10.2. Reducing Clone Fan-Out

- Avoid having multiple stages re-clone the same repo when workspace/artifact sharing suffices.
- Cache dependencies appropriately on runners.
- Stagger scheduled pipelines and mass rebuilds.
- Cap concurrency to match measured server capacity.
- Align clone strategies with workflows and cache behavior.
- Avoid infinite retries when Bitbucket or runners are overloaded.
- Isolate runners and build workloads off application nodes so they do not compete with Bitbucket for CPU/RAM/IO.
- Account for mirror farms/Smart Mirrors if deployed; they maintain separate throttling buckets.

Never blindly shrink clone depth or omit tags if builds/releases rely on full history, tags, or merge-base calculations.

### 10.3. Runner Bottlenecks Differ from Bitbucket Bottlenecks

If job queues grow while Bitbucket clone latency stays normal:
- Check runner capacity, labels, autoscaling, and executors.
- Check Docker daemons, workspace disks, and dependency mirrors.
- Check cloud quotas, network egress, and artifact storage.
- Adding runner capacity clears queues, yet if it spikes concurrent clones excessively, it can shift the bottleneck onto Bitbucket.

Tune **runner concurrency and Bitbucket hosting capacity together**.

## 11. JMX, Prometheus, and Performance Dashboards

Atlassian recommends tracking at minimum:
- CPU.
- Memory.
- Disk I/O on disks storing Bitbucket data/caches.
- Free disk space.
- Network I/O.
- JMX counters.
- Ticket buckets used/free.

Retain historical data to see growth trends and anticipate when hardware or cluster nodes are needed.

### 11.1. Layered Dashboards

| Dashboard | Metrics |
| --- | --- |
| Cluster overview | Request rate, p50/p95/p99 latency, error rate, active users |
| App nodes | CPU, RAM, JVM heap, GC, blocked threads, process counts |
| Git hosting | HTTP/SSH hosting calls, clone/fetch/push, concurrent operations |
| Ticket buckets | Used/free tickets, wait time, timeouts/rejections |
| Database | Active/max connections, query latency, lock waits, CPU, IOPS |
| Shared storage | NFS latency, throughput, IOPS, queue depth, free space |
| Local cache | SCM cache size, free disk, evictions, disabled state |
| Cluster network | Hazelcast latency/timeouts, packet loss, node membership |
| CI runners | Queues, concurrency, job durations, clone times |
| Search/Mesh | Node health, CPU, heap/page cache, storage and query latency |

### 11.2. Sample Metrics and Alerts

Per *Application metrics reference 11.0*, sample alerts can start from:
- Heap usage above 90% for 2 minutes.
- CPU load above 80% for 2 minutes.
- Blocked threads above 10%.
- Database connection pool utilization above 90% of max for 5 minutes.
- Monitoring rises in Full GC.

These are Atlassian sample thresholds to tune against your workload and alert tolerances. A few-second spike differs from sustained saturation.

Example Prometheus query for heap:

~~~promql
100 * (
  jvm_memory_bytes_used{area="heap"}
  /
  jvm_memory_bytes_max{area="heap"}
) > 90
~~~

Example for database connection pool:

~~~promql
100 * (
  com_atlassian_bitbucket_BasicDataSource_NumActive{
    connectionpool="connections"
  }
  /
  com_atlassian_bitbucket_BasicDataSource_MaxTotal{
    connectionpool="connections"
  }
) > 90
~~~

Exact metric domains/names vary by exporter and version. Verify live metric exposition before deploying alerts.

### 11.3. Ticket Buckets and Throttling

Bitbucket uses ticket-based throttling to cap specific request classes independently. Values below come from *Scaling guide 10.2*; verify current version defaults before editing:

| Bucket | Purpose | Default in Guide 10.2 | Meaning When Full |
| --- | --- | --- | --- |
| `scm-command` | UI/REST Git commands like diff, rev-list, merge | 50 tickets, 2-second timeout | Diffs/PR merges can fail fast |
| `scm-hosting` | Clones and fetches | Adaptive 1x–4x CPU, 5-minute timeout | Clones/fetches queue or get rejected |
| `scm-refs` | Ref advertisements and certain push activities | 8x CPU, 1-minute timeout | Git polling/ref checks slow down |
| `git-lfs` | Git LFS large-object requests | 80 tickets, immediate timeout | LFS requests rejected when slots fill |
| `mirror-hosting` | Clones/fetches from Smart Mirrors | 2x CPU, 1-hour timeout | Mirror jobs queue; user hosting retains its own bucket |

Buckets serve distinct goals. For instance, `scm-hosting` primarily caps heavy clones/fetches; `scm-refs` keeps long clones from starving ref advertisements. `git-lfs` protects Tomcat request threads from concurrent large downloads.

**Never raise bucket limits merely because tickets fill up.** Check CPU, RAM, disk, database, network, and ticket hold times. Raising concurrency on saturated hardware degrades latency and spikes error rates.

### 11.4. Application and Plugin Metrics

Useful metrics:
- `cluster.lock.waited.duration`: wait time on database cluster locks; multiple threads contending on one lock can slow the system.
- `web.resource.condition`: time evaluating web resource conditions; slow plugins stall page loads.
- `web.fragment.condition`: time evaluating web fragments.
- `webTemplateRenderer`: time rendering web panels/templates.
- `http.rest.request`: REST request rate and latency.
- `http.sal.request`: SAL HTTP request rate and latency.
- `longRunningTask`: duration of long-running tasks.
- `task`: queue task processing duration.
- `cacheManager.flushAll`: apps flushing entire caches; can trigger system-wide slowdowns.
- `plugin.enabled.counter`/`plugin.disabled.counter`: app enable/disable counts.

If only one endpoint/plugin stalls while core Git hosting runs cleanly, investigate that app before scaling the whole cluster.

Source: [Application metrics reference](https://confluence.atlassian.com/bitbucketserver/application-metrics-reference-1167692899.html), [Scaling Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver102/scaling-bitbucket-data-center-1791788601.html).

## 12. Diagnosing Bottlenecks from Symptoms

| Symptom | Verification Data | Possible Cause | Remediation Direction |
| --- | --- | --- | --- |
| Slow clones, high Git CPU | Git process CPU, clone concurrency, repo size | Heavy pack generation, too many concurrent clones | Cut fan-out, add suitable CPU/RAM, improve caching |
| Slow clones, low CPU, high I/O wait | Disk/NFS latency, IOPS, queue depth | Slow storage or congested shared home | Upgrade storage, reduce latency, check NFS network |
| Slow clones, low cache free | SCM cache free disk, cache state/evictions | Pack cache disabled or thrashing evictions | Expand cache disk reasonably, monitor hit rate |
| Slow UI/PRs, DB pool near max | Active/max connections, query latency, locks | Database saturation or long-held queries | Investigate queries/locks, DB CPU/IO, pool sizing |
| Slow UI, high app CPU | Thread dumps, heap, blocked threads, plugin metrics | App/plugin code, render conditions, request contention | Pinpoint plugin/endpoint, profile, contact vendor support |
| Heap climbs steadily, Full GC | Heap usage, GC logs | Heap pressure, oversized caches, leaks/plugins | Analyze GC, take heap dumps per procedure, tune carefully |
| One node slower than peers | Per-node CPU, disk, network, request share | Heterogeneous node, local cache/disk, or LB skew | Check hardware, routing, sticky sessions, node health |
| Multiple nodes time out together | DB, NFS, Hazelcast, network | Shared dependency or cluster network | Inspect shared dependencies before adding nodes |
| Slow PR diffs, fast clones | `scm-command` tickets, Git diff latency, ref counts | Diff/rev-list load or command throttling | Inspect repo refs, command bucket, web/plugins |
| Slow pushes/polls, normal clones | `scm-refs`, ref advertisement latency | Heavy CI polling or huge ref counts | Reduce polling, adjust CI triggers and refs |
| Slow LFS downloads impacting UI | `git-lfs` tickets, Tomcat threads, network | Concurrent LFS downloads | Offload traffic, check LFS storage/network and thread pressure |
| High CI queues, Bitbucket healthy | Runner queues, job capacity, runner CPU | Runner tier undersized | Scale runners and manage clone concurrency |
| Fast runner jobs, slow Bitbucket | Hosting calls, clone fan-out, SCM ticket usage | CI Git traffic exceeding server capacity | Stagger jobs, cut duplicate clones, capacity test |
| Hazelcast operation timeouts | Node latency, packet loss, firewalls, CPU/GC | Cluster network or JVM pauses | Check LAN, clocks, GC, and firewalls |
| Slow search, normal Git hosting | Search node CPU/heap/index latency | Search tier/index bottleneck | Investigate search service independently |
| Growing webhook queues | Receiver latency, retries, downstream APIs | Consumer falling behind | Scale consumers, tune queues/backoff, enforce idempotency |

### 12.1. Distinguishing Bottlenecks

Examine four metric dimensions simultaneously:
1. **Latency:** how long are users waiting?
2. **Throughput:** how many requests/Git operations complete?
3. **Saturation:** are CPU, disk, connection pools, ticket buckets, or queues nearing exhaustion?
4. **Errors:** are timeouts, 5xxs, rejected tickets, or failed clones/pushes rising?

Rising latency paired with falling throughput while a resource nears saturation indicates a bottleneck there. If latency climbs while all resources sit idle, hunt for locks, dependency latency, DNS/TLS, plugins, or downstream waits.

## 13. Choosing How to Scale: Optimize, Scale Up, or Scale Out

### 13.1. Optimize Workload First

Best when the bottleneck stems from controllable behavior:
- Eliminate redundant clones in CI.
- Stagger mass rebuild schedules.
- Reuse build artifacts/workspaces sensibly.
- Clean up oversized repositories, stale refs, or unnecessary history per policy.
- Check SCM cache behavior and disk allocation.
- Audit plugins causing slow requests.
- Move runner workloads off application nodes.
- Tune webhook consumers to prevent retry storms.

### 13.2. Scale Up

Increase CPU/RAM/IOPS on a component when:
- App node CPU/Git processes are the clear limit.
- Database CPU/IO/connection capacity is the limit.
- NFS/storage lacks throughput/IOPS.
- Mesh/search nodes lack resources.
- One tier can be upgraded without shifting bottlenecks elsewhere.

Scaling up never fixes architectural issues like high NFS latency, lock contention, or CI clone storms.

### 13.3. Scale Out Application Nodes

Consider adding application nodes when:
- The application tier is clearly the bottleneck.
- CPU/heap/thread/request loads run high across nodes.
- Database, shared storage, network, and load balancer retain headroom.
- Database connection budgets accommodate new nodes.
- Shared home handles added I/O.
- Cluster networking and Hazelcast are healthy.
- Load balancer distributes requests evenly.
- N+1 capacity remains within targets.

Atlassian cautions that adding application nodes to a Medium system does not always improve performance; it can worsen performance if the real issue lies in shared dependencies or cluster configuration.

### 13.4. Scale Each Tier Independently

| If the Bottleneck Is In... | Consider |
| --- | --- |
| Application nodes | CPU/RAM, JVM, node count, thread/request handling |
| Database | DB CPU/RAM/IOPS, query tuning, connection budget, HA |
| Shared home/NFS | Storage latency/IOPS, network, throughput, inodes |
| SCM cache | Local cache volume, free space, cache behavior |
| Mesh | Mesh node count/capacity, storage, and network |
| Search | Search cluster resources, indexing, and query performance |
| CI runners | Runner count, executor capacity, queues, concurrency |
| Webhook consumers | Consumer replicas, queue throughput, retry policies |
| Load balancer | Connection capacity, CPU, queues, network, and health checks |

### 13.5. Accounting for the Cost of a New Node

Adding an application node costs more than that VM's CPU/RAM. It can increase:
- Total database connections.
- NFS requests and shared storage throughput.
- Hazelcast traffic.
- Load balancer connections.
- Local cache capacity and disk usage.
- Monitoring/logging/backup volume.
- Operational complexity, upgrade effort, and incident surface.

Calculate total cluster resource budgets, not just server pricing.

## 14. Example Capacity Budget Calculation

### 14.1. Hypothetical Context

An organization has:
- 5,800 repositories.
- 8,000 active users.
- 250,000 pull requests.
- 17,000 Git hosting calls in peak hour.
- 30 concurrent clones during major build bursts.
- 450 MB average repository size.
- Three existing application nodes.

### 14.2. Profile Classification

| Dimension | Hypothetical Value | Reference Table Profile |
| --- | ---: | --- |
| Repositories | 5,800 | Small |
| Active users | 8,000 | Medium |
| Pull requests | 250,000 | Medium |
| Git hosting calls/hour | 17,000 | Large |

Never label this instance "Small" simply because repository count is Small. The Large traffic profile indicates Git load must be tested as a large workload; content and traffic must be reported separately.

### 14.3. Estimating Clone Workload

Using the initial rules in the Scaling guide:
- 30 concurrent clones × 1 CPU / 2 clones ≈ 15 CPU-equivalents as an initial clone workload estimate.
- Rough memory estimate: `1.5 × 30 × min(450 MB, 700 MB) = 20,250 MB`.

This is **not** a directive to provision 15 CPUs and 20 GB RAM on each node. It is a clone workload estimate to feed into benchmarks and capacity budgets. Add JVM needs, OS page cache, database clients, co-located plugins/search if any, network buffers, and web/API work—then determine real per-node distribution and re-measure.

### 14.4. Planning Conclusion

Before purchasing additional nodes:
1. Measure Git process CPU separately from Java CPU across the three nodes.
2. Inspect `scm-hosting` ticket usage and clone p95 latency.
3. Check cache free space/hit behavior.
4. Measure NFS latency/IOPS and database pool utilization.
5. Check whether runners trigger clone bursts exceeding peak-hour averages.
6. Benchmark 30 concurrent clones and projected peaks.
7. Run an N+1 test with one node drained from traffic.
8. Add app nodes only if the application tier remains the constraint and shared dependencies retain headroom.

## 15. Designing Load Tests and Performance Tests

Load tests must reproduce real workloads, not merely run one standalone clone command.

### 15.1. Preparing Representative Data

- Small, medium, and large repos.
- Repos with high ref/tag counts.
- Repos using Git LFS if applicable.
- Projects with rich user/group permission checks.
- PRs with large diffs and many comments/tasks.
- Pipelines with parallel stages.
- Realistic webhook consumers and search workloads.

Never benchmark empty or few-MB repos and extrapolate to production.

### 15.2. Scenarios

| Scenario | Simulated Load | What to Measure |
| --- | --- | --- |
| Baseline | Normal daily activity | Baseline latency/throughput |
| Clone burst | Concurrent clones | Git CPU/RAM, cache, NFS, tickets |
| CI peak | Parallel build stages | Clone fan-out, runner queues, app saturation |
| Push burst | Concurrent pushes/ref advertisements | `scm-refs`, database, network |
| PR review | Open diffs, comment, approve, merge | `scm-command`, web/API p95 |
| LFS load | Concurrent large object downloads | LFS tickets, bandwidth, Tomcat threads |
| Search | Continuous search queries | Search node, index, latency |
| N+1 | Stop one app node | Failover capacity, remaining-node latency |
| Dependency stress | Controlled DB/NFS latency injection in staging | Verify system response and alerts |
| Soak test | Steady load over hours | Memory leaks, GC, cache/disk growth |

### 15.3. Pass Criteria

Define internal SLOs prior to testing:
- p95/p99 latency for key operations.
- Minimum throughput.
- Maximum error/timeout/rejected-ticket rates.
- CPU/heap/connection pool headroom.
- Disk free and NFS latency.
- Runner queue wait times.
- Post-peak recovery time.
- N+1 behavior when one node stops.

Never adopt another organization's example thresholds as your own SLA. Compare against your baselines and real user/CI expectations.

### 15.4. Running Safely

- Use staging matching production data and config closely.
- Notify owners and schedule a change window.
- Isolate test accounts/repositories.
- Never run stress tests directly against production without formal approval.
- Cap concurrency and define stop conditions.
- Never intentionally fill production disks or exhaust production connection pools.
- Capture metrics before, during, and after tests.
- Record test tool/version, workload parameters, and seed data.
- Clean up test data per procedure upon completion.

## 16. Performance Incident Response Workflow

### 16.1. Initial Triage

1. Confirm scope: whole instance, single node, single repo, Git, UI, CI, or search.
2. Record start timestamp and recent changes: upgrades, plugins, config, traffic, network.
3. Compare p95/p99 latency and error rates against baselines.
4. Identify affected nodes/endpoints/operations.
5. Check CPU, memory, GC, disk, network, and DB.
6. Check ticket buckets, request threads, and queues.
7. Check NFS/Hazelcast/Mesh/search where applicable.
8. Identify safe workarounds and an incident coordinator.

### 16.2. Gathering Evidence

- Application logs and support zips per Atlassian guidance.
- Thread dumps when threads block/hang, per procedure.
- GC logs and heap metrics.
- JMX/Prometheus exports.
- Database connection/query/lock metrics.
- OS process CPU and memory for Git.
- NFS/network metrics.
- Runner logs and build IDs.
- Request IDs/timestamps from proxies for correlation.

Never capture heap dumps or thread dumps recklessly on an overloaded host if doing so risks adding load or filling disk. Follow Support guidance and change procedures.

### 16.3. Post-Remediation Verification

- Re-run the same workload or a representative slice.
- Compare p95/p99 latency, throughput, and errors.
- Verify CPU/heap/DB/NFS/ticket headroom.
- Verify node distribution and N+1 readiness.
- Confirm no new bottleneck shifted into the database or shared storage.
- Monitor through one more peak cycle after closing the incident.

## 17. Hands-on Exercise: Bitbucket Cluster Load Surge from CI

### 17.1. Context

Acme Corporation runs:
- Three application nodes.
- Shared PostgreSQL database.
- Shared NFS home.
- One load balancer.
- 12 self-hosted CI runners.
- 4,500 repositories, 7,500 active users, and 220,000 PRs.
- Release pipelines running multiple parallel stages.

After enabling additional integration tests, developers report:
- Slow clones during peak hours.
- Slow PR diff loading.
- Occasional runner queue growth.
- Some Git request timeouts.

### 17.2. Simulated Metrics

| Metric | Baseline | Post-Change Peak |
| --- | ---: | ---: |
| Git hosting calls/hour | 9,000 | 18,000 |
| Concurrent clones | 8 | 28 |
| App CPU peak | 55% | 92% |
| JVM heap peak | 62% | 78% |
| Database pool active/max | 45% | 68% |
| NFS p95 latency | 4 ms | 28 ms |
| SCM cache free space | 42% | 6% |
| Runner queue p95 | 3 minutes | 14 minutes |
| Clone p95 | 18 seconds | 95 seconds |
| PR diff p95 | 2 seconds | 11 seconds |

### 17.3. Tasks

1. Classify content profile and traffic profile.
2. Identify which metrics shifted alongside clone p95.
3. Inspect app CPU, Git process CPU, and clone concurrency.
4. Inspect SCM cache free space, cache disabled state, and evictions.
5. Inspect NFS p95 latency, IOPS, queue depth, and networking.
6. Inspect database pool and query latency to rule out a DB bottleneck.
7. Check whether parallel CI stages clone redundantly.
8. Propose optimizations for clone fan-out and runner concurrency.
9. Propose cache disk/storage adjustments backed by evidence.
10. Decide whether to add an application node or fix shared storage first.
11. Design a 28-concurrent-clone test and an N+1 test.
12. Write a before/after report listing remaining risks.

### 17.4. Analysis Hints

Data shows app CPU rose, yet simultaneously NFS latency spiked sharply and SCM cache free dropped to 6%. You cannot conclude app nodes are the sole culprit. Learners should:
- Check Git pack generation and cache behavior.
- Verify whether shared storage is saturated.
- Cut redundant CI clones.
- Expand local cache capacity as needed and restore headroom on shared home.
- Re-measure before scaling out app nodes.

This is a simulated scenario. Never apply these numbers as default alert thresholds on real systems.

## 18. Capacity Acceptance Testing Matrix

| ID | Test | Expected Outcome | Evidence |
| --- | --- | --- | --- |
| **T01** | Collect repository/user/PR counts | Content profile built | System Information snapshot |
| **T02** | Collect SSH + HTTP Git hosting calls | Traffic profile built | JMX counters |
| **T03** | Measure peak concurrent clones | Concurrency baseline captured | Git hosting metrics |
| **T04** | Measure repo size distribution | Large repos identified | Repository inventory |
| **T05** | Measure Java vs. Git CPU separately | Primary CPU consumer identified | OS process metrics |
| **T06** | Measure JVM heap/GC | Heap pressure evidence gathered | Prometheus/GC logs |
| **T07** | Measure disk IOPS/latency | Storage saturation assessed | Storage dashboard |
| **T08** | Measure NFS latency/throughput | Shared storage headroom verified | NFS metrics |
| **T09** | Measure SCM cache free/evictions | Cache not unexpectedly disabled | Local disk metrics |
| **T10** | Measure database pool/queries/locks | Database capacity verified | DB/APM metrics |
| **T11** | Measure Hazelcast latency/timeouts | Cluster networking stable | Cluster logs/JMX |
| **T12** | Measure ticket buckets | No sustained saturation | JMX counters |
| **T13** | Measure runner queues/concurrency | CI capacity aligned | Runner metrics |
| **T14** | Clone burst test | Latency/errors within SLO | Load test report |
| **T15** | PR/diff test | UI/API latency within SLO | Request metrics |
| **T16** | LFS load test | LFS does not exhaust Tomcat threads | LFS metrics |
| **T17** | N+1 node failure test | Remaining nodes sustain target load | Failover report |
| **T18** | Pre/post tuning comparison | Quantified improvement | Dashboard comparison |
| **T19** | Inspect plugin metrics | No app causes abnormal slow requests | App metrics |
| **T20** | Soak test | No uncontrolled memory/disk growth | Long-run report |
| **T21** | Stop condition | Test halts safely on threshold breach | Test runbook |
| **T22** | Capacity forecast | 6–12 month plan with owner | Capacity plan |

## 19. Capacity Planning Checklist

**Workload**
- [ ] Repository/user/PR content profile captured.
- [ ] Peak-hour Git hosting traffic profile captured.
- [ ] Concurrent clones/fetches/pushes and repo size distribution measured.
- [ ] CI parallelism, runner queues, and LFS workloads measured.
- [ ] 6–12 month forecast and peak scenarios drafted.

**Infrastructure**
- [ ] App node CPU/RAM/heap measured independently.
- [ ] Git processes and OS page cache have adequate RAM.
- [ ] Database pool/CPU/IOPS/query latency retain headroom.
- [ ] Shared home/NFS latency/IOPS/throughput suffice.
- [ ] Local SCM cache has free space and monitoring.
- [ ] Network/LB/Hazelcast healthy.
- [ ] Mesh/search sized separately if deployed.
- [ ] Runner workloads isolated from app nodes.

**Monitoring and scaling**
- [ ] p50/p95/p99 latency and error rates tracked.
- [ ] JMX/Prometheus dashboards active.
- [ ] Ticket bucket metrics and alerts active.
- [ ] Heap/CPU/DB pool/disk alerts active.
- [ ] Historical trends and periodic capacity reviews scheduled.
- [ ] Scale-up vs. scale-out matched to actual bottlenecks.
- [ ] N+1 tests and headroom verified.
- [ ] Representative load tests and stop conditions defined.
- [ ] Owners, change records, and rollback plans in place.

## 20. Atlassian Reference Documentation

1. [Scaling Bitbucket Data Center — 10.2](https://confluence.atlassian.com/bitbucketserver102/scaling-bitbucket-data-center-1791788601.html) — CPU/RAM sizing, clone concurrency, database estimates, JVM/caches, monitoring, ticket throttling, and SCM caches.
2. [Bitbucket Data Center load profiles](https://confluence.atlassian.com/enterprise/bitbucket-data-center-load-profiles-962360410.html) — content and traffic profiles, gathering repo/user/PR counts and Git hosting calls/hour.
3. [Bitbucket Data Center requirements — 10.3](https://confluence.atlassian.com/bitbucketserver103/bitbucket-data-center-requirements-1822722535.html) — application nodes, external database, shared filesystem, load balancer, networking, and Mesh requirements.
4. [Application metrics reference — 11.0](https://confluence.atlassian.com/bitbucketserver/application-metrics-reference-1167692899.html) — JMX/app metrics, heap, CPU, blocked threads, DB connection pools, cluster locks, and plugin latency.
5. [Clustering with Bitbucket — 11.0](https://confluence.atlassian.com/bitbucketserver/clustering-with-bitbucket-776640164.html) — cluster benefits and principles.
6. [Bitbucket Data Center sample deployment and monitoring strategy](https://confluence.atlassian.com/enterprise/bitbucket-data-center-sample-deployment-and-monitoring-strategy-947849845.html) — Atlassian large-scale deployment and load observation example; figures are historical, not default sizing prescriptions.
7. [Bitbucket Data Center FAQ](https://confluence.atlassian.com/enterprise/bitbucket-data-center-faq-776663707.html) — database connections, Hazelcast timeouts, networking, and memory issues.

## 21. Key Takeaways

**Capacity planning for Bitbucket Data Center must rely on real workloads and per-component metrics.** Measure content profiles, traffic profiles, clone concurrency, repository sizes, and CI fan-out; independently monitor application nodes, Git processes, databases, shared home, local SCM caches, networking, Mesh/search, and runners. Concurrent clones/fetches can heavily tax CPU, RAM, and I/O; database pools, NFS latency, cache disks, or Hazelcast networking can also bottleneck performance even while app nodes have idle resources. Use JMX/Prometheus to track latency, throughput, saturation, errors, and ticket buckets. Scale up or scale out only after pinpointing the bottleneck, testing against representative workloads, and confirming N+1 capacity. **A cluster meets requirements when it handles peak hours, survives losing a node per target, and retains growth headroom without creating fresh bottlenecks in the database, storage, or network.**
