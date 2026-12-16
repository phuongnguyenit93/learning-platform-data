# Producer Acknowledgment and Accepted Data Guarantees

When a producer sends a message, an API returning success does not automatically mean the message has been durably stored, replicated to replicas, or processed by a consumer. The meaning of an acknowledgment (ACK) depends on the broker, producer configuration, replication policy, persistence mode, and when the broker emits the ACK. Without clearly defining this boundary, a system may report success and then lose messages on broker crash or failover; conversely, a producer may retry after a timeout and create duplicate messages even though the broker already received the original one.

Reliability testing must verify exactly **what a producer ACK proves**. Tests must distinguish send completion, broker acceptance, durable persistence, replication/quorum, and consumer processing. From there, the team can evaluate the durability contract, RPO, retry/idempotency, SLI/SLO, and recovery behavior when the broker or network fails.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, within the queues and event processing scope. It focuses on accepted data guarantees, fault injection around the ACK point, post-failover message reconciliation, and evidence showing messages were accepted according to contract.

## 1. ACK Is a Contract Boundary

A producer typically executes the following steps: build a message, send it over the client/broker protocol, the broker validates and accepts the request, appends the message to a log/queue, optionally replicates or persists it, and returns an ACK. Consumers process the message in a separate stage.

An ACK may confirm only one of the following levels, depending on broker semantics:

1. **Client send completion:** the client wrote bytes to the socket/buffer; no proof the broker received it.
2. **Broker received/accepted:** the broker received and accepted the request per protocol.
3. **Leader/primary append:** the receiving node appended the message to its internal log or queue.
4. **Replicated/quorum accepted:** the required number of replicas or quorum confirmed per policy.
5. **Durable persistence:** data reached the durability boundary committed by the broker, e.g., flush/persist per configuration.
6. **Consumer processed:** the consumer executed business logic and wrote side effects.
7. **Consumer acknowledged:** the consumer ACKed/committed the offset after processing per protocol.

These levels are not synonymous. A producer ACK usually does not prove consumer processing. Nor does a consumer ACK necessarily prove external side effects committed if the application ACKs in the wrong order.

| Event | What Can Be Concluded | What Cannot Yet Be Concluded |
|---|---|---|
| Producer API returns success future | Producer received success per client/broker contract | Consumer processed it; data is backed up or replicated across all failure domains |
| Broker returns ACK | Message reached configured acceptance level | Specific durability level without reading ACK mode semantics |
| Quorum/replica ACK | Required replicas/quorum confirmed per protocol | Every replica has the message or data is archived/backed up |
| Consumer ACK/offset commit | Broker recorded consumer progress per protocol semantics | Business side effects are strictly exactly-once without appropriate transactions/idempotency |
| Business transaction committed | Business side effects committed in source of truth | Other projections/caches converged if processed asynchronously |

A reliability test must explicitly specify which commitment point ACK represents in the contract with producers and callers.

## 2. Define the Durability Contract Before Testing

Before choosing an ACK mode, write a verifiable durability contract:

- At what point is the producer allowed to treat a message as accepted?
- Which broker nodes or how many replicas must confirm an ACK?
- Must the broker flush to durable storage before sending ACK?
- Is replication synchronous, asynchronous, or quorum-based?
- When replicas are unhealthy, are producers rejected, blocked, or still ACKed?
- After a leader failover, must ACKed messages appear on the new leader?
- Across which failure domains may messages be lost while still honoring the contract?
- Can producer timeouts occur after the broker has already appended/committed?
- Is consumer processing/ACK in the same transaction as business side effects?
- What are the retention, replication, and backup windows/scopes?

The durability contract must name the failure domains: process crash, node loss, disk loss, rack/zone loss, network partition, or region loss. Replicating a message within the same node or same failure domain does not protect against losing that entire domain.

Do not use the word “durable” without specifying durable to what extent, under which configuration, and against which failure types. If the broker only guarantees buffering in memory or an unflushed local log, do not interpret ACK as protection against power or storage loss.

## 3. ACK Levels and Configuration Examples

Many brokers offer ACK modes at varying confirmation levels. Names and semantics differ across products; consult documentation for the exact version deployed.

