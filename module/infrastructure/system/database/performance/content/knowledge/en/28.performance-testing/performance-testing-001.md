# Designing Scenarios from Business Transactions and Read/Write Ratios

A database performance test is only meaningful when the test load reflects how the real application uses data. Running a single SELECT statement repeatedly thousands of times can measure a specific access path, but it does not fully simulate a retail, banking, or inventory management system. In practice, users perform many types of transactions: searching, viewing details, creating orders, making payments, updating statuses, canceling transactions, and running reports. Each type differs in frequency, number of SQL statements, rows read/written, processing time, and concurrency level.

Test scenario design starts from business transactions, determines the share of each transaction type, translates those shares into load rates and read/write models, and then generates appropriate data and execution schedules. If the read/write ratio or transaction distribution is wrong, the results can lead to wrong decisions about indexes, memory, I/O, connection pools, and scaling capacity.

This lesson belongs to the **Performance Testing** chapter of the DATABASE_PERFORMANCE module. The module builds database performance optimization skills based on load measurement, execution plans, statistics, and data access mechanisms; the content guides index design, SQL tuning, identifying transaction contention, I/O bottlenecks, memory bottlenecks, and verifying results after adjustments. Therefore, scenarios must accurately describe transactions, read/write ratios, accessed data, concurrent load, and the metrics used to validate results.

## 1. Starting from Business Transactions

A business transaction is an action that a user or system performs to accomplish a business goal. It may span multiple requests, multiple SQL statements, and one or more database transaction boundaries.

Examples in an online store:

- Searching for products.
- Viewing product details and stock levels.
- Adding a product to the cart.
- Placing an order.
- Making a payment.
- Updating shipping status.
- Viewing order history.
- Running a revenue report.

Do not conflate these concepts:

| Concept | Example | Meaning in Testing |
| --- | --- | --- |
| User action | Buyer places an order | Unit describing the business goal |
| Request/API | POST /orders | A single call from client to application |
| Database transaction | Read stock, insert order, deduct stock, and commit | Unit of consistent commit/rollback in the database |
| SQL statement | SELECT, INSERT, UPDATE | A single SQL operation inside a transaction |

Placing an order may be one request, one database transaction, and multiple SQL statements. A login flow may consist of multiple requests without necessarily sharing a single database transaction. When building a scenario, explicitly state which unit is being counted to avoid confusing transaction rate with request rate or statement rate.

### 1.1. Cataloging Transactions

List important transactions by frequency and impact:

| Group | Transaction | Characteristics |
| --- | --- | --- |
| Simple read | View product details, profile | Few operations, often cacheable |
| Filtered read | Search, filter orders | Involves filter conditions, sorting, pagination |
| Aggregate read | Dashboard, reports | Scans many rows, GROUP BY, sorting |
| Simple write | Update address, status | Few rows, but requires logging and locking |
| Multi-step write | Checkout, payment | Combines validation reads and multiple writes |
| Background job | Sync, import, cleanup | Often runs in batches and creates load spikes |

Not every transaction needs to be included in every test. Prioritize transactions that account for the majority of traffic, directly affect SLAs, or risk creating bottlenecks such as checkout, large reports, and batch updates.

### 1.2. Describing Business Flows

For each transaction, document:

- Start and end conditions.
- Steps performed by the application.
- Main SQL statements or read/write operation groups.
- Transaction boundaries and isolation level.
- Typical number of rows read, inserted, updated, or deleted.
- Data keys accessed.
- Steps that may wait on external services or users.
- Expected state after commit or rollback.

Example checkout flow:

~~~text
Buyer confirms shopping cart
          |
          v
Read cart and current prices
          |
          v
Check inventory
          |
          v
BEGIN DATABASE TRANSACTION
  Create order
  Create order items
  Reserve/deduct inventory
  Write payment intent or pending status
COMMIT
          |
          v
Emit event / return result
~~~

The diagram must reflect the actual system. If payment through an external gateway occurs after the database commit, do not include the payment gateway wait time inside the database transaction. If the business logic uses a saga or outbox pattern, describe those boundaries so the test generates the right states and load.

## 2. Determining Transaction Weights

Transaction weights indicate what proportion each business operation accounts for out of the total number of transactions chosen as the measurement unit. All weights must share the same denominator and sum to 100%.

