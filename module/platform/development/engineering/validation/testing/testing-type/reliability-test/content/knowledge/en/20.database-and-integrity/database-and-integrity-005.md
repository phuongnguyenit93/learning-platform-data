# Verifying Acknowledged Data Is Not Lost Beyond Allowable Targets

After a database, broker, or storage incident, a system may restart and resume accepting requests while still having lost a portion of earlier data. Therefore, recovery testing must verify that what was acknowledged to callers prior to the incident still survives after recovery. Checking only that the database is healthy, a replica became primary, or the API returns HTTP 200 does not prove data was preserved.

**Acknowledged data** is data whose completion the system has reported to the caller under its contract—such as a committed transaction, a producer receiving an acknowledgement with defined durability semantics, or an API returning success after writing. If that data disappears after a crash/failover beyond the allowed data-loss limit, the system has violated its durability commitment.

Tests must pinpoint the exact milestone considered acknowledged, record every operation that received acknowledgement, inject incidents under load, recover the system, and reconcile each operation against the source of truth. Conclusions must distinguish unsent data, sent but unacknowledged data, acknowledged data, and indeterminate outcomes caused by lost responses.

## 1. Purpose of Testing Acknowledged Data

The goal is to prove that data acknowledged by the system is not lost beyond the RPO target and durability contract. Key questions:

- When is a caller permitted to consider a write operation successful?
- Does the acknowledgement guarantee the data committed, flushed to storage, or replicated to a quorum?
- Which operations received acknowledgements before the fault timestamp?
- After recovery, do those operations still exist and remain readable?
- Were any operations lost, duplicated, reordered, or present only on a failed node?
- Which data was unacknowledged and permitted to be lost or retried per contract?
- How are the start and end points of RPO defined?
- Is there sufficient independent evidence to prove the result?

Do not infer durability from generic status codes. One API may return success right after writing to a memory buffer, while another only returns success after a transaction commits under synchronous configuration. The same word “success” can represent different levels of guarantee.

## 2. Distinguishing Stages of a Write Operation

A write operation may pass through multiple states. Define each state according to the actual system:

1. **Created:** application creates the logical operation and operation ID.
2. **Submitted:** request is sent to the database, broker, or storage service.
3. **Received:** server received the request.
4. **Accepted:** server accepted the request for processing, potentially only in memory/queue.
5. **Committed:** transaction or logical operation committed per system semantics.
6. **Durable locally:** data is durably written to storage per configured guarantee.
7. **Replicated:** data is transmitted to replicas or quorum per policy.
8. **Acknowledged:** caller receives confirmation of success per API contract.
9. **Observed:** data can be read back from the read path or source of truth.

Not every system has all these states or follows the exact same order. For instance, a broker may acknowledge after the leader writes to its local log but before followers replicate; a database may commit a transaction with synchronous or asynchronous replication. The test suite must document the applicable semantics.

### States That Must Not Be Conflated

| State | Meaning | Can Durability Be Concluded? |
| --- | --- | --- |
| Request sent | Client transmitted the request | No |
| Server received | Request reached the process/server | No |
| Accepted/queued | Server placed it in a queue or buffer | No, unless the contract defines durability here |
| Transaction commit | Transaction logic committed | Depends on commit/durability configuration |
| Local durable write | Flushed per local storage guarantee | Does not prove a copy exists in another failure domain |
| Quorum/replica acknowledged | Met defined replication condition | Depends on quorum, topology, and failure model |
| Caller acknowledged | Caller received success | This is the test milestone if the contract defines success as a durability commitment |
| Read-after-write visible | Data can be read back | Does not by itself prove survival across all failures |

Define a testable acknowledged state. If an API returns success before a durable write, documentation must state this clearly and never use that success as evidence of stronger durability than the contract.

## 3. Defining RPO and Allowable Data Loss

**Recovery Point Objective (RPO)** defines how much data can be lost after an incident, typically expressed as a time interval. In a test, time objectives must be translated into concrete reconciliation rules.

Examples:

- RPO = 0 for transactions acknowledged under the durability contract.
- RPO = 5 seconds for an asynchronous data stream whose contract allows losing at most unreplicated data within that window.
- Zero tolerance for losing any operation ID for which the caller received success, even if overall RPO is expressed in time.