A common conceptual model:

| Level | Illustrative Meaning | Trade-off |
|---|---|---|
| No acknowledgment | Producer does not wait for broker ACK | Low latency, but producer does not know if broker received the message |
| Leader/local acknowledgment | Leader/primary node confirms append | Faster than quorum, but may be lost if leader fails before replication |
| All/quorum acknowledgment | Waits for configured replica set/quorum to confirm | Stronger durability per failure model, but may increase latency or reject when replicas are missing |
| Durable/persistent confirm | ACK only after persistence boundary per broker contract | Storage-semantics protection, still dependent on config and failure domain |

These are conceptual categories, not a uniform configuration mapping. For example, one broker may use `acks=0`, `acks=1`, `acks=all` combined with `min.insync.replicas`; another may have publisher confirms, durable queues, persistent messages, or quorum queues. These concepts have distinct semantics and must not be assumed equivalent solely by name.

### 3.1. Leader and Replica Model Example

Suppose a partition has leader L and two replicas R1, R2. A producer sends message M:

- With leader-only ACK, the producer may receive ACK after L appends M. If L fails before M is replicated, the new leader might not have M.
- With quorum ACK, the producer receives ACK only after the policy-defined number of replicas confirm. Whether M can be lost on failover depends on quorum, replication protocol, and failure domains.
- If ACK occurs after local persistence before replication completes, the message may survive a process restart on L yet still be at risk if that node/storage is lost.

Conceptual diagram:

```text
Producer
   |
   | publish M
   v
Leader L ---- replicate M ----> Replica R1
   |                            Replica R2
   |
   +---- ACK per policy -------> Producer

Consumer reads M later, processes side effects,
and only then ACKs/commits consumer progress.
```

The key check is where in the actual flow ACK is emitted and which nodes have confirmed at that point.

## 4. ACK Does Not Mean Consumer Has Processed

Producer ACK answers whether the broker accepted the message. Consumer processing happens downstream:

1. Broker delivers message to consumer.
2. Consumer deserializes/validates.
3. Consumer performs side effects or writes business state.
4. Consumer commits offset or ACKs message.

If the consumer ACKs before side effects commit, a process crash after ACK can prevent message redelivery even though business work is incomplete. If the consumer commits side effects first and crashes before ACK, the message may be redelivered and side effects duplicated.

To achieve proper behavior, combine transactions, idempotency, inbox/outbox, or deduplication according to system semantics. Producer ACK does not solve consumer-side issues.

| Ordering | Failure Window | Risk |
|---|---|---|
| Consumer ACK before side effect | Consumer crashes after ACK | Lost processing while message is no longer redelivered |
| Side effect before ACK | Consumer crashes after commit, before ACK | Redelivery and duplicate side effects |
| Transactional side effect + offset | Supported shared commit boundary | Can narrow inconsistency window per transaction contract |
| Idempotent side effect | Redelivery uses same operation identity | Safe retries if deduplication is durable and properly scoped |

When reporting on producer acknowledgements, still state the consumer boundary to avoid over-broad conclusions.

## 5. Post-Publish Timeouts Create Unknown Outcomes

An important scenario: the producer sends a message, the broker appends it and emits ACK, but the response is lost on the network. The producer times out and does not know whether the message was accepted.

Possible states:

- Broker never received the request.
- Broker received it but did not append.
- Broker appended it but did not satisfy the ACK policy.
- Broker satisfied the ACK policy and accepted the message, but the response was lost.
- Producer received ACK but process crashed before saving local state.

Therefore, a timeout does not prove a publish failed. Retrying with a new message ID can create duplicates. Producers need a stable event ID/operation ID or broker-semantic idempotent producer mechanism; consumers also need deduplication where required by business logic.

Outcome classification:

| Producer Outcome | Meaning | Verification Action |
|---|---|---|
| ACK received | Client received confirmation | Look up message ID/partition/sequence if reconciliation needed |
| Explicit rejection | Broker rejected per policy | Determine whether error is retryable or requires request/config fix |
| Timeout/connection reset | Outcome unknown | Look up message ID or retry safely per idempotency contract |
| Client process crash | May not have saved ACK/result | Reconcile broker log and producer outbox/ledger |
| Retry accepted | May be a resend of the same logical event | Check duplicate detection and logical event count |