Example workload of an e-commerce application:

| Transaction | Weight |
| --- | ---: |
| Search products | 35% |
| View product details | 30% |
| View order history | 15% |
| Add to cart | 8% |
| Checkout | 7% |
| Update profile | 3% |
| Cancel order | 2% |
| **Total** | **100%** |

These weights are only an example. In a real system, derive them from access logs, APM, telemetry, API statistics, or observed data over a representative time window. If using production logs, strip personally identifiable information and sensitive data before bringing them into the test environment.

### 2.1. Applying Weights by Occurrence Count

If the total business transaction rate is T transactions/second and type i accounts for weight p_i, the rate of that type is:

\[
T_i = T \times p_i
\]

With T = 200 transactions/second and checkout accounting for 7%:

\[
T_{\text{checkout}} = 200 \times 0.07 = 14
\]

The scenario needs to generate an average of 14 checkouts per second. Other transactions are calculated the same way.

### 2.2. Average Weights Can Hide Load Peaks

Full-day weights can differ significantly from peak hours. For example:

- Daytime: searching and viewing products dominate.
- Lunchtime: menu browsing and order placement increase.
- End of day: checkout and payments increase.
- Promotional campaigns: searching, adding to cart, and checkout all surge together.
- Nighttime: reporting, imports, and synchronization run more heavily.

Build multiple profiles instead of using a single set of weights:

| Profile | Goal |
| --- | --- |
| Normal | Everyday load and average weights |
| Peak business | Weights and rates during peak hours |
| Read-heavy | System skewed toward search, lookup, or dashboards |
| Write-heavy | Checkout, ingestion, or bulk updates |
| Mixed peak | Reads, writes, and background jobs running simultaneously |
| Recovery/batch | Load after system recovery or during background job runs |

Profiles must align with test objectives. Do not blend profiles into a single average ratio if doing so erases peak loads or masks contention.

## 3. Read/Write Ratios Have Multiple Definitions

A common mistake is stating a workload is "80% read, 20% write" without explaining the denominator. There are at least four different ways to measure it:

1. **Business transaction ratio:** what percentage of transactions are read-only, write-only, or mixed.
2. **SQL statement ratio:** number of SELECT statements versus INSERT/UPDATE/DELETE statements.
3. **Row ratio:** number of rows read versus number of rows inserted, updated, or deleted.
4. **Byte/I/O ratio:** amount of data read versus amount of data written to storage.

These ratios are not interchangeable. A single SELECT can read millions of rows; an UPDATE can modify one row yet generate significant log and page writes. A checkout transaction can execute several SELECTs followed by just one INSERT and one UPDATE.

### 3.1. Ratio by Transaction Type

Classify each business transaction:

- Read-only: only reads data.
- Write-only: only writes data; rare in business flows because checks are usually required first.
- Read-write: reads to validate, then writes.
- Analytical: reads many rows, aggregates, or sorts.
- Background: batch reads and writes.

The read-only versus read-write share helps describe business characteristics, but it does not indicate the actual SQL statement count or I/O volume.

### 3.2. Ratio by SQL Statement

For each transaction type, count the average number of SELECT, INSERT, UPDATE, and DELETE statements in one execution. Then multiply by the rate of that transaction type.

If transaction type i runs T_i times per second and generates on average r_i read statements and w_i write statements, we have:

\[
R = \sum_i T_i \times r_i
\]

\[
W = \sum_i T_i \times w_i
\]

Read statement share:

\[
P_R = \frac{R}{R+W} \times 100\%
\]

Write statement share:

\[
P_W = \frac{W}{R+W} \times 100\%
\]

This is the statement count according to the scenario's classification, not the storage read/write byte ratio.

### 3.3. Ratio by Rows and Bytes

A SELECT can return 10 rows or 10 million rows. An UPDATE can modify one small row or update millions of records. Therefore, also track:

- Rows returned and rows examined.
- Rows inserted, updated, and deleted.
- Bytes returned over the network.
- Logical reads and physical reads.
- Data bytes written, log bytes generated, and flush count.

If the goal is storage sizing or I/O evaluation, statement ratios are insufficient. Measure byte volumes and I/O types specific to the database engine.

