# Designing Applications to Tolerate Retries, Dropped Connections, and Pod Replacement

In Kubernetes, **Pods are ephemeral replaceable entities**: a Pod can lose connectivity due to rollouts, node drains, autoscaling, Node failures, or container restarts. A Service maintains a logical access address, yet it does not preserve running processes, Pod IPs, or open TCP connections. At the same time, a client can submit a request that succeeds on the server without receiving the response; when the client retries automatically, the operation could execute **twice**.

Therefore, application availability is more than configuring enough replicas. Application design must solve three problems together:

1. **Retries:** distinguish transient from permanent errors, bound attempt counts, and ensure repeated operations produce no unintended side effects.
2. **Dropped connections:** timeouts, connection resets, lost gRPC/WebSocket streams, and in-flight requests must have explicit recovery mechanisms.
3. **Pod replacement:** applications must serve cleanly after startup, terminate gracefully when replaced, and keep critical state independent of Pod lifecycles.

This lesson sits in the **Availability and Disruptions** chapter of the Kubernetes module, tied to Deployments, Services, networking, scheduling, autoscaling, and **desired-state** operations. Configurations and code snippets are illustrative patterns; image names, endpoints, and namespaces must be replaced with real resources and tested in controlled environments before production use.

## 1. Failure Model: Services Are Stable, Pods and Connections Are Not

### 1.1. Path of a Request

A typical architecture flows from client → load balancer / Ingress → Service → Pod endpoint → application → database or queue.

```mermaid
flowchart LR
    U["Client / Mobile / Worker"] --> G["Gateway or Ingress"]
    G --> S["Service: DNS name and logical address"]
    S --> P1["Pod API A"]
    S --> P2["Pod API B"]
    S --> P3["Pod API C"]
    P1 --> DB[("External DB / Queue / Storage")]
    P2 --> DB
    P3 --> DB
    X["Rollout / Drain / Node failure"] -.-> P1
    X -.-> P2
```

A Deployment declares replica counts and a Pod template; controllers create, delete, and replace Pods toward desired state. Services discover eligible endpoints so **new requests** can reach serving Pods. However:

- An established TCP connection binds to a specific path. When the target Pod terminates, that socket can suffer reset or timeout. Service DNS does not migrate an existing socket to a new Pod.
- Updates across EndpointSlices, kube-proxy, dataplanes, Ingress, service meshes, and load balancers happen asynchronously; during transition windows, some components still hold stale endpoints.
- A request can finish processing, commit to the database, and then lose its response before reaching the client. The client sees only a timeout without knowing whether the side effect occurred.
- A new Pod can be `Running` yet not `Ready`, still loading configuration/caches, waiting on dependencies, or unable to serve.
- Data held in RAM, container writable layers, or `emptyDir` is not guaranteed to survive Pod replacement. Business data requires appropriate durable storage.

**Endpoint availability and operational correctness are separate problems.** Three Ready Pods reduce downtime, yet cannot stop a client from charging twice on a retry.

### 1.2. Points Where Connections Can Drop

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Service / Gateway
    participant A as Pod A
    participant D as Database
    participant B as Pod B
    C->>S: POST /orders (request-id=R7)
    S->>A: Forward request to A
    A->>D: Commit order
    D-->>A: Commit succeeded
    Note over A: Pod stops or network breaks
    C--xA: Response never arrives
    C->>S: Retry same operation R7
    S->>B: Forward request to B
    B->>D: Look up idempotency key R7
    D-->>B: Already processed, return stored result
    B-->>C: Return consistent result
