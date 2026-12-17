# Testing with Representative Data and Real-World Scenarios Before Deciding

A project team needs to select a database management system for a new sales platform. One option queries the product catalog very fast; another handles order transactions and inventory updates more conveniently. One solution has low licensing costs yet requires more servers and operational effort. If the team only reads feature comparison tables, runs a single simple `SELECT`, or relies on marketing benchmarks, it can choose the wrong technology and pay the price once the system is in production.

**Testing with representative data and real-world usage scenarios** is how you verify a solution under conditions close to real work before committing to deployment. Testing must answer: does the solution store and retrieve data accurately, handle current and projected loads, survive failures and recover, keep data safe, and fit within Total Cost of Ownership?

A valuable test does not require building the entire product. It needs a representative dataset, a workload reflecting business operations, predefined measurement criteria, and a fair comparison method. Results must be clear enough for decision-makers to understand the benefits, limits, and risks of each option.

This lesson belongs to the **Solution Selection** chapter of the **DATABASE_FUNDAMENTALS** module. It focuses on choosing DBMSs and data architectures, using PostgreSQL and a document store as illustrative examples. No technology wins in every situation; decisions depend on data, workload, consistency requirements, team skills, and operational environment.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why testing with representative data and workloads is essential before choosing a database solution.
2. Turn business requirements into testable hypotheses and verification criteria.
3. Generate or select test data reflecting production scale, distribution, and characteristics.
4. Build workloads covering reads, writes, transactions, reporting, and background tasks.
5. Design fair, repeatable Proofs of Concept (PoCs) and benchmarks.
6. Measure correctness, latency, throughput, resource utilization, stability, and cost.
7. Test concurrency, faults, backups, restores, and scaling scenarios.
8. Analyze results, spot biases, and avoid concluding from a single metric.
9. Use scorecards and mandatory gates to make evidence-based decisions.
10. Document assumptions, risks, limits, and post-deployment verification plans.

## 2. Why Not Decide Solely from Features or Published Benchmarks?

Feature matrices tell you whether a product supports SQL, JSON, replication, indexes, or transactions. They do not tell you accurately whether the solution fits how your organization uses data.

A published benchmark may use:

- Datasets far smaller than projected data.
- Simple queries without JOINs or concurrent updates.
- Hardware, configurations, and versions different from your organization's environment.
- Warm caches or datasets fitting entirely inside RAM.
- High throughput numbers without measuring p95/p99 latency.
- Data models heavily tuned for one specific product.
- Untuned defaults unfairly penalizing competing options.

Therefore, external benchmarks are useful for forming hypotheses or exploring technical ceilings, yet do not replace testing on your own system's workload.

### 2.1. Example of a Misleading Conclusion

Suppose a team tests only fetching one product by ID. The document store returns faster than the relational system. The team concludes the document store is better and selects it for the sales platform.

In real business operations, the system needs to:

- Create orders spanning multiple products.
- Check and reserve inventory.
- Record orders, order items, and payments.
- Prevent two customers from buying beyond available stock.
- Query revenue by day and product group.
- Reconcile orders with payments.

Fetching one document by ID does not represent those transactions. The initial conclusion overlooked correctness, transactions, and reporting.

### 2.2. Tests Must Answer Decision Questions

Before building a test environment, write down explicit questions:

- Does the solution satisfy mandatory functional requirements?
- Can it maintain integrity when many users write simultaneously?
- Does p95 latency meet the SLA at projected load?
- When data triples, how do cost and performance change?
- Do backups/restores meet RPO and RTO?
- Can the team monitor, upgrade, troubleshoot, and recover it?
- Does 3-year total cost fit within budget?

If you cannot state which test outcome would change your decision, your test criteria may not be concrete enough.

## 3. Turning Business Requirements into Testable Hypotheses

A requirement like "the database must be fast" cannot serve as acceptance criteria. Convert it into measurable behaviors and thresholds.

### 3.1. Identify Usage Scenarios

List critical business flows, for example:

| Scenario | Data Used | Primary Actions | What Must Be Proven |
|---|---|---|---|
| Browse product list | Product, category, inventory | Filter, sort, paginate | Accurate results and target latency |
| View customer profile | Customer, address, preferences | Read multiple data groups | Whether relational or document queries perform efficiently |
| Place order | Order, order_item, inventory | Check stock and write order | No lost orders, no overselling |
| Update status | Order, payment, shipment | Multi-step writes | Transactions and consistent error handling |
| Revenue report | Order, item, payment | JOIN, GROUP BY, aggregate | Report runtime and accuracy |
| Bulk data import | Product, customer, inventory | Bulk load/upsert | Speed, retryability, and reconciliation |
| Failure recovery | Backups, logs, replicas | Restore/failover | Meets committed RPO/RTO |

