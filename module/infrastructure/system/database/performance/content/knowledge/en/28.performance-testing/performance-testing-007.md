# Using pgbench, sysbench, or DBMS-Appropriate Load Generators

A database performance test is only meaningful when the tool generates a load close to the question you need to answer. `pgbench` fits testing PostgreSQL with built-in transactional workloads or custom SQL scripts; `sysbench` is commonly used to generate synthetic OLTP workloads on DBMSs supported by your build; HammerDB, YCSB, or custom load generators may fit other engines, data models, and application behaviors better. Picking the wrong tool or an unrepresentative workload can yield impressive TPS numbers that do not reflect real-world production capacity.

This lesson belongs to the **Performance Testing** chapter of the **DATABASE_PERFORMANCE** module. The **DATABASE_PERFORMANCE** module teaches database performance optimization based on load measurement, execution plans, statistics, and data access mechanisms; its content covers index design, SQL tuning, identifying transaction contention, I/O and memory bottlenecks, and verifying results after tuning. Therefore, using `pgbench`, `sysbench`, or a suitable load generator must tie back to specific measurement goals, workload mix, datasets, concurrency, latency percentiles, DB resources, and reproducibility.

## 1. Choosing a Tool Based on the Question to Answer

Before installing or running a tool, clarify what you need to learn:

- How many transactions per second can the database handle under a basic OLTP workload?
- Does changing an index or configuration improve a specific query?
- How do throughput and p95/p99 change as concurrent clients increase?
- Can the system sustain a specific read/write ratio, hot-key distribution, and transaction mix?
- Is connection setup, the connection pool, or SQL execution causing the slowdown?
- How does an analytical query engine handle large scans, joins, and aggregations?
- Does the entire application meet SLOs when real users send requests?

No single tool answers every question well. Database-level benchmark tools isolate most of the time spent inside the DB, but they do not necessarily simulate application logic, connection pools, serialization, or think time. API-level load generators reflect the end-to-end path, yet without telemetry it is hard to tell whether the bottleneck is the DB or another layer.

| Tool / Tool Group | Suitable Ecosystem & Workload | Strengths | Limitations to Keep in Mind |
|---|---|---|---|
| `pgbench` | PostgreSQL; basic OLTP, read-only, read-write, and custom SQL scripts | Ships with PostgreSQL client tools; easy control over clients/threads, duration, rate, and logging | Default workload does not represent every app; does not simulate app connection pools natively |
| `sysbench` | Primarily synthetic OLTP benchmarks on build-supported DB drivers, commonly MySQL | Multiple built-in Lua workloads; easy to vary threads, duration, dataset size, and access distributions | Must verify driver and version; default workloads may differ from real schemas/queries |
| HammerDB | SQL Server, Oracle, PostgreSQL, MySQL/MariaDB, and version-supported platforms | TPROC-style OLTP and warehouse workloads; drives multi-client load | Requires understanding schema, config, and result interpretation; outputs are not automatically certified TPC results |
| YCSB | Key-value/NoSQL and databases with matching bindings | Easy to configure read/update/insert ratios, key distributions, and multi-client workloads | Does not substitute for SQL join/multi-statement transaction benchmarks if bindings lack them |
| Custom JDBC / app generator | Java services, drivers, connection pools, and real transaction logic | Accurately reproduces real queries, parameters, pooling, retries, and business flows | Must build correctness checks, load pacing, percentiles, and reporting yourself; easy to misdesign |
| HTTP/API load generator | End-to-end testing through the application | Measures user-facing latency, queues, serialization, and downstream dependencies | Requires tracing/metrics to separate DB time from app, network, and external services |

### 1.1. Distinguishing Database Benchmarks from Application Benchmarks

A **database benchmark** sends queries directly to the database to measure SQL, transaction, I/O, and DB concurrency capacity. It usually bypasses part of service logic and may connect directly.

An **application benchmark** sends requests through APIs or executes complete business flows. It includes application thread pools, connection pools, validation, serialization, caching, networking, and the database. This tests end-to-end SLOs, though tracing is needed to see where time is spent.

A sound evaluation workflow often runs both in sequence: benchmark the database to understand DB limits, then benchmark the application to confirm the full system handles realistic load.

## 2. Defining Objectives and Hypotheses Before Running

A benchmark must answer a testable question. For example:

> When raising `max_connections` from 200 to 300, does throughput increase while p99 and lock waits stay within limits?

Or:

> Does the composite index `(customer_id, created_at)` reduce logical reads and p95 for the order-history lookup query?

Document explicitly:

- **Target metrics:** throughput, p95/p99, error rate, CPU, I/O, or query latency.
- **Workload:** SELECT/INSERT/UPDATE/DELETE ratios, transaction types, and query mix.
- **Input load:** client count, concurrency, or offered rate.
- **Data:** row counts, table/index sizes, key distribution, and working set.
- **Measurement scope:** direct database, proxy/pooler, or end-to-end API.
- **Hypothesis:** which change is expected to move which metric and why.
- **Success criteria:** latency, throughput, error, and resource thresholds.