```

The second call may land on a **different Pod**. Thus, Pod A's local memory cannot recognize that the request already ran; idempotency records must live in shared durable storage.

### 1.3. Define Recovery Goals Before Choosing Techniques

For each operation, answer:

| Question | Example Decision |
| --- | --- |
| Does the request have side effects? | `GET /orders/42` is read-only; `POST /payments` creates a transaction |
| Can clients send duplicates? | Yes, from timeouts, SDKs, proxies, user double-clicks, or message redelivery |
| What is the consequence of duplication? | Returning identical data, duplicate emails, double charges, double inventory deduction |
| Can outcome be determined after timeout? | Query operation status by idempotency key or transaction ID |
| What latency is acceptable? | 300 ms for GETs, a few seconds for background tasks, longer for batches |
| What state must survive Pod death? | Orders, queue offsets, critical sessions, checkpoints |
| Can the system tolerate losing one replica? | Replicas spread across Nodes/zones, suitable PDBs, and rollouts |

## 2. Retries: Conditional, Bounded, and Budgeted

### 2.1. When Should You Retry?

**Retries fit transient errors** and operations safe to re-execute. Never judge safety purely from HTTP status codes or exceptions: understand the business contract.

| Signal | Typical Appropriate Handling | Verification Points |
| --- | --- | --- |
| TCP connection reset, unexpected `EOF`, brief DNS/network blip | Open a fresh connection and perform bounded retry | Operation may already have completed before response loss |
| Timeout waiting for response | Retry **only if idempotent**; otherwise query operation status | A timeout does not prove the server never executed |
| HTTP `408`, `429` | Budgeted retry respecting `Retry-After` if present | Backend load, quotas, rates, and total deadline |
| HTTP `502`, `503`, `504` | Often retryable transient proxy/gateway errors | Proxy error does not confirm whether backend already processed |
| HTTP `500` | Depends on API and idempotency; retry if contract permits | Server may have committed partial state before returning 500 |
| HTTP `400`, `401`, `403`, `404`, `422` | Usually **do not** retry identical requests | Fix input, auth, or target; transient 404 only if explicitly defined by API |
| gRPC `UNAVAILABLE`, `RESOURCE_EXHAUSTED` | Retry within contract and retry budget | Execution may have reached server; watch retry policy and backpressure |
| gRPC `DEADLINE_EXCEEDED` | Safe to retry only when idempotent or deduplicated | Server may continue or finish after client deadline expires |

SDKs, API gateways, service meshes, and client libraries may all retry automatically. **Avoid stacked retries across every layer**: if a gateway retries 3 times and an SDK retries 3 times, one action can trigger 9 backend calls. Assign retry ownership to one layer with total caps and observability.

### 2.2. Four Mandatory Bounds

1. **Per-attempt timeout:** no individual attempt may wait forever, especially on network and database calls.
2. **Total deadline:** the overall operation has a time budget; do not start another retry if insufficient time remains to finish reasonably.
3. **Max attempts or retry budget:** stops infinite loops and caps load amplification.
4. **Exponential backoff with jitter:** spreads attempts out, preventing synchronized client spikes as new Pods start up.

Illustrative policy example:

- Total deadline: **5 seconds**.
- Maximum: **3 total calls** (initial attempt + up to two retries).
- Base backoff: **100 ms**, exponential growth capped at **1 second**.
- Full jitter: random value between `0` and current backoff ceiling.
- On `429`/`503` with a valid `Retry-After`, honor the server hint within the remaining deadline.

This is only an example; no single set of numbers fits every API. A read lookup may need much shorter bounds; a write with external transactions must define how to fetch outcome before deciding to retry.

**Illustrative client pseudocode** (independent of specific HTTP libraries):

```python
deadline = monotonic_now() + 5.0
max_attempts = 3
base_delay = 0.1
max_delay = 1.0

for attempt in range(1, max_attempts + 1):
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        raise DeadlineExceeded()

    retry_after = 0
    try:
        response = call_api(
            idempotency_key=operation_id,
            timeout=min(2.0, remaining)
        )
        if response.is_success:
            return response
        if not retryable(response.status_code):
            raise PermanentFailure(response)
        if not operation_is_safe_to_retry:
            return query_operation_status(operation_id)
        retry_after = response.retry_after_seconds_if_valid() or 0
    except NetworkError:
        # Only proceed if the operation is idempotent.
        if not operation_is_safe_to_retry:
            return query_operation_status(operation_id)

    if attempt == max_attempts:
        break

    delay = min(max_delay, base_delay * (2 ** (attempt - 1)))
    delay = random_uniform(0, delay)  # full jitter
    delay = max(delay, retry_after)
    if deadline - monotonic_now() <= delay:
        break
    sleep(delay)

