# Avoiding Circular Dependencies That Prevent Services from Becoming Ready

## 1. Why do circular dependencies cause startup failures?

In a multi-service system, one service often needs to call another for authentication, configuration, data reads, or to complete a function. These relationships form a dependency graph. If services depend on each other in a closed loop, they can end up waiting on each other during startup.

For example, `orders-api` only reports Ready after calling `inventory-api`, while `inventory-api` only reports Ready after calling `orders-api`. When both services are newly deployed:

- `orders-api` is not Ready yet, so its Service has no ready endpoints.
- `inventory-api` is also not Ready yet, so its Service has no ready endpoints.
- Each service waits for the other's endpoint to complete startup.
- Neither service reaches Ready, even though their containers may be running normally.

This is a form of **circular dependency**. In Kubernetes, this situation easily causes a deadlock when readiness probes depend on another service, Services only publish Ready endpoints, or an init container waits for an endpoint whose own workload depends back on it.

The design goal is to ensure dependency relationships can start in a clear order, or to remove the need for one service to synchronously wait on another during startup. For many systems, the startup dependency graph should be a Directed Acyclic Graph (DAG).

## 2. Modeling the dependency graph

Each service or component can be represented as a node. A directed edge `A -> B` means A needs B for a defined activity. Specify the type of dependency, because "needs" can mean different things:

- **Build-time dependency:** A needs a library or artifact from B to build.
- **Startup dependency:** A needs B before its process can initialize.
- **Readiness dependency:** A can only receive traffic when B satisfies a condition.
- **Runtime dependency:** A needs B when processing certain requests or tasks.
- **Data dependency:** A reads or writes data owned by B.
- **Operational dependency:** A needs B for monitoring, deployment, configuration, or administration.

Not every runtime dependency needs to block startup. For example, `orders-api` can start and serve order reads even if `recommendation-api` is temporarily down. If recommendations are an optional feature, it should be handled as a degradable dependency rather than a mandatory condition causing the entire API to report NotReady.

### 2.1. Acyclic graph

Example of a unidirectional startup graph:

```mermaid
flowchart LR
    W[Web frontend] --> O[Orders API]
    O --> C[Catalog API]
    O --> I[Inventory API]
    C --> DB[(Catalog DB)]
    I --> IDB[(Inventory DB)]
    O --> ODB[(Orders DB)]
```

In dependency diagrams, an arrow `A -> B` always means A needs B. Catalog, Inventory, and Orders depend on their own databases; Orders also calls Catalog and Inventory; the frontend calls Orders. If each edge is treated as a hard startup requirement, databases can start first, followed by APIs, and finally the frontend.

### 2.2. Cyclic graph

```mermaid
flowchart LR
    A[Orders API] --> B[Inventory API]
    B --> C[Pricing API]
    C --> A
```

These three services form a strongly connected component (SCC): from each service there is a path to the others. There is no linear startup order that satisfies every condition if every edge is a hard startup dependency.

A cycle is not always a bug by itself. Services can call each other while handling requests after they have already started. The problem occurs when the cycle becomes a requirement for starting up, reaching readiness, or completing a synchronous transaction that cannot make progress.

### 2.3. Classifying edges before changing architecture

For each relationship `A -> B`, ask:

1. Does A need B for the process to start, or only when a specific feature is invoked?
2. If B temporarily fails, can A still serve part of its functionality?
3. Can A use a cache, default data, or a queue to continue?
4. Does B call back to A during the same startup phase?
5. Can this relationship be converted into asynchronous communication?

Explicitly recording dependency types avoids turning every called service into a hard readiness prerequisite.

## 3. Kubernetes does not automatically sequence startup across Deployments

Kubernetes reconciles each workload toward its desired state. The Deployment controller maintains replica counts; the scheduler selects nodes; the kubelet starts Pods; Services and EndpointSlices update backends. Kubernetes has no built-in mechanism guaranteeing Deployment A must be Ready before Deployment B starts.

