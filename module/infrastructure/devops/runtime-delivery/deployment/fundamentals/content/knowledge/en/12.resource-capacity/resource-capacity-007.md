# Assessing Capacity of Databases and Shared Services

## 1. Why assess shared dependencies before deploying?

An application may have enough CPU and memory to spin up additional replicas yet still be unable to scale safely if shared databases, caches, message brokers, or APIs are near their limits. When deploying a new version, replica counts, connection counts, and request traffic to dependencies can increase temporarily. Without accounting for this added load, a rollout can overload a system shared by many other services.

Shared-service capacity assessment is the process of determining whether dependent services have enough capacity to absorb current load, incremental load, and transition load throughout a deployment. Assessment must examine physical resources, configuration limits, performance, quotas, latency, scalability, and buffer headroom.

For example, an `orders-api` service runs 10 replicas, each maintaining a maximum pool of 30 database connections. During a rollout, old and new versions can coexist. If both temporarily have 10 replicas, theoretical connection demand can hit 600 connections—excluding workers, migrations, admin tasks, and other services. The database might still have spare CPU yet run out of connection slots; or still accept connections while query latency spikes due to saturated storage I/O.

Questions to answer:

- How many connection slots can the database still allocate to the application?
- Are current throughput and concurrency close to CPU, I/O, lock, or transaction log limits?
- Does the cache have enough memory, bandwidth, and miss tolerance when new replicas start?
- Can the broker absorb new messages and consumers without queue backlogs exceeding thresholds?
- Do shared APIs have remaining quota, rate limits, and concurrency budgets for the deployment?
- Do dependencies have capacity when old and new versions run together, retries increase, or caches warm up again?
- Can overload be detected early so the rollout stops before impact spreads to other services?

Dependency capacity is part of end-to-end capacity. A service scales safely only when both the application and the systems it depends on have sufficient capacity.

## 2. Mapping dependencies and capacity ownership

Before calculating, identify which dependencies are used in each request path and workload. A service might share a database with multiple APIs, share Redis with other teams, or call an external API with account-level quotas.

A dependency map should record:

| Field | Information to collect |
|---|---|
| Dependency | Name of database, cache, broker, API, or platform service |
| Owner | Responsible team and operational contact channel |
| Consumers | Applications, workers, jobs, and environments using it |
| Usage pattern | Synchronous, asynchronous, read, write, streaming, or batch |
| Limits | Connections, QPS, concurrency, memory, IOPS, quotas, or storage |
| Criticality | Critical, important, optional, or best-effort by business impact |
| SLOs | Availability, latency, throughput, and data freshness |
| Scaling method | Vertical resize, sharding, partitioning, adding nodes, raising quotas, or pooling |
| Observability | Dashboards, metrics, logs, traces, alerts, and audits |
| Provisioning lead time | Time to scale, reshard, raise quotas, or upgrade |

Do not simply ask a team whether the database is healthy. Know which consumers use the database, how many connections each uses, when traffic peaks, and which batch jobs run at the same time.

### Classifying dependency criticality

- **Critical synchronous:** dependency must respond to complete the primary request, such as the order-writing database.
- **Shared high-impact:** dependency shared by many services; a single outage can affect multiple products.
- **Asynchronous:** broker or queue accepting work for deferred processing.
- **Optional:** dependency powering features that can be degraded or disabled temporarily.
- **External quota-bound:** external API with limits by account, tenant, key, or time window.

A dependency that is optional for one endpoint can be critical for another. Classification must be based on request paths and business contracts, not technology names alone.

### Shared capacity requires ownership

When multiple teams share a database or cache, no single team can treat remaining headroom as exclusively theirs. Establish per-consumer budgets or workload quotas along with a process to register load changes. Adding replicas to one service can shrink headroom for other services even before the scaling service hits its own limits.

## 3. Capacity dimensions to measure

Capacity is not a single number. Every dependency class has multiple limits and potential bottlenecks.

