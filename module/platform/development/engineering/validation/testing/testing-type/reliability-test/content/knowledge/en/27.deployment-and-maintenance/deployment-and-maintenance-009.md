# Verifying Whether Maintenance Operations Lose or Duplicate Business Operations

## Learning Objectives

After this lesson, learners can:

- Identify maintenance operations that can interrupt in-flight requests, transactions, messages, or running jobs.
- Distinguish lost operations, duplicate processing, partial processing, and unknown outcomes after a process stops.
- Design draining, graceful shutdown, checkpoints, acknowledgments, and idempotency to protect in-flight work.
- Test rolling restarts, scale-ins, deploys, node maintenance, migrations, and background maintenance tasks.
- Reconcile confirmed transactions before and after maintenance using transaction IDs, idempotency keys, and business invariants.
- Verify SLIs/SLOs, data, and evidence showing maintenance neither loses nor duplicates business operations.

## 1. Why Maintenance Operations Can Lose or Duplicate Business Operations

Maintenance is often viewed as routine operational work: deploying a new version, restarting processes, replacing nodes, scaling in, rotating credentials, upgrading databases, reindexing, or running migrations. Yet each operation can interrupt a request, transaction, or worker right in the middle of processing business logic.

A process may stop after accepting a request but before committing data. A worker may commit a transaction successfully yet crash before acknowledging the broker. A client observes a timeout and retries, executing the same operation a second time. A migration job may update part of the dataset and get restarted; without checkpoints or idempotency, the next run may skip or double-apply records.

Failure modes to distinguish:

- **Lost operation:** an operation accepted or confirmed per contract has no corresponding business outcome.
- **Duplicate operation:** a single logical operation produces multiple outcomes or side effects.
- **Partial operation:** some steps completed while others remained unexecuted or uncompensated.
- **Unknown outcome:** the system does not know whether the operation committed, often because a response/ack was lost after processing.
- **Out-of-order operation:** steps or events are applied in the wrong business order.

Maintenance testing must prove these cases are handled per contract. Checking only that a process restarted cleanly or a pod flipped Ready does not prove business operations were preserved.

## 2. Defining Business Confirmation Boundaries

Before testing, pinpoint exactly when the system is permitted to report success to users or upstream callers. A request may traverse:

```text
Client sends request
       |
       v
Service receives and authenticates
       |
       v
Write transaction / create durable work item
       |
       v
Commit or durable acknowledgment
       |
       v
Execute subsequent side effects (if any)
       |
       v
Return response / acknowledgment
```

Actual ordering depends on architecture. For example, an API returning `202 Accepted` may confirm only that work was durably enqueued, not that final business processing finished. An API returning `200` after a database commit can represent durable success per contract, provided commit semantics and storage durability hold.

Specify clearly:

- At what point a request is considered received.
- At what point work is considered durably persisted.
- At what point business processing is considered complete.
- Which side effects sit inside the transaction and which are asynchronous.
- Under what conditions clients/workers may retry.
- How status is queried if responses or acknowledgments are lost.

Without defining this boundary, tests may falsely flag a timed-out request as lost data even though the transaction committed, or treat an in-memory queued request as safe even though a process restart drops it.

## 3. Inventorying Maintenance Operations and Interruption Points

Do not test deployments alone. These activities can impact in-flight work:

| Maintenance Operation | Potential Interruption Point | Business Risk |
|---|---|---|
| Rolling restart / rolling deployment | Process receives SIGTERM, pod replaced, connections closed | In-flight requests severed or client retries create duplicates. |
| Scale-in / node drain | Instance removed from service or scheduler moves workloads | Active workers killed, messages reprocessed or lost. |
| Database upgrade | Connection resets, aborted transactions, failovers, or long locks | Ambiguous commit outcomes, transaction timeouts, or partial writes. |
| Schema migration | Data and code run concurrently on mismatched schemas | Old/new requests misread data, migrations rerun or skip records. |
| Reindex / cache rebuild | Reading snapshot and applying deltas while data mutates | Indexes miss updates or overwrite newer state. |
| Credential/certificate rotation | Old connections expire while processes hold stale credentials | Requests fail mid-way, retry, or workers lose connectivity. |
| Message broker restart | Consumer rebalances, connection resets, unsent acknowledgments | Messages redelivered or offsets/checkpoints advance improperly. |
| Log compaction / cleanup | Old data purged per retention or checkpoint | May erase data needed for replay or reconciliation. |
| Maintenance jobs / batches | Jobs stopped between batches or running concurrently unexpectedly | Records skipped, double-updated, or inconsistent state. |

