# Self-Assessment Through Clear Specifications, Accurate Results, and Execution Metrics

## Objectives

This lesson provides a self-assessment framework for declarative system designs. You will trace a specification from requirement description through engine execution to verifiable outcomes.

After this lesson, you will be able to:

- Assess whether a specification clearly states goals, inputs, rules, and limits.
- Distinguish semantic correctness from a single passing sample run.
- Identify assumptions regarding nulls, duplicates, ordering, precision, time, and errors.
- Cross-check specifications against results using examples, invariants, properties, and reference models.
- Read execution plans and explain engine decisions.
- Evaluate performance using baseline measurements and representative workloads.
- Identify trade-offs across clarity, optimizability, latency, resources, and consistency.
- Audit side effects, transactions, retries, idempotency, and access control.
- Assemble an evidence-backed review packet and scorecard for peer verification.

## 1. What Is Declarative Design Self-Assessment?

In declarative programming, authors describe desired results, rules, or states; the engine decides execution strategy. Consequently, review cannot stop at "does the code run?". You must assess the specification, semantics, how the engine executes it, and evidence proving results satisfy requirements.

A design can have clean syntax yet lack null or duplicate definitions. A query can pass one example yet fail on duplicate rows. An optimizer can cut latency while altering outer-join semantics. A reconciler can reach desired state on its first run yet trigger repeated mutations on subsequent runs.

Good self-assessment answers three questions:

1. **Is the specification clear?** Do others understand the exact same goal, inputs, rules, and limits?
2. **Are the results correct?** Is there evidence the engine preserves semantics across normal data, edge cases, and failures?
3. **Is execution suitable?** Do metrics prove the system meets latency, throughput, resource, stability, and side-effect requirements?

~~~text
Requirement
    |
    v
Clear declarative specification
    |
    v
Semantic contract
    |
    v
Engine plan and execution
    |
    v
Observable result
    |
    v
Evidence-based review
~~~

Do not conflate these three questions. A query can be correct yet far too slow. A query can be very fast yet return wrong results. A specification can be crystal clear yet lack side-effect controls.

## 2. Preparing a Review Packet

Before self-assessing, assemble enough information for others to understand and verify the design.

| Component | Required Content | Why Needed |
|---|---|---|
| Problem statement | Problem and affected users | Clarifies the goal |
| Specification | SQL, DSL, rules, pipeline, or desired state | Shows exactly what is requested |
| Semantic contract | Nulls, duplicates, ordering, time, precision, errors | Prevents differing interpretations |
| Data contract | Schemas, keys, versions, data sources | Establishes input meaning and quality |
| Test evidence | Examples, boundaries, properties, regressions | Proves correctness |
| Execution evidence | Plans, operator metrics, solver status, reconcile diffs | Shows what the engine did |
| Performance evidence | Baselines, latency, throughput, CPU, memory, I/O | Evaluates cost |
| Operational evidence | Logs, metrics, traces, alerts, cancellation | Evaluates operability |
| Risks and trade-offs | Side effects, consistency, security, limits | Clarifies residual risk |

The review packet should identify specification, schema, and application build versions alongside the dataset used for measurements. If benchmark runs use different snapshots, comparisons are no longer fair.

### 2.1. State the Evaluation Scope

A review must state whether it covers:

- A single query or an entire pipeline.
- One tenant or multi-tenant workloads.
- One database type or multiple backends.
- Small, medium, or production-scale data.
- Sequential or parallel mode.
- A one-off reconciliation or continuous operation.
- One schema version or multiple compatible versions.

Never conclude a system is "fast enough" or "correct" without stating scope and evaluation conditions.

## 3. Evaluating Specification Clarity

A clear specification states which data is processed, which outputs are produced, and which conditions accept a record.

Verify the following sections:

- **Goal:** business question or target state.
- **Inputs:** sources, schemas, data types, versions, and access rights.
- **Predicates/rules:** filtering conditions or constraints.
- **Outputs:** fields, types, cardinality, and interpretation.
- **Boundaries:** time ranges, min/max, and boundary rules.
- **Null/missing:** how missing values are interpreted.
- **Duplicates:** whether repeated data is kept, removed, or merged.
- **Ordering:** whether ordering is part of the contract.
- **Failures:** handling of syntax errors, bad data, timeouts, or dependency failures.
- **Side effects:** whether data is written, messages sent, or resources changed.
- **Resource bounds:** limits on data volume, time, memory, and concurrency.