| Capacity dimension | Example metrics | When approaching limits |
|---|---|---|
| Connections | Active connections, pool wait, rejected connections | Requests wait for connections or get rejected |
| Concurrency | In-flight requests, active queries, worker threads | Internal queues and latency rise |
| Throughput | QPS, TPS, messages/sec, bytes/sec | Processing fails to keep pace with input rate |
| Latency | p50, p95, p99, queue wait | SLOs breach even before throughput drops |
| CPU | Utilization, run queue, throttling | Queries or request handling slow down |
| Memory | Working set, cache hit, evictions, OOM | Cache misses, GC, or evictions rise |
| Storage I/O | IOPS, throughput, latency, queue depth | Read/write queries slow down |
| Locks/transactions | Lock wait, deadlocks, long transactions | Requests block each other and backlogs grow |
| Network | Throughput, packet loss, connection tracking | Connection timeouts or slow data transfers |
| Quotas | Connection cap, API rate limits, storage quotas | New requests are throttled or rejected |
| Durability/replication | WAL/redo growth, replication lag | Replicas lag behind; failover or recovery suffers |

A system can have headroom in one dimension while bottlenecked in another. For example, database CPU sits at 45% while connection pool wait climbs due to connection limits; a cache has free memory while network throughput hits its ceiling; a broker has free disk while a partition leader saturates.

Measure current values, peaks, trends, latency percentiles, and duration spent near thresholds. A brief spike differs from sustained saturation, though a spike landing right during a rollout can still cause failures.

## 4. Assessing database connection capacity

Database connections are easily overlooked when scaling replicas. Each application process can hold a connection pool. As process count grows, total potential connections grow alongside it.

Let:

- \(R\) be the number of replicas that can run concurrently.
- \(P\) be the maximum pool size per replica.
- \(W\) be the connections used by workers or background tasks.
- \(O\) be the connections from other consumers.
- \(A\) be connections reserved for administration and operational tasks; this portion is subtracted from the overall limit when determining the application budget.

Potential connection demand can be estimated as:

\[
C_{\text{potential}} = R \times P + W + O
\]

The budget allocated to applications must stay below the database's usable connection limit:

\[
C_{\text{potential}} \le C_{\text{app-budget}}
\]

Where \(C_{\text{app-budget}}\) is calculated after reserving slots for system use, administration, monitoring, migrations, and spare connections. Never treat 100% of `max_connections` as a single application's budget.

### Counting both old and new versions

In rolling or blue-green deployments, use the maximum replicas that can coexist concurrently, not just the final replica count. If 10 old and 10 new replicas run together, maximum pools can double. Even if replicas open connections lazily under load, startup or fast traffic shifts can cause multiple pools to open connections simultaneously.

Example:

- 8 current replicas, max pool 20 connections.
- Max surge 2 replicas.
- 4 workers, each using up to 5 connections.
- Other consumers currently use 80 connections.
- Usable budget for all consumers in this calculation is 300 connections.

During rollout, maximum replicas are 10. Potential demand:

\[
10 \times 20 + 4 \times 5 + 80 = 300
\]

This completely consumes the usable budget in the calculation, leaving zero headroom for variance, migrations, or traffic spikes. The plan must shrink pools, lower surge, adjust other consumers, or add capacity before deploying.

### Do not guess pool sizes

Pools that are too small make requests wait for connections even when the database has spare processing power. Pools that are too large generate too many concurrent queries, raising context switching, lock contention, and database memory usage. Size pools based on target throughput, latency, replica count, connection hold time, and database concurrency capacity.

By Little's Law in steady state:

\[
L = \lambda \times W
\]

Where \(L\) is the average number of requests in the system, \(\lambda\) is average throughput, and \(W\) is average processing time. This relationship helps estimate required concurrency, though it does not mean creating connections equal to total concurrency at all times. Consider how long queries actually hold connections, transactions, pool wait, and database limits.

### Connection poolers and multiplexing

A proxy or pooler can multiplex many client connections onto fewer backend connections, depending on pooling mode and transaction/session semantics. Check compatibility with prepared statements, session variables, temporary tables, transactions, and advisory locks. A pooler does not add processing power to the database; it manages connections more efficiently and cuts overhead when client connections are numerous.

Track at a minimum:

- Active, idle, and waiting connections.
- Pool acquisition latency and timeouts.
- Connections by service, version, and workload.
- Database connection rejections.
- Connection and transaction hold durations.
- Connections opened during startup/rollout.

## 5. Assessing database throughput, queries, and resources

Connection counts show only how many sessions exist, not whether the database can keep up with the work. A few heavy queries can overload a database at low connection counts; many lightweight queries can achieve high throughput with modest connection pools.

