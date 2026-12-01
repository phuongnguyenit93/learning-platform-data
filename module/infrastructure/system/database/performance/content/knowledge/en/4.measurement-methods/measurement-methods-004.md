# Warming Up the System and Distinguishing Warm Cache from Cold Cache

In database performance optimization, the same query can exhibit vastly different response times between its first run and subsequent runs. The first run may need to read data pages from storage, load them into memory, and compile or choose an execution plan; later runs can leverage data and plans already residing in cache. If these two states are measured as if they were equivalent, benchmark results become difficult to interpret and can lead to wrong optimization decisions.

Within the scope of **DATABASE_PERFORMANCE**, measurement methodology must clearly describe the system state before starting, how warm-up is performed using representative load, and how to distinguish a warm cache from a cold cache. This is part of the workflow for measuring load, analyzing execution plans, inspecting data access statistics, and verifying changes to SQL, indexes, I/O, or memory. The goal is to produce results that are repeatable, explainable, and reflective of real operating conditions.

## 1. What Are Warm Cache and Cold Cache?

A **cache/buffer** holds data or intermediate results in a fast-access region to reduce repeated work. When needed data is already cached, the system typically avoids part of the storage read overhead or recomputation.

- **Cold cache** is a state where the data or structures needed by the workload are not yet present in the cache layer under consideration. The system must fetch them from a lower tier or rebuild them before proceeding.
- **Warm/hot cache** is a state where most frequently needed data or structures already reside in cache. Subsequent accesses can be served from memory or reuse prepared artifacts.
- **Warm-up** is the process of running a deliberately chosen workload to bring the required components into a steady state before starting the official measurement window.

"Cold" and "warm" must always be tied to a specific cache layer. A freshly restarted server may have a cold database buffer pool while the OS or storage subsystem still retains part of the data. A query might hit a warm data cache yet still need to generate a fresh execution plan. Therefore, never use a generic "cold start" label without specifying which layer was cooled.

## 2. Cache Layers Affecting Measurement

A data read request can traverse multiple layers. Depending on the DBMS, OS, and deployment architecture, these layers may include:

| Layer | Cached Content | Impact When Cold | What to Observe |
|---|---|---|---|
| Application cache | Query results or business objects | Application must call down to the database | Cache hits/misses, DB call count, app latency |
| Execution plan cache | Query plans or compilation metadata | Parsing, compilation, or re-optimization may occur | Compile/recompile counts, query preparation time |
| DB buffer pool/buffer cache | Data pages and index pages | Pages may have to be read from storage | Logical reads, physical reads, buffer hits, page reads |
| OS page cache | Recently read file data blocks | Device I/O may occur if pages are absent from memory | Page cache, page faults, I/O bytes, read latency |
| Storage device or service cache | Data held in controllers, nodes, or distributed storage tiers | Storage access latency may increase | IOPS, throughput, latency, and actual reads per platform tools |

Not every DBMS uses every layer in the same way. For instance, PostgreSQL uses shared buffers and can also benefit from the OS page cache; SQL Server has a buffer pool and plan caching mechanisms; MySQL's InnoDB uses a buffer pool for data and index pages. Exact names, metrics, and cache management behavior depend on version and configuration.

### Data Cache and Plan Cache Are Two Different Things

The data cache holds read data pages or blocks. The plan cache holds metadata needed to execute the query. A query can:

- Have a cached plan while the required data pages are not yet in the buffer pool.
- Have data pages in the buffer pool while needing to generate or recompile a plan.
- Have both plan and data warm.
- Have both cold after a restart or after a cache-invalidating change.

When comparing an initial run with later runs, determine which factor changed. If the first run was slow due to compilation and subsequent runs were faster, concluding "the data cache made the query faster" lacks sufficient evidence.

## 3. Why Cache State Alters Measurement Results

When data pages are absent from memory, the database may have to read them from storage into the buffer pool. This operation typically takes longer than reading pages already in memory. A query scanning a large range can generate many physical reads and compete for I/O with other queries.

When frequently accessed pages already reside in memory, queries can execute primarily via logical reads. Latency may decrease, yet it still depends on CPU, locks, rows processed, computation, network, and concurrency. A warm cache does not guarantee fast queries if the execution plan is poor or transaction contention is present.

The difference also depends on working set size. The **working set** is the set of data and structures a workload actually accesses over a time period. If the working set fits within usable cache capacity, the system can retain most needed data. If the working set far exceeds cache capacity, pages are continuously evicted and cache hit rates may drop even after the workload has run for a long time.

