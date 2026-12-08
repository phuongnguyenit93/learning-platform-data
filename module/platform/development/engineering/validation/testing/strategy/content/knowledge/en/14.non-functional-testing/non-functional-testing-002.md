# Choosing Load Models and Data Matched to Usage Needs

A performance test is only meaningful when the generated load closely matches how the system is used and the data reflects characteristics that affect processing. Running thousands of identical requests against a small dataset can produce attractive throughput numbers, but it fails to show how the system behaves when many users perform different journeys, data grows, peak hours hit, or some records are accessed much more frequently than others.

Therefore, before choosing a tool or increasing virtual user counts, the team needs to build a **workload model** and a **test data model** grounded in usage needs. The workload model describes who uses the system, what they do, at what frequency, and under what conditions. The data model describes the scale, structure, distribution, relationships, and lifecycle of the data that those actions read or write.

Both models must be designed together. A high-load search query flow produces very different results with a few hundred records compared to tens of millions of records, or when every request accesses the same key versus a wide access distribution.

## 1. What Are Workload and Data Models?

### 1.1. Workload Model

A workload model describes how users, systems, or background jobs generate work for the system over a period of time. It typically specifies:

- User groups or load-generating actors.
- Journeys and types of operations performed.
- Distribution ratios across operations.
- Request arrival rate, concurrent sessions, and think time between actions.
- Session duration and activity pacing over time.
- Normal, peak, spike, and sustained load levels.
- Request/response sizes, read/write data, and invoked dependencies.
- Network conditions, geographic regions, devices, or configurations with impact.

A workload model is not just a single number like "1,000 concurrent users." Two systems with the same concurrent user count behave very differently if one group only views static pages while the other continuously searches, creates transactions, and downloads reports.

### 1.2. Test Data Model

A test data model defines the data needed to accurately simulate the conditions the workload will encounter. Typical elements include:

- Record counts and data growth rates.
- Value distribution, variety, and skew across groups.
- Relationships across tables, objects, and accounts.
- Record, payload, and attachment sizes.
- New, old, active, archived, and expired data.
- Frequently accessed keys, hot data, and cold data.
- Number of users, tenants, products, orders, or resources.
- Integrity constraints, duplicate, missing, or boundary-state data.

The goal is not to generate huge amounts of random data. Data must be representative enough to exercise code paths, indexes, caches, partitions, constraints, and storage behavior similar to expected usage conditions.

## 2. Starting from Usage Needs and Quality Goals

A workload model should start from business questions: whom the system serves, which tasks matter, when demand rises, and what service level users need. Do not start with an arbitrary load number just because a tool can generate it.

### 2.1. Gathering Usage Information

Information sources can include:

- Daily, hourly, or seasonal active user counts.
- Concurrent session counts and session duration.
- Transaction or job volumes by type.
- Read/write ratios and ratios across journeys.
- Request distribution by endpoint, service, and customer segment.
- Peak periods, promotional events, period-end closings, or bulk imports.
- Data size and growth over time.
- Logs, metrics, traces, and usage reports from the current system.
- Growth forecasts, new campaigns, or product changes.

If the product lacks operational data, collaborate with product owners, business stakeholders, architects, and operations to form grounded assumptions. Document assumptions, sources, timestamps, and approvers. Once real data becomes available, update the model rather than keeping initial assumptions.

### 2.2. Defining Quality Goals

Performance and capacity goals must tie to user experience or operational needs. Examples:

- 95% of search requests complete within the committed latency threshold at normal load.
- The order creation flow keeps error rates below the threshold during peak periods.
- The system processes forecasted transaction volume over a time interval without continuous backlog growth.
- After a sudden traffic spike, queues and latency return to normal within the target recovery time.
- Data growing to projected scale does not push queries or background jobs past operational thresholds.

Goals should specify:

1. Which journey or feature is measured.
2. Load level and operation distribution.
3. Data scale and state.
4. Environment, configuration, and measurement duration.
5. Metrics, percentiles, and acceptance thresholds.
6. Failure conditions and decision makers for residual risks.

### 2.3. Distinguishing Current Demand from Target Capacity

Current demand describes how the system is currently used. Target capacity may be higher to prepare for growth, seasonality, or campaigns. These two figures must be recorded separately.

