# Broker Restarts Lose State or Multiple Replicas Process Duplicates

## 1. Identifying the Two Incident Categories

A Spring Cloud Service Broker can run multiple replicas for high availability. Each replica receives OSB requests, records service instances/bindings, creates asynchronous operations, and calls the provider to provision or reclaim resources. If state lives only in a single process's memory, the broker can lose track of in-flight work after a Pod restart. If multiple replicas process the same operation without coordination, they can create duplicate databases, credentials, or provider tasks.

Two common symptoms:

- **Lost state after restart:** the platform received `202 Accepted`, yet after a broker restart `last_operation` cannot find the operation or returns stale state; workers do not resume the work; the provider resource was created while the broker lost the mapping.
- **Duplicate processing across replicas:** two retry requests or two workers claim the same operation; the provider receives multiple create/delete calls; state gets overwritten; multiple resources end up belonging to a single service instance.

Both issues can occur simultaneously. For instance, replica A calls the provider to create a database successfully but gets killed before saving the provider resource ID. Replica B picks up the message again and calls create a second time. The result is one service instance owning two databases while the operation store knows only one or neither of them.

In the `SPRING_CLOUD_SERVICE_BROKER` module, treat the broker as a distributed system: HTTP requests, the operation store, queues, workers, provider APIs, and multiple replicas can all experience timeouts, restarts, or redelivery of the same message. Business state must be durable; every side effect needs idempotency or reconciliation; and operation ownership must be coordinated through shared storage.

```mermaid
flowchart TB
    Platform[OSB Platform]
    LB[Load balancer / Kubernetes Service]
    A[Broker replica A]
    B[Broker replica B]
    DB[(Shared operation / instance store)]
    Q[(Durable queue / outbox)]
    W1[Worker A]
    W2[Worker B]
    Provider[Provider API]
    Platform --> LB
    LB --> A
    LB --> B
    A --> DB
    B --> DB
    DB --> Q
    Q --> W1
    Q --> W2
    W1 --> Provider
    W2 --> Provider
    W1 --> DB
    W2 --> DB
```

## 2. Distinguishing Ephemeral Data from Business State

Not all in-process data must be persisted. What matters is distinguishing data that can be reconstructed from data that must survive restarts.

| Data | Can It Live Only in Memory? | Reason |
|---|---|---|
| In-flight HTTP request object | Yes, for the duration of the request | If the process stops, the client can retry; requests must be handled idempotently. |
| Reloadable catalog cache | Yes, if backed by an authoritative source and refresh mechanism | Cache is not the single source of truth. |
| Service instance mapping | No | Needed to retrieve, update, bind, and deprovision the exact provider resource. |
| Binding records and credential references | No | Needed to unbind, rotate, and revoke credentials accurately. |
| Operation ID, state, and operation type | No | Platform polls `last_operation` across restarts. |
| Provider task/resource ID | No | Needed to query status or reconcile with the provider after timeouts. |
| Retry count, checkpoint, and lease | No, when used for worker coordination | Prevents duplicate execution and resumes from the right step. |
| Active trace/span | No need to keep the live span object | Essential trace context can be persisted; runtime spans end with the process. |
| Local metric counters | Not a business source of truth | Metrics can reset; never use them to recover operations. |

A core principle: a process can restart at any moment, so completing an operation must never depend on a Java object, `Map`, scheduler, or `Mono` residing solely in one replica's heap.

## 3. Durable State Storage Architecture

The broker should store instances, bindings, and operations in a database shared by all replicas. Workers may run in separate processes or inside the same application, yet state must live outside process lifecycles.

An operation record typically needs:

```text
operation_id
instance_id
binding_id
operation_type
state
payload_version
request_fingerprint
provider_name
provider_task_id
provider_resource_id
current_step
retry_count
lease_owner
lease_until
fencing_token
version
last_error_code
created_at
updated_at
completed_at
```

These are illustrative fields. A real design must restrict sensitive data and define indexes, retention, and foreign-key relationships. Never store raw passwords, tokens, or private keys in operation payloads. Store a secret reference pointing to a secret manager or encrypted credential store.

Abbreviated schema example:

```sql
CREATE TABLE service_instance (
    platform_id VARCHAR(100) NOT NULL,
    instance_id VARCHAR(100) NOT NULL,
    service_id VARCHAR(100) NOT NULL,
    plan_id VARCHAR(100) NOT NULL,
    state VARCHAR(30) NOT NULL,
    provider_resource_id VARCHAR(255),
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    PRIMARY KEY (platform_id, instance_id)
);

CREATE TABLE broker_operation (
    operation_id VARCHAR(100) PRIMARY KEY,
    platform_id VARCHAR(100) NOT NULL,
    instance_id VARCHAR(100) NOT NULL,
    operation_type VARCHAR(40) NOT NULL,
    state VARCHAR(30) NOT NULL,
    provider_task_id VARCHAR(255),
    current_step VARCHAR(80),
    retry_count INTEGER NOT NULL DEFAULT 0,
    lease_owner VARCHAR(120),
    lease_until TIMESTAMP,
    fencing_token BIGINT NOT NULL DEFAULT 0,
    version BIGINT NOT NULL DEFAULT 0,
    last_error_code VARCHAR(100),
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);

CREATE INDEX idx_operation_instance
    ON broker_operation(platform_id, instance_id, created_at);
```

Primary keys and unique constraints must accurately reflect platform ID scoping. If a broker serves multiple platforms, never assume a client-supplied `instance_id` is globally unique across the entire broker unless the system enforces it.

## 4. Why Storing Operations in Memory Causes State Loss

A naive implementation might store operations in a `ConcurrentHashMap`:

```java
Map<String, Operation> operations = new ConcurrentHashMap<>();
```

This works for demos or unit tests, but it is unsuitable as a production state store. When a process restarts:

- The map is recreated empty and all running operations vanish.
- Other replicas cannot read operations created by the first replica.
- Platform polls may land on another replica and receive not found.
- Restarted workers do not know which steps already completed.
- The provider resource may exist while the broker lost the ID needed to manage it.

If the initial response was `202 Accepted`, the broker committed to accepting the work. Therefore, before returning `202`, the operation and everything needed for recovery must be committed to a durable store.

Safe sequence:

1. Validate the request and resolve `instance_id`/`binding_id`.
2. Create or load the instance record by idempotency key.
3. Create the operation record in `PENDING` state.
4. Write the outbox dispatch event in the same transaction.
5. Commit the transaction.
6. Return `202 Accepted` along with the operation ID.
7. The outbox publisher sends the message to the queue; workers pick it up afterward.

If the transaction fails, do not return `202`. If the queue is temporarily unavailable after commit, the outbox publisher can retry when the system recovers.

## 5. Transactional Outbox Prevents Lost Work

A common bug is writing the operation to the database and publishing the message as two unlinked actions:

```text
Save operation -> process crash -> publish message never happens
```

Or publishing first and then rolling back the database:

```text
Publish message -> worker starts -> database transaction rolls back
```

A transactional outbox closes this gap by recording the operation and the dispatch event inside the same database transaction.

```mermaid
sequenceDiagram
    participant API as Broker API
    participant DB as Database
    participant O as Outbox publisher
    participant Q as Durable queue
    participant W as Worker
    API->>DB: BEGIN
    API->>DB: INSERT operation PENDING
    API->>DB: INSERT outbox event
    API->>DB: COMMIT
    API-->>API: Return 202 + operation ID
    O->>DB: Read unpublished outbox row
    O->>Q: Publish event
    Q-->>O: Broker acknowledgement
    O->>DB: Mark outbox published
    Q->>W: Deliver event
```

The outbox publisher may send the same event multiple times if the process stops after the queue acknowledges the message but before the database marks it published. Thus, an outbox does not by itself provide exactly-once side effects at the provider. Workers must still be idempotent and guard against duplicate execution.

## 6. Why Do Multiple Replicas Process Duplicates?

Common causes include:

- Two workers read the same message due to queue redelivery or visibility timeout expiration.
- Two replicas both run scheduled pollers and select the same `PENDING` operation.
- The platform retries `PUT` after a lost response; the retry hits a different replica.
- A worker runs slowly and its lease expires; a second worker claims the operation while the first is still running.
- The provider performed the side effect before the broker saved the result; a retry creates an extra resource.
- Queue consumers commit offsets/acks at the wrong time, causing message redelivery.
- Missing unique constraints or transaction boundaries for instances/operations.

You cannot assume a message is delivered only once. Most queues and distributed workers use at-least-once delivery; messages can be redelivered. The practical goal is handling duplicates safely via idempotency, durable state, and fencing.

## 7. Claiming Operations with Database Locks or Leases

