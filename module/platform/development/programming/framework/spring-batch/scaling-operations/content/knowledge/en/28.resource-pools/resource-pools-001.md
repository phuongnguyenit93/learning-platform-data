# DataSource Pool Sizing by Worker Count

**Chapter:** Resource pool  
**Learning Module:** SPRING_BATCH_SCALING_OPERATIONS

When scaling Spring Batch with **multi-threaded steps**, **parallel steps**, **partitioning**, or distributed workers, the number of tasks that can access the database concurrently typically increases. However, increasing the number of workers does not mean the database can serve an unlimited number of concurrent queries. In a system with a **DataSource connection pool**, each task must borrow a connection from the pool before executing a JDBC operation; if connections are scarce, tasks may have to wait, time out, or trigger unnecessary retries.

This lesson explains how to **calculate and verify DataSource pool size based on worker count**, identify bottlenecks between the thread pool, connection pool, and database, and configure and operate safely in Spring Batch. The goal is to achieve throughput that fits the batch window while preserving **thread safety, retry/restart capability, and data correctness** within actual CPU, RAM, I/O, and connection limits.

## 1. Three Resource Tiers to Distinguish

In a large-scale data processing job, it is necessary to distinguish the concurrency tiers:

| Resource Tier | Function | Typical Limits |
| --- | --- | --- |
| **Worker / thread pool** | Controls how many Batch tasks can execute concurrently | Number of threads in the JVM, number of workers/replicas in the cluster |
| **DataSource connection pool** | Allocates and reuses JDBC connections for tasks | Pool size, active borrowed connections, wait time |
| **Database server** | Executes SQL, commits transactions, and maintains connections/sessions | Max connections configuration, CPU, RAM, IOPS, locks, transaction log |

A running thread **does not necessarily** use a JDBC connection for its entire lifecycle; it may be computing on the CPU, waiting on an API, or processing data in memory. Conversely, a single thread **may require more than one connection** in certain designs—for example, reading and writing through two DataSources, opening an independent transaction with `REQUIRES_NEW`, or holding a cursor while operating on another connection.

Therefore, both conclusions are wrong if applied mechanically:

- "Six workers means the pool must always be six."
- "The larger the pool, the faster the job."

Proper configuration depends on **how many connections are held simultaneously**, connection hold duration, concurrent executions, and the DB's connection budget.

### Connection Allocation Flow

~~~mermaid
flowchart LR
    A["Spring Batch: chunks / partitions / steps"] --> B["Worker thread(s)"]
    B --> C["DataSource pool (e.g., HikariCP)"]
    C --> D[("Database")]
    D --> C
    C --> B
~~~

When a worker invokes an operation requiring JDBC, it requests a connection from the pool. If a connection is available, the worker uses it according to the transaction lifecycle and returns it to the pool after completing the corresponding work. If all connections in the pool are in use, the new request must wait up to the configured threshold, or receive a timeout error.

Remember that **returning a connection to the pool does not close the physical connection to the DB**. The pool retains valid connections for reuse by subsequent tasks.

## 2. Ways Spring Batch Increases Connection Demand

### 2.1. Multi-threaded step

When a step allows multiple threads to process chunks, multiple transactions can read/write to the DB concurrently. For example, if the pool has a maximum of 8 connections, but the executor allows 24 tasks to run concurrently and each task needs a connection during the same interval, 16 tasks may have to wait.

**Note on thread safety:** scaling a step with multiple threads does not automatically make stateful ItemReaders/ItemWriters safe. Readers based on cursors or file positions may require synchronization or a different design. Increasing the pool only addresses part of the JDBC demand, not state race conditions.

### 2.2. Parallel steps

Two steps running in parallel may share the same DataSource within a single JVM. If step A has 5 tasks accessing the DB and step B has 4 tasks, peak connection pressure can be near **9**, not counting job metadata or other operations. You should not size the pool based solely on the largest step's worker count when steps can run simultaneously.