raise RetryBudgetExhausted()
```

This pseudocode explains the algorithm: handling responses/exceptions, `Retry-After`, cancellation, and status queries must match your actual library and contract. `query_operation_status` also needs its own deadline, handling of unknown states, and protection against unbounded retries.

### 2.3. Retries Can Trigger a "Retry Storm"

Suppose 1,000 clients receive `503` while a replica is replaced. If all retry immediately every 100 ms, amplified requests flood the remaining two replicas and overload them too, turning a minor blip into a major outage.

Complementary safeguards:

- Add **jitter**, attempt caps, concurrency limits, and bounded request queues.
- Apply explicit **rate limiting** and **load shedding**; return `429`/`503` with `Retry-After` where appropriate.
- Use **circuit breakers** for chronically failing dependencies to stop holding resources on doomed calls.
- Isolate resource pools via **bulkheads** so one slow dependency cannot exhaust all workers/threads.
- Track retry rates, traffic amplification, p95/p99 latency, error rates, saturation, and deadline-exceeded metrics.

Never use retries to mask missing capacity. While HPA scales out new Pods, combine queueing/backpressure with existing load-bearing capacity.

## 3. Idempotency: Preventing Duplicate Side Effects

### 3.1. Retrying a Request Does Not Mean Business Logic Executed Once

For read-only calls, re-execution is usually acceptable. For state-mutating calls, a request could be:

- Rejected before processing.
- Processed completely, with the response lost.
- Partially written before failing.
- Still executing while a retry reaches another Pod.
- Enqueued and executed asynchronously later.

A network error cannot reveal which case occurred. Write APIs must therefore support deduplication or verifiable status lookup.

**HTTP semantics are a starting point, not a substitute for business rules:** `GET` is designed to be safe; `PUT` and `DELETE` carry method-level idempotency semantics that applications must still implement accurately; `POST` is typically not inherently idempotent. A transactional `POST` can be made safe to retry via an **idempotency key** and server-side enforcement.

### 3.2. Designing Idempotency Keys

The client generates one unique key per **logical operation** and sends **that exact same key** on every retry. The client **must not** generate a fresh key per attempt. Example:

```http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: 01JFAKEORDER7E5A2

{"customerId":"c-123","sku":"sku-42","quantity":1}
```

On the server, define:

1. **Key scope:** scoped by tenant/user/account + operation type + key to prevent cross-tenant collisions.
2. **Payload fingerprint:** if an existing key arrives with a different request body, return an explicit error rather than silently returning an earlier operation's result.
3. **Durable persistence and concurrency control:** unique constraints or transactional locking guarantee two Pods cannot create two orders simultaneously.
4. **In-progress state:** duplicate requests arriving before the first finishes receive a controlled response (wait, or return `409`/`202` with a status URL per contract) rather than executing logic a second time.
5. **Stored response:** once succeeded, retries return the same result or reference the same created entity.
6. **Retention/TTL:** API documentation must state key lifetime; retrying past TTL risks creating a duplicate operation.

Minimal table schema example:

```sql
CREATE TABLE api_operations (
    tenant_id      TEXT NOT NULL,
    operation_key  TEXT NOT NULL,
    request_hash   TEXT NOT NULL,
    state          TEXT NOT NULL,    -- PROCESSING, SUCCEEDED, FAILED
    resource_id    TEXT,
    response_json  TEXT,
    created_at     TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation_key)
);
```

Typical business flow:

```mermaid
flowchart TD
    A["Receive POST and Idempotency-Key"] --> B{"Operation record exists for tenant + key?"}
    B -->|Yes| C{"Payload hash matches?"}
    C -->|No| X["Return error: key reused with different payload"]
    C -->|Yes, SUCCEEDED| D["Return stored response"]
    C -->|Yes, PROCESSING| E["Return in-progress status / bounded wait"]
    B -->|No| F["Insert operation via unique constraint in transaction"]
    F --> G["Execute business update in same transaction if possible"]
    G --> H["Store result and commit"]
    H --> I["Return response"]
