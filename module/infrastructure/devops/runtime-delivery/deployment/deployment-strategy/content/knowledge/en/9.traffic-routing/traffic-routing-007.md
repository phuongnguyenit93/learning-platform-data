# Coordinating Backend Registration, Health Checks, and Deregistration

> **Chapter:** Traffic Routing  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — compare Recreate, Rolling Update, Blue-Green, and Canary deployment strategies by downtime, resources, and risk; practice traffic shifting, health checks, release observability, data compatibility, and rollbacks on Kubernetes or cloud platforms.

## Learning Objectives

After this lesson, learners can:

1. Describe a backend's lifecycle from registration into service discovery/load balancers until it is permitted to receive traffic.
2. Distinguish backend registration, health checks, readiness, liveness, and Kubernetes endpoint states.
3. Explain how Kubernetes Services, EndpointSlice, Ingress/gateways, and cloud load balancers coordinate.
4. Design a backend removal workflow incorporating connection draining and graceful shutdown.
5. Determine time budgets required for health checks, propagation, deregistration, and termination grace periods.
6. Detect common issues such as unregistered endpoints, misconfigured health checks, premature backend removal, or severed requests on Pod stop.
7. Build safe traffic-shifting sequences for Rolling Update, Blue-Green, and Canary.

## 1. Backend Lifecycle in Traffic Routing

A backend should only receive traffic once properly registered, capable of serving requests, and recognized as healthy by the routing layer. When a backend must be replaced or stopped, the system must stop sending new requests, let active connections finish within allowed limits, and only then stop the process.

General lifecycle:

1. **Register:** the backend is declared or discovered by a Service Registry, Kubernetes Service/EndpointSlice, ingress controller, or cloud load balancer.
2. **Initialize:** the process starts up, loads configuration, opens connections, and warms required resources.
3. **Health evaluation:** readiness/health checks confirm the backend is eligible to receive traffic.
4. **Route:** the dataplane sends new requests or connections to the backend according to distribution policies.
5. **Deregister:** the backend is marked ineligible for new traffic or removed from the eligible backend set.
6. **Drain:** active requests/connections finish, transfer, or close cleanly per protocol.
7. **Shutdown:** the process receives the stop signal, frees resources, and exits before the grace period expires.

State diagram:

```mermaid
stateDiagram-v2
    [*] --> Unregistered
    Unregistered --> Registered: register endpoint
    Registered --> Initializing: start up
    Initializing --> Healthy: readiness and health pass
    Healthy --> Serving: router sends traffic
    Serving --> Draining: deregister / readiness false
    Draining --> Stopped: in-flight connections finish
    Draining --> ForcedStop: grace period expires
    Stopped --> [*]
    ForcedStop --> [*]
    Healthy --> Unhealthy: health check fails
    Serving --> Unhealthy: health check fails
    Unhealthy --> Healthy: recovers and meets threshold
```

**Registered does not mean Healthy.** An endpoint can appear in a registry before it is ready. Likewise, deregistering a backend from new traffic does not mean existing connections have disappeared.

## 2. Backend Registration and Service Discovery

### 2.1. How Are Backends Discovered?

Depending on the platform, registration mechanisms differ:

| Mechanism | How Backends Are Registered | Coordinating Components |
| --- | --- | --- |
| Kubernetes Service | Pods matching selector are tracked via EndpointSlice | EndpointSlice controller, kube-proxy, or equivalent dataplane |
| Ingress / Gateway | Routes point to a Service or upstream backend | Ingress/Gateway controller |
| Cloud Load Balancer | Targets/IPs/instances register into a target group/backend pool | Cloud controller, load balancer controller, or provider API |
| Dedicated service registry | Instances register address, port, metadata, and lease/TTL | Registry agent, client, or control plane |
| Service mesh | Workloads/endpoints discovered by control plane and pushed as config | Mesh control plane and sidecar/ambient dataplane |

In Kubernetes, teams usually configure a Service selector matching Pod labels. The EndpointSlice controller updates the list of matching endpoints. Cloud load balancers integrate via controllers that register node or Pod IPs into backend pools.

### 2.2. Attributes That Must Match

When registering a backend, verify:

- **Address:** IP, DNS, hostname, or node/Pod address reachable from the router.
- **Port:** Service port, targetPort, backend port, and health check port all align.
- **Protocol:** HTTP, HTTPS, HTTP/2, gRPC, or TCP matches.
- **TLS:** certificates, SNI, trust chain, and client certificates where required.
- **Identity/metadata:** service name, namespace, labels, version, region, zone, and target group.
- **Network path:** routes, firewalls/security groups, NetworkPolicy, and egress/ingress rules permit traffic.
- **Readiness:** backends are selected only when serving conditions pass.
- **Capacity:** new backends do not receive more traffic than their startup capacity can handle.

A backend registered with the wrong port or protocol can show up in a registry yet fail every health check. A backend with the right address but missing dependency permissions can register successfully and then fail live requests.

### 2.3. Kubernetes Service and EndpointSlice

Example Service selecting Pods labeled `app=catalog-api`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: production
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
  type: ClusterIP
```

Pods must have labels matching the selector. The Service provides a stable address for clients; EndpointSlice holds backend addresses discovered from matching Pods.

Common failure checks:

- Selector does not match Pod labels, leaving the Service with no endpoints.
- `targetPort` does not match the port the application actually listens on.
- Wrong namespace causes clients to reference a different Service.
- Failing readiness keeps the Pod ineligible for normal traffic.
- Terminating Pods carry distinct endpoint conditions in EndpointSlice; inspect conditions rather than counting raw addresses.

Inspection commands:

```bash
kubectl get service catalog-api -n production
kubectl get endpointslice -n production -l kubernetes.io/service-name=catalog-api
kubectl get pods -n production -l app=catalog-api --show-labels
```

Avoid setting **publishNotReadyAddresses** on Services handling standard user traffic when the goal is routing only to ready Pods. Certain headless/discovery systems intentionally discover unready endpoints; in those cases, consumers must handle readiness themselves.

### 2.4. Backend Registration in Cloud Load Balancers

Cloud load balancers separate two concepts:

- **Target registration:** adding a target IP/instance to a backend pool or target group.
- **Target health:** the load balancer probes the target and decides whether it receives new traffic.

A target may be registered yet remain in an initial or unhealthy state. When a controller updates a backend pool, allow time for the provider to apply changes and for health checks to pass the healthy threshold.

Depending on provider and load balancer type, targets may be instances, nodes, Pod IPs, or other endpoints. Read the integration model in use; never assume Kubernetes readiness syncs instantaneously with cloud load balancer health status.

## 3. Health Checks: Readiness, Liveness, and Load Balancer Health

### 3.1. Three Kubernetes Probe Types

| Mechanism | Question Answered | Action on Failure |
| --- | --- | --- |
| `startupProbe` | Has the app finished starting up so other probes can begin? | Keeps waiting; restarts container if threshold exceeded |
| `readinessProbe` | Should the Pod receive traffic via the Service? | Marks Pod NotReady and excludes it from normal serving endpoints |
| `livenessProbe` | Is the process alive in a recoverable state? | Kubelet restarts the container when threshold exceeded |

**Readiness controls traffic eligibility; liveness controls restarts.** Do not tie liveness to external dependency outages. If a database blips and liveness restarts every API Pod, the system can enter a cascading restart loop.

Startup probes help slow-starting apps: until startup succeeds, kubelet suppresses normal readiness and liveness probes.

### 3.2. Readiness Must Reflect True Serving Capability

Readiness endpoints should verify prerequisites for handling requests:

- Configuration is fully loaded and valid.
- Listeners are bound to the expected ports.
- Mandatory dependencies are reachable or connected.
- Migrations/configurations are compatible with the running version.
- Essential caches or models are warmed up if requests rely on them.
- The application is not in draining mode.
- The backend still has capacity per policy.

Readiness does not need to perform deep checks against every dependency on every probe. Overly heavy or frequent probes add load or turn one dependency glitch into mass Pod removal. Pick lightweight, reliable signals reflecting real request readiness.

### 3.3. Load Balancer Health Checks Are a Separate Layer

Load balancers can run health checks independently of Kubernetes readiness:

- Probing HTTP paths, HTTPS, TCP connect, or custom protocols.
- Running on defined intervals, timeouts, and healthy/unhealthy thresholds.
- Marking targets healthy/unhealthy after consecutive passes/failures.
- Stopping new connections to unhealthy targets.
- Re-probing and restoring targets once healthy thresholds pass.

Because of intervals, thresholds, and propagation, when a load balancer notices a target change can lag behind Pod conditions. Account for both health layers whenever a Kubernetes Service sits behind a cloud load balancer.

### 3.4. Designing Health Check Endpoints

You can separate:

- `/health/live`: process is not deadlocked or unrecoverable.
- `/health/ready`: application is ready to accept traffic.
- `/health/startup`: initial startup completed.
- `/health/traffic`: dedicated endpoint for load balancers if a different check contract is needed.

Never expose sensitive data or configuration details in health endpoints. Responses should be simple and omit secrets, connection strings, and stack traces.

## 4. Bringing a New Backend Into Service Safely

### 4.1. Registration and Traffic-Opening Sequence

A safe sequence typically runs:

1. Create the new backend/Pod with the intended version and configuration.
2. Verify the backend registers in the proper Service/target group.
3. Wait for startup completion and passing readiness.
4. Confirm the load balancer/gateway sees the target as healthy if a separate health layer exists.
5. Run smoke tests across the expected access path.
6. Only then open traffic or increase traffic weights.
7. Monitor per-version metrics and confirm capacity.

Diagram:

```mermaid
sequenceDiagram
    participant C as Controller
    participant B as New Backend
    participant R as Registry / EndpointSlice
    participant L as Load Balancer
    participant M as Metrics
    C->>B: Create Pod / instance
    B->>B: Startup and warm-up
    C->>R: Register backend
    R-->>L: Update endpoints/targets
    L->>B: Health check
    B-->>L: Healthy response
    L->>B: New traffic
    B-->>M: Request metrics
    M-->>C: Observed results
