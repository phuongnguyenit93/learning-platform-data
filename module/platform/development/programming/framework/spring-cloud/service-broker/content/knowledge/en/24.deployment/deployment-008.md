# Resource Limits, Connections, and Load-Based Capacity Planning

## Why Does a Service Broker Need Capacity Planning?

A service broker sits between the platform and service-provisioning systems. A single OSB API request can generate substantial downstream work: persisting an operation, publishing a message to a queue, calling a provider API, creating a database or credentials, updating state, and performing reconciliation. As load increases, bottlenecks can emerge in CPU, memory, connection pools, the database, worker concurrency, provider quotas, or queues.

Merely increasing application replicas can cause the broker to open more connections and concurrent requests than the database or provider permits. Merely adding CPU/memory still leaves workers constrained by downstream API quotas. Conversely, setting limits too low leaves operations waiting in queues, triggers repeated platform polling, and pushes completion times past SLAs.

With `SPRING_CLOUD_SERVICE_BROKER`, capacity must be planned across both processing paths:

- **API path:** receives requests from Cloud Foundry/Kubernetes or an OSB platform, authenticates, validates, reads/writes metadata, and returns responses.
- **Worker path:** processes asynchronous operations, calls providers, retries, cleans up, and reconciles.

The two paths have distinct load profiles. The API path needs stable latency and request-acceptance capacity; the worker path needs controlled concurrency, bounded queues, and resumability across restarts. The deployment design must enforce these limits whether running a single replica or many replicas.

## Identifying Resources to Constrain

| Resource | Where Consumed | Risk Without Limits |
|---|---|---|
| CPU | HTTP handlers, JSON validation, serialization, workers, and encryption. | CPU throttling, higher latency, slow queue processing. |
| Memory | JVM heap, direct buffers, thread stacks, caches, request/response payloads, and in-memory queues. | Prolonged GC, OOMKill, continuous restarts. |
| HTTP connections | Connections from the broker to providers and from the platform into the broker. | Socket exhaustion, long pool waits, or provider overload. |
| Database connections | Reading/writing instances, bindings, operations, outbox, and audit records. | Connection exhaustion, blocked transactions, stalling both API and workers. |
| Worker concurrency | Number of operations actively in flight. | Excessive concurrent side effects or insufficient throughput. |
| Queue capacity | Operations waiting for a worker. | Unbounded backlog growth, long wait times, and memory/storage exhaustion. |
| Provider quotas | Requests per account, project, endpoint, or tenant. | HTTP 429, throttling, or account lockouts. |
| File descriptors and threads | Sockets, files, thread pools, and runtime. | Inability to open new connections/threads or high context switching. |

Each limit should have a clear owner and tracking metric. For instance, a connection pool limits open sockets, a bulkhead caps concurrent in-flight calls, and a rate limiter caps request rate. Never rely on a single number to cover all of them.

## Separating API Workloads and Worker Workloads

For a broker with asynchronous operations, consider separating the API process and the worker process into two Deployments or two process groups. Both can share the same codebase and domain services while using different profiles/entrypoints and resource allocations.

| Component | Primary Work | Load Characteristics |
|---|---|---|
| Broker API | Catalog, provision/update/bind requests, last_operation, and validation. | Many short requests requiring low latency and high availability. |
| Operation worker | Provider calls, job polling, retries, and compensation. | Fewer HTTP requests, yet each job can run long and hold resources. |
| Reconciliation worker | Reconciling overdue operations, orphans, and provider state. | Background execution; rate-limited so it does not starve new operations. |
| Scheduler/maintenance | Cleaning expired records, audit retention, and cache refreshes. | Periodic load; must avoid running concurrently across all replicas. |

Separating workloads lets you scale the API by request rate and workers by queue depth/age. If running together in a single Deployment, ensure thread counts, connection pools, and CPU prevent long jobs from starving OSB request handling.

Example topology:

```mermaid
flowchart TD
    P["Cloud Foundry / Kubernetes / OSB Platform"] --> API["Broker API Deployment"]
    API --> DB["Broker database"]
    API --> Q["Durable queue / transactional outbox"]
    Q --> W["Operation worker Deployment"]
    W --> PR["Provider APIs"]
    W --> DB
    S["Reconciliation scheduler"] --> Q
    S --> DB
    S --> PR
```

The queue/outbox and operation database must use shared durable storage across replicas. Never store unique operation state in a single Pod's memory; a Pod can be rescheduled at any time.

## Estimating Throughput and Concurrency

Before choosing replica counts, characterize expected load:

- Incoming OSB API request rate (requests/second).
- Ratio of synchronous to asynchronous requests.
- Average number of provider calls per operation.
- Average and p95/p99 processing durations.
- Retry, provider error, and reconciliation rates.
- Provider, database, and queue quotas.

Little's Law provides an estimate of concurrent work in flight:

\[
L = \lambda \times W
\]

Where:

- `L` is the average number of operations currently in the system.
- `λ` is the arrival rate of operations (operations/second).
- `W` is the average time from acceptance to completion (seconds).

For example, if a broker receives an average of 2 operations/second and each takes 20 seconds, roughly 40 operations are running or waiting at any given moment. If only 10 workers can execute concurrently, the queue grows whenever the arrival rate exceeds worker completion capacity.

Worker throughput is roughly bounded by:

\[
Throughput_{worker} \leq \frac{C}{S}
\]

Here `C` is concurrent operations and `S` is the duration a worker slot is occupied per operation. This is a simplified theoretical bound; real throughput also depends on provider call counts, I/O wait times, retries, and quotas.

Actual throughput is capped by the tightest bottleneck:

\[
Throughput \leq \min(WorkerCapacity, ProviderQuota, DatabaseCapacity, QueueCapacity)
\]

Do not raise concurrency past provider quotas just to shorten the queue. Doing so usually converts backlog into HTTP 429s and retries, lengthening total completion time.

## Configuring CPU and Memory for a Containerized JVM

When running Spring Boot in Kubernetes, set `requests` and `limits` based on measured consumption.

- `requests.cpu` and `requests.memory` are used by Kubernetes for Pod scheduling and certain allocation policies.
- `limits.cpu` caps CPU usage for the container; hitting the limit causes CPU throttling.
- `limits.memory` is a hard cap; exceeding it can trigger OOMKill.

A starting point for load measurement, not a universal optimum:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "768Mi"
  limits:
    cpu: "2"
    memory: "1536Mi"
```

Choose requests from steady-state consumption under normal load; choose limits from measured peaks, node capacity, and cluster policy. If the CPU limit is set too tight, the JVM can experience throttling even when the node has spare CPU. If the memory limit is below heap plus native/direct memory, thread stacks, and metaspace, the container can be OOMKilled before the heap is full.

### Sizing Heap Within Container Limits

JVM memory is more than just the heap. Total consumption includes metaspace, code cache, direct buffers, thread stacks, native libraries, and other runtime regions. Never set `-Xmx` equal to the entire `limits.memory`.

You can use a container-aware JVM and `MaxRAMPercentage` to size maximum heap relative to the memory limit:

```yaml
env:
  - name: JAVA_TOOL_OPTIONS
    value: "-XX:MaxRAMPercentage=65.0 -XX:+ExitOnOutOfMemoryError"
```

65% is only a starting point. Measure peak heap, direct memory, thread count, and GC behavior under realistic load and tune accordingly. If setting `-Xmx` explicitly, confirm it fits within the container budget. Leave headroom for native memory, agents, TLS buffers, and load spikes.

### Monitoring CPU Throttling and GC

Useful metrics:

- CPU usage and CPU throttled time.
- Heap used/committed, allocation rate, and GC pauses.
- Container working set and OOMKilled/restart counts.
- Thread counts, blocked threads, and thread pool queues.
- Direct buffer usage when running Netty/WebFlux.

If CPU throttling rises alongside latency, inspect CPU limits and requests before adding replicas. If memory climbs with the number of queued operations, the queue may be buffering payloads in memory; switch to a durable queue and bound prefetch/in-flight message counts.

## Limiting Database Connection Pools

The broker database typically stores service instances, bindings, operations, outbox records, idempotency keys, and audit logs. Each replica creates its own connection pool, so total connections grow with replica count:

\[
Connections_{total} = Replicas \times PoolSize_{perPod}
\]

For example, 6 replicas with `maximumPoolSize=15` each can open up to 90 connections. If the database allows 100 connections total for the application, headroom must be reserved for migrations, monitoring, admin access, and other apps.

A budgeting formula:

\[
PoolBudget = DBMaxConnections - ReservedConnections - OtherWorkloads
\]

\[
PoolPerPod \leq \frac{PoolBudget}{MaxReplicas}
\]

Calculate using the autoscaler's `maxReplicas`, not the current replica count. If HPA scales from 2 to 10 Pods while each Pod keeps a 30-connection pool, potential connections jump from 60 to 300.

Example HikariCP configuration:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 2000
      validation-timeout: 1000
      max-lifetime: 25m
      idle-timeout: 5m
```