Do not run a tool with defaults and save only the final TPS line. That single number tells you nothing about what workload ran, whether data fit in RAM, whether errors occurred, or whether the system saturated.

## 3. Designing a Representative Workload

The workload determines benchmark quality. A tool can emit thousands of requests per second, yet if those requests do not resemble real behavior, results carry little value.

### 3.1. Defining the Transaction Mix

An OLTP workload may include:

- Primary-key point lookups.
- Time- or status-based range scans.
- INSERTing new records.
- UPDATEing single rows or small groups of rows.
- DELETE/cleanup operations.
- Multi-statement read-then-update transactions.
- Aggregate or reporting queries running alongside OLTP.

Illustrative sample ratios:

| Operation Group | Share |
|---|---:|
| Point SELECT | 55% |
| Range SELECT | 20% |
| INSERT | 10% |
| UPDATE | 12% |
| DELETE | 3% |

These are examples only. Use query statistics, application traces, or access logs to estimate the true mix. If the system has a critical yet infrequent transaction, it may still require its own dedicated test.

### 3.2. Data Distributions and Hot Keys

Uniform random access can differ vastly from real data. In practice, a handful of customers, tenants, or products may receive most requests. Hot keys intensify contention on the same rows, index pages, or shards.

Common distributions:

- Uniform: keys have roughly equal probability.
- Zipfian: a small subset of keys is accessed very frequently.
- Gaussian/normal: values cluster around a central region.
- Pareto or skewed: a small fraction of keys accounts for most accesses.

Select a distribution matching observed data. Benchmarking solely with uniform access when production has hot tenants can underestimate lock contention and hotspots.

### 3.3. Data Size and Working Set

Document:

- Row count per table.
- Total data and index size.
- Expected hot working set.
- Whether data fits in buffer pools/OS cache.
- Ratio of historical to recent data.
- Payload sizes and row widths.

A dataset that is too small may fit entirely in RAM, turning the benchmark primarily into a CPU and lock test. A dataset far larger than storage capacity lets I/O dominate. Both are valid if that matches the question under test, provided it is clearly documented to avoid invalid comparisons.

### 3.4. Transactions Must Preserve Semantics

Benchmarks must run the same statement counts, isolation levels, commit frequency, and update logic as the target workload. A SELECT-only test cannot prove the system handles read-write transactions. A single-row update test does not represent a transaction that reads balances, validates conditions, and updates multiple tables.

Ensure valid inputs and verify writes do not bloat data unexpectedly. If tests repeatedly hit the exact same key or row, contention may be artificially higher or lower than production depending on goals.

## 4. Load Concepts to Master

### 4.1. Concurrency and Client Count

Concurrency is the number of operations/transactions actively executing simultaneously. The configured client count in a tool does not always equal active transactions at the DB: clients may wait for responses, sleep for think time, or wait on connections.

Raising concurrency initially boosts throughput, but past a point the system saturates. Throughput then plateaus while latency and queueing keep climbing.

### 4.2. Closed-Loop vs. Open-Loop

**Closed-loop load:** each client sends the next request only after the previous request finishes. When the system slows down, request submission rate drops automatically. This makes load easy to drive by fixed client count, yet it masks incoming demand when latency spikes.

**Open-loop load:** the load generator schedules requests at a configured offered rate, largely independent of prior request completion times. This reveals how the system responds to fixed incoming demand, though queues and backlog limits must be managed.

| Characteristic | Closed-loop | Open-loop / Rate-controlled |
|---|---|---|
| Control knob | Concurrent client count | Incoming request rate |
| When DB slows down | Submission rate drops automatically | Offered rate holds until generator/queue hits limits |
| Suitable question | Throughput at a specific concurrency level | Ability to serve a fixed incoming load / SLO |
| Risk | Can mask queueing and unmet demand | Can build backlogs or suffer coordinated omission if generator falls behind |

### 4.3. Offered Load and Completed Throughput

- **Offered load:** transactions/requests the generator attempts to submit per second.
- **Completed throughput:** transactions/requests completing successfully per second.
- **Error/timeout rate:** fraction of requests failing or missing deadlines.

When saturated, offered load can exceed completed throughput. The gap reflects backlogs, rejected load, or timed-out requests. Reporting completed TPS without offered rate and error rate masks overload.

### 4.4. Coordinated Omission

Coordinated omission occurs when a load generator sends a new request only after the previous one completes, so whenever the system stalls or slows down, the generator stops collecting samples too. Latency histograms then miss intervals when requests would have arrived and waited.

To mitigate this, use rate-controlled/open-loop tests when measuring against a fixed offered load, record schedule lag and backlogs, or use tools with clearly documented coordinated-omission correction. Never directly compare percentiles from two tools that measure latency differently.