```

**The most critical requirement is atomicity.** If the server writes the operation to one datastore, creates an order in another datastore, and crashes before saving the result, a window still exists for duplicate side effects. When business data and idempotency records share one database, write both in the **same transaction** whenever design allows. When side effects span external systems (payment gateways, email, message brokers), rely on downstream idempotency, **transactional outbox**, operation status tracking, or reconciliation as appropriate. Never claim "exactly once" solely because an idempotency header exists.

### 3.3. Example: Payments and Lost Responses

Suppose the server issues a charge to a payment provider, and the Pod is replaced before the client receives the response.

**Risky approach:** client times out and sends a new POST with a new transaction ID; the provider may process two charges.

**Sound approach:**

- Client reuses the same operation ID / idempotency key for that single checkout attempt.
- Server uses unique constraints and durably persists processing state.
- If the payment provider supports idempotency keys, forward a consistent key and respect their retention window.
- If status remains uncertain, query payment status / reconcile before initiating any new transaction.
- Return "succeeded" only with solid business evidence; return `PENDING`/`UNKNOWN` while uncertain.

In distributed systems, a lost message does not mean a lost side effect. "Unknown" state must be explicitly modeled rather than papered over with blind retries.

### 3.4. Workers and Queues: Redelivery Is Normal

Queues and message brokers routinely redeliver messages when a consumer crashes before acking, drops connectivity, or exceeds visibility timeout/lease. A message may arrive at a **new Pod** even after an old Pod completed part of the work.

Design requirements:

- Every message carries a durable **message ID / operation ID**.
- Handlers are idempotent via unique constraints, processing state, or stored outcomes.
- **Ack only after durable commit** and completion checks; premature acks drop work on Pod death.
- Tune lease/visibility timeouts to execution duration; extend leases when long work is valid.
- Implement retry budgets, dead-letter queues, and poison-message handling.
- Cap concurrent in-flight messages so shutdown has time to drain; on termination, stop polling and finish or safely release leases.

**At-least-once delivery** is the realistic norm; idempotent handlers ensure redelivery does not duplicate side effects. Across multiple data stores, verify exact transaction boundaries and consistency guarantees.

## 4. Dropped Connections: Clients Must Reconnect, Servers Must Drain

### 4.1. HTTP Keep-Alive and Connection Pools

Applications reuse TCP/HTTP connections to cut latency. Once an old Pod terminates, pooled connections become stale:

- The next write returns `broken pipe`, `connection reset by peer`, or EOF.
- A long request breaks mid-stream.
- Load balancers may close idle connections after idle timeouts.
- Service DNS still resolves normally, yet the old socket is unusable.

Clients should **discard failed sockets**, open fresh connections, enforce connect/read/write timeouts, and retry strictly per idempotency rules. Never assume a Service keeps existing sockets alive.

Servers must close connections cleanly: stop accepting new connections, let in-flight requests finish within limits, close idle sockets, and exit once remaining work completes or the shutdown budget expires.

### 4.2. Streaming, gRPC, and WebSockets

For streaming or WebSockets, connections are **long-lived sessions** easily severed by Pod replacement. Enabling simple HTTP retries will not resume a stream cleanly from where it left off.

Recovery protocols typically need:

1. **Heartbeats/keepalives** to detect dead peers rather than waiting indefinitely.
2. **Reconnect with backoff and jitter**, capped concurrent reconnects, and deadlines.
3. **Resume tokens, offsets, or sequence numbers** tracking the last received/committed message to avoid gaps or duplicates.
4. **Snapshot + delta replay** where logs retain history, or full resync when offsets expire.
5. **Idempotency and deduplication** at write/commit boundaries if connections drop right after event delivery.
6. **Externalized session state** outside the Pod (database, Redis, event log, or suitable store) when sessions must resume on another Pod.

For example, a client receives sequences `101, 102, 103`, then disconnects before receiving `104`. Reconnecting to a new Pod, it sends `last_committed=103`, and the server replays from `104`. If the client actually received `104` before saving state, the server resends `104`, and the client deduplicates by sequence/message ID.

With gRPC, distinguish transport-level `UNAVAILABLE` from application-level errors. For bidirectional streams, the application itself must rebuild stream progress, since standard reconnects do not restore mid-stream state. Health checks and graceful GOAWAY/draining in proxies reduce errors but cannot eliminate network drops.

### 4.3. Deadlines and Work Cancellation

If a client abandons a request after 2 seconds while the server keeps working for 30 seconds, retries can run two operations in parallel. Servers should observe context cancellation/deadlines where supported, while still relying on idempotency for late cancellations or already-committed writes.

Principles:

- Propagate deadlines across layers when possible (gateway → API → DB/service).
- Count connect, read, and retry time inside the **overall budget**.
- Avoid starting new side effects once the deadline has passed if business rules require cancellation.
- For long-running tasks, switch to **asynchronous operations**: return `202 Accepted` with an operation ID for polling, status queries, or callbacks/events.

## 5. When a Pod Is Replaced: Startup Readiness and Graceful Shutdown

### 5.1. Kubernetes Orchestrates, but the Application Controls How It Stops

A standard Pod termination flow:

```mermaid
sequenceDiagram
    participant C as Controller / API Server
    participant E as EndpointSlice / Dataplane
    participant K as Kubelet
    participant A as Application
    C->>C: Set deletionTimestamp
    C-->>E: Endpoint marked terminating
    C-->>K: Pod must terminate
    E->>E: Normally ready=false for terminating endpoint
    K->>A: Invoke preStop if configured
    K->>A: Send stop signal (typically SIGTERM)
    A->>A: Stop new requests, drain, and flush
    A-->>K: Process exits within grace period
    K->>K: Clean up containers/volumes
    Note over K,A: After grace expires, kubelet may force kill
