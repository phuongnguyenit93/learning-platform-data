# Generating Representative Data for Size, Distribution, and Relationships

A performance test is only meaningful when the test dataset produces access paths close to the real system. A table with one million random rows does not necessarily represent a production table with one million rows: row widths may differ, a few customers may account for most transactions, columns may be correlated, many rows may reference a single hot key, and table relationships may create large fan-outs during JOINs.

Overly simplistic data often makes execution plans look better than they are in reality. For example, if every `customer_id` appears with equal frequency, the optimizer may estimate selectivity differently than for a workload with a group of very hot customers. If data has only a few distinct values, indexes may be chosen based on a distribution unlike production. If child tables are generated independently without preserving foreign keys, JOIN queries may return too few rows or fail to reflect actual cost.

In database performance optimization, test data must represent at least **size**, **value distribution**, and **entity relationships**. This lesson explains how to gather workload characteristics, generate safe and reproducible synthetic data, simulate skew and correlation, preserve cardinality and key relationships, verify generated data, and use it to test execution plans and performance across scales.

## 1. What Representative Test Data Needs to Simulate

A representative dataset is not merely one with the same row count as production. It needs to reflect the characteristics that alter how the DBMS stores data, collects statistics, chooses execution plans, and executes queries.

Key characteristic groups:

| Group | Question to Answer | Example |
|---|---|---|
| Size | How many rows and how many bytes? | 200 million orders, 1.5 KB/row |
| Cardinality | How many distinct values does a column have? | 50 million `customer_id`s, 8 statuses |
| Distribution | Are values uniform or skewed? | 1% of tenants generate 60% of requests |
| Correlation | Are two or more columns dependent? | Region tied to product category |
| Width | How long are string/JSON/BLOB values? | 80% small payloads, 20% large payloads |
| Relationships | At what ratios do tables link together? | One order has 1–40 `order_items` |
| Time | How are recent, old, and late-arriving events distributed? | 90% of queries target the last 14 days |
| Write pattern | Where do inserts, updates, and deletes concentrate? | 70% of updates target recent statuses and timestamps |
| Working set | Which portion of data is accessed frequently? | 5% of rows receive 75% of reads |
| Boundary values | Are there NULLs, extreme values, or outliers? | Amount equal to 0, huge amounts, boundary timestamps |

Not every workload needs to simulate all characteristics to the same degree. Prioritize factors that affect the queries and write operations under test.

## 2. Starting from the Workload and Test Questions

Before generating data, define measurement objectives:

- Tuning a specific query or testing the entire workload?
- Testing indexes, partitioning, join strategies, caching, or concurrency?
- Measuring query latency on a warm cache, cold cache, or both?
- Testing write throughput and replication lag?
- Evaluating growth capacity when data increases 2x, 5x, or 10x?
- Testing behavior for large tenants, rare data groups, or peak time windows?

Each goal requires an appropriate data profile. For instance, a point-lookup benchmark needs realistic key cardinality and hot-key ratios; a reporting benchmark needs time distributions, join fan-out, and aggregate group counts; a bulk-load benchmark needs realistic row widths, indexes, constraints, and log volume.

### 2.1. Safely Extracting Characteristics from Production

Metrics and aggregate statistics can describe production data without copying sensitive information:

- Row counts and table/index sizes.
- Number of distinct values (NDV) per column.
- Histograms, most common values (MCVs), and bucket frequencies.
- NULL ratios.
- String or payload length percentiles.
- Child rows per parent row.
- Access frequency by key, tenant, date, or partition.
- Insert/update/delete ratios.
- Query share by predicate type.
- Transaction size distribution and lock hold durations.

There is no need to export personally identifiable data to extract these characteristics. Histograms, buckets, ratios, and aggregated counts can be exported instead.

### 2.2. Choosing a Data Profile

A profile describes the distributions and relationships to reproduce. For example:

~~~text
Profile: OLTP orders
Customers: 20 million
Orders: 300 million
Order items: 1.2 billion
Active customers: 25% generate 85% of orders
Orders/customer: median 4, p95 40, p99 250
Order status: 70% completed, 15% pending, 10% cancelled, 5% refunded
Recent 14 days: 35% of orders
Hot tenants: 2% of tenants generate 45% of traffic
Items/order: median 3, p95 12
Payload size: p50 600 B, p95 4 KB, p99 40 KB
~~~

The numbers above only illustrate profile structure. Real profiles must come from the target workload.

## 3. Data Size: Row Count Is Not Enough

Two tables with 100 million rows each can occupy vastly different storage footprints. Consider:

- Average byte count and row width distribution.
- Overhead from row headers, null bitmaps, alignment, and page structures.
- Number of indexes and index key sizes.
- Compression or TOAST/LOB/off-row storage.
- Fill factor, page density, and fragmentation.
- Partition count and per-partition size.
- Log, temp, and intermediate query data volume.

### 3.1. Scale Factor

Scale factor is the multiplier relative to a baseline profile. If the baseline profile has 10 million orders and the scale factor is 5, the target dataset has roughly 50 million orders. However, multiplying row counts alone is insufficient if distributions and relationships are not preserved.

Create multiple tiers:

| Tier | Purpose |
|---|---|
| 0.1x | Verify generator logic and quickly prototype queries |
| 1x | Represent current production scale |
| 2x–3x | Test growth trends |
| 5x–10x | Find capacity, index, memory, and I/O limits |

Not every system needs every tier. Choose based on capacity planning goals and test environment budget.

### 3.2. Working Set and Cache

A dataset smaller than RAM may fit almost entirely in the buffer cache. In that case, queries mostly measure CPU and memory access. Production with a working set larger than cache can incur substantial physical I/O.

Determine:

- Total table and index size.
- Size of the frequently accessed working set.
- Cache hit ratio in the target environment.
- Whether hot data is concentrated in a small subset.
- Whether warm-cache, cold-cache, or both benchmarks will run.

If the goal is to test I/O, build a dataset and working set large enough to exceed cache realistically. Do not repeatedly clear caches or restart the database without control, as doing so can create unrealistic measurement conditions.

### 3.3. Row Width and Off-Row Data

Row width affects rows per page, pages read, cache footprint, and write costs. If production contains large JSON, long VARCHARs, or BLOBs, test data with only short strings will drastically understate I/O.

Simulate a length distribution rather than giving every value the same length. For example:

- 60% small payloads under 500 bytes.
- 30% payloads from 500 bytes to 4 KB.
- 9% payloads from 4 KB to 32 KB.
- 1% very large payloads over 32 KB.

This is only an illustrative profile. For LOB/JSON, check whether the DBMS stores data inline or off-row, whether compression applies, and whether queries actually read the payload.

## 4. Cardinality and NDV

Column cardinality is the number of distinct values in the data. NDV (number of distinct values) is commonly used by the optimizer to estimate selectivity and returned row counts.

Example:

| Column | Total Rows | NDV | Meaning |
|---|---:|---:|---|
| order_id | 300 million | 300 million | Nearly unique |
| customer_id | 300 million | 20 million | One customer has many orders |
| status | 300 million | 4 | Low cardinality |
| region_id | 300 million | 30 | Low/medium cardinality |
| coupon_code | 300 million | 2 million | Many rare values |

An index on a low-cardinality column is not always useless; effectiveness depends on distribution, clustering, predicates, and rows needing to be read. Still, test data must keep NDV close to the real profile so the optimizer makes comparable decisions.

### 4.1. Do Not Create Artificial Cardinality

If production has 20 million customers but tests have only 100 customers, orders per customer will be much higher. Queries filtering by `customer_id`, orders-customers joins, and index selectivity will behave differently.

Conversely, generating a new `customer_id` for every order turns a one-to-many relationship into nearly one-to-one, making join fan-out smaller than reality.

### 4.2. Group-Level Cardinality

Overall NDV does not capture the full distribution. A `status` column with 4 values might be distributed 90/5/3/2 or 25/25/25/25. Two datasets with identical NDV will still produce different plans.

Store both the count of distinct values and per-group shares or histograms.

## 5. Uniform, Skewed, and Heavy-Hitter Distributions

Production data is rarely uniformly distributed. Certain keys or categories can appear far more frequently than others.

### 5.1. Uniform Distribution

Uniform means each value has roughly equal probability of appearing. This is simple and useful for certain tests, but usually insufficient to represent workloads with large tenants, VIP customers, or best-selling products.

### 5.2. Skewed Distribution

Skew is an uneven distribution: a few values account for a large share, while most values appear rarely.

Examples:

- 1% of customers generate 40% of orders.
- 5% of tenants generate 70% of requests.
- Top 10 products account for 55% of views.
- One status accounts for 85% of rows.

Skew affects:

- Predicate selectivity.
- Key distribution in B-trees.
- Hot pages and lock contention.
- Hash join/aggregate partition balance.
- Cache locality.
- Parallelism and data skew across workers.

### 5.3. Heavy Hitters

Heavy hitters are a small set of values occurring at very high frequency. During benchmarking, generate this group accurately to test:

- Queries targeting a hot key.
- Queries targeting a rare key.
- Queries without key filters.
- Concurrent updates/inserts hitting the same key or data region.

A benchmark using only uniformly random keys can miss hot-key contention.