### 3.1. Avoid Vague Descriptors

Phrases like "recent", "latest", "eligible", "early", "valid", or "desired state" must be defined via testable rules.

For instance, "recent payments" is too vague. Specify the reference timestamp, timezone, half-open or closed interval, and which timestamp field represents payment time.

### 3.2. Distinguish Goal Descriptions from Execution Mechanics

A declarative specification need not prescribe physical steps, yet must specify semantics. For example, a query can let the optimizer pick the join algorithm, but must specify join type, predicates, and whether duplicates are preserved.

Do not force query authors to dictate hash join vs. nested-loop join when that belongs to the optimizer. Do save plans and metrics to inspect what the engine chose.

## 4. Define Semantics Before Reviewing Results

Identical statements can produce different outcomes if the data contract is unclear.

### 4.1. Null and Missing

In SQL, `NULL` participates in three-valued logic: expressions evaluate to `TRUE`, `FALSE`, or `UNKNOWN`. In JSON, an omitted field and an explicit `null` field can mean different things. In Java, `Optional`, `null`, and default values also carry distinct semantics.

Reviews must ask:

- What do predicates evaluate to with `NULL`?
- Do missing fields receive defaults?
- Does `NULL` equal `NULL`?
- Do aggregates skip `NULL`?
- Can a nullable field be used as a join key?

### 4.2. Duplicates and Multiplicity

SQL usually uses bag semantics. Two identical rows can appear twice without `DISTINCT`. Java collections can be `List`, `Set`, or other structures with differing semantics.

Do not compare results as a `Set` when the contract requires preserving multiplicity. Nor add `DISTINCT` just to make tests pass.

### 4.3. Ordering

Without `ORDER BY`, row order is unguaranteed. When Java Stream runs on unordered or parallel sources, encounter order may not be preserved as expected.

If order matters, put sort keys and tie-breakers into the specification. If order does not matter, tests should compare using appropriate set or multiset semantics.

### 4.4. Precision and Rounding

Money, rates, and arithmetic must specify:

- Data types.
- Scale/precision.
- Rounding modes.
- When rounding occurs.
- Overflow handling.
- Units and currencies.

Do not check only sample outputs. Include boundary tests near thresholds and mixed-scale cases.

### 4.5. Time and Timezones

Time specifications must clarify event time, processing time, or ingestion time; whether timestamps carry timezones; and how window boundaries and daylight saving time are handled.

Reviews must verify `Clock`/`ZoneId` injection when logic depends on the current date instead of reading machine local time.

## 5. Example: Reviewing an SQL Specification

Suppose the requirement is summing captured payments per customer and currency within a time window.

A specification with clear semantics:

~~~sql
SELECT
    customer_id,
    currency,
    SUM(amount) AS captured_total
FROM payments
WHERE status = 'CAPTURED'
  AND captured_at >= :from_instant
  AND captured_at < :to_instant
GROUP BY customer_id, currency
ORDER BY customer_id ASC, currency ASC;
~~~

Reviews must confirm:

- `captured_at` represents payment capture time per contract.
- `from_instant` and `to_instant` are `Instant`s or timezone-aware timestamps.
- The time interval is half-open `[from, to)`.
- `amount` uses an appropriate decimal type.
- Currencies are grouped separately rather than summed together.
- Duplicate payments are handled by event/payment ID at the source or per contract.
- What `CAPTURED` status means if a payment is later refunded or charged back.
- Output ordering is defined via `ORDER BY`.
- Indexes/partitions align with `status` and `captured_at`.
- Snapshots/isolation provide sufficient consistency for the report.

### 5.1. Questions to Answer

**Does the query drop boundary data?** Test events at exact `from_instant` and `to_instant`. Under half-open intervals, `from` is included and `to` is excluded.

**What if a payment appears twice?** With duplicates at the source, `SUM` adds both. Deduplicate per source semantics or ensure source uniqueness.

**Can currencies mix?** The query groups by `currency`, avoiding mixed units. If currency conversion is required, specify exchange rates, rate sources, and effective timestamps.

**Does the plan scan too many partitions?** Inspect `EXPLAIN`/plans and actual rows scanned on representative datasets.

## 6. Example: Reviewing a Java Stream Pipeline