For example, if current peak-hour traffic is 400 requests/second, the capacity target might need to support 600 requests/second for growth headroom. Target numbers must rest on forecasts and business decisions, not an arbitrary multiplier.

## 3. Key Quantities in a Workload Model

### 3.1. Arrival Rate

Arrival rate is the number of new requests or work items arriving at the system per unit of time, usually expressed as requests/second, transactions/minute, or jobs/hour.

This quantity describes the pace of work the system must accept. For event-driven systems or background jobs, measure both the event arrival rate and processing rate.

### 3.2. Concurrent Users or Sessions (Concurrency)

Concurrency is the number of users, sessions, or operations active at the same time. It affects connection counts, session memory, locks, application resources, and data contention.

Do not assume 1,000 concurrent users equals 1,000 requests per second. Users may read a page, wait several seconds, and then perform the next action.

### 3.3. Throughput

Throughput is the amount of work the system completes per unit of time, such as requests/second, transactions/minute, or records/second.

Arrival rate and throughput can differ. If work arrives faster than processing capacity, queues and latency grow. When the system is stable, throughput approximates the arrival rate; when saturated or failing, throughput may plateau while backlog continues to grow.

### 3.4. Think Time and Session Duration

Think time is the interval a user waits or reads before performing the next action. Session duration is how long a session remains active. These two quantities help simulate realistic user behavior instead of sending continuous back-to-back requests without pause.

For example, a user may open the catalog, read a product for 10–30 seconds, add it to the cart, and move to checkout. A scenario that only calls the add-to-cart API continuously does not reflect this journey.

### 3.5. Operation Mix and Data Sizes

The workload must specify ratios among operations, such as 60% catalog browsing, 20% searching, 15% viewing details, and 5% creating orders. Ratios must come from usage data or confirmed assumptions.

Payload size also affects CPU, network, memory, and processing time. Simulate a range of realistic sizes rather than a single fixed small request.

### 3.6. Relationship Between Concurrency, Arrival Rate, and Response Time

In a stable system, Little's Law can estimate the relationship:

\[
L = \lambda W
\]

Where:

- \(L\): average number of work items in the system.
- \(\lambda\): steady-state work completion or arrival rate.
- \(W\): average time an item spends in the system.

For example, if the system processes an average of 100 requests/second and each request spends 0.5 seconds in the system, the average number of requests being processed or waiting is roughly 50. This is a steady-state average relationship; do not use this formula to replace percentile measurement or analysis of a system with growing backlog.

## 4. Choosing the Right Load Generation Model

### 4.1. Open Workload

In an open workload model, the load generator creates requests at a scheduled arrival rate, largely independent of system response time. If the system slows down, requests continue arriving on schedule.

This model is suited for simulating event-ingestion systems, public APIs, or traffic from external user populations. It helps reveal how the system handles rising arrival rates and backlog accumulation.

Ensure the load generator has enough capacity to emit the target load. If the load generator itself saturates, measured arrival rates may fall below the planned workload.

### 4.2. Closed Workload

In a closed workload model, the number of virtual users or concurrent sessions is held at a fixed level. Each user performs an action, waits for the response and think time, and then proceeds.

This model fits when simulating a user population with a bounded number of active sessions, such as internal staff or logged-in users in a business application.

Note: when the system slows down, virtual users in a closed model also send new requests more slowly. Consequently, the arrival rate can drop with response time and hide overload if you look only at concurrent session count.

### 4.3. When to Use Each Model

| Need | Suitable model | Notes |
|---|---|---|
| API receiving external traffic at varying rates | Open | Control arrival rate and monitor backlog |
| Event-processing or message queue system | Open | Simulate event generation rates and bursts |
| Application with a bounded logged-in session group | Closed | Simulate think time and journeys |
| Internal portal with expected concurrent staff count | Closed or mixed | Account for working hours and background jobs |
| Platform with both interactive users and background jobs | Mixed | Generate separate load for interactive and background work |

In practice, open and closed models can be combined: part of the load simulates user sessions, while another part simulates scheduled webhooks, events, or batch jobs.

## 5. Common Load Profiles

No single test answers all performance questions. Select load profiles according to the objective:

| Profile | Objective | Load pattern |
|---|---|---|
| Baseline/normal | Establish behavior under normal usage | Steady load following typical user profile |
| Peak | Verify expected peak capacity | Ramp to forecasted peak load and hold steady |
| Stress | Find limits and degradation modes | Increase load past targets until saturation or stop condition |
| Spike/burst | Test reaction to sudden surges | Rapid jump from low to high load over a short window |
| Soak/endurance | Detect memory leaks, backlog buildup, or long-term degradation | Maintain representative load for hours or longer |
| Scalability | Evaluate capacity gain when adding resources | Increase load and vary instance counts or resources per plan |
| Capacity | Determine maximum capacity meeting service thresholds | Step up load gradually and record highest passing level |
| Recovery | Verify ability to recover after overload or disruption | Reduce load or restore dependencies after fault injection |

Stress or spike tests require stop conditions and controlled environments to avoid affecting other systems. Do not run overload tests on production without proper planning, approval, and safeguards.

### 5.1. Load Curve Example

A peak profile might include:

1. Warm-up: start at low load to initialize connections and caches.
2. Ramp-up: gradually increase to peak level.
3. Steady state: hold load across a sufficiently long measurement window.
4. Ramp-down: reduce load in a controlled manner.
5. Cool-down: observe backlog and resources returning to normal.

~~~mermaid
flowchart LR
    A["Warm-up"] --> B["Ramp-up"] --> C["Steady state"] --> D["Ramp-down"] --> E["Cool-down"]
~~~

## 6. Building Behavior Distributions Instead of Repeating One Request

A representative workload model needs to reflect the mix of behaviors and frequencies of each journey.

For example, for an online store, suppose usage data shows most sessions focus on browsing and searching products, a smaller fraction adds items to cart, and a small percentage completes orders:

| Journey | Assumed share in workload | Primary impact |
|---|---:|---|
| Browse homepage/catalog | 35% | Caches, catalog queries, content delivery |
| Search and filter | 25% | Search index, CPU, queries, and caches |
| View product details | 20% | Data reads, images, and inventory |
| Add/update cart | 12% | Writes, sessions, and calculations |
| Create order and test payment | 6% | Transactional writes, integrations, and consistency |
| View order history | 2% | Per-user data queries |

The percentages above are illustrative only, not a universal standard. Teams need to extract actual ratios from analytics or confirm them with product owners. If data is unavailable, state assumptions and run sensitivity analysis across several distributions.

Each journey should specify:

- Number of steps and operation sequence.
- Think time between steps.
- Completion, abandonment, and retry rates.
- Expected business error rate.
- Request and response sizes.
- Invoked dependencies and generated background jobs.
- Data read, created, or updated.

Do not make every session identical. Real users search for different products, visit different categories, use different roles and tenants, or abandon flows at different rates.

## 7. Selecting Representative Test Data

### 7.1. Data Scale

Data must be large enough to reflect processing costs at projected scale:

- Record counts in primary tables or collections.
- Relationship counts between entities.
- Number of users, tenants, products, and transactions.
- Record and payload sizes.
- File counts, file sizes, and content types.
- Daily, monthly, or annual data growth rate.

A database with only a few hundred records cannot represent a system projected to hold tens of millions of records if queries, indexes, partitions, or storage depend on scale.

### 7.2. Data Distribution and Skew

Not only volume, but data distribution strongly affects performance:

- A few users or tenants generate the majority of traffic.
- Some products or records are accessed far more frequently than the rest.
- Certain records have many relationships or long histories.
- Null values, optional fields, long text, or large lists exist.
- Old, rarely accessed data coexists with new, frequently mutated data.
- Some keys can become hot spots under concurrent operations.

If test data is uniformly distributed while production has heavy skew, the team may miss hot keys, lock contention, or partitioning issues.

### 7.3. Relationships and Integrity

Data must preserve valid business relationships: users belong to tenants, orders have line items, transactions link to orders, products have categories and inventory. At the same time, include controlled boundary scenarios to test queries and anomalous data handling.

Do not create large datasets simply by duplicating records without adjusting keys, relationships, or distributions. Naive duplication can give indexes and caches unrealistic characteristics or produce invalid data.

### 7.4. Time and Lifecycle

A system may process new and old data differently. Consider:

- New records created during the test.
- Old records with histories or multiple versions.
- Expired data and cleanup jobs.
- Long-term archival data and historical queries.
- Timestamps, time zones, cutoff dates, and effective dates.
- Warm/cold caches and refreshed indexes.

For example, querying order history for a customer with 3 orders differs from one with 20,000 orders. Include data for both typical groups and heavy-history groups if that scenario must be supported.

## 8. Aligning Workload and Data Models

Workload and test data models must be designed together. For each journey, identify the read/write operations and the dataset slice they use.

| Journey | Required data | What to simulate |
|---|---|---|
| Product search | Large catalog, keyword distribution, popular and niche items | Cache hit rate, keyword length, filters, and pagination |
| View details | Products, images, variants, inventory, and reviews | Hot/cold records, payloads, and relationships |
| Add to cart | Diverse users, distinct carts, quantities, and prices | Concurrent updates, sessions, and conflicts |
| Create order | Customers, addresses, prices, promotions, and inventory | Writes, transactions, constraint checks |
| Payment | Orders and test transactions | Callbacks, retries, states, and idempotency |
| View history | Customers with varying order counts and deep histories | Paginated queries, indexes, and historical data |

When all virtual users read the exact same record or write to one key, results may reflect artificial hot spots. Conversely, if every user has completely isolated data, the team may miss real contention and cache hit patterns. Choose distributions based on real behavior or confirmed assumptions.

## 9. Designing Data for Cache and Storage States

Test data can dramatically alter cache hit ratios and performance:

- **Warm cache:** a small set of keys accessed frequently.
- **Cold cache:** data not yet loaded or already expired.
- **Mixed cache:** access distribution combining popular and rarely used keys.
- **Cache invalidation:** data changes and caches must be updated or invalidated.
- **Cache stampede:** many concurrent requests refreshing an expired key simultaneously.

If every run hits the same cached key, results may be overly optimistic. Clarify whether the goal is measuring warm, cold, or mixed cache states, and control the warm-up step.

For databases, pay attention to table sizes, index selectivity, join cardinality, value distribution, transactions, and update contention. Data must be substantial enough for queries to traverse execution plans similar to target conditions.

## 10. Preparing, Generating, and Managing Test Data

### 10.1. Data Generation Approaches

- **Synthetic data:** generated from defined rules and distributions; suited for large scale and boundary data.
- **Anonymized or pseudonymized data:** transformed from real sources under approved procedures to preserve certain distribution traits.
- **Reference dataset:** a small, stable dataset for verifying correctness.
- **Journey-seeded data:** users, orders, transactions, and states prepared per scenario.
- **Runtime-generated data:** the workload creates new records to simulate growth and concurrent writes.

Do not use production data containing personal or confidential information without proper authorization, purpose, and safeguards. Pseudonymized data may still require handling as sensitive data depending on re-identification risk and organizational policy.

### 10.2. Reproducibility and Cleanup

To make runs comparable:

- Use a fixed seed for randomized data when reproducibility is needed.
- Version data-generation scripts and workload configurations.
- Use unique identifiers per test run.
- Create snapshots or controlled reset procedures.
- Verify counts, relationships, and distributions after generation.
- Define which data is retained and which must be cleaned up.
- Isolate data between tests to prevent cross-test interference.

For large datasets, pre-stage data or use snapshots so data creation time does not distort measurement results. If data ingestion speed itself is a target, measure that phase separately.

### 10.3. Data Quality Checks

Before running load, verify:

- Record counts by category match the model.
- Value, tenant, user, and status distributions match targets.
- Foreign keys and relationships are valid.
- Optional fields, boundary values, and payload sizes are representative.
- Hot/cold data and cache states meet test conditions.
- No unexpected duplicate data exists.
- No unauthorized sensitive data is present.

A large dataset with broken relationships or wrong distributions does not yield trustworthy tests.

## 11. Building a Reproducible Workload Profile

A workload profile should record key parameters so another team can reproduce the run:

| Component | Details to record |
|---|---|
| Objective | Performance or capacity question to answer |
| Journeys | Operations and distribution ratios |
| Load model | Open, closed, or mixed |
| Arrival rate/concurrency | Load levels by phase |
| Think time/session | Wait intervals and session duration |
| Ramp-up/steady/ramp-down | Load transitions and hold durations |
| Payload | Request/response sizes and distribution |
| Data | Scale, distribution, state, and generation method |
| Environment | Version, configuration, resources, and dependencies |
| Metrics/thresholds | Latency, throughput, error rate, saturation, and pass criteria |
| Stop conditions | Error, resource, or impact thresholds requiring run termination |

