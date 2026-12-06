# Designing Applications to Tolerate Replacement at Any Time

In Kubernetes, Pods can be replaced during new version rollouts, scale-in events, node drains, self-healing after failures, or rescheduling after incidents. Containers can also restart when a process exits or when a liveness probe determines it is unhealthy. This is normal behavior for an orchestration platform.

A resilient application must accept that the current process can stop at any moment. When an old Pod disappears, a new Pod must be able to start, receive traffic, resume work, and reconnect to dependent services without losing committed data or creating duplicate side effects.

This design typically starts by separating durable data from the Pod lifecycle, making operations safe to retry, handling termination signals properly, and receiving traffic only when the application is genuinely ready. In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, this forms the foundation for combining self-healing, rollouts, scheduling, and autoscaling into a system capable of continuous workload replacement.

## 1. Assume Any Pod Can Disappear

A Pod is an execution unit with a finite lifecycle. Kubernetes maintains a controller's desired state, such as a Deployment requesting three replicas, without promising to keep any specific Pod alive forever.

A Pod can be replaced in scenarios such as:

- Deployment rollouts when updating images or Pod template configurations.
- ReplicaSets creating new Pods to make up missing replicas.
- Nodes being drained for maintenance or upgrades.
- Nodes losing connectivity, suffering hardware failures, or being marked unavailable.
- The scheduler being unable to keep a Pod on an old node and the controller creating a replacement Pod.
- Autoscalers reducing replicas or shrinking node pools.
- Pods being evicted when a node faces CPU, memory, or ephemeral storage pressure.
- Containers restarting after crashes, OOMKilled events, or failed liveness probes.

Therefore, never treat Pod names, Pod IPs, temporary filesystems, or process memory as durable identities or persistent data stores.

### Pod Replacement Differs from Container Restart

These two events have different impacts:

| Event | What Is Recreated? | RAM Data | Writable Layer | emptyDir | PVC |
|---|---|---|---|---|---|
| Container restart within same Pod | Container/process | Lost | Lost; new container gets a fresh writable layer | Persists while Pod persists | Persists |
| Pod deleted and recreated | Pod and its containers | Lost | New | New | Can be reattached if storage permits |
| Pod moves nodes | New Pod on another node | Lost | New | New | Depends on driver, topology, and attach capability |
| Node fails | Pods on node need recovery | Lost | May be unreachable | Lost with Pod/node | Depends on backend; local PVs may become inaccessible |

Do not rely on a container's writable layer to store important data. For files that must survive Pod replacement, use an appropriate PVC or object storage; for business data, generally use a database or data service with clear durability guarantees.

## 2. Stateless Design at the Execution Layer

A stateless application does not mean the system has no data. It means any single replica can be replaced without needing to preserve private in-memory or local-filesystem state to keep serving requests.

A common design:

- API Pods handle requests and can be recreated at any time.
- A database holds authoritative business data.
- A distributed cache holds reconstructible copies or shared temporary data.
- Object storage holds uploaded files and exported outputs.
- A message broker holds asynchronous jobs and delivery state.
- A shared session store holds sessions if the application must preserve user sessions.

~~~mermaid
flowchart TD
    C["Client"] --> S["Service"]
    S --> A1["API Pod A"]
    S --> A2["API Pod B"]
    A1 --> DB["Database: source of truth"]
    A2 --> DB
    A1 --> CACHE["Distributed cache"]
    A2 --> CACHE
    A1 --> OBJ["Object storage"]
    A2 --> OBJ
    A1 --> Q["Message broker"]
    A2 --> Q
~~~

If Pod A is replaced, the Service can route requests to Pod B. Pod B reads data from shared storage and continues serving. Initializing a new replica requires no copying of heap memory or local sessions from the old Pod.

### Do Not Keep Authoritative Data Sources in Local RAM

Local RAM suits caches, buffers, and reconstructible data. It is not suitable as the sole store for:

- Confirmed orders.
- Account balances or payment states.
- Sessions required to survive restarts.
- Unique task offsets or checkpoints.
- Job results already reported to clients as complete.

If an application uses a local cache, define where cache misses read from, how long cached data may be stale, and what happens when all replicas restart simultaneously.

### Sessions Should Not Depend on a Specific Pod

