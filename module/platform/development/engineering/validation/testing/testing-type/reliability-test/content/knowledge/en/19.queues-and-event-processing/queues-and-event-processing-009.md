# Rebalance, Consumer Changes, and Processing Interruptions

## Objectives

In event-processing systems, consumers typically run as a group to distribute load across partitions or shards. When a consumer joins, leaves, restarts, misses heartbeats, scales, or changes configuration, the system may redistribute partition ownership. This process is called a rebalance. During the handoff, some partitions may pause temporarily; in-flight messages may be interrupted mid-flight; new consumers may re-read older messages; and offsets may commit at unintended moments.

Rebalances are normal operations in distributed systems, yet create failure windows that must be designed for. If a consumer commits offsets before business effects are durable, messages can be dropped from processing on crash. If business effects commit while offsets remain uncommitted, messages may be redelivered and create duplicate side effects. If an old consumer keeps writing after losing partition ownership, data can suffer concurrent or out-of-order updates.

This lesson belongs to the **Queues and Event Processing** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It covers understanding the rebalance lifecycle, triggers of consumer group changes, handling in-flight messages, coordinating offsets with business transactions, graceful shutdown, rollouts and autoscaling, protecting ordering/idempotency, observing interruptions, and designing fault injection. The objective is to prove consumer changes neither lose messages, produce uncontrolled duplicates, nor allow backlogs to exceed business limits.

## 1. What Is a Rebalance?

Rebalance is the process of reassigning partitions/shards among consumers belonging to the same group. When membership or metadata changes, the system coordinator redistributes processing ownership so active consumers receive an appropriate set of partitions.

Example with a topic having six partitions and two consumers:

~~~text
Before rebalance

Consumer A: P0, P1, P2
Consumer B: P3, P4, P5

Consumer C joins the group

After rebalance

Consumer A: P0, P1
Consumer B: P2, P3
Consumer C: P4, P5
~~~

This diagram illustrates just one distribution. The actual algorithm depends on the broker, partition assignor, subscriptions, and group state.

### What Does a Rebalance Change?

- Which consumer owns read access for each partition.
- Which consumers must stop reading revoked partitions.
- Which offset each partition resumes from.
- Local caches/state tied to partitions.
- Workers or tasks currently processing partition messages.
- Parallelism and load on each consumer.
- Duration the system pauses or loses throughput during handoff.

Rebalancing does not necessarily halt the entire group. Some protocols transfer subsets of assignments incrementally; older protocols may cause broader pauses. Always check the semantics of your deployed broker and client library.

## 2. Partition Ownership and Parallelism Limits

Within a consumer group, a partition is typically the unit of read and processing ownership. At any given time under the group contract, one partition is assigned to one owning consumer. Adding consumers to the same group cannot scale parallelism indefinitely if partition count does not grow.

Examples:
- 4 partitions and 2 consumers: each consumer gets roughly 2 partitions.
- 4 partitions and 4 consumers: each consumer gets 1 partition.
- 4 partitions and 8 consumers: some consumers receive zero partitions and add no group parallelism.

### Ownership Does Not Automatically Guard Every Side Effect

Partition assignment is a coordination mechanism at the consumer group level. A paused or disconnected process may still execute already-running code. A request already dispatched to a database or external API can also finish after the partition was revoked.

Therefore:
- Consumers must stop dispatching new work upon receiving a revoke signal.
- In-flight work must drain or cancel within a deadline.
- Side effects need idempotency or fencing/version checks against stale writers.
- Offsets must commit only under rules ensuring incomplete work is never skipped.

Never assume the coordinator assigning a partition to a new consumer instantly halts the old consumer.

## 3. Common Triggers of Rebalances

