# Coordinating Background Workers to Prevent Duplicate Task Execution

A service broker often runs multiple application replicas to handle load and remain available when a pod or server fails. These replicas may simultaneously read the operation queue, scan the database for due work, or receive a redelivered message. If each worker decides to process work without a shared claim mechanism, two workers may concurrently provision a database, update the same service instance, or deprovision the same resource.

In the SPRING_CLOUD_SERVICE_BROKER module, preventing duplicate task execution must be designed at the deployment and state-store layers. A single in-memory scheduler only coordinates one process; it cannot protect multiple replicas. A simple distributed lock is also insufficient if an old worker keeps running after its lease expires. You must combine durable operation state, atomic claiming, leases/fencing, idempotent backend actions, per-instance ordering, and controlled retry workflows.

## 1. Why Multiple Workers May Process the Same Task

Common scenarios:

- Two pods run a scheduled poller at the same time and both see a PENDING operation.
- The message broker redelivers a message because the consumer did not acknowledge it before the visibility timeout.
- A worker called the cloud provider but crashed before writing a checkpoint; the message is delivered to another worker.
- Worker A pauses for a long time, its lease expires, worker B takes over; then A resumes running.
- A rolling update deployment leaves old and new pods running side by side for a period.
- Two different triggers enqueue the same operation, such as an outbox publisher and a recovery scanner.
- A request retry generates a duplicate event while the previous event is still being processed.

Because delivery is typically at-least-once and processes can stop at any moment, you cannot rely on the assumption that a message arrives only once. The practical goal is to ensure only one worker owns an operation at a time while all side effects can be safely repeated or reconciled.

## 2. Distinguishing Operation, Message, and Worker Attempt

Three concepts should be stored separately:

| Concept | Meaning | Example |
|---|---|---|
| Operation | Durable business intent submitted by the platform | Provision instance X |
| Message/event | Notification waking a worker to process an operation | OperationCreated(op-123) |
| Worker attempt | One time a worker acquires the right to process an operation | Worker pod-7 claims op-123 for the second time |

One operation may produce multiple messages due to retries or outbox redelivery. One operation may also have multiple worker attempts over time if a prior worker crashes or its lease expires. All these attempts must still serve the same operation ID and the same logical resource.

Never create a new operation ID every time a message is redelivered. The operation ID represents the business task; the message ID represents one event emission; the attempt number represents how many times a worker has claimed processing.

## 3. Invariants When Running Multiple Workers

Before picking a queue or lock, define the conditions that must always hold:

- An operation has at most one valid owner at any point in time.
- A worker without a current lease must not write checkpoints or terminal results.
- An instance must not run two incompatible lifecycle operations concurrently.
- Duplicate events must not create extra logical operations or resources.
- Worker restarts can resume from saved state/checkpoints.
- Operations are not lost when a pod is deleted or the broker restarts.
- Operations that exhaust retries transition to a state requiring intervention rather than being silently dropped.
- An older operation must not overwrite a newer instance state.

These invariants must be enforced by the database, a queue with appropriate semantics, or a shared coordinator. An AtomicBoolean, synchronized block, or ConcurrentHashMap inside a JVM cannot protect across multiple pods.

## 4. Durable Operation Model

An operation table may contain:

| Field | Purpose |
|---|---|
| operation_id | Stable identifier of the logical operation |
| aggregate_id | Affected service instance |
| operation_type | PROVISION, UPDATE, or DEPROVISION |
| status | PENDING, RUNNING, RETRY_WAIT, SUCCEEDED, FAILED |
| attempt | Number of times claimed or started |
| owner_id | Worker currently owning the operation |
| lease_until | Timestamp when the current processing lease expires |
| fencing_token | Monotonically increasing number per claim |
| next_attempt_at | Timestamp when the operation is eligible for retry |
| checkpoint | Saved progress so a worker can resume |
| created_at, updated_at | Creation and update timestamps |
| completed_at | Timestamp when a terminal state was reached |

Column names are an illustrative model. Lease, attempt history, checkpoint, or event data can be split into separate tables when needed for auditing and storage management.

The operation record must be persisted durably before returning 202 Accepted to the platform. If the message queue is unavailable, the outbox event remains in the database for the publisher to resend. When using direct database polling, the PENDING operation itself is the durable queue.

## 5. Atomic Claiming Instead of Read-Then-Lock