### 5.4. Common Distributions

| Distribution | Characteristics | Modeling Use Cases |
|---|---|---|
| Uniform | Values roughly equally likely | Random IDs or balanced categories |
| Normal/Gaussian | Clustered around mean, thin tails | Natural bell-shaped measurements |
| Log-normal | Positive values, long right tail | Amounts, durations, payload sizes |
| Zipf | Few very common values, frequency decays with rank | Access keys, products, tenants |
| Pareto | Small fraction contributes most of total volume | Revenue or load distributions |
| Categorical weighted | Discrete groups with predefined probabilities | Status, region, channel |

Do not pick a distribution just because its name sounds familiar. Compare histograms, percentiles, and heavy-hitter shares of generated data against target metrics.

## 6. Correlation Between Columns

The optimizer can misestimate when columns are correlated while statistics examine each column independently.

Examples:

- `region_id` correlates with `currency_code`.
- `tenant_id` correlates with `plan_type`.
- `order_status` correlates with `cancelled_at`.
- `product_category` correlates with price range.
- `created_at` correlates with completion status.

If the generator picks each column independently, it may produce rare or nonsensical combinations—such as customers in one region having an invalid currency, or an order status of CANCELLED always having a populated `completed_at`.

### 6.1. Positive and Negative Correlation

- **Positive correlation:** as one column's value increases, the other tends to increase.
- **Negative correlation:** as one column's value increases, the other tends to decrease.
- **Group dependency:** the distribution of column B changes depending on column A's value.

Not all correlations are linear. Many business relationships are group-dependent or time-dependent.

### 6.2. Conditional Distribution

Instead of generating `region` and `currency` independently, generate `currency` conditioned on `region`:

~~~text
if region = NORTH_AMERICA:
    currency ~ {USD: 80%, CAD: 20%}
if region = EUROPE:
    currency ~ {EUR: 75%, GBP: 15%, CHF: 10%}
if region = ASIA:
    currency ~ {VND: 35%, JPY: 25%, SGD: 20%, OTHER: 20%}
~~~

These percentages are illustrative only. This preserves inter-dimension relationships much better than two independent random draws.

### 6.3. Correlation and Composite Predicates

Consider the query:

~~~sql
SELECT *
FROM orders
WHERE region_id = 3
  AND status = 'PENDING';
~~~

If `region` and `status` are correlated, the combined selectivity of the two predicates does not equal the product of their individual selectivities in all cases. Test datasets must preserve correlations to evaluate cardinality estimates and index/scan selection accurately.

A test profile should include:

- Shares of individual values.
- Shares of key combinations.
- Common and rare combinations.
- Exclusion of invalid or forbidden combinations if business rules prohibit them.

## 7. Temporal Distribution and Hot/Cold Windows

Many systems contain time-series data and workloads that shift over time.

Characteristics to simulate:

- Ratio of recent data to historical data.
- Access frequency by day/hour.
- Bursts during peak hours or days of the week.
- Monthly, quarterly, or campaign seasonality.
- Late-arriving events.
- Updates and corrections to historical data.
- Retention and archiving.

For example, a system has 500 million events, yet 70% of queries only read the last 14 days. If the test generator issues queries uniformly across all history, the working set differs from production. If it only generates data for the last 14 days, it fails to test partition pruning and historical queries.

Generate enough history to test partitions and indexes while modeling access probabilities concentrated on the recent window.

### 7.1. Timestamps and Timezones

Be consistent about:

- Timestamp types with or without timezone.
- Storage timezone.
- Business-day boundary timezone.
- DST handling if the business region observes daylight saving time.
- Day/month boundaries and half-open range queries.

If test data generates UTC timestamps while production queries use local dates without proper conversion, row counts per partition/day may differ.

### 7.2. Late-Arriving Data

An event may have an old `event_time` but a recent `ingest_time`. Representative data generation must keep these two timestamps distinct. Always setting them equal causes tests to miss corrections and historical refreshes.

## 8. NULL Ratios, Boundary Values, and Outliers

NULLs affect predicates, indexes, joins, and statistics. Simulate NULL ratios per column rather than making every column arbitrarily NOT NULL or nullable.

Boundary values to consider:

- Empty strings, whitespace-only strings, and very long strings.
- Zero, negative numbers, maximum valid numbers, and near-overflow values.
- Amounts with high decimal precision and extreme values.
- Timestamps right at day/month/year boundaries.
- Unicode, accented characters, emojis, and collation-sensitive text.
- JSON with missing fields, NULL fields, empty arrays, or deeply nested structures.
- Very small and very large BLOBs/CLOBs.