If a session lives only in Pod A's RAM, the next request may be routed by the Service to Pod B and fail to find the session. Session affinity can increase the probability of requests returning to the same Pod, but does not protect sessions when Pod A is deleted.

Options:

- Store sessions in a database or distributed cache.
- Use signed self-contained tokens where data and security policies permit.
- Keep session state in a dedicated identity/session service.

Self-contained tokens must handle expiration, revocation, and sensitive data. Do not place secrets or sensitive data inside a payload merely because the payload is signed; signatures protect integrity, not confidentiality.

## 3. Classify State Before Choosing Storage

Not all data requires the same durability guarantees.

| State Type | Examples | Appropriate Storage | Behavior When Pod Is Replaced |
|---|---|---|---|
| Reconstructible cache | Popular products, query results | Local RAM or distributed cache | Local cache warms up again; shared cache persists at service level |
| Shared session | Login session, shopping cart | Session store/database | New Pod reads the session |
| Business data | Orders, payments, accounts | Durable database with backups | New Pod reads committed state |
| User files | Images, documents, uploads | Object storage or appropriate PVC | New Pod accesses the same object/file |
| Work in progress | Messages, jobs, offsets, checkpoints | Broker/queue or durable job store | New worker can redeliver or resume from checkpoint |
| Pod-scoped scratch data | Intermediate files, scratch space | emptyDir | Lost when Pod is deleted; work must be regenerable |

Identify the source of truth for each data category. If a database is the authoritative source, caches are merely copies. Do not let multiple replicas independently update separate copies without synchronization or conflict-resolution rules.

## 4. Make Requests Safe to Retry

When a Pod is replaced, a client may not know whether its prior request was processed. For instance, an API receives an order creation request, writes to the database successfully, and the Pod stops before sending the response. The client sees a timeout and retries. If the retry creates another order, a Pod lifecycle event has become a business bug.

To handle this, design operations to be **idempotent**.

### Idempotency

An idempotent operation can be executed multiple times with the same request identifier without duplicating business outcomes.

Example of an order-creation API accepting a client-generated `Idempotency-Key`:

~~~text
POST /orders
Idempotency-Key: 7f1a...

{
  "cartId": "cart-42",
  "customerId": "customer-18"
}
~~~

The backend can:

1. Record the key alongside the processing result in the database using a unique constraint.
2. If the key already exists, return the outcome from the previous execution.
3. If it does not exist, execute the order-creation transaction and save the result.
4. Return success only after the transaction has committed.

Idempotency keys should be retained long enough to cover the retry window and scoped appropriately to the user/operation. Never reuse a single key across different requests.

### Do Not Confuse Idempotency with "Exactly-Once Execution"

In distributed systems, clients, proxies, brokers, or workers may resend requests when acknowledgments are not received. Systems generally need to accept at-least-once delivery and ensure consumers handle duplicates safely.

Example:

- Consumer receives message `payment-request-123`.
- Worker records payment status in the database.
- Worker is replaced before acknowledging the message.
- Broker redelivers the message to another worker.
- The new worker checks the event ID/unique constraint, sees the task is already complete, and acks without creating a second payment.

If side effects occur outside the database, such as calling a payment API, use provider-supported idempotency keys or persist processing state in a controlled manner. Checking an in-memory flag is insufficient because memory is lost when a Pod is replaced.

## 5. Write Data and Confirm Completion in the Right Order

An application should never return success before required data has been persisted to storage with appropriate durability.

An order-processing flow might look like this:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API Pod
    participant D as Database
    participant Q as Message broker
    C->>A: Create order + idempotency key
    A->>D: Transaction: order + outbox event
    D-->>A: Commit succeeds
    A-->>C: Return order result
    Note over A,Q: Outbox worker publishes event after commit
    A->>Q: Publish event
    Q-->>A: Broker acknowledges
~~~

When an application must coordinate a database and a message broker, a transactional outbox writes business data and the outgoing event in the same database transaction. A worker can then publish the event afterward. Consumers must be idempotent because publishing or delivery may repeat.

For file uploads, upload to object storage first, verify checksum/metadata, and only then commit the reference record in the database. If a Pod is replaced mid-way, the system needs a process to clean up orphaned objects or resume by upload ID.

## 6. Workers and Jobs Must Tolerate Mid-Execution Termination