Workers need a claim mechanism so only one valid worker performs state transitions at any given moment.

One approach is claiming via a conditional update statement:

```sql
UPDATE broker_operation
SET state = 'RUNNING',
    lease_owner = :workerId,
    lease_until = :leaseUntil,
    fencing_token = fencing_token + 1,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE operation_id = :operationId
  AND state IN ('PENDING', 'RETRY_WAIT')
  AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP);
```

The worker proceeds only if the updated row count equals 1. If it equals 0, another worker already claimed the operation, it finished, or it is not eligible to run.

Another approach uses `SELECT ... FOR UPDATE SKIP LOCKED` inside a short transaction so multiple workers pull distinct operations. Exact syntax and behavior depend on the database. Never hold row locks across network calls to providers, as long transactions cause contention and lock timeouts.

### 7.1. Leases Need Expiration and Renewal

Leases allow another worker to take over when a process dies. However, a lease can expire while an old worker is still executing a slow provider call, letting a new worker claim the same operation. Therefore, leases must combine heartbeats, timeouts, and fencing tokens.

- Workers renew their lease while holding the operation.
- If renewal fails, the worker must stop writing results and must not start new side effects.
- Every claim increments `fencing_token`.
- Every state update must check that the worker still holds the current fencing token.
- Provider calls should have their own timeouts and idempotency keys.

### 7.2. Fencing Tokens Prevent Stale Workers from Overwriting

Suppose worker A claims token 7, stalls for a long pause, and its lease expires. Worker B re-claims with token 8 and completes the operation. When worker A wakes up, it must not be allowed to write state using token 7.

Example:

```sql
UPDATE broker_operation
SET state = 'SUCCEEDED',
    updated_at = CURRENT_TIMESTAMP
WHERE operation_id = :operationId
  AND lease_owner = :workerId
  AND fencing_token = :fencingToken
  AND state = 'RUNNING';
```

If the update affects zero rows, the worker lost ownership. Fencing tokens protect database state; to prevent duplicate side effects at the provider, you still need provider idempotency or resource lookup before creating.

## 8. Idempotency at OSB Requests

The platform may resend a `PUT` request when it misses the response, even though the broker already committed the operation. The broker must detect duplicate requests using business identity and meaningful payload fields.

For provisioning, keys typically include:

- Platform identity.
- `service_instance_id` from the URL.
- `service_id` and `plan_id`.
- Normalized parameters and context fields that affect the resource.

Behavior to test:

| Duplicate Request | Expected Behavior |
|---|---|
| Same instance ID, same service/plan and parameters | Return existing response or operation per OSB contract; do not create a new instance/resource. |
| Same instance ID, different service/plan | Return an appropriate conflict; do not silently alter the instance. |
| Same instance ID, conflicting parameters | Detect differing fingerprint and reject per policy/API contract. |
| Request lands on another replica | Read the exact same record in the shared store; do not depend on local memory. |

Add a unique constraint on `(platform_id, instance_id)`. Use transactions and normalized request fingerprints to compare retries. Never hash arbitrary raw JSON if key ordering or number formatting can skew the fingerprint; canonicalize first.

## 9. Idempotency in the Provider Adapter

Idempotency at the HTTP layer is not enough. The broker may send a provider request, the provider executes it, and the response is lost. On retry, the broker does not know whether the side effect happened.

Prioritize in order:

1. Use a stable provider idempotency key derived from the operation ID.
2. Attach ownership tags/metadata to the provider resource, such as `broker_instance_id` and `broker_operation_id`.
3. Before recreating, query the provider resource/task by key or tag.
4. If the provider supports neither lookup nor idempotency, use internal locks/ledgers and reconciliation; never retry blindly after an indeterminate outcome.

Example provider header:

```http
POST /v1/databases HTTP/1.1
Idempotency-Key: op-provision-1001-01
Content-Type: application/json
```

This header is only an example; names and semantics vary by provider. Do not blindly add `Idempotency-Key` if the provider does not support it. Some providers require tokens in the body or custom metadata.

If the provider lacks idempotency, the broker can query resources by tag before creating. Resources must be tagged from creation or backed by an external request record for correlation. When unable to determine whether the provider created the resource, leave the operation in reconciliation-required state rather than creating a second resource.

## 10. Operation State Machines and Checkpoints