### Throughput and concurrency

Measure QPS/TPS, active queries, query latency percentiles, transaction rates, and error rates. Evaluate reads and writes separately because they can contend for different resources. A new version may introduce extra queries, change index usage, or increase database calls per request.

### Query plans and indexes

Before releasing, review new or modified queries:

- Do they use appropriate indexes?
- Do any cause full table scans on large tables?
- Is rows-read versus rows-returned reasonable?
- Are there memory-heavy sorts, joins, or aggregations?
- Can query plans shift with data distribution or statistics?
- Is there risk of long locks or deadlocks on writes?

A small code change can multiply queries per request. Compare query counts and database time per transaction before and after changes.

### CPU, memory, and buffer caches

Databases use CPU for parsing, planning, execution, compression, encryption, and background tasks. Memory holds buffers/caches, sorts, hashes, connections, and internal structures. When a new workload pushes the working set past available memory, cache hit ratio drops and storage I/O climbs. Monitor cache hit ratio alongside latency and I/O; a cache hit percentage alone is inconclusive.

### Storage I/O and transaction logs

Data reads/writes, checkpoints, WAL/redo logs, vacuuming, compaction, and backups all consume I/O. A rollout can trigger bursts from migrations, index builds, backfills, or multiple replicas warming caches at once. Verify:

- IOPS and throughput have headroom above peak.
- Storage latency and queue depth are not near limits.
- WAL/redo generation rates and log storage are bounded.
- Replication lag stays within acceptable thresholds.
- Migrations do not hold long locks or block primary requests.
- Backups, snapshots, or maintenance jobs do not overlap peak load windows.

### Locks and transactions

Long transactions can hold locks, block updates or vacuuming, and force other queries to wait. When deploying migrations, inspect lock modes, execution time, batch size, and safe pause/abort controls. Avoid running large migrations concurrently with rollouts if they increase latency or lock contention.

## 6. Assessing shared caches and data stores

Caches such as Redis or Memcached are often shared across multiple services. Cache capacity is not just total RAM—it also includes connections, command throughput, network, eviction behavior, replication, and persistence if enabled.

Metrics to monitor:

- Memory used, memory fragmentation, and memory headroom.
- Cache hit/miss ratio by keyspace or feature.
- Evictions, expired keys, and rejected writes.
- Commands/sec, latency, and network throughput.
- Active clients, blocked clients, and connection limits.
- Replication lag, failover state, and persistence I/O.
- Hot keys, key size distribution, and data growth rate.

### Cache warm-up during rollouts

New replicas may start with empty local caches. If multiple replicas boot together, they can simultaneously query the database for the same dataset and spike load. If a shared cache is flushed or switched to a new namespace, cache misses can surge across the entire application.

Mitigations:

- Warm caches in batches or preload essential data before taking heavy traffic.
- Limit concurrency of warm-up tasks.
- Use request coalescing or single-flight to prevent multiple requests from fetching the same key concurrently.
- Apply TTLs with jitter to prevent synchronized expirations.
- Monitor hit ratio and database load as traffic increases.
- Never flush a global cache merely for a rollout without assessing impact.

### Cache stampedes and hot keys

A cache stampede occurs when many requests concurrently detect an expired or missing key and hit the primary data source together. Hot keys overload one shard or node disproportionately compared to the rest. Use locking or request coalescing, key distribution, jittered TTLs, and fallback read rate limits.

Caches reduce database load, but should never be treated as infinite or unfailing capacity. When a cache fails, load shifts onto the primary source. Verify whether the database has enough headroom for cache-degraded mode, or design controlled shedding when the primary source cannot accept additional requests.

## 7. Assessing shared message brokers and queues

Brokers like Kafka, RabbitMQ, or managed queue services can be constrained by throughput, partitions, storage, network, connections, consumer concurrency, and quotas.

Assess both sides:

- **Producers:** publish rate, message size, batching, retries, and connection counts.
- **Brokers:** bytes/sec, messages/sec, disk I/O, replication, partition leadership, network, and quotas.
- **Consumers:** consumer groups, concurrency, processing rate, lag, and scalability.
- **Queues:** depth, oldest message age, retention duration, dead-letter queues, and backlog growth rate.