These values are illustrative only. `maximum-pool-size` must be sized alongside max replicas and the connection budget. `connection-timeout` caps the wait to borrow a connection, not query execution time. `max-lifetime` should match database/proxy timeouts and sit below infrastructure connection-closure thresholds where needed.

Do not increase pool size indefinitely to clear backlogs. Once the database is saturated, extra connections usually worsen context switching, lock contention, and latency. Track active, idle, and pending connections, acquisition times, transaction durations, and query latencies.

## Limiting Outbound HTTP Connections to Providers

Brokers often call multiple providers, each with its own connection limits and quotas. When using Reactor Netty WebClient, configure per-dependency connection pools rather than an unbounded pool.

Example:

```java
ConnectionProvider providerPool = ConnectionProvider.builder("database-provider")
        .maxConnections(30)
        .pendingAcquireMaxCount(60)
        .pendingAcquireTimeout(Duration.ofSeconds(2))
        .build();

HttpClient httpClient = HttpClient.create(providerPool)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
        .responseTimeout(Duration.ofSeconds(10));

WebClient providerClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(httpClient))
        .build();
```

This is an illustrative configuration for one provider adapter. With 5 replicas each allowing 30 connections, the theoretical total is 150 connections. Compare this against provider quotas and consider a shared cross-replica bulkhead/rate limiter.

`maxConnections` caps connections in the pool; `pendingAcquireMaxCount` caps requests waiting to acquire a connection. Do not set the pending queue too high because waiting requests retain memory and increase latency. When the queue fills or waits too long, return a controlled internal error or let the operation retry per policy rather than holding requests indefinitely.

## Per-Provider Concurrency and Quotas

Provider quotas are typically enforced per API key, account, project, region, or endpoint. An in-memory semaphore per Pod only limits local concurrency. With 5 Pods each permitting 10 concurrent calls, the global total can reach 50.

Distinguish between:

| Limit | Scope | Under Multi-Replica Scaling |
|---|---|---|
| Local semaphore/bulkhead | Single process/Pod | Total concurrency scales with Pod count. |
| Shared/distributed semaphore | Multiple Pods sharing a provider scope | Enforces a global cap if permit issuance is atomic. |
| Local token bucket | Single process/Pod | Total rate can grow with Pod count. |
| Distributed rate limiter | Shared provider account/API key | Controls system-wide request rate. |
| Connection pool | One HTTP client inside one Pod | Total connections equal the sum of pools across all replicas. |

For account-wide quotas, use Redis, database atomic counters, or an admission service to share tokens/permits. Key limiters accurately to the quota scope: if the provider enforces limits per project or endpoint, limiter keys must distinguish those scopes.

Per-tenant limits keep one customer from consuming the entire provider capacity. You can combine:

- Global limits per provider account.
- Limits by API class (create, update, read, delete).
- Limits per tenant or org.
- Dedicated limits for reconciliation so cleanup never completely starves new operations.

Never configure worker concurrency higher than database and provider capacity. Having 40 workers writing operations concurrently into a nearly saturated database increases lock contention and pool wait times without necessarily increasing throughput.

## Queue Capacity, Backpressure, and Backlogs

When the broker returns `202 Accepted`, the operation/job must be durably persisted before acknowledging acceptance. Queues need capacity bounds and an overflow policy.

Key metrics:

- `queue_depth`: number of queued operations.
- `oldest_message_age`: age of the longest-waiting message.
- `in_flight`: number of jobs actively held by workers.
- `completion_rate`: completed operations per second.
- `retry_rate`: rate of retried jobs.
- `dead_letter_count`: jobs moved to dead-letter/reconciliation queues.

If the arrival rate exceeds the completion rate for a sustained period, backlogs grow. Approximate drain time:

\[
DrainTime \approx \frac{QueueDepth}{CompletionRate - ArrivalRate}
\]

This formula applies only when completion rate exceeds arrival rate and load is relatively steady. If `CompletionRate <= ArrivalRate`, the queue cannot drain on its own; apply admission throttling, safely add capacity, or resolve the bottleneck.

Do not hold entire operation payloads in an unbounded in-memory queue. Durable queues/outboxes need retention rules, retry policies, dead-letter policies, and idempotent replay mechanisms. Bound prefetch so workers do not pull more messages than they have active slots to process.

When the queue is full, the broker can reject new requests with an appropriate transient response before creating an operation, or enforce admission control. Never return `202 Accepted` if the operation/job was not durably persisted or has no viable path to be picked up by a worker.