## 5. Reproducible Benchmarking Workflow

A benchmark run should follow a consistent sequence:

1. **Prepare environment:** record DB version, driver, OS, CPU/RAM, storage, network, DB config, and topology.
2. **Generate data:** use a dataset with scale, distribution, and indexes matching the question.
3. **Verify correctness:** run sample transactions and check outputs and constraints.
4. **Stabilize system:** check background jobs, replication lag, vacuum/checkpoints, backups, and unexpected workloads.
5. **Warm-up:** run priming load to warm code paths, connections, and caches per the scenario.
6. **Ramp-up:** raise clients or offered rate gradually to avoid unrepresentative load spikes.
7. **Measurement window:** measure long enough for ample samples and steady-state behavior.
8. **Cool-down:** stop load emission, let queues/transactions drain, and collect final metrics.
9. **Repeat:** run multiple iterations under identical conditions; report medians and variance.
10. **Compare:** change only one primary variable per experiment and preserve raw outputs.

### 5.1. Warm-Up and Cache State

Warm-up primes buffer pools, OS page caches, plan caches, connection pools, and JIT/code paths. If targeting steady-state workloads, warm-up is mandatory. If targeting startup/cold-cache behavior, measure separately and document which caches were cooled.

Restarting the database does not guarantee cold OS page caches or storage controller caches. Never flush caches on production systems just to run a cold-cache benchmark.

### 5.2. Ramp-Up and Steady State

Ramp-up steps load gradually—for instance 8, 16, 32, 48, 64 clients. Each tier needs enough hold time for queues, caches, and resources to stabilize. Once saturated, pushing concurrency much higher is often pointless; post-saturation tiers mostly inflate latency without adding insight.

### 5.3. Repetitions and Confidence

Run at least several independent iterations for each key configuration, especially in noisy environments. Report median, p95/p99, and run-to-run variance. A single unusually good run is never enough to draw conclusions.

## 6. Using pgbench to Test PostgreSQL

`pgbench` is a benchmark tool bundled with PostgreSQL client utilities. It generates transactional workloads and lets you tune clients, threads, duration, offered rate, query scripts, and connection behavior.

### 6.1. Checking the Tool and Connectivity

Check version:

```bash
pgbench --version
pgbench --help
```

Confirm the client can connect to the test database using the intended host, port, user, TLS, and authentication mode. Use a dedicated database for benchmarking; never initialize benchmark tables in a production database holding live business data.

Example connection parameters:

```bash
export PGHOST=127.0.0.1
export PGPORT=5432
export PGUSER=bench_user
export PGDATABASE=pgbench_test
```

On Windows, set environment variables in PowerShell or pass `-h`, `-p`, and `-U` directly to `pgbench`. Never place real passwords in shell history or shared documentation; use your environment's secure credential mechanisms.

### 6.2. Initializing a Sample Dataset

Create the test database first, then initialize the standard pgbench schema:

```bash
createdb pgbench_test
pgbench -i -s 50 pgbench_test
```

`-i` initializes benchmark tables; `-s 50` sets a scale factor of 50. `pgbench_accounts` holds roughly 100,000 rows per scale factor unit, so scale 50 creates around 5 million accounts. Other benchmark tables scale according to pgbench's built-in rules.

The scale factor must be large enough for the question under study. If the dataset is many times smaller than the production working set, cache hits will be artificially high. If it exceeds RAM, monitor storage and I/O. Initialization and loading belong to preparation, not the benchmark measurement window.

### 6.3. Running the Default Workload

Example running 16 clients, 4 worker threads for 5 minutes while printing progress every 10 seconds:

```bash
pgbench -c 16 -j 4 -T 300 -P 10 pgbench_test
```

Options:

- `-c 16`: number of concurrent clients.
- `-j 4`: number of pgbench worker threads.
- `-T 300`: run duration of 300 seconds.
- `-P 10`: print progress every 10 seconds.

The default workload simulates a TPC-B-like transaction involving reading and updating accounts plus related tables. It can induce contention on benchmark tables/counters. This is a synthetic workload, not a complete model for every application.

### 6.4. Selecting Read-Only or Other Variants

Read-only example:

```bash
pgbench -S -c 32 -j 8 -T 300 -P 10 pgbench_test
```

`-S` selects the select-only workload. Other built-in scripts such as simple-update or custom SQL scripts can be used. Check `pgbench --help` for your exact version to confirm supported flags.

Do not compare read-only TPS against read-write TPS and claim one configuration is faster if the workloads serve different goals. Read-only does not generate the same WAL, locking, index maintenance, or commit work as write workloads.

### 6.5. Controlling Offered Rate

Use `-R` to throttle the scheduled transaction rate:

```bash
pgbench -c 32 -j 8 -T 300 -R 500 -P 10 pgbench_test
```