A time-based RPO limit does not always mean all records within that window are allowed to be lost. If the contract promises zero loss for acknowledged writes, acknowledged data must be preserved, even if unacknowledged writes in the final seconds might not survive.

Specify clearly:

- Whether RPO applies to the database, queue, event stream, or entire business flow.
- Whether the incident start point is when the fault takes effect or when the system detects it.
- Whether RPO is measured in time, operation count, bytes, or a set of invariants.
- Whether acknowledged data has a separate hard gate or falls under the general RPO limit.
- Consistency level after recovery: strong, read-your-writes, monotonic, or eventual.
- Whether duplicate or replayed data is acceptable.

Do not set an arbitrary RPO merely so tests pass. Targets must originate from service requirements and published system semantics.

## 4. Creating an Independent Operation Ledger

To know which operations were acknowledged, an **operation ledger** is needed as the reconciliation reference. The ledger records logical operations, request IDs, payload hashes or business keys, submission timestamps, and acknowledgement outcomes.

Suggested fields:

| Field | Purpose |
| --- | --- |
| run_id | Links data to a test run |
| operation_id | Uniquely identifies a logical operation |
| idempotency_key | Identifies retries of the same operation |
| sequence_number | Establishes operation creation order |
| submitted_at | Timestamp when the client began sending |
| acknowledged_at | Timestamp when the client received success confirmation |
| acknowledgement_type | Commit, local durable, quorum, or other semantics |
| payload_hash | Verifies content without storing sensitive payloads |
| expected_state | Expected data state after recovery |
| client_outcome | ACKNOWLEDGED, REJECTED, UNKNOWN, or CANCELLED |

The ledger must be stored independently of the storage under test. If the operation ledger lives in the same database that can lose data, the test loses its ground truth for identifying acknowledged records. Use a test controller or an independent evidence store with appropriate durability.

Do not log secrets or sensitive payloads in the ledger. Use operation IDs, business keys, and hashes for reconciliation; if payloads must be kept, follow data protection and retention policies.

## 5. Classifying Outcomes on the Caller Side

Each operation must be categorized into one of these groups:

- **ACKNOWLEDGED:** caller received success confirmation per contract.
- **REJECTED:** server returned a deterministic error and the operation was not accepted.
- **NOT_SENT:** request never left the client.
- **IN_FLIGHT:** request was being processed when the fault occurred.
- **UNKNOWN:** request was sent, but the client does not know if the server committed due to lost response/timeout.
- **CANCELLED:** caller canceled before the operation was acknowledged.

The ACKNOWLEDGED group is the primary focus when testing zero-loss commitments. The UNKNOWN group must be reconciled separately; do not automatically count timeouts as lost or present data. NOT_SENT/REJECTED must not be miscounted as acknowledged loss.

An operation may commit on the server while the caller misses the response. This is an UNKNOWN outcome, not ACKNOWLEDGED on the caller side. If the server committed and the client retries, the idempotency key must prevent duplicate business effects. Post-recovery reconciliation can confirm the operation committed.

## 6. Preparing a Reconcilable Workload

The workload must generate enough operations to observe data before, during, and after the incident:

- Use unique operation IDs; never reuse them across logical operations.
- Record sequence numbers to detect gaps or reordering.
- Separate read and write operations.
- Include varied payload sizes if size affects durability/flushing.
- Include multi-record transactions to verify atomicity.
- Record timestamps when callers receive acknowledgements.
- Optionally use checksums/hashes to verify content.
- Run steady load before the fault so the system is in steady state.
- Continue generating operations during the fault if required by the objective.

Do not use a standalone timestamp as an ID. Two operations may share a timestamp or experience clock differences. Combine run ID, sequence number, and operation ID for unambiguous ordering.

### Example Ledger on the Test Controller Side

```json
{
  "runId": "RPO-RUN-0042",
  "operationId": "op-000184",
  "sequence": 184,
  "submittedAt": "2026-12-10T09:15:00.120Z",
  "acknowledgedAt": "2026-12-10T09:15:00.148Z",
  "acknowledgementType": "transaction-commit",
  "payloadHash": "sha256:...",
  "clientOutcome": "ACKNOWLEDGED"
}
```