## 6. Idempotent Producer and Transactions

Some brokers support idempotent producers to deduplicate retries from the same producer session/identity based on sequence numbers or protocol metadata. This handles protocol-scoped retry duplicates, but does not automatically guarantee a business event is created only once across all process restarts, changing producer identities, or multiple independent producers.

Some systems support transactions to group multiple publishes or coordinate publishes with offset commits. Transaction semantics also depend on the broker, client, and external systems; never assume a broker transaction spans an external database or API.

For critical business flows, consider:

- Generating a stable business event ID before the first publish attempt.
- Transactional outbox to commit business state and event intent in the same database transaction.
- A relay publisher sending outbox records and recording publish state.
- Idempotent producer to reduce protocol-scope retry duplicates.
- Consumer inbox/deduplication by event ID.
- Reconciliation to detect unpublished outbox rows, missing events, or duplicate side effects.

Do not use producer sequence numbers as business idempotency keys if sequences can reset or change when producer identity/session changes.

## 7. Persistence and Replication: How Far Does ACK Guarantee?

Durability has multiple layers:

- **Application buffer:** message still resides in producer/client memory.
- **Network accepted:** broker received bytes over the network stack.
- **Broker memory/log buffer:** broker processed it, though data may not have reached the persistence boundary.
- **Local log persistence:** data written according to broker storage semantics.
- **Replica replication:** replicas received the message per replication protocol.
- **Quorum commit:** message reached commit point per quorum/leader epoch policy.
- **Cross-zone/region copy:** data copied across wider failure domains if supported by architecture.
- **Backup/archive:** copies for long-term recovery on a separate schedule and retention.

Not all brokers separate these layers in this exact order. Some protocols combine local append and persistence; some use quorum logs; some use asynchronous replication. Map concepts onto the actual implementation.

ACK proves only what the protocol defines. To guarantee survival after node loss, test node loss after ACK. To guarantee survival after zone loss, test that failure domain and verify replica placement. To guarantee backup recovery, test restore separately; ACK does not prove backups ran.

## 8. Ordering and Sequence for Reconciliation

To prove a message was accepted, record traceable identifiers and sequences:

- `test_run_id`: test execution run.
- `logical_event_id`: business event identifier.
- `producer_id`/producer identity: protocol-level producer session identifier.
- `message_id`: test harness or broker message identifier.
- `topic`/queue and partition/shard.
- `partition_offset` or sequence number if provided by the broker.
- `correlation_id`/trace ID.
- `ack_mode` and policy revision.
- `ack_received_at`, ACK result, and error/timeout.
- Consumer group, offset/ACK state, and processing result.

Timestamps alone are insufficient to determine order in distributed systems if clocks skew. Use offset/sequence/leader epoch as local ordering per broker semantics; record clock source to correlate timelines.

## 9. Designing Fault Injection Around the ACK Point

Critical faults lie in very narrow windows between send, append, replicate, persist, and ACK. Scenarios must specify the exact fault point and verification evidence.

| Failure Window | Fault | Verification Questions |
|---|---|---|
| Before broker receives | Block connection or stop producer before send | Does producer report failure/timeout properly? |
| After broker receives, before append | Restart/kill broker per test plan | Is message rejected or retried safely? |
| After leader append, before replication | Stop leader or isolate replication path | Was ACK emitted; does message survive after election? |
| After quorum/persistence, before response | Drop ACK response or reset network | Does producer handle unknown outcome and retry safely? |
| After producer receives ACK | Kill producer before updating local state | Does outbox/ledger allow determining event publish state? |
| During leader failover | Leader lost after policy ACK | Does new leader hold ACKed messages per durability contract? |
| Missing replicas/lost quorum | Make replica unavailable in test environment | Does broker reject or wait when durability conditions are unmet? |
| Consumer not yet processed | Stop consumer after producer ACK | Does message remain within retention and get delivered later? |