You do not have to test every feature. Prioritize high-frequency flows, high business impact, sensitive data, or high technical risk.

### 3.2. Write Falsifiable Hypotheses

Examples:

- H1: Option A achieves order-view p95 under 150 ms at 300 requests/second.
- H2: Two concurrent transactions cannot produce negative inventory.
- H3: A batch import of 1 million products completes within 20 minutes without creating duplicate product codes.
- H4: Data can be restored within 30 minutes with at most 5 minutes of committed data loss.
- H5: Monthly infrastructure and operational costs stay within approved budget.

Every hypothesis must specify measurement method, required data, execution conditions, and pass/fail thresholds. Replace illustrative numbers with real project requirements.

### 3.3. Separate Mandatory Gates from Trade-Off Criteria

Some requirements cannot be compensated by high performance scores:

- Transactional correctness.
- Security and access control.
- Regulatory or contractual compliance.
- Data recoverability.
- Compatibility with existing systems.
- Mandatory RPO/RTO thresholds.

These are **hard gates**. If a solution fails a mandatory condition, strong performance or low price does not make it a valid candidate.

Criteria such as latency, throughput, cost, operational ease, and development velocity can be compared using weighted scores once hard gates pass.

## 4. Preparing Representative Test Data

Test data quality determines result trustworthiness. A table with a few hundred random rows cannot represent a system with tens of millions of records and skewed distributions.

### 4.1. Use Protected Real Data or Synthetic Data

Options include:

- **Anonymized real data:** retains partial distributions and correlations, while stripping or transforming identifying info per approved processes.
- **Synthetic data:** generates fresh data matching schemas and known distribution rules.
- **Hybrid data:** uses production statistics to generate realistic synthetic datasets.

Never copy personal data, payment details, passwords, tokens, or production secrets into unprotected PoC environments. Masking must also cover JSON payloads, logs, attachments, and re-identifying fields.

### 4.2. Preserve Distribution Characteristics

Test data should simulate:

- Record counts and growth rates.
- Proportions of inserts, updates, and deletes.
- Ratios of NULLs and optional fields.
- Text lengths and document sizes.
- One-to-many cardinalities and relationship depths.
- Key distributions and duplication levels.
- Skew: certain customers or products receiving far more traffic than average.
- Hot keys: many requests reading or writing the same keys simultaneously.
- Historical data vs. recent data.
- Edge cases such as long strings, large numbers, identical timestamps, and missing fields.

Uniformly distributed data makes benchmarks look rosier than reality. For instance, one bestselling product may receive 30% of inventory updates—lock contention that uniform random data completely misses.

### 4.3. Test Across Multiple Scales

Include at least three tiers:

| Tier | Purpose | Scale Example |
|---|---|---|
| Small | Verify functionality, mappings, and data flows | 100k records |
| Projected | Evaluate operational load near launch | 10M records |
| Growth | Evaluate capacity for forecasted growth | 30M records |

Numbers are illustrative only. Pick scales based on current figures and 12–36 month forecasts. For some systems, byte size and distribution matter more than row counts.

### 4.4. Build Identical Logical Datasets

When comparing two options, ensure they represent the same business information:

- Identical customers, orders, products, and payments.
- Identical business keys and referential relationships.
- Identical valid record counts.
- Identical business values and rules.
- Identical history and access distributions.

Physical storage layouts may differ between relational and document models, yet business semantics and results must remain equivalent. Never force identical physical schemas if doing so forces an unnatural anti-pattern onto one option.

### 4.5. Record Dataset Provenance and Versions

Each dataset should track:

- Version tag or batch ID.
- Generation method and random seed.
- Row counts, file sizes, and checksums.
- Schema version.
- Creation date and data time span.
- Masking/transformation steps.
- Distribution rules and assumptions.

This enables re-running benchmarks cleanly after changing configs or upgrading versions.

## 5. Building Workloads Close to Real-World Usage

Workload is the set of operations the application executes over time. A benchmark running only primary-key `SELECT`s is insufficient for applications handling transactions and reporting.

### 5.1. Define the Read/Write Mix

Illustrative workload example:

| Operation Type | Request Share | Example |
|---|---:|---|
| List/detail reads | 55% | Browse products, view orders |
| Search/filtering | 20% | Filter by status and date |
| Transactional writes | 15% | Place order, update stock |
| Reports/aggregations | 5% | Daily revenue |
| Background tasks | 5% | Imports, syncs, reconciliation |

Do not adopt these percentages as defaults for every project. Derive them from access logs, application metrics, API analytics, or business user interviews. Where production data does not yet exist, document assumptions and test multiple mixes.

### 5.2. Build Multi-Step Transaction Scenarios

Order placement example:

1. Read products and prices.
2. Check inventory.
3. Create order.
4. Create order line items.
5. Reserve or deduct inventory.
6. Record initial payment status.
7. Commit and return order ID.

Scenarios must verify what happens when a step fails. If writing the order succeeds while deducting inventory fails, does the system leave behind invalid state? If a client times out after commit and retries, does it create a duplicate order?

### 5.3. Test Concurrency

Do not run only a single user. Simulate:

- Many users viewing the same product.
- Multiple orders buying a low-stock product simultaneously.
- Two workers updating the same customer.
- Running reports while transactions are writing.
- Imports running concurrently with API traffic.
- A long query competing for resources with short requests.

Measure both business outcomes and wait times. High throughput that produces negative inventory or duplicate orders is a failure.

### 5.4. Background and Operational Tasks

Real workloads also include:

- Bulk imports/exports.
- Backups.
- Replication.
- Vacuum/maintenance or compaction depending on the system.
- Scheduled reports.
- Schema migrations.
- Data synchronization with external services.

Running each task alone may look good, yet production systems run them concurrently. Test likely combinations.

## 6. Designing Fair PoCs and Benchmarks

A PoC proves a candidate can fulfill a set of requirements. A benchmark measures how it performs under a defined workload. Both are related, not identical.

### 6.1. PoCs Should Be Small Yet Representative

A good PoC validates the highest-impact decision risks:

- Can the data model express the business domain?
- Do transactions preserve invariants?
- Can critical queries be optimized?
- Can the application connect and handle errors?
- Can backups/restores and access control be implemented?

Skip building every UI screen or report if they do not influence the decision.

### 6.2. Fair Comparisons

To compare solutions fairly:

- Use identical hardware or equivalent resource budgets.
- Document database, driver, OS versions, and configurations.
- Use identical logical datasets and identical workloads.
- Give each option the chance to design suitable schemas, indexes, and configurations.
- Spend comparable tuning effort and log all adjustments.
- Measure consistently from the client side—avoid measuring one on the server and another in the app.
- Run multiple iterations and report variance.
- Never compare cold-cache numbers of one candidate against warm-cache numbers of another.

Fairness does not mean forcing every system into the same physical schema or default settings. Fairness means letting each option follow sound best practices while meeting the same business goals on equivalent resource budgets.

### 6.3. Distinguish Functional Testing from Load Benchmarking

- Functional testing answers: are results correct?
- Performance testing answers: how fast and how much can the system handle?
- Endurance testing answers: does behavior hold steady over long runs?
- Fault testing answers: how does the system react when components fail?

Never run benchmarks before verifying queries and transactions produce right results. Speed on a wrong calculation has zero value.

### 6.4. Trial Run Phases

A benchmark run may include:

1. Initialize environment and load dataset.
2. Verify row counts and data correctness.
3. Run warm-up so drivers, caches, and connection pools stabilize.
4. Ramp up load across concurrency steps.
5. Hold steady load long enough to observe stability.
6. Record client, database, and OS metrics.
7. Check errors and reconcile data after the run.
8. Reset or restore state cleanly before the next run.

Never measure only the first few seconds. A system can look fast with a hot cache yet degrade as cache misses mount, WAL grows, compaction kicks in, or pools saturate.

### 6.5. Control Confounding Variables

Record and hold constant:

- CPU, RAM, disk type, IOPS, and network.
- OS, database, and driver versions.
- Memory, connection, timeout, and replication configs.
- Client count, concurrency, and think time.
- Dataset, indexes, and optimizer statistics.
- Cache state and warm-up duration.
- Other running processes.
- Placement of benchmark clients relative to the database.

If you change a variable, document it clearly so readers understand why results shifted.

## 7. What to Measure?

Do not look solely at averages or transactions per second. A sound solution must satisfy multiple dimensions.

