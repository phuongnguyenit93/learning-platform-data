# Setting Up a Reproducible Dataset, Sample Workload, and Baseline

A performance measurement only has comparative value when test conditions are controlled. If the first run uses 100,000 customers and the second uses 2 million customers; if the cache is warm on the first run but cold on the next; or if the checkout ratio changes between two runs, latency differences cannot be attributed solely to a SQL or index change.

Setting up a reproducible baseline consists of three interconnected parts: a representative dataset, a sample workload reflecting business transactions, and a measurement procedure that can be rerun under the same conditions. The dataset must preserve realistic scale, distribution, relationships, and skew. The sample workload must preserve transaction weights, read/write mix, concurrency, and request arrival patterns. The baseline must record configuration, versions, statistics, execution plans, measurements, and data state so that subsequent runs can be compared fairly.

This lesson belongs to the **Capstone Practice** chapter of the DATABASE_PERFORMANCE module. The module trains database performance optimization methods based on workload measurement, execution plans, statistics, and data access mechanisms; its content covers index design, SQL improvement, identifying transaction contention, I/O and memory bottlenecks, and verifying results after tuning. Therefore, this practical exercise connects data generation with workload design, execution plan collection, measuring CPU, memory, I/O, and locks, and validating impact after each optimization.

## 1. What Is a Reproducible Baseline?

A baseline is a set of measurements collected under a defined configuration and workload, used as a benchmark to evaluate future changes. A baseline is not just a throughput number or query runtime. It must describe the conditions thoroughly enough for someone else to reproduce the measurement.

A useful baseline needs to fix or record:

- Database engine, driver, and load generator application versions.
- Schema, constraints, indexes, partitions, and database configuration.
- Data scale, key distribution, data skew, and data point-in-time.
- Optimizer statistics and relevant maintenance state.
- Transaction mix, read/write ratio, query parameters, and load rate.
- Number of users, concurrency, think time, or arrival rate.
- Connection pool size, worker count, and load generator limits.
- CPU, RAM, storage, network, filesystem, and database host configuration.
- Cache state, warm-up duration, measurement duration, and iteration count.
- Completed throughput, percentile latencies, errors, retries, and rollbacks.
- CPU, memory, I/O, temp usage, lock wait, log flush, and connection wait.
- Execution plans or query identifiers of critical queries.

When any of these factors change, results may change even if SQL code remains unchanged. Therefore, each run needs an identifier and a manifest recording the conditions.

### 1.1. Baseline, target, and regression

| Concept | Meaning |
| --- | --- |
| Baseline | Measurement results under the configuration chosen as the benchmark |
| Target | Goal to achieve, e.g., p95 below SLA at a specified throughput |
| Candidate | Configuration or change currently under evaluation |
| Regression | Degraded results compared to baseline outside acceptable variance bounds |
| Improvement | Better results while still meeting correctness and other goals |

The baseline can be updated when hardware, data, or target workload intentionally changes. When updating, retain the old baseline and clearly document the reason, version, and differing conditions.

## 2. Defining Objectives and Practice Scope

Before generating data, answer the following:

1. Do we need to evaluate the database, the application, or the entire system?
2. Which transactions directly affect the SLA?
3. What are normal load and peak load?
4. What is the current data scale and expected scale after growth?
5. Is the workload read-heavy, write-heavy, analytical, or mixed?
6. Do we need to test latency, throughput, concurrency, capacity, or long-term stability?
7. Which changes will be compared against the baseline?

Example capstone objectives:

- Test a mixed OLTP workload for an online store.
- Generate customer, product, inventory, order, and order item data.
- Use a data distribution with popular customer and product groups.
- Generate search, detail view, order history view, checkout, and reporting requests.
- Maintain a sample load at 100 business transactions per second during the measurement phase.
- Collect p50/p95/p99, throughput, errors, CPU, memory, I/O, temp, and lock wait.
- Repeat measurements after changing a single factor such as an index or SQL query.

This is an example scale to illustrate how to organize the exercise. When implementing, adjust data size and load according to the capacity of the test environment.

## 3. Designing a Representative Dataset

A benchmark dataset needs to represent both data scale and data shape. Simply creating the right total number of rows is not enough. Two tables with the same one million rows but different cardinality, row width, NULL ratio, and value distribution can produce very different execution plans.

### 3.1. Scale and scale factor

Define scale using the following quantities:

- Number of rows per table.
- Total data and index size.
- Number of distinct values for filter and join key columns.
- Number of partitions or shards.
- Average and maximum number of rows per group.
- Frequently accessed working set relative to RAM.
- Data growth rate during the test period.

Data tiers can be defined as:

| Tier | Objective | Example Scale |
| --- | --- | --- |
| Smoke | Verify scripts and business flows | 1% of target data |
| Development | Fast iteration when modifying SQL | 5–10% |
| Baseline | Evaluate plans and resources | Close to the agreed test scale |
| Capacity | Evaluate growth and limits | 1.5–2x baseline scale or based on forecast |