Rare outliers may not affect average throughput, yet they can trigger poor p99 latency, memory spills, or data-type errors. Outlier rates should resemble the source, paired with dedicated boundary tests.

## 9. Data Width and Shape

If production has skewed string lengths, tests should retain that distribution. For example, a `description` column with p50 40 chars, p95 500 chars, and p99 4,000 chars. Generating every description as 20 characters skews row sizes and page density.

For JSON:

- Number of fields and nesting depth.
- Present/missing field ratios.
- Data types per field.
- String lengths and array element counts.
- Query filter ratio on JSON paths.

For binary/LOB:

- Payload sizes.
- NULL ratios.
- Ratio of payload reads versus metadata-only reads.
- Whether the DBMS stores inline or off-row.
- Compression and encoding.

Real meaningful payload content is unnecessary if the benchmark only cares about size. Safe synthetic content can be used as long as length and structure match the profile.

## 10. Table Relationships and JOIN Cardinality

Relational data must preserve link shapes. A child table generated independently without valid parent references can cause joins to return few or zero rows, invalidating the benchmark.

Common relationships:

- One-to-one: each parent row has at most one child row.
- One-to-many: one parent row has multiple child rows.
- Many-to-many: two entities linked via a junction table.
- Optional relationship: a subset of rows has no child rows.
- Hierarchical relationship: parent-child trees or graphs.

### 10.1. Child Row Distribution per Parent Row

Averages alone are not enough. Suppose an average order has 4 items, distributed as:

- 50% of orders have 1–2 items.
- 35% have 3–6 items.
- 13% have 7–20 items.
- 2% have 21–100 items.

If a generator creates exactly 4 items per order, it fails to simulate large orders and p99 fan-out.

### 10.2. JOIN Fan-Out

A JOIN can multiply row counts. For example, a customer has 10 orders and each order has 4 items; joining `customer -> orders -> order_items` produces around 40 rows for that customer.

If tests only create one order and one item per customer, JOIN, sort, aggregate, and memory costs will be much lower.

Simulate:

- Ratio of parents with no children.
- Average, median, p95, and p99 child counts.
- Parents with extremely high child counts.
- Relationship distributions by tenant/region/time.
- Orphan rates if the real system allows them or if testing data-quality error handling.

For valid production data, orphans should normally be 0. A separate defective dataset can be built to test invalid-data detection, but do not mix it into standard benchmarks unless production shares that characteristic.

### 10.3. Many-to-Many

Junction tables should preserve:

- Average links per entity.
- Degree distribution on each side.
- Duplicate link ratio if allowed by the schema.
- High-degree entities (hubs).
- Uniqueness of key pairs if business rules require it.

Relational graphs with large hubs can create hotspots during JOINs or junction table updates.

## 11. Primary Keys, Foreign Keys, and Data Generation Order

For relationally valid data, the generator must generate in dependency order:

1. Generate parent entities.
2. Persist the parent key set or use a deterministic key generation rule.
3. Generate child entities referencing valid parent keys.
4. Generate junction tables once both sides exist.
5. Verify foreign keys and uniqueness.

Example:

~~~text
customers
   |
   +---- orders
              |
              +---- order_items
              |
              +---- payments
~~~

If keys are generated randomly, maintain a mapping so children reference valid parents. If using deterministic ID ranges, foreign keys can be derived from parent IDs while ensuring IDs fall within the generated range.

Do not disable foreign key checks for speed and then forget to verify them. If staging or bulk loading is needed for throughput, include a validation step and re-enable constraints per DBMS best practices.

## 12. Reproducible Synthetic Data Generation

Benchmarks must be repeatable. If every data generation run yields a completely different distribution, comparing pre- and post-change execution plans and latencies becomes difficult.

### 12.1. Fixed Seeds

A fixed seed for the random number generator reproduces the same dataset or selection sequence. Store the seed alongside generator configuration.

However, saving only the seed is insufficient if:

- Random library versions change.
- Parallel worker ordering changes.
- Generator logic changes.
- Input data ordering differs.

Record generator version, schema version, profile version, seed, scale factor, and environment parameters.

### 12.2. Deterministic Generation by ID

Another approach derives values from primary keys via hash functions or deterministic transforms. The same ID always produces the same region/status/date, allowing batch re-runs without storing all random draws.

When hashing, verify the function's distribution and stability in the target environment. Never rely on an unverified hash as a uniqueness guarantee.

### 12.3. Idempotent Generators

An idempotent generator can be re-run without creating duplicate records or corrupting data:

- Use deterministic keys.
- Split batches by ID ranges.
- Maintain manifests/checkpoints.
- Use staging and upserts with clear rules.
- Verify whether a batch already exists before writing again.