## 4. Calculating the Read/Write Mix from the Transaction Catalog

Suppose a workload has 100 business transactions per second:

| Transaction | Weight | Rate | Avg SELECTs | Avg DMLs |
| --- | ---: | ---: | ---: | ---: |
| Search products | 60% | 60/s | 4 | 0 |
| View order history | 25% | 25/s | 3 | 0 |
| Checkout | 10% | 10/s | 5 | 3 |
| Update profile | 5% | 5/s | 2 | 2 |

SELECT statements per second:

\[
R = 60 \times 4 + 25 \times 3 + 10 \times 5 + 5 \times 2 = 375
\]

DML statements per second:

\[
W = 60 \times 0 + 25 \times 0 + 10 \times 3 + 5 \times 2 = 40
\]

Read statement share:

\[
P_R = \frac{375}{375+40} \approx 90.36\%
\]

Write statement share:

\[
P_W = \frac{40}{375+40} \approx 9.64\%
\]

The read/write ratio by statement count is approximately 9.375:1. Meanwhile, 15% of business transactions are checkouts or profile updates that contain write operations. The two perspectives yield different numbers because their denominators differ.

Even these numbers do not describe row or byte volume. If each search reads 20,000 rows to return 20 results, the read cost can be far higher than the SELECT count suggests. If checkout updates inventory and creates many index entries, the write cost is also larger than the DML statement count.

## 5. Specifying Read and Write Contents of Each Transaction

For each transaction, create an operation table at the database layer:

| Attribute | Question |
| --- | --- |
| SQL statements | How many SELECT, INSERT, UPDATE, DELETE statements? |
| Rows examined | How many rows must the database inspect? |
| Rows returned | How many rows does the application receive? |
| Rows changed | How many rows are inserted, updated, or deleted? |
| Tables/indexes | Which tables and indexes are accessed? |
| Locking | Are row locks, page locks, or metadata locks acquired? |
| Logging | Roughly how much log does each commit generate? |
| Transaction duration | How long does the transaction stay open? |
| Data locality | Does it access a single partition, shard, or multiple nodes? |

For example, a checkout transaction may include:

1. Reading the cart and product prices.
2. Reading inventory.
3. Writing the order header.
4. Writing order items.
5. Updating inventory.
6. Writing the payment/outbox record.
7. Committing.

The validation steps may be SELECTs, yet they still run inside a read-write transaction. If many checkouts update the same hot product simultaneously, the inventory UPDATE can create lock contention even if the write statement share is small.

## 6. Choosing a Load Model: Open Workload vs. Closed Workload

The scenario must describe how requests arrive at the database or application.

### 6.1. Closed Workload (Concurrent Users Model)

Each virtual user executes a transaction, waits for the result, pauses for think time, and only then starts the next transaction. The number of users is held constant.

~~~text
Virtual user:
  Send request
      |
  Wait for response
      |
  Think time
      |
  Send next request
~~~

This model fits when the number of active users is the load-controlling factor. When the system slows down, each user completes fewer transactions and naturally reduces the request submission rate. Therefore, a closed workload can hide growing queues when response times increase.

### 6.2. Open Workload (Arrival Rate Model)

Requests are generated at a target rate regardless of whether previous requests have completed. For example, the system receives 200 transactions per second regardless of current latency.

~~~text
Load scheduler
   |    |    |    |
   v    v    v    v
 Scheduled request arrivals
   |    |    |    |
   +----+----+----+
          |
          v
      Database
~~~

This model fits event-driven systems, APIs with a defined arrival rate, or workloads testing the ability to sustain a target arrival rate. When the database slows down, queued requests can grow. The test tool must bound queues and detect when the load generator cannot sustain the target load.

### 6.3. Choosing the Appropriate Model

| System Characteristic | Model to Consider |
| --- | --- |
| Interactive users waiting for results before acting next | Closed workload |
| Events or requests arriving at a nearly fixed rate | Open workload |
| Testing maximum concurrent sessions | Closed workload |
| Testing arrival rate capacity and queueing behavior | Open workload |
| Simulating mixed interactive users and batches | Controlled combination of profiles |

Neither model is universally right. Both may be needed to evaluate different perspectives. When reporting results, clearly state the model and how the tool controls load.

## 7. Think Time and Processing Time Outside the Database