A worker can be replaced while processing a long-running job. Design checkpoints, leases, or recoverable work-dispatch mechanisms.

### Checkpoints

For heavy data-processing tasks, persist progress in durable storage:

- Processed record IDs or partitions.
- Committed message offsets.
- Position within a file or batch.
- Workflow step states.

Checkpoints must be updated consistently with committed results. If a checkpoint is written before results, a new worker may skip unprocessed data. If results are written before the checkpoint, a new worker may reprocess part of the work; in that case, idempotency is required.

### Leases and Distributed Locks

Do not use in-memory mutexes to protect shared resources across multiple replicas. Each Pod has its own memory, so two Pods can both believe they hold the lock.

Use leases/locks in a shared system such as a database, coordination service, or the Kubernetes Lease API. Account for:

- Leases having an expiration and requiring renewal.
- A disconnected worker not knowing its lease has expired.
- An old worker continuing execution after a new worker has acquired the lease.
- Fencing tokens or monotonically increasing versions so target systems reject operations from stale workers.

A lease does not automatically prevent every race condition. Services receiving operations must validate ownership/version whenever high correctness is required.

### Jobs and CronJobs

Kubernetes Jobs/CronJobs can create new Pods when old Pods fail per configuration. That does not mean each task runs exactly once. For critical side effects, workers still need idempotency, checkpoints, timeouts, and duplicate-message handling rules.

## 7. Signal Handling and Graceful Shutdown

When Kubernetes terminates a Pod, the kubelet begins termination. Typically, the Pod's endpoint is marked terminating and is no longer considered ready for new traffic; the kubelet executes `preStop` if defined, then sends a stop signal (defaulting to SIGTERM) to the main process. If the process does not exit before `terminationGracePeriodSeconds` elapses, the runtime may send SIGKILL.

`preStop` execution time counts inside this grace period. Therefore, do not put a long wait in the hook before starting shutdown without accounting for the total duration.

### What Should an Application Do Upon Receiving SIGTERM?

1. Mark the process as shutting down and stop accepting new requests.
2. Switch readiness to false or trigger drain mode.
3. Close listeners or stop consuming new messages.
4. Wait for in-flight requests to finish within the allowed time budget.
5. Commit data, save checkpoints, and ack completed work.
6. Close connection pools, producers/consumers, and clients to dependent services.
7. Exit before the grace period expires.

If work cannot finish within the time limit, persist state so a new worker can safely resume. Never hold a Pod open indefinitely waiting on a hung request.

### PID 1 and Signal Handling

Inside a container, the main process usually runs as PID 1. If the entrypoint uses a shell wrapper that does not forward signals properly, the application might never receive SIGTERM. Use exec form for ENTRYPOINT/CMD or an appropriate init process so signals are forwarded and child processes are reaped.

Dockerfile example:

~~~dockerfile
FROM example/runtime:1.0
WORKDIR /app
COPY server /app/server
ENTRYPOINT ["/app/server"]
~~~

The `/app/server` application must catch SIGTERM and perform graceful shutdown. Using exec form alone does not create drain logic; the application still has to handle the signal.

### Calculating Shutdown Duration

Suppose:

- 5 seconds for load balancers and endpoints to update.
- 20 seconds for in-flight requests to finish.
- 5 seconds to close connections and flush data.

Expected total is 30 seconds. Add a safety buffer and configure `terminationGracePeriodSeconds` accordingly. Requests must have deadlines shorter than the remaining shutdown window; requests without timeouts can cause the Pod to hit SIGKILL.

## 8. Readiness, Liveness, and Startup Probes for Replacement

Probes tell Kubernetes what state the application is in. Misusing probes can cause Pods to receive traffic too early or restart continuously.

| Probe | Question | On Failure |
|---|---|---|
| Startup | Has the application finished starting? | Kubelet continues checking; if failure threshold is exceeded, container is restarted |
| Readiness | Can the Pod receive new traffic? | Pod is removed from Service's ready endpoints |
| Liveness | Is the process still in a state fit to keep running? | Kubelet restarts container after failure threshold |

Readiness should reflect ability to serve requests. It can check drain state, request-handling ability, and genuinely essential dependencies. Avoid making readiness overly sensitive to a flaky auxiliary dependency if the application can still serve partial traffic.