Here, `pgbench` attempts to submit roughly 500 transactions per second. If the database falls behind, schedule lag and latency climb. When rate-limiting, inspect the latency/schedule-delay output per your version's docs rather than looking only at completed TPS.

### 6.6. Timing Individual Commands and Logging

```bash
pgbench -c 16 -j 4 -T 180 -r -l pgbench_test
```

- `-r`: reports average per-statement latency for each command in the script.
- `-l`: logs individual transactions for post-run analysis.

Logs grow large under high load. Enable only the detail you need and store logs on a filesystem with ample capacity. Transaction logs help analyze latency distributions, though you still need DB metrics to understand CPU, I/O, locks, and checkpoints.

### 6.7. Measuring New Connection Overhead

By default, `pgbench` keeps client connections open across the run. Passing `-C` opens a fresh connection for every transaction:

```bash
pgbench -C -c 16 -j 4 -T 120 pgbench_test
```

Comparing runs with and without `-C` helps estimate connection setup overhead in the test environment. However, it does not replicate an application's connection pool; real application drivers, TLS, auth, and pool lifecycles differ. Measure connection creation, pool acquisition, and SQL execution separately when evaluating applications.

### 6.8. Custom SQL Scripts

Create `lookup.sql`:

```sql
\set aid random(1, 5000000)
SELECT abalance
FROM pgbench_accounts
WHERE aid = :aid;
```

Run it:

```bash
pgbench -f lookup.sql -c 32 -j 8 -T 300 -M prepared pgbench_test
```

`-f` specifies the script. `-M prepared` uses pgbench's prepared query mode as supported by your version. Multiple scripts can be weighted to simulate a mix, provided shares and semantics match the target workload.

With custom scripts, verify transaction boundaries, parameter data, key probabilities, returned row counts, and error behavior. A script doing only primary-key SELECTs does not represent multi-table joins or multi-update transactions.

### 6.9. Interpreting pgbench Output

Common lines include:

- `tps`: transactions per second, often reported both including and excluding connection time depending on mode.
- `latency average`: mean transaction duration.
- `initial connection time`: startup connection setup time in certain modes/reports.
- `latency stddev`: latency standard deviation.
- `number of failed transactions`: count of failed transactions.
- `skipped`: transactions skipped in certain rate-scheduling or latency-limit scenarios.

Field names and calculation details vary across versions and flags. Check the output descriptions and documentation for your exact version. Never declare high TPS a success if failed transactions, skipped transactions, or latencies breach SLOs.

## 7. Using sysbench for Synthetic OLTP Workloads

`sysbench` is a multi-purpose benchmarking framework driven by Lua workloads. It is widely used for CPU, memory, file I/O, and OLTP database tests. For databases, verify which drivers are compiled into your build and confirm version-specific syntax.

### 7.1. Verifying Drivers

```bash
sysbench --version
sysbench --help
sysbench --db-driver=help
```

Never assume every `sysbench` build supports every DBMS. Common builds include the MySQL driver; other engines may require custom builds or plugins. If your DBMS is unsupported directly, pick a tool with native bindings or write a generator using JDBC/official drivers.

### 7.2. Preparing a MySQL-Compatible Database

Example using a `sysbench` OLTP workload against MySQL:

```bash
sysbench oltp_read_write \
  --db-driver=mysql \
  --mysql-host=127.0.0.1 \
  --mysql-port=3306 \
  --mysql-user=bench_user \
  --mysql-db=bench_db \
  --tables=8 \
  --table-size=100000 \
  prepare
```

`prepare` creates the tables and data needed for the workload. Create the test database beforehand, grant least-privilege permissions, and use secure credentials. Confirm exact option names and script requirements against your installed `sysbench` version.

### 7.3. Running a Read-Write Workload

```bash
sysbench oltp_read_write \
  --db-driver=mysql \
  --mysql-host=127.0.0.1 \
  --mysql-port=3306 \
  --mysql-user=bench_user \
  --mysql-db=bench_db \
  --tables=8 \
  --table-size=100000 \
  --threads=16 \
  --time=300 \
  --warmup-time=60 \
  --report-interval=10 \
  --percentile=95 \
  run
```

Key flags:

- `--threads=16`: number of worker threads generating load.
- `--time=300`: measurement duration after warm-up as handled by the script/version.
- `--warmup-time=60`: warm-up duration.
- `--report-interval=10`: report progress every 10 seconds.
- `--percentile=95`: latency percentile to report.
- `--tables` and `--table-size`: dataset scale.

Sysbench reports events/s, transactions/s, average latency, percentiles, errors, and thread fairness stats. Save full output and compare identical setups rather than copying only a single transactions-per-second line.

### 7.4. Choosing the Right Workload

Common OLTP scripts:

| Workload | General Purpose |
|---|---|
| `oltp_read_only` | Read-focused transactions |
| `oltp_read_write` | Mixed reads and writes |
| `oltp_write_only` | Write-focused transactions |
| `oltp_point_select` | Key-based point lookups |
| `oltp_update_index` | Updates to indexed columns |
| `oltp_update_non_index` | Updates to unindexed columns |
| `oltp_insert` | Record inserts |
| `oltp_delete` | Record deletes |