Do not rely solely on “publish success” logs in the producer as proof of durable messages. Reconcile broker state, replicas/offsets, or an independent source after the fault ends.

## 10. Continuous Workload and Producer Outcome Classification

The workload must run through baseline, fault, failover, and recovery. For each logical event, record its outcome in one of these categories:

- ACK succeeded.
- Explicitly rejected.
- Timeout/unknown.
- Retry scheduled.
- Retry ACK.
- Duplicate detected.
- Message read by consumer.
- Consumer side effect committed.
- Consumer ACK/offset committed.

Record both offered event rate and accepted throughput. When the broker slows down, the producer client may buffer or block; counting only completed API calls may mistake locally buffered messages for broker-accepted messages.

Workload phases:

1. Baseline with target ACK policy.
2. Ramp load to expected level.
3. Inject broker/network/replica fault.
4. Maintain publishing and record per-event outcomes.
5. Restore broker and observe retries/leader election.
6. Reconcile accepted set, broker log, and consumer processing.
7. Hold post-recovery load to detect duplicates, loss, or lingering latency.

## 11. SLIs/SLOs for Producer Acknowledgment

Useful SLIs:

| SLI | Suggested Definition | Meaning |
|---|---|---|
| ACK success rate | Logical publishes receiving contract-compliant ACK / eligible logical publishes | Producer's ability to publish successfully |
| ACK latency | Time from send start to ACK receipt | Cost of the durability policy |
| Unknown outcome rate | Timeouts/connection resets with unknown outcome / total publishes | Level of producer-side uncertainty |
| Rejection rate | Broker rejections per policy / total publishes | Rejection level when capacity/quorum is lacking |
| Retry amplification | Publish attempts / logical event | Extra load caused by retries |
| Accepted-message survival | ACKed messages surviving fault per contract / total ACKed messages | Durability after failure |
| Duplicate logical event rate | Logical events recorded multiple times / total logical events | Effectiveness of idempotency/deduplication |
| Consumer completion latency | Time from acceptance to side effect/consumer ACK | End-to-end event processing |

SLOs must specify denominator, window, ACK policy, and failure domain. Illustrative example: 99.9% of publishes in target workload receive ACK within 200 ms under quorum policy; 100% of ACKed messages must remain in the accepted set after a defined node failover; duplicate logical events equal 0 after deduplication. Actual targets must be approved per service requirements.

Do not conflate ACK latency with consumer processing latency. A producer may receive ACKs quickly while consumer lag grows. Nor should you measure only ACK success rate: ACKed messages can still be lost on failover if policy does not match the durability contract.

## 12. Evaluating RPO and Recovery After Broker Failure

RPO must be determined from logical events ACKed per contract, not merely from messages sent by the producer.

A reconciliation process:

1. Create an event ledger in the test harness or outbox with logical event IDs.
2. Record ACK result, ACK policy, partition/sequence, and ACK timestamp.
3. Inject broker/replica/network fault.
4. After failover, read the accepted set from the new broker per isolation/retention semantics.
5. Compare every ACKed event against surviving events.
6. Look up all timeouts/unknowns by ID; do not classify them as ACK or rejection without evidence.
7. Check duplicate logical events and ordering if required by contract.
8. Track consumer processing and business side effects once the backlog drains.

Distinguish:

- **Producer accepted-message loss:** message was ACKed but is gone after failure contrary to the durability contract.
- **Unknown outcome:** producer did not receive ACK; broker may have received it.
- **Consumer processing lag:** message remains in broker, awaiting processing.
- **Consumer processing loss:** message ACKed/offset committed before side effect or lost per consumer contract.
- **Duplicate delivery:** message delivered multiple times; may be valid under at-least-once semantics if consumer is idempotent.

RTO must also be defined clearly: time until broker accepts publishes again, time until producer path meets SLO, or time until consumer backlog finishes draining. These are distinct milestones.

## 13. Consumer Offset and ACK Ordering

Producer acknowledgment is only the first half of the pipeline. When consumers receive messages, offset commits/ACKs must be ordered properly relative to side effects.