```

In Kubernetes, EndpointSlice updates automatically from Pod status and readiness. With cloud load balancers, controllers/providers run their own target registration and health checks. Never open traffic merely because the Pod object exists.

### 4.2. Warm-Up and Capacity

A new Pod may pass a health check yet still not be ready for full load because:

- Caches are cold.
- JIT compilation or model loading is still in progress.
- Connection pools are not yet populated.
- DNS/TLS connections are not warmed.
- Local indexes or data are not ready.
- Autoscalers have not yet scaled nodes or dependencies.

Hold readiness false during warm-up or use slow-start/traffic ramping to increase load gradually. Dumping full traffic immediately upon the first passing health check can overload new backends before they stabilize.

### 4.3. Health Checks Are Not Smoke Tests

Health checks typically test only a narrow set of technical conditions. Smoke tests traverse the real access path and exercise minimal business flows:

- DNS/routing reaches the intended service.
- TLS and authentication work.
- Controlled read/write test requests succeed.
- Response schemas match expectations.
- Critical dependencies are reachable.
- The new version appears in logs, traces, and metrics.

Write smoke tests must use safe accounts/datasets or cleanup/reconciliation mechanisms so they do not create unintended production side effects.

## 5. Removing Backends: Deregistration and Connection Draining

### 5.1. Why Not Just Delete the Pod?

Deleting a Pod while it is still serving requests can cause:

- In-flight requests to reset or time out.
- WebSocket/gRPC streams to drop abruptly.
- Active transactions to abort mid-way.
- Client retries causing duplicate processing.
- Workers to lose in-progress messages or ACK at the wrong time.
- Load balancers to keep sending traffic during propagation windows.
- Client connection pools to keep targeting a stopped backend.

Therefore, separate **stopping new requests** from **finishing existing requests and connections**.

### 5.2. Deregistration

Deregistration marks or removes a backend from the candidate set for new traffic. It happens via:

- Pod flipping to NotReady, removing eligibility for standard traffic.
- EndpointSlice marking the endpoint terminating/not-ready.
- Ingress/gateway updating upstream lists.
- Cloud load balancer deregistering the target from the pool.
- Service registry receiving unregister or lease expiration.

Deregistration takes time to propagate to every proxy, node, and load balancer. Applications must tolerate late-arriving traffic for a brief propagation window while state updates.

### 5.3. Connection Draining

Connection draining is the phase where a backend rejects or avoids new connections/requests while letting active connections finish within a timeout.

Protocol-specific behavior:

- **HTTP/1.1 keep-alive:** stop taking new requests on connections or close cleanly after the active response finishes.
- **HTTP/2/gRPC:** send graceful shutdown/`GOAWAY` so clients stop opening new streams on old connections and reconnect elsewhere.
- **WebSockets:** send reconnect notices or close with proper codes/reasons; streams may be long-lived.
- **TCP:** load balancers may hold existing connections during deregistration delay depending on LB type and config.
- **Workers/queues:** stop polling new jobs, finish or checkpoint active jobs, and ACK cleanly.

Not all load balancers share identical semantics. Check how long your provider keeps active connections, whether it resets them when the delay expires, and whether it continues sending requests over keep-alive connections.

### 5.4. Graceful Shutdown

Applications should handle `SIGTERM` in sequence:

1. Switch internal state to draining.
2. Return false from readiness to stop new traffic via Kubernetes Services.
3. Reject or handle late-arriving requests cleanly during propagation.
4. Stop accepting new connections/streams and notify clients per protocol.
5. Wait for in-flight requests to complete or abort by business timeout.
6. Flush logs/metrics and close connection pools.
7. Exit before `terminationGracePeriodSeconds` expires.

If a process ignores `SIGTERM`, kubelet sends `SIGKILL` when the grace period expires, cutting off active requests. Test graceful shutdown against the slowest legitimate requests and slow dependencies.

## 6. Coordinating Readiness, Deregistration, and Shutdown on Kubernetes

### 6.1. Sequence When a Pod Terminates

When a Pod is deleted, Kubernetes starts termination. The EndpointSlice controller updates endpoint conditions; terminating endpoints are reflected via conditions such as `ready`, `serving`, and `terminating`. Exact dataplane handling of terminating endpoints depends on Kubernetes version and proxy implementation.

Principles to uphold:

- Terminating endpoints should not be treated as normal targets for new traffic.
- `ready` and `serving` mean different things during endpoint termination.
- EndpointSlice updates and dataplane propagation are not instantaneous.
- Established connections may outlive endpoint removal for new connections.
- Applications must drain within their allotted time budget.

Inspect EndpointSlice during rollouts and terminations rather than watching only Pod lists.

### 6.2. Deployment Example with Readiness and Graceful Termination

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/catalog-api:v2
          ports:
            - name: http
              containerPort: 8080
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
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command:
                  - /bin/sh
                  - -c
                  - "wget -qO- http://127.0.0.1:8080/internal/drain || true; sleep 5"
```