For each operation, identify targets, scope, duration, involved processes/workers, potentially impacted business types, and stop conditions. Include both human-triggered maintenance and automation such as autoscaling, node replacement, and scheduled jobs.

## 4. Graceful Shutdown and Draining Before Stopping Processes

### 4.1 Readiness First, Stop New Intake

When an instance enters maintenance, remove it from traffic intake before terminating the process. A common sequence:

1. Mark instance unready or stop accepting new requests.
2. Wait for load balancer/service discovery updates and drain connections per policy.
3. Allow in-flight requests to finish within the grace period.
4. Stop pulling new jobs/messages.
5. Complete or checkpoint in-progress work.
6. Close connections, flush required logs/metrics, and exit.

Readiness removal does not stop all requests instantly. Clients may hold persistent connections, proxies have propagation delay, and some requests were already dispatched before Ready changed. Therefore, enforce deadlines and safe handling for late-arriving requests.

### 4.2 SIGTERM, Grace Periods, and Forced Termination

In Linux/container environments, orchestrators typically send a termination signal before force-killing processes after a grace period. Applications must handle shutdown signals to halt new intake and complete current work.

Illustrative Java example:

```java
@PreDestroy
public void shutdown() {
    acceptingNewWork.set(false);
    requestExecutor.shutdown();

    try {
        if (!requestExecutor.awaitTermination(20, TimeUnit.SECONDS)) {
            requestExecutor.shutdownNow();
        }
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        requestExecutor.shutdownNow();
    }
}
```

This is only a simplified example. Production systems must coordinate readiness, listeners, workers, transaction managers, message consumers, and an overall deadline. `shutdownNow()` only sends interrupts; it does not guarantee operations stopped immediately or transactions rolled back. Any interrupted work still needs safe retry/reconciliation mechanisms.

Grace periods must cover legitimate work yet stay bounded. Too short kills requests mid-transaction; too long stalls rollouts or node maintenance. Measure tail processing durations and define expiration behavior.

### 4.3 Draining Connections and Open Requests

When a process stops, connection pools and sockets may close. Verify:

- Do in-flight requests receive responses before connections close?
- Do clients retry on connection resets?
- Do retries preserve the same idempotency key?
- Do database transactions commit or roll back cleanly?
- Can committed requests with lost responses be queried by transaction ID?
- Does the load balancer route new requests to draining instances?

Never assume a closed connection means a transaction did not commit. Network drops right at commit time commonly create unknown outcomes requiring reconciliation.

## 5. Protecting Background Workers and Message Processing

Background workers handle asynchronous tasks and may restart at any stage. Separate message receipt, processing start, data commit, and acknowledgment.

### 5.1 Acknowledge After Durable Outcomes

For at-least-once consumers, a typical sequence is:

1. Receive message.
2. Check message ID and idempotency key.
3. Execute business transaction.
4. Commit durable outcome.
5. Send acknowledgment or commit offset.

If the worker dies after step 4 but before step 5, the broker may redeliver the message. Consumers must handle duplicates safely via unique constraints, inbox/deduplication tables, or idempotent handlers.

If acknowledgment occurs before durable persistence, the worker may die after ack and the message is never redelivered despite incomplete business work. That creates a data-loss window.

### 5.2 Visibility Timeouts and Leases

Some queues hide messages for a visibility timeout after consumer receipt. If processing exceeds that timeout, the message reappears and another worker may process it concurrently. Extending timeouts infinitely is also poor because a dead worker leaves messages stuck too long.

Determine:

- Processing p95/p99 latency and maximum permitted duration.
- How leases/visibility timeouts are renewed while work progresses.
- Fencing or lease tokens so stale workers cannot write after lease expiry.
- Idempotency when messages redeliver.
- Retry, dead-letter, and failed-message recovery policies.

### 5.3 Checkpointing Long-Running Work

For multi-batch jobs, checkpoints must reflect committed work. Writing checkpoints before durable outcomes can lose data; writing after commit can cause batch re-execution if the process dies between steps. The latter requires idempotency or combining data and checkpoints in one transaction.

Checkpoints should include job ID, partition/range, version, timestamp, and status. Upon restart, workers must resume from confirmed checkpoints and inspect the last batch to resolve ambiguous outcomes.

## 6. Idempotency and Deduplication to Prevent Duplicate Business Effects