These ratios are just example organization patterns. What matters is clearly storing the scale factor and not comparing two runs with different data scales without calibration.

### 3.2. Cardinality and distribution

For each important column, record:

- Number of distinct values.
- Most common value and its proportion.
- Histogram or frequency quantiles.
- Proportion of NULLs and default values.
- Correlation between columns.
- Distribution over time.

Do not generate completely uniform data if production has a long tail. For example, a group of enterprise customers might generate more orders than thousands of regular customers combined. A few best-selling products might account for the majority of views and inventory updates.

### 3.3. Relationships and consistency

The dataset must preserve foreign key relationships and business rules:

- Every order belongs to a valid customer.
- Every order item references an existing order and product.
- Quantities and prices are non-negative.
- Order total amounts match line items according to rounding rules.
- Inventory is non-negative if the business does not allow overselling.
- Order statuses follow valid transitions.

If seed data is invalid, the workload may fail due to constraints or business logic rather than database performance.

### 3.4. Working set and hot/cold data

The working set is the subset of data accessed repeatedly during the observation window. You should simulate:

- Hot data: frequently accessed customers, products, or orders.
- Warm/medium data: the majority of data with moderate access frequency.
- Cold data: old historical records, rarely accessed.
- New data: records continuously created or updated.

If the entire dataset is smaller than the buffer cache, the benchmark may mostly measure CPU and cache hits. If the dataset is larger than RAM, physical I/O and storage latency may dominate. Clearly document whether the goal is a warm-cache or cold-cache test.

## 4. Using Reproducible Synthetic Data

Synthetic data allows generating large scale without introducing real personal data into the test environment. To be reproducible, the generator must produce the same dataset given the same inputs and the same script version.

### 4.1. Data generation rules

- Use patterned IDs and ranges reserved for seed data.
- Use deterministic formulas derived from IDs to generate categories, statuses, and dates.
- If randomness is needed, record the seed and ensure the generator uses the seed deterministically.
- Avoid depending on current wall-clock time or non-deterministic execution order.
- Record the generator version and scale factor.
- Store row counts and some aggregate checksums to verify after loading.

For example, category can be generated using modulo arithmetic on `product_id`; creation date can be based on a hash or deterministic formula of `order_id`. The same ID always generates the same value.

### 4.2. Anonymized real data

If distributions closer to production are needed, an anonymized copy prepared through an approved process can be used. Personal identifiers, tokens, secrets, payment details, and sensitive data must be removed or transformed. Only retain characteristics needed for benchmarking such as distributions, correlations, sizes, and skew.

There is no need to bring raw production data directly into tests just for realism. Synthetic data with measured and well-described distributions is usually sufficient for most performance tests.

## 5. Creating a Sample Dataset in PostgreSQL

This section builds an illustrative dataset for an online store. The SQL uses PostgreSQL syntax, specifically `generate_series` and `LATERAL`. For MySQL, SQL Server, Oracle, or other RDBMSs, translate the data generation part to the corresponding syntax; the principles of scale, distribution, and reproducibility remain the same.

Default dataset:

- 100,000 customers.
- 10,000 products.
- 1,000,000 orders.
- Average of 1–4 order items per order.
- 100 customers significantly more active than the rest.
- Most orders concentrated in a recent time window, with the remainder spread over a longer period.

### 5.1. Creating the schema

~~~sql
CREATE TABLE customers (
    customer_id bigint PRIMARY KEY,
    region_code text NOT NULL,
    created_at date NOT NULL,
    is_active boolean NOT NULL
);

CREATE TABLE products (
    product_id bigint PRIMARY KEY,
    category_id integer NOT NULL,
    unit_price numeric(12, 2) NOT NULL CHECK (unit_price >= 0),
    is_active boolean NOT NULL
);

CREATE TABLE inventory (
    product_id bigint PRIMARY KEY REFERENCES products(product_id),
    available_qty integer NOT NULL CHECK (available_qty >= 0),
    updated_at timestamptz NOT NULL
);

CREATE TABLE orders (
    order_id bigint PRIMARY KEY,
    customer_id bigint NOT NULL REFERENCES customers(customer_id),
    created_at timestamptz NOT NULL,
    status text NOT NULL,
    source_channel text NOT NULL,
    total_amount numeric(14, 2) NOT NULL DEFAULT 0
);

