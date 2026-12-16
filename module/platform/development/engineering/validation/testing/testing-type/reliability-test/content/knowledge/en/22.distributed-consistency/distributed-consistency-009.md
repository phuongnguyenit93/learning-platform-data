# Verifying Final Invariants and Time to Consistency

In distributed systems, a write operation can be acknowledged at the primary service before the data appears in replicas, caches, search indexes, read models, or other consumers. Propagation delay is part of the consistency model. A system may tolerate delay, yet must prove that data eventually converges within defined bounds and that business invariants remain intact.

Testing must not stop at waiting for every replica to hold the same record count. Two copies can have identical counts while containing different data; one missing transaction can be masked by one duplicate transaction. **Final invariants** must be verified against the authoritative data source, and **time to consistency** must be measured from an explicit start milestone until all mandatory convergence criteria are satisfied.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, covering reliability testing and distributed consistency. It guides how to define consistency contracts, design workloads and faults, determine convergence time, reconcile invariants, and use evidence to evaluate SLIs/SLOs and RTO/RPO.

## 1. What Is Convergence and Why Measure It?

In eventually consistent systems, a persisted change may not immediately appear in every replica or read model. Components receive changes via replication, event streams, consumers, cache invalidation, or sync jobs. Assuming no new errors occur and propagation/application continues, affected copies advance toward a consistent state per contract.

**Convergence time** is the duration from a defined change milestone until all mandatory observation targets satisfy convergence conditions. The start milestone is typically when the commit is confirmed at the authoritative source; the end milestone is when replicas/read models reach the required version or watermark and final invariants are verified.

Convergence time must be measured because:
- Users may read stale data after a write was already confirmed.
- Lagging read models can drive business decisions on outdated state.
- Consumer lag can pile up into backlogs that persist long after dependencies recover.
- Replicas can converge onto invalid state if events are dropped, duplicated, or applied out of order.
- A system can keep serving requests while failing its consistency contract.
- Convergence capability after partitions or failovers affects recovery objectives.

No single convergence threshold fits all data types. Product catalogs may tolerate brief delays; payment states, access permissions, inventory, or ledgers may demand stricter guarantees. Thresholds must derive from business contracts and SLOs.

## 2. Distinguishing Consistency Models and Convergence Criteria

Before measuring, state which consistency model the system commits to. Otherwise, teams may mistake valid behavior for bugs or overlook genuine violations.

| Consistency Model | Observable Behavior | What to Test |
|---|---|---|
| Strong/linearizable reads | After a successful write, subsequent reads must observe the write in valid order | Reads must never return stale state past confirmation point |
| Read-your-writes | Callers observe changes they just wrote themselves | Session or version tokens preserved across replicas/routing |
| Monotonic reads | A caller never regresses to an older version than already seen | Routing across replicas never lowers observed versions |
| Causal consistency | Causally dependent changes appear in valid order | Never observe effect before cause |
| Eventual consistency | Copies may differ temporarily but converge once the system stabilizes | Convergence time and final invariants |
| Bounded staleness | Staleness is bounded by time or version lag | Staleness never exceeds contract limits |

Eventual consistency does not mean "allowed to stay wrong forever." Contracts must specify which conditions permit convergence, maximum lag or time targets, and behavior when those conditions fail.

Also distinguish **byte-for-byte identity** from **business equivalence**. Two read models may differ in structure while representing identical business state. Conversely, equal record counts do not prove two copies hold identical contents.

## 3. Defining Final Invariants Before Running Tests

An invariant is a condition that must always hold or must hold at a specified checkpoint. Invariants determine whether final state is valid, even when data flows across multiple services.

| Business Domain | Final Invariant | Evidence |
|---|---|---|
| Orders | Each order ID has one valid order; states follow defined transitions | Order ledger, event sequences, and unique constraints |
| Payments | One payment intent never produces two charges | Idempotency keys, provider transaction IDs, and ledgers |
| Inventory | Stock is non-negative; reservations released or confirmed exactly once | Stock ledger, reservation IDs, and event histories |
| Transfers | Total debits/credits balance per business rules | Double-entry ledger and transaction IDs |
| Access control | Revoked permissions lose effect past committed propagation deadline | Authorization source versions and node check results |
| Event processing | Every confirmed event reaches proper final processing state; no lost or doubled effects | Event IDs, consumer offsets, and deduplication records |
| Read models | Projections reflect all changes up to target watermark | Source sequences, projection offsets, and query results |