A common mistake is for workers to read the PENDING list and then update each record afterward:

    Worker A: SELECT operation WHERE status = PENDING
    Worker B: SELECT operation WHERE status = PENDING
    Worker A: processes op-123
    Worker B: processes op-123

Both workers already observed the same record before either changed its state. Claiming must be an atomic operation in the state store.

With databases supporting row locking and SKIP LOCKED, you can claim in batches:

~~~sql
BEGIN;

SELECT operation_id
FROM broker_operation
WHERE status IN ('PENDING', 'RETRY_WAIT')
  AND next_attempt_at <= CURRENT_TIMESTAMP
ORDER BY created_at
FOR UPDATE SKIP LOCKED
LIMIT 10;

-- Update the locked rows to RUNNING,
-- set owner_id, lease_until, and increment fencing_token.

COMMIT;
~~~

This is SQL pseudocode for databases supporting PostgreSQL-like syntax. Verify the exact syntax and semantics of your actual database engine. Claiming and updating owner/lease/token must happen inside the same transaction; never commit after the SELECT and update in a separate transaction.

Another option is compare-and-set:

~~~sql
UPDATE broker_operation
SET status = 'RUNNING',
    owner_id = :worker_id,
    lease_until = :lease_until,
    attempt = attempt + 1,
    fencing_token = fencing_token + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE operation_id = :operation_id
  AND status IN ('PENDING', 'RETRY_WAIT')
  AND next_attempt_at <= CURRENT_TIMESTAMP;
~~~

Only the worker receiving an updated row count of 1 may process the operation. If the count is 0, another worker already claimed it, the operation is not yet due, or the state changed. The worker must skip that record and not call the backend.

When claiming a batch, bound the record count to worker capacity and lease duration. Do not claim hundreds of operations and leave them sitting in memory; leases could expire before the worker starts processing them.

## 6. Leases and Ownership Renewal

A lease is a time-bounded right to process. Upon claim, the worker is assigned lease_until. If processing takes longer than expected, the worker renews the lease periodically:

~~~sql
UPDATE broker_operation
SET lease_until = :new_lease_until,
    updated_at = CURRENT_TIMESTAMP
WHERE operation_id = :operation_id
  AND status = 'RUNNING'
  AND owner_id = :worker_id
  AND fencing_token = :fencing_token
  AND lease_until > CURRENT_TIMESTAMP;
~~~

If the update affects zero rows, the worker has lost ownership or the lease has expired. The worker must stop taking further processing steps and must not write state as the current owner. Never renew a lease using only the operation ID; always verify the owner and fencing token.

Lease duration must exceed a normal processing interval yet remain short enough for another worker to take over when a worker dies. Choose the duration based on backend call times, checkpoint cadence, JVM pauses, network latency, and shutdown time. Do not pick a very long lease just to avoid heartbeating; that delays recovery when a pod dies.

## 7. Fencing Tokens to Prevent Stale Workers from Overwriting

A lease cannot force a paused process to stop immediately. Worker A may freeze longer than the lease, worker B takes over, and then A resumes after the JVM unpauses. If ownership is checked only at claim time, A can still write stale data.

A fencing token is a number that increases monotonically each time an operation is claimed:

    Worker A claims op-123 -> token 41
    A's lease expires
    Worker B claims op-123 -> token 42
    Worker B writes checkpoint token 42 -> accepted
    Worker A resumes, writes token 41 -> rejected

Every checkpoint, operation state, and instance snapshot update must include the current fencing token/version. For example:

~~~sql
UPDATE broker_operation
SET checkpoint = :checkpoint,
    updated_at = CURRENT_TIMESTAMP
WHERE operation_id = :operation_id
  AND status = 'RUNNING'
  AND owner_id = :worker_id
  AND fencing_token = :fencing_token;
~~~

A fencing token in the database only stops a stale worker from writing state into that database. If worker A already sent a command to the cloud provider before losing its lease, that command may still run on the provider. Whenever possible, pass the operation ID or token to the backend if the API supports idempotency/versioning. If the backend lacks support, the new worker must reconcile resource state before repeating side effects.

## 8. Idempotent Workers and Adapters

No distributed coordination eliminates the failure window between an external side effect and recording the internal result. For example, the provider created the database, but the worker crashed before saving the resource ID. Another worker takes over and could create a second database unless the adapter is idempotent.

Every side effect needs a logical idempotency identity:

- Provision: broker instance ID or operation ID as an external idempotency key if supported by the provider.
- Creating a binding principal: instance ID + binding ID.
- Revoking credentials: binding ID + action type.
- Update: instance ID + desired configuration/version.
- Deprovision: instance ID + resource ownership tag.

Adapters should look up existing resources by ownership metadata before creating anew. On retry, if a resource already exists and belongs to the right instance, the adapter continues or returns the current result. If a resource with the same name belongs to a different owner, do not claim it by mistake; report a conflict and handle it according to policy.

Do not assume every cloud API supports idempotency keys. For providers without that feature, attach tags/labels containing the broker instance ID and operation reference, then reconcile before creating or deleting.

## 9. Preventing Two Lifecycle Operations on the Same Instance

Atomic claiming ensures one operation record is not owned by two workers concurrently. However, one instance might have two different operation records: for instance, an update and a deprovision created concurrently. Additional per-aggregate serialization is therefore required.

Several options:

- A unique constraint allowing at most one active lifecycle operation per instance.
- Locking the parent row when creating an operation and transitioning instance state.
- Compare-and-set on the instance version/status.
- Partitioning messages by instance ID to preserve processing order.
- An aggregate command coordinator if workflows involve multiple event types and complex ordering.

Example rules:

| Instance state | New operation | Outcome |
|---|---|---|
| ACTIVE | UPDATE | Accept if plan policy permits |
| ACTIVE | DEPROVISION | Accept if no blocking bindings remain |
| UPDATING | Second UPDATE | Reject or queue per defined policy |
| UPDATING | DEPROVISION | Reject or record pending intent after update finishes |
| DEPROVISIONING | PROVISION/UPDATE/BIND | Reject |
| DEPROVISIONED | Repeated request | Handle per tombstones and OSB semantics |

Do not let workers decide ordering solely from message arrival time. Operations created from different sources may arrive in a queue out of order; state transitions in the database are the authoritative source of truth.

## 10. Per-Instance Ordering and Cross-Instance Parallelism

Brokers usually want to process many instances in parallel to boost throughput, while operations on the same instance must be serialized when dependent.

One strategy is partitioning by aggregate ID:

    Partition 0: instance-A -> provision -> update
    Partition 1: instance-B -> provision -> deprovision
    Partition 2: instance-C -> provision -> bind

Each partition can be processed sequentially while partitions run in parallel. With Kafka, keying messages by instance ID routes records with the same key to the same partition. However, rebalances and retries still require idempotency and state checks; in-partition ordering does not protect side effects outside the queue.

When using a database queue, you can use aggregate locks or an active-operation constraint to protect the same instance. Operations belonging to other instances can still run in parallel. Avoid global locks because they reduce throughput and create bottlenecks.

## 11. Transactional Outbox and Multiple Publishers

When a request is accepted, the broker often needs to persist the operation and send a message for a worker to process. If the database write succeeds but publishing fails, the operation gets stuck. If publishing happens before commit and the transaction rolls back, a worker receives an event with no corresponding operation.

A transactional outbox writes state and event in the same transaction:

1. Write the PENDING operation.
2. Transition the instance to the appropriate state.
3. Write the outbox event containing event ID, operation ID, aggregate ID, and version.
4. Commit.
5. One or more outbox publishers claim unpublished events.
6. The publisher sends the message and marks the event as published.

Multiple publishers can run together if event claiming is atomic via row lock/lease or compare-and-set. If a publisher sends the message successfully but crashes before marking it SENT, the event will be redelivered. Consumers must deduplicate by event ID or operation ID.

Do not delete outbox events immediately after publishing if audit/replay is needed. You can keep a published status and clean up under a separate retention policy.

## 12. Choosing Database Polling or a Message Broker

Both approaches work; choose based on scale, throughput, and operational requirements:

| Criterion | Database polling | Message broker |
|---|---|---|
| Infrastructure | Fewer components if a relational DB already exists | Requires operating a queue/cluster |
| Claiming | Row locks, leases, or compare-and-set | Consumer groups, acks, and visibility/offsets |
| Delivery | Workers re-scan due records | Typically at-least-once depending on configuration |
| Ordering | Application-designed locks/partitions | Can partition by aggregate key |
| Retry | next_attempt_at in the operation table | Retry topic/queue or delayed delivery |
| Backpressure | Batch size and polling interval | Consumer concurrency and prefetch |
| Observability | DB queries, queue age, leases | Consumer lag, redeliveries, DLQ |