CREATE TABLE order_items (
    order_id bigint NOT NULL REFERENCES orders(order_id),
    line_no integer NOT NULL,
    product_id bigint NOT NULL REFERENCES products(product_id),
    quantity integer NOT NULL CHECK (quantity > 0),
    unit_price numeric(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
~~~

Primary keys automatically create corresponding indexes. Indexes supporting business queries will be created after data loading to avoid per-row index maintenance overhead during bulk load.

### 5.2. Loading customers

~~~sql
INSERT INTO customers (
    customer_id,
    region_code,
    created_at,
    is_active
)
SELECT
    g,
    'R' || lpad((1 + (g % 12))::text, 2, '0'),
    DATE '2020-01-01' + (g % 1800)::integer,
    (g % 10 <> 0)
FROM generate_series(1, 100000) AS s(g);
~~~

The formula creates 12 regions and an active customer ratio of about 90%. Data is completely deterministic based on `customer_id`.

### 5.3. Loading products and inventory

~~~sql
INSERT INTO products (
    product_id,
    category_id,
    unit_price,
    is_active
)
SELECT
    g,
    1 + ((g * 7) % 100)::integer,
    round(5 + ((g * 19) % 100000)::numeric / 100, 2),
    (g % 20 <> 0)
FROM generate_series(1, 10000) AS s(g);

INSERT INTO inventory (
    product_id,
    available_qty,
    updated_at
)
SELECT
    product_id,
    100000 + (product_id % 5000)::integer,
    TIMESTAMPTZ '2025-01-01 00:00:00+00'
FROM products;
~~~

Initial inventory is large enough so the test does not quickly turn into an out-of-stock failure workload. If the goal is to test inventory contention, create a separate profile with lower quantities and a clear hot-product distribution.

### 5.4. Loading orders with skewed distribution

~~~sql
INSERT INTO orders (
    order_id,
    customer_id,
    created_at,
    status,
    source_channel,
    total_amount
)
SELECT
    g,
    CASE
        WHEN g % 10 = 0
            THEN 1 + ((g / 10) % 100)
        ELSE 101 + ((g * 7919) % 99900)
    END,
    (
        CASE
            WHEN g % 5 <> 0
                THEN TIMESTAMP '2025-01-01 00:00:00'
                     + ((g * 37) % 90)::integer * INTERVAL '1 day'
            ELSE TIMESTAMP '2022-01-01 00:00:00'
                 + ((g * 7919) % 1000)::integer * INTERVAL '1 day'
        END
    ) + ((g * 13) % 86400)::integer * INTERVAL '1 second',
    CASE
        WHEN g % 100 < 60 THEN 'PAID'
        WHEN g % 100 < 85 THEN 'SHIPPED'
        WHEN g % 100 < 95 THEN 'PENDING'
        ELSE 'CANCELLED'
    END,
    CASE
        WHEN g % 4 = 0 THEN 'WEB'
        WHEN g % 4 = 1 THEN 'MOBILE'
        WHEN g % 4 = 2 THEN 'STORE'
        ELSE 'PARTNER'
    END,
    0
FROM generate_series(1, 1000000) AS s(g);
~~~

Each order has a `customer_id` determined by `order_id`. Roughly 10% of orders are assigned to 100 heavily active customers; the remainder are spread across the larger customer group. This is an intentional skewed distribution to test order history queries, `GROUP BY`, and heavy customer handling.

80% of orders are created within a recent 90-day window, and 20% span a longer range. Status has a distribution of 60% PAID, 25% SHIPPED, 10% PENDING, and 5% CANCELLED. The proportions are determined by formulas, independent of random seeds.

### 5.5. Loading order items

~~~sql
INSERT INTO order_items (
    order_id,
    line_no,
    product_id,
    quantity,
    unit_price
)
SELECT
    o.order_id,
    s.line_no,
    p.product_id,
    1 + ((o.order_id + s.line_no) % 5)::integer,
    p.unit_price
FROM orders AS o
CROSS JOIN LATERAL generate_series(
    1,
    1 + (o.order_id % 4)::integer
) AS s(line_no)
JOIN products AS p
    ON p.product_id =
       1 + ((o.order_id * 31 + s.line_no * 17) % 10000);
~~~

Each order has between 1 and 4 line items. The product is selected via a deterministic formula from `order_id` and `line_no`. Line item price is taken from the `products` table so the data stays consistent.

### 5.6. Calculating order total amount from line items

~~~sql
UPDATE orders AS o
SET total_amount = x.total_amount
FROM (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS total_amount
    FROM order_items
    GROUP BY order_id
) AS x
WHERE x.order_id = o.order_id;
~~~

This update belongs to the dataset generation step and is not included in workload measurement time. It ensures `total_amount` equals the sum of line item values according to the seed data.

### 5.7. Creating indexes for the initial workload

~~~sql
CREATE INDEX ix_orders_customer_created
    ON orders (customer_id, created_at DESC, order_id DESC);

CREATE INDEX ix_orders_created_status
    ON orders (created_at, status);

CREATE INDEX ix_products_category_active
    ON products (category_id, is_active, product_id);

CREATE INDEX ix_order_items_product
    ON order_items (product_id);
~~~

These are baseline indexes for the illustrative queries below, not the optimal index set for every application. Before creating indexes, review the actual workload and write overhead. Do not create redundant indexes just so every query has its own dedicated index.

### 5.8. Updating statistics

~~~sql
ANALYZE customers;
ANALYZE products;
ANALYZE inventory;
ANALYZE orders;
ANALYZE order_items;
~~~

Statistics help the optimizer estimate cardinality and choose execution plans. After loading large amounts of data or significantly changing distributions, update statistics before taking a baseline. Record the `ANALYZE` timestamp and important statistics settings.

## 6. Validating the Dataset After Loading

Do not start benchmarking before checking row counts, relationships, and distributions.

### 6.1. Counting rows

~~~sql
SELECT 'customers' AS table_name, COUNT(*) AS row_count FROM customers
UNION ALL
SELECT 'products', COUNT(*) FROM products
UNION ALL
SELECT 'inventory', COUNT(*) FROM inventory
UNION ALL
SELECT 'orders', COUNT(*) FROM orders
UNION ALL
SELECT 'order_items', COUNT(*) FROM order_items;
~~~

Expected results with the default seed:

| Table | Expected Row Count |
| --- | ---: |
| customers | 100,000 |
| products | 10,000 |
| inventory | 10,000 |
| orders | 1,000,000 |
| order_items | Depends on 1–4 items/order by formula |

### 6.2. Checking status distribution

~~~sql
SELECT status, COUNT(*) AS row_count
FROM orders
GROUP BY status
ORDER BY status;
~~~

Compare the results against the status ratios in the generator. Additional checks can be run by `source_channel`, month, region, and active status.

### 6.3. Finding heavy customer groups

~~~sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_amount) AS revenue
FROM orders
GROUP BY customer_id
ORDER BY order_count DESC
LIMIT 20;
~~~

Results should show the hot customer group having a markedly higher order count. If the distribution appears unexpectedly uniform, inspect the generator or key assignment logic.

### 6.4. Checking total amounts

~~~sql
SELECT COUNT(*) AS mismatched_orders
FROM orders AS o
JOIN (
    SELECT order_id, SUM(quantity * unit_price) AS calculated_total
    FROM order_items
    GROUP BY order_id
) AS x ON x.order_id = o.order_id
WHERE o.total_amount <> x.calculated_total;
~~~

The expected result is 0. You can add checks for foreign keys, non-negative inventory, and line item counts per order. These validation queries are not part of the measured workload; run them before snapshotting the dataset.

## 7. Building a Sample Workload from Business Transactions

The dataset only establishes the access conditions. The workload determines how the database is actually used. Build the load from meaningful user transactions or background jobs.

Example online store workload:

| Transaction | Weight | Access Type |
| --- | ---: | --- |
| Product detail view | 35% | Read a single product and its inventory |
| Order history view | 25% | Read by `customer_id`, sort, and limit |
| Product search | 20% | Read by category and status |
| Checkout | 15% | Read check and multi-table write |
| Revenue report | 5% | Read many rows, aggregate, and sort |
| **Total** | **100%** | |

These weights are a sample profile. When telemetry is available, replace them with measured weights from normal or peak hours. Save separate profiles for normal, peak, read-heavy, write-heavy, and mixed workloads.

### 7.1. Product detail query

~~~sql
SELECT
    p.product_id,
    p.category_id,
    p.unit_price,
    p.is_active,
    i.available_qty
FROM products AS p
JOIN inventory AS i
    ON i.product_id = p.product_id
WHERE p.product_id = $1;
~~~

Parameter `$1` is bound via the driver. The load generator selects `product_id` according to a hot/cold distribution rather than using only one fixed ID.

### 7.2. Order history query

~~~sql
SELECT
    order_id,
    created_at,
    status,
    total_amount
FROM orders
WHERE customer_id = $1
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

This query uses the index on `customer_id` and chronological order. Test both regular customers and heavy customers to observe cardinality differences.

### 7.3. Product search query

~~~sql
SELECT
    product_id,
    category_id,
    unit_price
FROM products
WHERE category_id = $1
  AND is_active = TRUE
ORDER BY product_id
LIMIT 20;
~~~

The `category_id` parameter should be chosen according to a realistic distribution. Not every category has the same number of products.

### 7.4. Revenue report query

~~~sql
SELECT
    date_trunc('day', created_at) AS order_day,
    status,
    COUNT(*) AS order_count,
    SUM(total_amount) AS revenue
FROM orders
WHERE created_at >= $1
  AND created_at < $2
GROUP BY date_trunc('day', created_at), status
ORDER BY order_day, status;
~~~

This query generates heavier read and aggregation load than lookup queries. The proportion of reports in the workload must reflect real frequency; if only OLTP testing is needed, reports can be run as a separate background workload.

### 7.5. Illustrative checkout transaction

Checkout needs to read and write within a single transaction to ensure inventory and order consistency. The example below uses PostgreSQL prepared statement placeholders; the application must check the number of updated rows:

~~~sql
BEGIN;

UPDATE inventory
SET available_qty = available_qty - $1,
    updated_at = clock_timestamp()
WHERE product_id = $2
  AND available_qty >= $1;

-- The application must verify that UPDATE affects exactly one row.
-- Otherwise, ROLLBACK and return an out-of-stock or invalid data result.

INSERT INTO orders (
    order_id,
    customer_id,
    created_at,
    status,
    source_channel,
    total_amount
)
VALUES ($3, $4, clock_timestamp(), 'PENDING', 'WEB', 0);

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price
)
VALUES
    ($3, 1, $2, $1, $5);