Rebalances can occur when:
- A new consumer joins the group.
- A consumer gracefully leaves the group.
- A process or container crashes.
- A consumer fails to send heartbeats within the allowed timeout.
- A consumer processes a message too long without polling/heartbeating per contract.
- Rolling restart deployments.
- Autoscaler adds or removes replicas.
- Subscriptions change.
- Partition counts or metadata change.
- Consumer group assignment configuration changes.
- Network partitions isolate members from the coordinator.
- Broker/coordinator failovers.

### Distinguishing Planned vs. Unexpected Rebalances

**Planned:** consumer knows before leaving, can mark readiness false, stop pulling new messages, and drain work.

**Unexpected:** process crashes, node power loss, or network partitions. The consumer gets no cleanup chance; in-flight messages may be redelivered.

Both must be tested. Testing graceful shutdown alone does not prove safety when processes are killed abruptly.

## 4. Rebalance Lifecycle and Handoff Phases

A handoff cycle typically has these conceptual phases:

~~~text
Group is stable
       |
       v
Membership / metadata changes
       |
       v
Coordinator initiates rebalance
       |
       v
Old consumer receives revoke or loses assignment
       |
       v
Stop fetching and dispatching new work
       |
       v
Drain/cancel in-flight work within deadline
       |
       v
Commit offsets of safely completed work
       |
       v
New assignments published
       |
       v
New consumer initializes state and begins reading
       |
       v
Group stabilizes, backlog continues draining
~~~

Exact callback sequences, commit timing, and revoke/assign protocols differ across brokers/clients. This diagram shows the sequence of responsibilities to achieve, not the exact wire protocol of one product.

### Two Things to Verify

- Does the old consumer stop creating side effects after losing ownership?
- From which offset does the new consumer resume, and which messages might be reprocessed?

Answers must rely on offsets, transactions, and business state—not merely a “rebalance complete” log.

## 5. Eager vs. Cooperative Rebalances

Some systems support distinct assignment transition strategies.

### Eager Rebalance

In eager mode, consumers may have to surrender all current assignments before new assignments apply. This simplifies handoff yet can pause many partitions at once.

Common impacts:
- Broader pauses.
- Throughput dips during transition.
- Many partitions may need state reinitialization.
- Local caches/state may reload from scratch.

### Cooperative or Incremental Rebalance

In cooperative mode, only partitions needing reassignment are revoked incrementally; unaffected partitions continue processing. This narrows disruption, yet requires consumers to adhere to multi-round handoff protocols.

Impacts to observe:
- Which partitions get revoked.
- Which partitions retain owners.
- Whether any partition moves multiple times.
- Whether state initialization causes load spikes.
- Throughput and latency across rounds.

Names, features, and limitations depend on broker, protocol version, and client library. Never enable a strategy by name alone; verify compatibility across all members in the group.

## 6. In-Flight Messages When Partitions Are Revoked

An in-flight message is one fetched by a consumer or dispatched to a worker whose business processing is still incomplete. This is the highest-risk window during rebalances or shutdowns.

Example:
1. Consumer A reads message at offset 120.
2. A sends a database update request.
3. Partition is revoked while the request is running.
4. Consumer A does not know whether the database committed.
5. Consumer B acquires the partition and resumes from the last committed offset.

If A committed the business effect yet not the offset, B may reprocess message 120. If A committed offset 121 before the business effect was durable, a crash can skip the message.

### States to Distinguish

- Fetched: message pulled from the broker.
- Dispatched: message handed to a worker.
- Processing: business logic executing.
- Effect committed: side effect durable per contract.
- Offset committed: consumer position persisted.
- Acknowledged/completed: workflow reached terminal state per contract.
- Unknown: consumer cannot determine whether side effect committed.

Fetched or dispatched does not mean completed. Commit offsets only once processing semantics satisfy required criteria.

## 7. Offset Commits and Risk of Loss or Duplicate Processing

Offsets usually represent the next position a consumer will read in a partition. Committing an offset tells the broker that messages before that position have been handled per application semantics.

### Commit Before Business Effect