This enables error recovery and reproducible datasets.

## 13. Example Relational Data Generation in PostgreSQL

The following example illustrates creating `customers` and `orders` with deterministic IDs, uneven region distributions, and valid foreign key relationships. Counts and ratios are for test data only.

~~~sql
CREATE TABLE test_customers (
    customer_id BIGINT PRIMARY KEY,
    region_code TEXT NOT NULL,
    customer_tier TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

INSERT INTO test_customers (
    customer_id, region_code, customer_tier, created_at
)
SELECT
    g AS customer_id,
    CASE
        WHEN mod(abs(hashint8(g)::bigint), 100) < 55 THEN 'NORTH'
        WHEN mod(abs(hashint8(g)::bigint), 100) < 85 THEN 'SOUTH'
        ELSE 'CENTRAL'
    END AS region_code,
    CASE
        WHEN mod(abs(hashint8(g + 17)::bigint), 100) < 5 THEN 'GOLD'
        WHEN mod(abs(hashint8(g + 17)::bigint), 100) < 25 THEN 'SILVER'
        ELSE 'STANDARD'
    END AS customer_tier,
    TIMESTAMPTZ '2024-01-01 00:00:00+00'
        + (mod(abs(hashint8(g + 31)::bigint), 730)) * INTERVAL '1 day'
FROM generate_series(1, 1000000) AS g;

CREATE TABLE test_orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES test_customers(customer_id),
    status TEXT NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

INSERT INTO test_orders (
    order_id, customer_id, status, total_amount, created_at
)
SELECT
    g AS order_id,
    CASE
        WHEN mod(abs(hashint8(g)::bigint), 100) < 20
            THEN 1 + mod(g, 20)
        ELSE 1 + mod(abs(hashint8(g + 101)::bigint), 1000000)
    END AS customer_id,
    CASE
        WHEN mod(abs(hashint8(g + 211)::bigint), 100) < 70 THEN 'COMPLETED'
        WHEN mod(abs(hashint8(g + 211)::bigint), 100) < 85 THEN 'PENDING'
        WHEN mod(abs(hashint8(g + 211)::bigint), 100) < 95 THEN 'CANCELLED'
        ELSE 'REFUNDED'
    END AS status,
    (10 + mod(abs(hashint8(g + 307)::bigint), 500000) / 100.0)::numeric(14, 2),
    TIMESTAMPTZ '2025-01-01 00:00:00+00'
        + mod(abs(hashint8(g + 401)::bigint), 365) * INTERVAL '1 day'
FROM generate_series(1, 10000000) AS g;

ANALYZE test_customers;
ANALYZE test_orders;
~~~

This example uses hashes to generate deterministic values by ID. A subset of orders is assigned to the first 20 customers to form a hot-key group; the rest is spread across the larger customer pool. This generation method simulates only a simple form of skew and does not replace a real profile. Verify actual ratios after loading.

Portability note: the hash function and data types in the example are PostgreSQL-specific. When switching DBMSs or versions, use equivalent functions and verify value ranges. For large datasets, load in batches and monitor WAL, index build times, I/O, and replication.

## 14. Example Creating One-to-Many Relationships with Skewed Fan-Out

Suppose we need to generate `order_items` with varying item counts per order. The generator can use a bucketed distribution:

~~~text
for each order:
    bucket = deterministic_hash(order_id) mod 1000

    if bucket < 500:
        item_count = 1 + small_range()
    else if bucket < 850:
        item_count = 3 + medium_range()
    else if bucket < 980:
        item_count = 8 + larger_range()
    else:
        item_count = 25 + long_tail_range()

    create item_count rows referencing this order_id
~~~

The top 2% creates orders with many items, simulating a long tail. In implementation, `small_range`/`medium_range`/`long_tail_range` must be defined according to target percentiles and a fixed seed.

After generation, verify the distribution:

~~~sql
SELECT item_count, COUNT(*) AS orders
FROM (
    SELECT order_id, COUNT(*) AS item_count
    FROM test_order_items
    GROUP BY order_id
) AS per_order
GROUP BY item_count
ORDER BY item_count;
~~~

Use `percentile_cont` to check median/p95/p99 if supported by the DBMS:

~~~sql
SELECT
    percentile_cont(0.50) WITHIN GROUP (ORDER BY item_count) AS p50,
    percentile_cont(0.95) WITHIN GROUP (ORDER BY item_count) AS p95,
    percentile_cont(0.99) WITHIN GROUP (ORDER BY item_count) AS p99
FROM (
    SELECT order_id, COUNT(*) AS item_count
    FROM test_order_items
    GROUP BY order_id
) AS per_order;
~~~

## 15. Generating Data with Java or Specialized Tools

For complex schemas, the generator should usually be a configurable program rather than one massive SQL statement. You can use Java with data generation libraries, custom generators, or dedicated benchmarking tools.

A structured generator:

~~~java
record DataProfile(
        long customerCount,
        long orderCount,
        long seed,
        double hotCustomerRatio,
        double hotOrderShare) {}

interface DeterministicGenerator<T> {
    T generate(long id, long seed);
}

public final class OrderGenerator {
    private final DataProfile profile;

    public OrderGenerator(DataProfile profile) {
        this.profile = profile;
    }

    public GeneratedOrder generate(long orderId) {
        long bucket = stableHash(orderId, profile.seed()) % 10_000;

        long customerId;
        if (bucket < profile.hotOrderShare() * 10_000) {
            customerId = 1 + stableHash(orderId, profile.seed() + 1) % 100;
        } else {
            customerId = 1 + stableHash(orderId, profile.seed() + 2)
                    % profile.customerCount();
        }

        return new GeneratedOrder(
                orderId,
                customerId,
                generateStatus(orderId, profile.seed()),
                generateAmount(orderId, profile.seed()),
                generateTimestamp(orderId, profile.seed()));
    }

    // stableHash and generate* methods must be implemented
    // with deterministic distributions, value ranges, and tests.
}
~~~

This is a design skeleton, not a complete program. `stableHash` must return non-negative values or be safely normalized; modulo arithmetic must avoid overflow and guarantee `customerId` falls within the generated range.

### 15.1. Batch Inserts

You do not have to insert row by row. Options include:

- JDBC batching.
- Multi-row INSERTs.
- DBMS COPY/bulk load.
- Staging files loaded with native tools.

Choose batch size based on row width, indexes, transaction log, and replication. Too many workers can trigger lock contention or saturate I/O; measure instead of increasing concurrency unboundedly.

### 15.2. Separating the Generator from the Workload Driver

The generator creates the initial dataset; the workload driver issues queries/transactions according to the target distribution. Both components should share the profile but must not be conflated:

- The dataset generator determines what data exists.
- The workload driver determines which data is accessed, how often, and in what order.

A dataset with the right distribution still fails to simulate hot-key traffic if the workload accesses keys uniformly. Conversely, a Zipf workload against a 100-key dataset does not represent a system with millions of keys.

## 16. Synthetic Data and Protecting Sensitive Data

Never copy PII, payment details, tokens, passwords, secrets, or real customer data directly into test environments without approved justification and governance.

Safe ways to generate data:

- Generate synthetic names, emails, addresses, and phone numbers.
- Use identifiers that cannot accidentally reach real customers.
- Preserve distributions and relationships while replacing content with synthetic values.
- Tokenize or pseudonymize data via controlled processes when linkage must be preserved.
- Export aggregated histograms and percentiles instead of raw rows.
- Scrub secrets, credentials, access tokens, and authentication data.

Masking does not automatically mean data is anonymous. A dataset may still identify individuals through rare combinations of attributes. If production-derived data must be used, evaluate access permissions, intended use, and re-identification risk per organizational policy.

For benchmarks, statistical shapes and business relationships are usually all that is needed—not real identifying content.

## 17. Keeping Test Data Compliant with Schema and Constraints

The generator must understand:

- Primary keys and unique constraints.
- Foreign keys and table dependency order.
- NOT NULL and default values.
- Check constraints.
- Enums/domains and valid value sets.
- Precision/scale of DECIMAL columns.
- Collations and encodings.
- Generated or computed columns.
- Triggers and cascade behavior.

If the generator produces out-of-range values, inserts may fail or tests must disable constraints. If constraints are disabled, run integrity checks before benchmarking.

### 17.1. Referential Integrity

Verify there are no orphan child rows:

~~~sql
SELECT COUNT(*) AS orphan_orders
FROM test_orders o
LEFT JOIN test_customers c
    ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
~~~

The result must be 0 if the relationship is mandatory and constraints are enforced.

### 17.2. Uniqueness

~~~sql
SELECT order_id, COUNT(*)
FROM test_orders
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

The query must return zero groups if `order_id` must be unique.

### 17.3. Relationships and Fan-Out

~~~sql
SELECT
    COUNT(*) AS order_count,
    AVG(item_count) AS avg_items,
    MAX(item_count) AS max_items
FROM (
    SELECT order_id, COUNT(*) AS item_count
    FROM test_order_items
    GROUP BY order_id
) x;
~~~

Compare median, p95, p99, and the ratio of orders without items against the target profile.

## 18. Optimizer Statistics After Data Generation

Loaded data without updated statistics can cause the optimizer to pick execution plans based on stale or default assumptions.

After loading or major changes:

- Update statistics using the DBMS mechanism.
- Verify row counts, NDV, histograms, and MCVs.
- Check column correlations if the DBMS supports extended statistics.
- Compare estimated rows versus actual rows.
- Inspect plans for both popular keys and rare keys.

PostgreSQL example:

~~~sql
ANALYZE test_customers;
ANALYZE test_orders;
~~~

In SQL Server, update statistics using an appropriate strategy; in MySQL, verify histograms and persistent statistics; in Oracle, use `DBMS_STATS` per policy. Never blindly run statistics commands in production without assessing impact and the DBMS's automatic statistics mechanisms.

### 18.1. Comparing Estimated Rows and Actual Rows

If the optimizer estimates 100 rows when 2 million are actually returned, large cardinality errors can lead to:

- Choosing nested loops instead of hash joins.
- Performing excessive index lookups.
- Allocating insufficient or excessive memory grants.
- Picking a poor JOIN order.
- Selecting an inappropriate scan/seek.

A representative dataset must exercise both common and rare selectivity cases to validate estimate quality.

## 19. Verifying Distributions After Generation

Do not assume the generator is correct just because the code looks reasonable. Measure the data written into the database.

Checks to run:

| Characteristic | Verification Method |
|---|---|
| Row count | `COUNT(*)` per table and partition |
| NDV | `COUNT(DISTINCT column)` or DBMS statistics |
| Group shares | `GROUP BY category/status/region` |
| Skew | Top-N frequencies, histograms, and heavy-hitter shares |
| Width | `OCTET_LENGTH`, length percentiles, or storage metrics |
| NULL rate | `COUNT(*) FILTER` or `SUM(CASE...)` |
| Relationships | Child/parent counts, orphan count, duplicate keys |
| Time | Daily/hourly histograms and late-arrival rates |
| Correlation | Cross-tabs, conditional distributions, or correlation metrics |
| Working set | Key access frequencies recorded by the workload driver |

### 19.1. Measuring Heavy Hitters

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM test_orders
GROUP BY customer_id
ORDER BY order_count DESC
LIMIT 20;
~~~

Check the share of total orders generated by the top 1%, top 10, or top tenants. Leading keys should have frequencies close to the target profile.

### 19.2. Measuring NULL Rates

~~~sql
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN coupon_code IS NULL THEN 1 ELSE 0 END) AS null_rows
FROM test_orders;
~~~