UPDATE orders
SET total_amount = (
    SELECT SUM(quantity * unit_price)
    FROM order_items
    WHERE order_id = $3
)
WHERE order_id = $3;

COMMIT;
~~~

This is an illustrative single-line-item flow. Real workloads may have multiple line items and checks for cart, pricing, coupons, or payment. `order_id` must be unique; in tests, a new ID range starting after the maximum seed ID can be reserved. When `UPDATE inventory` affects 0 rows, the application must roll back the transaction instead of proceeding to create the order.

## 8. Calculating Transaction Rate and Read/Write Mix

Assume the target load is 100 business transactions/second under the sample profile:

| Transaction | Weight | Target Rate |
| --- | ---: | ---: |
| Product detail | 35% | 35/s |
| Order history | 25% | 25/s |
| Product search | 20% | 20/s |
| Checkout | 15% | 15/s |
| Revenue report | 5% | 5/s |

The rate for each type is calculated as total rate multiplied by weight. This is the business transaction rate, not the SQL statement rate.

If each execution has the following average statement counts:

| Transaction | SELECT | DML |
| --- | ---: | ---: |
| Product detail | 1 | 0 |
| Order history | 1 | 0 |
| Product search | 1 | 0 |
| Checkout | 2 | 5.5 |
| Revenue report | 1 | 0 |