Think time is the interval a user or system waits between transactions. For example, after viewing a product, a user spends a few seconds reading before adding it to the cart.

Removing all think time can create a continuous request loop that does not resemble real users. Setting think time too high produces lower load than intended.

Distinguish between:

- **Think time:** time the user spends thinking or interacting.
- **Pacing:** wait interval added to control the iteration rate of a virtual user.
- **Response time:** time from sending a request to receiving the response according to the measurement definition.
- **Database time:** time the database spends executing or waiting while serving a request.
- **Application processing:** time the application spends processing before/after calling the database.

Example for one user:

- Average response time: 300 ms.
- Think time: 2,700 ms.
- One transaction cycle: about 3 seconds.

One user can generate roughly 1/3 of a transaction per second in steady state. 100 users can generate roughly 33 transactions/second, though the actual number depends on response time, pacing, and business flow.

## 8. Relationship Between Load Rate and Concurrent Users

Little's Law describes the relationship in a stable system:

\[
L = \lambda \times W
\]

Where:

- L: average number of requests or transactions in the system.
- λ: average arrival rate, e.g., requests/second.
- W: average time spent in the system, in seconds.

If the system receives 120 transactions/second and average response time is 0.25 seconds:

\[
L = 120 \times 0.25 = 30
\]

On average, about 30 transactions are being processed or waiting in the system. This does not necessarily mean 30 database connections; requests may wait at the web tier, connection pool, queue, or database.

For a closed workload with N users, response time R, and think time Z, approximate throughput is:

\[
X \approx \frac{N}{R+Z}
\]

For example, 100 users, 0.5-second response time, and 2-second think time:

\[
X \approx \frac{100}{0.5+2} = 40
\]

transactions per second. When response time rises, throughput in a closed model can drop even if the user count stays unchanged.

These formulas use averages and assume a stable system. When queues grow unboundedly, timeouts occur, or load changes rapidly, do not treat them as exact predictions.

## 9. Modeling Accessed Data

The right read/write ratio is still insufficient if test data does not reflect real distributions. The scenario should model:

- Number of customers, products, orders, and accounts.
- Distribution of orders per customer.
- Ratio of active to inactive customers.
- Number of hot products and their popularity levels.
- Distribution of order statuses.
- Data age and query ratio targeting recent data.
- Number of tenants and tenant size skew.
- NULL values, rare values, and skewed data.

If every virtual user accesses the same `customer_id` or `product_id`, the test can create an artificial hot key that does not exist in the real workload. Conversely, if all users pick keys completely uniformly at random, the test can miss hotspots caused by popular users or products.

### 9.1. Uniform vs. Skewed Distributions

Uniform distributions are easy to generate but rarely represent real data. Many systems exhibit long-tail distributions: a small set of customers or products accounts for most accesses, while the rest have low frequency.

Generate data containing:

- Popular group (hot keys).
- Medium-frequency group.
- Rare group.
- A few very large tenants or customers.
- Recent data and historical data.

Proportions among groups should come from telemetry or anonymized data statistics. If real data is unavailable, state assumptions explicitly and run additional skew profiles.

### 9.2. Working Set and Cache

The working set is the subset of data accessed repeatedly within a time window. If the entire test only touches a few hundred rows, the cache can hold all of it and turn the workload memory-resident. Those results differ from production where the working set exceeds RAM.

The scenario should specify:

- Dataset size relative to buffer cache.
- Query ratio hitting hot data versus cold data.
- Execution order and key reuse rate.
- Whether testing with a warm cache or cold cache.
- Whether cache state is kept consistent across runs.

Do not flush caches arbitrarily between test runs. Cold-cache tests and warm-cache tests answer different questions; document the conditions clearly.

## 10. Generating Valid Data and Business States

Write transactions require valid data and states. For example, checkout cannot always succeed if inventory is depleted; payment cannot be repeated on an already completed order if the system prevents duplicate transactions.

The scenario must specify:

- Initial seed data.
- Ratio of new records to existing records.
- How unique keys are generated for each virtual user.
- State transition rules.
- Success, rejection, and retry rates.
- How to reset or clean up data after tests.
- How to prevent two virtual users from unintentionally overwriting the same record.