### 2.3. Local partitioning

Each partition has a `StepExecution` with its own data range. If the executor configuration allows 6 partitions to run concurrently, up to 6 partitions may hold connections, or more depending on the reader/transaction. A grid size of 100 may create 100 partitions, but **does not mean 100 partitions run at the same time**: pool demand must be based on the actual concurrency of the executor and other jobs.

### 2.4. Remote partitioning

Each worker JVM or container typically has its **own** DataSource pool. If there are 4 replicas, each configured with `maximumPoolSize = 12`, the entire worker group can open up to **48 connections**, not counting the manager and other services.

Therefore, you must calculate totals at the **cluster** level, not just inspect a single pod's configuration file. Additionally, remote partitioning typically requires access to a shared `JobRepository` to manage `StepExecution`; if metadata and business data share the same database, both consume that database's connection budget.

### 2.5. Remote chunking

In remote chunking, the manager typically reads data and sends chunks, while workers process/write them. Connection demand is distributed by role:

- The manager may hold connections to read the source, update metadata, and manage state.
- Workers may need connections to write to the destination and perform additional business queries.
- If the manager and workers use **different databases**, separate budgets must be calculated for each database.

Increasing the number of chunk-processing workers does not improve throughput if **the manager reads too slowly**, the target database is saturated, or the broker is bottlenecked.

## 3. Defining Variables Before Sizing the Pool

Let us start with a specific DataSource on **one application instance**:

| Variable | Meaning |
| --- | --- |
| \(T\) | Number of tasks that can concurrently need access to this DataSource; consider all concurrently running jobs/steps |
| \(c\) | Maximum number of connections a single task can hold simultaneously from **this exact DataSource** |
| \(H\) | Headroom for `JobRepository`, administrative tasks, health checks, or JDBC activity outside the counted tasks |
| \(M\) | Maximum connection limit planned for the instance's pool configuration |
| \(R\) | Number of instances/replicas with a similar pool |
| \(B_{\mathrm{db}}\) | Connection budget the database can allocate to the entire Batch application group |

A **concurrency upper-bound estimate** for a pool is:

\[
M_{\text{estimate}} \approx T \times c + H
\]

This is a **starting point for planning**, not an absolute optimal formula. Resources can be reused over time, so actual active connections may be lower. However, if the pool is set too small for overlapping transactions, workers will wait for connections and throughput may drop.

An additional rule for multiple instances sharing one DB:

\[
\sum_{i=1}^{N} M_i \le B_{\mathrm{db}}
\]

Where \(M_i\) is the connection limit of **each pool** connecting to this database, including the manager, workers, and other batch services. If instances share the same configuration \(M\), their combined limit is \(R \times M\). You must sum **every pool pointing to the same DB**, even across multiple applications or multiple DataSource beans.

The available connection budget for Batch can be estimated as follows:

\[
B_{\mathrm{db}} =
C_{\text{DB limit}}
- C_{\text{other services}}
- C_{\text{operational reserve}}
\]

Just because a database allows 100 connections does not mean Batch can use all 100. Connections serving online transactions, administration, migrations, maintenance tasks, or shared services must be reserved.

> **Distinguishing configured limits from active usage:** \(M\) is the maximum level a pool *can* open; actual connections may be lower. However, when designing for the worst case and scaling out replicas, you must calculate using the limit to avoid the scenario where all pools open up to their maximum simultaneously.

## 4. Examples of Pool Sizing by Worker Count

### 4.1. One JVM Running Six Workers

Suppose a job processes groups of transactions independently:

- The executor allows **6** concurrent processing tasks.
- Each task at peak holds **1 connection** to the business database.
- Reserve **2 connections** for Batch metadata operations and other DB activity on the same pool.

Initial estimate:

\[
M \approx 6 \times 1 + 2 = 8
\]