Checkout has an average of 5.5 write operations because the example includes one inventory update, one order insert, an average of 2.5 order item inserts, and one total update. If the application uses batch inserts or calculates the total before inserting, the statement count will differ.

Number of SELECTs per second:

\[
R = 35 \times 1 + 25 \times 1 + 20 \times 1 + 15 \times 2 + 5 \times 1
= 115
\]

Number of DMLs per second:

\[
W = 15 \times 5.5 = 82.5
\]

Approximate read statement share:

\[
P_R = \frac{115}{115 + 82.5} \approx 58.23\%
\]

The write statement share is approximately 41.77%. This is only the read/write mix by statement count. For I/O sizing, also measure rows examined, rows changed, logical/physical reads, bytes transferred, WAL/log bytes, and flushes.

If a SELECT returns millions of rows while an INSERT writes one row, the statement ratio does not reflect data volume. Always state the denominator clearly when reporting a read/write ratio.

## 9. Choosing a Load Generation Model

### 9.1. Closed workload

Each virtual user sends a transaction, waits for a response, pauses for think time, and then sends the next transaction. This model is suitable for simulating a fixed number of interactive users.

With N users, response time R, and think time Z, approximate steady-state throughput is:

\[
X \approx \frac{N}{R + Z}
\]

When the system slows down, closed-loop users automatically reduce their request submission rate. Therefore, a closed workload can mask queueing if you only observe user count.

### 9.2. Open workload

Requests are issued at a target arrival rate without waiting for previous requests to complete. This model fits systems receiving events or requests at a relatively fixed arrival rate.

With an open workload, when the database slows down, the number of queued requests can grow. The load generator needs enough CPU, network, and workers to sustain the arrival rate; otherwise, actual load falls below the configured target.

### 9.3. Think time and pacing

Think time simulates the time a user spends reading or interacting between requests. Pacing is an added pause to control iteration rate. Record these two parameters separately, as they directly impact concurrency and throughput.

Do not mix think time into database time. Measure application-tier response time and database execution/wait time separately to isolate bottlenecks.

## 10. Preparing the Environment Before Measuring

Before each run, verify:

- The database is in a steady state with no out-of-band jobs running.
- Schema, indexes, constraints, and partitions match the target version.
- Dataset matches the scale factor and checksums.
- Statistics have been updated following a fixed procedure.
- Cache is prepared according to the warm or cold goal.
- Connection pool, timeout, isolation level, and retry policy are recorded.
- The load generator has sufficient resources and synchronized clocks.
- Logging/monitoring is configured consistently.
- No other benchmarks are running concurrently to skew results.
- The environment is authorized for load testing and has appropriate safety limits.