## Autoscaling by Workload Type

Kubernetes HPA can scale Deployments on CPU/memory or custom/external metrics. For a broker, CPU alone does not reflect worker state: workers may be waiting on provider I/O while the queue grows and CPU stays low.

### API Deployment

Appropriate signals:

- CPU utilization.
- Request rate and p95/p99 latency.
- In-flight request count.
- HTTP 5xx/429 rates and connection pool wait time.

Example CPU-based HPA:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: broker-api
  namespace: service-broker
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: broker-api
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
```

The 65% threshold is only an example. Verify CPU requests, latencies, and downstream capacity. `maxReplicas` also acts as a guardrail: scaling API Pods too high increases total DB pool and outbound connection footprints.

### Worker Deployment

Workers should scale by queue depth, oldest message age, or queued operations per worker. For example, targeting at most 20 queued messages per worker:

\[
DesiredReplicas = \left\lceil \frac{QueueDepth}{TargetQueuePerWorker} \right\rceil
\]

Clamp the result between `minReplicas` and `maxReplicas`, then cap against provider quotas. Custom metrics adapters or KEDA can be used when supported by the queue backend.

Never scale workers unboundedly on queue depth. Once a provider hits quota, adding workers only generates more `429` responses and retries. Set `maxReplicas` such that:

\[
MaxReplicas \times ConcurrencyPerPod \leq ProviderConcurrencyBudget
\]

If provider quotas are global, distributed concurrency/rate limiters remain necessary because replica counts fluctuate during scaling.

## Kubernetes Deployment and Probes

An illustrative API Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: broker-api
  namespace: service-broker
spec:
  replicas: 2
  selector:
    matchLabels:
      app: broker-api
  template:
    metadata:
      labels:
        app: broker-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: broker
          image: registry.example.internal/broker:1.0.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "768Mi"
            limits:
              cpu: "2"
              memory: "1536Mi"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 20
            timeoutSeconds: 2
            failureThreshold: 3
```

Probe paths must match enabled Spring Boot Actuator health groups. Do not tie the liveness probe directly to provider APIs or a flaky database if doing so makes Kubernetes restart every Pod repeatedly. Liveness should detect a broken process; readiness determines whether the Pod can receive new traffic.

For an async broker, readiness may need to check essential database/queue access for accepting operations safely. However, a transient provider failure does not necessarily mean the API cannot accept requests: if the broker can durably persist operations and report errors/progress properly, ejecting every API Pod from the Service can cause a full broker outage. Identify which dependencies are genuinely mandatory for request acceptance.

## Graceful Shutdown and Rolling Deployments

When Kubernetes terminates a Pod, the broker must stop accepting new traffic and allow in-flight requests/jobs time to finish or hand off to another worker.

With Spring Boot:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 45s
```

Kubernetes `terminationGracePeriodSeconds` must exceed the expected graceful shutdown window plus any preStop hook duration. Adjust example values for actual drain times and deployment procedures.

For workers:

1. Stop pulling new messages upon receiving SIGTERM.
2. Finish the current job if enough time remains and the provider call can complete safely.
3. If unable to finish, do not ack the message; release the lease or let it expire so another worker reclaims it.
4. Ensure operation records/checkpoints are durably persisted before the process exits.
5. When a new worker reclaims the job, resume with the idempotency key and reconciliation without creating duplicate side effects.

A PodDisruptionBudget limits concurrent voluntary disruptions, such as node drains:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: broker-api-pdb
  namespace: service-broker
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: broker-api
```

A PDB does not replace readiness, replica counts, or graceful shutdown. Nor does it protect Pods from node failures or OOMs. For workers, PDBs must pair with leases and queue redelivery rather than relying solely on keeping Pods alive.

## Preventing Retry Storms and Provider Overload

When a provider slows down or returns `429`, many workers may retry simultaneously. If all workers use the same fixed delay, they call back in lockstep and trigger a retry storm.

Combine:

- Exponential backoff with jitter.
- Retry budgets per operation and per provider.
- Rate limiters scoped to quota boundaries.
- Bulkheads/concurrency caps.
- Circuit breakers when a provider fails continuously.
- Overall operation deadlines.
- Dead-letter/reconciliation queues for indeterminate outcomes.

For every operation, record attempt count, next retry timestamp, and provider request ID. Never retry validation or authorization errors indefinitely. For timeouts after an uncertain side effect, look up state via idempotency keys or resource markers before retrying.

## Load Testing and Determining Real Limits

Capacity planning must be validated with representative load. Test multiple workload patterns:

| Scenario | What to Observe |
|---|---|
| High catalog request volume | CPU, cache hits, response latency, and DB queries. |
| Async provision bursts | Queue depth, admission behavior, worker throughput, and provider quotas. |
| Concurrent bindings on one instance | DB locking, idempotency conflicts, and provider role/credential quotas. |
| Mixed update/deprovision | Fairness, concurrency guards, and operation duration. |
| Slow provider or `429` responses | Backoff, retry budgets, queue growth, and circuit breakers. |
| Worker restart mid-processing | Lease expiry, redelivery, duplicate side effects, and reconciliation. |
| HPA scale-out/scale-in | Total DB connections, provider calls, and Pod drain duration. |
| Rolling deployment | Error rates, interrupted operations, and recovery time. |

Measure at least:

- Request rate, p50/p95/p99 latencies, and HTTP status distribution.
- CPU usage/throttling, memory working set, heap, and GC pauses.
- DB pool active/idle/pending counts, query latency, and transaction duration.
- Outbound connection pool active/pending counts and provider response times.
- Active worker count, queue depth, oldest message age, and completion rate.
- Provider 429/5xx counts, retry counts, circuit state, and quota consumption.
- End-to-end operation duration from request acceptance to terminal state.
- Pod restarts, OOMKilled events, readiness failures, and termination durations.

Run steady-state, burst, and soak tests. A system that survives a short burst yet steadily accumulates queue backlog in a soak test lacks sustainable capacity. Identify admission thresholds before the provider/database overloads, not just the peak the system survives for a few seconds.

## Example Capacity Budget for a Deployment

Suppose a target production environment has:

| Parameter | Assumed Value |
|---|---:|
| API replicas | 2–8 |
| Worker replicas | 2–6 |
| Worker concurrency per Pod | 4 operations |
| Provider concurrency budget | 24 calls |
| Database connection budget for broker | 100 connections |
| DB pool per API Pod | 6 connections |
| DB pool per worker Pod | 8 connections |

At maximum scale, total database connections equal:

\[
8 \times 6 + 6 \times 8 = 96
\]

96 connections already approaches the 100-connection budget, so pools must stay small or additional headroom must be reserved for migrations/monitoring. Total worker concurrency is `6 × 4 = 24`, matching the assumed provider concurrency budget. If multiple providers have separate quotas, partition those 24 slots per dependency rather than sharing one pool-wide number.

Scaling workers to 8 Pods would raise theoretical concurrency to 32, exceeding the provider quota. Therefore `maxReplicas` must be capped or a distributed bulkhead must keep total provider calls at or below 24. This is why HPA limits, pool sizes, and provider quotas must be calculated together.

Numbers in this example only illustrate the calculation method. Production values must come from benchmarks, contracted quotas, DB max connections, and organizational SLAs.

## Deployment Checklist

1. Separate or isolate API, worker, and reconciliation workloads by load profile.
2. Set CPU/memory requests and limits from measurements, leaving native memory headroom.
3. Size JVM heap within container limits without allocating all memory to heap.
4. Size total DB pools using `maxReplicas`, not current replica count.
5. Cap outbound HTTP connections and pending acquires per provider.
6. Configure bulkheads/concurrency and distributed rate limits to match real provider quotas.
7. Bound queue depth, prefetch, retries, and dead-lettering; enforce backpressure under overload.
8. Scale workers on queue depth/age while capping against provider quotas.
9. Scale the API on latency/request rate while monitoring downstream connection budgets.
10. Keep readiness/liveness aligned with serving capability to avoid restart loops during transient provider errors.
11. Enable graceful shutdown, worker leases/fencing, and queue redelivery.
12. Configure PDBs aligned with replica counts and maintenance windows.
13. Collect metrics for CPU throttling, GC, pool waits, queue age, provider 429s, and operation durations.
14. Run load, burst, soak, and failure tests before finalizing capacity numbers.
15. Verify rolling deployments never drop operations or trigger duplicate side effects.

## Conclusion

A service broker's capacity is bounded by the entire chain from API, JVM, database, queue, and workers to providers. Adding replicas helps only when connection pools, concurrency, and rate quotas are recalculated across total Pods. With Spring Cloud Service Broker, separate the API and worker paths when needed, persist operations durably, bound queues, size DB pools by `maxReplicas`, guard provider calls with bulkheads/rate limiters, and scale workers by backlog within downstream limits. Finally, load testing and graceful shutdown confirm the broker continues handling operations accurately under rising load, Pod scaling, and deployments.
