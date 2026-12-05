# Operating Multiple Replicas with Shared State

A service broker often has to serve multiple platform requests simultaneously and maintain operations that can last from several seconds to several minutes. When load increases or fault tolerance is needed, the broker can run multiple replicas behind a load balancer. For this model to work properly, every replica must see the same state for service instances, bindings, operations, and provider resources. One request might arrive at replica A, a retry at replica B, while the worker processing the operation runs on replica C.

With `SPRING_CLOUD_SERVICE_BROKER`, multi-replica deployment requires decoupling durable state from process memory, using a shared database/queue, coordinating workers safely, and maintaining idempotency end-to-end. Spring Cloud Open Service Broker provides abstractions for handling the OSB API, yet the application still must design appropriate persistence, concurrency, provider integration, health checks, and rollouts. Simply increasing the number of Pods or JVMs does not automatically make a broker a safe multi-replica system.

## 1. Multi-Replica Architecture

A common deployment model includes a load balancer, multiple broker instances, a shared state store, and external provider systems:

```mermaid
flowchart TB
    Platform[Cloud Foundry / OSB Client] --> LB[Load Balancer / Ingress]
    LB --> B1[Broker Replica A]
    LB --> B2[Broker Replica B]
    LB --> B3[Broker Replica C]
    B1 --> DB[(Shared Database)]
    B2 --> DB
    B3 --> DB
    B1 --> Q[(Shared Queue / Outbox)]
    B2 --> Q
    B3 --> Q
    Q --> W1[Worker A]
    Q --> W2[Worker B]
    W1 --> Provider[Infrastructure Provider API]
    W2 --> Provider
    Provider --> W1
    Provider --> W2
    W1 --> DB
    W2 --> DB
```

Each replica can receive HTTP requests and execute stateless logic. Long-lived state is persisted in the shared database; asynchronous work is recorded via an outbox or durable queue. Workers can run in the same process as the HTTP server or in a separate deployment, but they must share the operation store and obey the claim/lease mechanism.

Components to distinguish:

- **Broker replica:** a process/JVM/Pod running the same application version and serving requests.
- **Load balancer:** distributes requests to healthy replicas; not a store for business state.
- **Shared database:** the source of truth for instances, bindings, operations, idempotency, and external resource mappings.
- **Queue/outbox:** stores work to be executed and allows workers to resume after restarts.
- **Provider:** the external system that creates or reclaims real resources.
- **Configuration/secret store:** supplies consistent configuration and matching credentials to all replicas.

## 2. Why State Must Not Live in a Single Replica's Memory

Suppose the platform sends `PUT /v2/service_instances/instance-123` to replica A. A stores `PROVISIONING` state in a `HashMap` and returns `202 Accepted`. When the platform polls `last_operation`, the load balancer may route the request to replica B. B has no data in memory and returns that the instance/operation does not exist.

Even if sticky sessions are enabled so the platform usually hits A, the system still fails when A restarts, is replaced, or is removed from the load balancer by health checks. Sticky sessions only control routing; they do not provide persistence or high availability for state.

Do not store the following business data in memory only:

- Service instances and lifecycle state.
- Bindings, consumer identities, and secret references.
- Operation IDs, operation states, retry counts, and next retry times.
- Provider external resource IDs and ownership metadata.
- Idempotency keys/fingerprints and results needed for retry recovery.
- Unpublished outbox events or worker claims/leases needed for recovery.

Memory remains useful for catalog caches, connection pools, or reproducible temporary data. Caches must have a TTL/refresh policy and must never be the source of truth for access control or lifecycle state. When a cache miss occurs, a replica must be able to read the data back from the shared store.

## 3. Shared Database as the Source of Truth

All replicas must connect to the same logical database or a database cluster providing appropriate consistency. The database can be PostgreSQL, MySQL, or another RDBMS supported by the application; what matters is that every replica sees the same committed data and the same unique constraints/transaction semantics.

Data groups typically shared:

| Data Group | Contents to Store |
|---|---|
| `service_instance` | Instance ID, service/plan, tenant context, desired/observed state, external resource mapping. |
| `service_binding` | Binding ID, instance ID, consumer, state, secret reference, and provider credential identity. |
| `operation` | Operation ID, instance/binding, type, state, progress, retry metadata, and normalized errors. |
| `idempotency_record` | Scope/key, request fingerprint, operation ID, and safely replayable result. |
| `outbox_event` | Unpublished events, event ID, operation ID, secret-free payload, and timestamp. |
| `worker_lease` (if separate table) | Worker owner, lease expiry, attempt/version, and claim timestamp. |

Abbreviated schema example:

```sql
CREATE TABLE broker_operation (
    operation_id VARCHAR(100) PRIMARY KEY,
    resource_id VARCHAR(255) NOT NULL,
    operation_type VARCHAR(40) NOT NULL,
    state VARCHAR(40) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_retry_at TIMESTAMP,
    claimed_by VARCHAR(100),
    lease_until TIMESTAMP,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);

CREATE INDEX ix_operation_due
    ON broker_operation(state, next_retry_at);
```

This is an illustrative schema. Add foreign keys, indexes, uniqueness constraints, and retention policies according to your actual data model. Do not create a separate operation table per replica or use a local embedded database per Pod.

### Database Consistency and Failover

Replicas must connect to a database endpoint with appropriate failover. If using read replicas, do not read an operation immediately after writing from a read replica with replication lag if OSB polling must observe the new state right away. Read from the primary for read-after-write queries or use an appropriate consistency strategy.

Database failover can close existing connections. Connection pools must detect broken connections and open new ones; the application must handle transaction rollbacks/indeterminate commits safely. Never assume a statement sent to the database definitely did not commit merely because the client received an exception.

## 4. Stateless HTTP Replicas

The HTTP layer should be able to serve the same request on any replica. This requires:

- Not keeping operation state solely in object fields or local maps.
- Not relying on session affinity to locate instances/bindings.
- Persisting required data before returning a response to the platform.
- Using request IDs/correlation IDs for tracing, not as substitutes for business keys.
- Every replica running the same contract, auth policy, and compatible configuration version.
- Every response being built from the database/operation store or safely confirmed results.

A service can use Spring MVC or WebFlux. Regardless of the stack, instances must read/write the shared store. With a reactive stack, repositories and transaction managers must be reactive-compatible if R2DBC transactions are needed; never mix blocking JDBC onto the event loop. With MVC, keep transactions short and do not hold database connections open while waiting on provider HTTP calls.

## 5. Multi-Replica Workers and Operation Claiming

If every replica runs a scheduler scanning `PENDING` operations, multiple replicas may pick the same operation and call the provider concurrently. The broker needs an atomic claim mechanism so one worker owns the operation for a bounded period.

A claim workflow:

1. A worker finds an operation that is due.
2. In a short transaction, it updates the state/lease if the operation is unclaimed or its previous lease has expired.
3. Only the worker that successfully updates exactly one record proceeds to process it.
4. Commit the transaction before calling the provider.
5. After getting the result, open another transaction to save state and external IDs.
6. If the worker dies, the lease expires so another worker can resume.

SQL example using a conditional update:

```sql
UPDATE broker_operation
SET claimed_by = :worker_id,
    lease_until = :lease_until,
    state = 'RUNNING',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE operation_id = :operation_id
  AND state IN ('PENDING', 'RETRY')
  AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP);
```

The worker proceeds only if the updated row count is `1`. If it is `0`, the operation was already claimed by another worker or is no longer in a valid state. Depending on the database, you can implement the same idea with `SELECT ... FOR UPDATE SKIP LOCKED`, optimistic locking, or queue visibility timeouts.

Do not hold row locks or open database transactions while calling the provider. Leases also do not replace idempotency: an old worker may still be running after its lease expires due to an in-flight network call. Provider calls must use idempotency keys or support lookup/reconciliation.

