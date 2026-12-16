# Replica Lag, Stale Reads, and Consistency Requirements

In a database architecture with a primary and read replicas, a transaction may have committed on the primary while a replica has not yet applied the change. If the application routes read queries to a replica too early, users may see stale data, newly updated states disappear, or two screens display different versions. This is replica lag and stale reads. It can happen under normal conditions with asynchronous replication, and often spikes sharply when the database is overloaded, the network is slow, long transactions run, or a replica is recovering.

Reliability testing must identify what level of consistency the application requires for each user journey, measure replication transport and apply delays, and verify how read routing behaves when replicas fall behind. A system might accept eventual consistency for dashboards while still needing read-your-writes for an order confirmation page or monotonic reads within a user session. No single read policy fits all data.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, within the scope of databases and data integrity. It focuses on replica lag, stale reads, consistency conditions, fault injection, failover, reconciliation, and SLI/SLO and RTO/RPO evidence.

## 1. Primary and Read Replica Model

In a primary-replica model, writes are typically sent to the primary. Changes are recorded in a log or replication stream, then shipped to one or more replicas to be applied. The application may send some read queries to replicas to distribute load or serve closer to users.

```text
                    write transaction
Application ------------------------------> Primary
     |                                         |
     |                                         | commit + replication log
     |                                         v
     |                                    Replication stream
     |                                         |
     |                           +-------------+-------------+
     |                           |                           |
     |                           v                           v
     |                       Replica A                    Replica B
     |                           ^                           ^
     +---- read routing ---------+---------------------------+
```

This diagram shows a conceptual model. A real system may use physical replication, logical replication, change data capture, multi-primary, or distributed consensus. Each type has different commit points, ordering, conflict resolution, and consistency guarantees.

With asynchronous replication, the primary may acknowledge a transaction before replicas receive or apply the log. Thus, primary commit does not mean every replica sees the new data. With synchronous replication, the primary may wait for one or more replicas to confirm at a specific point; that point may be log receipt, durable log write, or log apply, depending on the database and configuration.

## 2. Distinguishing Replication Receipt, Persistence, and Apply

Saying “the replica has received the data” can mean different milestones:

1. **Generated:** primary creates the log record for the transaction.
2. **Sent:** log is transmitted over the replication channel.
3. **Received:** replica receives the log bytes.
4. **Persisted/flushed:** replica writes the log per database/storage durability semantics.
5. **Applied/replayed:** replica applies the log to the data state.
6. **Visible:** queries on the replica can see the transaction per isolation/snapshot semantics.

These milestones are not identical. A replica may have persisted the WAL yet queries still do not see the change because replay has not reached that position. A query holding an older snapshot may also not see the data even after the replica has applied the transaction.

When reading synchronous replication configs, determine which milestone the ACK waits for. “Synchronous” does not automatically mean every query on a standby sees the commit immediately. Use the exact semantics of the database/version and configuration.

## 3. Multiple Forms of Replica Lag

Do not measure replica lag with a single number without specifying which stage it represents.

| Form of Lag | Meaning | Evidence |
|---|---|---|
| Transport/receive lag | Log has not been shipped or replica has not received it yet | Primary log position vs. received position |
| Persist/flush lag | Log reached replica but has not hit persistence point | Received position vs. flushed/persisted position |
| Apply/replay lag | Log received/written but not yet applied | Persisted position vs. applied/replayed position |
| Visibility lag | Data applied but queries still see old snapshots/caches | Transaction visibility, snapshot age, and cache behavior |
| Routing lag | Read router keeps sending requests to an unsuitable replica | Chosen endpoint, replica state, and request trace |
| Recovery lag | Replica is catching up after restart/failover | Replication backlog, replay rate, and remaining distance |

A “replication lag seconds” metric can be useful but is insufficient. If clocks on primary and replica drift, timestamp subtraction can be wrong. Prefer sequence/LSN/GTID/offset or engine-native replication position; if using wall clock, document clock synchronization and error margins.

## 4. Causes of Replica Lag

Replicas can fall behind the primary due to:

- **Network:** latency, packet loss, bandwidth limits, or connection resets.
- **Replica CPU:** apply threads starved of CPU, contention, or competing query workloads.
- **Replica storage:** high write latency, insufficient IOPS/throughput, or volume throttling.
- **Primary burst:** sudden write rate spikes exceeding replication capacity.
- **Long-running transactions:** long transactions or old snapshots holding back logs/affecting cleanup and apply depending on engine.
- **Hot partition/key:** one data region or partition receiving excessive changes.
- **DDL/schema changes:** migrations or schema changes slowing or blocking apply.
- **Replica query load:** heavy analytical queries competing for CPU, memory, and I/O with replication apply.
- **Replication slot/log retention:** a replica falling behind causing logs to accumulate, storage to grow, and risking hitting limits.
- **Restart/recovery:** a replica needing to start up, scan, or replay logs before catching up.
- **Filtering/CDC transformation:** transformation or event-filtering pipelines adding backlog and poison-record errors.

Measure both log generation rate and apply rate. If apply throughput stays below write generation rate for an extended period, lag will grow continuously even if the replica reports healthy.

## 5. Defining Consistency Requirements per Journey

“Latest data” is not always the right requirement. Before routing reads, define the consistency contract for each journey.

| Guarantee | Meaning | Example Journey |
|---|---|---|
| Eventual consistency | Replicas may return stale data for a period, then converge if the system stabilizes | Aggregate dashboards, analytics metrics |
| Read-your-writes | A client/session reads back its own prior writes | User updates profile then reloads the page |
| Monotonic reads | Within a session, read versions never regress to an older state previously seen | User navigates across screens of the same profile |
| Monotonic writes | Writes from a client are applied in request order | Sequential updates to an aggregate |
| Causal consistency | If operation B depends on outcome A, readers of B must also see A before or with B | Creating an order then reading order status and reservation |
| Linearizability | Each operation appears to occur at a single point between invocation and response, respecting real-time order | Permission checks or state requiring immediate decisions |
| Serializable transactions | Transaction outcomes match a valid serial order | Multiple transactions writing interrelated data |

Linearizability and serializability are distinct properties. Linearizability describes real-time consistency of concurrent single-object operations; serializability describes equivalence to a serial execution order of multi-operation transactions. A database with serializable transaction isolation does not automatically make all read replicas linearizable.

A service can use read replicas for freshness-insensitive queries while forcing primary reads or read-your-writes mechanisms for journeys immediately following writes. The contract must specify which data, within which session, within what deadline, and after which error types.

## 6. Read-Your-Writes and Session Consistency

When a user writes successfully and reads immediately afterward, a read replica that has not applied the transaction may return stale values. Several strategies address this:

- **Read from primary:** route reads after a write to the primary for a window or for that operation.
- **Session stickiness:** pin the session to the primary or an up-to-date replica.
- **Commit token/position:** return the LSN/GTID/sequence of the write; reads only use replicas that have applied up to that position.
- **Wait-for-replica:** wait for a replica to reach the needed position within a deadline; on timeout, fall back or return an appropriate status.
- **Version check:** response carries a version; the client rejects versions lower than already observed.

Read-your-writes must span caches and API gateways too. If the first request reads from the primary but a stale cache overwrites the response, the contract is still violated.

Do not use fixed sleeps like `wait 500 ms` to guarantee consistency. Lag varies with load and failure modes; a fixed wait wastes latency when lag is low and fails when lag spikes. Use replication positions or version predicates if the database supports them.

## 7. Monotonic Reads and Causal Reads

Monotonic reads prevent a session from seeing a newer version and then seeing an older version. For example, a user reads profile version 12 from replica A, then the next request goes to replica B which has only applied up to version 10. The second result makes the UI “go backward in time.”

Countermeasures:

- Keep the session on the same replica as long as it is not staler than permitted by contract.
- Pass the minimum version/commit token from the previous read.
- Route only to replicas with sufficiently recent applied positions.
- Fall back to the primary when no replica qualifies.
- Prevent caches from returning versions lower than recorded in the session.