### 7.1. Latency

Latency is the duration from when a client sends an operation until it receives the result per defined measurement boundaries.

Record:

- p50: half of requests complete within this time.
- p95: 95% of requests complete within this time.
- p99: 99% of requests complete within this time.
- Max or tail latency to spot severe slowdowns.
- Connection time, pool wait time, and execution time separately when possible.

Averages mask slow tail requests. For user-facing apps, p95/p99 usually matter far more than averages.

### 7.2. Throughput

Throughput is completed operations per unit of time, e.g., requests/second or transactions/second.

Distinguish:

- Incoming requests.
- Successful requests.
- Successfully committed transactions.
- Failed or timed-out requests.

Never count failed requests as useful throughput. As load rises, throughput climbs to a saturation point, after which latency and error rates spike sharply.

### 7.3. Error Rates and Correctness

Measure:

- Timeout rate.
- Connection error rate.
- Deadlocks and serialization failures.
- Unexpected duplicates or constraint violations.
- Rolled-back transactions.
- Discrepancies in row counts or monetary totals.
- Invariant violations such as negative inventory.

A fast solution with unacceptable error rates or corrupted data must be disqualified.

### 7.4. Resource Utilization

Monitor both database and operating system:

| Resource | Metrics |
|---|---|
| CPU | Utilization, wait time, and saturation |
| RAM | RSS, cache, memory pressure, swap |
| Disk | IOPS, throughput, latency, free space |
| Network | Bytes/s, packets, latency, retransmits |
| Database | Connections, buffer/cache, WAL, temp, lock waits |
| Application | Pool wait, queue length, threads, heap, and garbage collection |

Collect metrics throughout the run, not just a single snapshot at the end.

### 7.5. Scalability

Test across multiple load levels and data scales:

- Scale concurrency 1x, 2x, 4x.
- Scale dataset from projected size to growth size.
- Increase client or worker counts.
- Increase write rates.
- Add replicas or nodes if the architecture supports them.

Observe when latency spikes, throughput plateaus, resources saturate, or costs climb non-linearly.

### 7.6. Cost and Operational Effort

Record:

- Server, license, storage, network, and backup costs.
- Standby and DR environment costs.
- Managed service fees if using a managed database.
- Setup, monitoring, upgrade, and incident handling effort.
- Required skills and training costs.
- Migration, integration, and parallel-run costs.
- Scaling costs as data or traffic grows.

Low VM pricing does not equal low total cost if you need many nodes, replicas, auxiliary tools, and dedicated staff.

## 8. Verifying Correctness and Consistency

Performance must be evaluated only after confirming candidates yield equivalent business outcomes.

### 8.1. Define Invariants

An invariant is a condition that must always hold true. Examples:

- Every order has a unique code.
- Order total equals line items plus/minus adjustments per business rules.
- Never sell beyond available stock.
- A payment reference cannot be recorded twice.
- Every `order_item` references an existing order.
- A money transfer debits one account and credits the other in matching business units.

Verify these conditions automatically after every test scenario.

### 8.2. Concurrent Transaction Testing

Suppose two customers buy a product with only 1 unit left. Both requests read stock = 1 and create orders. Without proper concurrency control, the system sells 2 units when only 1 existed.

In PostgreSQL, conditional updates can illustrate this:

```sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 100
  AND quantity >= 1
RETURNING quantity;

-- Create the order only if UPDATE returns exactly one row.

COMMIT;
```

If `UPDATE` returns no rows, do not create the order. In real applications, creating the order and updating inventory must reside in the same transaction or be coordinated via suitable consistency controls.

When comparing another solution, implement using that platform's idiomatic correctness model and verify the exact same invariant. Never force different systems to use identical syntax or storage models.

### 8.3. Testing Retries and Mid-Flight Failures

Simulate:

- Client disconnects before receiving a response.
- Server fails after partial writes.
- Transaction hits a deadlock.
- Retrying with the same request ID.
- Worker re-running a completed batch.
- Replica lagging or briefly disconnecting.

Verify whether the application creates duplicate data, drops updates, or falsely reports success. Idempotency keys and unique constraints help handle retries, yet must be verified in end-to-end flows.

### 8.4. Reconciling Between Options

After running the same workload, compare:

- Orders created successfully.
- Total order value.
- Product counts and remaining inventory.
- Recorded payments.
- Errors and rollbacks.
- Invariants and constraints.
- Missing, duplicate, or broken references.