## 6. Shared Outbox and Queue

If the broker needs to dispatch asynchronous work, write the instance/operation and outbox event in the same database transaction. A dispatcher or worker reads the outbox and publishes messages. This prevents the scenario where the database commits but queue publishing is lost.

```mermaid
sequenceDiagram
    autonumber
    participant A as Replica A
    participant DB as Shared DB
    participant D as Outbox Dispatcher
    participant Q as Shared Queue
    participant W as Worker Replica
    participant P as Provider

    A->>DB: BEGIN: instance + operation + outbox
    A->>DB: COMMIT
    D->>DB: Claim unpublished event
    D->>Q: Publish event
    Q-->>W: Deliver operation ID
    W->>DB: Claim operation lease
    W->>P: Provider API (stable idempotency key)
    P-->>W: Result
    W->>DB: Save result + operation state
```

Queues typically provide at-least-once delivery. An event may be redelivered if the dispatcher dies after publishing but before marking it `published`. Workers must deduplicate by event/operation ID and verify state before executing side effects. Do not claim exactly-once semantics solely because a queue is used.

If using the database as a simple queue, add indexes for due operations, bound batch sizes, and use a contention-free claim mechanism. As load grows, you can move to a dedicated message broker while preserving the outbox or a guarantee against losing jobs between the DB and queue.

## 7. Idempotency Across Replicas

A platform request may hit replica A and a retry may hit replica B. Both replicas must recognize it as the same logical operation:

- Use `instance_id` as the stable identifier for a service instance.
- Use `binding_id` as the stable identifier for a binding.
- Enforce unique constraints on instance/binding IDs within the appropriate scope.
- Persist the operation ID and the fingerprint of the accepted request.
- Derive a stable provider idempotency key from the logical operation, rather than generating a new key on every retry.
- When the same ID arrives with a different fingerprint, return a conflict per policy; do not overwrite the record.
- When the provider outcome is unknown, look up/reconcile before executing side effects again.

Example of two concurrent requests:

```text
Platform -> Replica A: PUT instance-123
Platform -> Replica B: retry PUT instance-123

Replica A -> Shared DB: INSERT instance-123 (unique key)
Replica B -> Shared DB: INSERT instance-123 (duplicate key)

Replica A: creates operation op-456 + outbox
Replica B: reads existing instance/operation

Provider: receives only one logical create thanks to idempotency key
```

Do not use synchronized blocks or `ConcurrentHashMap` as distributed locks. Those constructs only coordinate threads within a single JVM and do not prevent another replica from performing the same action.

## 8. Operation Polling Must Read Shared State

The OSB API may require the platform to poll `last_operation` after the broker returns `202 Accepted`. Any replica receiving the GET must read the same operation record.

Principles:

- The operation ID is persisted before returning the async response.
- Operation state, safe descriptions, and retry metadata are committed to the shared database.
- GET `last_operation` only reads state; it must not re-trigger provider work.
- Repeated polling must not increment attempt counts or create side effects.
- Newly started replicas can immediately return the accurate state of older operations.
- If using a cache, configure invalidation/TTL and ensure stale cache entries never mask completed states.

When an operation transitions to `SUCCEEDED` or `FAILED`, all replicas must see the post-commit result under the consistency contract. If using read replicas with lag, polling should read from the primary or use a read-your-writes mechanism.

## 9. Configuration and Secrets Must Be Consistent

Replicas need the same logical configuration, though not necessarily every identical runtime value. For instance, provider endpoints, broker API version, database schema version, and policies must be compatible; `POD_NAME`, hostnames, or worker IDs must differ.

Configuration groups that should be centrally managed:

| Setting | How to Manage |
|---|---|
| Database URL/pool | Environment-specific config, HA endpoint, and bounded pool size. |
| Broker authentication | Secret manager/Kubernetes Secret/VCAP services depending on platform. |
| Provider credentials | Workload identity or secret store with least privilege. |
| Encryption keys | KMS/secret manager; every replica must have access to active key versions. |
| OSB/catalog configuration | Versioned configuration, synchronized rollout, and compatibility checks. |
| Worker identity | Unique per-replica/process ID for auditing and lease ownership. |