A rollout may create new consumers alongside old consumers. When both consume from the same subscription, understand consumer group semantics and partition assignment. Scaling consumers beyond partition counts does not increase throughput; it simply leaves consumers idle. For queues, adding consumers can overload a downstream database if each message triggers a transaction.

### Backlogs and recovery time

Queue depth shows only message count, not how long draining will take. If arrival rate is \(\lambda_{\text{in}}\) and processing rate is \(\lambda_{\text{out}}\), backlog rate of change is roughly:

\[
\frac{dQ}{dt} = \lambda_{\text{in}} - \lambda_{\text{out}}
\]

If arrival rate exceeds processing rate over time, the backlog grows. Once an incident ends, consumers need spare capacity to drain the backlog within an acceptable timeframe. Measure oldest message age and drain rate, not just current queue depth.

### Consumer changes and message compatibility

During rolling deployments, old and new producers/consumers can run together. Message schemas must remain compatible during the transition. If the new version emits messages the old consumer cannot parse, or the new consumer cannot read older messages remaining in the queue, the rollout can leave lingering errors after deployment completes.

Use disciplined schema evolution, compatibility checks, version metadata, and a plan for in-flight/queued messages. Never purge queues or drop old messages just to clear backlogs without business approval and recovery procedures.

## 8. Assessing shared APIs and external limits

Authentication, payment, email, SMS, geocoding, or partner APIs may enforce limits by QPS, concurrency, tenant, API key, day, or month. Every new replica can generate extra background calls, health checks, token refreshes, or retries.

Collect:

- Rate limits by account, key, endpoint, and tenant.
- Concurrency limits and in-flight request caps.
- Daily/monthly quotas or aggregate usage limits.
- HTTP 429 responses, throttling, and `Retry-After` headers.
- Latency, timeouts, and error rates.
- Burst policies and quota recovery windows.
- Traffic generated by retries or background jobs.

If an API allows 100 requests/second, do not give every replica a local allowance of 100 requests/second assuming the service will accept it. Enforce a global budget. For example, with 10 replicas, a 15 req/s local limit per replica allows up to 150 req/s total, breaching the 100-req/s quota. Use distributed rate limiters or split quotas across replicas dynamically as replica count changes.

### Retry amplification

When an external API returns errors or times out, clients may retry. If many replicas retry simultaneously, traffic can surge right as the dependency degrades. One incoming request can spawn many actual downstream calls.

Practices:

- Cap retries per request and per dependency.
- Use exponential backoff with jitter.
- Honor `Retry-After` when present.
- Never retry non-recoverable errors such as auth failures or invalid payloads.
- Use idempotency keys for writes that could be resent.
- Implement circuit breakers and concurrency limits.
- Enforce a service-wide retry budget so multiple layers do not multiply retries independently.

## 9. Calculating incremental rollout load

Dependency load during rollouts can climb for several simultaneous reasons:

- Old and new versions coexist, adding up connection pools and background requests.
- New replicas boot, warm caches, load configs, and open connections.
- Readiness or startup checks call dependencies.
- Migrations, backfills, or data conversions run in parallel.
- Traffic shifts gradually while old versions still finish long-running requests.
- Retries spike when a dependency slows down.
- Background workers scale alongside APIs.
- Multiple pipelines or services release at the same time.

Model load stage by stage: pre-rollout, during surge, during traffic shift, during drain, and post-stabilization. Never simply multiply current average load by replica ratios.

### Connection budget formula

With multiple consumers sharing a database:

\[
C_{\text{total}} = \sum_{i=1}^{n} (R_i \times P_i + W_i)
\]

Where \(R_i\) is maximum concurrent replicas of consumer \(i\), \(P_i\) is max pool size per replica, and \(W_i\) is connections from that consumer's workers/jobs. Then add admin connections and consumers outside the deployment list to compare against the usable budget.

### Estimating dependency request rate

If each application request generates an average of \(k\) calls to a dependency and the application receives \(\lambda_{\text{app}}\) requests/second, dependency load is roughly:

\[
\lambda_{\text{dep}} = \lambda_{\text{app}} \times k
\]

Add health checks, background jobs, retries, and other consumers. If a new version increases database calls from 2 to 4 per request, identical traffic doubles database load.

### Headroom and safety limits