~~~text
Read message
   |
   v
Commit offset
   |
   v
Write database
   |
   v
Process crash
~~~

If the offset advances past the message before the database write commits, the message may never be re-read. This is a business-effect loss window.

### Business Effect Before Offset Commit

~~~text
Read message
   |
   v
Write database succeeds
   |
   v
Process crashes before offset commit
   |
   v
Message re-read
~~~

This is a duplicate processing window. If the consumer is idempotent, reprocessing can return the existing result without creating new side effects.

### Principle

For standard at-least-once processing, commit business effects before offsets to avoid losing messages, then protect redelivery with idempotency/deduplication. Where broker and datastore support integrated transactions, stronger semantics may apply, yet actual transaction scope must still be verified.

Never label a system exactly-once solely because the broker provides a transactional producer. Exactly-once has bounded scope; side effects in databases or external providers still require dedicated coordination.

## 8. Committing Offsets by Contiguous Completed Prefix

When a partition is processed concurrently, messages may finish out of fetch order. Offset commits must never skip past an incomplete message if doing so would omit it after a restart.

Suppose a partition has offsets 10, 11, 12:
- 10 is still processing.
- 11 completed.
- 12 completed.

The consumer must not commit offset 13 while 10 remains incomplete. The highest safe point stays ahead of offset 10 per broker offset semantics.

Once 10 completes, the consumer can commit the next offset past the contiguous completed run.

### Tracking Per-Partition Completion

Track:
- Fetched offsets.
- In-flight offsets.
- Business-effect-completed offsets.
- Contiguous completed offset.
- Committed offset.
- Assignment generation/epoch if provided by client.

When using worker pools, completion callbacks must update state per partition and offset. Never use one global “last processed offset” variable when multiple partitions run concurrently.

## 9. Ordering and Partition Keys

Ordering is typically guaranteed only within a partition, not across the entire topic or consumer group. During a rebalance, messages remain in their partitions while owning consumers change.

Determine:
- Which keys guarantee same-aggregate routing to one partition.
- Whether ordering is required per customer/order/account.
- Whether worker pools invert processing order inside a partition.
- Whether retries let later messages finish ahead of earlier ones.
- Whether rebalances let two workers process the same key concurrently.
- Whether versions/CAS are needed to prevent stale updates.

If business invariants require per-key sequentiality, you can:
- Keep one sequential worker per partition.
- Use keyed executors for per-key serialization.
- Use version checks or optimistic concurrency.
- Use idempotency to handle redeliveries.
- Avoid committing offsets past incomplete messages.

Raising concurrency without considering ordering can boost throughput while lowering correctness.

## 10. Graceful Shutdown and Partition Revocation

A consumer stopped cleanly should follow an explicit handoff sequence.

### Reference Shutdown Sequence

1. Mark instance unready if relevant endpoints exist.
2. Stop polling or accepting new messages per client API.
3. Handle revoke/shutdown signals and block new work dispatch for outgoing partitions.
4. Drain in-flight work within a finite timeout.
5. Commit offsets only for the contiguous completed prefix.
6. Cancel or time out incomplete tasks per policy.
7. Release resources and consumer group membership.
8. Record incomplete task state so the next consumer can reprocess safely.
9. Exit process before the termination grace period expires.

### Drain Deadlines

Draining must never wait forever. Set:
- Overall shutdown deadline.
- Max duration per operation.
- Reserved buffer for commit/cleanup.
- Behavior when dependencies stop responding.
- Rules for marking `UNKNOWN`.
- Force-termination conditions.

If drain times out, leave unfinished messages eligible for re-reading and rely on idempotency. Never commit offsets to mask unfinished work.

## 11. Rolling Deployments and Consumer Changes

Rolling deployments cause old and new consumer versions to coexist temporarily. Rebalances may occur repeatedly as instances rotate.