Liveness should check process health conditions that a restart can fix, such as an internal deadlock. Do not restart the application merely because a database is temporarily unreachable; mass restarts can worsen the situation.

Startup probes protect slow-starting applications from being prematurely killed by liveness probes. When a startup probe is declared, liveness and readiness probes do not start until the startup probe succeeds.

### Deployment Example

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: example/orders-api:2.4
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          lifecycle:
            preStop:
              httpGet:
                path: /drain
                port: http
                scheme: HTTP
~~~

The `/startup`, `/ready`, `/live`, and `/drain` endpoints are application-provided endpoints in this example. `/drain` should transition the application into a state refusing new requests; afterward the application handles SIGTERM and shuts down the process. Actual timings should be tested against ingress/load balancers and request durations.

`maxUnavailable: 0` and `maxSurge: 1` help the Deployment keep the full ready replica count during rollouts if the cluster has capacity and new Pods pass readiness. This configuration does not replace graceful shutdown or dependency error handling.

## 9. Readiness and Stopping Incoming Traffic

When a Pod begins termination, Kubernetes updates EndpointSlice to reflect the terminating endpoint state. However, load balancers, proxies, DNS caches, or clients may take time to observe the change. Requests can still arrive at the Pod during the transition window.

Therefore, the application should protect itself:

- Upon receiving a drain signal, the readiness endpoint returns unready.
- Listeners stop accepting new connections or proxies stop routing requests to the process.
- In-flight requests are allowed to finish within a time limit.
- Late-arriving requests are rejected cleanly or safely retried.
- Keep-alive/HTTP2 connections are drained per server and proxy behavior.

Do not assume a failing `readinessProbe` immediately severs all existing connections. Readiness primarily governs whether an endpoint is selected for new traffic; it does not automatically terminate running requests or close established connections.

`preStop` can help initiate draining before SIGTERM arrives. However, adding only a fixed `sleep` is not a complete solution: propagation delays vary by environment, and the application still needs to know when to stop accepting requests.

## 10. Retries, Timeouts, and Backoff for Transient Fault Tolerance

A new Pod may start while a database, DNS, broker, or external API is still recovering. The application must handle transient errors without creating a retry storm.

### Set Timeouts at Every Hop

- Connection timeout to dependent services.
- Read/write or per-request timeout.
- End-to-end deadline propagated across services.
- Timeout for closing connections and shutting down.

If every layer sets long timeouts and retries independently, a request can drag on for too long and generate many extra requests. Use an overall deadline and allocate time budgets across hops.

### Exponential Backoff and Jitter

When errors are likely transient, retry with increasing wait intervals and add jitter so multiple clients do not retry simultaneously:

~~~text
delay = random(0, min(max_delay, base_delay * 2^attempt))
~~~

Cap retry count and total retry duration. Do not retry validation, authorization, or non-recoverable business errors. For write operations, require idempotency keys or deduplication before retrying.

### Circuit Breakers and Bulkheads

- Circuit breakers temporarily halt calls to a consistently failing dependency, allowing the system to recover.
- Bulkheads cap requests/concurrent calls per dependency so one slow dependency cannot exhaust all threads or connections of the application.
- Bounded queues cap pending work to prevent unbounded memory growth.
- Backpressure slows down work intake when downstream systems cannot keep up.

These mechanisms keep new Pods from generating a massive load wave against recovering services.

## 11. Connections to Dependencies Must Be Re-establishable

Never hold connections as though Pods or IP addresses will exist forever:

- Database connections can close when Pods or nodes are replaced.
- Service endpoints can change as replicas are recreated.
- Overly long DNS caching can hold stale addresses.
- Connection pools can retain dead sockets.
- TLS sessions or tokens can expire.

Applications should:

- Use Service DNS or stable endpoints instead of hardcoded Pod IPs.
- Implement connection timeouts, health checks, and reconnects.
- Evict bad connections from pools.
- Use bounded pools and control total connections across all replicas.
- Refresh credentials/tokens via supported mechanisms.
- Never assume a TCP connection survives a node drain or Pod replacement.

If each replica opens 100 connections to a database and HPA scales from 3 to 20 replicas, total connections can surge rapidly. Size connection pools by total Pod count, not per single instance.

## 12. Rolling Updates and Continuous Replaceability