A high cache hit ratio also does not automatically prove a healthy system. The ratio can be high because the workload is tiny, because queries repeatedly hit the same page, or because the sample excluded heavy operations. Interpret hit ratios alongside absolute read counts, data volumes, I/O latency, and query latency.

## 4. Distinguishing Cold Measurements from Warm Measurements

The two states answer two different operational questions.

**Cold measurement** helps understand behavior when the system must load required data or structures from lower tiers. This state is useful when evaluating:

- Initial access after deployment or restart.
- Sudden read volume spikes after an idle period.
- Reporting or infrequent queries whose working set is not yet in memory.
- Performance recovery after failover or node replacement.

**Warm measurement** helps understand performance once the system is running a representative workload and commonly accessed pages are loaded. This state is suitable for evaluating:

- Steady-state latency during normal operating hours.
- Capacity to serve repetitive workloads.
- Effectiveness of indexes and SQL changes once the system stabilizes.
- Ability to maintain cache residency under concurrency and sustained load.

Cold and warm results should be reported separately as two distinct groups. Do not combine a single cold run with hundreds of warm runs into one average, because that number depends on the ratio of runs in each state and clearly represents neither scenario.

## 5. Defining Warm-Up Targets Before Measuring

Warm-up is not simply running a query a few times and starting the timer. You must define what criteria indicate that the workload has reached a sufficiently steady state.

First, describe the workload to warm up:

- Critical transaction and query groups.
- Relative frequency of each group.
- Parameter distribution and data selectivity.
- Frequently accessed tables, partitions, and indexes.
- Expected concurrency level.
- Operating duration to simulate.
- Data volume and working set size close to the real environment.

Next, select signals to confirm warm-up completion. A combination of criteria can be used:

1. Physical reads or storage read volume settles to a steady level for the running workload.
2. Logical reads per transaction do not fluctuate abnormally between measurement windows.
3. p50, p95, and p99 latencies stabilize across multiple consecutive windows.
4. Cache residency or buffer hit ratio for target datasets reaches a steady band, if the DBMS exposes appropriate metrics.
5. CPU, I/O, and queues no longer fluctuate from the cache-loading process itself.
6. Completion rate, errors, and timeouts show that warm-up is not overloading the system.

There is no universal cache hit percentage or fixed warm-up duration that fits every system. Choose criteria tailored to your workload and document them in the report so others can repeat the measurement.

## 6. Designing a Representative Warm-Up Workload

A good warm-up workload must reproduce the access patterns the system will encounter during the measurement window. Repeatedly running one small `SELECT` statement may warm a few pages without representing a system with diverse transaction types.

For example, a retail application might have operation groups such as:

- Looking up products by code and by category.
- Reading inventory and pricing by store.
- Creating orders and updating statuses.
- Reading customer transaction history.
- Running daily or regional reporting queries.

If you warm up only by looking up one popular product, the cache may hold a tiny subset of pages while inventory data, history indexes, and reporting partitions remain cold. Subsequent measurements will then reflect a skewed workload.

Draw access distributions from sanitized logs, traces, or query statistics. Use representative parameters: common values, rare values, wide and narrow date ranges, and records with many or few related entities. Using a single fixed parameter can warm the cache for one data branch while leaving the rest cold.

### Avoiding Warm-Ups That Mutate Business Data

For read queries, representative operations can run against test or read-only data. For write transactions, you need isolated data, rollbackable transactions, or state-restoration mechanisms so you do not inadvertently create orders, payments, or inventory updates.

Some write transactions warm data pages while simultaneously mutating state, generating logs, dirtying buffers, and triggering checkpoints. Therefore, replaying a full write stream on a live database should not be treated as harmless warm-up. Use a restorable test environment or scripts designed for safety.

## 7. Warm-State Measurement Procedure

A warm measurement procedure can be structured into the following steps:

1. **Fix configuration:** record DBMS version, memory settings, pool sizes, indexes, statistics, application version, and workload configuration.
2. **Prepare data:** use the same snapshot or datasets with equivalent size and distribution across compared runs.
3. **Start and verify:** confirm services are ready, connections work, and no maintenance events or unusual background loads are active.
4. **Run warm-up:** drive the representative workload at the target concurrency; exclude warm-up time from the official measurement window.
5. **Verify steady-state criteria:** check physical reads, latency percentiles, cache/buffers, CPU, I/O, and queues over multiple windows.
6. **Run official measurement:** keep workload, duration, and concurrency unchanged; collect metrics over the same interval.
7. **Repeat:** perform multiple runs to observe variance; explicitly record whether caches are retained between rounds.

Example pseudocode illustrating the boundary between warm-up and official measurement:

~~~text
prepare_database_with_known_dataset()
verify_configuration_and_background_activity()