```

This model illustrates component roles; EndpointSlice updates, client traffic, and kubelet commands execute **asynchronously**. When a Pod is deleted, its endpoint may be marked `terminating=true` and normally `ready=false` for draining; `serving` can indicate whether it still handles existing connections. Proxies observe changes with lag, and some Service modes behave differently. Therefore, applications must still handle late-arriving requests during transitions.

**`terminationGracePeriodSeconds` is the shared budget for graceful shutdown**, covering both `preStop` and signal handling. If a request takes up to 40 seconds while grace is only 10 seconds, kubelet can force-kill the process mid-request.

A sound shutdown handler typically:

1. Marks the application as draining and fails readiness as designed.
2. Stops accepting new requests or jobs while finishing already accepted ones within limits.
3. Closes listeners/connections per framework protocol (HTTP, gRPC, broker consumer).
4. Flushes/commits durable state, acks, or checkpoints upon completion.
5. Exits within the grace period and emits shutdown logs/metrics for diagnostics.

If requests can exceed reasonable grace budgets, design clients for safe retries or move tasks onto checkpointed queues rather than stretching termination windows indefinitely.

### 5.2. Readiness, Liveness, and Startup Probes Are Not Interchangeable

| Probe | Purpose | On Failure |
| --- | --- | --- |
| `startupProbe` | Has the app cleared startup initialization? | Exceeding threshold restarts the container; liveness/readiness wait for startup success |
| `readinessProbe` | Should the app receive new Service traffic? | Pod is removed from Ready endpoints under normal routing; **does not trigger restart** |
| `livenessProbe` | Is the container wedged and needing restart? | Exceeding threshold restarts the container |

Readiness should reflect capacity to accept **new work**; liveness must not couple tightly to external dependencies such that a slow database restarts every Pod simultaneously. During shutdown, an app may flip readiness to false before leaving the Service while continuing to finish in-flight requests.

### 5.3. Deployment Example Supporting Rolling Updates and Shutdown

The manifest below is an **illustrative template**, assuming the image runs an HTTP server on port 8080 with `/health/startup`, `/health/ready`, `/health/live`, and a graceful SIGTERM handler. The image address is a placeholder; do not apply verbatim to production.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: app
spec:
  replicas: 3
  minReadySeconds: 5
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
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/orders-api:1.2.3
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "200m"
              memory: "256Mi"
            limits:
              memory: "512Mi"
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: app
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: app
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
```

Explanation:

- **Three replicas:** can continue serving while one Pod is replaced, provided remaining replicas are Ready and have load capacity. Does not survive full Node/zone outages if all Pods sit together.
- **`maxUnavailable: 0` and `maxSurge: 1`:** Deployment preserves available replicas during rolling updates by launching an extra Pod before removing an old one; sufficient resources and quotas are required to schedule the surge Pod.
- **`minReadySeconds: 5`:** a Pod must remain continuously Ready briefly before the Deployment counts it available, reducing premature turnover with flapping readiness.
- **`terminationGracePeriodSeconds: 60`:** provides budget for SIGTERM handling and draining; measure real request/transaction times to size this value.
- **PDB `minAvailable: 2`:** limits certain **voluntary disruptions via the Eviction API** such as drains; does not prevent Node death, process crashes, or direct Pod deletes, and does not replace Deployment RollingUpdate settings.
- **Health endpoints:** the application must genuinely implement each endpoint's semantics. Adding YAML probes alone does not create graceful shutdown.

Add `topologySpreadConstraints` or pod anti-affinity to distribute Pods across Nodes/zones alongside capacity, taints/tolerations, and scheduler rules; spread fails if remaining Nodes or zones lack headroom. When configuring PDBs, confirm node drains and updates can still progress.

### 5.4. preStop and Termination Signals

`preStop` can mark draining or add a short delay so proxies update endpoints. However, preStop **does not replace a shutdown handler** and consumes the same grace period.

Illustrative example assuming the application exposes a properly designed and secured `/internal/drain` endpoint:

```yaml
lifecycle:
  preStop:
    httpGet:
      path: /internal/drain
      port: http
terminationGracePeriodSeconds: 60
```

This requires `/internal/drain` to be non-blocking and idempotent if called repeatedly. Kubelet calls the hook and then sends the stop signal; the application still needs its own SIGTERM / graceful server shutdown handler. HTTP hooks also require the app to still answer that endpoint; if the process has already crashed, hooks cannot rescue shutdown.