An illustrative configuration can be recorded as:

~~~yaml
profile: ecommerce_peak_example
workload:
  model: mixed
  duration: 30m
  warmup: 5m
  steady_state: 20m
  ramp_down: 5m
  target_arrival_rate_rps: 250
  concurrent_sessions: 800
journeys:
  browse_catalog: 35
  search: 25
  view_product: 20
  update_cart: 12
  checkout: 6
  order_history: 2
data:
  users: 50000
  products: 200000
  orders: 5000000
  distribution: representative_skew
~~~

The numbers in the example only illustrate how to document a profile. They are not recommended load levels for every store. In practice, replace them with usage data, forecasts, and owner-confirmed targets.

## 12. Measuring Results and Defining Thresholds

During a load run, do not observe only average response time. Combine multiple metrics:

- **Latency:** response time at p50, p90, p95, p99, or appropriate percentiles.
- **Throughput:** requests, transactions, or jobs completed per unit of time.
- **Error rate:** technical and business error rates.
- **Concurrency and queue depth:** active sessions and queued work volume.
- **Resource utilization:** CPU, memory, disk I/O, network, connection pools, and GC.
- **Database:** slow queries, locks, deadlocks, connections, cache hits, and I/O.
- **Cache:** hit ratio, misses, evictions, refresh duration, and stampedes.
- **Background processing:** queue lag, processing rate, and backlog.
- **Saturation:** indicators that a resource or limit has reached capacity.

Acceptance thresholds should be based on SLOs/SLAs, product requirements, capacity goals, and operational data. Specify whether thresholds apply during steady state or the entire run, and how outliers are handled.

A test can show high throughput alongside excessive p99 latency, or low latency alongside a rising error rate. Read metrics together to avoid wrong conclusions.

## 13. Process for Building and Executing Workload/Data Models

### Step 1: Define the Question to Answer

For example: can the system sustain peak traffic, does data growth slow queries, or do queues keep up with events during peak hours?

### Step 2: Gather Usage Behavior

Collect analytics, logs, metrics, traces, forecasts, and product owner input. Where data is missing, document assumptions and confirm with stakeholders.

### Step 3: Select the Workload Profile

Define journeys, operation ratios, arrival rate, concurrency, think time, sessions, background load, and ramp-up/down phases. Choose open, closed, or mixed models.

### Step 4: Determine Data Scale and Distribution

Choose counts, relationships, skew, sizes, data age, hot/cold patterns, and boundary data. Ensure data matches the queries and journeys in the workload.

### Step 5: Prepare Environment and Tools

Verify application configuration, database, cache, broker, network, and load generators. Record versions, resources, limits, and differences from production.

### Step 6: Pilot Run and Calibration

Run at low load to verify scripts, data, and metrics. Step up load gradually, verify load generators have sufficient capacity, and identify where the system becomes constrained.

### Step 7: Execute Target Profiles

Run baseline, peak, spike, stress, or soak tests according to the objective. Collect metrics, logs, traces, and data states throughout execution.

### Step 8: Analyze and Report

Compare against thresholds, separating application faults from environment or tool limits. Document profile, data, version, results, saturation points, and conclusion boundaries.

### Step 9: Update the Models

When new usage data, product changes, or growth forecasts arrive, update workloads and datasets. Do not let an old profile remain the default once user behavior has changed.

## 14. Example: Selecting Load and Data for an Online Store

Suppose an online store has normal daytime traffic, evening peak hours, and promotional events. The team needs to evaluate search, product viewing, cart updates, and checkout.

### 14.1. Building Load Profiles

| Scenario | Objective | Load profile |
|---|---|---|
| Normal | Establish baseline performance | Mix of journeys matching daily usage ratios |
| Peak hours | Verify service targets | Ramp to forecasted peak arrival rate and concurrency |
| Flash sale | Test burst behavior | Rapid surge of traffic targeting a popular group of products |
| Long endurance | Detect degradation | Sustain representative workload for several hours |
| Overload | Identify limits and degradation behavior | Step up load until stop threshold or goal failure |