If running a warm-cache test, perform warm-up using the same workload before the measurement window. If running a cold-cache test, follow a supported and safe cache-clearing procedure for the environment; never flush caches arbitrarily on production.

## 11. Defining the Baseline Protocol

A sample protocol:

1. Restore the seeded dataset snapshot.
2. Verify row counts, distributions, and validation aggregates.
3. Verify indexes, schema, and statistics.
4. Record engine version, configuration, CPU, RAM, and storage.
5. Run a low-load smoke test to verify scripts.
6. Run warm-up for a fixed duration.
7. Apply workload at the target arrival rate or concurrency.
8. Hold steady-state for the defined measurement window.
9. Record metrics periodically and save logs for individual transactions.
10. Stop load and wait for the system to return to a steady state.
11. Save results, query plans, and the manifest.
12. Restore the same snapshot before the next run.

Example run schedule:

| Phase | Example Duration | Purpose |
| --- | ---: | --- |
| Smoke | 2 minutes | Verify scripts and data |
| Warm-up | 5 minutes | Stabilize caches and connections |
| Steady-state | 15 minutes | Collect primary measurements |
| Cool-down | 3 minutes | Observe queues and resource recovery |

Perform at least three repetitions if the environment permits. Report the median and variance across runs; if runs diverge significantly, investigate the cause before drawing conclusions.

## 12. Metrics to Collect

### 12.1. At the application and transaction tier

- Offered request rate and completed transaction rate.
- Throughput per transaction class.
- p50, p95, and p99 response times.
- Error rate, timeouts, retries, and rollbacks.
- Queue wait and connection pool wait.
- Application processing time outside the database.

### 12.2. At the database

- Query execution time and query count.
- Estimated rows versus actual rows.
- Logical reads and physical reads.
- Rows returned, rows examined, and rows changed.
- CPU time and wait events.
- Lock waits, deadlocks, blocked sessions, and transaction age.
- Commit rate, log flush latency, and log bytes.
- Temp reads/writes, spill count, and spill bytes.
- Active sessions, worker usage, and memory grants/work areas.

### 12.3. At the OS and storage

- CPU utilization, run queue, and context switches.
- RAM, page faults, swap, and memory pressure.
- Read/write IOPS, throughput, latency, and queue depth.
- Remaining disk capacity and file growth rate.
- Network throughput and retransmissions, if any.

### 12.4. At the load generator

- CPU and memory.
- Number of active workers/threads.
- Network bandwidth.
- Issued requests versus target requests.
- Internal queues, dropped requests, and client-side errors.

If the load generator saturates, database measurements no longer represent the target load.

## 13. Saving Execution Plans and Optimizer State

For critical queries, save:

- Normalized SQL text and bind parameter profile.
- Query ID, plan hash, or equivalent identifier.
- Estimated rows and actual rows.
- Join order, access path, and sort/hash operators.
- Buffer/logical reads, physical I/O, and temp spills.
- CPU time and elapsed time.
- Statistics timestamp and relevant optimizer configuration.

In PostgreSQL, `EXPLAIN` can be used to inspect plans. In a test environment, `EXPLAIN ANALYZE` actually executes the statement and can generate load or modify data if the statement performs writes. `EXPLAIN (ANALYZE, BUFFERS, SETTINGS)` is a useful example for read queries on supported versions; some options like `WAL` depend on version. Do not run it arbitrarily on production or on uncontrolled write statements.

An identical plan hash does not guarantee identical runtime: cache, concurrency, storage, and parameter distributions can still differ. Conversely, a plan change does not always mean a regression; compare actual performance.

## 14. Managing Data State Between Runs

Write workloads mutate the dataset. Without resetting, subsequent runs may have more orders, lower inventory, larger indexes, or different status distributions.

Strategies:

- Snapshot/restore: restore the exact same data state before each run.
- Database clone: create a clone from a snapshot for each benchmark run.
- Re-seed: run the deterministic generator and reload from scratch.
- Transaction rollback: suitable for some isolated write tests, but may not represent actual commit cost.
- Per-run data ranges: avoid ID collisions and allow batch cleanup.

For real commit workloads, do not use rollback for the entire test if the goal is to measure WAL, log flush, index maintenance, or commit overhead. Reset via snapshot between runs.

### 14.1. Pre- and post-run state verification

Save:

- Row count per table.
- Min/max ID and timestamp.
- Counts by status/category/region.
- Total amount or business checksums.
- Table and index sizes.
- Number of new rows created during the run.
- Inventory or critical resource state.

These values help detect dataset drift before comparing results.

## 15. Manifest Recording Benchmark Conditions

Each run should have a manifest. Example:

~~~yaml
run_id: dbperf-baseline-2026-01
module: DATABASE_PERFORMANCE
environment: isolated-performance-test
database:
  engine: PostgreSQL
  version: "<record exact version>"
  schema_revision: "<migration or schema hash>"
  configuration_revision: "<configuration hash>"
  statistics_time: "<timestamp>"
  cache_profile: warm