If using `preStop.exec` with `/bin/sh -c "sleep 5"`, the image must include a shell; many minimal/distroless images do not. Sleep delays only add measured propagation cushion for endpoint updates, not a universal zero-downtime guarantee.

### 5.5. Relying on Pod Identity Causes Failures

Never hardcode Pod IPs or Pod names as stable addresses for normal clients. Use Service DNS for eligible endpoint groups and refresh pools when connections break. Keep important session state in shared datastores or recoverable across Pods; sticky sessions only reduce request hopping in some setups and do not survive Pod death.

For StatefulSets, Pod names and ordinals are stable, yet processes can still be replaced. Before recreating a Pod with the same logical identity, ensure **the old process can no longer write data**, especially when a Node becomes unreachable. Fencing, leader leases, quorum, and storage semantics belong to stateful design; force-deleting an old Pod does not prove the old writer stopped.

## 6. Designing Data and Work to Survive Pod Replacement

### 6.1. Classifying In-Pod State

| State Type | Should It Live Only Inside the Pod? | Strategy |
| --- | --- | --- |
| Recomputable cache | Yes, if misses only cause temporary slowdown | Bounded cache warm-up, eviction, tuned readiness |
| Critical login sessions | Usually no | Proper auth tokens and shared session store when needed |
| Orders, payments, inventory | No | Transactional database, idempotency/transactions |
| In-flight messages | Should not lose track | Broker, post-commit ack, leases, checkpoints |
| Long file uploads | Not solely in writable layer / `emptyDir` | Multipart/chunked uploads and checkpoints in object or durable storage |
| Leader state or replicated logs | Needs consensus protocol | StatefulSet, leases/quorum/fencing, and durable storage |

**Externalizing state outside Pods does not make everything automatically safe**: session stores, databases, and brokers can also fail. Applications still need timeouts, bounded retries, connection limits, transactions, and recovery paths during dependency disruptions.

### 6.2. Transactional Outbox for Post-Commit Events

A classic bug: a Pod commits an order to the database and crashes before publishing `OrderCreated` to the broker. Conversely, publishing before commit can emit an event for an order that rolled back.

The **transactional outbox** pattern writes business data and outbox rows in the **same transaction**:

```text
BEGIN TRANSACTION
  INSERT INTO orders (...)
  INSERT INTO outbox_events (event_id, event_type, payload, ...)
COMMIT

An independent dispatcher reads the outbox, publishes to the broker, and marks sent.
Consumers deduplicate by event_id.
```

Publishers or dispatchers can publish duplicates if they crash after broker delivery and before marking sent; consumers therefore still need idempotency. When a Pod is replaced, outbox entries remain durable in the database for the next Pod to process.

### 6.3. Load, Queues, and Backpressure During Replica Changes

A rollout can temporarily dip serving Pods; HPA has metric collection and Pod startup delays. Near resource saturation, client retries can overwhelm CPU, connection pools, and databases.

Enforce explicit limits:

- Bounded concurrency for requests and workers; avoid unbounded in-memory queues.
- Rate limits and early rejection with contracted status codes instead of queuing every request until timeout.
- Propagated deadlines for database and HTTP calls; avoid multi-layer retries.
- Queue prefetch/concurrency and visibility/lease durations tuned to job duration.
- Track saturation (CPU, memory, threads, open connections, DB pools), queue age, and error budgets rather than watching replica counts alone.

Autoscaling adds capacity when signals justify it; **it does not replace** idempotency, backpressure, and graceful shutdown.

## 7. Incident Scenarios and Root-Cause Identification

### Scenario A: Occasional 502/503 Errors During Rollouts

**Symptoms:** Deployment shows old Pods `Terminating` and new Pods `ContainerCreating` or unready; error rates rise during rollouts. Some reused HTTP connections hit dying Pods.

**Inspection:**