Thus **maximumPoolSize = 8** is a reasonable experimental configuration, **provided** observation and testing confirm that the assumption \(c=1\) actually holds. If the reader holds a long-lived connection and the writer must open a second connection from the same pool, or a business branch uses `REQUIRES_NEW`, \(c\) may be greater than 1 and must be recalculated.

### 4.2. Four Worker Replicas Sharing One Database

Continuing the example above, deploy **4 worker instances**, each with a maximum pool of **8** connections. The manager has a separate pool with a maximum of **4** connections, all connecting to the same database:

| Component | Instance Count | Max Pool/Instance | Total Max Connections |
| --- | ---: | ---: | ---: |
| Worker | 4 | 8 | 32 |
| Manager | 1 | 4 | 4 |
| **Total Batch** | | | **36** |

Suppose the DB has a max threshold of 80 connections, the online system may need 22 connections, and we want to keep 14 connections as reserve:

\[
B_{\mathrm{db}} = 80 - 22 - 14 = 44
\]

The Batch total limit is **36**, leaving 8 connections of headroom under the budget of 44. This is only a **preliminary feasibility check**. To finalize, you must run a representative workload and monitor active connections, pool wait times, SQL latency, and lock contention.

If scaling from 4 to 8 worker instances while keeping pool size at 8, the connection limit becomes:

\[
8 \times 8 + 4 = 68
\]

The level of 68 exceeds the budget of 44 even without counting other pools, so you cannot automatically scale replicas without rechecking the DB. You can reduce workers, lower concurrency/pool per replica, stagger execution schedules, or upgrade database capacity when backed by evidence.

### 4.3. If One Worker Needs Two Simultaneous Connections

Suppose each worker can hold two connections from the same DataSource—for example, an outer transaction already holds a connection while a **REQUIRES_NEW** operation needs an independent connection. With 6 concurrently active workers:

\[
M_{\text{estimate}} \approx 6 \times 2 + 2 = 14
\]

If keeping four replicas and the manager as before, the total maximum becomes \(4 \times 14 + 4 = 60\), exceeding the budget of 44. At this point, you must change concurrency, transaction opening patterns, or replica count; merely increasing the pool per worker will push the bottleneck down to the DB.

**Especially with REQUIRES_NEW:** an outer transaction can hold a connection while the inner transaction requests another connection. If all threads hold outer connections and wait for inner connections simultaneously, the pool risks resource-wait deadlock. You must design sufficient headroom or reconsider transaction boundaries; do not work around it with infinite retries.

## 5. Worker Count Does Not Always Equal Busy Connections

Two workloads with the same six workers can have vastly different connection demands:

- **Workload A:** each item spends 90 ms on CPU processing and only 10 ms writing to the DB. Connections are borrowed near write time; six workers may rarely hold connections simultaneously.
- **Workload B:** each item takes 10 ms to compute, but the transaction holds the connection for 300 ms due to slow queries/communication. Six workers frequently overlap in connection hold times.

Pool utilization depends on **how long a connection is held**. A useful estimate based on Little's Law, under steady workload, is:

\[
L \approx \lambda \times W
\]

Where:

- \(L\): **average** number of connections currently borrowed.
- \(\lambda\): number of DB operations/transactions completed per second, in the same time unit as \(W\).
- \(W\): average duration an operation holds a connection, in seconds.

For example, a job achieves 2,400 items/second with a chunk size of 100, and assuming each chunk holds a connection for an average of 0.20 seconds:

\[
\lambda = 2400 / 100 = 24\ \text{chunks/sec}
\]

\[
L \approx 24 \times 0.20 = 4.8\ \text{connections}
\]

The figure 4.8 is the **average busy level**, not the maximum pool size to configure. Load spikes, latency variance, metadata queries, other partitions, and long-held connections can all push instantaneous demand higher. The formula is also invalid if items/second is mistakenly converted to transactions/second when a single item triggers multiple transactions.