This manifest is illustrative. The `/internal/drain` endpoint must be implemented by the application to flip readiness to false and begin draining. The container image must contain a shell and `wget`; otherwise substitute a handler/tool compatible with your image.

`preStop` runs before kubelet sends `SIGTERM` to the container. `preStop` execution time counts toward `terminationGracePeriodSeconds`. Thus, with a 60-second grace period and a 5-second `preStop` wait, the app has less than 55 seconds left to finish shutdown; leave extra buffer for scheduling and termination overhead.

### 6.3. Why Wait Inside `preStop`?

When Pod termination begins, endpoint updates must propagate across the EndpointSlice controller, kube-proxy or dataplane, ingress/gateway, and possibly cloud load balancers. A short pause after entering drain state lets routing layers stop sending new traffic before the process closes its listener.

However:

- Do not treat a hardcoded sleep duration as proof that propagation finished.
- Propagation times vary by cluster, topology, and cloud provider.
- Applications must still serve late-arriving requests during the drain phase.
- Measure actual propagation and size buffers from observations.
- If stronger guarantees are needed, use signals/acknowledgements from a traffic manager or orchestrator rather than relying solely on sleep.

### 6.4. Proactively Flipping Readiness False Before Deleting Pods

Some applications or rollout operators proactively flip readiness to false before issuing Pod deletion, such as prior to node drains. This works well for custom runbooks, provided you ensure:

- A mechanism exists to restore readiness to true if the operation aborts.
- Marking NotReady too early does not starve capacity before replacements are ready.
- Someone tracks remaining healthy endpoints.
- Draining state is observable and bounded by a timeout.
- Pods are not left NotReady indefinitely without recovery.

## 7. Coordinating with Cloud Load Balancers and Ingress

### 7.1. Multiple Health Layers Can Coexist

Typical path:

Client → Cloud Load Balancer → Ingress/Gateway → Kubernetes Service → Pod

Each layer can run its own health checks and registration:

- Cloud LB checks ingress nodes/Pods/targets.
- Ingress controller monitors upstream Service endpoints.
- Kubernetes Service picks eligible EndpointSlice endpoints.
- Applications run internal readiness/liveness.

An outer layer can look healthy while an inner layer cannot serve. For instance, the cloud LB sees healthy ingress Pods, yet the ingress finds zero healthy endpoints for the Service. Observe from the outside in and verify every hop.

### 7.2. Deregistration Delay and Timeouts

Cloud LBs typically expose deregistration delay / connection draining settings. Size them around:

- Typical and maximum request durations.
- Lifetimes of gRPC/WebSocket streams.
- Transaction processing times and client timeouts.
- Application drain duration after rejecting new requests.
- Pod/instance termination grace period.
- Target health and route propagation times.

Too short a delay resets long requests. Too long a delay keeps old targets consuming resources and slows rollouts. Some providers forcibly close connections when the delay expires; others behave differently by LB type. Verify exact provider documentation and settings.

### 7.3. Avoid Conflicting Drain Windows Across Layers

Suppose a cloud LB holds connections for 60 seconds while the Pod's termination grace period is 30 seconds. Kubelet may kill the process before the LB finishes draining. Conversely, a Pod may live 120 seconds while the LB drops connections after 10 seconds, resetting clients early.

Align milestones sequentially within one shared time budget:

- Start deregistration.
- Stop routing new requests/connections.
- Wait for propagation and health state updates.
- Drain in-flight requests.
- Close listeners and connections.
- Exit process before the grace deadline.

Never assume a single timeout setting governs the entire chain.

## 8. Observing Backend Registration and Removal

### 8.1. Inspecting Endpoints Before Rollout

```bash
kubectl get svc catalog-api -n production
kubectl get endpointslice -n production -l kubernetes.io/service-name=catalog-api -o yaml
kubectl get pods -n production -l app=catalog-api -o wide
```

Confirm:

- Service selector matches Pod labels.
- EndpointSlice lists expected addresses and ports.
- New endpoints show `Ready` condition as true.
- Endpoint count gives enough capacity before reducing old backends.
- No Pods are Ready yet failing live smoke tests.

### 8.2. Watching Health and Events

```bash
kubectl describe pod <pod-name> -n production
kubectl get events -n production --sort-by=.lastTimestamp
kubectl get endpointslice -n production -l kubernetes.io/service-name=catalog-api -w
kubectl rollout status deployment/catalog-api -n production --timeout=10m
```

While Pods terminate, watch endpoint conditions and remaining serving endpoints. Use load balancer/gateway dashboards to monitor target health and per-backend request shares.

### 8.3. Checking Shutdown Logs

Applications should log correlatable milestones:

- Receipt of `SIGTERM` or start of `preStop`/drain.
- Readiness switching to false.
- Stopping acceptance of new requests.
- Count of in-flight requests at drain start.
- Completion of the final request/stream.
- Closing of connection pools.
- Process exit code and timestamp.

Logs should include Pod name, release version, and trace/request IDs where appropriate, while omitting personal data and secrets.

## 9. Coordinating Backend Lifecycle with the Four Deployment Strategies

| Strategy | Registering New Backends | Health Verification | Removing Old Backends |
| --- | --- | --- | --- |
| **Recreate** | Registered after new version starts | Wait for readiness and smoke tests | Removed/stopped before creating new version; downtime may occur |
| **Rolling Update** | New Pods join EndpointSlice incrementally as Ready | Verify per batch while preserving Available replicas | Old Pods enter terminating, stop new traffic, and drain |
| **Blue-Green** | Green registered and verified before opening routes | Smoke-test green via equivalent access path | Switch route to green, drain blue, then stop blue |
| **Canary** | Canary backend registered separately | Health checks and per-version/cohort metrics | Reduce canary weight to 0 and drain canary on error or post-promotion |