The NULL rate equals `null_rows / total_rows`. Group by region or status if NULL rates depend on those attributes.

### 19.3. Measuring Group Correlations

~~~sql
SELECT region_code, currency_code, COUNT(*) AS rows
FROM test_customers
GROUP BY region_code, currency_code
ORDER BY region_code, rows DESC;
~~~

Cross-tabs help detect if the generator produces combinations inconsistent with the profile.

## 20. Data for Different Types of Tests

### 20.1. Index and Point Lookup Tests

Require:

- Key cardinality close to production.
- Hit/miss ratio.
- Heavy hitters and rare keys.
- Hot/cold working set.
- Row and index key widths.
- Prefix or range queries if applicable.

### 20.2. JOIN Tests

Require:

- Cardinality of each table.
- 1:1, 1:N, and N:M relationship ratios.
- Average fan-out and long tail.
- Orphan/optional relationships per data rules.
- Correlation between join keys and filters.
- Skewed data distribution across tenants or partitions.

### 20.3. Aggregate and Reporting Tests

Require:

- Number of groups after `GROUP BY`.
- Group size distribution.
- Dimension cardinalities.
- Data shares across time windows.
- Heavy hitters and empty groups.
- Measure widths and distinct counts.

### 20.4. Write and Concurrency Tests