Causal reads must preserve causal dependencies. If a user creates an order and then reads that order's reservation, the query must see the causally preceding write. A token can carry commit positions or version dependencies; subsequent requests wait for the replica to apply to that position or read from the primary.

## 8. Read Routing by Lag and Consistency Level

A read router must consider both freshness and capacity. Picking the nearest or lowest-latency replica can cause stale reads if that replica lags heavily.

A routing policy can follow:

1. Determine the consistency requirement of the request.
2. If linearizable/strong reads are required per contract, use the primary or an endpoint with equivalent guarantees.
3. If read-your-writes is needed, check the commit token/version.
4. If eventual consistency is acceptable, pick a replica whose lag is within the freshness budget.
5. If no replica qualifies, fall back to primary, wait within deadline, or return a retryable status per contract.
6. Record endpoint, applied position, and routing reason for investigation.

Do not route to a replica just because health checks pass. Replica readiness must account for replication state, apply progress, query capacity, and current role.

## 9. Freshness Budget and Stale-Read Window

Every eventually consistent journey should have a freshness budget. For example, a dashboard may tolerate data a few seconds old; a payment status screen may require read-your-writes or primary reads.

A freshness budget must define:

- Start point: write commit, event publish, or source update.
- End point: replica apply, query visibility, or client response receipt.
- Unit: time, sequence distance, or version distance.
- Population: all replicas, routed replicas, or a region group.
- Target percentile: p95/p99 or percentage of requests within budget.
- Behavior when budget is exceeded: fall back, wait, return labeled stale data, or reject.

Do not use averages to hide tail lag. One replica lagging by minutes can affect a small fraction of requests yet cause severe business bugs. Monitor max and tail percentiles alongside the count of replicas exceeding thresholds.

## 10. Transaction Snapshots and Caches Can Also Cause Stale Data

Not all stale reads originate from replication. A transaction may hold an old snapshot per its isolation level; an ORM/session cache may return previously loaded objects; an application cache/CDN may not have invalidated yet; or a read router may use a stale endpoint.

When investigating, distinguish:

- Replica has not received/applied the transaction.
- Query is using a snapshot created before the commit.
- Cache key/version has not been invalidated.
- Read routed to another node/region.
- Read-after-write request executed on an old connection/session.
- Transaction isolation allows non-repeatable/old snapshots per semantics.

To verify, record transaction ID/snapshot metadata if available, actual endpoint, cache status, commit token, applied position, and query timestamp. Simply adding replication capacity will not fix stale snapshots or cache invalidation bugs.

## 11. Failover and Consistency After Promotion

When the primary is lost, the system may promote a replica to primary. If the chosen replica has not received or applied all ACKed writes from the old primary, failover can lose transactions or create a divergent data branch.

Steps to verify:

- Is the chosen replica an eligible candidate per policy?
- What is the candidate's applied/persisted position compared to the last commit position?
- Were any ACKed writes not replicated to the candidate?
- Is the old primary fenced so it cannot continue accepting writes?
- Do DNS/service discovery/connection pools switch to the new primary properly?
- Does the read router remove old replicas or unsynchronized nodes?
- After promotion, do other replicas follow the new lineage/leader epoch?
- How are in-flight/unknown transactions classified and reconciled?

Do not merely check whether the database endpoint accepts connections after failover. Reconcile committed data, verify no split-brain occurred, and test read/write paths against the consistency contract.

## 12. Quorum and Limitations of Majority Math

In some replication systems using quorum, read and write quorums can be designed to overlap. In a simple model with $N$ replicas, read quorum $R$, and write quorum $W$, the condition $R + W > N$ creates an intersection in the number of replicas.

However, this formula alone is insufficient to prove consistency for every database. Consider:

- Commit protocol and leader/term/epoch.
- Whether replicas are allowed to serve reads from uncommitted data.
- Whether transactions span multiple keys/partitions.
- Conflict resolution and concurrent writes.
- How replica membership changes when nodes fail.
- Whether reads pass through caches or non-quorum replicas.
- Durability semantics of ACKs and persistence.