Good invariants can be checked automatically, with clear data scope and authoritative sources. Avoid vague criteria like "data looks right."

### Immediate vs. Final Invariants

Some invariants must hold at all times. For instance, a transaction must never be recorded twice, or a balance must never go negative if business rules forbid it.

Some conditions may temporarily lag in eventually consistent projections yet must hold after convergence. For example, order counts in a search index may trail the database; once consumers catch up, the set of order IDs must match the authoritative source.

Classify clearly:
- **Always invariant:** must never be violated at any moment.
- **Final invariant:** must hold at the convergence checkpoint.
- **Bounded transient condition:** temporary divergence permitted only within approved time/version limits.

Never use the "eventual consistency" label to excuse violating an invariant that must hold immediately.

## 4. Identifying the Authoritative Source and Convergence Targets

A test must specify where authoritative data lives and which copies must converge. For example, the primary database may be the authoritative source; read replicas, caches, search indexes, and analytics projections are distinct synchronization targets.

For each target, document:
- Component name and failure domain.
- Change delivery mechanism: replication log, events, CDC, queues, or batches.
- Versions/sequences/offsets used to measure progress.
- Retry, deduplication, and ordering policies.
- Consistency model and freshness bounds.
- Invariants applying to that component.
- How converged state is determined.

Do not rely solely on a "replication healthy" dashboard. A component can report healthy while lagging; consumers may run while skipping a partition; caches may show high hit ratios while serving stale versions.

With multiple write sources or active-active multi-region setups, define conflict resolution rules and how authoritative state is determined. Convergence cannot be judged if the system lacks rules choosing winning versions or merging data.

## 5. Measuring Convergence Time with Clear Start and End Milestones

Precisely define which timestamp starts the clock and which predicate stops it.

**Start milestones** can be:
- When the database commit succeeds.
- When the transaction is ACKed to the caller.
- When the event/outbox entry is durably published.
- When a partition/replica returns after a failure.

For write propagation measurements, start when the write is confirmed per contract. Measuring from when the client sends the request includes request processing time; that is useful for user-visible latency but should carry a distinct name.

**End milestones** are reached only when all required targets satisfy the predicate:
1. Replicas have applied source logs up to the write's sequence.
2. Consumers have processed corresponding events and committed offsets.
3. Caches/read models return the correct source version.
4. Final invariants reconcile against the authoritative source.
5. Conditions hold across a verification window in case systems briefly converge and then diverge again.

Formula:

\[
T_{convergence} = t_{all\_targets\_consistent} - t_{write\_committed}
\]

With multiple targets, end-to-end convergence time is when the slowest required target satisfies the predicate, unless the contract explicitly excludes certain targets from scope.

A successful ping only shows a network path responds. It does not prove replicas applied logs, consumers processed events, or read models updated. Probe data using specific versions/IDs.

## 6. Using Versions, Sequences, and Watermarks Instead of Clock Inference

Clocks across hosts can drift. Comparing wall-clock timestamps alone can miscalculate event ordering or convergence durations.

More reliable signals include:
- Database commit sequences, LSNs, or transaction IDs.
- Event sequences or partition offsets.
- Projection checkpoints or consumer committed offsets.
- Monotonic entity versions.
- Watermarks for a dataset or partition.
- Causal/session tokens where supported.

For instance, a write creates entity version 42. A replica is caught up for that entity only once it returns at least version 42 and its contents satisfy invariants. For event streams, a projection has caught up only once its offset passes the required event sequence and queries reflect the change.

Timestamps remain useful for latency measurement, provided clocks are synchronized, clock sources documented, and skew assessed. When clock uncertainty exists, reports must show error bounds or measure durations using monotonic clocks within the same process.

## 7. Designing Probes to Detect Stale State and Convergence

Probes should test the same write intent across multiple read paths. Each test operation needs a stable ID, expected version, and recorded commit timestamp.

A probe can:
1. Send a write with a unique operation ID.
2. Wait for commit confirmation per API contract.
3. Poll read targets using the same entity ID or query key.
4. Record version, offset, response status, and timestamp for each read.
5. Determine when all targets reach the required version/predicate.
6. Run invariant checks across the authoritative source and read models.
7. Retain verification across a confirmation window to catch oscillating state.

Polling needs sensible intervals and deadlines. Polling too aggressively can overload a degraded system; polling too sparsely quantizes measurements and obscures true convergence times. Probe backoff can be used, provided polling schedules are logged to interpret convergence accuracy.