Require:

- Sequential versus random insert keys.
- Updates to hot rows/hot keys.
- Update/delete ratios.
- Transaction sizes.
- Contention rates by key/partition.
- Worker counts and log generation rates.
- Data updated concurrently by multiple sessions.

### 20.5. Partitioning and Retention Tests

Require:

- Multiple partitions at realistic sizes.
- Data distribution across boundaries.
- Single-partition queries and cross-partition queries.
- Late-arriving data and historical corrections.
- New partitions, empty partitions, and nearly full partitions.
- Detach/drop/archive operations if within test scope.

## 21. Benchmark Dataset Creation Process

1. **Define the target workload.** List queries, transactions, frequencies, latencies, and SLOs.
2. **Safely collect the profile.** Use aggregated row counts, histograms, NDVs, percentiles, join cardinalities, and access frequencies.
3. **Choose scale factors.** Build a small scale for generator development and near/above-production scales for benchmarking.
4. **Define schema dependencies.** Establish generation order for parent, child, and junction tables.
5. **Define distributions.** Select uniform, skewed, weighted categorical, long-tail, temporal, and conditional distributions.
6. **Define relationships.** Preserve PK/FKs, fan-out, optional relationships, and business constraints.
7. **Fix seeds and versions.** Save configuration, generator version, schema version, and seed.
8. **Generate in batches.** Bound transaction size, workers, and ingestion rate.
9. **Verify the data.** Measure row counts, NDVs, histograms, NULL rates, row widths, skew, and orphans.
10. **Update statistics.** Run the DBMS-appropriate analyze/statistics mechanism.
11. **Run the workload driver.** Access keys using the matching distribution; test both hot and rare keys.
12. **Save the manifest.** Record profile, scale, seed, timestamp, schema version, row counts, and checksums.
13. **Reproduce and compare.** Use the same manifest for before/after benchmarks.