A Java pipeline expressing filtering and aggregation:

~~~java
Map<CustomerCurrency, BigDecimal> totals =
    payments.stream()
        .filter(p -> p.status() == PaymentStatus.CAPTURED)
        .filter(p -> !p.capturedAt().isBefore(from))
        .filter(p -> p.capturedAt().isBefore(to))
        .collect(Collectors.groupingBy(
            p -> new CustomerCurrency(
                p.customerId(),
                p.currency()
            ),
            Collectors.reducing(
                BigDecimal.ZERO,
                Payment::amount,
                BigDecimal::add
            )
        ));
~~~

Reviews must check:

- Predicates use exact timestamps and boundaries.
- `PaymentStatus.CAPTURED` matches SQL query semantics.
- Null policies for `capturedAt`, `amount`, `customerId`, and `currency` are explicit.
- Grouping keys include both customer and currency.
- `BigDecimal` is used for money.
- Whether the source collection can mutate while streaming.
- Whether lambdas contain side effects.
- Whether collection size fits in memory.

### 6.1. Sequential vs. Parallel

Do not switch to parallel streams merely because data is large. Check:

- Does the source split efficiently?
- Does the collector combine correctly?
- Are processing functions pure and thread-safe?
- Does encounter order matter?
- Is CPU the bottleneck?
- Does parallelism contend on the common `ForkJoinPool` with other workloads?

For `BigDecimal` addition, numerical addition is associative, yet if scale and rounding are applied per step, check semantics. Misused shared mutable accumulators under parallel execution can cause races.

## 7. Example: Reviewing Constraints and Desired State

A shift assignment problem can be specified as:

~~~text
Variables:
  shiftA, shiftB, shiftC

Domains:
  each shift is assigned to one available worker

Constraints:
  each shift has exactly one worker
  a worker cannot cover overlapping shifts
  every worker stays within weekly hour limit
  required skills must be present
~~~

Reviews must ask more than whether the solver returns an assignment. Verify:

- Are domains complete and finite?
- Are all business constraints modeled?
- Does the returned assignment satisfy every constraint?
- Did the solver return `SAT`, `UNSAT`, `UNKNOWN`, or `TIMEOUT`?
- If optimizing, was optimality proven or is it only an incumbent solution?
- Are time and memory within budgets?
- Is the model reproducible via seed and solver version?

For desired-state documents:

~~~yaml
service:
  replicas: 3
  image: registry.example/app@sha256:...
  resources:
    cpu: "500m"
    memory: "512Mi"
~~~

Reviews must clarify whether desired state is unambiguous, resource ownership, controller convergence, change safety, and idempotency on subsequent reconciliations.

Never treat one successful apply as sufficient proof. Observe actual state after reconciliation and verify drift on the next cycle.

## 8. Verifying Correctness with Layered Evidence

No single test type proves full semantics.

| Evidence | Question Answered |
|---|---|
| Example-based test | Is a specific scenario right? |
| Boundary test | Are boundaries right? |
| Property-based test | Do invariants hold across many inputs? |
| Metamorphic test | Do equivalent transformations preserve results? |
| Differential test | Do different backends agree on semantics? |
| Integration test | Do real engines and dependencies interact properly? |
| Regression test | Do fixed bugs stay fixed? |
| Production observation | Does live behavior match test assumptions? |

### 8.1. Reference Models

A reference model is a simple, independent implementation computing expected results on small or medium datasets.

For example, a query engine can be compared against a straightforward Java loop. A constraint solver can be compared against brute force on small domains. An optimizer can compare plans before and after optimization.

The reference model must be independent enough not to share the same logic bugs as the implementation under test.

### 8.2. Invariants

Invariants are conditions that must always hold:

- Every output row satisfies the predicates.
- Sum of counts across tumbling windows equals accepted events, absent deduplication/drops.
- Every solution satisfies all constraints.
- Once desired state is reached, subsequent reconciliations are no-ops.
- Validation produces no side effects.
- Unowned resources remain untouched.

Invariants need clear assumptions. Never claim "all replays match" if the pipeline depends on processing time or changing external services.

### 8.3. Checking Failure Semantics

Reviews must inspect error paths:

- Malformed input schemas.
- Dependency timeouts.
- Cancellation.
- Partial results.
- Solver `UNKNOWN`.
- Database constraint violations.
- Retries and duplicates.
- Checkpoint restores.
- Authorization failures.