hardware:
  cpu: "<model and vCPU count>"
  memory_gb: "<RAM>"
  storage: "<type, capacity, IOPS and throughput limits>"
dataset:
  generator_version: "shop-seed-v1"
  scale_factor: 1
  seed: "deterministic-formula-v1"
  customers: 100000
  products: 10000
  orders: 1000000
  row_counts_checksum: "<stored validation result>"
workload:
  profile: mixed-oltp
  arrival_rate_per_second: 100
  transaction_mix:
    product_detail: 0.35
    order_history: 0.25
    product_search: 0.20
    checkout: 0.15
    revenue_report: 0.05
  model: open
  duration_seconds: 900
  warmup_seconds: 300
  client_version: "<load generator version>"
  driver_version: "<JDBC driver version>"
results:
  completed_transactions_per_second: "<measured>"
  p50_ms: "<measured>"
  p95_ms: "<measured>"
  p99_ms: "<measured>"
  error_rate: "<measured>"
  retry_rate: "<measured>"
  cpu_peak_percent: "<measured>"
  memory_peak_gb: "<measured>"
  temp_peak_gb: "<measured>"
  read_iops: "<measured>"
  write_iops: "<measured>"
  lock_wait_ms: "<measured>"
~~~

Values in angle brackets must be replaced with actual measurements. Do not record passwords, tokens, connection strings containing secrets, or personal data in the manifest. Store the manifest alongside logs, plans, and measurement results in the team's benchmark management system.

## 16. Comparing Baseline with Candidate

When testing a change such as adding an index, rewriting SQL, changing fetch size, increasing memory, or adjusting concurrency:

1. Use the same dataset snapshot.
2. Use the same transaction mix and parameters with equivalent distributions.
3. Use the same arrival rate/concurrency, think time, and duration.
4. Use the same warm-up and cache profile.
5. Change only one primary group of factors per experiment.
6. Repeat enough times to assess stability.
7. Compare throughput, latency percentiles, errors, and resources simultaneously.
8. Verify before/after business results.

Do not conclude a change is good solely because p50 decreased. If p99 increases sharply, errors increase, or completed throughput drops, the system may be degrading in critical load regions.

### 16.1. Comparison table

| Metric | Baseline | Candidate | Change |
| --- | ---: | ---: | ---: |
| Completed TPS | Record measured | Record measured | Candidate/Baseline |
| p50 latency | Record measured | Record measured | Percentage change |
| p95 latency | Record measured | Record measured | Percentage change |
| p99 latency | Record measured | Record measured | Percentage change |
| Error rate | Record measured | Record measured | Difference |
| CPU peak | Record measured | Record measured | Difference |
| Temp peak | Record measured | Record measured | Difference |
| Read/write I/O | Record measured | Record measured | Difference |
| Lock wait | Record measured | Record measured | Difference |

For latency, the percentage reduction can be calculated as:

\[
\text{Latency improvement} =
\frac{L_{\text{baseline}} - L_{\text{candidate}}}
{L_{\text{baseline}}} \times 100\%
\]

For throughput, the percentage increase:

\[
\text{Throughput improvement} =
\frac{X_{\text{candidate}} - X_{\text{baseline}}}
{X_{\text{baseline}}} \times 100\%
\]

Better metrics must be evaluated alongside load conditions and error rates. If the candidate completes fewer transactions due to timeouts, the average latency of successful transactions may appear artificially low.

## 17. Practical Example: Building the First Baseline

Suppose the test environment already has PostgreSQL and a load generator. The team wants to measure a mixed workload at 100 business transactions/second.

### Step 1: prepare the database

- Create an isolated test database.
- Run the DDL in section 5.1.
- Load `customers`, `products`, `inventory`, `orders`, and `order_items` in order.
- Calculate `total_amount` from `order_items`.
- Create baseline indexes.
- Run `ANALYZE` on the tables.
- Save the dataset snapshot and record the manifest.

### Step 2: validate the data

- Count rows.
- Check foreign keys and total amounts.
- Check distributions of status, category, and `customer_id`.
- Confirm the hot customer group appears as designed.
- Record table and index sizes.

### Step 3: configure the workload

- 35% product detail.
- 25% order history.
- 20% product search.
- 15% checkout.
- 5% revenue report.
- Use parameters following the defined hot/normal/cold distribution.
- Allocate checkout IDs in an unused range.
- Verify each checkout commits/rolls back properly.

### Step 4: run smoke and warm-up

Run a low load to confirm scripts are error-free. Then warm up with the target profile for a fixed duration. Do not include warm-up metrics in steady-state results.

### Step 5: measure steady-state