Probes should not read the same replica repeatedly. Configure routing observation across all replicas or read endpoints in test scope. If load balancers pick replicas randomly, log the serving node/region or use test-only targeting without altering production semantics.

## 8. Checking Invariants on Final Data

Once all targets appear converged, run final checks anchored to the authoritative source.

Common verification categories:
- **Completeness:** every ACKed operation exists in final data.
- **Uniqueness:** no duplicate side effects or resources per business key.
- **Referential integrity:** relationships across orders/payments/reservations/users remain valid.
- **Conservation:** debit/credit totals or before/after quantities satisfy rules.
- **Ordering:** causally dependent transitions/events were never inverted.
- **Monotonicity:** versions never regressed; terminal states were never overwritten by stale events.
- **Tenant isolation:** data never leaks across tenants.
- **Freshness:** versions/ages stay within bounds.
- **Idempotency:** replaying the same operation produces no extra effects.
- **No acknowledged loss:** all confirmed writes survive per durability contract.

Do not compare total row counts alone. One lost record plus one duplicate record leaves totals unchanged. Use unique IDs, logical checksums, per-partition aggregates, and independent ledgers.

For large datasets, check by partition or hash/Merkle trees to localize differences. Document canonicalization algorithms: identical logical data with differing field order, encoding, or timestamp formats can yield different hashes despite identical business meaning.

## 9. Failure Modes Affecting Convergence

Reliability testing should inject faults into data propagation paths, not merely shut down entire services.

| Failure Mode | Potential Impact | Evidence to Monitor |
|---|---|---|
| Brief network partition | Replicas/consumers temporarily disconnect | Replication lag, reconnects, and sequence gaps |
| Message delay | Events arrive late | Queue age, consumer lag, and convergence duration |
| Message duplication | Same event delivered multiple times | Deduplication hits and side-effect counts |
| Message reordering | Later events arrive before earlier events | Sequence gaps, version conflicts, and invariants |
| Consumer restart | Offsets/leases recovered | Rebalance time, committed offsets, and replays |
| Replica failover | Primary or read replica changes | Leader epochs, log positions, and read freshness |
| Cache flush | Read model temporarily misses entries | Origin load, cache versions, and warming time |
| Origin overload | Replication/refresh slows down | QPS, queue growth, and capacity saturation |
| Retry storm | Events/requests resent excessively | Retry rates, duplicate deliveries, and budgets |
| Clock skew | Timestamps misrepresent true order | Clock offsets and sequence-based ordering |

Tests must specify which component receives the fault, duration, intensity, and how the fault's actual impact was confirmed. If the injector fails to induce the planned partition or delay, results do not qualify for a `PASS`.

## 10. Testing Event Delivery: Duplicates, Reordering, and Replays

Event-driven systems typically use at-least-once delivery. Consumers may re-receive events after timeouts, restarts, or lost ACKs. Convergence tests must therefore verify both progress and business effects.

Questions:
- Are event IDs unique and persisted in deduplication records?
- Do consumers commit offsets after side effects are durable, or before?
- Are out-of-order events buffered, rejected, or handled by version?
- Does replaying recreate identical state or trigger new side effects?
- How are dead-letter events investigated and replayed?
- Are dropped events caught via sequence gaps or reconciliation?

For an aggregate, monotonically increasing versions can be used. Consumers apply events only when versions follow order or can be merged safely. Late stale events must never overwrite newer state.

## 11. Calculating Convergence Time Across Multiple Runs

A single successful run is insufficient to establish an SLO. Repeat tests across representative workloads, key distributions, failure durations, and topologies.

Statistics to report:
- p50, p95, p99, and maximum convergence times.
- Rate of operations failing to converge before deadline.
- Final invariant pass rate.
- Event retry/duplicate/reorder counts.
- Queue drain and replication catch-up times.
- Convergence times broken down by partition, tenant, region, and operation type.
- Gaps in measurement caused by invalid telemetry or probes.

If an operation fails to converge before the deadline, do not drop it from percentiles by counting only successes. Report timeout/non-converged rates separately and specify how SLOs treat them.

## 12. Distinguishing Convergence Time, RTO, and RPO

These three quantities are related but non-interchangeable.

- **Convergence time:** duration for replicas/read models to reach consistency predicates after a write or after replication resumes.
- **RTO:** duration for the service/journey to return to acceptable operational levels post-incident.
- **RPO:** maximum tolerable data loss, determined by the consistent recoverable data point vs. acknowledged data.