start_warmup()
run_representative_workload(duration_or_until_stable)
stop_warmup()

if not warmup_criteria_met:
    mark_run_invalid_or_continue_warmup()

start_measurement_window()
run_same_workload_at_target_concurrency()
collect_latency_errors_reads_cpu_io_and_cache_metrics()
stop_measurement_window()

save_run_metadata_and_results()
~~~

Steady-state criteria must be defined before running. If an operator picks the measurement start point after viewing results, the measurement easily becomes biased.

## 8. Cold-State Measurement Procedure

Cold measurement is harder to standardize because multiple cache layers lie outside direct application control. Restarting the database process may clear part of its internal cache, yet data can remain in the OS page cache or storage subsystem cache. Conversely, rebooting a server affects the environment and still does not always produce a completely cold state.

A cold measurement can be organized in an isolated test environment:

1. Prepare a dataset that can be restored to an identical starting state.
2. Clearly specify which layer to cool: DB data cache, plan cache, application cache, or the entire read path.
3. Use re-initialization mechanisms supported by the DBMS or platform inside the test environment.
4. Document cache layers that cannot be cooled or cannot be verified.
5. Run the exact defined workload and parameters; record the first run separately from subsequent runs.
6. Restore the initial state before the next iteration if the goal is comparing multiple cold starts.
7. Report actual conditions rather than labeling a measurement "completely cold" when page cache or storage cache still retains data.

Never flush global caches, reboot servers, or force the OS to drop memory pages on a production system solely to take a cold measurement. Such actions can degrade performance for other applications and trigger unexpected operational incidents. Use a controlled benchmark environment, a data copy, or an approved maintenance procedure.

### Cold Cache Does Not Equal Every Query's First Run

A first run can be affected by factors beyond data caching: new connections, TLS handshakes, session creation, library loading, application-tier JIT, plan compilation, pool initialization, and background tasks. When aiming to measure only the data cache, hold these factors constant or measure each component separately.

For example, you can pre-warm the connection pool and verify stable connections while initializing the data cache to the intended test state. If the objective is measuring end-to-end application cold-start experience, record all initialization steps as part of the measurement and clearly state that scope.

## 9. Selecting Metrics to Confirm Cache Warmth or Coldness

Do not rely on a single metric. Combine data from the application, DBMS, OS, and storage layer.

| Metric | Possible Signs When Cold | Possible Signs When Warm | Interpretation Limits |
|---|---|---|---|
| Physical reads / storage page reads | Increases when pages are absent from buffers or lower caches | Decreases when frequently used pages stay cached | Counting rules vary by DBMS; know the scope |
| Logical reads | May be high if the query processes many pages | May remain stable across runs | Logical reads do not prove pages came from storage |
| Buffer/cache hit | May be low during data loading phase | May rise once the working set is retained | Aggregate ratios can hide a poor query group |
| Read latency and I/O queue | May rise when physical reads occur | May drop when most reads are served from memory | Affected by multiple workloads sharing storage |
| p95/p99 latency | May be high on initial run | May drop and stabilize | Also depends on locks, CPU, network, and concurrency |
| CPU and compile time | May spike when building plans or loading metadata | May drop if plans are reused | Data cache and plan cache must be separated |
| Cache eviction / page turnover | May be high with large working sets or heavy warm-up | May be lower when the working set fits | Must be interpreted alongside capacity and eviction policy |

When reporting, save both absolute values and ratios. For instance, a 99% cache hit rate across 100 reads differs greatly from 99% across billions of reads; the remaining physical reads and their latency can have vastly different impacts.

## 10. Example: Measuring a Product Catalog Query

Suppose a query reading product catalogs by category has 180 ms latency on the first run and drops to 25 ms on subsequent runs. Looking at these two numbers alone is not enough to conclude the cause.

A systematic investigation approach:

1. Record the execution plan, rows returned, logical reads, physical reads, and query CPU time.
2. Compare buffer pool and page cache metrics before, during, and after the first run.
3. Check query compilation or preparation time to see if plan generation incurred significant cost.
4. Re-run with the same parameters and data, observing whether physical reads drop while logical reads remain relatively steady.
5. Change parameters to access a different product category to see if latency reduction repeats or only occurred for a loaded subset of pages.
6. Run a multi-user workload to determine whether loaded pages stay in cache under realistic concurrency or are continually evicted.

If physical reads drop sharply and latency falls accordingly, data caching may explain part of the difference. If physical reads barely change while compile time drops, the difference may stem from plan caching. If both remain steady yet p99 rises under multi-user concurrency, investigate CPU, locks, I/O queues, and other resources.

## 11. Common Mistakes in Warm-Up and Cache Measurement