Do not blindly apply one key-value store's quorum math to another database just because both have primaries and replicas. Rely on engine documentation and fault tests on the real topology.

## 13. Measuring Replica Lag with Sequences/Positions

Good measurement captures replication positions at the same point in time:

- Primary generated/committed position.
- Replica received position.
- Replica flushed/persisted position.
- Replica applied/replayed position.
- Position/version observed by actual queries if measurable.

Sequence distance can measure unapplied bytes/log records/transactions, though it does not map directly to time when write rates vary. A 100 MB lag might equal a few seconds under low load or many minutes under high load.

Diagnostic PostgreSQL query examples, requiring appropriate permissions and version compatibility:

```sql
-- On primary: current WAL position
SELECT pg_current_wal_lsn();

-- On standby: replayed WAL position
SELECT pg_last_wal_replay_lsn(),
       pg_last_xact_replay_timestamp();
```

The replay timestamp can appear old when the primary has no new transactions; it is not always the “current delay.” Comparing LSNs and inspecting replication status per PostgreSQL version is more reliable. These commands are PostgreSQL examples only; other databases have their own tools/positions such as GTID, log sequence, replication offset, or apply watermark.

## 14. Workload and Test Phases

To test replica lag under load, maintain a reproducible read/write workload and record operation IDs/versions.

Recommended phases:

1. **Baseline:** healthy replication; measure write rate, read latency, applied position, and freshness.
2. **Ramp-up:** increase write rate, transaction size, or concurrency in steps.
3. **Fault onset:** introduce network delay/loss, replica CPU/I/O pressure, or pause apply per scenario.
4. **Lag growth:** continue writes and measure lag growth rate, stale-read rate, and routing behavior.
5. **Fault removal:** restore network/resources and verify replication resumes.
6. **Catch-up:** measure apply throughput, remaining lag, and time until replicas meet the freshness budget.
7. **Post-recovery:** continue workload to verify lag does not rebound and session consistency holds.
8. **Reconciliation:** compare the operation ledger, primary, and replicas once the consistency predicate is satisfied.

With an open-loop workload, record offered write/read rates and achieved throughput. If the generator slows itself down when the database lags, lag may look artificially smaller because input load dropped. Monitor the load generator as well to ensure it does not become the bottleneck.

## 15. Fault Injection Matrix

| Scenario | Fault Created in Test Environment | Behavior to Verify |
|---|---|---|
| Network latency | Add delay between primary and replica | Lag growth is measurable; stale reads blocked per contract |
| Packet loss/disconnect | Interrupt replication channel | Replica transitions state properly; primary behaves per sync/async policy |
| Replica CPU saturation | Increase query load or competing CPU | Apply lag and query latency observed; router avoids overly stale replicas |
| Replica storage throttling | Throttle I/O on test volume | Persist/apply lag distinguished; backlog is not masked |
| Primary write burst | Increase transaction rate/size | Capacity thresholds, lag growth, and admission/routing measured |
| Long-running transaction | Hold transaction/snapshot open per plan | Impact on apply/cleanup/retention identified |
| Replica restart | Restart a test replica | Catch-up, role, and read eligibility are correct |
| Primary failover | Promote replica per runbook | Acknowledged writes, fencing, and read/write routing are correct |
| Replica rejoin | Bring old replica back | Replica catches up on lineage/epoch before serving reads |
| Cache invalidation delay | Delay invalidation in test | Stale cache distinguished from replica lag |

Do not cause partitions or failovers on production/shared clusters without an approved scope and runbook. Use test topologies, reproducible datasets, and stoppable fault injectors.

## 16. Stale Reads Under Lag: Testing Against the Consistency Contract

A test should write unique markers and then perform various types of reads:

- Read primary immediately after commit.
- Read each replica immediately after commit.
- Read within the same session across multiple replicas.
- Read after the replica reports receiving the log but before apply.
- Read after the apply position passes the commit token.
- Read through caches and actual API paths.

For each read, store:

- `operation_id`/`write_id` and expected version.
- Commit position/LSN/GTID if available.
- Replica ID, role, received/applied position.
- Transaction snapshot or isolation level.
- Cache hit/miss and cache version.
- Query result and timestamp.
- Routing decision and consistency mode.