Do not use a small set of keys across thousands of users if doing so causes artificial contention. At the same time, do not use strictly unique keys if production genuinely has hot keys. The goal is to reproduce a meaningful access distribution.

### 10.1. Idempotency and Retries

In real systems, clients may retry on timeout. If a write request is not idempotent, retries can create duplicate orders or payments. The scenario must use idempotency keys or equivalent mechanisms just like the real application.

Measure separately:

- Initial requests.
- Retries due to timeouts or transient errors.
- Transactions succeeding after retry.
- Transactions rejected or rolled back.

Do not automatically count retries as new business transactions when the goal is to measure business weights. However, retries still generate requests and SQL load, so account for them in total database load.

## 11. Designing Read/Write Ratios for Different Workload Types

There is no single standard read/write ratio for every application. Create profiles based on objectives:

### Read-heavy

For example, product lookup systems or dashboards:

- Many SELECTs with filters, sorting, and pagination.
- A portion of aggregate read queries.
- Small writes from profile or status updates.
- Working set and cache hit ratio have major impact.

### Write-heavy

For example, event ingestion or transactional systems:

- Many INSERT/UPDATE operations.
- Transaction log/WAL/redo and commit latency are critical.
- Index maintenance and page contention can rise.
- Batch size and concurrency affect throughput.

### Mixed OLTP

For example, e-commerce:

- Searching and viewing data.
- Checkout performing validation reads followed by multi-table writes.
- Status updates and order cancellations.
- Concurrent reporting that may require separate throttling.

### Mixed OLTP + analytics

A system handling both transactions and reporting must simulate:

- Background OLTP load.
- Scheduled or ad-hoc reports.
- Batch imports/cleanup.
- Contention effects across CPU, I/O, memory, temp space, and connections.

Do not run only read workloads separately and write workloads separately if production runs both concurrently. Isolated tests help isolate root causes; mixed workloads are essential to evaluate combined impact.

## 12. Building Load Profiles and Test Phases

A profile can specify:

| Component | Values to Define |
| --- | --- |
| Transaction mix | Weight of each business transaction |
| Read/write mix | Expected SQL read/write counts, rows, and bytes |
| Arrival rate | Incoming transactions or requests per second |
| Concurrency | Number of concurrent users, requests, or transactions |
| Think time/pacing | Wait interval between transactions |
| Dataset | Size, distribution, and working set |
| Duration | Ramp, steady-state, and soak durations |
| Success criteria | SLAs, throughput, error rate, and resource limits |

Commonly used phases:

1. **Smoke test:** low load to verify scripts, data, and business flows are correct.
2. **Baseline:** measurement at normal load, used as a comparison reference.
3. **Ramp-up:** stepping up load to observe trends.
4. **Steady-state:** holding target load long enough for stable measurement.
5. **Peak/spike:** simulating peak hours or sudden load surges.
6. **Soak:** sustaining load over an extended period to detect accumulation of connections, memory, locks, or logs.
7. **Ramp-down/recovery:** reducing load and observing system recovery.

Not every test needs every phase. Choose based on the questions to answer and environment constraints. A test that is too short may only measure warm cache or bursts; a test that is too long may mutate data enough that comparisons across runs are no longer equivalent.

## 13. Complete Example: Online Store Workload

Suppose the goal is to evaluate the database during peak hours. The chosen load unit is completed business transactions at the API layer.

### 13.1. Transaction Mix

| Transaction | Weight | Characteristics |
| --- | ---: | --- |
| Search | 35% | Read-heavy, filtering and sorting |
| Product detail | 25% | Read single product and displayed stock |
| Cart update | 10% | Read cart, write cart line items |
| Checkout | 12% | Multiple SELECTs and DMLs inside a transaction |
| Order history | 12% | Read by customer, paginated |
| Cancel order | 3% | Read status and update order/inventory |
| Profile update | 3% | Read and update profile |
| **Total** | **100%** | |

### 13.2. Target Load Rate

The target is 250 business transactions/second. Rate per type:

| Transaction | Target Rate |
| --- | ---: |
| Search | 87.5/s |
| Product detail | 62.5/s |
| Cart update | 25/s |
| Checkout | 30/s |
| Order history | 30/s |
| Cancel order | 7.5/s |
| Profile update | 7.5/s |