Do not hardcode passwords in images or commit them into `application.yml`. If binding credentials are encrypted in the database, all replicas must access the same key material or KMS key alias to decrypt them; key rotation must include a compatibility period for older data.

## 10. Load Balancing, Readiness, and Liveness

The load balancer should send traffic only to replicas that have initialized all dependencies required to serve requests. Distinguish between:

- **Liveness:** whether the process is still alive and can keep running; transient provider errors do not necessarily require liveness to fail.
- **Readiness:** whether the replica can accept traffic; for example, the application context is ready, configuration is valid, and the database is reachable per policy.
- **Startup probe:** gives the application time for startup or initialization/migrations before liveness begins.

Do not include every dependency in liveness. If a provider goes down temporarily and liveness fails, the orchestrator can continuously restart all replicas and worsen the incident. Readiness can reflect database unreachability, but avoid rapid flapping; use suitable timeouts, thresholds, and grace periods.

Example Spring Boot Actuator and Kubernetes probe configuration:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

```yaml
spec:
  containers:
    - name: broker
      ports:
        - name: http
          containerPort: 8080
      startupProbe:
        httpGet:
          path: /actuator/health/liveness
          port: http
        periodSeconds: 5
        failureThreshold: 30
      livenessProbe:
        httpGet:
          path: /actuator/health/liveness
          port: http
        periodSeconds: 10
      readinessProbe:
        httpGet:
          path: /actuator/health/readiness
          port: http
        periodSeconds: 5
```

This is a sample configuration; exact health endpoints and properties depend on the Spring Boot version, security chain, and management port. Expose only minimal health endpoints to the probe network, and secure the remaining actuator endpoints.

## 11. Graceful Shutdown and Handling In-Flight Workers

When deploying a new version or scaling down, a replica may receive SIGTERM. If the process stops immediately while executing a provider call, the operation may remain in `RUNNING` state without a recorded result.

The application should:

1. Stop accepting new requests when shutdown begins per the server/orchestrator mechanism.
2. Stop claiming new operations.
3. Give in-flight requests time to finish within the shutdown grace period.
4. Commit confirmed states/results before closing connection pools.
5. If a worker cannot finish, let its lease expire so another worker can take over the operation.
6. When a new worker takes over, inspect provider state/idempotency before executing side effects.

Do not mark an operation `FAILED` solely because the JVM was stopped. If it is unknown whether the provider already executed side effects, store a reconcilable state (`UNKNOWN`/`RECONCILIATION_REQUIRED`) or allow the lease to expire by design.

## 12. Scaling HTTP Replicas and Workers Independently

HTTP requests and provider background work have different load profiles. They can run in the same deployment or be split into two workloads:

| Model | Advantages | Conditions |
|---|---|---|
| Same replica runs API and worker | Simple, fewer moving parts | Must bound worker concurrency so requests are not starved. |
| Separate API deployment and worker deployment | Independent scaling by request rate and backlog | Share DB/queue, schema, and operation contract. |
| Workers split by provider/operation type | Isolates provider quotas and timeouts | Job routing and credential permissions must be controlled. |

If splitting workers out, API replicas still write operations/outbox records; worker replicas consume the queue. Do not let each API Pod run an uncoordinated in-memory scheduler.

### Concurrency and Provider Quotas

Scaling workers too aggressively can exceed provider quotas, trigger rate limits, or create connection pressure. Bound:

- Total concurrent operations system-wide.
- Concurrent operations per provider account/region.
- Requests per tenant/service plan.
- Timeouts, retry budgets, and backoff.
- Connection pool sizes and queue consumer concurrency.

You can use distributed semaphores, queue partitions, or quota stores to enforce global limits. An in-JVM semaphore only limits a single replica; using local limits alone causes total concurrency to grow linearly with replica count.