If multiple Deployments are created together, Pods may be scheduled and started in parallel. Manifest ordering in a single `kubectl apply -f` command is not a reliable dependency mechanism between applications.

Mechanisms commonly used to coordinate startup have limits:

- **Init container:** runs before application containers in the same Pod; can check an external prerequisite.
- **Startup probe:** allows applications requiring long startup times to finish before liveness/readiness checks begin.
- **Readiness probe:** controls whether a Pod is considered ready to receive traffic.
- **Job:** performs a finite preparatory task, such as a schema-compatible migration, before rolling out the application.
- **Deployment pipeline/GitOps orchestration:** applies resource layers in stages when genuine prerequisites exist.

These mechanisms cannot resolve a cyclic graph on their own. An init container waiting on B while B waits on A simply prevents A from ever starting its main container. A pipeline applying A before B also fails to help if B needs A Ready while A also needs B Ready.

## 4. Why can Service discovery and readiness create deadlocks?

A Service provides a stable access address for a group of Pods. EndpointSlices reflect endpoints selected from Pods matching the selector and readiness conditions.

Normally, unready Pods are excluded from the Service's traffic-serving endpoint list. Consequently, if A's readiness calls B and B's readiness calls A, neither Service will have Ready endpoints to answer health check requests.

The deadlock sequence:

1. Pod A is created, but readiness fails because it cannot reach Service B.
2. Pod B is created, but readiness fails because it cannot reach Service A.
3. Service A has no Ready endpoints; Service B also has no Ready endpoints.
4. Both probes continue failing and neither service ever reaches Ready.

DNS can resolve a Service name even when the Service has no endpoints. Successful DNS resolution only proves the name resolves, not that backends can serve requests. With a headless Service, DNS results typically reflect endpoint addresses; behavior for unready endpoints also depends on `publishNotReadyAddresses` and how clients use them.

Do not enable `publishNotReadyAddresses: true` merely to mask a dependency cycle. This setting can publish unready Pod addresses for special peer discovery purposes—such as StatefulSet members finding each other before forming a quorum. The application must handle unready states itself; this is not a general fix for dependency cycles.

## 5. Distinguishing startup, readiness, and liveness

A common cause of circular dependencies is misusing health checks.

| Mechanism | Question to answer | On failure |
|---|---|---|
| Startup probe | Has the application finished initial startup? | Kubelet keeps checking; once the failure threshold is exceeded, the container is restarted |
| Readiness probe | Can the Pod receive traffic right now? | Pod is marked NotReady and removed from normal serving endpoints |
| Liveness probe | Is the process still functioning properly to continue running? | Kubelet restarts the container after consecutive failures reach the threshold |

### 5.1. Readiness should measure the service's own serving ability

Readiness can verify essential conditions the service needs to accept requests. For example, an API needs to finish loading configuration, open its listener, and establish a connection pool to its required database.

However, if readiness synchronously calls every service the API might ever use, a failing secondary dependency removes the whole Pod from the Service. If two services both do this and call each other, a dependency cycle can prevent either from ever having endpoints.

Split health signals into:

- **Liveness:** check that the process and event loop are alive; avoid calling remote dependencies.
- **Readiness:** check whether the service can fulfill its committed core functionality; include only truly required dependencies.
- **Dependency status:** expose details about databases, queues, external APIs, or optional features via metrics, logs, or a separate diagnostic endpoint.

If a non-essential dependency temporarily fails, the application can remain Ready and return degraded responses for the affected feature. If a database is required to process all requests, readiness can reflect database status, while ensuring the database does not depend back on that application during startup.

### 5.2. Liveness should not restart due to remote dependencies

If A's liveness calls B, every slowdown or failure in B can cause kubelet to restart A. When A restarts, B may lose clients or in-flight requests, creating additional load and spreading the error.

Liveness should answer whether the process can continue on its own. If A cannot connect to B, typically use timeouts, bounded retries, circuit breakers, and appropriate readiness/degraded behavior instead of restarting A repeatedly.

### 5.3. Startup probes cannot break a cycle