```bash
kubectl -n app get deployment orders-api -o wide
kubectl -n app rollout status deployment/orders-api --timeout=120s
kubectl -n app get pods -l app=orders-api -o wide
kubectl -n app get endpointslices -l kubernetes.io/service-name=orders-api -o yaml
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

**Possible explanations:** readiness turns true too early; old Pods exit before finishing requests; endpoint propagation lags; new Pods schedule slowly; gateways hold stale connections.

**Remediation:** correlate timestamps across SIGTERM, readiness, EndpointSlices, gateway logs, and in-flight requests; align shutdown and startup behavior rather than disabling probes. Clients retry only safe/idempotent operations; review surviving replica capacity and rolling update settings.

### Scenario B: Customer Creates Duplicate Orders After Timeout

**Symptoms:** Client sends `POST /orders`, receives no response, retries with a different ID; database holds two records moments apart.

**Explanation:** the operation lacks a durable idempotency key or the server stored keys only in the old Pod's RAM.

**Remediation:** assign a single operation ID per order attempt, enforce unique database constraints, store results, and define concurrent-retry handling. For payments, reconcile with the provider before retrying side effects automatically.

### Scenario C: WebSockets Disconnect When HPA Scales Down

**Symptoms:** many clients disconnect simultaneously during scale-down; after reconnecting, some events are missed or duplicated.

**Explanation:** stream state lived inside the old process; no resume offset existed, or clients persisted offsets before durable processing.

**Remediation:** heartbeats, backoff with jitter, event IDs/sequences, resume tokens, and replay windows; test reconnecting to a different Pod. If replay is unavailable, provide state snapshot resynchronization.

### Scenario D: Worker Replaced Mid-Job

**Symptoms:** Worker Pod goes `Terminating` and disappears; broker redelivers the message; emails send or inventory deducts twice.

**Explanation:** inconsistent ack/commit ordering or non-idempotent handlers.

**Remediation:** move ack after commit, deduplicate by message ID, use transactions/outbox, and implement worker graceful shutdown. Do not rely solely on raising grace periods: Nodes can die abruptly without SIGTERM.

### Scenario E: Every Replica Restarts When the Database Slows Down

**Symptoms:** database latency rises, Pods fail liveness together and restart; clients see cascading `503`s and retries hammer the database.

**Explanation:** liveness depends on the DB, restarts add load and wipe caches/pools, and retry storms amplify the initial slowdown.

**Remediation:** liveness reflects application process health; readiness reflects ability to accept new work; add circuit breakers, timeouts, rate limits, and retry budgets around DB/API calls. Monitor dependency context before changing probe configs.

## 8. Safe Hands-On Exercise: Observing Pod Replacement

The goal is tracing desired state → rollout → new Pods Ready → old Pods terminate, and correlating request impact. Practice only in a **test cluster** or authorized namespace; the restart command below mutates workloads and must follow approved procedures.

### 8.1. Preparation and Baseline

Assume Deployment `orders-api`, a matching Service, and three healthy replicas:

```bash
kubectl config current-context
kubectl -n app get deployment orders-api
kubectl -n app get pods -l app=orders-api -o wide
kubectl -n app get service orders-api
kubectl -n app get endpointslices -l kubernetes.io/service-name=orders-api -o yaml
kubectl -n app get pdb orders-api-pdb
```

Record Pod UIDs, Nodes, readiness, endpoint `ready`/`serving`/`terminating` flags, and timestamps. If metrics exist, capture baseline RPS, 5xx rates, p95/p99 latency, open connections, retries, and suppressed duplicates.

### 8.2. Trigger a Controlled Rollout in the Lab

```bash
# Run only in an authorized environment: triggers a Deployment restart.
kubectl -n app rollout restart deployment/orders-api