Generate 100 business transactions/second for 15 minutes. Collect per-transaction-type latencies, completed TPS, errors, CPU, memory, I/O, temp, lock wait, connection wait, and plans of critical queries.

### Step 6: repeat

Restore the same snapshot, re-verify row counts and statistics, and repeat at least two more times. Compare the median and variance across the three runs.

### Step 7: save the baseline

Save the manifest, dataset generator version, workload version, logs, query plans, dashboard exports, and environment notes. Clearly document differences or incidents in each run.

### Step 8: test a change

For example, add an index serving the order history query or rewrite an SQL statement with high p95. Create a new candidate, keep other conditions identical, rerun the protocol, and compare results.

## 18. Reasons Benchmarks Become Non-Reproducible

### Dataset changes between runs

Write transactions increase row counts, change inventory, statuses, and index sizes. Restore a snapshot or re-seed before each run.

### Non-deterministic generator

Using unseeded randomness, depending on current time, or generating keys in thread order can cause distributions to vary. Use deterministic formulas or controlled seeds.

### Inconsistent cache profile

One warm-cache run and one cold-cache run will have different physical I/O and latency. Document the warm-up method and do not mix the two test types.

### Different statistics

After bulk loads or data changes, the optimizer may use different statistics. Run and document the `ANALYZE`/statistics collection step using the same procedure.

### Issued load differs from configured load

The load generator may saturate, or a closed workload reduces throughput when response time increases. Record offered rate, completed rate, and load generator host resources.

### Out-of-band jobs running

Backups, vacuum, index rebuilds, ETL, or system tasks can alter I/O and CPU. Record and control background tasks.

### Using overly simple parameters

A single fixed `customer_id` or `category_id` does not represent key distribution. Use a set of hot, normal, and cold parameters with recorded weights.

### Measuring averages only

Averages can hide tail latency. Record p50, p95, p99, and error rates per transaction class.

## 19. Safety and Integrity of the Test Environment

Benchmarks generate high load and can write large amounts of data. Use an environment authorized for load testing with resource limits and a recovery plan.

- Do not run arbitrary load against production.
- Use synthetic or anonymized data.
- Do not write secrets or personal data into manifests and logs.
- Limit workers, connections, and load generation rate to avoid bringing down shared environments.
- Have a plan to abort the test if error rate, disk usage, or latency exceeds safety thresholds.
- Verify backups/snapshots can be restored before using them as a benchmark.
- Do not manually delete data, log, or temp files to reset state.
- Clean up benchmark data using SQL or appropriate administrative procedures.

## 20. Checklist Before Accepting a Baseline

| Item | Verification Condition |
| --- | --- |
| Scope | Test objectives and scope are clearly documented |
| Schema | DDL, indexes, constraints, and partitions are versioned |
| Dataset | Scale factor, generator, seed, and row counts are recorded |
| Distribution | Cardinality, skew, NULLs, and working set are described |
| Consistency | Foreign keys and business aggregates are valid |
| Statistics | Statistics are updated according to a fixed procedure |
| Workload | Transaction mix, read/write mix, and bind values are defined |
| Load model | Open/closed, concurrency, think time, and arrival rate are recorded |
| Environment | Engine, driver, CPU, RAM, storage, and config are recorded |
| Cache | Warm/cold profile and warm-up are defined |
| Measurement | Throughput, percentiles, errors, and resource metrics are saved |
| Repeatability | Snapshot/reset and protocol exist for reruns |
| Integrity | Business outcomes are verified after the test |

If an item is missing, clearly document the baseline's limitations instead of claiming the measurement is fully reproducible.

## 21. Key Principles to Remember

- A baseline is a set of measurements paired with conditions, not a single latency or throughput number.
- The dataset must represent scale, cardinality, skew, row width, relationships, and working set.
- Reproducible synthetic data should use deterministic IDs, formulas, and seeds.
- Verify row counts, distributions, and business consistency before applying load.
- Transaction mix and read/write mix need clear denominators; statement ratio does not replace byte/I/O ratio.
- Sample workloads must specify arrival rate, concurrency, think time, pacing, and query parameters.
- Distinguish warm-cache from cold-cache tests; apply the same procedure across runs.
- Record engine, driver, schema, indexes, statistics, hardware, and storage.
- Restore the same snapshot or re-seed state before comparing write workloads.
- Collect completed throughput, p50/p95/p99, errors, retries, CPU, memory, I/O, temp, and lock wait.
- Save execution plans and manifests to trace differences.
- Change only one primary group of factors at a time and verify business outcomes after optimization.

A reliable baseline is built from properly shaped data, representative load behavior, and a thoroughly documented measurement procedure. When the generator is deterministic, snapshots are stable, workload mix is clear, and measurements are collected under identical conditions, the team can distinguish real improvements from variance caused by cache, data, or environment. This forms the foundation for verifiably optimizing indexes, SQL, memory, I/O, and concurrency.
