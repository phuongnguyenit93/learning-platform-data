# Designing Hypotheses and Changing One Factor per Experiment

Database performance optimization is an evidence-driven verification process. A change is worth keeping only when we can explain the problem being addressed, predict its impact, measure the results under comparable conditions, and confirm that the system still returns correct data. Designing hypotheses and changing a single factor per experiment helps isolate the impact of one adjustment from the effects of load, data, cache, environment, and other changes.

This lesson belongs to the **Measurement Methods** chapter of the **DATABASE_PERFORMANCE** module. The module teaches database performance optimization based on measuring load, execution plans, statistics, and data access mechanisms; related topics include index design, SQL tuning, identifying transaction contention, I/O bottlenecks, memory, and post-change verification. Therefore, every experiment in this lesson should connect a technical change to the database's internal mechanics and metrics reflecting both performance and cost.

## 1. Why Do You Need a Hypothesis Before Making Changes?

When a query is slow, there are many possible interventions: adding an index, rewriting the SQL statement, changing the join order, increasing memory, increasing connection counts, or adjusting concurrency. If you apply multiple changes at once and see the query run faster, you do not know which change produced the improvement, which had no effect, and which introduced other costs.

A good hypothesis helps answer the following before testing:

- **What is the observed problem?** For example, p95 latency of a read query increased, physical reads are high, or many sessions are waiting on the same lock.
- **What is the likely root cause?** For example, the query must scan many rows due to the lack of an index matching its filter predicates.
- **Which factor will we change?** For example, adding an index with column ordering aligned with the filter conditions and sort order.
- **What mechanism is expected to produce the impact?** The optimizer can use the index to locate a smaller set of rows, reducing the number of pages read.
- **What outcome confirms or refutes the hypothesis?** For example, rows/pages read decrease and p95 improves under the same workload, while write overhead and index size remain acceptable.

A hypothesis is not a guarantee that the change will succeed. It is a testable prediction with criteria to accept, reject, or request additional data. If the outcome does not match the prediction, we learn something about the system instead of guessing the cause after the fact.

## 2. Distinguishing Hypotheses, Variables, and Outcomes

A performance experiment consists of the following components:

| Component | Meaning | Database Example |
|---|---|---|
| Problem | Phenomenon to solve, described with metrics | Order lookup query p95 is 900 ms at peak load |
| Root-cause hypothesis | Mechanism that may explain the phenomenon | Filter conditions cause the query to read too many rows |
| Independent variable | Factor actively modified | Adding an index for filter and sort columns |
| Dependent variable | Measured outcomes used for evaluation | p95, rows read, page reads, CPU per query |
| Control variables | Conditions kept stable for comparison | Data, query statement, parameters, load rate, DB version |
| Decision criteria | Conditions for drawing a conclusion | p95 drops and write/storage overhead stays within allowed limits |

The **independent variable** is the factor we intentionally change. **Dependent variables** are the outcomes that may be affected by that change. **Control variables** are conditions that must be fixed or recorded to avoid confounding results. In real experiments, not every factor can be held strictly constant; in such cases, measure, record, and include any differences in the limitations of the conclusion.

For example, if you want to evaluate the impact of an index, the independent variable is the presence or absence of the index. Measurable outcomes include execution time, rows read, pages read, CPU, and latency percentiles. Conditions such as data, SQL statement, parameters, concurrency level, server configuration, and cache state must be equivalent between the two runs.

## 3. Writing a Testable Hypothesis

A useful hypothesis must be specific, grounded in a plausible mechanism, and falsifiable. You can use this template:

> Under **[condition/workload]**, if we change **[one factor]**, then **[metric/outcome]** will change in **[expected direction and magnitude]**, because **[technical mechanism]**. We accept the result if **[performance criteria]** are achieved and **[correctness/cost boundaries]** continue to be met.

Example:

> For the query looking up orders by `customer_id` and sorting by `created_at`, if we add a composite index on these two columns, the number of rows read and p95 latency will decrease because the database can locate matching rows and read them in index order. We accept the change if p95 drops noticeably under a representative workload, query results remain unchanged, and write times and index size stay within budget.