Startup probes are helpful when an application needs long initialization, such as loading caches or replaying a journal. They delay liveness and readiness checks until the startup probe succeeds.

If A's startup probe waits for B, and B's startup probe waits for A, both containers still wait on each other. Increasing `failureThreshold` or `periodSeconds` only prolongs the deadlock.

## 6. Init containers and dependency wait scripts

Init containers run sequentially before application containers in the same Pod. A common pattern is waiting for a database or prerequisite API before starting the application.

The example below illustrates an init container waiting for an independent service:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      initContainers:
        - name: wait-for-database
          image: busybox:1.36
          command:
            - sh
            - -c
            - |
              attempt=0
              until nc -z -w 2 postgres.production.svc.cluster.local 5432; do
                attempt=$((attempt + 1))
                if [ "$attempt" -ge 40 ]; then
                  echo "database did not become reachable before timeout"
                  exit 1
                fi
                echo "waiting for database"
                sleep 3
              done
      containers:
        - name: api
          image: registry.example.com/orders-api:1.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
```

This pattern is only appropriate when the database is an independent prerequisite capable of starting without `orders-api`. The `nc -z` command only checks that the TCP port is open; it does not verify the database is ready for queries, has the right schema, or has valid credentials. The loop bounds attempts so the Pod surfaces a clear error if the database never appears; the application still needs runtime connection checks and error handling.

Do not create an init container waiting on a Service of an application that is waiting on this Pod to become Ready. In that case, the main container has not started yet and cannot provide the endpoint the dependency needs; this is a direct wait cycle.

Init containers waiting indefinitely can also stall rollouts when prerequisites take a long time. If used, include a timeout, clear logging, and alerts; after timeout, the Pod should expose a diagnosable failure rather than looping silently forever.

## 7. Architectural patterns to break dependency cycles

### 7.1. Extract shared capabilities into an independent service

If A and B both need a function currently provided by one to the other, extract that capability into C. Both A and B then depend unidirectionally on C.

For example, `orders-api` and `inventory-api` both need identity data. If `orders-api` provides identity lookup while `inventory-api` needs `orders-api` to start up, move the identity/bootstrap capability into an independent IdP or identity service.

```mermaid
flowchart LR
    A[Orders API] --> C[Identity service]
    B[Inventory API] --> C
    A -. no synchronous call .-> B
```

Extracting a service only helps if C is genuinely independent. If the identity service in turn has to call back to A or B to start up, the cycle remains.

### 7.2. Convert synchronous calls to asynchronous events

If A only needs to notify B about a change, A does not necessarily have to call B synchronously and wait for a response. A can write an event to a broker or transactional outbox; B consumes the event when ready.

For example, when an order is created, `orders-api` saves the order and an `OrderCreated` event in the same transaction/outbox. `inventory-worker` consumes the event to reserve stock. Orders does not need to wait for Inventory API to start up before serving requests itself.

```mermaid
flowchart LR
    O[Orders API] --> DB[(Orders DB + Outbox)]
    DB --> P[Outbox publisher]
    P --> Q[(Message broker)]
    Q --> W[Inventory worker]
    W --> I[(Inventory DB)]