Available scripts depend on your `sysbench` version and bundled scripts. Check what is installed locally instead of assuming every name exists.

### 7.5. Changing Access Distributions

Sysbench supports random access modes such as uniform and certain skewed patterns depending on script/version. Changing distributions alters cache locality, index page contention, and hot-row contention. Run at least one distribution close to real data if you have key-access frequency statistics.

### 7.6. Post-Test Cleanup

```bash
sysbench oltp_read_write \
  --db-driver=mysql \
  --mysql-host=127.0.0.1 \
  --mysql-port=3306 \
  --mysql-user=bench_user \
  --mysql-db=bench_db \
  --tables=8 \
  --table-size=100000 \
  cleanup
```

Run `cleanup` only inside the dedicated benchmark database. Double-check the target database/schema before deleting benchmark data.

## 8. When to Use HammerDB, YCSB, or Custom Generators

### 8.1. HammerDB

HammerDB provides OLTP and data-warehouse workloads across many DBMSs. Its TPROC-C and TPROC-H workloads are modeled after standardized patterns to compare system behaviors. However, running HammerDB does not automatically produce officially certified TPC-C/TPC-H results. Official benchmark claims require adhering to formal specification rules, configurations, and audit processes.

Choose HammerDB when you need richer workloads than a simple script or want to compare supported engines on a consistent workload pattern. You still need to tune schema, scale, virtual users, and think time to match your goals.

### 8.2. YCSB

YCSB is commonly used to compare storage/NoSQL systems on key-value workloads with tunable read/update/insert/scan mixes and key distributions. It works well when your engine has an appropriate binding and questions center on key-value access.

YCSB does not natively represent multi-join SQL, foreign keys, multi-statement transactions, or analytical queries. Pick bindings and workloads aligned with your database's semantics.

### 8.3. JDBC Load Generators or Custom Generators

When you need to reproduce a Java application faithfully, build a generator using JDBC and a connection pool matching production. A custom generator should include:

- Controlled parameter datasets and access distributions.
- Explicit transaction mixes and request cadences.
- Configurable workers/concurrency or a rate scheduler.
- Separate timing for pool acquisition, connection creation, statement execution, and commit.
- Latency histograms with p50/p95/p99.
- Counters for errors, timeouts, retries, and wrong results.
- Warm-up, ramp-up, measurement windows, and cooldown.
- Saved, reproducible configurations.

If using HTTP load generators such as k6, Gatling, or JMeter against an API, measure end-to-end latency alongside DB traces. Never use API metrics alone to draw database throughput conclusions without separating application CPU, caching, networking, and downstream dependencies.

## 9. Selecting Concurrency Levels and Finding Saturation

Do not test at just one client count. Step load up incrementally:

| Step | Illustrative Clients/Threads | Question |
|---|---:|---|
| 1 | 1–4 | What is baseline latency and single-transaction cost? |
| 2 | 8 | Does throughput scale nearly linearly? |
| 3 | 16 | Where do CPU, I/O, locks, and latency start climbing? |
| 4 | 32 | Does throughput keep climbing or level off? |
| 5 | 64 | Do queueing, p95/p99, and errors spike sharply? |
| 6 | 128 | Is measuring past saturation still useful or merely causing overload? |

These counts are examples; pick steps based on CPU, DB connection limits, workload, and real capacity. Stop stepping up once SLOs are breached, errors climb, or resources remain chronically overloaded.

### 9.1. Throughput and Latency Curves

At low load, raising concurrency increases throughput. Once a resource saturates, throughput slows or plateaus while latency grows from queueing. Pushing further can spike errors/timeouts and even drive completed throughput downward.

<table>
  <thead>
    <tr><th>Load Region</th><th>Throughput</th><th>Latency</th><th>Interpretation</th></tr>
  </thead>
  <tbody>
    <tr><td>Underloaded</td><td>Scales with load</td><td>Low and steady</td><td>Spare capacity remains</td></tr>
    <tr><td>Near saturation</td><td>Slowing gains</td><td>Starts rising quickly</td><td>Queueing/resource contention emerging</td></tr>
    <tr><td>Saturated</td><td>Flat plateau</td><td>High, long tail</td><td>Resource caps throughput</td></tr>
    <tr><td>Overloaded</td><td>Flat or declining</td><td>Very high, frequent timeouts</td><td>Backlogs and errors degrade efficiency</td></tr>
  </tbody>
</table>

### 9.2. Pool Size and Database Concurrency

Client count in `pgbench`/`sysbench` does not necessarily equal active DB sessions at every instant. Monitor actual connections, active sessions, waiting sessions, and pool queues. Adding clients can elevate lock contention or memory grants well before CPU hits 100%.