Systems must never turn timeouts into empty results or partial results into complete results.

## 9. Reading Execution Plans and Engine Behavior

Declarative specifications usually do not pin physical execution. Reviews must verify which plan the engine chose and whether it suits the data.

### 9.1. Query Engines

Cross-check:

- Logical plan against query semantics.
- Physical plan: scans, joins, sorts, aggregates.
- Estimated rows against actual rows.
- Predicate pushdown and partition pruning.
- Memory grants, spills, and temporary I/O.
- Index access and rows scanned.
- Parallel workers and data skew.

If estimates diverge wildly from actuals, the optimizer may pick unsuitable join orders or algorithms. Investigate statistics, cardinality, or parameter distributions.

### 9.2. Java Streams

Cross-check:

- Are intermediate operations lazy?
- Which terminal operation triggers the pipeline?
- Are intermediate collections materialized?
- Do stateful operations like `sorted`/`distinct` retain large state?
- Are parallel collectors semantically sound?
- Do lambdas have side effects?
- Does the source split efficiently?

Never conclude a pipeline is optimal from a single short run on tiny data.

### 9.3. Constraint Solvers

Cross-check:

- Variable counts, domains, and constraints.
- Propagation and branching.
- Conflicts or nodes explored if reported by the solver.
- Termination reason.
- Incumbent value and optimality gap for optimization problems.
- Peak memory and wall-clock time.
- Seed, strategy, and solver version.

A model that solves quickly on tiny data may time out as domains grow. Benchmark at representative scale and structure.

### 9.4. Desired-State Engines

Cross-check:

- Desired revision and actual generation.
- Diffs and action plans.
- Resource ownership.
- Dependency readiness.
- Retry counts.
- Reconciliation duration.
- Drift after applying.
- Behavior on the subsequent reconciliation.

Reviews must verify final state convergence, not merely that the controller sent API requests.

## 10. Evaluating with Execution Metrics

Performance conclusions must rest on reproducible measurements.

Common metrics:

| Group | Metrics |
|---|---|
| Latency | p50, p95, p99, max |
| Throughput | Requests/second, rows/second, events/second |
| CPU | CPU time, utilization |
| Memory | Heap, peak RSS, allocation rate |
| I/O | Bytes read/written, disk spill, network |
| Database | Rows scanned, rows returned, connections, lock waits |
| Solver | Variables, branches, conflicts, time to first solution |
| Stream | Lag, watermark delay, state size, backpressure |
| Reconciler | Reconcile duration, drift count, retry count |
| Reliability | Error rate, timeout rate, cancellation completion |

### 10.1. Baselines and Targets

Before measuring, establish baselines and targets:

- Baseline is the current version or reference implementation.
- Target is the agreed latency/throughput/resource requirement.
- Dataset is versioned or snapshotted.
- Environment and runtime are recorded.
- Warmup and iteration counts are defined.
- Outliers are retained or handled under a documented method.

Never compare a warm run against a cold run and claim improvement.

### 10.2. Use Percentiles, Not Just Averages

Averages can hide a subset of very slow requests. For interactive APIs, p95 and p99 usually matter more than the mean.

Example:

| Version | p50 | p95 | p99 | Throughput |
|---|---:|---:|---:|---:|
| Baseline | 80 ms | 240 ms | 700 ms | 900 req/s |
| Candidate | 75 ms | 180 ms | 620 ms | 980 req/s |

These numbers are illustrative only. Real reviews must record workload, hardware, concurrency, iteration counts, and datasets.

### 10.3. Measure Identical Workloads

Fair comparisons hold constant:

- Specifications or query parameters.
- Data snapshots.
- Schemas.
- Runtime/resource allocations.
- Concurrency and request mixes.
- Cache states, or explicitly documented warm/cold states.
- Timeout and retry policies.

If multiple factors change simultaneously, you cannot attribute where gains came from.

### 10.4. Measure Cost Across Scales

Run at least representative data tiers:

- Small: checks fixed overhead.
- Medium: typical workload.
- Large: near expected production scale.
- Skewed: uneven key or partition distributions.
- Boundary: data at limits.

A solution fast on small datasets whose memory grows exponentially is not a scalable design.

## 11. Evaluating Trade-Offs