Do not compare row counts alone. Two systems with identical row counts and differing values are still wrong.

## 9. Practical Example: Testing Two Options for a Sales System

Suppose a team must choose between:

- **Option A:** relational DBMS storing orders, order items, customers, and inventory as tables with keys and constraints.
- **Option B:** document store holding order data in documents and designing inventory updates using the platform's transaction capabilities.

This is a modeling illustration, not a claim that one database type always outperforms the other.

### 9.1. Dataset

Use identical logical data:

| Entity | Illustrative Count |
|---|---:|
| Customers | 500,000 |
| Products | 100,000 |
| Orders | 5,000,000 |
| Order items | 20,000,000 |
| Payment transactions | 5,000,000 |
| Inventory records | 100,000 |

Build the dataset with:

- Some customers buying far more often than average.
- Some products experiencing very high read and update traffic.
- Orders having 1 to 30 line items.
- Order statuses distributed across a realistic lifecycle.
- Multi-month history with recent activity concentrated in the latest days.
- Realistic rates of cancellations, refunds, and failed payments.

### 9.2. Scenarios

| Scenario | Operations | Primary Checks |
|---|---|---|
| S1 - Product browsing | Filter category, price, status, and paginate | p95, row count, accurate filters |
| S2 - Order detail | Read order, items, and payment | Latency and round-trip counts |
| S3 - Place order | Write order, items, and update inventory | Transactions and invariants |
| S4 - Hot inventory | Many concurrent requests buying the same SKU | Zero overselling |
| S5 - Sales report | Aggregate revenue by day/category | Accurate totals and runtime |
| S6 - Bulk import | Import new product catalog | Duration, errors, and retries |
| S7 - Recovery | Restore from backup or failover | RPO/RTO and reconciliation |

### 9.3. Load Execution

A load run might:

1. Warm up for 5 minutes.
2. Ramp from 50 to 100, 200, then 300 concurrent users.
3. Hold each load step for 10 minutes.
4. Run the S1–S6 mix using observed or documented assumed proportions.
5. Run S4 standalone to stress-test hot keys.
6. Run S7 in an isolated test environment.
7. Repeat at least three runs after resetting state.

Durations and user counts are illustrative. Real loads must derive from requests/second, concurrency, think time, and the application's burst model.

### 9.4. Recording Results

The results table should include:

| Metric | Option A | Option B | Required Threshold |
|---|---:|---:|---:|
| Product browse p95 | Measured | Measured | Per SLA |
| Order detail p95 | Measured | Measured | Per SLA |
| Place order p95 | Measured | Measured | Per SLA |
| Successful transactions/s | Measured | Measured | Per projected load |
| Error rate | Measured | Measured | Below threshold |
| Inventory invariant failures | Measured | Measured | 0 |
| Peak memory | Measured | Measured | Within budget |
| Storage after load | Measured | Measured | Within budget |
| Restore time | Measured | Measured | Meets RTO |
| Monthly total cost | Grounded estimate | Grounded estimate | Within budget |

Never enter assumed numbers into results columns and treat them as evidence. Every number must link to measured logs or reports, configurations, and specific runs.

### 9.5. Interpreting Results

Suppose Option B achieves better product-read p95, yet placing orders requires extra coordination steps and yields higher error rates when multiple users buy hot SKUs simultaneously. Option A has slightly higher read p95, yet keeps invariants straightforward to prove and simplifies aggregate reporting.

The team must revisit business priorities: are ordering and inventory core flows? Does the read difference impact SLAs? Can reads improve via indexes, caching, or read replicas? Which option demands greater operational effort?

Conclusions must follow pre-agreed weights and hard gates—never cherry-picking the prettiest metric after seeing results.

## 10. Scorecards and Decision Matrices

### 10.1. Setting Weights

Example weights:

| Criterion | Illustrative Weight |
|---|---:|
| Correctness and transactions | 25% |
| Core workload performance | 20% |
| Scalability | 15% |
| Operability and recoverability | 15% |
| Security and governance | 10% |
| Total cost of ownership | 10% |
| Integration and team skills | 5% |
| **Total** | **100%** |

Weights must be agreed upon by business owners, architecture, operations, and security. A financial system may weigh correctness and auditing higher; an analytical system may weigh read throughput and storage costs higher.

### 10.2. Evidence-Backed Scoring

Use a 1–5 scale:

- 1: Fails requirements or carries very high risk.
- 2: Partially meets needs, requires heavy workarounds.
- 3: Meets baseline requirements.
- 4: Meets requirements well, with headroom.
- 5: Exceeds requirements and verified directly.

Scores must reference supporting evidence, not gut feelings.

Illustrative scorecard example:

| Criterion | Weight | A (1–5) | B (1–5) |
|---|---:|---:|---:|
| Correctness/transactions | 25% | 5 | 3 |
| Workload performance | 20% | 4 | 5 |
| Scalability | 15% | 4 | 4 |
| Operations/recovery | 15% | 4 | 3 |
| Security/governance | 10% | 4 | 4 |
| TCO | 10% | 3 | 4 |
| Integration/skills | 5% | 4 | 3 |

Weighted score = sum of `weight × score` across criteria. If using percentage weights, divide the sum by 100 to normalize back to the 1–5 scale.

Scores guide discussion. A solution violating a hard gate still cannot be selected regardless of a high total score.

### 10.3. Indicate Evidence Confidence

For each score, mark:

- Directly measured on representative workload.
- Tested in PoC at partial load.
- Estimated from documentation or quotes.
- Unverified.

Critical criteria left unverified should become tracked risks or action items before making a final decision.

## 11. Testing Operability, Recovery, and Security

A database does more than serve queries under normal conditions. It must be operable for years.

### 11.1. Backup and Restore

Test real recovery, not just whether backup jobs report success:

- Do backups contain complete schemas and data?
- Does restoring to a clean environment succeed?
- Does restore duration meet RTO?
- Does data loss stay within RPO?
- Post-restore, are constraints, indexes, sequences, and permissions intact?
- Can the application connect and run transactions?

A backup never tested via restore is insufficient evidence of recoverability.

### 11.2. Failover and Replication

If the architecture uses replicas or clusters, test:

- Replica lag as write volume climbs.
- Disconnection between primary and replica.
- Whether failover is automatic or manual.
- Whether applications reconnect cleanly.
- Whether risk of writing to old nodes or split-brain exists.
- Whether committed data survives failover.
- Recovery duration and operational toil.

Never run destructive tests in production. Use bounded test environments and approved scenarios.

### 11.3. Security and Access Control

Create representative roles for apps, reporting, and administration. Verify:

- Users read only data within their authorized scope.
- Application accounts hold no administrative privileges.
- Secrets never leak into logs or export files.
- Connections enforce policy encryption.
- Audit logs record key actions.
- Backups and exports are protected.
- Grant/revoke workflows function cleanly.

### 11.4. Upgrades and Migrations

Test a representative schema change:

- Adding a column or index.
- Changing data types or document structures.
- Backfilling old data.
- Compatibility across old and new app versions.
- Rollback or forward-fix when a migration fails.
- Lock durations and impact on live requests.

A fast solution whose migrations cause lengthy downtime may fail availability requirements.

## 12. Sensible Tuning Before Concluding

Initial benchmarks often uncover opportunities for optimization. Do not immediately disqualify a candidate due to suboptimal initial PoC settings; equally, do not tune endlessly to rescue an ill-fitting solution.

### 12.1. Tuning Workflow

1. Pick a problematic query or workload.
2. Measure baseline and save configuration.
3. Inspect query plan, indexes, cardinalities, and statistics.
4. Change one targeted group of factors with a clear hypothesis.
5. Re-run the exact same workload and dataset.
6. Measure performance, resources, and correctness.
7. Document gains, costs, and side effects.