Idempotency means repeating the same logical operation produces no extra side effects beyond the intended outcome. It is essential because maintenance can drop responses, prompting clients or brokers to resend work.

Common techniques:

- Client- or upstream-generated idempotency keys kept stable across retries.
- Unique constraints on transaction IDs or business keys.
- Inbox/deduplication tables storing processed message IDs.
- Outboxes publishing events after business transactions commit.
- Version checks or compare-and-set to reject stale updates.
- Status lookup APIs by idempotency key when clients do not know commit outcomes.

Example idempotency table:

```sql
CREATE TABLE processed_operations (
    idempotency_key VARCHAR(100) PRIMARY KEY,
    operation_type VARCHAR(50) NOT NULL,
    result_reference VARCHAR(100),
    completed_at TIMESTAMP NOT NULL
);
```

This example illustrates structure only. Recording the idempotency entry and applying business mutations must occur in the same transaction or an equivalent protocol. If deduplication records write after side effects, a crash between steps leaves retries free to duplicate.

Idempotency keys need explicit scopes, retention periods, and semantics. Expiring too early while clients still retry permits re-execution. Failing to scope keys by tenant or operation type can accidentally conflate distinct valid requests.

## 7. Safe Database Maintenance and Schema Migrations

Migrations may run while old and new application versions serve concurrently. Incompatible schema changes can fail requests or produce partial updates.

### 7.1 Expand-and-Contract

A common strategy:

1. **Expand:** add new columns/tables/indexes in a way old code keeps working.
2. **Deploy compatible code:** new version reads/writes both old and new schemas as needed.
3. **Backfill:** migrate data in checkpointed, idempotent batches.
4. **Verify:** reconcile counts, hashes, nullability, and business invariants.
5. **Switch reads/writes:** gradually shift to the new structure.
6. **Contract:** drop old structures only after zero instances or consumers depend on them.

Do not drop columns or alter semantics as soon as a new version deploys if old processes, background jobs, or rollback paths still use the old schema.

### 7.2 Resumable Backfills

Backfills should process bounded batches, checkpoint after batch commits, and perform idempotent updates. If a process restarts:

- Committed batches must not produce duplicate side effects.
- Uncommitted batches must be retriable.
- Checkpoints must not advance ahead of data.
- Individual record errors must not lose track of the batch if policy calls for per-record retries.
- Metrics should track processed, skipped, failed, retried, and oldest pending items.

### 7.3 Locks and Transaction Duration

Long lock-holding migrations block requests and spike timeouts. Measure lock waits, transaction durations, replication lag, and impact on active queries. If a migration cannot run online, schedule a maintenance window, drain writes, or announce read-only mode.

## 8. Other Maintenance Operations and Business Risks

### 8.1 Reindexing and Rebuilding Derived Data

During reindexing, source data may mutate while snapshots are scanned. Without capturing deltas or using watermarks, the new index misses post-snapshot updates. Safe workflows typically use a snapshot point, change log/delta stream, replay to watermark, and alias/traffic cutover after reconciliation.

### 8.2 Rotating Credentials or Certificates

Credential rotation can break new connections while existing connections stay alive. Revoking old credentials too early drops active workers mid-transaction. Use overlap windows, staged rollouts, verify clients switched to new credentials, and only then revoke old ones.

### 8.3 Broker Restarts or Consumer Rebalances

Rebalances can interrupt consumers mid-processing. Test offset commits, message redelivery, in-flight handling, and deduplication. Never commit offsets before durable output if at-least-once semantics apply.

### 8.4 Scale-In and Node Draining

When scaling down capacity, schedulers may evict pods/workers during high queue depth. Check drain timeouts, disruption budgets, remaining replicas, worker concurrency, and backlog catch-up capacity. A node drain coinciding with a dependency failover can have far greater impact than either event alone.

## 9. Designing Controlled Maintenance Tests

### 9.1 Building a Pre-Maintenance Transaction Ledger

Test harnesses should record every confirmed business operation. A reconciliation record can include:

| Field | Meaning |
|---|---|
| `transaction_id` | Unique operation ID. |
| `idempotency_key` | Key preserved across retries. |
| `business_key` | Order ID, payment reference, or entity ID. |
| `ack_state` | Confirmed, accepted, rejected, or unknown. |
| `acknowledged_at` | UTC timestamp of confirmation. |
| `expected_effects` | Records, events, objects, or side effects that must exist. |
| `payload_hash` | Canonical content hash for comparison. |