## 13. Rolling Deployments and Schema Compatibility

During a rolling update, old and new versions may run concurrently for a window of time. Because they read/write the same shared database, schema migrations must remain backward-compatible throughout the rollout.

Expand-contract strategy:

1. **Expand:** add nullable columns/tables/indexes compatible with existing code.
2. Deploy the new version capable of reading both old and new schemas.
3. Backfill data if needed via a controlled job.
4. Switch the write path to the new schema once all replicas are compatible.
5. **Contract:** drop old columns/fields only after no old replica or worker uses them anymore.

Do not deploy a breaking schema migration before updating replicas if the rolling deployment allows two versions to run side by side. Use Flyway/Liquibase or a migration tool with a clear workflow; avoid letting all replicas run uncoordinated migrations simultaneously if the tool/design does not support it.

Operation payloads and outbox events also require versioning. New workers may receive older events still sitting in the queue; maintain backward compatibility or include a payload migration step.

## 14. Blue-Green Deployments and Rollbacks

A blue-green deployment runs old and new environments in parallel and shifts traffic once checks pass. For a service broker, watch both HTTP traffic and workers:

- Do not allow blue and green to process the same operation without claiming/idempotency.
- Both versions must be compatible with the shared database and message schemas during the transition.
- If changing provider API behavior or credential formats, sequence migrations and rollouts carefully.
- On code rollback, the schema must remain compatible with the older version.
- Do not roll back a change that already created provider side effects without appropriate reconciliation/compensation.

Rolling back a binary cannot automatically undo database or provider state changes. Distinguish deployment rollbacks from business/state rollbacks.

## 15. Observability Across Multiple Replicas

Logs and metrics must identify which replica handled a request while still tracing a single operation across replicas.

Structured logs should contain:

- `service_instance_id` or `binding_id` when appropriate.
- `operation_id` and correlation/trace ID.
- `replica_id`/Pod name and worker ID.
- Operation type, state transitions, and attempt count.
- Sanitized provider request ID and external resource ID.
- Duration, error category, and retry decision.

Do not log passwords, tokens, Authorization headers, raw binding credentials, or provider responses containing secrets. Do not use unbounded instance IDs/operation IDs as metric labels due to high cardinality; use logs/traces for detailed identifiers.

Metrics to monitor:

| Metric | Purpose |
|---|---|
| HTTP request rate/latency/errors | Evaluate load and API quality. |
| Active operations by state | Detect backlogs or stuck operations. |
| Outbox/queue backlog and age | Monitor dispatch/worker lag. |
| Worker lease expiry/reclaim | Detect dead workers or overly slow processing. |
| Provider latency/rate-limits/errors | Monitor infrastructure dependencies. |
| Database pool active/idle/wait | Detect connection exhaustion. |
| Readiness transitions/restarts | Detect unstable replicas. |
| Reconciliation and idempotency conflicts | Detect state drift or conflicting requests. |

Dashboards should distinguish single-replica errors from system-wide failures, provider outages, and database outages. If every replica fails on the database, restarting individual Pods will not fix the root cause.

## 16. Controlling Database Connection Pools

Each replica usually maintains its own connection pool. With `N` replicas and `M` max connections per pool, potential total connections approach `N × M`, excluding workers, migrations, and administrative tasks.

For example, 6 replicas with a max pool size of 20 can open up to 120 connections. If the database only allows 80 connections for the broker, scaling out will fail even though each replica works fine in isolation.

Be sure to:

- Calculate the total connection budget for the entire deployment.
- Cap pool size based on maximum replica count and real load.
- Set appropriate connection timeouts and validation.
- Keep transactions short; do not hold connections while calling provider HTTP APIs.
- Monitor active, idle, pending, and timed-out connections.
- Reserve capacity for migrations, failovers, and operational tasks.
- Use a pooler if the architecture/database requires one, while verifying transaction/connection semantics.