## 10. Collecting Database and OS Metrics

A benchmark recording only TPS and latency will not reveal the bottleneck. Collect these metric groups on aligned timestamps:

| Group | Metrics |
|---|---|
| Workload | Offered rate, completed TPS/QPS, transaction mix, errors, timeouts |
| Latency | p50, p95, p99, max, schedule delay, and pool wait if applicable |
| CPU | User/system CPU, run queues, DB worker utilization |
| Memory | Available RAM, DB memory, buffer/cache usage, swap, memory grants |
| Storage | Read/write IOPS, throughput, latency, queue depth, temp spills |
| Database | Active sessions, connections, logical/physical reads, buffer hits, WAL/redo, checkpoints |
| Concurrency | Lock waits, deadlocks, latch/buffer waits, transaction age |
| Replication | Replica lag, commit/quorum waits if applicable |
| Network | RTT, bytes, retransmissions, connection failures |

Take snapshots before, during, and after the test. Compute deltas across the measurement window; cumulative counters since DB startup cannot be compared directly across runs of differing durations.

### 10.1. PostgreSQL Metrics

For PostgreSQL, combine:

- `pg_stat_database`: transactions, block hits/reads, and per-database statistics.
- `pg_stat_statements`: query calls, execution times, rows, and block activity per query fingerprint if the extension is enabled.
- `pg_stat_activity`: sessions, states, wait events, and running queries.
- `pg_locks`: locks held or awaited.
- `EXPLAIN (ANALYZE, BUFFERS)`: actual plans, rows, and buffer activity for selected queries.
- OS tools: CPU, memory, swap, and storage I/O.

`EXPLAIN ANALYZE` executes the SQL statement. For DML, it mutates data; run it only on test data or wrap in transactions/rollbacks carefully while understanding side effects. Never run heavy benchmark queries casually in production.

### 10.2. MySQL/InnoDB Metrics

For MySQL/InnoDB, combine:

- Performance Schema and the `sys` schema for statement digests, waits, and I/O.
- `SHOW GLOBAL STATUS` for counters like queries, transactions, buffer pool, and connections.
- `SHOW ENGINE INNODB STATUS` for locks, transactions, buffer pool, and I/O.
- Slow query log or statement instrumentation per configuration.
- OS metrics for CPU, memory, disk, and network.

Take counter deltas and interpret them according to your exact version. Never rely on a single buffer pool hit ratio to declare storage is not a bottleneck.

### 10.3. Metrics on Other DBMSs

SQL Server provides Query Store, DMVs, wait statistics, and actual execution plans; Oracle provides AWR/ASH where licensing/permissions allow, dynamic performance views, and SQL Monitor depending on environment. Pick observability tools aligned with engine versions and licensing policies. Query history or plan caches do not replace runtime metrics inside the measurement window.

## 11. Reading Output and Computing Metrics

### 11.1. TPS and QPS

- **TPS:** completed transactions per second.
- **QPS:** completed queries/statements per second.

One transaction can run multiple statements. Never compare one tool's TPS against another tool's QPS without normalizing the workload.

### 11.2. Latency Percentiles

- p50: half of requests complete within this duration or faster.
- p95: 95% of requests complete within this duration or faster.
- p99: 99% of requests complete within this duration or faster.

Average latency can stay low even when a group of requests is severely slow. For SLO-driven systems, p95/p99 usually matter more than averages. State explicitly whether percentiles cover only successful transactions or include errors/timeouts, as the two methods yield different numbers.

### 11.3. Effective Throughput

If a generator sends 1,000 transactions/second yet only 850 succeed while 100 time out and 50 fail, never report "1,000 TPS" as successful capacity. Report offered rate, successful completed TPS, and error/timeout rates together.

### 11.4. Resource Efficiency

You can inspect throughput per core, per GB of RAM, or per unit of cloud cost to compare efficiency, provided workload, latency targets, and correctness stay identical. A configuration achieving higher TPS by consuming double the CPU is not necessarily more efficient.

## 12. Factors That Skew Benchmarks

- Dataset too small, fitting entirely in RAM cache.
- Dataset or indexes unrepresentative of production.
- Statistics not updated after loading data.
- Insufficient warm-up or inconsistent cache states across runs.
- Background vacuum, checkpoints, backups, or compaction running during one run and not another.
- Generator sharing the DB host and competing for CPU/network.
- Client count too small or too large for the question under test.
- Offered rate not sustained due to generator limits.
- Connection reuse differing from production.
- Unrepresentative query mix, parameters, and key distributions.
- Single run or overly short measurement window.
- Failing to count errors, timeouts, retries, or skipped transactions.
- Comparing two versions with differing schemas, indexes, data volumes, or hardware.
- Looking solely at TPS while ignoring p95/p99, locks, I/O, and correctness.

### 12.1. The Generator Can Also Be the Bottleneck