### 14.2. Preparing Data

- Create a sufficiently large product catalog with varied prices, categories, statuses, and popularity levels.
- Create a hot product group accessed by many sessions during flash sales.
- Create distinct users and carts to simulate diverse behavior.
- Create order histories ranging from few to very many orders per customer.
- Create inventory data with both nearly depleted items and high-stock items.
- Create promotion codes that are valid, expired, usage-limited, and subject to varied conditions.
- Prepare test payment data and scenario-specific callback states.

### 14.3. Checking Representativeness

If a flash sale involves only one hot product, the team should verify whether that matches planned campaigns. If real users concentrate on 10 popular products, the workload must reflect that concentration. If every session uses a single account or cart, results can be distorted by unrepresentative hot locks and caching.

The team should compare access ratios, product distributions, record counts, and read/write ratios with real data or forecasts. When data is lacking, run sensitivity profiles to see how results change as concentration increases or decreases.

### 14.4. Results to Observe

- p95/p99 for search and product detail views.
- Error rates for cart additions and order creation.
- Throughput of completed transactions.
- CPU, memory, database connections, and cache hit ratio.
- Locks or inventory contention on hot products.
- Lag and backlog of background jobs.
- Duplicate transaction rate or inconsistent order states.
- System recovery time after a burst.

## 15. Common Mistakes

- **Using only concurrent user counts:** fails to describe request rate, think time, and behavior mix. Record concurrency, arrival rate, and journey distribution.
- **Repeating one simple request:** ignores real journeys, read/write mixes, payloads, and dependencies.
- **Using datasets that are too small:** caches and indexes behave differently than at projected scale.
- **Generating completely uniform data:** misses hot keys, large tenants, or skewed distributions.
- **Testing only average load:** ignores peak, burst, soak, and growth.
- **Confusing arrival rate with throughput:** the system may accept many requests without processing them in time.
- **Not monitoring load generators:** the load tool itself can become the bottleneck.
- **Not versioning profiles and datasets:** results across runs cannot be reliably compared.
- **Ignoring warm/cold cache states:** results may reflect only one cache condition.
- **Using real data without controls:** creates privacy risks and threatens production data.
- **Setting ungrounded thresholds:** pass/fail outcomes fail to reflect usage needs.
- **Failing to update models:** workloads and datasets quickly go stale as products grow.

## 16. Pre-Run Checklist for Load Testing

- [ ] Performance or capacity goals tie to usage needs and SLOs/SLAs.
- [ ] Data sources and assumptions about users, transactions, and seasonality are documented.
- [ ] Workload specifies journeys and operation ratios.
- [ ] Arrival rate, concurrency, think time, and session duration are clearly distinguished.
- [ ] Open/closed/mixed model fits the traffic pattern.
- [ ] Normal, peak, and other load profiles exist according to risk.
- [ ] Data has sufficient scale, distribution, and relationships.
- [ ] Hot/cold data, data age, and cache states match objectives.
- [ ] Data generation scripts are versioned, seeded, and resettable.
- [ ] Environment, configuration, and load generators are verified.
- [ ] Percentile latency, throughput, error rate, and saturation metrics are present.
- [ ] Pass thresholds, stop conditions, and evidence collection plans are in place.
- [ ] Sensitive data and impacts on live systems are controlled.
- [ ] Profiles and datasets are reproducible and updated when needs change.

## 17. Flow for Building Workload and Data Models

~~~mermaid
flowchart TD
    A["Usage needs and quality goals"]
    B["Gather metrics, forecasts, and assumptions"]
    C["Build workload<br/>Journeys, ratios, arrival rate, concurrency"]
    D["Build dataset<br/>Scale, distribution, relationships, lifecycle"]
    E["Align workload with data and environment"]
    F["Pilot run and calibration"]
    G["Execute target load profiles"]
    H["Measure latency, throughput, errors, and saturation"]
    I["Evaluate thresholds and update models"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
    I -. "New usage data" .-> B
~~~

A sound workload and data model reflects how users perform work, the pace of work the system must accept, and the traits of data accessed by operations. When assumptions are documented, data is reproducible, and thresholds link back to usage needs, performance test results help teams understand true capacity, uncover saturation points, and plan grounded improvements.