This hypothesis can be tested by running the same query on the same data before and after adding the index, collecting execution plans and read metrics. It can also be refuted: the optimizer might not choose the index, rows read might not decrease, the query might be bottlenecked by other I/O, or write overhead might increase excessively.

Avoid vague hypotheses like "adding an index will make the database faster" or "increasing memory will improve performance." They fail to specify which workload, which metrics, which mechanism, and which criteria determine success.

### 3.1. Defining Scope and Applicability Conditions

A change can help one query while slowing down the overall workload. Therefore, the hypothesis must define the measurement scope:

- A specific SQL statement or an entire group of queries?
- Read-only load or mixed read/write load?
- Hot data in cache or data larger than memory?
- Normal load, peak load, or ramping concurrency?
- A single server, one shard, or the entire cluster?

The clearer the scope, the more accurate the conclusion. If an experiment only runs a single isolated query, you cannot infer that overall system throughput will also increase. If a change only takes effect when data exceeds cache size, a test on a small dataset is insufficient to validate the hypothesis.

## 4. The One-Factor-at-a-Time Principle

In the one-factor-at-a-time method, relevant conditions are held steady while only one primary factor is deliberately changed. Once measurement is complete, results are compared against the baseline.

For example, to evaluate adding an index:

1. Measure the query without the new index.
2. Record the execution plan, duration, rows/pages read, CPU, and related metrics.
3. Create exactly the single index stated in the hypothesis.
4. Re-run the exact same query with the same parameters and load conditions.
5. Re-measure the same set of metrics and inspect the execution plan.
6. Compare both read benefits and write overhead, storage size, and index maintenance time.

If you simultaneously add an index, rewrite the SQL, increase memory, and modify the connection pool, the results can no longer tell you which factor caused the effect. Therefore, separate them into distinct experiments with their own hypotheses and baselines.

"One factor" here refers to a clearly defined technical change. For instance, creating a two-column composite index counts as one index structure change, whereas simultaneously modifying the SQL query and cache settings should be avoided. If a change necessarily requires multiple interdependent steps for the system to function, clearly document the entire change package as a single intervention and restrict conclusions to that package's scope.

### 4.1. Conditions to Keep Stable

Common confounding factors in database experiments include:

| Factor | How to Control or Record |
|---|---|
| Data | Use the same snapshot or an equivalent data copy; record table sizes and data distribution |
| Query | Keep SQL, parameters, data types, and invocation method unchanged |
| Load | Keep arrival rate, read/write ratio, client count, and duration equivalent |
| Cache | Clearly specify warm or cold cache testing; apply the same procedure across runs |
| Environment | Keep DB version, configuration, hardware, and resource limits equivalent |
| Background state | Record backups, vacuum, checkpoints, maintenance jobs, and other workloads |
| Timing | Avoid comparing two periods with different background loads; record run timestamps |
| Correctness | Compare row counts, returned values, and business invariants |

It is not always possible to freeze the entire system. If production workloads keep shifting, use a test environment with representative data and configuration, or interleave runs closely enough in time to minimize load trend effects. Record any differences that might alter results.

### 4.2. Test Ordering and Cache State

The first run may be slow due to populating the cache, compiling queries, initializing connections, or generating statistics. If you always run configuration A first and configuration B second, B may benefit from a warm cache. When appropriate, run a separate warm-up phase, repeat multiple rounds, and alternate A/B test order to reduce ordering bias.

Do not arbitrarily flush caches on a live user-facing system. If the goal is to measure a cold cache, do so in a controlled environment and describe exactly how that state was created. If the goal is to simulate everyday operation, use a consistent warm-up procedure and measure once the workload reaches steady state.

## 5. Establishing a Baseline Before Intervening

A baseline is the measurement result before a change, serving as the benchmark for comparison. A valuable baseline must describe the workload and run conditions, not just a single timing number.

Before an experiment, record at minimum:

- Business goal and the query or workload to improve.
- SQL statement, representative parameters, expected row counts, and data sizes.
- Request rate, concurrency level, read/write ratio, and measurement duration.
- Execution plan and key query statistics.
- Execution time, p50/p95/p99 if sample size permits, throughput, and error rate.
- CPU, memory, cache, storage reads/writes, wait events, locks, and relevant connections.
- DB configuration, software versions, and background tasks during the measurement window.

Choose metrics according to the hypothesis. If you suspect a query reads too many pages, logical/physical reads and processed rows matter more than an overall CPU number. If you suspect lock contention, lock wait time and blocking transactions matter more than the throughput of a single query running alone.

### 5.1. Using Multiple Metrics to Avoid Wrong Conclusions

Do not decide solely on average duration. Combine perspectives:

- **Latency:** execution time and p50/p95/p99 to see both typical experience and the slow tail.
- **Throughput:** queries or transactions completed per second.
- **Work performed:** rows read, pages read, table accesses, sorts, or disk spills.
- **Resources:** CPU, memory, I/O, cache, and wait time.
- **Side effects:** write latency, index size, deadlocks, errors, timeouts, and maintenance cost.

A query that runs faster in isolation can reduce overall throughput if it consumes excessive memory or increases contention. An index can reduce read latency while slowing down writes. Evaluation must cover both affected workloads and operational limits.

### 5.2. Ensuring Measurement Reliability

Repeat the experiment to observe natural variance. The required number of runs depends on noise level, duration, and the magnitude of difference you need to detect. For short workloads, a few runs may not suffice to distinguish real improvement from random jitter. For long-running loads, measure long enough for important checkpoint, cleanup, or background task cycles to appear.

Record sample counts, measurement duration, and aggregation methods. When analyzing percentiles, ensure enough requests so p95/p99 are meaningful; do not infer tail behavior from a tiny sample set. If results fluctuate widely across runs, investigate the source of variance before concluding.

## 6. Practical Example: Testing an Index Addition Hypothesis