Check:
- Can new consumers read older message/schema formats?
- Are new configs compatible with old binaries during rollout?
- Are group protocols/assignment strategies compatible across members?
- Are offset serialization and metadata compatible?
- Can old consumers be revoked mid-message?
- Can rollbacks still read messages produced by the new version?
- Do state stores/changelogs recover cleanly across versions?

### Reducing Deployment Disruption

- Roll out in small batches.
- Use readiness probes so traffic waits until consumers are initialized.
- Drain before terminating.
- Avoid restarting the entire group simultaneously.
- Cap concurrent departing members.
- Preserve backward compatibility for messages and state.
- Monitor rebalance counts, pause times, and backlog.
- Maintain a rollback plan and rollout abort thresholds.

Never assume rolling updates are automatically safe. Restarting all consumers almost simultaneously can strip the group of all processing capacity.

## 12. Autoscaling and Continuous Rebalances

Autoscaling on CPU, queue depth, or lag can create feedback loops:
1. Lag climbs.
2. Autoscaler adds consumers.
3. Group rebalances.
4. Processing pauses and state reinitializes.
5. Lag climbs further.
6. Autoscaler adds even more consumers.
7. Rebalances repeat.

This is rebalance churn. Adding consumers does not always increase throughput, especially with fixed partition counts or database bottlenecks.

### Scaling Policy Factors

- Scale-up thresholds and stabilization windows.
- Scale-down cooldowns.
- Max consumers relative to partition count.
- Warm-up/startup duration.
- Rebalance duration.
- State restoration cost.
- Dependency capacity.
- Consumer processing concurrency.
- Lag and oldest message age.

Use hysteresis or stabilization to stop rapid scale-up/down cycles. Measure verified goodput after each scaling step, not merely replica count.

## 13. Heartbeats, Poll Intervals, and Long-Running Processing

Many consumer protocols use heartbeats or similar liveness signals to track active members. A consumer may be evicted from the group if heartbeats lag or the client fails to advance within poll/progress limits.

Distinguish:
- Heartbeats prove protocol communication with the coordinator.
- Poll/progress shows the application continues participating in the read/consumer loop.
- Business processing shows a message finished.
- Offset commits show positions were saved.

Healthy heartbeats do not prove in-flight messages finished. Conversely, long message processing does not mean the process died, yet can exceed client limits and trigger rebalances.

### Handling Long Tasks

- Avoid blocking event loops/consumer threads if clients require periodic polling.
- Offload work to a bounded worker pool.
- Maintain heartbeats/polls per contract.
- Track task duration and oldest in-flight age.
- Enforce timeouts and cancellation.
- Never dispatch unboundedly and exhaust memory.
- Commit offsets by contiguous completion.
- Route timed-out tasks to controlled retry/recovery.

Specific values like heartbeat intervals, session timeouts, or max poll intervals depend on broker/client; never copy defaults from one platform to another unchecked.

## 14. State Stores and Post-Assignment Initialization

Some consumers maintain local per-partition state: aggregation windows, deduplication caches, local indexes, or stream-processing state stores. When a partition moves to another consumer, state must be restored from changelogs, snapshots, or durable sources.

Check:
- Is state tied to partition identity and version?
- Does restore finish before processing new messages?
- Are state snapshots consistent with committed offsets?
- Does restore spike load on brokers/storage?
- Can consumers process messages while state is incomplete?
- Do repeated rebalances continuously restart restores?
- Is old state cleaned up safely after revocation?

Never process messages requiring state before restoration finishes. Mark partitions unready and cap concurrent restores if needed.

## 15. Poison Messages and Retries During Rebalances

A repeatedly failing message can stall partition progress or block later messages where ordering applies. Rebalances can redeliver that poison message repeatedly across newly assigned consumers.

Ensure:
- Permanent vs. transient error classification.
- Bounded delivery/processing attempts.
- Backoff with jitter.
- Policy-driven dead-lettering.
- Recording original partition/offset and event ID.
- Preserving payloads/evidence needed for investigation.
- Never silently ACKing or skipping if business contract requires processing.
- Replay backed by idempotency and audits.