Deployment rolling updates create new Pods in batches and stop old Pods according to the update strategy. To avoid disruption:

- Keep enough ready replicas before removing old Pods.
- Make readiness probes accurately reflect traffic-serving readiness.
- Handle SIGTERM and drain requests in the application.
- Keep APIs compatible between old and new versions during the rollout window.
- Apply database schema changes in a backward-compatible way during transitions.
- Have cluster capacity for `maxSurge`.

### Expand-and-Contract for Database Schemas

If a new version requires new columns or data formats, do not immediately drop old fields in the same rollout. A safer workflow:

1. **Expand:** add new columns/tables while keeping the old structure.
2. Deploy application code compatible with reading/writing both old and new structures.
3. Backfill data and verify.
4. Shift traffic and confirm the new version is stable.
5. **Contract:** in a later release, drop the old structure once no clients use it.

During a rollout, old and new Pod versions can run simultaneously. Backward compatibility lets a new Pod replace an old Pod without forcing all replicas to switch versions at the exact same instant.

### PodDisruptionBudget and Replica Spread

A PodDisruptionBudget (PDB) limits the number of ready Pods that can be disrupted by certain voluntary disruption operations such as evictions via the Eviction API. Example:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
~~~

With three replicas, the PDB above requires keeping at least two Pods available during PDB-controlled voluntary disruptions. A PDB does not prevent sudden failures, add node capacity, or guarantee the service stays up if multiple nodes or zones fail together.

Combine topology spread constraints or pod anti-affinity to avoid placing all replicas on the same node/zone when availability requires dispersion. Balance spread constraints against the scheduler's ability to find eligible nodes.

## 13. Autoscaling and Pod Replacement

HPA can scale replicas up or down based on CPU, memory, or custom metrics. During scale-in, some Pods are terminated. Applications must treat scale-in as a normal event:

- Stop accepting new work.
- Complete or checkpoint in-progress work.
- Commit/ack in the right order.
- Close connections and exit within the grace period.

If a worker processes a message for 10 minutes while the grace period is only 30 seconds, the worker must save checkpoints or safely return the message to the queue. Do not simply extend grace periods to huge values if the system lacks recovery mechanisms.

For CPU-utilization-based HPA, requests affect the utilization denominator. Overly low or high requests can make scaling misjudge actual capacity. Track latency, queue depth, throughput, and replica startup time alongside CPU.

Scale-in can also create load spikes on databases if many Pods close pools together or clients reconnect simultaneously. Backoff, connection pooling, and concurrency limits help dampen this effect.

## 14. Applications Need Graceful Degradation When Dependencies Fail

An application should not collapse completely just because an auxiliary dependency fails if it can still deliver partial functionality.

Examples:

- If a recommendation service fails, a storefront still displays the basic product list.
- If a cache fails, the API can fall back to the database with concurrency limits and timeouts.
- If an email provider fails, the system records notification events into a queue for retry.
- If an analytics service is unavailable, the core business request still completes and emits the event asynchronously later.

Graceful degradation must have limits. Never fall back to stale data indefinitely or silently ignore critical transaction errors. Each feature needs defined consistency levels, acceptable data staleness, and behavior when a dependency does not recover.

## 15. Testing Replaceability

You cannot rely on a Pod running steadily for a few days to conclude the application tolerates replacement. Proactively test different phases of requests and jobs.

Scenarios:

1. Delete an API Pod during read requests.
2. Delete a Pod right after a database commit but before the response is sent.
3. Send the same idempotency key multiple times.
4. Restart a worker while processing a message before acking it.
5. Drain a node while keep-alive connections are active.
6. Scale HPA down from many replicas to few while the queue is under load.
7. Slow down or temporarily disconnect the database.
8. Roll out a new version while long-running requests are active.
9. Change DNS or an endpoint to test reconnection.
10. Verify the application exits before the termination grace period expires.

### Metrics to Observe

| Metric | What to Confirm |
|---|---|
| Error rate | Replacement does not cause sustained error spikes |
| p95/p99 latency | Drain/reconnect does not push latency past SLO |
| In-flight requests on shutdown | Requests complete or are safely retried |
| Duplicate operations | Idempotency prevents duplicate transactions |
| Queue depth/age | Work is not lost and backlog drains again |
| Restart count/OOM | No crash loops from probes or resource limits |
| Readiness transitions | Pods receive traffic only when truly ready |
| Shutdown duration | Processes exit within the grace period |
| Database connections | Reconnects and scaling stay within service limits |