Load generators can exhaust CPU, sockets, ephemeral ports, file descriptors, or network bandwidth before the DB does. Actual offered rate then falls short of configuration and the database looks idle. Run generators on separate machines whenever possible, monitor generator CPU/network, and verify actual requests emitted.

### 12.2. Clocks and Time Synchronization

When collecting metrics across hosts, synchronize clocks via NTP/PTP or use appropriate timestamps/monotonic clocks. Clock drift skews timelines and invalidates cross-host latency calculations. For intervals measured within one process, prefer monotonic clocks over wall clocks that may jump.

## 13. Workflow for Benchmarking an Index or Configuration Change

Suppose you need to test whether a new index speeds up order lookup queries:

1. Record schema, row counts, existing indexes, and statistics.
2. Save the query, representative parameters, and baseline execution plan.
3. Run a workload with identical transaction mix, concurrency, and duration.
4. Record TPS, p95/p99, logical/physical reads, CPU, I/O, and lock waits.
5. Create the index in the benchmark environment per the test plan.
6. Update statistics if required by the DBMS or test protocol.
7. Re-run the exact same workload and warm-up conditions.
8. Compare plans, estimated/actual rows, reads, latency, and write overhead.
9. Test the write workload: does the new index slow down INSERT/UPDATE/DELETE?
10. Repeat runs and document results, including side effects.

Do not run only the target query in isolation if the new index affects the wider workload. An index can cut read latency while increasing write amplification, storage footprint, and maintenance cost.

## 14. Test Scenarios by Objective

| Objective | Suggested Tool / Scenario | Key Metrics |
|---|---|---|
| Basic PostgreSQL OLTP | Default `pgbench`, read-only, and custom scripts | TPS, latency, failures, CPU, WAL, locks |
| Specific PostgreSQL query | `pgbench` custom script or SQL generator | Plans, buffers, rows, p95/p99, query mix |
| MySQL OLTP | `sysbench` `oltp_read_write`, `oltp_read_only` | transactions/s, latency, InnoDB waits, buffer pool, redo |
| Multi-transaction SQL Server/Oracle | HammerDB or custom workload | Transaction rate, latency, waits, CPU, I/O |
| Key-value/NoSQL | Matching YCSB binding | Throughput, latency, read/update mix, key skew |
| Java service via pool | JDBC generator or API load test | Pool waits, connection creation, SQL time, end-to-end p95/p99 |
| Analytics/warehouse | HammerDB TPROC-H, query suite, or real workload | Bytes scanned, stage times, spills, concurrency, queues |

## 15. Example Benchmark Report

A report can follow this structure:

```text
Benchmark: PostgreSQL OLTP read-write
Environment: 8 vCPU, 32 GB RAM, SSD, same-region client
Database version: recorded version
Dataset: scale factor 50, indexes and statistics recorded
Tool: pgbench version recorded
Workload: default read-write, 16 clients, 4 threads
Warm-up: 60 seconds
Measurement: 300 seconds
Runs: 3

Run 1: successful TPS, p50, p95, p99, errors
Run 2: successful TPS, p50, p95, p99, errors
Run 3: successful TPS, p50, p95, p99, errors

DB metrics: CPU, buffer reads/hits, WAL, checkpoints, locks
OS metrics: CPU, memory, swap, disk latency, IOPS
Conclusion: bottleneck hypothesis and evidence
Trade-offs: write cost, storage, correctness, operational impact
```

Never fill in hypothetical numbers in a report as if they were measured. When showing illustrative examples, mark them clearly as hypothetical. Archive command lines, configs, scripts, tool versions, and raw outputs so others can reproduce your findings.

## 16. Safety and Correctness During Benchmarking

Benchmarks intentionally apply load and can exhaust connections, CPU, I/O, or storage. Use dedicated databases, synthetic test data, and least-privilege accounts. If testing on shared systems is unavoidable, enforce load caps, approved windows, and stop criteria per operational procedures.

Key safeguards:

- Never run `prepare`, `cleanup`, or schema initialization against production databases.
- Never place unprotected personal/sensitive data in scripts or outputs.
- Never store passwords in shell history, repositories, or reports.
- Never let benchmarks insert unbounded data or fill storage/logs.
- Enforce concurrency, duration, rate, and timeout limits.
- Define stop criteria if error rates, latency, or resource usage breach thresholds.
- Verify data correctness after write workloads, checking for duplicates, lost updates, and constraint compliance.
- Clean up test data in the correct database/schema afterward.

## 17. Common Mistakes