Fractional rates represent time-averaged values. The load generator should distribute requests so the long-term weights match the target; it does not need to send half a transaction in any individual second.

### 13.3. Read/Write Mix

The test team measured per execution:

| Transaction | SELECT | DML |
| --- | ---: | ---: |
| Search | 2 | 0 |
| Product detail | 2 | 0 |
| Cart update | 2 | 1 |
| Checkout | 5 | 3 |
| Order history | 2 | 0 |
| Cancel order | 2 | 2 |
| Profile update | 1 | 1 |

SELECTs per second:

\[
87.5 \times 2 + 62.5 \times 2 + 25 \times 2 + 30 \times 5 + 30 \times 2 + 7.5 \times 2 + 7.5 \times 1
= 582.5
\]

DMLs per second:

\[
25 \times 1 + 30 \times 3 + 7.5 \times 2 + 7.5 \times 1 = 137.5
\]

Read statement share:

\[
\frac{582.5}{582.5+137.5} \approx 80.90\%
\]

Write statement share:

\[
\frac{137.5}{582.5+137.5} \approx 19.10\%
\]

This is the expected statement mix. To evaluate storage, also measure rows examined, rows changed, logical/physical reads, log bytes, and temp I/O.

### 13.4. Data and User Behavior

- 2 million customers, with a small subset active frequently.
- 500,000 products, with a popular product group accounting for most views.
- 50 million historical orders.
- Some enterprise customers with order volumes far above average.
- Search uses keywords following a popular/rare distribution rather than a single fixed keyword.
- Checkout uses valid carts and inventory, avoiding reuse of order IDs.
- Think time is applied to product browsing flows, while API arrival rate is controlled separately in an open workload profile.

### 13.5. Execution Schedule

- Smoke: 2 minutes at low load.
- Baseline: 10 minutes at 50 transactions/second.
- Ramp-up: stepping through 50, 100, 150, 200, 250 transactions/second.
- Steady-state: holding 250 transactions/second for 30 minutes.
- Peak: surging to 350 transactions/second for 5 minutes if burst testing is in scope.
- Soak: holding the long-term expected load for 2 hours.

These durations are examples only; actual durations must suit the environment and test objectives.

### 13.6. Validation Metrics

- Actual transaction weights close to target weights.
- Request/transaction rate achieved for both issued and completed loads.
- p50/p95/p99 per transaction type.
- Error, timeout, retry, and rollback rates.
- Actual SQL statement rate and read/write mix.
- Rows examined, rows changed, and logical/physical reads.
- Lock waits, deadlocks, and transaction duration.
- CPU, memory, I/O, log flush, temp spill, and connection pool wait.

If total throughput reaches 250/s but checkout p99 exceeds the SLA or rollback rates climb, you cannot conclude the workload meets requirements based solely on aggregate throughput.

## 14. Separating Application Load from Direct Database Load

There are two common ways to organize tests:

### End-to-end Load Test

Sends requests through the API or application like real users. This includes the network, application server, connection pool, application cache, and database. It answers how the complete system handles load.

### Database-focused Workload Test

Issues SQL or transactions directly to the database using a driver or specialized tool. This tests the database under controlled conditions, but bypasses part of the application overhead and how the application manages connections.

The two approaches complement each other:

- End-to-end exposes bottlenecks across the full stack.
- Database-focused isolates SQL, lock, I/O, and transaction costs.

If running SQL directly, preserve the same parameters, weights, transaction boundaries, and data as the application. Otherwise, results will not represent the real workload.

## 15. Transaction Correctness During Load Generation

Load tests must generate business-meaningful load. A scenario generating thousands of requests where most fail due to invalid data will not exercise the intended database behavior.

For each transaction:

- Verify preconditions before writing.
- Use appropriate unique keys or idempotency keys.
- Verify commit/rollback and returned results.
- Record business errors separately from infrastructure errors.
- Ensure generated data does not corrupt subsequent runs.
- Have a post-test cleanup strategy.

If the test continuously inserts new data, database size grows throughout the test. Track table, index, partition, and log sizes as well as cache hit ratios. Reset the dataset between runs or use a controlled-growth dataset.

### Reads and Writes Must Have Realistic Dependencies