## 16. Diagnosing Failures During Pod Replacement

### Requests Failing During Rollouts

~~~bash
kubectl rollout status deployment/orders-api -n shop
kubectl describe deployment orders-api -n shop
kubectl get pods -n shop -l app=orders-api -o wide
kubectl get endpointslices -n shop -l kubernetes.io/service-name=orders-api
~~~

Check whether new Pods are Ready, whether the readiness endpoint is accurate, whether maxSurge/maxUnavailable fit, and whether nodes have remaining capacity. Check old Pod logs to confirm SIGTERM was handled and draining completed.

### Pod Killed Before Completing Work

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --previous
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp
~~~

Check termination reason, exit code, OOMKilled, grace period, preStop duration, and shutdown logs. For workers, check whether messages are acked before commit, checkpoints are written in the right order, and consumers handle duplicates safely.

### Pod Ready Yet Requests Still Fail

Verify whether readiness accurately checks dependencies and drain state. An endpoint returning HTTP 200 without checking listeners, connection pools, or serving state can mark a Pod Ready too early. Also verify whether load balancers and proxies still hold connections to terminating endpoints.

### New Pod Cannot Connect to Database

Check Service DNS, database endpoints, NetworkPolicy, TLS, credentials, connection pools, and connection limits. Confirm the application retries with backoff instead of hammering connections nonstop.

### Pod Restarting Repeatedly

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl logs <pod-name> -n <namespace> --previous
~~~

Read Events to distinguish liveness failures, startup timeouts, OOMKilled, and process crashes. Do not mechanically increase failureThreshold when the root cause is a deadlock, dependency timeout, or memory leak.

## 17. Common Misconceptions

**"Deployment keeps Pods alive so the application does not need to handle restarts."** Deployment creates replacement Pods to maintain replicas; it does not preserve RAM, active requests, or temporary files from old Pods.

**"Failed readiness terminates all running requests."** Readiness mainly controls whether an endpoint is selected for new traffic. Applications still need to drain connections and in-flight requests.

**"Liveness checks every dependency."** If a database fails briefly and liveness also fails, many Pods can restart together and increase load right as the database recovers.

**"Increasing terminationGracePeriodSeconds is enough."** Longer grace periods do not replace SIGTERM handlers, checkpoints, idempotency, and timeouts. Processes can still be killed when the grace period ends.

**"A new Pod can resume from the old Pod's RAM."** RAM does not transfer to replacement Pods. State that must persist belongs in shared or durable storage.

**"A message is processed only once because the broker delivers it once."** Workers can stop after processing but before acking. Consumers need idempotency or deduplication.

**"PDB prevents any Pod loss."** PDBs primarily regulate voluntary disruptions via the Eviction API. They do not protect against node failures, crashes, or simultaneous outages.

**"Restarting a Pod fixes the error."** Restarting can recover a stuck process, but will not fix bad data, broken dependencies, recurring deadlocks, or misconfigurations.

## 18. Self-Check

1. Why can a Pod be replaced even when the application has no bugs?
2. An API writes an order to the database successfully, but the Pod stops before sending the response. What problem can a client retry cause, and how does an idempotency key solve it?
3. Why are sessions stored in one replica's RAM unsuitable when a Deployment has multiple replicas?
4. When receiving SIGTERM, what steps should an application perform before exiting?
5. How do readiness, liveness, and startup probes differ? Why should a database outage not trigger liveness failures in all cases?
6. A worker stops after writing results but before acking the message. How must the consumer be designed to avoid duplicate outcomes?
7. Why is a readiness probe insufficient to guarantee no more requests arrive at a terminating Pod?
8. A Deployment has three replicas and a PDB with minAvailable of two. Which scenarios does the PDB protect, and which does it not?
9. Propose an active test that replaces a Pod during a long-running request, and list the metrics to monitor.

An application tolerates replacement at any time when important data lives outside the Pod lifecycle, operations can be safely retried, processes shut down gracefully, and Pods receive traffic only when ready. Combining these principles with probes, rollouts, autoscaling, PDBs, and fault testing allows a cluster to replace workloads routinely while preserving correctness and service quality.