Define assertions per contract:

- Read-your-writes: returned version is not lower than the just-committed version.
- Monotonic reads: returned version does not decrease within the same session.
- Causal read: committed dependency version is present before reading dependent results.
- Eventual consistency: replicas converge within the freshness budget after the fault ends and write rate stabilizes.
- Strong read: results adhere to the guarantee promised by the database endpoint/read mechanism.

Do not demand that an async replica return fresh data instantaneously if the contract allows eventual consistency. Instead, test lag bounds and application behavior during the stale window.

## 17. Read Routing and Fallback When Replicas Are Too Stale

When replicas exceed the freshness budget, the application can:

- Route freshness-sensitive reads to the primary.
- Wait for a replica to reach the minimum commit position within a deadline.
- Pick another replica that has caught up.
- Return a stale response with a label/version if business rules permit.
- Reject/retry the request if consistency cannot be guaranteed.

Fallback needs limits so it does not overload the primary. If all reads shift to the primary during replica lag, the primary can saturate and spike write latency, causing a wider outage. Measure fallback rate, primary read headroom, and admission control.

A token-based policy can work as follows:

```text
write_result = commit_write()
required_position = write_result.commit_position

for replica in eligible_replicas:
    if replica.applied_position >= required_position:
        return read_from(replica)

if deadline_not_expired:
    wait_for_replica_progress()
else:
    return read_from_primary_or_apply_business_fallback()
```

This is pseudocode. Positions must belong to the same reference frame/lineage; do not compare tokens across different primary epochs or clusters unless the database defines that comparison.

## 18. Data Reconciliation After Catch-Up and Failover

After replicas catch up, reconcile the data. Seeing the lag metric drop to zero does not prove every row/event is accurate.

Steps:

1. Lock in the write set/operation ledger for the test window.
2. Wait for replication to satisfy the defined position/predicate.
3. Compare record counts and sets of committed IDs.
4. Compare versions/checksums or hashes by partition/range if appropriate.
5. Check foreign keys, uniqueness, aggregate invariants, and data relationships.
6. Look up unknown or in-flight transactions at the time of failover.
7. Verify no writes were lost or applied twice.
8. Verify caches/read models were invalidated/rebuilt.

Row count is only a preliminary check: one missing record and one duplicate record can keep the total count unchanged. Use keys/IDs and business invariants. For large datasets, split by partition/range and use checksums that trace mismatches back to records.

## 19. SLI/SLO for Replica Lag and Stale Reads

SLIs should reflect both the replication engine and user journeys:

| SLI | How to Measure | Meaning |
|---|---|---|
| Apply lag | Primary committed position vs. replica applied position | Distance of data not yet visible |
| Transport/persist lag | Generated/received/flushed positions | Identifies which replication layer is slow |
| Freshness age | Age of newest data per trusted measurement source | Freshness of read replicas |
| Stale-read rate | Reads violating version/freshness contract / total checked reads | User impact |
| Read-your-writes success | Sessions reading back the just-committed version | Reliability after writes |
| Monotonic-read violation | Sessions receiving a version lower than previously seen | Detects backward reads |
| Replica eligibility | Fraction of time replicas are eligible to receive reads | Quality of read capacity |
| Catch-up duration | Time from fault removal to freshness predicate | Replica recovery time |
| Reconciliation mismatch | Missing/duplicate/version/invariant mismatches | Correctness after convergence |

SLOs must state population, read class, freshness budget, percentile, and failure window. Illustrative example: 99.9% of dashboard queries read data no older than 5 seconds; 100% of read-your-writes in the payment journey see the just-committed version; replicas re-enter the read pool only after their applied position meets the threshold. Actual figures must stem from the business contract and capacity.

Do not set a single “replication lag under 1 second” SLO for all journeys if some journeys need stronger consistency while dashboards tolerate higher delay.

## 20. RTO and RPO in Replication