Do not create completely independent UPDATEs if production usually reads status before updating. Nor should all users update the exact same row if production uses diverse keys. Modeling realistic dependencies helps surface lock contention, deadlocks, and hot keys accurately.

## 16. Common Mistakes in Scenario Design

### Running Only a Single SELECT Statement

A single query is useful for inspecting a plan, but it does not represent an application's transaction mix, concurrency, or read/write interactions.

### Using Read/Write Ratios Without a Denominator

80/20 by business transaction differs from 80/20 by SQL statement, rows, or bytes. Always state how it is calculated.

### Using the Same Data for Every User

This can create artificial hotspots, abnormal cache hit rates, and unrepresentative lock contention. Use a key distribution matching the workload.

### Using Too Small a Dataset

The entire working set may fit in cache; indexes and execution plans can change as data grows. The dataset must be close enough to target scale or follow a clear scaling profile.

### Ignoring Mixed Transactions

Running read-only and write-only workloads separately does not reveal how they interfere when production runs them concurrently.

### Ignoring Think Time or Pacing

The load generator may produce far higher or lower load than intended.

### Failing to Distinguish Open and Closed Workloads

A closed workload automatically reduces its arrival rate when the server slows down; an open workload maintains the arrival rate and exposes queueing. Choosing the wrong model can mask saturation.

### Reporting Only Aggregate Throughput

One slow transaction type can be hidden by many fast read transactions. Measure per transaction class and by percentiles.

### Letting the Load Generator Become the Bottleneck

Insufficient CPU, network, or worker threads on the load generator can make actual request rates lower than configured. Monitor both the load generator and the database.

## 17. End-to-End Scenario Design Process

1. **Define objectives:** check SLAs, capacity, regression, scaling, or peak resilience.
2. **Catalog transactions:** select key business flows and define counting units.
3. **Describe each flow:** application steps, SQL, transaction boundaries, read/write data, and expected outcomes.
4. **Measure weights:** gather frequencies from telemetry/logs or state assumptions explicitly.
5. **Compute transaction mix:** convert weights into per-type rates at the target load.
6. **Compute read/write mix:** count SQL statements, rows, and bytes separately; do not use a single ratio for all goals.
7. **Select load model:** open/closed, think time, pacing, and concurrency.
8. **Design dataset:** size, working set, hot keys, long-tail, tenants, and business states.
9. **Design profiles:** normal, peak, read-heavy, write-heavy, mixed, and batch if needed.
10. **Define execution schedule:** smoke, baseline, ramp-up, steady-state, spike, soak, and recovery.
11. **Set pass/fail criteria:** per-transaction SLAs, errors, retries, rollbacks, and post-test data verification.
12. **Run a small trial:** verify scripts, weights, data, and load-generation tools.
13. **Measure target load:** capture metrics across application, database, OS, and load generator.
14. **Reconcile against reality:** verify whether actual weights, read/write mix, concurrency, and transaction durations match the model.
15. **Save the scenario:** version-control SQL, data, drivers, configuration, profiles, and seeds for repeatability.

## 18. Key Principles to Remember

- Test scenarios must start from business transactions and real data flows.
- Distinguish between business transaction, API request, database transaction, and SQL statement.
- Transaction weights must share the same denominator and sum to 100%.
- Read/write ratios by transaction, statement, row, and byte are distinct quantities.
- Calculate each transaction type's rate from the target transaction rate and defined weights.
- Record SELECT/DML counts, rows examined, rows changed, bytes, logical/physical reads, and log volume when sizing is required.
- Choose open or closed workloads based on how requests actually arrive; document think time and pacing.
- Use data distributions, hot keys, and working sets close to production to avoid skewed results.
- Test mixed workloads to uncover interactions among reads, writes, batches, and reports.
- Evaluate each transaction class via throughput, p95/p99, errors, and correctness rather than looking only at aggregate throughput.
- Save profiles and datasets so tests are repeatable and fairly comparable.

A good scenario turns business behavior into measurable, repeatable load. When transaction mix, read/write ratios, arrival rates, think time, data, and transaction boundaries are clearly defined, the test team can reproduce load much closer to reality. Combining per-transaction results with execution plans, I/O, memory, and lock metrics helps pinpoint true bottlenecks and verify the impact of performance optimizations.