## 22. Manifest for Reproducibility

A manifest can store:

~~~yaml
dataset:
  name: orders-oltp-profile
  profile_version: 3
  generator_version: 2.4.0
  seed: 481516
  scale_factor: 2
  schema_version: 17
  created_at: 2026-11-19T10:00:00Z
tables:
  customers:
    rows: 2000000
  orders:
    rows: 20000000
  order_items:
    rows: 80000000
distributions:
  hot_customer_share: 0.20
  hot_order_share: 0.18
  recent_14_day_share: 0.35
validation:
  foreign_key_violations: 0
  duplicate_primary_keys: 0
~~~

This is an illustrative example; values must come from the actual generation run. The manifest tells you exactly which dataset produced a benchmark result.

## 23. Common Mistakes

- **Matching only row counts.** Width, indexes, cardinality, and relationships may diverge widely.
- **Generating completely uniform data.** Misses hot keys, heavy hitters, and long tails.
- **Generating columns independently.** Loses business correlations and alters optimizer estimates.
- **Creating child tables without valid relationships.** JOIN fan-out and result row counts become wrong.
- **Using averages instead of distributions.** p95/p99 and outlier groups disappear.
- **Generating only recent data.** Fails to test history, late arrivals, retention, and partition boundaries.
- **Saving a seed without the generator version.** Code changes can produce a different dataset even with the same seed.
- **Checking only generator code, not loaded data.** Constraints, casting, or batch bugs can distort distributions.
- **Forgetting to update statistics.** The optimizer uses stale or inaccurate estimates for the new dataset.
- **Benchmarking only a single query.** Fails to reflect mixed workloads and concurrency.
- **Copying real data without controls.** Risks introducing PII or secrets into test environments.
- **Disabling constraints for fast loads and skipping checks.** Orphan or duplicate data can invalidate benchmarks.
- **Drawing I/O conclusions from a dataset smaller than cache.** Fails to simulate a large working set.
- **Omitting a manifest.** Prevents reproducing or fairly comparing benchmark runs.

## 24. Representative Data Checklist

- [ ] Benchmark goals and workload are clearly defined.
- [ ] Row counts and total table/index sizes match target scale.
- [ ] Row widths and payload distributions are simulated.
- [ ] NDV and cardinality of key columns align with the profile.
- [ ] Skew, heavy hitters, and long tails are modeled.
- [ ] Column correlations and common/rare combinations are preserved.
- [ ] NULL ratios, boundary values, and outliers are specified.
- [ ] Temporal distribution, hot/cold windows, and late arrivals are simulated.
- [ ] PK/FK, one-to-many, many-to-many, and fan-out relationships are preserved.
- [ ] Dataset working set matches cache/I/O testing goals.
- [ ] Generator has reproducible seed, version, and configuration.
- [ ] Synthetic data contains no unauthorized real PII/secrets.
- [ ] Row counts, NDVs, histograms, NULL rates, widths, and skew verified after load.
- [ ] Foreign keys, uniqueness, and child/parent counts verified.
- [ ] Statistics updated before reading execution plans.
- [ ] Workload driver accesses keys according to the matching distribution.
- [ ] Manifest saved to reproduce dataset and benchmark.

Representative test data must recreate the shape the DBMS sees: scale, width, cardinality, skew, correlation, time, and inter-table relationships. Matching production row counts is not enough if every key is uniformly distributed, every row has the same width, or JOIN relationships are oversimplified. Start from a safely aggregated workload profile, generate data with clear seeds and dependencies, re-measure distributions after loading, update statistics, and then run the workload with matching access patterns. Only when data is reproducible and reflects critical characteristics do benchmark results become reliable for comparing execution plans, indexes, concurrency, and system capacity.