If DLQ publish succeeds while the original message offset remains uncommitted, the message may be redelivered and republished to DLQ. Use idempotent DLQ keys or broker transactions if supported, and test the failure window between DLQ publish and offset commit.

## 16. Fault Model for Consumer Rebalances

Failures to test include:

| Failure Mode | How to Induce | Primary Risk |
|---|---|---|
| Consumer crash | Kill process mid-message | Redelivery, duplicate side effects |
| Graceful shutdown | Send termination signal | Incomplete drain or wrong commit |
| Revoke in flight | Trigger rebalance while task runs | Stale worker keeps writing |
| Network partition | Isolate consumer from coordinator | Member evicted while process still runs |
| Heartbeat delay | CPU starvation or pause | Unintended rebalance |
| Slow handler | Dependency slower than poll/progress budget | Member deemed unresponsive |
| Scale-up | Add multiple consumers | Pauses and assignment churn |
| Scale-down | Remove members | Partition revokes and drain |
| Rolling deploy | Rotate binaries in batches | Mixed-version incompatibility |
| Coordinator failover | Restart/failover coordinator | Group recovery and offset behavior |
| Slow state restore | Throttle storage throughput | Partition assigned yet unready |
| Poison message | Repeat failing message | Partition stalled, DLQ duplicates |
| Offset commit timeout | Drop commit response | Unknown outcome and replay |
| Repeated rebalances | Continuously flap membership | Backlog and latency climb |

Each scenario needs:
- Group ID and partition scope.
- Consumer version/config.
- Message ID and offset.
- Expected side effects.
- Fault start/end.
- Expected assignment and offset.
- Stop conditions.
- Evidence to collect.

## 17. Sample Test Case: Partition Revoked While Message Is Incomplete

**ID:** QUEUE-REBALANCE-INFLIGHT-01

**Objective:** prove an in-flight message is safely redelivered when a consumer loses partition ownership, with zero lost business effects and zero duplicates.

**Preconditions:**
- Consumer group with at least two partitions.
- Ability to trigger controlled consumer join/leave or rebalance.
- Messages carry stable event IDs.
- Business datastore enforces unique/idempotency constraints by event ID.
- Visibility into offsets, assignments, and transaction states.
- Fault controller and stop conditions ready.

**Execution:**
1. Run baseline with stable consumer group.
2. Publish message M to partition P and record event ID/offset.
3. Consumer A receives M and starts processing.
4. Pause or delay a dependency to hold M in-flight.
5. Trigger rebalance by adding Consumer B or revoking A.
6. Verify A stops dispatching new messages for P.
7. Observe A draining or cancelling M per deadline.
8. Verify offset commit does not advance past M if business effect is incomplete.
9. Consumer B receives P and re-reads M as required by offset.
10. Let B process M and commit business effect.
11. Inject crash or dropped commit acknowledgement in a test variant.
12. Re-read datastore and reconcile event ID, side effect, and offset.
13. Verify group stabilizes and backlog keeps shrinking.

**Pass Criteria:**
- No message skipped due to premature offset commit.
- M is redelivered as needed.
- One logical event produces one business effect per contract.
- Consumer A writes no stale results after losing ownership.
- Offset commits advance only across contiguous completed prefixes.
- Rebalance finishes within target bounds.
- Backlog and oldest message age return to thresholds.
- Evidence links event ID, partition, offset, consumer, and run.

## 18. Testing Offset Commits and Side Effects

Include dedicated fault points:

### Case A: Crash Before Business Commit

- Consumer reads message.
- Consumer starts transaction.
- Process crashes before commit.
- Message is re-read.
- Zero partial business state.

### Case B: Crash After Business Commit, Before Offset Commit

