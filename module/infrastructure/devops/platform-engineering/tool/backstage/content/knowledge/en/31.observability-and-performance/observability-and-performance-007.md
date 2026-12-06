# Tuning Batch Sizes, Sync Schedules, and Concurrency Limits Based on Bottlenecks

## 1. Objectives and Context

Backstage aggregates data from multiple sources to build the Software Catalog, TechDocs documentation, search results, and plugin experiences. A portal may synchronize thousands of repositories, services, teams, and documents. As the number of entities or integrated sources grows, syncing too frequently, processing oversized batches, or running too many concurrent tasks can overload databases, external APIs, and the Backstage backend.

This lesson belongs to the **DEVOPS_BACKSTAGE** module. The module teaches building a developer portal with Backstage, combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience, alongside hands-on plugin development, DevOps tool integration, identity management, and secure portal deployment.

After this lesson, you will be able to:

- Collect metrics on sync duration, backlogs, error rates, and resource usage to locate bottlenecks.
- Choose batch sizes according to data size, processing duration, and memory limits.
- Tune frequency, timeouts, and execution timing of synchronization jobs.
- Limit concurrency according to the capacity of APIs, databases, and workers.
- Use backpressure, checkpoints, backoff retries, and idempotency for stable load handling.
- Separate bottlenecks across provider ingestion, Catalog processing, TechDocs, and search indexing.
- Validate changes using SLOs, dashboards, and controlled load tests.

Core principle: **measure first, change one limit at a time, and verify with metrics**. Increasing batch size or concurrency does not automatically make a system faster; when downstream resources are already saturated, it only increases queues and latency.

## 2. Understanding Backstage Workloads

Before tuning, know which tasks consume resources. Common workloads include:

| Workload | Work performed | Potential bottlenecks |
|---|---|---|
| Entity provider / source sync | Fetch components, APIs, Users, Groups from Git, SCM, or directory services | API quotas, pagination, network, provider workers |
| Catalog processing | Validate entities, run processors, create relations, and stitch entities | CPU, database, slow processors, entity volume |
| TechDocs | Read sources, build documentation, store output | CPU/RAM, build tools, storage, Git fetch |
| Search indexing | Collect data and update search indices | Search backend, bulk indexing, queues |
| Plugin background tasks | Sync data from CI, cloud, observability, or ticketing systems | API rate limits, database pool, task concurrency |
| Portal requests | Catalog API, search, and plugin APIs serving users | Request bursts, slow queries, connection pool |

Provider ingestion and Catalog processing are two separate stages. A provider fetches data from sources and submits entity mutations to the Catalog; the Catalog continues processing entities, validating, and updating relations. A faster provider does not mean entities appear immediately if Catalog processing is backlogged.

Similarly, TechDocs builds should not be conflated with Catalog refreshes. A metadata sync does not necessarily require rebuilding all documentation. Search indexing is also a separate downstream workload that can lag behind Catalog data.

### 2.1. Map the Flow Before Tuning

~~~mermaid
flowchart LR
    A[Git / SCM / Org API] --> B[Entity Providers]
    B --> C[Provider queue / mutations]
    C --> D[Catalog processing]
    D --> E[Catalog database]
    E --> F[Search indexing]
    G[Docs source] --> H[TechDocs build workers]
    H --> I[Docs storage]
    E --> J[Backstage API]
    I --> J
    F --> J
~~~

This diagram is a conceptual model. Actual deployment architectures may use different schedulers, workers, queues, and storage depending on plugins, Backstage versions, and infrastructure design.

## 3. Identifying Bottlenecks with Metrics

Do not start by raising concurrency or lowering sync intervals. First, record system state across a representative window covering both peak hours and sync windows.

### 3.1. Metric Groups to Observe

| Group | Metrics | Signs to watch |
|---|---|---|
| Sync | Duration, last success, records scanned/changed | A source runs long or fails to finish before the next run |
| Queue | Queue depth, oldest item age, enqueue/dequeue rates | Continuously growing backlog, rising item age |
| Provider | HTTP latency, 429s, 5xx, retry counts, pages fetched | Rate-limited or slow API responses |
| Catalog | Entity processing latency, processing failures, refresh backlog | Provider finished yet entities update slowly |
| Database | Query p95/p99, lock wait, connection pool wait, CPU/I/O | Slow queries, pool exhaustion, prolonged locks |
| Worker | Active jobs, concurrency, job duration, memory | Workers saturated or many jobs queued |
| TechDocs | Build duration, queue age, build failures, storage latency | Docs waiting long or builds consuming heavy CPU/RAM |
| Portal | API p95/p99, error rate, request rate | Background jobs impacting user experience |