For instance, a database primary might fail over and API writes resume in 40 seconds (RTO), while read models take another 90 seconds to catch up (convergence time). If certain pre-incident ACKed transactions are absent from the new primary, RPO/data-loss criteria may fail even though the API is running.

Reports should record separately:
- service restored;
- write path restored;
- replication caught up;
- read model converged;
- final invariants verified.

## 13. Designing Reliability Experiments

Sample hypothesis:

> When replication or event delivery is delayed during a controlled fault window, the system preserves all ACKed writes, produces zero duplicate side effects, and brings all read targets to their consistency predicates within the convergence SLO after dependencies recover.

Steps:
1. **Define contract:** choose consistency model, authoritative source, target replicas/read models, invariants, and deadlines.
2. **Generate test data:** use unique operation/entity IDs, versions, and reconciliation ledgers.
3. **Baseline:** run normal workload; measure lag, convergence, and invariants.
4. **Inject fault:** delay/drop/reorder/duplicate events or partition a dependency within test scope.
5. **Maintain workload:** keep running write/read probes per model; log offered load and achieved throughput.
6. **Recover:** remove faults, observe retries/replays, queue drains, and replication catch-up.
7. **Measure convergence:** poll targets by ID/version, recording when each target satisfies predicates.
8. **Final checks:** reconcile invariants across authoritative sources and read models.
9. **Conclude:** evaluate convergence distributions, SLIs/SLOs, RTO/RPO, and safety invariants.

Do not stop the workload immediately when the fault ends if testing convergence under load. New requests and backlogged work typically compete for capacity during recovery.

## 14. Metrics and SLIs/SLOs to Monitor

| Category | Metrics | Meaning |
|---|---|---|
| Replication | Replication lag, applied log sequence, replica state | How far have replicas applied? |
| Event pipeline | Consumer lag, offsets, oldest event age, retry/DLQ counts | Are events processed completely and on time? |
| Read models | Source versions, projection watermarks, freshness age | Do projections reflect target writes? |
| Convergence | Per-operation convergence duration, non-converged counts | How long does reaching predicates take? |
| Correctness | Missing/duplicate IDs, invariant violations, version regressions | Is the final state valid? |
| Workload | Offered/achieved throughput, p95/p99, error rates | Does the system serve load while converging? |
| Recovery | Queue drain time, service restored, RTO/RPO | Does overall recovery meet goals? |

SLOs must state denominators, windows, and exclusions. Example: 99% of eventually consistent writes must appear in all mandatory read targets within 5 seconds; zero ACKed writes lost; financial invariants never violated. Values are illustrative and require service-owner approval.

Never use averages to hide tails. If p50 is 200 ms yet p99 is 40 seconds, a subset of callers still sees stale data far too long. Segment distributions by operation type, region, partition, and tenant class.

## 15. Hands-On Example: Orders and Search Projection

Suppose the Order Service writes orders to a database and emits `OrderCreated` events. A search projection consumes events to update the search index. The order creation API returns success after database commit; the search index updates asynchronously afterward.

**Preparation:** each test order has a unique order ID. Record commit sequences and event IDs. Define invariants: ACKed orders must exist; no duplicate orders; the search projection must eventually display the right status/version.

**Baseline:** run write workload, measure duration from commit until search queries return new versions. Log p50/p95/p99 and consumer lag.

**Fault:** delay consumer or broker delivery for a defined window; keep creating orders and querying search. Log stale-read counts, event age, retries, and queue depth.

**Recovery:** lift the delay and let consumers replay the backlog. Measure time from releasing the final event until the projection catches up to the watermark. Maintain new workload to verify the backlog drains while handling fresh events.

**Final invariants:** reconcile all ACKed order IDs against both database and search projection; check for duplicates, missing records, wrong statuses, and version regressions. If the search index converges yet drops one ACKed order, the test still FAILS.

## 16. PASS, FAIL, and INCONCLUSIVE

**PASS** when:
- Faults are verified and workload hits targets.
- ACKed writes persist per durability contract.
- Immediate invariants remain unviolated.
- All required targets converge within convergence SLO.
- Final invariants hold across authoritative sources and read models.
- Zero duplicate side effects, lost events, or policy-violating version regressions.
- RTO/RPO met if the test includes incident recovery scenarios.