Database polling fits moderate workloads when minimal infrastructure is desired. A message broker fits when producer/consumer decoupling, high throughput, or multiple worker groups are needed. Either way, operation state should still be persisted durably and workers must remain idempotent.

## 13. Retries, Backoff, and Dead-Letter Handling

Do not retry indefinitely or immediately. Operation records should track attempt, next_attempt_at, and a normalized last_error_code.

Example policy:

| Error | Behavior |
|---|---|
| Transient network timeout | Reconcile backend, then retry with backoff |
| Provider rate limit | Honor Retry-After if present and cap concurrency |
| Provider unavailable | Bounded retries with exponential backoff and jitter |
| Validation/configuration error | Mark FAILED; do not retry automatically |
| Quota exhausted | Wait for quota change or fail according to policy |
| Resource ownership conflict | Move to an investigation state; do not auto-delete the resource |
| Max attempts reached | Transition to DEAD/NEEDS_ATTENTION and raise an alert |

Dead-lettering does not mean abandoning the operation. Store the failure reason, attempt history, and a way for operators to replay or handle manually. Replays must reuse the same operation ID and idempotency identity, and verify current state before continuing.

## 14. Scheduled Scanners and Leader Election

A Spring application can use a scheduler to scan PENDING operations or expired leases. When running multiple replicas, every replica may invoke the scheduled method. This is safe if each batch is claimed atomically:

~~~java
@Scheduled(fixedDelayString = "1000")
public void scanOperations() {
    operationClaimer.claimBatch(workerIdentity, batchSize)
            .forEach(workerDispatcher::dispatch);
}
~~~

This is imperative pseudocode. If repositories are reactive, do not arbitrarily call subscribe inside a scheduler; use a managed scheduler/worker lifecycle and keep publishers inside the appropriate reactive pipeline.

Leader election can help for tasks needing a single global coordinator, such as refreshing a catalog snapshot or cleaning up a single metadata partition. However, you do not need to restrict the entire worker pool to one pod if the database/queue supports competing consumers. A single leader can become a bottleneck and single point of failure.

If using leader election, the leader lease must be renewed and carry fencing/epoch numbers. An old leader after a network partition must not continue writing state once a new leader has been elected.

## 15. Multi-Replica Deployment on Kubernetes

A Kubernetes Deployment can run multiple broker and worker replicas. Define roles clearly:

- HTTP broker replicas serve OSB requests.
- Worker replicas claim operations and call providers.
- Outbox publisher replicas emit events.
- Scheduled maintenance jobs run via a dedicated mechanism if needed.

Do not place a destructive scheduled task on every pod without a shared claim/lock. If using a Kubernetes CronJob, setting concurrencyPolicy reduces overlapping runs of a single CronJob, but it does not replace idempotency and database state guards. Pods can be terminated, jobs can be retried, and an earlier run may have already finished at the provider.

Separating the worker deployment from the HTTP deployment allows independent scaling. When workers need more CPU/memory or provider concurrency is low, scale workers by queue depth/operation age instead of scaling HTTP replicas.

Readiness and liveness probes must accurately reflect application state. Workers should not accept new operations while shutting down or disconnected from the state store/queue. Liveness probes should not restart a pod merely because a valid backend operation is taking a long time.

## 16. Graceful Shutdown and Rolling Deployments

When Kubernetes sends SIGTERM, a worker should:

1. Enter draining state and stop claiming new operations.
2. Give running attempts time to complete within the shutdown grace period.
3. Save a checkpoint before stopping if the workflow supports checkpoints.
4. Ack messages only after the operation has been durably persisted per contract.
5. If incomplete, allow the lease to expire or conditionally release the lease so another worker can take over.
6. Close clients, schedulers, and connection pools after processing finishes.

Do not mark an operation FAILED merely because the pod was terminated while the operation can still proceed. Do not ack a message before the operation/checkpoint is durably stored. Do not release a lease with an UPDATE filtering only by operation ID; check owner and fencing token so an old pod cannot release a new worker's lease.

During a rolling deployment, old and new worker versions may process operations simultaneously. Event schemas and operation state must remain backward-compatible throughout the rollout window. When changing schemas, use expand-and-contract migrations: add compatible fields, deploy consumers that understand both old and new, switch producers, and only then remove old fields.

## 17. Backpressure and Concurrency Limits