Not every metric is available under the exact same name across every Backstage release. Use backend, database, scheduler, and plugin telemetry; add custom metrics for providers or workers where instrumentation is missing.

### 3.2. Using p95/p99 Instead of Averages Alone

Averages can mask a very slow subset of operations. For instance, 95% of API pages may return in 200 ms while the slowest 5% with large payloads take 8 seconds. In batch syncs, those slow pages can tie up workers and connections longer than expected.

Track at minimum:
- p50: typical behavior.
- p95: threshold within which 95% of requests complete.
- p99: threshold within which 99% of requests complete; the slowest 1% still matters.

### 3.3. Distinguishing Throughput and Latency

- **Throughput** is the number of records or jobs completed per unit of time.
- **Latency** is the time a record/job takes from arrival to completion.
- **Backlog** is work accepted but not yet finished.

If throughput is low while CPU and database have spare headroom, concurrency or batch size may be too low. If throughput drops while CPU, DB connections, or API quotas are already saturated, increasing concurrency usually makes matters worse.

### 3.4. Using Little's Law to Understand Backlogs

For a stable system, the approximate relationship is:

\[
L = \lambda \times W
\]

Where:
- \(L\): average number of work items currently in the system.
- \(\lambda\): arrival/completion rate, in items per second.
- \(W\): average time an item spends in the system.

For example, if 5 items/second arrive and each item takes an average of 20 seconds to complete, the average backlog is roughly 100 items. If the arrival rate exceeds the processing rate for an extended period, the backlog keeps growing. Increasing queue size only buffers more work; it does not increase processing capacity.

## 4. Finding the Slow Layer

Use timestamps or correlation IDs to trace a sync run across stages:

1. **Source API:** time to fetch each page, page count, HTTP status, and retries.
2. **Provider:** time to transform data and emit entity mutations.
3. **Catalog:** entity processing time, processor errors, relations/stitching.
4. **Database:** queries, locks, pool wait, and transactions.
5. **Downstream:** time to update search indices or documentation.
6. **Portal:** time until APIs and UI reflect updated data.

Examples:
- Provider finishes in 2 minutes, yet Catalog backlog grows: focus on Catalog processing/database.
- Provider takes 25 minutes and hits many HTTP 429s: slow down source calls, tune page/batch sizes, and tune retries.
- Catalog is healthy, yet TechDocs queue grows: optimize build workers and build schedules.
- Sync finishes, yet portal API p99 rises: investigate queries/indexes/DB pool; do not keep raising sync concurrency.

Track a last-success timestamp metric per source to know whether data is stale. Do not look only at job `running` or `completed` states.

## 5. Tuning Batch Size

Batch size is the number of records fetched or processed in a single turn. Too small a batch increases request, transaction, and scheduling overhead. Too large a batch raises RAM usage, transaction hold time, retry cost, and the blast radius when one batch failure forces many records to rerun.

### 5.1. Choosing an Initial Batch Size

Start with a small batch known to be safe, then step up gradually in staging with realistic data. Size batches based on:
- Average and p95 payload size.
- Worker RAM.
- Processing time per record.
- Database transaction and lock duration.
- Source API page size limits.
- Cost of retrying a failed batch.
- Freshness latency acceptable to users.

No single batch size fits every provider. One page of 500 tiny entities can be lighter than 50 entities carrying large metadata or many relations.

### 5.2. Estimating Memory

Rough estimate:

\[
Memory_{batch} \approx BatchSize \times AveragePayloadSize \times ProcessingFactor
\]

`ProcessingFactor` accounts for additional memory used when parsing YAML/JSON, instantiating objects, validating, and holding intermediate structures. This is only a planning estimate; always measure actual RSS/heap because object graphs and runtimes carry their own overhead.

Example: 200 records with an average payload of 40 KB and a processing factor of 3 yields roughly 24 MB of working data. Running multiple batches concurrently multiplies this footprint by concurrency.