```

This pattern reduces runtime coupling, but shifts the problem to delivery semantics, retries, idempotency, ordering, and eventual consistency. Consumers must handle duplicate messages and DLQs; producers must ensure events are not lost between data commit and publishing.

### 7.3. Use bootstrap data or versioned caches

A service may need configuration or metadata managed by another service. Instead of calling that service synchronously during startup, you can:

- Distribute validated configuration via ConfigMaps/Secrets or an independent configuration system.
- Package minimal bootstrap data with the artifact if the data lifecycle fits.
- Use a local cache with versioning, expiration, and a refresh policy.
- Sync data asynchronously after the process has started.

Define how stale data, credential revocation, and configuration updates are handled. Caches should not become the authoritative source if the application requires strong consistency.

### 7.4. Use degraded mode for optional dependencies

If A can serve its core functionality when B temporarily fails, allow A to start independently. When a request requires B, A can:

- Return a message that the feature is temporarily unavailable.
- Use the most recent cache if business rules allow.
- Write the request to a queue to process later.
- Return partial results and disable only the feature depending on B.

Degraded mode must be designed explicitly. Do not return stale data as fresh data if the business requires accuracy; publish status and track degradation duration.

### 7.5. Separate startup dependencies from runtime dependencies

A service can start its listener, load configuration, and serve health endpoints before all optional dependencies are ready. Dependency connection clients can be initialized lazily or in the background with retries/backoff and circuit breakers.

This pattern does not mean every request is accepted. Readiness should only succeed when the service can fulfill its core serving contract. Features depending on unready components can return controlled errors or be queued.

## 8. Defining data ownership and avoiding reverse calls

Circular dependencies often reflect unclear responsibility boundaries. For example, Orders owns order state, Inventory owns stock counts, and Pricing owns pricing policies. If each service owns its own data yet requires the other service to supply data for initialization, bidirectional coupling easily forms.

Key principles:

- Each business domain should have a single authoritative data source.
- Avoid having one service directly access another service's private database.
- Use clear APIs or event contracts for cross-domain data exchange.
- Avoid reverse calls during startup to build configuration or internal state.
- If reference data is needed, consider projections/read models updated asynchronously.
- If a transaction needs cross-service consistency, design a stateful saga or workflow instead of synchronous call chains with no recovery point.

Not every bidirectional relationship must be eliminated. Two services can call each other on the request path if there are timeouts, depth limits, error handling, and no mutual startup dependency. However, synchronous call loops like `A -> B -> A` within a single request can cause recursion, deadlocks, or higher latency; inspect both startup and runtime call graphs.

## 9. Database migrations and schema-dependent services

Another form of dependency cycle appears when an application needs a new schema to start, yet the migration runs inside that application or requires an endpoint on the application that is waiting for the schema.

Unsafe example:

1. `orders-api` is not Ready because the `status_v2` column does not exist yet.
2. The migration Job calls `orders-api` to check or run the migration.
3. `orders-api` does not serve requests because the schema is not ready.
4. The migration cannot run and the API cannot become Ready.

Run migrations via an independent Job or pipeline with direct database access under controlled procedures, without calling an API waiting on the migration. Use the expand-and-contract strategy:

1. Add the new schema in a way that remains compatible with old code.
2. Deploy code capable of working with both old and new schemas.
3. Backfill data in batches and monitor results.
4. Switch traffic or enable feature flags.
5. Delete the old schema only after no version uses it anymore.

Migrations need locks or concurrency protection in case multiple pipelines trigger simultaneously. Migration Jobs must be idempotent or checkpointed and need appropriate timeout/rollback strategies.

## 10. Example: analyzing and breaking a dependency cycle

Suppose a system has three services:

- `identity-api` issues tokens and looks up profiles.
- `orders-api` needs tokens to start consumers and verify profiles.
- `identity-api` calls `orders-api` to fetch order lists when building profiles.

If both services run readiness checks calling the other, startup is locked. Analyze it:

1. Does Identity need Orders data to authenticate users? If not, remove this call from the startup/authentication path.
2. If a profile needs to display orders, query when the user opens that screen or use an asynchronously synced read model.
3. `orders-api` should verify tokens using an independent issuer/JWKS or introspection endpoint, without calling back to an endpoint waiting on Orders Ready.
4. Identity's readiness checks its user store and essential key material; Orders' readiness checks configuration, the orders database, and its listener.
5. An order lookup failure in Profile only degrades the order history feature without preventing Identity from issuing tokens.

Refactored graph:

```mermaid
flowchart LR
    OA[Orders API] --> ODB[(Orders DB)]
    OA --> ID[Identity API]
    ID --> K[(Identity DB)]
    P[Profile read model] --> PDB[(Profile DB)]