This is a structural example, not evidence from a real run. During actual tests, manifests must store real values and explicitly state timezone, timestamp source, and acknowledgement semantics.

## 7. Determining the Database Durability Contract

A database can acknowledge transactions at different levels:

- Transaction completed at the application layer before sending commit.
- Database committed logically while WAL/journal has not flushed per configuration.
- Commit record written durably to local storage.
- Commit synchronously replicated to one or more replicas.
- Commit confirmed by quorum or consensus condition.

Details depend on engine, configuration, and topology. Check:

- When is the commit acknowledgement sent?
- Under what policy is the write-ahead log/journal flushed?
- What write caching and power-loss protection does storage have?
- Is replication synchronous or asynchronous?
- How many nodes does the quorum/ack policy require?
- Which replica does failover select and based on what commit information?
- Is there a risk of promoting a replica missing already acknowledged transactions?

In PostgreSQL, for instance, commit and synchronous replication semantics depend on settings such as `synchronous_commit`, synchronous standbys, and the failover mechanism used. Do not treat a single config parameter as whole-system proof; inspect storage, replication topology, failover manager, and the client acknowledgement path together.

## 8. Database Replication and Risk of Promoting a Lagging Replica

In asynchronous replication, the primary can confirm a commit before replicas receive the corresponding WAL/log record. If the primary fails immediately afterward and a lagging replica is promoted, some acknowledged transactions may be absent on the new node.

With synchronous replication, commit can wait for one or more replicas to confirm per configuration. However, “synchronous” has levels: confirming WAL receipt, disk persistence, or replay visibility represent different semantics.

Tests must record:

- Replication mode and replica count.
- Commit/ack policy.
- Replication lag in bytes, time, or LSN/sequence.
- Number of replicas eligible for promotion.
- New primary selection rules.
- Time when the old primary was isolated and time of promotion.
- Which data was replicated/flushed/replayed at each milestone.

A crucial scenario is generating a batch of acknowledged writes immediately before failover, then verifying the promoted replica contains the entire batch per contract. Do not measure only average replication lag; inspect the exact fault moment and specific transactions.

## 9. Broker Acknowledgements and Message Durability

For queues or event brokers, producer acknowledgements can represent different guarantees:

- Broker received the request.
- Leader wrote to its local log or queue storage.
- Message was replicated to followers.
- Quorum or minimum in-sync replicas was reached.
- Message was confirmed per publisher confirms or producer acknowledgement policy.

Read the exact semantics of the broker in use. For Kafka, producer `acks`, replication factor, `min.insync.replicas`, idempotent producer, and leader election policy all affect guarantees. For RabbitMQ, publisher confirms, queue type, persistence, and replication policy govern confirmation meaning. These settings are not interchangeable.

Testing must store the set of acknowledged message IDs, fault broker/nodes per failure model, and read messages back after recovery. Distinguish:

- Message ACKed and still present.
- Message sent but unacknowledged.
- Message ACK lost before reaching client while broker may have saved it.
- Message redelivered.
- Message duplicated while business effects are deduplicated.
- Message genuinely lost beyond allowable limits.

A consumer not yet finishing its backlog does not mean messages are lost. Reconciliation must check broker storage/source of truth and monitor queue depth/offsets after recovery.

## 10. Designing Fault Injection for Durability

Faults must target the exact failure mode being tested and be safely removable:

- Kill processes right after the client receives acknowledgement.
- Restart database/broker while write traffic is active.
- Isolate the primary from replicas or clients.
- Lose a node in the cluster.
- Create a network partition across failure domains.
- Make storage temporarily unavailable or return I/O errors in a dedicated environment.
- Simulate host restart or power loss as supported by the test environment.
- Fail over to a replica with controlled replication lag.
- Restart services while transactions/messages are in-flight.

Do not use one fault to represent every failure mode. A process kill does not simulate power loss if storage has write caching; a network partition differs from disk failure; restarting a container does not necessarily test quorum or promotion. Every test must state its failure model.