Key points:

- Recreate simplifies version coexistence at the cost of a backend availability gap.
- Rolling requires spare capacity and accurate readiness so new backends are healthy before old ones drain.
- Blue-Green requires running two backend sets in parallel with a clear route switch.
- Canary requires traffic routing distinguishing candidate from stable; registering a backend alone does not guarantee it receives the intended traffic share.

## 10. Practice Scenario: Replacing an API Backend Without Dropping Requests

### Context

An API runs 4 `v1` Pods behind a Service and ingress. The team releases `v2` via Rolling Update. Some requests take up to 25 seconds; clients use HTTP keep-alive. Pods currently have `terminationGracePeriodSeconds: 30`.

### Pre-Rollout Analysis

- The current readiness probe succeeds immediately when the HTTP listener binds, even before caches warm.
- `preStop` does not transition the app into draining mode.
- A 30-second grace period barely exceeds the longest 25-second request, leaving no buffer for propagation or shutdown.
- Ingress and cloud LB have mismatched timeouts and connection draining settings.
- The team lacks a per-version in-flight request dashboard.

### Remediation Plan

1. Update readiness to pass only once the app can genuinely serve traffic.
2. Add a drain handler that flips readiness false and stops accepting new work.
3. Verify EndpointSlice and ingress stop choosing the backend for new requests.
4. Size `preStop` and `terminationGracePeriodSeconds` with enough budget for propagation, 25s requests, and shutdown.
5. Handle `SIGTERM` in the app to finish active requests and close keep-alive/gRPC streams properly per protocol.
6. Align cloud LB deregistration delay with Pod grace periods and client timeouts.
7. Test under load with short requests, 25-second requests, streams, and client retry scenarios.
8. Monitor resets, timeouts, 5xx responses, in-flight counts, and healthy backend counts during rollout.

### Operational Decision

Do not scale down `v1` Pods if `v2` lacks sufficient Ready/Available backends per policy. If draining runs longer than expected, pause the rollout or adjust per runbook; never terminate the next backend simply because the controller created a new Pod.

## 11. Common Mistakes and How to Prevent Them

1. **Backend registered with wrong port/protocol.** Target appears in registry yet fails all health checks; match Service port, `targetPort`, listener, and protocol.
2. **Service selector mismatches Pod labels.** EndpointSlice stays empty; inspect selectors, namespaces, and labels.
3. **Readiness passes too early.** Pods take traffic before caches, configs, or dependencies are ready; tighten readiness contracts and warm-up.
4. **Using liveness instead of readiness.** One dependency blip restarts all Pods; separate traffic eligibility from process recovery.
5. **Checking only Kubernetes readiness.** Cloud LBs or ingresses maintain independent health checks and propagation delays; monitor every layer.
6. **Deleting Pods before deregistration.** New requests still reach the backend or active connections reset; coordinate route removal with draining.
7. **Assuming endpoints vanish instantly.** EndpointSlice, proxies, and LBs take time to update; apps must handle late-arriving requests.
8. **Drain timeout shorter than long requests.** Requests reset mid-flight on shutdown; measure durations and set adequate grace budgets.
9. **`preStop` sleep longer than grace period.** App runs out of time for `SIGTERM` and request completion; remember the grace timer includes `preStop`.
10. **Relying solely on LB unhealthy status.** Health checks have intervals/thresholds and may not drain connections actively; verify provider semantics.
11. **Ignoring HTTP/2, gRPC, or WebSockets.** Long-lived connections survive route updates; implement `GOAWAY`/reconnect/draining cleanly.
12. **Workers ACKing before durable completion.** Removing workers drops jobs; stop polling, checkpoint, and ACK at the right moment.
13. **Draining old backends before new ones have capacity.** Healthy endpoint count drops and survivors overload; track total pool capacity.
14. **Never testing the shutdown path.** Graceful shutdown works only on paper; drill Pod deletions under controlled load.

## 12. Checklist Before, During, and After Removing Backends