Under at-least-once processing, consumers typically commit progress after side effects are durable. A crash between side effect and ACK can cause redelivery, so side effects must be idempotent or deduplicated.

Under at-most-once, ACKs/offsets may be committed before processing; a subsequent crash can lose processing. Do not choose this semantics for data requiring preservation unless the contract permits loss.

Under transactional processing, the broker may support committing outputs and offsets in the same broker-scoped transaction. If side effects reside in an external database/API, outbox/inbox, transaction coordinators, or idempotency are needed to extend the correctness boundary.

Tests should record:

- Consumer group and partition assignment.
- Current/committed offset or broker ACK tag.
- Side effect commit ID.
- Redelivery count and duplicate detection.
- Dead-letter queue and retry topic.
- Ordering of ACK relative to database commit.
- Rebalance/restart events during processing.

## 14. Practical Example: Broker Leader Lost After Producer Receives ACK

An Order Service publishes `OrderCreated` to a replicated topic. The producer uses an ACK policy requiring multiple replicas to confirm per approved configuration. After receiving ACK, the leader is stopped and the broker elects a new leader.

**Hypothesis:** every logical event that received ACK under the quorum policy survives on the new leader; timed-out events are classified unknown and handled via stable event IDs; consumers do not create duplicate side effects after redelivery.

**Preparation:** record broker/client versions, replication factor, min replica/quorum policy, persistence config, producer identity, idempotence/transaction settings, topic/partition, and consumer offset policy. Create an event ledger containing logical event IDs and payload checksums.

**Baseline:** publish steady workload; record offered rate, ACK latency, ACK success/rejection, replica lag, leader epoch, and consumer lag.

**Fault:** after a batch of events receives ACK, stop or isolate the leader per fault plan. Record fault ID, timestamp, and leader change evidence. Continue publishing if within test scope; record timeouts/unknowns and retries.

**Recovery:** wait for election/replication to stabilize, inspect the new leader, and continue publishing. Track ACK latency, rejections, retry amplification, and backlog.

**Reconciliation:** compare all ACKed events against the post-failover accepted set; look up unknowns by logical event ID; inspect duplicate events, partition sequences, and consumer side effects. If any ACKed event is lost per contract, the test FAILS even if the producer later publishes successfully.

## 15. ACK Durability Test Plan Template

```yaml
producer_ack_reliability_experiment:
  experiment_id: producer-ack-leader-failover-01
  scope:
    environment: isolated_test
    topic_or_queue: approved_test_destination
    failure_domain: broker_leader_node
  contract:
    ack_policy: approved_ack_mode
    durability_boundary: approved_replication_and_persistence_rule
    replication_policy: approved_quorum_or_replica_rule
    rto_target: approved_duration
    rpo_target: approved_loss_window
    invariants:
      - all_acknowledged_events_survive_defined_fault
      - no_duplicate_logical_business_event
      - consumer_side_effect_matches_event_ledger
  producer:
    client_version: pinned_version
    idempotence: approved_setting
    transaction_mode: approved_setting
    timeout_policy: approved_deadline
    retry_policy: bounded_with_stable_event_id
  workload:
    model: open_loop
    offered_event_rate: approved_rate
    payload_profile: approved_fixture
    duration_by_phase: approved_schedule
  fault:
    type: leader_crash_or_isolation
    fault_id: broker-leader-fault-01
    trigger: after_acknowledged_batch
    verification: broker_and_cluster_event_evidence
  measurements:
    - producer_ack_success_and_latency
    - explicit_rejection_and_unknown_outcome
    - retry_amplification
    - replica_lag_and_leader_epoch
    - acknowledged_event_survival
    - duplicate_and_missing_logical_event
    - consumer_lag_and_side_effect_completion
  acceptance:
    acknowledged_event_set_preserved: true
    rpo_within_target: true
    producer_path_restored_within_rto: true
    final_business_invariants_pass: true
  stop_conditions:
    - out_of_scope_broker_impact
    - irreversible_duplicate_side_effect
    - quorum_or_cluster_safety_threshold_exceeded
    - evidence_collection_failure
```