Long operations should be broken into recoverable steps. Example database provisioning:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CLAIMED
    CLAIMED --> CREATING_PROVIDER_RESOURCE
    CREATING_PROVIDER_RESOURCE --> PROVIDER_TASK_PENDING
    PROVIDER_TASK_PENDING --> CONFIGURING_ACCESS
    CONFIGURING_ACCESS --> VERIFYING
    VERIFYING --> SUCCEEDED
    CREATING_PROVIDER_RESOURCE --> RETRY_WAIT
    PROVIDER_TASK_PENDING --> RETRY_WAIT
    CONFIGURING_ACCESS --> CLEANUP_REQUIRED
    VERIFYING --> CLEANUP_REQUIRED
    RETRY_WAIT --> CLAIMED
    CLEANUP_REQUIRED --> FAILED
    SUCCEEDED --> [*]
    FAILED --> [*]
```

Persist `current_step` and any received IDs after each critical side effect. For example, once the provider returns `provider_task_id`, save it immediately before moving to the polling step. If the worker restarts, it resumes querying the existing task instead of resending the create request.

Checkpoints must reflect verified events. Do not mark `RESOURCE_CREATED` before the provider confirms or the resource can be queried. If the provider times out with an unknown outcome, use `OUTCOME_UNKNOWN`/`RECONCILIATION_REQUIRED` rather than assuming create failed.

## 11. Recovering Operations After a Broker Restart

When the application restarts, do not immediately re-run all `RUNNING` operations. Another worker may still be processing one or its lease may still be valid.

Recovery sequence:

1. Initialize database, queue, and provider adapter connections.
2. Wait for readiness of mandatory dependencies.
3. Find operations in `PENDING`, `RETRY_WAIT`, or `RUNNING` with expired leases.
4. Claim via transaction/lease and increment the fencing token.
5. Read `current_step`, `provider_task_id`, and provider resource mapping.
6. Query provider status before repeating any non-idempotent side effect.
7. Resume the missing step or transition to reconciliation.
8. Update operation state and instance state inside appropriate transactions.
9. Route operations exceeding retry limits or deadlines to dead-letter/manual review per policy.

Do not reset all `RUNNING` operations to `PENDING` on startup. Doing so can cause work already performed by the provider to execute again. Inspect leases, heartbeats, and provider state instead.

## 12. `last_operation` Must Read from the Shared Store

After the broker returns `202 Accepted`, the platform can send polls to any replica. The `last_operation` endpoint must never read state from a local cache or in-process map.

Flow example:

```mermaid
sequenceDiagram
    participant P as Platform
    participant A as Replica A
    participant B as Replica B
    participant DB as Shared operation DB
    P->>A: PUT instance (accepts_incomplete=true)
    A->>DB: Save operation op-1001
    A-->>P: 202 + operation ID
    P->>B: GET last_operation
    B->>DB: SELECT operation op-1001
    DB-->>B: RUNNING
    B-->>P: 200 state=in progress
```

A crucial test is sending the create request to replica A and polling replica B. Results must be consistent. If each replica maintains a separate database or unsynced cache, the broker will return erratic states.

Keep terminal operations long enough per retention policy to support platform poll retries, support investigations, and audits. Do not delete an operation immediately when the worker finishes if the platform may still query `last_operation`.

## 13. Kubernetes Replicas, Readiness, and Graceful Shutdown

In Kubernetes, a Deployment can run multiple Pods. Operational settings reduce failures during rollouts or restarts:

- All replicas share the same database, queue, and appropriate secret store.
- Readiness succeeds only when the Pod can serve requests safely.
- Liveness reflects whether the process is alive, without depending on every external provider.
- Graceful shutdown stops claiming new work and gives in-flight requests time to complete.
- Worker leases and durable queues let other Pods take over when an old Pod stops.
- `PodDisruptionBudget` helps limit voluntary disruptions, though it does not replace idempotency or persistence.

Configuration example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-broker
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: service-broker
  template:
    metadata:
      labels:
        app: service-broker
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: broker
          image: registry.example.com/service-broker:2.4.0
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
```

This is an illustrative manifest. Configure service accounts, secrets, resources, ports, probes, and storage for your real environment. Do not use `replicas: 1` as a long-term fix for duplicate processing; a single replica can still restart and lose state if persistence is broken.

## 14. Graceful Shutdown of Workers

When a Pod receives `SIGTERM`:

1. Flip readiness to false so it stops receiving new requests.
2. Stop claiming new operations.
3. Allow in-flight HTTP requests to finish within the grace period.
4. Running workers can finish a safe step or persist a checkpoint.
5. Release leases if possible; if killed, leases expire so another worker can claim.
6. Never ACK a message before state/side effects are durably recorded per the processing contract.

With Spring Boot, enable graceful shutdown:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 45s
```

This timeout must be shorter than `terminationGracePeriodSeconds` so the process has time to stop before Kubernetes sends `SIGKILL`. Workers executing long tasks need checkpoints and leases; never rely on always finishing cleanly inside a single shutdown window.

## 15. Distinguishing Lost-State Errors from Duplicate-Processing Errors

| Symptom | Possible Cause | Evidence to Look For |
|---|---|---|
| `last_operation` returns not found after restart | Operation kept only in memory or another replica uses a different store. | Missing DB row; logs show 202 request before restart. |
| Operation stays `in progress` forever | Worker died, queue message lost, lease never expired, or no recovery job. | State, `lease_until`, heartbeat, queue lag, and worker logs. |
| Provider has resource but broker lacks mapping | Process died after provider success before committing result. | Provider tag/task ID, audits, and operation checkpoints. |
| Two databases created | Non-idempotent retry or multiple workers processing simultaneously. | Provider audits, idempotency keys, worker owners, and operation history. |
| Operation state regresses backward | Stale worker overwrote newer state or missing version/fencing check. | Updated version, fencing token, concurrent update logs. |
| One replica returns `succeeded`, another returns `in progress` | State kept in local memory/cache or broken cache invalidation. | DB endpoint/config, cache keys, and request routing. |
| Queue keeps redelivering continuously | Worker crashes before ACK, poison message, or non-retryable error. | Delivery count, DLQ, consumer exceptions, and ack timing. |

Diagnostics must cross-check both the broker database and the provider. Do not conclude the provider has not created the resource just because the broker lacks a provider resource ID; the side effect may have happened while the commit was lost.

## 16. Recovering Operations Lost After a Restart

When platform polls cannot find an operation or an operation disappears after a restart:

1. Gather `instance_id`, `operation_id`, platform ID, and request timestamp.
2. Search for the operation record in the shared database under the right platform scope.
3. Verify whether the database matches the exact endpoint/schema used by all replicas.
4. Check pre-restart logs to confirm whether the broker returned `202`.
5. Check outbox/queue to see whether the event was committed and published.
6. Query the provider by idempotency key, tags, or provider task ID to see whether side effects occurred.
7. If the resource exists, restore the mapping and continue the operation via an audited workflow.
8. If the resource does not exist and the outcome is certain, re-enqueue the operation with the old idempotency key.
9. If indeterminate, move to reconciliation/manual review; never blindly create a new resource.

If the operation record truly was not persisted despite returning `202`, that is a design bug to fix at the transaction boundary. Do not try to work around it merely by increasing platform polling duration.

## 17. Handling Duplicate Processing Across Replicas

When duplicate provider resources or operations are discovered:

1. Pause consumers/workers or cap concurrency if duplicate side effects are ongoing.
2. Identify all related operations and provider resources using `instance_id`, `operation_id`, provider task IDs, and tags.
3. Determine whether multiple workers claimed the same operation or multiple requests created duplicate instances.
4. Inspect unique constraints, leases, fencing tokens, and transaction boundaries.
5. Determine which resource is canonical using mappings and audits; never delete a resource based solely on similar names.
6. Revoke credentials or clean up surplus resources via a controlled workflow and data policy.
7. Resume workers only after deploying the idempotency/claim fix.
8. Reconcile the broker database with the provider to confirm only the intended resource remains.

Never directly edit state to `SUCCEEDED` to stop platform polling without verifying provider state. Also do not delete operation history before finishing the investigation.

## 18. Testing Restarts and Concurrency

Tests must reproduce the failure windows rather than merely invoking service methods sequentially.

### 18.1. Restart After Returning 202

1. Send a provision request and receive `202` with an operation ID.
2. Verify the operation and outbox committed.
3. Stop the worker or application context.
4. Start another replica sharing the same database/queue.
5. Poll `last_operation` from the new replica.
6. Verify the worker resumes from the checkpoint and the operation completes properly.

### 18.2. Two Workers Claiming the Same Operation

1. Create one `PENDING` operation.
2. Use a barrier so two workers attempt to claim it simultaneously.
3. Verify only one claim succeeds.
4. Verify provider create executes according to the idempotency contract.
5. Stop the lease-winning worker and let its lease expire.
6. Have another worker re-claim with a higher fencing token.
7. Verify the stale worker cannot overwrite the new state.

### 18.3. Provider Succeeds but Response Is Lost

1. Fake provider creates the resource and records the idempotency key.
2. Simulate a timeout before the broker receives the response.
3. Worker retries or recovery runs.
4. Verify the broker looks up the resource/task instead of creating a new one.
5. Verify only one provider resource exists and the mapping is restored.

### 18.4. Request Retries Hitting Different Replicas

Send the same `PUT` request twice through the load balancer, ensuring the two requests can reach two different Pods. Verify unique constraints, idempotent responses, and consistent operation IDs. Do not only test calling the same service object twice within a single process.

## 19. Observability and Alerting

To detect state loss or duplicate processing early, monitor:

| Metric/Log | Anomaly Indicator |
|---|---|
| Count of `PENDING`/`RUNNING` operations | Rising steadily or operations aging past threshold. |
| Operation lease expirations | Workers dying or failing to renew leases. |
| Claim conflict count | Multiple workers contending for the same operation; spikes require investigation. |
| Duplicate idempotency hits | Retries recognized; high volume may reflect timeouts/client retries. |
| Provider resources per instance | An instance holds more resources than designed. |
| Queue redeliveries/DLQ | Worker crashes or poison messages. |
| Outbox unpublished age | Publisher failing to dispatch events. |
| Operation state regressions | State overwritten or missing version checks. |
| Provider task succeeded while operation pending | Database finalization/update failed. |

Structured logs should include `operation_id`, `instance_id`, operation type, worker ID, fencing token, provider task ID, and correlation ID. Never use per-request unique IDs as high-cardinality metric labels. Never log credentials or full provider responses.

## 20. Prevention Checklist

1. Instances, bindings, and operation state are stored in a shared database.
2. `202 Accepted` is returned only after operation and outbox commit.
3. Queues are durable and workers handle at-least-once delivery safely.
4. Unique constraints protect instances and operations within platform scope.
5. Workers claim operations via transactions, leases, or time-bounded locks.
6. Leases include heartbeats, fencing tokens, and ownership checks on updates.
7. Provider requests use idempotency keys or tag-based resource lookups.
8. Operations store checkpoints and provider task/resource IDs for resumption.
9. `last_operation` reads the shared store, never local memory.
10. Worker recovery does not blindly reset all `RUNNING` operations.
11. Graceful shutdown stops new claims and supports checkpoint/lease recovery.
12. Retries, timeouts, restarts, queue redelivery, and multi-replica scenarios are tested.
13. Reconciliation detects orphan resources, missing mappings, and stuck operations.
14. Operation history, audits, and secret references have proper retention and backups.

## 21. Key Principles to Remember

- Process restarts are normal; business state must never depend on a single replica's heap.
- Multiple replicas and queue redelivery mean the same operation can be delivered multiple times; workers must be idempotent.
- Persist the operation and outbox in the same transaction before returning `202 Accepted`.
- Use a shared database, unique constraints, and stable operation IDs so all replicas observe the same state.
- Leases/locks coordinate work claims; fencing tokens stop stale workers from overwriting newer state.
- Provider idempotency or tag lookups prevent duplicate side effects after indeterminate timeouts.
- Save checkpoints, provider task IDs, and resource mappings to resume across restarts.
- `last_operation` always reads durable state; never delete operations before polling/retention windows expire.
- Reconciliation is essential to detect and repair drift between the broker database and the provider.
- Testing for restarts, concurrency, and provider timeouts must cover HTTP, persistence, workers, and provider adapters.

## References

- [Open Service Broker API v2.17](https://github.com/openservicebrokerapi/servicebroker/blob/v2.17/spec.md): idempotency, asynchronous operations, and the `last_operation` contract.
- [Spring Cloud Open Service Broker 4.4.1 Reference](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/): service instance/binding lifecycle and asynchronous operation support.
- [Kubernetes Deployments – Rolling updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-update-deployment): managing multiple replicas during rollouts.
- [Kubernetes Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): termination and graceful shutdown behavior.
- [PostgreSQL – Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row-level locking and transaction concurrency.
- [Microservices.io – Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html): persisting business state and event dispatch in the same transaction.