### 5.3. Checkpointed and Idempotent Batches

For paginated sources, save a cursor/checkpoint after a batch finishes processing cleanly. If a job stops mid-run, the next run can resume without skipping data.

~~~ts
// Pseudocode: actual APIs and storage depend on the provider.
for await (const page of source.readPages({ pageSize: batchSize })) {
  await processAll(page.items);
  await checkpoint.save(page.nextCursor);
}
~~~

Requirements:
- `processAll` returns success only after every item in the batch is processed or recorded as a recoverable failure.
- The checkpoint advances only after the commit succeeds.
- Reprocessing the same item does not create duplicates or corrupt state.
- Failed items are recorded for isolated retries when business logic allows.
- Jobs can pause/resume without losing the cursor.

Saving a checkpoint after only partially processing a batch risks dropping records. If a checkpoint fails to advance after commit, retries must be safe via idempotency.

### 5.4. Avoiding Oversized Transactions

Never keep a single database transaction open across a sync of tens of thousands of records. Break work into bounded commit units to avoid prolonged locks and enable partial recovery.

### 5.5. When to Increase or Decrease Batch Size

| Observation | Experimental adjustment |
|---|---|
| Workers idle, batches finish very quickly, high request overhead | Increase batch slightly |
| Steep heap/RSS growth or frequent GC | Decrease batch |
| Rising DB lock wait or transaction duration | Decrease batch and split commits |
| API returns oversized payloads or times out | Decrease page size |
| Retrying a failed batch wastes significant time | Decrease batch, track errors per item |
| Throughput rises while p95 and error rate stay stable | Keep or test modest further increases in staging |

Evaluate every change via throughput, p95/p99, memory, DB pool, and errors; never select batch size solely by single-run wall-clock time.

## 6. Adapting Batches to Real Workloads

Not every source behaves alike. SCM APIs paginate and rate-limit requests; databases handle reasonable write batches well but dislike long transactions; TechDocs builds consume far more CPU/RAM than metadata reads.

### 6.1. Separating Fetch, Transform, and Write Batches

A pipeline can use three distinct batch sizes:

- **Fetch page size:** records fetched from the source in one API request.
- **Transform batch size:** records processed together in memory.
- **Write batch size:** changes committed to the database or queue in one commit.

These three numbers do not need to match. For example, a source may return 200 records per page while workers transform 40 records at a time and commit mutations in small batches to avoid large transactions.

### 6.2. Bounded Adaptive Batching

If payload sizes vary widely across workloads, adjust batch size using observed signals:
- Increase modestly when CPU, heap, DB pool, and API latency have headroom.
- Decrease when p95 duration, lock wait, heap, or retries climb.
- Enforce min/max bounds so batch size neither collapses nor grows unchecked.
- Scope changes to a single provider before rolling out portal-wide.

Do not adjust batch size on every individual request. Use an observation window long enough to avoid oscillating on short spikes.

### 6.3. Batching Does Not Replace Pagination

If the source API uses page tokens or cursors, follow the API's pagination model. Never force page sizes beyond server limits. Persist stable cursors and handle cases where source data shifts during pagination.

## 7. Tuning Sync Schedules

Sync frequency governs data freshness and periodic load. Running too often wastes requests, while running too infrequently leaves Catalog data and ownership stale.

### 7.1. Choosing Frequency from Freshness Requirements

Classify sources by update urgency:

| Data category | Examples | Scheduling approach |
|---|---|---|
| Frequently changing, operationally critical | Critical service metadata, ownership changes | Shorter intervals within quota and SLA limits |
| Moderately changing | Repository metadata, team membership | Medium intervals or incremental sync |
| Rarely changing | Reference docs, stable catalogs | Longer intervals |
| Heavy workloads | Full reconciliation, index rebuilds, bulk TechDocs | Off-peak windows or on-demand |

Define the freshness objective before picking a frequency. For instance, if ownership updates must appear within one hour, a 15-minute sync schedule leaves room for a retry; a 2-hour schedule cannot meet that goal.

### 7.2. Frequency, Timeout, and Initial Delay

Backstage providers or the scheduler typically allow configuring schedule parameters such as frequency, timeout, and startup delay. Exact syntax varies by provider/module and Backstage version; inspect the documentation schema for your active provider.