The `approved_*` values are placeholders to be replaced by the test environment's configuration and contract. This template is not a default production configuration.

## 16. PASS, FAIL, and INCONCLUSIVE

**PASS** when:

- ACK semantics and durability boundary are accurately determined for the broker/version/configuration.
- Faults are verified within the defined failure domain.
- Workload meets targets and ACK/rejection/unknown outcomes are fully recorded.
- ACKed messages survive the fault per the durability contract.
- Unknown outcomes are reconciled via stable event IDs; retries do not create duplicate logical events outside contract.
- Consumer ACK/offset ordering preserves side effects per processing contract.
- SLIs/SLOs, RTO/RPO, and final invariants are met.
- Artifacts trace event IDs, sequences, ACK policy, fault, and post-failover outcomes.

**FAIL** when:

- ACKed messages are lost after failure when the contract requires preservation.
- ACKs are emitted before the claimed durability boundary.
- Retries create un-deduplicated duplicate business side effects.
- Broker fails to reject/block publishes when durability policy requires replicas/quorum that are insufficient.
- Consumer ACKs before side effects, causing event loss per contract.
- RPO/RTO or SLOs are not met.

**INCONCLUSIVE** when:

- Fault or broker ACK semantics cannot be verified.
- Event ledger/sequence is insufficient for reconciliation.
- Producer timeouts cannot be classified and no message ID lookup exists.
- Workload generator or telemetry does not meet requirements.
- Actual broker version/configuration differs from the manifest enough to invalidate conclusions.

Never conclude PASS solely because producer futures completed or the broker returned ACK. Prove that ACK carries the expected semantics, messages survive failure, and consumer/business states match the contract.

## 17. Stop Conditions and Safety

Broker fault tests can lose data or affect multiple consumers. Before running, restrict the namespace/topic/queue, test broker cluster, producer identity, consumer group, and dataset.

Stop conditions may include:

- Fault spreads to out-of-scope brokers or tenants.
- Quorum/replica health drops below safe thresholds.
- Signs of split-brain or two leaders accepting writes against contract.
- Irreversible duplicate side effects.
- Signs of ACKed event loss exceeding safety limits.
- Consumer lag/retention approaching capacity.
- Artifacts/ledgers can no longer be collected reliably.
- Unable to remove fault or recover cluster per runbook.

When stopping, abort the fault per runbook, preserve broker logs/leader epochs/event ledger, establish a valid cluster state, and run reconciliation. Do not delete topics, reset offsets, or drop replicas just to turn a test green without assessing data impact.

## 18. Common Mistakes

- **Treating producer API success as a durable ACK.** Client may only have finished local send or buffering.
- **Treating leader ACK as quorum commit.** Guarantees depend on actual policy.
- **Treating quorum ACK as a backup.** Replication and backups protect against different failure domains.
- **Treating producer ACK as consumer processed.** Consumer may not have read the message yet.
- **Retrying timeouts with a new message ID.** Broker may have received the first and create duplicates.
- **Counting only sent messages.** Failing to separate ACK, rejection, unknown, and accepted sets.
- **Ignoring consumer ACK ordering.** Side effects can be lost or duplicated after crashes.
- **Testing only clean broker restarts.** Skipping failure windows after append/ACK or replica/quorum loss.
- **Failing to record ACK policy/version.** Conclusions cannot be reproduced.
- **Counting total messages instead of reconciling event IDs.** One lost message and one duplicate can cancel out in raw counts.
- **Equating broker recovery with pipeline recovery.** Consumer lag and business projections may not yet have converged.
- **Omitting failure domains.** Extending node-loss conclusions to zone/region durability.

Producer acknowledgment and accepted data guarantees must be understood strictly according to broker protocol and configuration. An ACK is proof only of the boundary committed by the broker; it does not automatically prove consumer processing, side-effect commit, or completed backups. Reliability testing must inject faults around append/replication/persistence/ACK, reconcile logical event IDs and sequences after failover, treat timeouts as potentially unknown outcomes, and verify consumer/business invariants. Only when ACK semantics, SLIs/SLOs, RTO/RPO, and final data match the contract can the team conclude accepted data guarantees are reliable.