PostgreSQL example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 501
ORDER BY created_at DESC, order_id DESC
LIMIT 25;
```

Inspect whether an index supporting the filter and sort lowers rows scanned and runtime. Never create indexes blindly for every slow query; indexes increase write cost, storage usage, and maintenance overhead.

### 12.2. Equal Tuning Budget

When comparing candidates, record:

- Engineering hours spent on each system.
- Number of tuning iterations.
- Configuration and schema changes made.
- Expertise level required.
- Performance achieved after tuning.
- Impact on write latency, storage, and backups.

A system requiring days of specialist tuning to hit SLAs versus one hitting them out of the box with simple configs can imply a major gap in operational cost.

### 12.3. Avoid Over-Tuning

If meeting a common use case requires elaborate workarounds, duplicate copies, or complex application logic, include that cost in the evaluation. Never over-optimize a rare query at the expense of core workload performance or safety.

## 13. Common Testing Mistakes

| Mistake | Why It Skews Results | Remediation |
|---|---|---|
| Dataset too small | Hides realistic indexing, cache, and storage behavior | Use multiple scales and growth forecasts |
| Uniformly distributed data | Misses hot keys and data skew | Preserve production-like distributions |
| Testing only one SELECT | Ignores transactions, writes, and reports | Use mixed workloads |
| Skipping result checks | Speed may come from broken business logic | Verify invariants and reconcile outputs |
| Measuring averages only | Masks tail latency | Record p50/p95/p99 |
| Running only a single pass | Results may reflect transient noise | Warm up and repeat multiple runs |
| Unequal hardware | Compares mismatched resource pools | Standardize or normalize budgets |
| Tuning one option more heavily | Results reflect unequal engineering effort | Track tuning hours and steps |
| Skipping backup/restore | Hides operational risks | Execute real restore tests |
| Counting license fees only | Ignores compute, storage, DR, and labor | Model full-horizon TCO |
| Skipping fault tests | Unknown failure behavior | Inject faults in safe environments |
| Changing criteria after seeing results | Introduces bias toward a favorite choice | Lock criteria and weights upfront |
| Not saving configs and datasets | Results cannot be reproduced | Version scenarios and datasets |
| Picking solely by total score | Can mask hard-gate failures | Separate mandatory gates from weighted scores |

## 14. Sample Test Plan

A concise PoC plan can follow these phases:

| Phase | Activities | Deliverables |
|---|---|---|
| 1. Preparation | Lock requirements, hard gates, dataset, and workload | Approved test plan |
| 2. Environment setup | Install both candidates, log configs and versions | Reproducible environments |
| 3. Functional checks | Schemas, CRUD, transactions, constraints | Verified business correctness |
| 4. Load testing | Ramp-up, steady-state, concurrency | Latency, throughput, error rates |
| 5. Operational testing | Backup/restore, failover, migrations | RPO/RTO and runbooks |
| 6. TCO and risks | Infra, licenses, staffing, integrations | Cost and risk estimates |
| 7. Evaluation | Scorecard, evidence, gaps | Conditional recommendation |

### 14.1. Stop Criteria

Halt or disqualify a candidate when it:

- Violates mandatory security or compliance requirements.
- Cannot protect business invariants.
- Misses SLAs after a reasonable tuning budget.
- Cannot recover within RPO/RTO.
- Hits technical limits unresolvable within project timelines.
- Exceeds budget TCO with no viable reduction path.

If data is missing or test environments are unrepresentative, mark outcomes as **insufficient evidence**, rather than passing or failing by assumption.

### 14.2. Decision Record

A decision record should include:

- Context and scope.
- Candidates evaluated.
- Hard gates and weights.
- Dataset, workload, configurations, and versions.
- Measured results with linked logs/reports.
- Scores and evidence confidence levels.
- Open risks, limits, and assumptions.
- Decision, approvers, and review triggers.
- Post-pilot or production rollout verification plan.

## 15. Pre-Decision Checklist

- [ ] Translated business requirements into hypotheses with measurable thresholds.
- [ ] Defined hard gates for correctness, security, and recovery.
- [ ] Dataset represents scale, distribution, skew, and record sizes.
- [ ] Test data is safely anonymized or synthesized.
- [ ] Candidates run against identical logical data and workloads.
- [ ] Workload covers reads, writes, transactions, reports, and background jobs.
- [ ] Concurrency and hot keys tested.
- [ ] Invariants verified and outcomes reconciled.
- [ ] Measured p50/p95/p99, throughput, error rates, and resource utilization.
- [ ] Repeated multiple runs with warm-up/cache states logged.
- [ ] Granted reasonable and comparable tuning time per option.
- [ ] Tested backup/restore, failover, and key migrations.
- [ ] Calculated compute, storage, network, licensing, DR, and staffing.
- [ ] Documented risks, limits, and unverified criteria.
- [ ] Locked scorecard before evaluation with designated decision owners.

## 16. Self-Check Exercises

### Exercise 1. Benchmarking a Single SELECT

A team benchmarks only a product-lookup-by-ID query and sees Option B is faster.

**Question:** Is this enough to choose Option B for a sales platform?

**Answer:** No. You need a representative workload covering reads, writes, multi-step transactions, reports, imports, and concurrency. Key lookups do not reflect those other requirements.

### Exercise 2. Dataset Too Small

A system expects 20 million orders, yet the PoC only uses 10,000 orders.

**Question:** Where can results become misleading?

**Answer:** Indexes and caches may fit entirely in RAM, making storage and query plans differ from real scale; skew and hot keys are also unsimulated. Test multiple scales near current and projected size.

### Exercise 3. Test Data

A team wants to copy the entire production database onto a laptop for benchmarking.

**Question:** What must happen first?

**Answer:** Never put personal data or production secrets into unprotected environments. Obtain approval, mask/anonymize data, or generate synthetic data preserving required distributions.

### Exercise 4. Fair Comparison

Option A uses proper indexes and a warm cache; Option B uses default configs and a cold cache.

**Question:** Can the results be compared directly?

**Answer:** No. Match resource conditions, warm-up/cache states, and tuning effort; also give each option schemas/indexes fitting its operational model.

### Exercise 5. Average Latency

Average latency is 50 ms, yet p99 is 3 seconds.

**Question:** What does this indicate?

**Answer:** Most requests are fast while a small subset is very slow. Inspect p95/p99, categorize queries, and identify root causes of tail latency.

### Exercise 6. Throughput and Errors

Option A achieves 2,000 requests/s with 5% timeouts; Option B achieves 1,500 requests/s with virtually zero errors.

**Question:** How should throughput be compared?

**Answer:** Compare successful transactions alongside error rates and latencies. Timed-out requests are not useful throughput; check SLAs and acceptable error budgets.

### Exercise 7. Inventory Hot Keys

A benchmark generates random products where each user updates a different SKU.

**Question:** Why is this insufficient for a store with bestselling items?

**Answer:** It fails to simulate hot-key contention. Run concurrent transactions reading/writing the same few SKUs to test locking, contention, and inventory invariants.

### Exercise 8. Correctness

One candidate is faster yet occasionally creates two payments on a retried request.

**Question:** Should performance scores compensate for this?

**Answer:** No if idempotency and correctness are mandatory. This is a hard gate; fix and retest before considering performance scores.

### Exercise 9. Backups

Backup jobs report `SUCCESS`, yet no restore has ever been attempted.

**Question:** Can we conclude RTO is met?

**Answer:** No. Restore into a test environment, measure duration, and verify data, schemas, permissions, and application operation.

### Exercise 10. Tuning

A query is slow so the team adds an index. Read latency drops while write latency climbs.

**Question:** How should this change be evaluated?

**Answer:** Re-measure the mixed workload and storage/write costs. Indexes help reads at the cost of write overhead and maintenance; decide based on real business proportions.

### Exercise 11. Scorecard

A candidate scores highest overall yet fails a mandatory data encryption requirement.

**Question:** Should that candidate be chosen?

**Answer:** No. Mandatory requirements are hard gates that cannot be overridden by scores on other criteria.

### Exercise 12. Multiple Choice

Which statement best describes a trustworthy evaluation test?

A. Run one prominent query on a small dataset and pick the fastest system.

B. Use representative data and workloads, verify correctness, measure multiple metrics fairly, repeat runs, and document limits.

C. Use default configurations for all systems and forbid tuning.

D. Choose the cheapest license if read benchmarks look fast.

**Answer:** **B**. A ignores workload and scale; C is unfair when defaults are unsuited; D ignores TCO, correctness, and operations.

## 17. Summary

Testing with representative data and real-world usage scenarios turns technology selection into an evidence-based decision. A PoC or benchmark holds value only when datasets, workloads, criteria, and measurement conditions reflect what the system will truly do.

- **Start from business requirements:** select critical flows, write hypotheses, and set measurable thresholds before running tests.
- **Data must be representative:** preserve scale, distribution, skew, hot keys, sizes, and relationships; protect real data via masking or synthesis.
- **Workloads must be diverse:** test reads, writes, transactions, reports, imports, concurrency, and background tasks.
- **Compare fairly:** matching resource budgets, matching logical data, matching workloads, comparable tuning effort, and documented cache states.
- **Measure across dimensions:** p50/p95/p99, successful throughput, errors, resources, scalability, recovery, and total cost.
- **Verify correctness:** invariants, constraints, retries, transactions, and reconciliation must pass before weighing performance.
- **Never skip operations:** restores, failovers, migrations, security, and team administration skills are all part of the choice.
- **Record evidence and gaps:** scorecards aid decisions, yet never replace hard gates or sign-off accountability.

The right solution meets business requirements and bounds risks under expected data, load, and operational conditions. Methodical testing lets the team verify that before committing major investment and placing critical data into production.