- **Running a single query for warm-up:** only a tiny fraction of the working set is loaded, making results unrepresentative.
- **Warming up with overly common parameters:** cache warms only for frequent data while rare cases stay cold.
- **Starting measurement after a fixed timer:** that duration may be too short for large datasets or too long for small workloads. Verify steady-state criteria instead.
- **Mixing cold and warm runs:** the resulting average is hard to interpret and depends on the count of runs in each state.
- **Using cache hit ratio as sole proof:** a high ratio can still coexist with bad p99, heavy I/O, or cache misses on a critical query.
- **Assuming DB restart cools everything:** OS page cache and storage cache may still retain data.
- **Running warm-up with excessive load:** cache loading can trigger I/O bursts, grow queues, and evict other useful pages.
- **Changing configuration between runs:** differing buffer sizes, connection counts, statistics, or indexes invalidate direct comparisons.
- **Ignoring background tasks:** checkpoints, backups, vacuum, compaction, replication, or maintenance can distort I/O and latency.
- **Reading results without metadata:** omitting cache state, startup timing, workload, and load levels makes measurements hard to reproduce.

## 12. Using Cache Results to Evaluate SQL and Index Changes

When tuning SQL or designing indexes, measure both cold and warm states if both occur in production.

A new index can reduce pages read and speed up queries in a cold state. However, indexes also increase data size, write overhead, and memory pressure. If you measure only with a warm cache, already-low storage reads may obscure index benefits; conversely, measuring only cold runs may overestimate benefits for workloads that run primarily out of cache.

Compare before and after changes using the same procedure:

- Use the same data snapshot, DBMS version, and configuration.
- Update or collect statistics using the same procedure.
- Run cold measurements in a restorable environment and document controlled cache layers.
- Warm up using the same workload, parameter distribution, and concurrency level.
- Measure p50, p95, p99, throughput, logical reads, physical reads, CPU, I/O, and index size.
- Test both read queries and write operations impacted by the index.
- Repeat enough rounds to assess variance; keep warm-up exclusion rules consistent.
- Verify query output and transactional correctness after adjustments.

Do not declare a change good solely because a warm run is faster. Determine whether performance improved due to a better plan, fewer pages read, cached data, or another load condition changing.

## 13. Recording Measurement Conditions for Reproducibility

Every benchmark run should have a concise profile covering:

| Field to Save | Content |
|---|---|
| Measurement goal | Cold start, warm steady state, or cache retention under load |
| Cache scope | Application cache, plan cache, buffer pool, page cache, or storage tier |
| Preparation method | Restart, snapshot restore, warm-up workload, or unchanged state |
| Data | Size, distribution, snapshot, and statistics state |
| Workload | Query groups, read/write ratio, parameters, and frequency distribution |
| Load | Concurrent users, request rate, and duration |
| Warm-up criteria | Selected steady-state conditions and required consecutive windows |
| Metrics | Latency percentiles, throughput, reads, cache, CPU, I/O, errors, and timeouts |
| Background tasks | Backups, checkpoints, vacuum, replication, or related events |
| Limitations | Cache layers that cannot be cooled, observed, or controlled |

This metadata helps separate real performance changes from environmental differences. When comparing multiple runs, review measurement conditions before comparing numbers.

## 14. Measurement Execution Checklist

- [ ] Clearly defined whether measuring data cache, plan cache, or end-to-end cold start.
- [ ] Described all cache layers present in the architecture.
- [ ] Prepared equivalent data and configuration across runs.
- [ ] Warm-up workload reflects real query groups, parameters, and working set.
- [ ] Write transactions during warm-up do not unintentionally alter business data.
- [ ] Warm-up completion criteria defined upfront and checked with multiple metrics.
- [ ] Warm-up duration excluded from the official benchmark window.
- [ ] Cold runs executed in a controlled, restorable environment with documented cache boundaries.
- [ ] Never flushed caches or restarted production infrastructure solely for benchmarking.
- [ ] Warm and cold results reported separately with p50, p95, p99, and read counts.
- [ ] Recorded CPU, I/O, memory, cache evictions, errors, and timeouts.
- [ ] Repeated measurements and saved metadata for reproducibility.
- [ ] After SQL or index changes, verified read performance, write performance, and data correctness.

Warming up the system ensures measurements reflect steady-state operation, while cold measurements reveal the cost when required data or structures are not yet cached. Both states are valuable when properly scoped and experimentally controlled. By combining a representative workload, clear warm-up criteria, multi-layer metrics, and thorough metadata, engineering teams can explain run-to-run differences and reliably evaluate changes to SQL, indexes, memory, and I/O.