Do not claim more operations than workers can actually process. If each pod has only 8 processing slots yet claims 100 operations, 92 sit queued in memory while their leases keep ticking down.

The design should include:

- Batch sizes close to available worker slots.
- Global concurrency limits per provider if the provider enforces rate limits.
- Per-tenant concurrency limits so one tenant cannot starve others.
- Dedicated limits for heavy operations like snapshots/migrations.
- Queue age and operation deadlines to detect backlogs.
- Circuit breakers or admission control when a provider is failing.

If a provider allows at most 20 concurrent operations, use a shared concurrency quota across replicas or bounded partitions. A per-pod semaphore of 20 allows 20 times the number of pods in total, exceeding the provider limit.

## 18. Observability and Alerting

Operational metrics should include:

- Counts of PENDING, RUNNING, RETRY_WAIT, and NEEDS_ATTENTION operations.
- Age of the oldest PENDING operation.
- Number of expired leases and reclaimed operations.
- Number of rejected stale fencing tokens.
- Processing duration by operation type and provider.
- Event redeliveries, pending outbox count, and consumer lag.
- Operations reaching max attempts or entering dead-letter state.
- Duplicate resource errors/idempotency conflicts.
- Active worker slots and concurrency per provider/tenant.
- Shutdown/drain duration and operations released for takeover.

Logs should include operation ID, instance ID, worker ID, attempt, fencing token, and correlation ID. Never log credentials or full parameters. Metric labels must have bounded cardinality; use operation type, provider name, and outcome instead of instance ID.

Alert when operations remain pending too long, leases repeatedly expire, outbox age grows, DLQ grows, or a worker claims an operation without writing a checkpoint for an abnormally long period.

## 19. Testing Multiple Workers and Mid-Flight Failures

Unit tests for state transitions are not enough. You need integration tests against real databases/queues or containerized tests to verify claiming and redelivery:

| Test Case | Expected Outcome |
|---|---|
| Two workers claim the same operation concurrently | Only one worker acquires ownership |
| Two workers claim operations for different instances | Both can run in parallel |
| Two lifecycle operations on the same instance | Only the valid operation is active |
| Worker crashes after claiming | Lease expires and another worker takes over |
| Worker crashes after backend side effect, before checkpoint | New worker reconciles without creating a second resource |
| Worker A returns after B claimed | Stale fencing token cannot write state |
| Message delivered twice | Consumer deduplicates or handles idempotently |
| Publisher crashes after publish, before marking SENT | Event may redeliver, but operation does not run twice |
| Provider rate limit | Backoff and concurrency limits are respected |
| Max attempts reached | Operation transitions to needs-attention state |
| Pod receives SIGTERM mid-processing | Stops claiming new work, checkpoints/releases safely |
| Rolling deploy with new message schema | Old and new workers do not corrupt operations |

Concurrency tests should use barriers to force two workers to race on claiming and verify the final database state. Do not only assert that one of two futures succeeds; inspect owner, lease, attempt, token, and how many times the provider adapter was invoked.

## 20. Common Mistakes

- Running a scheduled method in every pod without atomic claiming.
- Reading PENDING rows and processing before updating ownership.
- Assuming a message broker guarantees once-only delivery.
- Using a distributed lock with a TTL without fencing stale workers.
- Claiming batches larger than actual processing capacity.
- Holding database transactions open while calling cloud providers.
- Creating a new operation ID on every redelivery.
- Retrying side effects without looking up previously created resources.
- Locking only the operation record without serializing per service instance.
- Using leader election as a substitute for idempotency and state guards.
- Acking messages before persisting durable checkpoints.
- Marking all operations FAILED on pod shutdown.
- Scaling per-pod semaphores without accounting for global concurrency limits.
- Deploying new workers with event schemas incompatible with older workers.

## Conclusion

To prevent multiple background workers from executing duplicate tasks, a service broker requires durable operation state, atomic claiming, renewable leases, fencing tokens, and idempotent provider adapters. Claiming prevents two workers from owning the same operation; per-instance serialization protects distinct but incompatible operations; outboxes and consumer deduplication handle redeliveries; and retries/DLQs keep work recoverable. When deploying on Kubernetes, graceful shutdown, rolling compatibility, backpressure, and metrics must accompany those mechanisms. This design allows scaling worker replicas and recovering from failures without creating duplicate resources, overwriting newer state, or losing operations the platform is waiting on.