RPO should be measured via writes that were ACKed yet absent after failure/promotion. With asynchronous replication, some writes committed on the primary may not have reached the promoted replica; the data loss window depends on replication lag at the time of failure and the ACK contract.

RTO must specify an end predicate:

- New primary promoted and accepting writes.
- Read routing stabilized and no longer calling the old node.
- Eligible replicas returned to the read pool.
- Read-your-writes/monotonic reads restored to contract.
- Backlog and data reconciliation completed if required by business rules.

Record milestones separately: `time_to_detect`, `time_to_promote`, `time_to_write_ready`, `time_to_read_ready`, `time_to_freshness_restore`, and `time_to_reconcile`. Process/endpoint health does not automatically mean RTO is met.

## 21. Practical Example: Updating Order Status and Reading from a Replica

An Order Service updates an order from `PENDING` to `CONFIRMED` on the primary. The order details page reads from a read replica to offload traffic. Under normal conditions, the replica catches up quickly; when replication lag spikes, users may still see `PENDING` after the update API returned success.

**Hypothesis:** aggregate dashboards can use eventual consistency within the freshness budget; the order confirmation page must guarantee read-your-writes. If the replica has not applied the commit token, the router waits within deadline or falls back to the primary. Once the replica recovers, it returns to the read pool only after meeting the eligibility predicate.

**Preparation:** record database version, topology, replication mode, router policy, cache policy, isolation level, write rate, and SLOs. Each update carries `order_id`, `operation_id`, and an increasing version.

**Baseline:** run interleaved updates/reads; measure commit position, replica apply position, stale-read rate, p99, and fallback rate.

**Fault:** inject network delay or throttle I/O on a test replica. Continue writes and reads. Record reads from each replica, cache, and primary.

**Observation:** was read-your-writes violated? Did monotonic reads regress in version? Did the router send freshness-sensitive reads to the stale replica? Did fallback overload the primary?

**Recovery:** remove the fault, measure catch-up rate, wait for the applied position to pass the commit token, and return the replica to the pool per policy. Sustain workload to detect lag rebound.

**Reconciliation:** compare order ID/version/state on primary and replica after catch-up; verify no missing or repeated updates, caches invalidated, and business invariants hold. PASS when freshness/consistency contracts and SLI/SLO/RTO/RPO are met.

## 22. Replica Lag Test Plan Template

```yaml
replica_consistency_experiment:
  experiment_id: order-read-replica-lag-01
  scope:
    environment: isolated_test
    primary: approved_primary
    replicas: approved_replica_set
    read_router: approved_router
  contract:
    eventual_freshness_budget: approved_duration
    read_your_writes: required_for_order_confirmation
    monotonic_reads: required_within_session
    rto_target: approved_duration
    rpo_target: approved_loss_window
    invariants:
      - acknowledged_primary_write_survives_defined_failure
      - session_version_never_moves_backward
      - no_missing_or_duplicate_order_update
  workload:
    model: open_loop
    write_rate: approved_rate
    read_rate: approved_rate
    session_mix: approved_mix
    continue_during_recovery: true
  fault:
    type:
      - replication_network_delay
      - replica_io_pressure
    fault_id: replica-lag-01
    target: approved_test_replica_path
  measurements:
    - primary_committed_position
    - replica_received_flushed_applied_positions
    - apply_lag_and_freshness_age
    - stale_read_and_monotonic_violation_rate
    - read_router_decision_and_fallback_rate
    - primary_and_replica_read_latency
    - catch_up_duration
    - post_recovery_reconciliation_mismatch
  acceptance:
    read_consistency_contract_pass: true
    freshness_within_budget: true
    replica_eligible_only_after_catch_up: true
    rto_rpo_within_target: true
    final_data_invariants_pass: true
  stop_conditions:
    - out_of_scope_database_impact
    - primary_capacity_safety_threshold_exceeded
    - acknowledged_write_loss_detected
    - split_brain_or_unfenced_primary
    - evidence_collection_failure
```

Values prefixed with `approved_*` are placeholders to be replaced with actual topology, contract, and thresholds. The template is not a default production configuration.

## 23. PASS, FAIL, and INCONCLUSIVE