```

Identity and Orders can start independently once their respective databases are ready; Orders depends on Identity for token/JWKS verification, while Identity does not call back to Orders during startup. The Profile read model stores its own projection and receives asynchronous events from the Orders stream, so displaying orders does not block the authentication flow. Arrows in this diagram represent dependencies; the event diagram earlier represented data flow.

## 11. Designing timeouts, retries, and circuit breakers for runtime dependencies

Even after eliminating startup cycles, services still call each other when processing requests. Prevent dependency errors from propagating:

- **Timeout:** set a deadline per call and propagate remaining time budgets across service hops.
- **Bounded retries:** retry only recoverable errors; never retry infinitely or retry non-idempotent operations.
- **Exponential backoff and jitter:** reduce synchronized retry bursts.
- **Circuit breaker:** temporarily halt calls to a failing dependency to protect both caller and callee.
- **Bulkhead:** isolate threads, connections, or concurrency per dependency.
- **Fallback:** use caches or default results when business rules allow.
- **Concurrency limit:** prevent one service from sending more requests than another service can handle.

A service hop timeout must be smaller than the overall request deadline. For instance, if the API gateway allows at most 2 seconds for a request, `orders-api` should not wait 5 seconds on `inventory-api` before failing. Retries must also fit within the deadline budget; each attempt cannot reuse the full initial timeout.

Circuit breakers do not solve startup dependency cycles. They handle runtime errors after services have already started and begun accepting requests.

## 12. Observing and diagnosing dependency cycles in Kubernetes

When a Pod is `Running` but `NotReady`, or an init container waits endlessly, identify exactly which dependency is being waited on.

### 12.1. Checking Pods, probes, and init containers

```bash
# View Pod status and nodes
kubectl get pods -n production -o wide

# View reasons readiness/startup/liveness probes failed
kubectl describe pod <pod-name> -n production

# View application container logs
kubectl logs <pod-name> -n production -c app

# View waiting init container logs
kubectl logs <pod-name> -n production -c wait-for-dependency

# View logs from previous run if container restarted
kubectl logs <pod-name> -n production -c app --previous

# View Deployment and ReplicaSet status
kubectl get deployment,replicaset -n production
```

### 12.2. Checking Services and EndpointSlices

```bash
# View Services and selectors
kubectl get services -n production
kubectl describe service orders-api -n production

# View endpoints published for the Service
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=orders-api

# View Pod labels to compare against selectors
kubectl get pods -n production --show-labels