# Observe Pod replacement.
kubectl -n app rollout status deployment/orders-api --timeout=180s
kubectl -n app get pods -l app=orders-api -o wide
kubectl -n app get events --sort-by=.metadata.creationTimestamp
kubectl -n app get endpointslices -l kubernetes.io/service-name=orders-api -o yaml
```

Concurrently, run an **authorized** traffic generator with unique request IDs. In a separate test, intentionally drop the client connection after server receipt, then resend with the same idempotency key. Expected result: **exactly one business side effect** even after client timeout/reset and retry.

Never force-delete stateful Pods or kill Nodes to "test" in production. Simulating Node failures requires an isolated sandbox and data-protection safeguards.

### 8.3. Evaluate Results

Criteria table:

| Observation | Desired Outcome |
| --- | --- |
| Replicas during rollout | Ready/available Pods stay at designed levels without resource/quota stalls |
| Endpoint transitions | Old Pods enter terminating state; new Pods join serving pool only once Ready |
| In-flight requests | Complete within grace or client receives transient error and recovers properly |
| Retries | Use backoff/jitter within budget; non-retryable errors are handled explicitly |
| Side effects | Retrying the same operation ID does not create duplicate orders/payments/messages |
| Data and sessions | Critical state survives when clients shift to different Pods |
| Logs/metrics | Include correlation IDs, SIGTERM/startup timestamps, request outcomes, suppressed duplicates, and alerts |

If a rollout finishes yet produces duplicate side effects, do not mark the system passing. Conversely, if clients see brief transient errors during failover while operations stay safe and within SLO, assess against service objectives rather than expecting "zero network errors ever."

## 9. Design Checklist and Common Pitfalls

### 9.1. Pre-Production Checklist

- **API contract:** define GET/write semantics, retryable errors, idempotency keys, key TTLs, and unknown-outcome lookup.
- **Clients:** enforce connect/request timeouts, total deadlines, max attempts, exponential backoff + jitter, and `Retry-After` handling.
- **Gateways/SDKs:** audit automatic retries to prevent multi-layer amplification and enforce an overall retry budget.
- **State:** never keep sole copies of business data in RAM/`emptyDir`; persist transactions, event IDs, and sessions safely across Pod replacements.
- **Startup:** startup/readiness probes reflect real serving ability; new Pods take no traffic until ready.
- **Shutdown:** trap SIGTERM, drain in-flight work, and ack/commit in proper order within the grace budget.
- **Capacity:** well-distributed replicas, RollingUpdate, PDB, resource requests, HPA, and sufficient quotas.
- **Streaming:** support reconnects, resume/offsets, replay, or resync after disconnects.
- **Observability:** track restarts, terminations, EndpointSlices, 5xx, retries, duplicates, in-flight counts, queue lag, and DB saturation.
- **Testing:** test lost-response-after-commit, network resets, Pod replacements, concurrent duplicate requests, SIGTERM, and scale-downs in a sandbox.

### 9.2. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "Service keeps the same name, so TCP connections never break." | Services provide logical names and routing; existing sockets still point to replaced Pods |
| "Client timeout means the server never processed the request." | Server may have committed and lost the response; use idempotency or status lookup |
| "Retrying a POST 3 times is always safe." | Safe only when operations enforce deduplication and strict bounds |
| "3 replicas and a PDB mean zero downtime." | Replicas/PDB reduce certain disruptions; they do not replace graceful shutdown, capacity, or client recovery |
| "`Readiness=false` makes kubelet restart the Pod." | Readiness controls traffic; only startup/liveness failures trigger restarts |
| "Long enough `preStop` sleep guarantees zero in-flight requests." | Endpoint propagation, keep-alive connections, and request durations vary; application graceful drain is essential |
| "Storing idempotency keys in Pod memory is enough." | Retries can hit another Pod; use durable shared storage with atomicity |
| "Acking queue messages before processing avoids duplicates." | Pod crashes after ack drop work silently; ack after commit and deduplicate redeliveries |
| "HPA handles every retry storm." | Autoscaling lags and hits capacity caps; use backpressure, deadlines, and jitter |
| "Node `Unknown` means the old process is dead." | Node may be partitioned from the control plane while still writing; stateful workloads need fencing before switching writers |

## 10. Self-Check Questions

1. A client sends an order-creation request; the server commits, but the response drops when the old Pod is replaced. What happens if the client retries with a new idempotency key? What server mechanism prevents duplicates?
2. Compare `max attempts`, `per-attempt timeout`, and `total deadline`. Why is configuring only one of the three insufficient?
3. Service DNS still resolves cleanly after a rolling update. Why can an existing HTTP keep-alive connection still reset?
4. Contrast the effects of `readinessProbe`, `livenessProbe`, and `startupProbe` during startup and right before Pod termination.
5. Why does `PodDisruptionBudget` not prevent every case of Pod disappearance?
6. A consumer wrote data but died before acking the message. What must you design so redelivered messages do not duplicate side effects?
7. For a WebSocket receiving sequenced events, how does a client resume on another Pod without missing or duplicating events?
8. When the database returns transient errors, why can concurrent retries at the SDK, gateway, and backend make the outage worse?
9. If a StatefulSet Pod on an `Unknown` Node still holds a writable volume, what risk arises when a replacement Pod with the same identity starts?
10. What metrics and tests prove a system survives Pod replacement beyond `kubectl rollout status` reporting success?

**Outcome to achieve:** a disruption-resilient application assumes Pods, connections, and network responses can drop at any moment; uses **bounded retries**, **idempotent side effects**, **durable state**, **reconnecting clients**, and **well-timed Pod startup/shutdown**. Kubernetes reconciles workload desired state, while the application and business protocols determine whether an interrupted request recovers accurately and safely.