Illustrative config example for a provider supporting duration-based schedule options:

~~~yaml
catalog:
  providers:
    exampleOrg:
      production:
        schedule:
          frequency:
            minutes: 30
          timeout:
            minutes: 10
          initialDelay:
            seconds: 45
~~~

Meaning:
- **frequency:** interval between runs as governed by the provider's scheduler.
- **timeout:** maximum configured execution window per scheduler semantics.
- **initialDelay:** prevents many tasks from firing simultaneously right at backend startup.

This is an illustrative template, not a universal config block for all providers. Preserve existing provider fields and verify your specific module's schema before applying. A scheduler timeout also does not replace timeouts on individual HTTP requests or database operations.

### 7.3. Avoiding Thundering-Herd Syncs

If 20 providers are scheduled every hour at minute `:00`, the backend and source APIs suffer a burst of load. Use initial delays or staggered schedules to spread start times.

Example:

| Provider | Interval | Start offset |
|---|---:|---:|
| SCM repositories | 30 minutes | 0 minutes |
| Organization groups | 60 minutes | 7 minutes |
| Cloud inventory | 60 minutes | 17 minutes |
| Ticket metadata | 30 minutes | 23 minutes |

Choose offsets according to each source's criticality and quota. When running multiple replicas or backend instances, verify whether the scheduler guarantees singleton execution; if custom jobs can run across multiple replicas, use distributed locks/leases or proper leader election.

### 7.4. Preventing Overlapping Runs

If a sync normally takes 18 minutes while triggers fire every 10 minutes, check the actual semantics of your scheduler and task runner. Depending on implementation, runs may queue, skip, overlap, or time out.

For custom workers:
- Use a per-provider/source lock so only one full sync runs at a time if concurrent runs are unsupported.
- Persist run state and cursors.
- If a run is already active, coalesce triggers into a single follow-up run rather than queuing indefinitely.
- Implement timeouts, cancellation, and lock release when a worker dies.
- Separate full syncs from incremental syncs.

Never rely on an in-memory process lock when workers run across multiple replicas.

### 7.5. Incremental Sync vs. Full Reconciliation

Prefer incremental sync when sources support change tokens, updated timestamps, or reliable webhooks. Run full reconciliation on a slower schedule to catch drift, deleted records, or missed events.

Incremental syncs must handle:
- Late-arriving or duplicate events.
- Expired cursors.
- Source changes occurring mid-pagination.
- Deletes/tombstones.
- Dropped events and fallback full resyncs.

Webhooks reduce latency, yet do not replace reconciliation if webhooks can be dropped.

## 8. Limiting Concurrency

Concurrency is the number of tasks allowed to execute simultaneously. Too little concurrency leaves workers idle and builds backlogs; too much raises memory usage, DB connections, API requests, and context switching.

### 8.1. Limiting Across Multiple Layers

Do not rely on a single global concurrency number. Consider limits at each layer:

| Layer | Example limit |
|---|---|
| Global worker pool | Total background jobs running concurrently |
| Per provider | Concurrent requests to GitHub, Microsoft Graph, or cloud APIs |
| Per tenant/organization | Prevents one tenant from exhausting shared quota |
| Per operation | Bounds TechDocs builds, bulk imports, or full reconciliation |
| Database writes | Concurrent transactions/write tasks |
| Search indexing | Concurrent bulk indexing requests |

Separating pools for heavy vs. light workloads prevents a wave of TechDocs builds from starving workers handling critical ownership updates.

### 8.2. Bounded Queues and Backpressure

Queues must bound capacity or intake rate. When workers fall behind:
- Pause fetching new pages.
- Throttle producers.
- Retain cursors to resume later.
- Prioritize work with tighter freshness/SLO requirements.
- Reject or defer non-urgent jobs once queue thresholds are crossed.

Backpressure propagates overload signals back upstream to producers. Simply enlarging queues without slowing intake accumulates backlogs and worsens end-to-end completion time.

### 8.3. Estimating Concurrency

Little's Law helps estimate active task counts:

\[
Concurrency \approx Throughput \times AverageServiceTime
\]