**FAIL** when evidence shows:
- ACKed writes lost or side effects duplicated.
- Mandatory invariants violated.
- Targets fail to converge within deadline.
- Replicas/projections regress versions or skip sequences.
- Events lost undetected/unrecovered.
- Queue backlogs fail to drain or systems fail to return within SLO targets.

**INCONCLUSIVE** when:
- Fault injectors failed to create expected conditions.
- Workload generators missed arrival rates.
- Missing telemetry/versions/watermarks prevent determining convergence.
- No independent authoritative source exists to check invariants.
- The test stopped prior to required observation windows without another confirmed violation.

Do not conclude `PASS` just because endpoints return HTTP 200. Nor conclude `FAIL` merely because a replica is briefly stale if the consistency contract allows bounded staleness. Conclusions must rest on contracts and evidence.

## 17. Stop Conditions and Data Safety

Consistency tests can build large backlogs, raise replication lag, or affect other tenants. Before running, constrain namespaces, tenants, partitions, operation rates, and fault durations.

Stop conditions may include:
- Detecting lost ACKed writes or violated immediate invariants.
- Replication lag/queue age crossing safety thresholds.
- Databases, brokers, or read models hitting capacity limits.
- Faults leaking outside test scope.
- Test data risking contamination of production.
- Collectors/probes becoming too unreliable to evaluate.
- Signs of split-brain or ambiguous write authority.

On stop, lift faults per runbook, preserve event timelines and checkpoints, allow controlled recovery, and run reconciliation. Never purge queues or reset offsets just to clear backlogs without assessing data impact.

## 18. Invariant and Convergence Verification Plan Template

~~~yaml
distributed_convergence_experiment:
  experiment_id: order-search-convergence-01
  consistency_contract:
    model: eventual_with_bounded_convergence
    convergence_slo: approved_duration
    required_targets:
      - order_database_replica
      - search_projection
  source_of_truth:
    component: order_database
    version_field: commit_sequence
  workload:
    model: open_loop
    arrival_rate: approved_rate
    continue_during_recovery: true
  operations:
    id_field: order_id
    event_id_field: event_id
    expected_version: source_sequence
  fault:
    type:
      - event_delay
      - consumer_restart
    fault_id: consistency-fault-01
    duration: approved_window
  invariants:
    - every_acknowledged_order_exists
    - no_duplicate_order_id
    - projection_version_not_behind_after_convergence
    - no_invalid_state_transition
  measurements:
    - replication_lag
    - consumer_oldest_event_age
    - projection_watermark
    - per_operation_convergence_time
    - stale_read_count
    - missing_and_duplicate_ids
    - queue_drain_time
  acceptance:
    all_required_targets_converged: true
    final_invariants_pass: true
    convergence_within_slo: true
  stop_conditions:
    - acknowledged_write_loss
    - immediate_invariant_violation
    - out_of_scope_impact
    - dependency_safety_threshold_exceeded
~~~

Replace `approved` placeholders with actual consistency contracts, capacities, and SLOs. Store manifests, run IDs, source versions, fault timelines, probe results, and reconciliation reports for every test run.

## 19. Common Mistakes

- **Comparing row counts only.** One missing record and one duplicate record leave counts unchanged.
- **Not defining the authoritative source.** Leaves no baseline to anchor conclusions.
- **Measuring from request send without clarifying.** Mixes request processing duration with propagation delay.
- **Using wall-clock time as sole ordering.** Clock skew distorts timelines; use sequences/versions.
- **Checking only one replica.** Other targets may still lag behind.
- **Measuring only average convergence time.** Hides tail latencies and non-converging operations.
- **Stopping workloads when faults end.** Misses testing backlog draining under fresh load.
- **Ignoring duplicate/reordered events.** Projections can converge onto wrong state.
- **Treating zero queue depth as sufficient.** Events may be dead-lettered or lost; reconcile IDs and offsets.
- **Equating convergence time with RTO/RPO.** They measure distinct goals.
- **Accepting arbitrary stale reads because the system is eventually consistent.** Staleness must still stay bounded per contract.
- **Not retaining final evidence.** Prevents re-verifying invariants or pinpointing convergence moments.

Verifying final invariants alongside time to consistency requires combining consistency contracts, versions/watermarks, probes across every target, and reconciliation against authoritative sources. Convergence time reveals how long copies take to reach required states; final invariants prove those states are valid for the business. Only when both pass under defined workloads and failure conditions do teams have reliable evidence that distributed systems recover properly from failures.