No design is optimal on every dimension. Reviews must clarify what is prioritized and what costs are accepted.

| Choice | Benefit | Cost/Risk |
|---|---|---|
| SQL pushdown | Cuts data transferred to application | Depends on DB plans and dialects |
| Java in-memory pipeline | Easy composition with app logic | Heavy heap and network on large data |
| Materialization | Reuses results, avoids recomputation | Storage, refresh, invalidation |
| Parallel execution | Higher throughput on suitable workloads | Coordination, contention, ordering |
| Early results | Lower perceived latency | Results may not be final |
| Strict validation | Protects data quality | Rejects more inputs |
| Caching | Reduces backend load | Staleness and cache invalidation |
| Desired-state reconciliation | Self-heals drift | Needs idempotency and ownership controls |

### 11.1. State Trade-Offs Quantitatively

Avoid claims like "parallel is faster" without benchmarks. Specify:

- How much throughput improved.
- How p99 changed.
- Whether peak memory rose or fell.
- How CPU utilization changed.
- Whether concurrent workloads slowed down.
- Whether ordering or failure semantics changed.

### 11.2. Separate Correctness from Optimization

An optimization is valid only if it preserves defined semantics. If semantics must change, that is a contract change requiring functional review.

For example, caching can serve older data. If 30-second staleness is acceptable, make it an explicit policy backed by freshness tests and metrics.

## 12. Reviewing Side Effects, Transactions, and Idempotency

Declarative specifications can trigger actions via database writes, event sinks, workflows, or controllers.

Reviews must determine:

- At which step do side effects occur?
- Does validation complete before side effects?
- Where are transaction boundaries?
- Can retries repeat side effects?
- How are idempotency keys generated and stored?
- What does cancellation before/after commit mean?
- Is compensation required?
- Does dry-run truly avoid side effects?
- Which resources does the controller own?

### 12.1. Testing Retries

If a message is reprocessed after a timeout, a sink may write duplicates. Tests must simulate crashes after an effect succeeds but before checkpoints commit.

### 12.2. Testing Repeated Reconciliation

Once actual state equals desired state, subsequent reconciliations should not generate redundant updates. Controllers that rewrite resources despite zero diff cause churn, audit noise, and unnecessary API load.

### 12.3. Testing Transactions

Multi-table updates must uphold invariants if one step fails. Reviews must inspect database transactions, isolation levels, and constraints—not just application code.

## 13. Reviewing Security and Resource Governance

Declarative specifications may be authored by users or tenants. Reviews must define permission and cost limits.

Check:

- Authorization across entities, fields, rows, and operations.
- Parameterized queries instead of concatenating input into SQL.
- Function allowlists in DSLs.
- Disallowing arbitrary filesystem/network calls unless required.
- Query cost estimates and statement timeouts.
- Solver time/memory/domain budgets.
- Regex engine safety and input length caps.
- Per-tenant concurrency and rate quotas.
- Result size caps.
- Cancellation and cleanup.
- No sensitive data leaked in logs/traces.

A query returning accurate data while bypassing tenant permissions remains both a correctness and a security failure.

## 14. Observability and Explainability

An unobservable design is hard to self-assess post-deployment.

Ensure you have:

- Structured logs with execution IDs.
- Traces linking parse, plan, execute, and sink stages.
- Latency, throughput, and resource metrics.
- Query fingerprints or spec revisions.
- Data snapshot/offset references.
- Engine/runtime versions.
- Termination reasons.
- Alerts on error rates and saturation.

Do not place raw user IDs or high-cardinality query text into metric labels arbitrarily. Use controlled log/trace attributes with appropriate sampling and retention.

### 14.1. From Metrics to Review Questions

Examples:

- p99 rises: which operator slowed down?
- Rows scanned rise: did the plan or data distribution shift?
- Spills rise: did memory grants or row widths change?
- Watermark lag rises: which source partition is lagging?
- Solver timeouts rise: which domain or constraint structure changed?
- Reconcile retries rise: which dependency or resource conflict appeared?

Metrics should link to execution context to guide investigation.

## 15. Self-Assessment Scorecard

Score each dimension from 0 to 3. Every score requires evidence, not just opinion.

| Score | Meaning |
|---:|---|
| 0 | Absent or undefined |
| 1 | Described, but lacks tests/evidence |
| 2 | Contract and tests exist, with known limitations |
| 3 | Contract, tests, metrics, and operational controls in place |