Keep the ledger outside the process or system being restarted. If the harness and service write to the same database and that database undergoes testing, evidence can be lost alongside the target.

### 9.2 Generating Load and Triggering Maintenance

1. Record baseline SLI/SLO, request rates, latency, queues, worker counts, and error rates.
2. Generate representative workloads mixing short requests, long requests, write transactions, and background jobs.
3. Log transaction IDs, idempotency keys, and acknowledgment states.
4. Trigger exactly one maintenance operation within the defined scope.
5. Observe readiness, draining, process termination, connection resets, retries, and message redeliveries.
6. Continue sending planned load to test new requests during instance replacement.
7. Once maintenance finishes, reconcile the ledger against databases, brokers, objects, and side effects.
8. Check for duplicate, missing, partial, and unknown operations.
9. Repeat across different failure points if hypotheses require.
10. Verify backlogs drain, SLIs return to targets, and zero old workers keep writing data.

### 9.3 Fault Injection at Critical Points

Points to simulate in test environments:

- Stop process after receiving request but before commit.
- Stop process after commit but before returning response.
- Stop worker after commit but before broker acknowledgment.
- Reset connections mid-transaction.
- Trigger scale-in while queues carry backlog.
- Restart brokers while consumers process messages.
- Stop backfill between batches or after commit before checkpoint.
- Make caches/indexes unavailable during maintenance rebuilds.

Each scenario needs targets, duration, intensity, sample counts, stop conditions, and fault-removal steps. Never kill production processes or databases without approval and corresponding operational runbooks.

## 10. Pass/Fail Criteria for Maintenance

| Criterion | Pass | Fail |
|---|---|---|
| Confirmed transactions | All confirmed durable transactions have accurate outcomes post-maintenance. | Confirmed transactions are lost or unreconcilable. |
| Duplicate transactions | Retries/redeliveries create zero duplicate side effects. | Same logical operation creates multiple orders, charges, events, or updates. |
| Ambiguous transactions | Queried and classified before retrying. | Blind retries or marking success/failure without evidence. |
| Workers/jobs | Safe checkpoints, leases, and resumption. | Jobs skip batches or double-process uncontrollably. |
| Schema/data migrations | Data satisfies invariants and code stays compatible during rollout. | Missing records, schema errors, or non-resumable migrations. |
| Service availability | Error rates/latency stay within guardrails or contractually defined degraded modes. | Breaches SLO beyond thresholds or uncontrolled loss of critical functions. |
| Resource recovery | Queues/backlogs drain and pools/threads stabilize. | Queues grow endlessly, workers leak, or resources are not freed. |
| Evidence | Traceable ledgers, logs, metrics, and timelines exist. | Cannot determine which operations were lost/duplicated. |

Without an independent ledger or clear acknowledgment semantics, record `inconclusive` for unprovable aspects. Never mark a test pass merely because the process restarted cleanly.

## 11. Example: Rolling Restart of Payment-Processing Workers

Suppose a worker pool pulls messages requesting payment confirmation. Each message carries a `paymentReference` and idempotency key. The worker updates the database and then acknowledges the broker.

A rolling restart can hit at different instants:

**Case A — worker stops before commit:** transaction rolls back or never starts. Broker redelivers the message. A new worker processes it once and completes. This is valid if no external side effects occurred.

**Case B — commit succeeds, worker stops before acknowledgment:** broker redelivers the message. The new worker checks the idempotency key, sees the payment is already confirmed, does not charge again, and acks the message. This is why deduplication must be durably committed alongside the business transaction.

**Case C — ack before commit:** worker stops after ack but before commit. Broker does not redeliver, while the payment remains un-updated. This bug causes lost business operations.

**Case D — external provider charged, database did not record outcome:** outcome is unknown. The new worker must query the provider by payment reference/idempotency key before issuing a new charge.

In testing, maintain an independent transaction ledger, trigger restarts across each window, and reconcile payment records, provider references, broker offsets, and acknowledgments. Verify actual charge counts via provider sandboxes or authoritative sources—not simply by counting worker function invocations.

## 12. Metrics and Evidence to Collect