Execute destructive faults only in authorized test environments with fixture data and a reset plan. Define stop thresholds beforehand: replication lag, disk pressure, error rate, queue age, or impact on shared systems.

## 11. Scenario: Crash Immediately After Acknowledgement

This is a direct scenario to test durability commitments:

1. Start the database/broker and wait for topology stabilization.
2. Create an independent operation ledger.
3. Start a workload with operation IDs and sequence numbers.
4. For each operation, record ACKNOWLEDGED only after the caller receives success per contract.
5. Immediately after a chosen acknowledgement, trigger the planned fault—for instance, stopping the node acting as primary/leader.
6. Wait for failover or recovery to complete.
7. Identify the source of truth and promoted node.
8. Read/reconcile all operation IDs acknowledged before the fault.
9. Verify payload hashes, transaction state, uniqueness, and data relationships.
10. Reconcile the UNKNOWN group separately by operation ID/idempotency key.
11. Record counts of missing, duplicate, or corrupted acknowledged operations.
12. Save timeline, topology, replication state, and conclusions against RPO.

To minimize missing the brief window between acknowledgement and fault, a test controller can coordinate with an acknowledgement callback or conditional trigger. Record the actual timestamps of acknowledgement and when the fault took effect; do not record only when the stop command was issued.

## 12. Scenario: Failover During Continuous Writes

This scenario verifies data before, during, and after failover:

1. Run steady write load and record the ledger.
2. Initiate the fault on the selected primary or failure domain.
3. Continue sending writes within safe limits.
4. Classify responses into ACKNOWLEDGED, REJECTED, UNKNOWN, and NOT_SENT.
5. Monitor leader election, promotion, replication lag, and API recovery time.
6. Once the new primary is ready, continue writes and reads.
7. Reconcile all writes acknowledged before the fault.
8. Reconcile UNKNOWN to determine whether operations committed.
9. Check sequence gaps, duplicates, stale reads, and transaction atomicity.
10. Measure RTO/RPO and time until consistency returns to target.

Do not continue load indefinitely if failover stalls. Set clear deadlines and stop conditions to avoid turning the test into a prolonged outage.

## 13. Post-Recovery Reconciliation

After recovery, compare the operation ledger against actual data:

- **Missing:** ACKNOWLEDGED operation does not exist in the source of truth.
- **Duplicate:** one logical operation created multiple business records beyond contract.
- **Content mismatch:** ID exists, but payload hash or critical fields differ.
- **Ordering violation:** sequence or version violates requirements.
- **Partial transaction:** only part of a transaction's changes appear.
- **Stale visibility:** data exists on the primary but cannot yet be read from the read path per consistency contract.
- **Unknown resolved:** previously UNKNOWN operation determined to be committed or not committed.

Reconciliation must read from an authoritative source. A stale cache or read replica can cause existing data to be falsely reported as lost. If the read path is eventually consistent, wait for the defined freshness window and record when data converges.

### Minimum Results Table

| Operation Group | Count | Result to Verify |
| --- | ---: | --- |
| ACKNOWLEDGED before fault | N | All exist and have accurate content per contract |
| REJECTED before fault | N | No business effects beyond contract |
| NOT_SENT | N | Not counted as acknowledged loss |
| IN_FLIGHT/UNKNOWN | N | Reconciled separately, not guessed |
| ACKNOWLEDGED after recovery | N | Exist and accurate after caller receives success |
| Redelivered/retried | N | No duplicate business effects created |

Reports should show exact counts, not percentages alone. A single lost acknowledged write can be a hard failure even if the overall percentage is tiny.

## 14. Transaction Integrity and Atomicity

A transaction may contain multiple records or related changes. Durability testing must verify that transactions are preserved as a unit:

- If commit was confirmed, all changes belonging to the transaction must exist.
- If the transaction did not commit and rolled back, no partial data may appear.
- If the commit outcome is unknown, look it up by transaction/operation ID.
- Foreign keys, unique constraints, and business invariants remain preserved.
- Outbox/inbox records and business state must align per design.

For example, placing an order may write the order, order items, and payment intent within the same transaction. After a crash, an order header without items must not remain if the contract requires atomicity.