- Business effect is durable.
- Process crashes before offset commit.
- Message is redelivered.
- Idempotency blocks duplicate side effects.
- Consumer commits offset after verifying effect exists.

### Case C: Offset Commit Response Lost

- Consumer sends offset commit.
- Broker may have saved the offset.
- Response is dropped.
- Consumer restarts and reads from potentially advanced position.
- Reconcile business effects and offset state; never assume timeouts mean commit failed.

### Case D: Revoke While Async Worker Runs

- Consumer thread receives revoke.
- Worker continues running.
- Assignment moves to a new consumer.
- Old worker may finish side effects.
- Resource requires idempotency/versioning/fencing to prevent conflicts.
- Offsets commit strictly per verified state.

## 19. Measuring Rebalances and Processing Interruptions

Track at group, partition, and business levels.

### Group Metrics

- Rebalance count/rate.
- Rebalance duration.
- Group stable/unstable duration.
- Member count.
- Assignment changes.
- Join/leave/failure counts.
- Coordinator errors.
- Rebalance reasons if exposed by client.

### Partition/Consumer Metrics

- Partition ownership per member.
- Unowned time or paused time.
- Consumer lag and oldest message age.
- Fetch rate and processing rate.
- In-flight count/age.
- Processing duration.
- Offset commit latency/failures.
- State restore duration.
- Revoked/assigned partition counts.
- Worker cancellation/drain duration.

### Business Metrics

- Verified goodput.
- Logical event completions.
- Duplicates/dedup hits.
- Failed/unknown operations.
- DLQ count.
- Business invariant violations.
- Workflow deadline misses.
- Backlog drain time.

Never watch rebalance counts alone. A fast rebalance that causes duplicate payments fails; a slower rebalance that protects journeys may carry lower risk depending on SLO/RTO.

## 20. Evidence and Traceability

Each test run should store:
- Experiment ID, Run ID, and Fault ID.
- Group ID, topic/stream, and partition.
- Consumer instance ID, build, and config.
- Pre/post assignments.
- Event ID, offset, and key.
- Fetch, dispatch, processing, commit, and acknowledgement timestamps.
- Business transactions/references.
- Revoke/assign callback events.
- Consumer lag and queue age.
- Errors, retries, cancellations, and DLQ records.
- Data reconciliations.
- Target vs. actual SLO/RTO/RPO.

### Correlation

Propagate event IDs or logical operation IDs across producers, brokers, consumers, and datastores. Record separate attempt IDs per processing attempt. Avoid high-cardinality event IDs as metric labels; use logs/traces for investigation.

If clocks skew between brokers, consumers, and datastores, record clock offsets or use sequences/offsets for authoritative ordering. Never infer strict causality from wall-clock timestamps alone.

## 21. Pass/Fail Criteria

| Category | Pass Condition | Fail Condition |
|---|---|---|
| Assignment | Partitions have valid owners per group contract | Two members simultaneously treated as valid owners |
| Revoke | Consumers halt new dispatches for revoked partitions | Keeps accepting new messages post-revoke |
| In-flight | Tasks drain/cancel or replay safely | Tasks dropped or stale workers overwrite state |
| Offsets | Commits only contiguous completed prefixes | Commits past incomplete messages |
| Delivery | Redeliveries drop zero logical events | Messages skipped |
| Idempotency | One logical event yields contract-compliant effects | Duplicate business effects |
| Ordering | Ordering invariants hold within key/partition scope | Out-of-order state transitions |
| Recovery | Group stabilizes and backlog shrinks within deadline | Rebalance churn or sustained backlog growth |
| State restore | Partitions process only once state is ready | Processing with missing/stale state |
| Observability | Events, offsets, owners, and side effects traceable | Cannot determine how far messages were processed |

A redelivered message is not automatically a bug under at-least-once semantics with working deduplication. Failure conditions are lost messages, out-of-contract duplicate side effects, ordering violations, or failing to recover within required bounds.