Suppose an order search screen frequently filters by customer and displays the newest orders first. Illustrative query:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC
LIMIT 50;
```

The current plan shows the DBMS reading many rows from the table and then sorting to return 50 results. We hypothesize that a composite index aligned with the filter condition and sort order will reduce the amount of data read.

**Experiment design:**

| Component | Setup |
|---|---|
| Problem | Query has high p95 and reads many rows relative to 50 returned rows |
| Hypothesis | An index on `(customer_id, created_at)` helps locate and read orders in the required order |
| Changed factor | Add only the chosen composite index |
| Held conditions | Data, SQL, parameters, load rate, client count, and DB configuration |
| Primary metrics | p95, execution time, rows/pages read, sort count |
| Guardrail metrics | Order write latency, index size, write throughput, and result correctness |
| Decision criteria | Repeatable read improvement, unchanged results, and acceptable write/storage overhead |

Execute in sequence:

1. Run the query across representative parameter sets before creating the index; save plans and metrics.
2. Run the workload long enough to measure latency distribution, not just a single execution.
3. Create the index in a test environment using the syntax of the DBMS in use.
4. Wait for the DBMS to finish building the index and update necessary statistics per operational procedures.
5. Re-run the exact same workload with the same data and cache initialization method.
6. Compare plans, read volume, sorts, p95/p99, and throughput.
7. Measure the write workload as well to determine index maintenance cost.
8. Verify query outputs before/after to ensure neither the returned row set nor business-required ordering changed.

If read metrics improve but the write workload exceeds limits, the hypothesis of overall net benefit is not accepted as-is. You may need to re-evaluate the index design or workload scope. If the plan does not use the new index, inspect statistics, selectivity, data types, column order, and optimizer cost estimates before drawing conclusions.

## 7. Practical Example: Testing an SQL Change

A query applies a function on a filter column, making it difficult for an existing index to be used as intended. We want to test rewriting the condition to preserve meaning while enabling range lookups.

In this experiment, the independent variable is how the SQL condition is expressed. Keep indexes, data, parameters, load level, and configuration unchanged. Measure the execution plan, rows read, duration, and returned results for both versions.

Do not change both the SQL and the index at the same time. Doing so makes it impossible to tell whether the improvement came from the new expression or the index structure. Also check semantics: `NULL` handling, time zones, collation, timestamp precision, and range boundaries can cause a rewritten SQL statement to return a different result set.

An SQL change is valid only when it both improves the chosen metrics and preserves exact business results across edge cases. If speed increases but results are wrong, the experiment fails.

## 8. Practical Example: Testing Transaction Contention

Suppose multiple sessions concurrently update an aggregate record. One hypothesis could be that long transaction hold times force other sessions to wait on locks. An experiment might change only transaction scope to shorten lock hold time, while keeping business ordering and request volume unchanged.

Measure transaction duration, lock wait time, blocked session count, deadlocks, throughput, and p95/p99 latency. Simultaneously verify atomicity and business consistency: shortening a transaction by moving operations outside the transaction can expose intermediate states or leave updated data inconsistent.

Do not simultaneously change isolation level, update ordering, and connection count. Each of these alters concurrency mechanics differently and requires its own hypothesis. If multiple adjustments must be combined to guarantee correctness, explicitly record them as an interdependent change package and design measurements for the entire package.

## 9. Reading Results and Making Decisions

After running the experiment, compare results against the predefined hypothesis and criteria. There are four common outcomes:

| Outcome | Interpretation | Next Action |
|---|---|---|
| Primary metrics improve, guardrail metrics pass | Hypothesis is supported within the tested scope | Save configuration, document results, and plan controlled rollout |
| Primary metrics unchanged | Change did not act as predicted or measurement lacked sensitivity | Inspect plan, mechanism, data quality, and measurement reliability |
| Primary metrics degrade | Hypothesis is refuted or significant side effects occurred | Restore prior state, analyze root cause, and document lessons learned |
| Helps one workload but harms another | Impact depends on workload type | Evaluate workload weights and service targets before deciding |

Do not cherry-pick the most favorable run out of several trials and ignore the rest. Report the number of runs, variance, and anomalies. If results are inconsistent, record them as insufficient evidence rather than claiming success.

### 9.1. Distinguishing Correlation from Causation

Two metrics changing together does not prove one caused the other. For instance, p95 dropping after adding an index may coincide with a drop in background load. To strengthen confidence in causation:

- Explicitly specify one intervention factor.
- Hold or measure other important conditions.
- Repeat under the same workload and equivalent environment.
- Observe intermediate mechanisms predicted by the hypothesis, such as pages read or wait states.
- Check impacts on related workloads and over a sufficiently long window.

When possible, use a test environment or appropriate control group for comparison. Do not deploy risky data experiments on a production system solely to create a control group.

### 9.2. When Factors Interact

The one-factor-at-a-time method is easy to explain and well suited for many initial investigations, but it has a limitation: it can miss interactions between two factors. For example, an index may only take effect when the query is rewritten to use a compatible predicate; or increasing memory may only help when the workload has sufficient data locality.

Once individual factors are understood, if interaction is suspected, you can design a controlled multi-factor experiment, such as a matrix of configuration combinations. In that case, explicitly label it as a different experimental design, define combinations and analysis methods in advance, and never silently change multiple factors in one run while calling it a single-factor test.

## 10. Documenting Experiments for Reproducibility

An experiment must leave enough detail for someone else to reproduce and evaluate it. You can use the following template for each trial:

```text
Experiment ID:
Date/time and executor:
Business objective:
Problem and baseline metrics:
Workload, data, and parameters:
Root-cause hypothesis:
Single factor changed:
Expected mechanism:
Controlled conditions and known differences:
DB version, configuration, and environment:
Run count, warm-up, and measurement duration:
Primary metrics and success criteria:
Guardrail metrics / side effects:
Before and after results:
Execution plan and relevant statistics:
Conclusion: supported / refuted / insufficient evidence:
Decision and rollback procedure:
Measurement limitations:
```

Save both the configuration and test queries, but avoid writing sensitive data or personally identifiable information into unprotected reports. For workloads with sensitive parameters, save anonymized parameter sets that still preserve the distribution characteristics needed for testing.

## 11. Safety When Running Experiments

Database experiments can generate load, consume storage, hold locks, or alter data structures. Before executing, understand the blast radius and recovery steps:

- Prefer a test environment with representative data and equivalent configuration.
- For creating/dropping indexes or schema changes, assess storage space, build duration, locking, and impact on active workloads.
- Do not use sensitive production data where unauthorized; follow data copying and anonymization procedures.
- Define how to stop the experiment, roll back, or restore configuration before starting.
- Do not run load tests exceeding agreed limits on a live user-facing system.
- After the change, verify data correctness and monitor guardrail metrics before expanding scope.

A rollback plan is part of experimental design. If you cannot determine how to return to a stable state, reassess scope and risk before executing.

## 12. Common Mistakes

- **No baseline:** impossible to tell how much better post-change results are or whether a real difference exists.
- **Unmeasurable hypothesis:** vague claims allow success criteria to shift after seeing the results.
- **Changing multiple factors at once:** cannot isolate the cause of improvement or degradation.
- **Ignoring confounding variables:** differing caches, background load, data, or parameters make comparisons unfair.
- **Running once and concluding:** random jitter or warm-up effects can dominate the outcome.
- **Measuring only the target query:** misses write overhead, memory, locks, or other impacted workloads.
- **Looking only at average time:** p95/p99 tails may worsen even when the average improves.
- **Skipping correctness checks:** a faster query that returns different data is not a valid optimization.
- **Not saving the test procedure:** results cannot be reproduced or compared in future changes.
- **No rollback plan:** a failed experiment can prolong an incident or leave an unstable configuration behind.

## 13. Self-Check Exercises

### Exercise 1: Writing a Hypothesis for a Slow Query

A query filters by `account_id`, sorts by timestamp, and returns 20 records. The execution plan shows the DBMS reading hundreds of thousands of rows before returning results.

**Task:** Write a hypothesis for adding an index. State the changed factor, expected mechanism, primary metrics, and at least two guardrail metrics.

**Suggested answer:** The hypothesis can predict that an index aligned with the filter condition and sort order will reduce rows/pages read and p95 latency. Change only the index; keep SQL, data, parameters, and workload steady. Guardrail metrics can include write latency and index storage size. Verify that the plan uses the index and query results remain unchanged.

### Exercise 2: Detecting an Experiment with Confounding Variables

A test team adds an index and increases memory at the same time. The post-change run uses a larger dataset, but runs during lower background load hours. p95 drops by 35%.

**Question:** Can we conclude that the index reduced p95 by 35%? How should the experiment be redesigned?

**Suggested answer:** No conclusion can be drawn because multiple factors changed. Split into separate experiments for the index and memory; use the same data snapshot, workload, parameters, and cache conditions; record background load; repeat multiple rounds and compare the same set of metrics.

### Exercise 3: Evaluating Benefits and Costs

After adding an index, read query p95 drops by 40%, but write latency increases by 18% and storage consumption rises significantly.

**Question:** Should we keep the index immediately?

**Suggested answer:** We must weigh the read/write ratio, SLOs, storage budget, and operational costs. The experiment showed read benefits, but that is insufficient for an overall decision if write or storage costs exceed limits. Measure a representative mixed workload and define acceptance criteria before deploying.

### Pre-Conclusion Checklist for an Experiment

- [ ] Problem is described with concrete baseline metrics and workload.
- [ ] Hypothesis clearly states the mechanism, changed variable, and expected outcome.
- [ ] Each experiment changes only one primary factor.
- [ ] Data, parameters, load, cache, and environment are kept equivalent or differences are recorded.
- [ ] Primary and guardrail metrics are defined in advance.
- [ ] Sufficient runs and samples are collected to evaluate variance.
- [ ] Execution plans, statistics, and wait states are inspected where appropriate.
- [ ] Query results and business invariants are verified.
- [ ] Write cost, memory, I/O, storage, and related workloads are evaluated.
- [ ] Conclusion clearly states scope, limitations, and rollback steps.

Clear hypothesis design and single-factor changes turn performance optimization into a repeatable learning process. When every adjustment has an expected mechanism, a baseline, controlled conditions, and decision criteria, teams can explain why a change works, spot when it causes side effects, and build optimization decisions on solid evidence.