For instance, a target of 4 jobs/second with an average job duration of 2 seconds implies roughly 8 active jobs in steady state. This is a load estimate, not a recommendation to hardcode concurrency at 8. Actual limits still depend on CPU, memory, database pools, and API quotas.

A safe concurrency limit must simultaneously satisfy:
- Worker count stays within the memory budget.
- DB connections preserve room for interactive user requests.
- Request rates remain inside source quotas.
- p95/p99 stays within SLO.
- Backlogs do not grow persistently.

### 8.4. Semaphore Example for Custom Workers

This TypeScript pseudocode illustrates bounding task concurrency; use a queue/semaphore library standardized by your project or a tested internal implementation:

~~~ts
const limit = createSemaphore(4);

const results = await Promise.all(
  items.map(item =>
    limit.run(async () => {
      await processOne(item);
    }),
  ),
);
~~~

A semaphore keeps all items from launching simultaneously. For very large lists, combine with a streaming queue/iterator so hundreds of thousands of pending Promises are not held in memory. Never cap worker concurrency only after loading the entire dataset into RAM.

### 8.5. Isolating Tasks by Priority

Separate queues by priority:
- Critical freshness: ownership, service metadata, or data affecting routing/on-call.
- Normal sync: repository metadata and team details.
- Heavy/maintenance: full reconciliation, bulk indexing, and TechDocs rebuilds.

Guarantee minimum quota for critical workloads while still capping total concurrency. Do not let a lower-priority queue run continuously if it starves other queues, and vice versa.

## 9. Rate Limits, Retries, and Backoff

External APIs commonly rate-limit requests by token, tenant, or time window. Raising concurrency can cause many requests to hit HTTP 429 together.

### 9.1. Respecting Source Quotas

Monitor:
- HTTP 429 and `Retry-After` headers.
- Rate-limit remaining/reset headers when provided by the API.
- 401/403 caused by credentials or permissions.
- 5xx and timeouts.
- Request counts by provider, tenant, and token.

Constrain requests to each API's actual quota. Do not assume one shared quota applies identically to every tenant or endpoint.

### 9.2. Exponential Backoff with Jitter

On transient errors, increase wait duration exponentially and add jitter so workers do not retry in lockstep:

~~~ts
const delayMs = Math.min(maxDelayMs, baseDelayMs * 2 ** attempt);
const jitteredDelay = randomBetween(delayMs * 0.5, delayMs);
await sleep(jitteredDelay);
~~~

This is pseudocode. For HTTP 429, prioritize honoring `Retry-After` when present. Cap retry attempts and total retry duration; afterward, record failed items for policy-driven reprocessing.

Never retry HTTP 400, invalid schemas, or 401 from expired credentials indefinitely. Classify errors:
- Transient: timeouts, connection resets, certain 5xx, 429.
- Permanent/configuration: 400, bad payload, missing permissions, invalid credentials.
- Data-specific: a single unparseable entity or missing required field.

### 9.3. Avoiding Retry Storms

When many jobs fail together, synchronized retries keep overloading the source. Combine exponential backoff, jitter, concurrency caps, and circuit breakers where appropriate. Circuit breakers should include a half-open state to probe recovery safely.

### 9.4. Preserving Consistency on Retries

Write operations must be idempotent or use idempotency keys. If a request commits on the server while the client times out before receiving the response, a retry can create duplicates. Use stable keys, upserts, or reconciliation to keep results consistent across repeated deliveries.

## 10. Optimizing Software Catalog Synchronization

The Software Catalog receives entities from multiple locations and entity providers, then processes them into normalized entities and relations. When tuning, distinguish:
- Number of locations/providers watched.
- Frequency at which providers fetch source data.
- Volume of entity mutations emitted into the Catalog.
- Time the Catalog spends processing and stitching entities.
- Frequency of entity refreshes or reprocessing.
- Database load generated by queries and transactions.

### 10.1. Clear Ownership per Source

Each provider should own a clear slice of entities. Avoid letting two providers manage the same entity set without ownership rules, as that can cause oscillating updates or conflicts. Standardize entity references and authoritative sources for easy reconciliation.

### 10.2. Avoiding Duplicate Locations

If the same repository is registered multiple times under slightly different URLs or locations, the Catalog may fetch and process it repeatedly. Clean up duplicate locations, normalize URLs, and audit ingestion sources before adding workers.