Scorecard:

| Dimension | Question | Suggested Evidence |
|---|---|---|
| Clarity | Are inputs, outputs, and rules clear in the spec? | Specification, schemas |
| Semantics | Are nulls, duplicates, ordering, and time clear? | Contracts, boundary tests |
| Correctness | Are outcomes proven? | Reference/property/integration tests |
| Engine | Are plans and operators appropriate? | Explain plans, solver stats |
| Performance | Are SLOs and resource budgets met? | Benchmarks, p95/p99, CPU/memory |
| Scalability | Were scale and skew tested? | Load tests, dataset matrix |
| Reliability | Are retries, timeouts, and cancellations safe? | Fault injection, recovery tests |
| Security | Are permissions and resource quotas sufficient? | Threat models, authorization tests |
| Side effects | Are transactions and idempotency clear? | Effect logs, retry tests |
| Observability | Can executions be investigated? | Logs, metrics, traces |

### 15.1. Interpret Aggregate Scores Carefully

Scores can be totaled to track progress, yet never use a high total to mask a critical flaw. For instance, `security = 0` or `correctness = 0` is a blocker even if every other dimension scores 3.

One way to apply the scorecard:

- Any dimension at 0: not ready for further review.
- Correctness, security, or side effects below 2: must address before release.
- Performance below 2: add benchmarks or explicitly accept the risk.
- Dimensions at 2 or 3: record evidence and remaining limits.

Scores support discussion; they do not replace engineering judgment and risk acceptance.

## 16. Complete Review Example: Payment Revenue Aggregation

### 16.1. Requirement

Build a report totaling captured payments by customer and currency over a time window. The report must:

- Use payment capture time.
- Never mix currencies.
- Exclude events outside the window.
- Maintain consistent results within a single run.
- Return results in deterministic order.
- Complete within agreed SLOs.

### 16.2. Specification

Use the SQL from Section 5 with `from`/`to` parameters. The data contract specifies unique payment IDs, decimal amounts, allowlisted currencies, and `captured_at` as an instant.

### 16.3. Correctness Evidence

Build fixtures including:

- Payment exactly at `from`.
- Payment exactly at `to`.
- Two payments for the same customer/currency.
- Two different currencies.
- Payments with statuses other than `CAPTURED`.
- Duplicate events with the same payment ID.
- Payments refunded after capture per defined semantics.

Tests verify:

- `from` is included, `to` is excluded.
- Currencies are grouped separately.
- Non-`CAPTURED` statuses are excluded.
- Duplicates follow the source contract.
- Results match the reference model.
- Ordering matches `customer_id` and `currency`.

### 16.4. Execution Evidence

Record:

- Database version and schema revision.
- Snapshot ID.
- Query parameters.
- Explain plan.
- Rows scanned/returned.
- Index/partition usage.
- Spill bytes and memory.
- Execution duration.

If partitioned by `captured_at`, verify partition pruning. If estimates deviate significantly from actuals, inspect statistics and skew.

### 16.5. Performance Evidence

Measure on a fixed snapshot across three data scales and at least two concurrency levels. Record p50/p95/p99, throughput, CPU, memory, I/O, and connection usage.

Evaluate cold cache and warm cache separately. Never compare a warm-cache candidate against a cold-cache baseline.

### 16.6. Sample Review Conclusion

An acceptable conclusion should state:

- Semantics have been defined and tested.
- Current plan uses partition pruning and appropriate indexes.
- p95/p99 meet SLOs on representative workloads.
- Peak memory and spill stay within budget.
- Snapshots/isolation meet consistency requirements.
- Access is restricted per tenant.
- Query is pure and causes no side effects.
- Remaining limit: large reports run as batch workloads, not synchronous APIs.

This is a structural template. Never assert SLO compliance without actual measurements.

## 17. Self-Assessment Exercises

Pick a specification in SQL, Java Stream, a DSL, constraints, or desired state that you are studying.