### Understanding Chunk Size Properly

Chunk size affects commit frequency, data retained in memory, and potentially connection hold time. It does **not** directly determine the maximum number of connections.

- Too small a chunk can increase commit and metadata update overhead.
- Too large a chunk can prolong transactions and increase lock, log, heap, or rollback pressure.
- The same chunk size with fast vs. slow SQL leads to different pool demands.

Changing chunk size should be measured alongside throughput, transaction duration, memory, and locks—not just the count of completed chunks.

## 6. Configuring HikariCP in a Spring Batch Application

HikariCP is the common connection pool in Spring Boot applications. For a worker application using **one DataSource** auto-configured by Spring Boot, for example:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.example.internal:5432/batchdb
    username: batch_worker
    # Retrieve the password from an appropriate secrets system; do not hardcode it in documentation.
    hikari:
      pool-name: batch-worker-pool
      maximum-pool-size: 8
      minimum-idle: 2
      connection-timeout: 30000
~~~

Here:

| Property | Meaning | Notes |
| --- | --- | --- |
| \`maximum-pool-size: 8\` | Maximum physical connections the pool can maintain, including busy and idle | Not the limit on worker count or the entire DB |
| \`minimum-idle: 2\` | Target number of idle connections kept ready to serve requests | Multiple replica instances can still occupy idle connections |
| \`connection-timeout: 30000\` | Maximum wait time to borrow a connection before failing, in ms for this Hikari config | Timeout does not fix the cause of pool contention |
| \`pool-name\` | Pool name to aid reading metrics/logs | Should be named to distinguish roles or DataSources |

The DB address and username in the example are illustrative values. In real deployments, use environment-specific configurations and the corresponding secret manager.

**Note:** if you manually configure multiple DataSource beans, properties under \`spring.datasource.hikari\` do not automatically apply to every pool. Each DataSource must have its own configuration according to the application's binding setup.

### Executor and Pool Limits Must Be Considered Together

Example declaring an executor with up to six threads in Spring:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class BatchWorkerExecutorConfig {

    @Bean
    public ThreadPoolTaskExecutor batchWorkerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(6);
        executor.setMaxPoolSize(6);
        executor.setQueueCapacity(0);
        executor.setThreadNamePrefix("batch-worker-");
        executor.initialize();
        return executor;
    }
}
~~~

This is a **standalone executor** configuration and does not automatically attach it to a Step. The application must also configure a specific Spring Batch model (multi-threaded step, local partitioning, or flow) to use the executor. When the pool has 8 connections and the executor has 6 threads, you should only conclude there is **a 2-connection headroom assuming each task needs one connection**; there is no guarantee every Reader/Writer or other `JobExecution` uses exactly one connection.

**Avoid confusion:** declaring a `TaskExecutor` bean does not automatically increase job throughput. You should verify where the executor is actually wired into the step, the number of active tasks, and connection wait states.

## 7. Business Data and JobRepository Can Use Different Pools

A Spring Batch application can use:

1. **Business DataSource:** readers/writers accessing sources and targets.
2. **Metadata DataSource:** `JobRepository` recording `JobExecution`, `StepExecution`, and `ExecutionContext`.
3. **Other DataSources:** reference lookups, auditing, or reporting.

How **many pools** exist depends on configuration. If all point to one physical database, the connection limits of those pools still accumulate on that DB. If connecting to different databases, budgets must be calculated independently for each server/cluster.

~~~mermaid
flowchart TB
    W["Worker JVM: 6 concurrent tasks"]
    W --> DP["Business pool: max 8"]
    W --> JP["JobRepository pool: max 3"]
    DP --> DB1[("Business DB")]
    JP --> DB2[("Metadata DB")]
~~~

The diagram illustrates two different databases. If both pools point to the same DB server, the combined limit from this JVM to that server is 11 connections. When multiplying replicas, the corresponding total limit scales accordingly.

### Two Special Considerations for JobRepository

- As the number of partitions or chunks and commit frequency increase, metadata operations also increase. A metadata pool that is too small can force the job to wait on checkpoints/commits even when the business database still has spare capacity.
- **Do not assume** metadata always requires a separate connection held simultaneously with the business connection. This depends on transaction manager configuration, DataSources, and step execution mechanics. Measure actual acquisition and use an upper-bound model when evaluating the worst case.

If the design requires synchronizing changes across two separate DBs, having two pools does not automatically create an atomic cross-DB transaction. You must define appropriate transaction boundaries, reconciliation mechanisms, and recovery strategies.

## 8. Measuring the Pool to Distinguish Connection Shortage from DB Saturation

Before changing pool size, observe during a run with representative data.

| Metric to Measure | Meaning | When to Pay Attention |
| --- | --- | --- |
| **Active / in-use connections** | Connections currently borrowed by the application | Frequently hitting the pool limit |
| **Idle connections** | Free connections in the pool | High idle count paired with low throughput suggests another bottleneck |
| **Pending / waiting threads** | Requests waiting to borrow a connection | Consistently greater than 0, especially accompanied by timeouts |
| **Connection acquire time** | Time from requesting to obtaining a connection | Spikes sharply when the pool runs out of connections |
| **Connection usage/hold time** | Duration an operation holds a connection | Long due to heavy queries/transactions, network, or DB locks |
| **Connection timeout count** | Number of times waiting for a connection exceeded the limit | Directly impacts retries, failures, or step termination |
| **DB active sessions / lock waits** | How busy the DB is executing and waiting on locks | The DB may already be overloaded even if the pool can still grow |
| **Job throughput, commits, rollbacks, retries** | Batch efficiency and stability | Increasing pool lowers throughput or increases rollbacks |

If the application integrates Micrometer/Spring Boot Actuator with Hikari metrics enabled, you can observe Hikari metrics for active, idle, pending, max, and timeout connections according to the corresponding exported names. Each worker instance needs labels to distinguish metrics; then aggregate by job/step/pod to identify cluster-level bottlenecks.

### Recognizing Common Scenarios

**Scenario A — pool exhausted, DB has headroom:** active is consistently equal to `maximumPoolSize`, pending increases, but DB CPU and lock waits are low. You can try increasing the pool by a small increment **if DB connection budget remains**; at the same time, check whether connections are held too long or leaking.

**Scenario B — pool increased but DB overloaded:** pending in the pool drops, yet DB CPU, lock waits, and transaction latency rise without improving throughput. Increasing the pool is shifting the queue from the application down to the DB. You must optimize SQL/indexes, reduce concurrent tasks, or adjust partition scopes.

**Scenario C — high idle count, job still slow:** the pool is not the main bottleneck; measure Processor CPU, API latency, reader speed, partition distribution, and broker backlog.

**Scenario D — timeout after several minutes despite only a few workers:** check for unclosed transactions, streaming readers holding long-lived connections, exceptions preventing proper connection return, or blocking operations happening **inside a transaction**.

**Scenario E — all replicas slow down after autoscaling:** each replica creates its own pool, causing total connections and queries to surge together. The DB or metadata repository may be saturated even if individual JVM metrics look unremarkable.

### Procedure for Analyzing a Connection Acquisition Timeout

1. Record the timestamp of the error, which pool timed out, and job throughput at that time.
2. Compare active/idle/pending at the error timestamp; confirm whether the pool was genuinely exhausted.
3. Inspect DB sessions, open transactions, slow SQL statements, and lock waits.
4. Check concurrent jobs/steps/partitions, new replicas, and other workloads using the DB.
5. Investigate overly long transactions or connection leaks; do not change timeouts before identifying the root cause.
6. Test changing one variable at a time, verifying throughput, stability, and data reconciliation.

## 9. How Pool Size, Timeout, and Retry Relate

A worker waiting too long to borrow a connection may trigger a DataSource error and cause a chunk rollback or step failure depending on where the error occurs and fault-tolerance settings. Setting **connectionTimeout** very high does not add resources: it merely makes more threads wait longer before failing.

Conversely, setting the timeout too short can cause errors during brief DB latency spikes. Choose the timeout based on actual SLOs and measured wait times.

### Why Retries Can Amplify Contention

~~~mermaid
flowchart TD
    A["Many workers borrow connections"] --> B["Pool full / DB slow"]
    B --> C["Connection timeout or transaction failure"]
    C --> D["Retry if configured"]
    D --> E["Additional DB access requests"]
    E --> B
~~~

When failures stem from insufficient capacity, immediate retries from many workers can worsen the situation. Useful countermeasures include:

- **Bounded** retries with backoff, distinguishing transient failures from data errors.
- Limiting concurrency or temporarily reducing concurrent partitions when the DB is under heavy load.
- Designing write side effects to be **idempotent**, since chunks may be reprocessed after rollback/restart.
- Checking when transactions begin to avoid holding connections during slow API calls or long CPU work that does not require a transaction.
- Adjusting chunk size and batch writes based on metrics, not guesswork.

**Do not default** to treating a connection acquisition failure as a skippable business error. Skipping a chunk due to connection exhaustion can result in missing required data; a clear error and reconciliation policy is essential.

## 10. Special Cases Requiring Extra Attention

### 10.1. Readers Using Cursors or Streaming

Some readers reading via cursors or streams can hold a connection for an extended period. If the writer or supplementary queries need an independent connection, demand can exceed the worker count. Connection and transaction allocation behavior depends on the reader implementation; check the documentation for the specific reader and measure pool state at runtime.

If a Reader has state shared across multiple threads, **thread safety** issues cannot be solved by enlarging the pool. Partitioning with a per-`StepExecution` Reader usually establishes clearer state boundaries.

### 10.2. Nested Transactions and REQUIRES_NEW

When an outer transaction holds a connection and a business branch opens a new transaction, multiple tasks may simultaneously demand additional connections. A pool size equal to the exact thread count can cause them to wait on one another. During design, account for **the maximum number of connections held simultaneously**, or avoid opening new transactions in high-contention paths.

### 10.3. Overlapping Jobs

Job A with 8 threads and Job B with 6 threads do not necessarily require a pool of 14 if their schedules never overlap. However, if the two jobs **can run together** during retries, catch-up runs, or restarts, sizing must be based on actually permitted concurrency scenarios. Relying solely on normal scheduler timelines will miss incident scenarios.

### 10.4. Dynamically Scaling Replica Counts

Kubernetes HPA or autoscaling systems may scale up workers when queues grow. If each replica has a max pool of 10, scaling from 3 to 12 replicas raises the worker connection limit from 30 to 120. Before enabling autoscaling, you need a **DB budget at the maximum replica count**, concurrency limits, and downstream protection mechanisms.

### 10.5. DB Proxies and Multi-Tier Pooling

If the application uses a database-side proxy or connection pooler, client connections from the application do not always equal backend connections on the DB. Multiplexing capability depends on transactions, session state, prepared statements, and proxy configuration. Measure both sides; do not assume a proxy turns the DB into an infinite resource.

### 10.6. Idle Pools Also Consume Resources

Idle connections can still occupy connection slots, memory, and session resources on the database. In a cluster with dozens of replicas, a high `minimumIdle` setting creates pressure even when jobs are not running. Conversely, setting `minimumIdle` too low can increase connection initialization overhead during bursts; measure and choose a balanced level.

## 11. Data-Driven Sizing Workflow

A suitable workflow for Spring Batch scaling operations:

1. **Define volume and batch window:** e.g., 12 million records in 90 minutes, with buffer for restarts or a few slow partitions.
2. **List connection consumers:** readers, writers, `JobRepository`, lookups, audits, each manager/worker, and each target database.
3. **Set initial concurrency limits:** parallel steps, threads per executor, active partitions, and maximum replicas.
4. **Estimate pool per instance:** use \(T \times c + H\), checking for simultaneous multi-connection holds.
5. **Verify total DB quota:** sum \(\sum M_i\) across all pools/replicas, subtracting online traffic and reserve.
6. **Run a representative baseline:** record throughput, elapsed time, active/idle/pending, acquire/hold time, DB waits, and rollbacks.
7. **Adjust one factor at a time:** e.g., hold workers = 6 and test pool = 6/8/10, or hold pool fixed and vary workers within DB limits.
8. **Select the configuration with real gains:** discard settings that only reduce pending without improving throughput or that overload the DB.
9. **Test fault tolerance:** test worker restarts, retries, transient DB outages, overlapping jobs, and post-rerun reconciliation.
10. **Monitor in production:** set alerts for connection wait times, pool timeouts, DB saturation, and batch window overruns; re-evaluate when replica counts or data volumes change.

### Sample Experimental Measurement Table

Assuming the same DB source, same workload, and same partitioning scheme; the table below contains **illustrative figures only**, not a Spring Batch benchmark:

| Concurrency | Max Pool/Instance | Throughput (items/sec) | Peak Pending | Observations |
| ---: | ---: | ---: | ---: | --- |
| 4 | 4 | 900 | 3 | Pool waits at certain times |
| 4 | 6 | 1,020 | 0 | Slight improvement, DB stable |
| 6 | 8 | 1,480 | 0–1 | Balanced between concurrency and DB |
| 8 | 10 | 1,510 | 0 | Minor gain, DB starting to strain |
| 12 | 14 | 1,420 | 0 | Lock waits/DB latency increased |

Increasing the pool from 8 to 14 does not guarantee higher throughput. If the database has become the bottleneck, more connections can push the queue inside the DB and make transactions hold locks longer.

When comparing runs, keep **test data, task volume, job version, transaction configuration, and background load** as consistent as possible. Reconcile successful item counts and business outcomes on every run to avoid concluding something is "faster" merely because records were missed.

## 12. Practical Design Scenario

A reconciliation system has the following components:

- **Manager** splits data into 48 partitions by ID range.
- **6 worker pods**, each with up to **4 concurrently running partitions**.
- Workers access a shared PostgreSQL instance for reads/writes and metadata updates.
- The DB also serves online APIs; the operations team only allows Batch to use at most **50 connections** including the manager.
- The manager has a max pool of **4 connections**.

With 6 pods, the worker budget is \(50 - 4 = 46\) connections. If each pod configures a pool of 8 connections, total workers have a limit of \(6 \times 8 = 48\), plus the manager equals 52, **exceeding the budget**.

You can try a pool of **7 connections/pod** first, giving a total of \(6 \times 7 + 4 = 46\), still within the budget of 50. However, you must verify whether four concurrent partitions on one pod can hold more than one connection/partition. If in practice up to 2 connections/partition are needed, 7 risks contention; in that case, the right choice may be **reducing concurrent partitions or pods**, changing transaction boundaries, or allocating more DB budget, rather than forcing the pool into an unrealistic limit.

~~~mermaid
flowchart LR
    M["Manager pool: 4"]
    W1["Worker pod 1 pool: 7"]
    W2["Worker pod 2 pool: 7"]
    W3["Worker pod 3 pool: 7"]
    W4["Worker pod 4 pool: 7"]
    W5["Worker pod 5 pool: 7"]
    W6["Worker pod 6 pool: 7"]
    DB[("DB: Batch budget 50 connections")]

    M --> DB
    W1 --> DB
    W2 --> DB
    W3 --> DB
    W4 --> DB
    W5 --> DB
    W6 --> DB
~~~

**Calculation:** \(4 + 6 \times 7 = 46\) configured max connections, leaving 4 connections of headroom in the Batch budget. This headroom may need to be larger if other workloads share the DB or retries/restarts alter concurrency; verification via metrics remains mandatory.

### Another Decision When the DB Budget Cannot Grow

If only 32 connections can be allocated to Batch, the manager needs 4, leaving workers at most 28 connections. The system can consider:

- **4 pods, pool 7/pod:** 28 for workers, 4 for manager, total 32.
- **7 pods, pool 4/pod:** also totals 32, but if each pod runs 4 partitions and needs connections for metadata, a pool of 4 may cause waits.
- **Keep 6 pods but lower concurrency per pod:** reduces DB pressure; pool size should only be chosen after measuring held connections.

Under the same budget, more pods **do not automatically create more DB capacity**. The choice must depend on which CPU/IO costs can be parallelized without excessively increasing transaction contention.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Workers = pool size is a fixed formula." | Must consider how long workers hold connections, whether multiple connections are opened concurrently, and whether other jobs run alongside. |
| "Pool 20 per pod means the DB uses at most 20 connections." | Per-pod limit multiplies by replica count, plus all managers and other pools on the same DB. |
| "Increasing maximumPoolSize always increases throughput." | If the database is already saturated, throughput may plateau or drop. |
| "No pending requests means the database is not bottlenecked." | The pool may be wide enough while SQL/locks/IO at the DB remain overloaded. |
| "Increasing connectionTimeout fixes capacity shortages." | Timeout only changes wait duration before failure; you must find the actual bottleneck. |
| "Chunk size 100 means the pool needs 100 connections." | Chunk size determines items per transaction, not concurrent transactions. |
| "Partition grid size 100 means 100 connections in use." | Active partitions depend on the executor and workers; grid size is not directly concurrency. |
| "Retrying on connection exhaustion is always harmless." | Retries can worsen congestion and replay business side effects. |
| "The pool for JobRepository is negligible." | With many steps/partitions or high commit frequency, metadata can become its own bottleneck. |
| "Using remote workers eliminates race conditions." | SQL contention, business locks, and duplicate writes still happen via shared resources. |

## 14. Pre-Configuration Finalization Checklist

- [ ] Target throughput, batch window, and representative test data are defined.
- [ ] All jobs, steps, and replicas that **can execute concurrently** are listed.
- [ ] Identified which DataSource accesses which DB, including `JobRepository`.
- [ ] Analyzed connections that can be held simultaneously across transactions, Readers/Writers, and `REQUIRES_NEW`.
- [ ] Total cluster pool limits fit within the DB budget with headroom.
- [ ] Measured active/idle/pending, acquire/hold time, DB waits, and throughput.
- [ ] Tested increasing/decreasing pool and workers independently to pinpoint the real bottleneck.
- [ ] Verified thread safety, idempotency, and outcomes under retry/restart.
- [ ] Alerts configured for pool timeouts, overly long transactions, DB saturation, and batch window overruns.
- [ ] Verified max replica limits and resources under autoscaling.

## 15. Takeaways

**DataSource pool sizing by worker count** is a balancing problem between Spring Batch's concurrent execution capacity and the database's transaction-serving capacity. Workers/threads determine load-generation potential; the pool regulates how many connections can be borrowed; the database and downstream systems ultimately determine sustainable throughput.

Start with the model **concurrent tasks × simultaneous held connections + headroom**, then sum the limits of **all replicas and pools** connecting to the same DB. Then use metrics to tune: an undersized pool causes pending/timeouts, while an oversized pool can increase contention and fail to improve job duration.

In Spring Batch scaling operations, a sound configuration must simultaneously satisfy **the batch window, thread safety, data correctness, controlled retry/restart, and actual resource budgets**. Those are the criteria for deciding whether to increase workers or pool size, rather than chasing the highest connection number.