## 22. Common Mistakes

**Assuming rebalance automatically halts old consumers.** Processes can keep running post-revoke. Block dispatch and protect resources with idempotency/versioning/fencing.

**Committing offsets upon fetch.** Crashes before business commits lose effects. Commit per processing semantics.

**Committing highest completed offset under parallel processing.** Can skip incomplete earlier offsets. Commit contiguous completed prefixes.

**Treating redeliveries as broker bugs.** At-least-once redelivers after crashes. Consumers must be idempotent.

**ACKing before durable side effects.** Messages can drop on crash. Define commit/ack boundaries clearly.

**Waiting indefinitely to drain on shutdown.** Deployments can hang or get force-killed. Set deadlines and let unfinished messages replay safely.

**Scaling consumers aggressively on lag.** Rebalance churn can worsen lag. Use stabilization and measure goodput.

**Skipping mixed-version rollout tests.** New consumers may fail on old messages or old state. Test compatibility.

**Using heartbeats as proof of business progress.** Live members do not mean messages are completing. Monitor in-flight age and business completions.

**Parallel processing breaking ordering.** Same partition does not automatically guarantee sequential worker-pool execution. Preserve per-key ordering where invariants require.

**Skipping crash-after-commit-before-offset tests.** This is a major duplicate window. Use idempotency and fault injection.

**Checking only whether the group is stable.** Group stability neither proves data correctness nor cleared backlogs. Reconcile business effects and goodput.

## 23. Checklist for Rebalance, Consumer Changes, and Processing Interruptions

### Design

- [ ] Partition ownership and assignment strategy defined.
- [ ] Rebalance triggers and protocol versions documented.
- [ ] Eager/cooperative behavior verified against actual client.
- [ ] Consumer revoke handlers halt new work dispatch.
- [ ] In-flight tasks have drain/cancel deadlines.
- [ ] Offsets commit by contiguous completed prefix.
- [ ] Business effects and offset commits have explicit failure policies.
- [ ] Idempotency/deduplication protects redeliveries.
- [ ] Per-partition/key ordering defined.
- [ ] State restore completes before processing.
- [ ] Rolling deployments and autoscaling include stabilization.
- [ ] Retries, DLQs, and poison messages are bounded.

### Testing

- [ ] Consumer join/leave and scale-up/scale-down.
- [ ] Graceful shutdown with in-flight messages.
- [ ] Sudden process kill mid-processing.
- [ ] Network partitions and heartbeat delays.
- [ ] Slow handlers exceeding poll/progress budgets.
- [ ] Offset commit timeouts and dropped responses.
- [ ] Crashes before/after business commits.
- [ ] Repeated rebalances and coordinator failovers.
- [ ] Mixed-version consumer rollouts/rollbacks.
- [ ] Slow state restores and poison messages.
- [ ] Duplicate deliveries and per-key ordering.

### Evidence

- [ ] Pre/post assignments and revoke/assign timelines.
- [ ] Event IDs, partitions, offsets, and consumer identities.
- [ ] In-flight, completed, and committed offsets.
- [ ] Business transactions and deduplication outcomes.
- [ ] Rebalance duration and group stability.
- [ ] Lag, oldest message age, and verified goodput.
- [ ] DLQ, retries, cancellations, and unresolved operations.
- [ ] Data invariants and side effects reconciled.
- [ ] RTO/SLOs and recovery limits evaluated.
- [ ] Acceptance criteria, limitations, and runbooks archived.

Rebalances, consumer changes, and processing interruptions are normal events in a consumer group's lifecycle. Reliability depends on how consumers hand off partitions, manage in-flight messages, commit offsets after business effects, guard redeliveries with idempotency, and restore state cleanly. When these failure windows are fault-injected and reconciled using event IDs, offsets, and business evidence, teams can scale or deploy consumers without compromising event stream integrity.