# Test DNS from an appropriate diagnostic Pod
nslookup orders-api.production.svc.cluster.local
```

Successful DNS resolution does not prove a Service has Ready endpoints. Cross-check selectors, EndpointSlices, readiness conditions, and backend logs.

### 12.3. Building a dependency table from logs and configs

For each service, record:

| Service | Dependency | Phase needed | Hard/soft | Failure behavior |
| --- | --- | --- | --- | --- |
| `orders-api` | `orders-db` | Startup + runtime | Hard | Not Ready if DB is unreachable |
| `orders-api` | `inventory-api` | Runtime | Can be soft | Return inventory status temporarily unavailable |
| `inventory-api` | `inventory-db` | Startup + runtime | Hard | Not Ready if DB is unreachable |
| `inventory-api` | `orders-api` | Not needed for startup | Soft/event-driven | Receive asynchronous events |

Next, draw the graph and find SCCs. Small graphs can be checked visually; for large systems, use dependency analysis tools from service catalogs, distributed tracing, or runtime configurations. Include hidden dependencies such as IdPs, DNS, brokers, secret managers, migrations, and webhooks.

## 13. Procedure when a dependency cycle is discovered

1. **Identify the blocked point:** has the Pod failed to create the main container, is the container running but NotReady, or are runtime requests timing out?
2. **Find the wait condition:** which service are init containers, startup probes, readiness endpoints, entrypoint scripts, or application logic calling?
3. **Build the graph:** record edges by phase (startup/readiness/runtime); do not merge all dependencies into a single category.
4. **Find cycles:** follow edges until returning to the starting node; identify components within the SCC.
5. **Determine truly required dependencies:** drop edges serving only optional or diagnostic features.
6. **Choose a cycle-breaking approach:** extract capabilities, switch to events, use bootstrap data, lazy initialization, or degraded mode.
7. **Fix health contracts:** readiness checks core functionality; liveness does not depend on remote services.
8. **Add timeouts and logging:** every wait step must have a deadline, status, and clear dependency information.
9. **Deploy in stages:** ensure compatibility between old and new versions; use separate migrations if needed.
10. **Test cold starts:** start the entire group of services from a state with zero Ready Pods and confirm no special manual ordering is needed.

## 14. Testing independent startup capability

A system without startup cycles can still harbor latent dependency bugs. Test these scenarios:

- Redeploy the entire namespace or test environment from a clean state.
- Start Deployments concurrently so you do not inadvertently rely on manifest order.
- Temporarily stop an optional dependency and confirm the service still starts in degraded mode.
- Temporarily stop a required dependency and confirm readiness accurately reflects the state without causing a restart loop.
- Restore the dependency and confirm the service self-recovers without manually deleting Pods.
- Slow down DNS, brokers, or external APIs in a test environment to observe timeouts/retries.
- Test migration Jobs independently of application Deployments.
- Test a rolling update when old and new versions run concurrently.

A good criterion is that every service can start without requiring a service that calls back to it to become Ready first, unless an independent bootstrap coordinator explicitly orchestrates it.

## 15. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| A and B wait on each other in readiness | Neither Service gets Ready endpoints | Remove circular hard dependencies; focus readiness on core capability |
| Init container waits on a Service that depends on the current Pod | Application container never gets created | Wait only on independent prerequisites; add timeouts and logs |
| Liveness calls a remote API | Slow dependency causes caller to restart continuously | Liveness checks local process; use timeouts/circuit breakers for remote calls |
| All dependencies treated as mandatory | One auxiliary feature makes the whole service NotReady | Distinguish hard/soft dependencies and support degraded mode |
| Using `publishNotReadyAddresses` to hide wait loops | Clients receive unready endpoints and unpredictable errors | Use only for explicitly designed peer discovery; does not replace dependency refactoring |
| Ordered pipeline deployment while graph still has a cycle | Sequential deploy still deadlocks | Break architectural cycles before adding orchestration |
| Migrations run inside the app while the app waits for schema | Migration and API lock each other | Use an independent Job/pipeline and expand-and-contract |
| Infinite retries on dependency failure | Retry storm and resource exhaustion | Timeouts, backoff, jitter, retry limits, and circuit breakers |
| Using caches without a freshness policy | Stale data treated as authoritative | Set TTLs, versioning, fallback semantics, and staleness metrics |
| Not testing cold starts | Cycles surface only after a full cluster restart | Rehearse startup from clean state and during dependency outages |

## 16. Self-check questions

1. What is a dependency graph and what does edge `A -> B` represent?
2. When does a runtime dependency become a dangerous startup dependency?
3. Why can two readiness probes calling each other leave both Services with no Ready endpoints?
4. Does Kubernetes guarantee startup ordering between two Deployments?
5. Under what circumstances can an init container waiting on a Service create a deadlock?
6. How do readiness, liveness, and startup probes answer different questions?
7. Why should liveness not depend on a remote API?
8. How does extracting a shared capability into a third service break a cycle?
9. How does event-driven communication reduce runtime coupling and what risks must be handled?
10. Why should migrations run independently of an API waiting for the schema?
11. When is `publishNotReadyAddresses` appropriate and why is it not a general fix for cycles?
12. What should be tested to prove services can cold-start independently?

Circular dependencies prevent services from becoming ready when they must wait on each other during startup or readiness. Kubernetes manages Pods and endpoints according to declared state, but cannot break architectural cycles between applications on its own. Map the dependency graph by phase, separate required from optional dependencies, and eliminate hard startup cycles using independent capabilities, asynchronous messaging, bootstrap data, or degraded mode. Readiness, timeouts, and retries must reflect the serving contract so a single dependency failure does not lock the entire system.