Do not plan to use 100% of nominal capacity. Leave headroom for traffic fluctuations, failovers, backups, maintenance, and other consumers. Safety thresholds must reflect SLOs and dependency behavior. For instance, a database might still accept connections at 90% `max_connections` while latency already breaches SLOs due to saturated CPU or I/O.

## 10. Compatibility checks and ordering dependency changes

When both the application and dependencies change, control the sequence. For instance, database schema changes may need to apply before the new version runs, yet the schema must stay compatible with the old version during rolling updates. A new broker message schema must be accepted by old consumers during transition.

Principles:

- Expand schemas first, deploy consumers understanding both old and new formats, then switch producers; contract schemas only after all old consumers are gone.
- Create indexes or alter database structures using low-lock, I/O-controlled methods.
- Avoid running large backfills during peak traffic without a separate resource budget.
- Throttle migration speeds and batch sizes; watch replication lag and lock wait.
- Verify API contracts, message schemas, and permissions before ramping traffic.
- Keep backward compatibility for the old version throughout the entire rollback window.

Dependency changes are often harder to roll back than application changes. Separate high-impact data or structural steps from image swaps, and verify each step before proceeding.

## 11. Load testing and pre-release rehearsals

A capacity report based only on current metrics does not prove a dependency can withstand new load. Test in a representative environment or run bounded production experiments per policy.

A useful test plan covers:

1. **Baseline:** record latency, throughput, error rate, connections, CPU, memory, I/O, and queues prior to testing.
2. **Representative workload:** use realistic read/write ratios, dataset sizes, query mixes, message sizes, and concurrency.
3. **Rollout overlap:** simulate old and new replicas running simultaneously, including startup and warm-up.
4. **Peak and burst:** test peak load and realistic short bursts.
5. **Dependency degradation:** test behavior under slow databases, rising cache misses, broker lag, or API 429s.
6. **Recovery:** measure recovery time, queue drain, and return to SLOs.
7. **Evidence:** archive results, configurations, timestamps, limits, and key metrics.

Do not run naive single-query or single-endpoint benchmarks. Workloads must mirror real transactions, data distributions, indexes, connection pools, cache hits, background jobs, and concurrency. Staging tests must document differences in data volume, cluster size, quotas, and topology compared to production.

### Bounded production rehearsals

If testing directly in production, enforce traffic caps, tenant scopes, time limits, automatic abort thresholds, and active operators. Never use real customer data outside authorized bounds. Halt the test if latency, error rates, connections, backlogs, or saturation cross approved thresholds.

## 12. Monitoring and rollout blocking decisions

Capacity assessment outcomes should yield an explicit decision:

| Status | Meaning | Action |
|---|---|---|
| PASS | Dependencies have sufficient capacity and headroom for the rollout scenario | Proceed with planned deployment |
| PASS WITH LIMITS | Meets requirements only with smaller batches, surge, concurrency, or traffic ramp speed | Adjust plan and re-verify |
| BLOCKED | A dependency exceeds limits or lacks headroom | Halt rollout, add capacity, or reduce demand |
| UNKNOWN | Missing metrics, quotas, or owner confirmation | Gather evidence; never treat as PASS |

Blocking thresholds may include:

- Post-rollout connection budget exceeds application allowance.
- Pool wait, rejected connections, or database latency already breaches thresholds.
- Database CPU, I/O, or storage shows sustained near-saturation.
- Replication lag or transaction log growth exceeds safe bounds.
- Cache memory headroom is low, evictions climb, or hot keys saturate.
- Broker backlog or oldest message age breaches SLOs.
- Remaining API rate limits cannot cover projected traffic and retries.
- Dependency owner has not confirmed capacity for a major change.
- Critical dashboards or metrics lack fresh data.

Keep monitoring dependencies during the rollout. If metrics cross thresholds, pause the next batch, slow traffic shifts, or trigger prepared mitigations. Do not wait until the main application throws errors to react.

## 13. End-to-end example: API rollout sharing a database and broker

A `fulfillment-api` service runs 8 replicas and 4 workers, sharing PostgreSQL and a message broker with other services. The team plans to roll out a new version with `maxSurge` 2.

Each API replica has a max pool of 15 connections; each worker uses up to 4 connections. During rollout, the API can reach 10 replicas. API and worker connection demand:

\[
C_{\text{app}} = 10 \times 15 + 4 \times 4 = 166
\]

Other consumers currently use 220 connections. The database has a usable budget of 450 connections after reserving slots for admin and system tasks. Estimated total demand is 386, leaving 64 connections of headroom. The team still verifies peak connections and pool behavior during startup, since new replicas may open connections concurrently.

On the broker side, the new version emits one extra message per order. The team checks producer throughput, partitions, consumer lag, and worker processing speed. If message rate increases 20% while consumer throughput stays flat, backlog can accumulate. The team must check whether new consumers can scale without pushing the database over its connection budget.

Execution sequence:

1. Record baseline database connections, query latency, CPU, I/O, replication lag, and broker lag.
2. Verify max pools, worker connections, other consumers, and admin budget.
3. Test new queries and schema compatibility with the old version.
4. Simulate 2 surge replicas and expected worker concurrency in staging.
5. Roll out one small batch while monitoring pool wait, database latency, and broker lag.
6. Increase batch size only while dependencies stay within thresholds and backlogs remain controlled.
7. Once complete, verify steady-state load and update the baseline for the new version.

If database connection wait climbs or broker lag breaches thresholds, the team pauses the next batch. After assessing impact, they can shrink pools, lower worker concurrency, or slow the rollout. Never raise connection limits automatically just to clear alerts, as that can overload the database further.

## 14. Pre-deployment dependency capacity checklist

**Inventory and scope:**

- [ ] List databases, caches, brokers, APIs, and shared services per request path.
- [ ] Identify owners, consumers, environments, SLOs, and scaling methods.
- [ ] Document limits for connections, concurrency, throughput, storage, and quotas.
- [ ] Identify other consumers whose load could change at the same time.

**Databases:**

- [ ] Sum max pools of old and new replicas, workers, jobs, and other consumers.
- [ ] Reserve connection budgets for admin, monitoring, and migrations.
- [ ] Measure active/idle/waiting connections, pool wait, and rejected connections.
- [ ] Check QPS/TPS, query latency, query plans, and lock contention.
- [ ] Check CPU, memory, cache hit, IOPS, storage latency, and transaction logs.
- [ ] Verify replication lag and migration/backfill impact.

**Caches and brokers:**

- [ ] Check cache memory headroom, hit/miss, evictions, hot keys, and network.
- [ ] Evaluate cache warm-up, stampedes, and database fallback load.
- [ ] Check broker throughput, partitions, connections, disk, and replication.
- [ ] Measure queue depth, oldest message age, consumer lag, and drain rate.
- [ ] Verify message schema compatibility between old and new producers/consumers.

**APIs and external services:**

- [ ] Identify quotas by account, key, tenant, endpoint, and time window.
- [ ] Calculate global request rate, concurrency, retries, and background traffic.
- [ ] Check 429s, `Retry-After`, timeouts, and circuit breakers.
- [ ] Enforce retry budgets and idempotency for writes.

**Testing and rollout gates:**

- [ ] Model load before rollout, during surge, during traffic shifts, and post-rollout.
- [ ] Use representative workloads including startup, warm-up, peaks, and bursts.
- [ ] Define PASS, PASS WITH LIMITS, BLOCKED, and UNKNOWN gates.
- [ ] Set batch size, `maxSurge`, and maximum concurrency based on dependencies.
- [ ] Ensure dashboards, alerts, owners, and stop procedures exist for threshold breaches.
- [ ] Re-check metrics and quotas immediately before deploying.
- [ ] Store assessment results with the change record and artifact digest.

## 15. Connecting dependency capacity to release reliability

The capacity of databases and shared services determines whether a new version can operate stably after startup and traffic shift. New replicas increase connections, queries, cache misses, messages, and external API calls. Checking only application CPU and RAM risks missing bottlenecks in shared systems and inadvertently impacting multiple services.

Thorough assessment models load across the entire rollout lifecycle, accounts for other consumers, checks limits along every dimension, and validates with representative workloads. When dependencies lack headroom, teams can lower surge, batch sizes, pools, or concurrency; add capacity; reschedule; or hold the release until safety evidence is obtained.

When capacity is governed through owned budgets, continuously observed, and linked to explicit stop conditions, deployment teams can scale applications while shielding databases, caches, brokers, and shared services from cascading overload.