| Category | Metrics/Evidence | Questions to Answer |
|---|---|---|
| Maintenance | Start/end times, targets, versions, operator/automation ID | What operation occurred and across what scope? |
| Lifecycle | SIGTERM, grace periods, forced kills, restart counts, readiness | Did processes drain and exit cleanly? |
| Requests | In-flight, completions, timeouts, resets, retries, duplicate requests | How were active requests handled? |
| Transactions | Commits/rollbacks, transaction IDs, unknown outcomes | Were business effects durably persisted? |
| Workers/brokers | Message deliveries, acks, redeliveries, offsets, leases, checkpoints | Was work lost or duplicated? |
| Migrations | Batch counts, checkpoints, failed/skipped/retried records | Are backfills resumable and reconcilable? |
| Data correctness | Missing, duplicate, state mismatches, invariant checks | Are final outcomes accurate? |
| Resources | Threads, connections, file descriptors, queue depth/age, memory | Were resources freed and did backlogs drain? |
| Service level | Availability, error rates, p95/p99, business success | How long were SLIs/SLOs impacted? |

Propagate correlation IDs and transaction IDs across logs/traces. Store timestamps in UTC with clock sources noted; use sequences/offsets for ordering when possible. Avoid logging raw payloads, credentials, or unnecessary personal data.

## 13. Post-Maintenance Recovery

Once new processes or nodes run, do not immediately declare the entire system stable. Check:

- New instances receive traffic properly and old instances no longer accept new work.
- Connection pools rebuild within limits without stale connections.
- Workers resume from valid checkpoints without two owners processing the same partition/job.
- Outboxes, queues, retries, and dead-letters are handled per policy.
- Caches/indexes update or rebuild to the watermark.
- Migrations finished or stand in a safely resumable state.
- Unknown transactions are reconciled.
- SLIs/SLOs return within thresholds across the defined stabilization window.

If maintenance grew backlogs, measure drain time and oldest message age. Dropping queue depth is insufficient if messages routed to dead-letters or were skipped. Verify completed work counts and business invariants.

## 14. Common Errors

| Error | Consequence | Fix |
|---|---|---|
| Checking only pod Ready after deploy | Misses requests or workers interrupted mid-operation. | Inspect transaction ledgers, queues, and business invariants. |
| Stopping processes immediately on command | New requests still arrive or active work gets killed. | Mark unready, drain, stop intake, and shut down with deadlines. |
| Acking messages before commit | Messages lost if workers die between steps. | Commit durable outcomes before acking per broker semantics. |
| Committing then dying before ack without dedupe | Redeliveries create duplicate business effects. | Idempotency keys, unique constraints, or inbox pattern. |
| Retrying with unknown commit outcomes | Can execute side effects a second time. | Query transaction/provider references before retrying. |
| Checkpointing before durable persistence | Workers skip uncommitted work. | Commit data before checkpointing or share a transaction. |
| Non-idempotent migrations | Mid-way restarts apply updates twice. | Batched checkpoints, versioning, and idempotent transforms. |
| Checking only one instance | Misses old workers or other nodes still accepting work. | Inspect all targets, schedulers, consumers, and routing. |
| Not waiting for backlogs to drain | System declared stable while pending work piles up. | Monitor queue age, DLQs, and business completions. |

## 15. Pre-Acceptance Checklist

- [ ] Intake, durable acceptance, and business completion boundaries are defined.
- [ ] Maintenance operations and interruption points are inventoried.
- [ ] Readiness removal, draining, shutdown signals, and grace periods are verified.
- [ ] In-flight requests and connection resets have explicit retry/unknown behavior.
- [ ] Workers ack after durable outcomes under chosen semantics.
- [ ] Message redelivery, lease expiry, and checkpoints are tested.
- [ ] Idempotency/deduplication protects side effects on retries.
- [ ] Migrations/backfills are checkpointed and safely resumable.
- [ ] An independent ledger records confirmed transactions before and during maintenance.
- [ ] Missing, duplicate, partial, and unknown operations are reconciled.
- [ ] Threads, connections, file descriptors, and queues are freed/drained properly.
- [ ] SLIs/SLOs and business invariants pass post-maintenance.
- [ ] Timelines, logs, metrics, transaction IDs, and re-verification evidence exist.

## Conclusion

Maintenance operations can interrupt requests, transactions, messages, and background jobs at various moments; the most dangerous bugs typically sit between commit and response/acknowledgment. Define business confirmation boundaries, enforce bounded draining and shutdown, checkpoint in proper order, apply idempotency/deduplication, and reconcile ambiguous outcomes. Testing must inject faults across every maintenance window, compare transaction ledgers against resulting data and side effects, and verify queues, resources, and SLIs/SLOs return to steady state.