**PASS** when:

- Replication mode, ACK point, and consistency contract are defined per exact database/version/configuration.
- Faults are verified and workload meets targets.
- Replica lag is measured at appropriate receive, persist, apply, and visibility milestones.
- Read routing meets freshness/read-your-writes/monotonic/causal requirements for each journey.
- Stale replicas do not receive freshness-sensitive reads outside contract.
- Primary fallback and wait policies do not cause overload or exceed deadlines.
- Replicas catch up within the freshness budget and are marked eligible only after satisfying predicates.
- ACKed writes are preserved per the failure contract; reconciliation finds no out-of-threshold mismatches.
- RTO/RPO, SLI/SLO, and final invariants are met.

**FAIL** when:

- Read-your-writes or monotonic reads are violated despite contract requirements.
- A replica receives routed traffic before meeting eligibility/freshness predicates.
- ACKed writes are lost after failover beyond RPO/contract.
- Lag grows unbounded or fails to catch up because apply rate does not exceed write rate.
- Fallback overloads the primary and triggers a cascade.
- Reconciliation detects missing, duplicate, or version conflicts outside contract.
- Split-brain or stale primary continues accepting writes.

**INCONCLUSIVE** when:

- Fault or replica role/position cannot be verified.
- No operation/version ledger exists to verify stale reads.
- Clock skew or missing telemetry renders lag measurements unreliable.
- Workload generator fails to meet targets.
- Cache/snapshot behavior is not isolated from the replication path.
- No authoritative source exists for reconciliation.

Do not conclude PASS merely because replicas report healthy or the lag metric hits zero. Check consistency against session/business contracts and reconcile data after catch-up/failover.

## 24. Stop Conditions and Safety

Run fault injection only on test topologies or approved scopes. Stop conditions should include:

- Fault spreads to out-of-scope primaries/replicas or tenants.
- Primary read/write saturation exceeds stop thresholds.
- Replication log retention/storage approaches safety limits.
- Signs of split-brain, dual primaries, or unclear leader epoch.
- Evidence of ACKed write loss exceeding test limits.
- Replicas fail to catch up within the maximum defined time.
- Read router keeps sending freshness-sensitive traffic to stale replicas.
- Loss of artifacts/operation ledger needed to verify data.

When stopping, remove faults per runbook, protect the primary and replication logs, preserve position/role evidence, stop routing to ineligible replicas, and perform reconciliation. Do not delete replication slots/logs or manually promote nodes just to turn metrics green before determining data impact.

## 25. Common Pitfalls

- **Treating a healthy replica as caught up.** Process health does not measure apply position or freshness.
- **Measuring lag by timestamp alone.** Clock skew and an idle primary can distort readings.
- **Equating received with applied.** A replica may have received the log while queries still cannot see the data.
- **Using fixed sleeps after writes.** Lag varies with load and offers no guarantee.
- **Routing all reads to healthy replicas.** A healthy replica may hold data staler than the contract allows.
- **Omitting read-your-writes.** Users see recently written state disappear.
- **Confusing linearizability with serializability.** The two guarantees solve different problems.
- **Applying quorum formulas mechanically.** Protocols and failure models dictate actual semantics.
- **Ignoring caches and transaction snapshots.** Stale reads may not originate from replication.
- **Falling back all reads to the primary.** Can cause overload during widespread lag.
- **Returning a replica to the pool immediately after restart.** It may not have caught up or may follow an old lineage.
- **Comparing only row counts.** Fails to detect missing and duplicate records that cancel out in totals.
- **Equating zero lag with data integrity.** Reconcile IDs, versions, and invariants.

Replica lag and stale reads are problems of when data is received, persisted, applied, and visible across each read path. Testing must define the consistency contract per journey, measure replication positions instead of relying on a single timestamp, and verify the router handles lagging replicas properly. Once faults end, replicas should only receive appropriate traffic after passing freshness predicates; data must be reconciled by operation ID, version, and invariant. Only when read behavior, failover, SLI/SLO, and RTO/RPO all meet the contract does the team have evidence that the system handles replica lag reliably.