1. Write a 2–4 sentence problem statement.
2. List inputs, outputs, and schemas/versions.
3. Write the semantic contract for nulls, duplicates, ordering, time, and precision.
4. Identify side effects and resource boundaries.
5. Write at least three example tests and three boundary tests.
6. Write at least two invariants or properties.
7. Gather execution plans or engine statistics.
8. Benchmark on small, medium, and large datasets.
9. Record p50, p95, p99, throughput, CPU, and peak memory.
10. Fill out the 10-dimension scorecard from Section 15.
11. List three trade-offs and one residual risk.
12. Write an evidence-backed conclusion stating conditions and limits.

### 17.1. Review Note Template

~~~text
Design:
Specification revision:
Schema/data version:
Engine/runtime:
Workload and dataset:
Semantic assumptions:

Correctness evidence:
- Example tests:
- Boundary tests:
- Property/invariants:
- Integration/regression:

Execution evidence:
- Plan:
- Rows/assignments/operators:
- Resource usage:
- Termination/cancellation:

Performance:
- Baseline:
- Candidate:
- p50/p95/p99:
- Throughput:
- CPU/memory/I/O:

Risks:
- Security:
- Side effects:
- Consistency:
- Scalability:

Decision:
- Accept / Accept with conditions / Revise
- Required follow-up:
- Evidence references:
~~~

### 17.2. Writing Responsible Conclusions

A good conclusion separates what was measured, what was proven, and what remains assumed.

Examples:

- "Correctness verified on fixture revision 4 and property tests with seeds stored in CI."
- "p95 met target on 10M-payment dataset at concurrency 20; higher concurrency unmeasured."
- "Query plan uses partition pruning; statistics must be refreshed periodically."
- "Behavior on lost CDC source offsets unverified; integration test required."

Writing this way tells readers the exact confidence bounds of the decision.

## 18. Common Misconceptions

**"A short specification is automatically clear."** False. A short query can still lack null, time, duplicate, and authorization semantics.

**"One passing example proves the design works."** False. Boundary, property, integration, and regression evidence are required.

**"Correct results mean good performance."** False. Correctness and performance are separate dimensions.

**"A clean explain plan is enough."** Insufficient. Actual metrics on representative workloads are required.

**"Meeting average latency targets is enough."** Insufficient if p95/p99 or tail latency violates SLOs.

**"The optimizer changing plans is a bug."** Not necessarily. Different plans can be semantically equivalent.

**"Parallel is always faster."** False. Overhead, contention, and ordering can slow execution or change results.

**"Caching is just an optimization."** Not quite. Caching affects freshness and consistency, making it part of the contract.

**"One successful reconcile is enough."** Insufficient. Convergence, drift, and idempotency on subsequent runs must be verified.

**"A high total scorecard score means ready to ship."** Not if correctness, security, or side-effect risks remain blockers.

**"Missing metrics can be replaced by intuition."** No. Mark unmeasured items explicitly and collect evidence before making performance claims.

## 19. Pre-Sign-Off Design Review Checklist

- [ ] Problem statement and scope are clear.
- [ ] Specifications and dependencies have versions/hashes.
- [ ] Input/output schemas and data contracts are defined.
- [ ] Null, duplicate, ordering, precision, and time semantics are documented.
- [ ] Authorization and tenant boundaries are verified.
- [ ] Correctness has example, boundary, and invariant tests.
- [ ] Failures, timeouts, cancellations, and partial results have contracts.
- [ ] Execution plans or solver/reconciler evidence are saved.
- [ ] Benchmarks have baselines and representative workloads.
- [ ] p50/p95/p99, throughput, and resource metrics are recorded.
- [ ] Side effects, transactions, retries, and idempotency are reviewed.
- [ ] Observability is sufficient to investigate executions.
- [ ] Trade-offs and residual risks are documented.
- [ ] Scorecard includes evidence per score.
- [ ] Conclusion explicitly states what was verified and what remains unverified.

## Conclusion

Declarative design self-assessment connects specifications, semantics, execution, and real measurements. Clear specifications align everyone on the same goal; layered testing proves results uphold rules; execution plans and metrics reveal whether the engine executes efficiently under stated conditions.

Review correctness and performance separately while inspecting data, time, nulls, duplicates, ordering, security, and side effects. Use baselines, representative workloads, percentile latencies, throughput, and resource usage to reach verifiable conclusions. A scorecard holds value only when each score is backed by evidence and remaining limits are openly documented.

A good design review never vaguely concludes that a design is "fine". It states precisely which specifications were checked, which results were proven, which metrics were measured, under what conditions, and which risks still need attention.