- **Choosing a tool based on popularity:** the tool may not support the needed driver or workload.
- **Treating default workloads as production equivalents:** transaction mix, datasets, and hot keys differ.
- **Comparing TPS with different semantics:** one tool counts transactions while another counts statements or events.
- **Raising client counts solely to chase peak TPS:** ignores p95/p99 and saturation.
- **Failing to distinguish closed-loop vs. open-loop:** leaves unclear whether offered load was sustained.
- **Ignoring coordinated omission:** percentiles can underestimate tail latency.
- **Skipping warm-up or varying warm-up across runs:** inconsistent cache states invalidate comparisons.
- **Co-locating the generator with the DB without monitoring generator resources:** the load generator can cap results.
- **Measuring only query latency:** misses pool waits, connection setup, and application overhead.
- **Omitting DB/OS metrics:** makes root-cause bottleneck analysis impossible.
- **Not repeating runs:** conclusions from a single run suffer from noise.
- **Omitting errors/timeouts:** high TPS may hide massive failure rates.
- **Skipping correctness checks:** fast benchmarks producing wrong updates are failed benchmarks.
- **Calling HammerDB results TPC-certified:** similar workload patterns do not equal officially audited benchmarks.

## 18. Self-Check Exercises

### Exercise 1: Tool Selection

A team needs to benchmark PostgreSQL with a transaction mix of reading accounts, updating balances, and logging history, and later wants to adjust hot-account skew parameters.

**Question:** Which tool should they start with, and when is a custom generator needed?

**Answer hint:** Start with `pgbench` for a baseline and custom SQL scripts. If exact business rules, key distributions, retries, or application connection pools must be simulated, build a custom workload or use an application-level load generator.

### Exercise 2: Interpreting TPS and Latency

A run shows an offered rate of 1,000 transactions/s, completed throughput of 780 TPS, p99 climbing to 2 seconds, and 8% timeouts.

**Question:** Can you conclude the database handles 1,000 TPS?

**Answer hint:** No. 1,000 is the offered rate; only 780 transactions/s completed. Report timeouts/errors and p99. The system may be saturated, or the generator/queue cannot keep up with the load.

### Exercise 3: Choosing Dataset Scale

The benchmark uses 100,000 rows while production holds 200 million rows and a working set exceeding RAM.

**Question:** How can the results be skewed?

**Answer hint:** The tiny dataset fits in cache with shallow indexes and minimal skew/partitioning. The benchmark will overestimate cache hits and throughput while hiding production I/O and distribution effects. Scale data and working set closer to target.

### Exercise 4: Closed-Loop Masking Load

A generator uses 20 clients. When the DB slows down, each client waits for its previous transaction to finish before sending the next. TPS drops, yet offered rate is not recorded.

**Question:** What becomes hard to observe, and what should be done?

**Answer hint:** Because the generator throttles itself when the DB slows, you cannot tell what backlog/latency a fixed incoming arrival rate would trigger. Use a rate-controlled/open-loop test when needed and record offered rate, completed throughput, schedule lag, and error rates.

### Exercise 5: sysbench Driver

An installed `sysbench` binary reports `--db-driver=pgsql` is unsupported.

**Question:** Should you assume MySQL syntax will run against PostgreSQL?

**Answer hint:** No. Verify which drivers are compiled in. Use `pgbench` for PostgreSQL or pick a tool/driver supporting it; to simulate JDBC, build a generator on the official driver.

### Exercise 6: Generator Bottleneck

Database CPU sits at only 30%, and throughput stops rising even as client counts grow. The load generator CPU hits 100% and its network is nearly saturated.

**Question:** Can you conclude the database still has capacity?

**Answer hint:** Not yet. The load generator may be the bottleneck preventing offered load from reaching the DB. Move the generator to dedicated hardware or scale out emission capacity, verify actual emitted requests, and monitor networking before drawing conclusions.

### Checklist for Tool Selection and Benchmarking

- [ ] Defined test questions and target metrics.
- [ ] Selected a tool with drivers/bindings supporting the DBMS and workload.
- [ ] Separated database-level benchmarks from application-level benchmarks.
- [ ] Specified transaction mix, parameters, hot keys, and data distribution.
- [ ] Selected appropriate dataset/working set and recorded data/index sizes.
- [ ] Specified closed-loop vs. open-loop and offered rate.
- [ ] Included warm-up, ramp-up, measurement windows, and repetition counts.
- [ ] Recorded tool version, DB version, commands, configs, and scripts.
- [ ] Collected TPS/QPS, p50/p95/p99, errors, and timeouts.
- [ ] Monitored CPU, memory, I/O, network, locks, WAL/redo, and connections.
- [ ] Confirmed the load generator is not the bottleneck.
- [ ] Verified data correctness after write workloads.
- [ ] Compared under identical conditions while varying only one primary factor.
- [ ] Archived raw outputs and documented trade-offs and test limitations.

`pgbench`, `sysbench`, and other load generators produce useful measurements only when the workload, dataset, and load-control method fit the question. Start from clear objectives, choose the right tool for your DBMS, define transaction mix and data distribution, control concurrency/offered rate, warm-up, and measurement windows, and capture latency percentiles, throughput, errors, and both DB and OS resources. Results are trustworthy only when they are repeatable, verified for correctness, and explain both bottlenecks and test limitations.