If a transaction spans multiple services or databases, atomicity may be implemented via saga/outbox rather than a distributed transaction. In that case, tests must verify intermediate states, retries, compensation, and eventual completion per workflow contract.

## 15. Checking Read Data After Writing

Read-after-write may traverse caches, replicas, or read models separate from the write store. A record not appearing immediately on the read path does not equate to lost data.

Distinguish:

- **Durability:** whether data persists after crash/recovery.
- **Visibility:** where and after how long data appears on reads.
- **Consistency:** data ordering/relationships observed by callers.

If the API promises read-your-writes, callers must be able to read confirmed revisions within defined bounds. If the API provides eventual consistency, define the freshness window and convergence check. After failover, check both the primary/source of truth and the read path.

Do not use a single immediate read from a replica to judge RPO if the system permits replication/replay lag. Conversely, do not wait indefinitely for data to appear; a convergence deadline must be defined.

## 16. Edge Cases to Include in the Matrix

| Scenario | Durability Question |
| --- | --- |
| Crash immediately after ACK | Does acknowledged data survive? |
| Crash before ACK | Does caller classify UNKNOWN properly? |
| Lost response after commit | Do retries avoid creating duplicates? |
| Primary lost, replica promoted | Does the replica have all acknowledged commits per contract? |
| Network partition | Are there dual primaries or split-brain? |
| Quorum drops below threshold | Does the system reject writes or ACK unsafely? |
| Storage I/O error | Are commits falsely reported successful? |
| Disk full | Do write failures preserve prior data? |
| Broker leader change | Are ACKed messages still in logs/queues? |
| Consumer crash after side effect before ACK | Does redelivery create duplicate side effects? |
| Multi-record transaction | Is commit/rollback atomic? |
| Backup restore | Are acknowledged writes within backup/RPO scope recovered? |
| High replica lag | Does promotion policy avoid selecting overly stale replicas? |
| Repeated failover | Do multiple role switches cause additional data loss? |

Select scenarios based on the service's failure model and requirements. Not all faults need to run simultaneously; separate scenarios to isolate root causes if data loss occurs.

## 17. Defining Pass/Fail Criteria

Criteria must be set prior to execution:

**Hard gates**

- Lost acknowledged operations do not exceed contract limits.
- Zero acknowledged transactions suffered partial commits.
- Zero acknowledged business effects duplicated beyond contract.
- Zero data assigned to the wrong tenant or wrong resource.
- Zero split-brain causing two nodes to accept conflicting writes.

**RPO**

- Data loss window stays within the approved RPO.
- Acknowledged writes with guarantees stronger than overall RPO must be preserved.
- UNKNOWNs are reconciled, not misclassified as lost or present.

**Recovery**

- Database/broker returns to service within RTO.
- Read/write paths recover within deadlines.
- Replication lag or queue backlog converges within limits.
- SLIs/SLOs stabilize after recovery.

The scenario FAILS if acknowledged data loss violates the contract, transaction atomicity breaks, duplicate side effects occur, or RPO/RTO is breached. INCONCLUSIVE if the operation ledger, acknowledgement evidence, or source of truth is missing/unreliable. Never turn INCONCLUSIVE into PASS merely because the database reports healthy.

## 18. Observability and Evidence to Collect

The evidence package should contain:

- Run ID, experiment ID, and fault ID.
- Application/database/broker versions and image digests.
- Topology, replication mode, quorum, and durability configurations.
- Operation ledger and acknowledgement timestamps.
- Fault request time and fault-effective time.
- Database WAL/LSN or broker offset/sequence at milestones.
- Replication lag, leader/primary changes, and failover timeline.
- Client responses, retries, and UNKNOWN operation list.
- Source-of-truth reconciliation output.
- Payload hashes, transaction IDs, and duplicate/missing reports.
- RTO/RPO calculations alongside milestone definitions.
- Raw logs, metrics, traces, and checksum manifests.

Cross-machine timestamps require timezones and clock synchronization. Measure elapsed time within the same process using monotonic clocks. Retain raw data; summary tables and charts are derived data and do not replace the operation ledger or reconciliation results.

Useful metrics:

- Acknowledged writes count.
- Acknowledged writes missing after recovery.
- Unknown operations pending reconciliation.
- Duplicate business effects.
- Commit-to-replica lag.
- Recovery time to writable/readable state.
- Replication/quorum state.
- Transaction rollback/commit outcomes.
- Queue/message acknowledged and retained counts.

Avoid putting high-cardinality operation IDs or user IDs in metric labels; keep them in ledgers, logs, or traces.

## 19. General Procedure to Run the Test

1. Read the durability contract and define acknowledgement semantics.
2. Define RPO, RTO, hard gates, and consistency expectations.
3. Deploy the topology and verify replication/quorum/storage settings.
4. Create an operation ledger independent of the system under test.
5. Run a workload with operation IDs and sequence numbers.
6. Record acknowledgements on the caller side rather than inferring from server logs.
7. Trigger faults per profile and record fault-effective timestamps.
8. Wait for failover/recovery within safe deadlines.
9. Identify the source of truth after recovery.
10. Reconcile acknowledged, rejected, unknown, and in-flight operations.
11. Verify payloads, transaction atomicity, uniqueness, ordering, and visibility.
12. Calculate RPO/RTO and classify PASS/FAIL/INCONCLUSIVE.
13. Save manifests, ledgers, raw evidence, and reports.
14. Reset fixtures and confirm the environment has returned to normal.

If running multiple fault rounds, each round needs its own Run ID or fault ID and must save state after each round. Do not reset data before completing reconciliation and preserving evidence.

## 20. Common Mistakes

- Treating HTTP 200 or broker ACKs as proof of durability without reading the contract.
- Failing to distinguish accepted, committed, durable, replicated, and acknowledged.
- Storing the operation ledger inside the database under test.
- Counting only total records after recovery without knowing which set was acknowledged.
- Counting request timeouts as data loss even when the server may have committed.
- Treating stale read replicas as lost data.
- Evaluating RPO solely from average replication lag.
- Failing to record fault-effective timestamps.
- Testing only process restarts while ignoring storage and failure-domain failures.
- Not checking transaction atomicity or unique business effects.
- Promoting a replica missing acknowledged commits without detecting it.
- Failing to account for consumer retries/duplicates after reconnects.
- Lumping UNKNOWN into PASS or FAIL without reconciliation.
- Saving only final dashboards without ledgers and raw timelines.
- Assuming a time-based RPO automatically permits losing acknowledged writes.

## 21. Acceptance Checklist

- [ ] Durability contract and acknowledgement meaning are explicitly described.
- [ ] RPO/RTO and hard gates for acknowledged data are defined beforehand.
- [ ] Submitted, accepted, committed, durable, replicated, and acknowledged states are distinguished.
- [ ] Independent operation ledger records operation ID, sequence, and acknowledgement time.
- [ ] ACKNOWLEDGED, REJECTED, NOT_SENT, and UNKNOWN are classified separately.
- [ ] Database/broker replication, quorum, and storage settings are documented.
- [ ] Fault profile accurately models failure modes and includes stop conditions.
- [ ] Crash immediately after ACK and failover during writes are tested.
- [ ] Acknowledged writes set is fully reconciled after recovery.
- [ ] UNKNOWNs are reconciled by operation ID/idempotency key.
- [ ] Transaction atomicity, uniqueness, ordering, and payload integrity are verified.
- [ ] Read visibility is evaluated against the consistency contract.
- [ ] RPO is calculated from defined milestones and datasets.
- [ ] RTO is measured to business recovery milestones, not just process health.
- [ ] Raw evidence, timelines, manifests, and checksums are saved.
- [ ] No secrets or sensitive data appear in artifacts.
- [ ] PASS/FAIL/INCONCLUSIVE verdicts are grounded in hard gates and evidence.

Data durability is only proven when you can pinpoint exactly which operations were acknowledged, what that acknowledgement meant, and that all committed-scope operations survive after faults and recovery. Combining an independent operation ledger, controlled fault injection, and source-of-truth reconciliation separates genuinely lost data from indeterminate requests or lagging read paths. This provides a traceable, evidence-based foundation for assessing RPO, durability, and service integrity.