### 10.3. Cutting Load with Incremental Changes

If a provider supports webhooks, change tokens, or timestamp-based updates, use them to reduce full-source scans. Retain slower full reconciliation cycles to catch missed events, deleted entities, or drift.

### 10.4. Do Not Confuse Provider Schedules with Catalog Processing

Adjusting a provider schedule only changes when the provider fetches data. It does not speed up processors or the database. If the provider finishes while entities stay pending, inspect Catalog processing latency, slow processors, relations/stitching, and the database before changing schedules.

### 10.5. Monitoring Entity Freshness

Tag logs/metrics with source, last sync time, and provider run ID. Track entity processing failures and data age. For critical sources, alert when last successful sync exceeds freshness objectives rather than alerting solely on task failure.

## 11. Optimizing TechDocs and Heavy Workloads

TechDocs builds have a different resource profile from Catalog syncs. Building docs may run CLI generators, install dependencies, clone repositories, and write outputs to storage.

### 11.1. Separating Build Queues from Metadata Sync

Do not rebuild all TechDocs on every Catalog refresh if documentation content has not changed. Use source change events, webhooks, or dedicated build schedules to rebuild only modified docs.

### 11.2. Bounding Build Concurrency

Set separate limits for TechDocs workers based on:
- Peak CPU and memory of a single build.
- Concurrent builds.
- Time to clone source and install dependencies.
- Storage I/O and throughput.
- How many repositories can change simultaneously.

For example, if one build peaks at 1.5 GiB RAM and a worker has a 6 GiB memory budget for builds, do not assume 4 builds can safely run simultaneously without headroom. Account for the Node process, sidecars, caches, and payload variance.

### 11.3. Caching and Reusing Outputs

Reuse dependency caches and build outputs where tooling supports it, ensuring cache keys reflect generator version, config, dependencies, and source revision. Stale caches can leave docs out of sync with new sources.

### 11.4. Prioritizing and Handling Failed Builds

Partition builds by priority or repository group. One broken doc build should not block the entire queue. Record failed builds with source revision and logs; retry transient failures, but never endlessly retry configuration or invalid content errors.

### 11.5. Optimizing Search Indexing

Search indexing can run in batches against its own search backend quota. Use bulk indexing within engine limits and watch rejected requests, refresh/merge overhead, and indexing lag. If the Catalog is up to date while search results are stale, investigate the indexer instead of rerunning a full Catalog sync.

## 12. Tuning Database and Worker Resources

The database is typically shared across the Catalog, plugin APIs, and portal requests. Heavy sync jobs must not exhaust connection pools or hold locks that slow down users.

### 12.1. Partitioning the Connection Budget

Total connections across all backend replicas, workers, and migrations must fit inside the database's connection limit. Reserve headroom for API requests and administrative operations. When each replica maintains its own pool, max connections multiply by replica count; scaling the backend horizontally can exhaust database connections even when each instance looks healthy in isolation.

### 12.2. Inspecting Queries and Transactions

Monitor:
- Query p95/p99 and queries/second.
- Connection pool active/idle/waiting counts.
- Lock waits, deadlocks, and transaction durations.
- CPU, I/O, disk, and replication lag.
- Query plans for slow queries.

Lower batch size or write concurrency when lock and pool waits rise. Optimize queries/indexes based on execution plans and real workloads; avoid blindly adding indexes without evaluating write overhead.

### 12.3. Kubernetes Resource Requests and Limits

Set CPU/memory requests from measured workloads so the scheduler places Pods appropriately. Set limits to tested operational bounds. Memory limits set too low risk `OOMKilled` workers; overly tight CPU limits cause throttling and stretch job duration.

Observe:
- CPU usage and throttling.
- Working set, heap, and `OOMKilled` events.
- Pod restarts and readiness.
- Queue depth relative to Ready workers.
- Node pressure and evictions.
- Aggregate database connection count across all replicas.

### 12.4. Autoscaling Does Not Replace Concurrency Control

HPA can add Pods when CPU or custom metrics climb, yet each new Pod adds its own schedulers, connection pools, and requests to source APIs. If providers do not support singleton scheduling or distributed coordination, horizontal scaling can execute the same sync multiple times.