## 17. Cloud Foundry and Kubernetes Integration

### Cloud Foundry

A broker registration points to the broker's logical endpoint. When the broker runs multiple instances behind the router/load balancer, all instances must share the same database, operation store, provider configuration, and broker authentication policy. Do not rely on the platform hitting the exact same application instance on retries or polling.

If using VCAP services or environment bindings to supply database/credentials to the broker app, each instance must receive the same logical service binding and appropriate permissions. Verify how the platform scales app instances, performs health checks, and executes rolling restarts in your foundation.

### Kubernetes

A Deployment can run multiple Pods, and a Service/Ingress distributes requests. Readiness probes remove unready Pods from endpoints; liveness probes check the process. Use PersistentVolumes for a dedicated database only when the architecture truly calls for it; in many broker deployments, the database is a managed service outside the cluster.

Workers can be a separate Deployment with its own replica count and autoscaling driven by queue backlog. If using a CronJob or scheduled task for reconciliation, ensure runs cannot overlap uncontrollably; use distributed locks/leases or idempotent jobs.

Pod disruption budgets, termination grace periods, and rolling update strategies reduce disruption, but they do not replace durable operation state and graceful shutdown inside the application.

## 18. Testing a Multi-Replica Deployment

Unit tests are not enough to prove shared state works across processes. Run proper integration, load, and failure tests:

1. Send a provision request to replica A and poll `last_operation` through replica B; B must see the same operation.
2. Send two concurrent requests with the same `instance_id` to two replicas; only one logical resource is created.
3. Two workers see the same operation simultaneously; only one worker claims it successfully.
4. Stop a worker after provider success but before DB commit; another worker reconciles the existing resource instead of creating a new one.
5. Restart a replica while an operation is running; other replicas continue serving requests/polling.
6. Database failover drops old connections; the application pool recovers without creating duplicate side effects.
7. The queue/outbox delivers duplicate events; consumers deduplicate by operation/event ID.
8. During a rolling deploy with two versions running concurrently, schemas and event payloads remain compatible.
9. Scale workers up; provider quotas and the database connection budget are not exceeded.
10. Readiness fails on one Pod; the load balancer stops sending traffic to that Pod.
11. Graceful shutdown stops claiming new jobs and allows leases to recover interrupted jobs.
12. Credential rotation takes effect across all replicas without exposing secrets.

Use test database/queue instances and a fake provider capable of simulating timeouts after side effects. Verify the actual count of created resources, database state, and logs/metrics; checking only HTTP 200/202 is insufficient.

## 19. Pre-Scale-Out Checklist

- All replicas share the same logical database and operation store.
- Instance, binding, and operation states are never stored solely in memory/sessions.
- Instance IDs, binding IDs, operation IDs, and provider idempotency keys are stable across replicas.
- Unique constraints and optimistic locking protect concurrent requests.
- Workers claim operations via shared, coordinated leases/queues/locks.
- Outbox and consumers handle at-least-once delivery without assuming exactly-once.
- `last_operation` reads shared state and triggers no side effects.
- Provider quotas and worker concurrency have system-wide limits.
- Configuration, broker credentials, provider secrets, and encryption keys are consistent and rotated safely.
- Readiness/liveness are properly separated; health checks do not cause restart storms.
- Graceful shutdown and lease recovery handle in-flight operations.
- Database pools are sized for the total replica count.
- Migrations and outbox payloads are compatible across rolling/blue-green deployments.
- Logs/traces correlate operations across replicas without containing secrets.
- Integration tests cover multi-replica behavior, concurrency, failover, retries, and rollouts.

Operating multiple replicas is safe only when replicas act as stateless workers over a single durable state store. Store instances, bindings, and operations in a shared database; use an outbox/queue with claim leases for background work; preserve idempotency across requests and providers; and implement health checks, graceful shutdown, pool sizing, and compatible migrations. The platform can then send requests or poll any healthy replica while the broker returns consistent results and recovers cleanly after a process stops.