| Phase | Items to Verify | Passing Evidence |
| --- | --- | --- |
| Pre-register | Address, port, protocol, TLS, labels, selector, network, identity | Backend discovered properly |
| Post-register | EndpointSlice/target group contains target | Correct IP and port |
| Pre-route | Startup, readiness, health checks, warm-up, capacity | Target healthy and smoke tests pass |
| During routing | Traffic share, errors, latency, saturation, business metrics | Traffic hits right version within guardrails |
| At deregister | Readiness false, endpoint/target transitions state | No new connections accepted per policy |
| During drain | In-flight requests, streams, worker jobs, client retries | Requests complete or hand off safely |
| At shutdown | `SIGTERM`, `preStop`, grace period, process exit | No unexpected `SIGKILL` |
| Post-shutdown | Endpoint removed, zero residual traffic, consistent data | No abnormal spike in resets or errors |

## 13. Backend Lifecycle Runbook Template

Use this template in release/change records:

```text
Service:
Namespace / cluster:
Release ID:
Stable version:
Candidate version:
Backend registration mechanism:
Traffic router / load balancer:
Health check path / protocol:
Readiness condition:
Target health threshold:
Deregistration delay:
Maximum request / stream duration:
terminationGracePeriodSeconds:
preStop action:
SIGTERM handling:
Drain completion signal:
On-call owner:

REGISTER:
  Expected endpoint/target:
  Port / protocol:
  Identity / network checks:

HEALTH:
  Startup complete:
  Readiness:
  Load balancer healthy:
  Smoke test:
  Capacity:

ROUTE:
  Initial traffic weight:
  Cohort / routing rule:
  Metrics / guardrails:

DEREGISTER:
  Stop new traffic:
  Propagation check:
  Connection drain:
  In-flight request/job count:

SHUTDOWN:
  SIGTERM:
  Grace period:
  Exit status:

Rollback / route restore:
Data and side-effect reconciliation:
Evidence / dashboard:
Decision / approver:
```

## 14. Self-Check Questions

**Question 1.** A backend just registered into a target group. Can we send production traffic immediately?

*Suggested answer:* No. Wait for initialization, readiness, and load balancer health to pass, verify routing/capacity, and run smoke tests along the intended path.

**Question 2.** If a readiness probe fails, should liveness restart the container?

*Suggested answer:* Not by default. Readiness removes the Pod from normal traffic; liveness restarts only when the process is unrecoverable under defined failure conditions.

**Question 3.** Why can a NotReady Pod still have active requests running?

*Suggested answer:* Readiness primarily stops endpoint selection for new traffic once updates propagate. Already-established connections and in-flight requests persist and require connection draining.

**Question 4.** Does `terminationGracePeriodSeconds` include `preStop` execution time?

*Suggested answer:* Yes. The grace countdown starts before `preStop` executes. Allocate enough total time for `preStop`, draining, `SIGTERM` handling, and exit before the deadline.

**Question 5.** A cloud load balancer reports a target unhealthy. Does that prove all connections to that target are closed?

*Suggested answer:* No. Health status and connection draining are separate behaviors; verify the load balancer's semantics, deregistration delay, and active connection counts.

**Question 6.** Why shouldn't you rely solely on a fixed `sleep` in `preStop` to guarantee zero incoming traffic?

*Suggested answer:* Propagation times vary and there is no acknowledgement that every proxy updated. Sleep provides only a buffer; combine readiness/drain logic, real measurements, and handling for late-arriving requests.

**Question 7.** During a Rolling Update, can old backends be scaled down before new backends are healthy?

*Suggested answer:* No. Ensure enough new backends are Ready/Available with adequate capacity before removing old backends per rollout policy.

## Conclusion

Safe backend coordination spans the entire chain: **register → initialize → health check → route → deregister → connection drain → shutdown**. Kubernetes readiness, EndpointSlice, ingress, and cloud load balancers update at different layers and times; healthy status at an outer layer does not prove every inner dependency is ready.

When adding backends, open traffic only after targets are discovered, healthy, and sufficiently provisioned. When removing backends, stop new traffic, allow propagation, drain in-flight requests/connections, and let the app complete graceful shutdown within its grace period. Measure real timings, test long-lived protocols/connections, and reconcile side effects so Rolling Update, Blue-Green, and Canary proceed without business disruption.