Before scaling:
- Identify which tasks must run as cluster singletons vs. per replica.
- Use leases/leader election for singleton tasks where required.
- Enforce global rate limits or shared per-tenant quotas.
- Recalculate total connection pools after scaling.
- Ensure queues can distribute work across workers.

## 13. Illustrative Configuration and Where Limits Live

Backstage has no single global configuration key controlling batch size and concurrency for every plugin. Providers, task schedulers, TechDocs builders, and integrated plugins each maintain their own settings. Some limits belong in custom workers or a queue layer.

The example below illustrates how operational parameters can be structured in a custom sync service's configuration; this is not a default Backstage schema:

~~~yaml
sync:
  sources:
    scm:
      frequencyMinutes: 30
      initialDelaySeconds: 10
      pageSize: 100
      batchSize: 50
      maxConcurrency: 3
      requestRatePerSecond: 2
      timeoutSeconds: 600
    organization:
      frequencyMinutes: 60
      initialDelaySeconds: 25
      pageSize: 200
      batchSize: 100
      maxConcurrency: 2
      requestRatePerSecond: 1
      timeoutSeconds: 900
  worker:
    globalMaxConcurrency: 5
    maxQueuedJobs: 500
    retry:
      maxAttempts: 5
      baseDelaySeconds: 2
      maxDelaySeconds: 120
~~~

How to read this:
- Low-quota providers get lower concurrency and request rates.
- Batch size differs from page size to decouple fetching from processing/writing.
- Global max concurrency keeps total load within budget.
- Bounded queues provide backpressure.
- Bounded retries with backoff prevent retry storms.

When translating these values into a real system, validate them against your custom plugin's config schema. Do not paste this block directly into `app-config.yaml` unless your plugin declares those keys.

## 14. Controlled Tuning Workflow

Follow this loop instead of tuning multiple knobs simultaneously:

1. **Set targets:** freshness, sync completion time, p95/p99, error rate, and resource limits.
2. **Measure baseline:** run at least one full cycle under representative load.
3. **Locate the bottleneck layer:** source API, provider, Catalog, DB, TechDocs, or search.
4. **Pick one parameter:** batch size, frequency, initial delay, or concurrency.
5. **Test in staging:** use production-like datasets and quotas.
6. **Canary the change:** apply to one provider or a small workload slice.
7. **Observe:** compare throughput, backlog, p95/p99, memory, DB pool, and errors against baseline.
8. **Keep or roll back:** expand only if guardrails hold.
9. **Document:** record before/after values, rationale, outcomes, and owner.

### 14.1. Guardrails When Increasing Load

Stop increasing—or revert to previous values—if:
- HTTP 429 or 5xx rises noticeably.
- p95/p99 breaches SLO.
- DB connection pool waits, locks, or deadlocks increase.
- CPU throttling, heap usage, or OOMs increase.
- Queue age/backlog grows across multiple cycles.
- Freshness of critical sources degrades.
- Portal APIs are impacted.

### 14.2. Higher Concurrency Does Not Always Mean Higher Throughput

When CPU-bound, adding workers can raise throughput until CPU saturates. When I/O-bound, higher concurrency can utilize wait time effectively. However, when APIs are rate-limited or the database is out of connections, adding workers only causes more requests to wait or get rejected.

Find the knee where throughput plateaus while latency and errors begin rising. A concurrency level safely below that point—with headroom for spikes—is usually the right production starting point.

## 15. Practical Scenario: Growing Catalog Sync Backlog

A Backstage portal has three data sources:
- SCM provider reading 12,000 repositories.
- Organization provider reading 5,000 Users and Groups.
- TechDocs builds for roughly 900 repositories with documentation.

Following a major onboarding wave, dashboards show:
- SCM sync grew from 8 to 24 minutes with HTTP 429 responses appearing.
- Organization sync finishes in 6 minutes, with database CPU rising during writes.
- Catalog entity processing backlog grows even after providers finish.
- TechDocs queue age reaches 45 minutes.
- Portal API p95 remains steady, yet DB connection pool wait rises during sync windows.

These numbers are simulated practice data, not universal thresholds for all systems.

### 15.1. Diagnosis

Do not immediately raise global concurrency because multiple distinct bottlenecks exist:
- SCM is quota-limited; raising parallel requests will likely increase 429s.
- Organization sync generates heavy writes while DB CPU and pool waits climb.
- Growing Catalog processing backlog proves provider throughput is not the whole story.
- TechDocs queue needs its own worker pool and schedule.
- Portal p95 is still steady, yet rising DB pool wait warns that headroom must be protected before APIs degrade.

### 15.2. Experimental Adjustments

A staging plan might start as follows:

| Workload | Experimental adjustment | Guardrail |
|---|---|---|
| SCM provider | Lower request concurrency, honor Retry-After; keep page size within API limits | 429s drop, sync duration stays within freshness objective |
| Organization provider | Shrink write batches and stagger schedule after SCM | DB CPU, lock wait, and pool wait drop |
| Catalog processing | Profile slow processors and entity failures; do not increase provider frequency | Backlog drains across cycles without rising errors |
| TechDocs | Run a dedicated build queue and cap concurrent builds | Queue age drops without OOMs or slowing Catalog |
| Portal API | Reserve connection headroom for interactive requests | p95/p99 and error rates stay within SLO |

Test one change at a time, recording baselines and results. When changes span multiple layers, roll them out in stages so each effect is clear.

### 15.3. Evaluating Results

After at least one full sync cycle and a peak load period, compare:
- Completion time per provider.
- Pages/records processed and percentage of changed records.
- HTTP 429/5xx and retry counts.
- Catalog processing backlog and entity failures.
- TechDocs queue age and build duration.
- Database CPU, pool wait, locks, and query p95/p99.
- Portal API p95/p99 and error rate.
- Actual freshness vs. targets.

Retain new settings only if throughput or freshness improves without violating guardrails.

## 16. Runbook for Sudden Backlog Growth

When backlogs spike, proceed in order:

1. Identify which queue/provider is growing and check oldest item age.
2. Check whether sources are returning 429, 5xx, timeouts, or credential errors.
3. Inspect active workers, CPU, memory, and database pools.
4. Determine whether producers are enqueueing faster than consumers can drain.
5. Throttle fetch rate or temporarily pause lower-priority sources.
6. Preserve cursors/checkpoints to resume after stabilization.
7. Never wipe queues or reset checkpoints simply to make dashboards look clean.
8. Once downstream stabilizes, ramp load back up in steps and watch the backlog drain rate.
9. Verify recent entities reached Catalog/search/TechDocs as required.

If queues contain potentially duplicated events, verify consumer idempotency before replaying. If events must be dropped, document scope, rationale, and the reconciliation procedure to restore consistency.

## 17. Pre-Production Tuning Checklist

### Before Making Changes

- [ ] Baselines recorded for duration, throughput, backlog, p95/p99, and error rates.
- [ ] Bottleneck isolated to source, provider, Catalog, database, TechDocs, or search.
- [ ] Source API quotas and limits documented.
- [ ] Current batch size, concurrency, and frequency recorded.
- [ ] Representative staging dataset and change owner assigned.

### During Implementation

- [ ] Only one related parameter group changed per rollout wave.
- [ ] Min/max bounds and bounded queues configured.
- [ ] Checkpoints, idempotency, and capped retries implemented.
- [ ] `Retry-After` honored and backoff with jitter used.
- [ ] Simultaneous starts of full syncs or builds avoided.
- [ ] Safeguards prevent singleton jobs from running across multiple replicas.
- [ ] DB connection budget protected for portal APIs.

### After Implementation

- [ ] Throughput and freshness meet targets.
- [ ] Queue depth and oldest item age stay steady or drop.
- [ ] HTTP 429/5xx and retries do not spike abnormally.
- [ ] DB pool wait, locks, CPU, and I/O remain within thresholds.
- [ ] Workers do not hit `OOMKilled` or sustained CPU throttling.
- [ ] Portal API p95/p99 and error rates have not degraded.
- [ ] Dashboards, alerts, and runbooks updated for the new config.

## 18. Operational Principles

Batch size determines how much data is grouped per pass; frequency determines how often work runs; concurrency determines how many tasks execute in parallel. These three parameters interact but cannot substitute for one another. Adjusting one can shift the bottleneck to another layer.

Do not optimize toward a static magic number or a single run's wall-clock duration. A good configuration keeps data sufficiently fresh, queues stable, resources within headroom, and the portal experience within SLO under realistic load.
