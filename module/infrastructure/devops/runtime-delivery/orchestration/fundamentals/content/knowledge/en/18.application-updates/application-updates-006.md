# Combining Readiness Conditions with Traffic Shifting

A safe application update must ensure the new version can actually serve traffic before receiving requests, while gradually reducing traffic to the old version without dropping in-flight requests. In Kubernetes, readiness probes and the Pod Ready status determine which endpoints are eligible to receive normal traffic. A Deployment orchestrates Pod creation and replacement. When percentage-based traffic shifting, canary, or blue-green is required, a Gateway, ingress controller, or service mesh can control routing weights.

These mechanisms are related, yet they are not a single controller. A Ready Pod does not automatically prove external routing systems have updated; changing a weight does not guarantee the backend is ready; deleting an old Pod does not mean all open connections have ended. You must explicitly design readiness criteria, traffic-shifting sequence, observation periods, and drain/rollback procedures.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to combine readiness, Deployment rollouts, and traffic management to update workloads incrementally, verify the new version before ramping traffic, and terminate the old version after it stops receiving new requests.

## 1. Distinguishing Pod Ready from Traffic Shifting

Readiness and traffic shifting answer two distinct questions:

- **Readiness:** Is the Pod eligible to receive new requests?
- **Traffic shifting:** How much traffic will the router send to each backend or version?

When a readiness probe succeeds, kubelet updates container and Pod status. The EndpointSlice controller watches Pod status and updates the corresponding endpoint conditions. The Service dataplane typically selects only ready endpoints to serve normal traffic. Thus, readiness governs backend eligibility within a Service.

Percentage-based traffic shifting operates at a different layer. A Gateway, ingress controller, or service mesh can route 5% of requests to the canary version and 95% to the stable version. This ratio is configured at the routing layer. A standard Kubernetes Service does not provide percentage weights across versions based solely on readiness.

~~~mermaid
flowchart TD
    A["New version created"] --> B["Startup and readiness checks"]
    B --> C{"Pod Ready?"}
    C -->|"No"| D["Do not add endpoint to service"]
    D --> B
    C -->|"Yes"| E["EndpointSlice reflects endpoint"]
    E --> F["Backend eligible for traffic"]
    F --> G["Gateway / Ingress / Mesh adjusts weights"]
    G --> H["Monitor errors, latency, and saturation"]
    H --> I{"Metrics within threshold?"}
    I -->|"Yes"| J["Gradually increase new-version traffic"]
    I -->|"No"| K["Hold weight or rollback"]
~~~

A Ready Pod may still be unsuitable for traffic if the application has not warmed its cache, registered with an external system, or finished a data sync step. In such cases, a readiness gate or an additional readiness condition may be needed. Conversely, if readiness is overly strict, every Pod can be dropped from the Service and the system loses all endpoints even while processes remain alive.

## 2. What Does a Readiness Probe Control?

A readiness probe is configured per container. Kubelet runs the probe periodically; when consecutive failures reach `failureThreshold`, the container is marked not ready. For a standard Pod, this switches the Pod's `Ready` condition to `False` unless other conditions keep it satisfied.

HTTP endpoint example:

~~~yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 2
~~~

This illustrative configuration requires two consecutive successful probes to transition back to ready and three consecutive failures to transition to unready. Actual values should be based on endpoint latency and recovery requirements.

### 2.1. Readiness Should Check Serving Ability

A good readiness endpoint should reflect the conditions the application needs to handle new requests:

- Required initialization has completed.
- Required listeners and worker pools are active.
- Valid configuration has been loaded.
- Essential caches or baseline data are ready if requests depend on them.
- Required dependencies are reachable, if the application lacks a degraded mode.
- The application is not in drain or shutdown mode.

Do not run deep queries against every dependency every few seconds. Heavy probes generate load and can turn a transient blip in an auxiliary service into simultaneous removal of all replicas. If a dependency only affects a subset of features, keep the Pod Ready and return controlled errors for that feature instead of dropping the entire backend.

### 2.2. Readiness Is Not Liveness

A failing readiness probe does not automatically restart the container. It only removes the endpoint from normal traffic eligibility. Liveness detects when a process can no longer continue operating; only liveness failures reaching the threshold cause kubelet to restart the container.

If the database is slow while the application remains alive and able to recover once the database returns, readiness can temporarily turn `False` while liveness continues passing. Putting the database into liveness can trigger a restart storm during dependency incidents.

### 2.3. Startup Probes Protect the Startup Phase

Applications that warm caches, load schemas, or initialize runtimes may take time before readiness passes. `startupProbe` allows kubelet to wait for startup within a configured budget. Until `startupProbe` succeeds, readiness and liveness probes are not executed.

Do not use readiness as a substitute for a startup budget if the application has a long initialization phase and risks premature liveness restarts. Separate startup completion, process liveness, and traffic-serving readiness cleanly.

## 3. Readiness Gates for Conditions Outside the Pod

Readiness probes normally check endpoints or processes inside the container. Some platforms require extra conditions managed by external controllers, such as:

- A load balancer has registered the target and its health check passed.
- A service mesh sidecar or proxy has received configuration and is ready to forward traffic.
- A cache has warmed up to a minimum level.
- A data sync or preparation step has completed.
- An external orchestrator has issued a required route or credential.

A Pod can declare `readinessGates` to require additional Pod conditions to be `True` before the Pod is considered Ready.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      readinessGates:
        - conditionType: "mesh.example.com/TrafficAccepted"
      containers:
        - name: api
          image: example/checkout-api:3.2.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Kubernetes does not automatically create or update this custom condition just because `readinessGates` is declared. A controller or integration component must update the Pod status condition with the matching `type`. Until the condition exists and is `True`, the Pod remains not Ready. Therefore, a readiness gate must be paired with the controller responsible for setting and clearing the condition on time.

Do not add a readiness gate without a controller managing it. Pods can remain `NotReady` indefinitely and stall Deployment rollouts.

## 4. EndpointSlice Connects Readiness to Services

A Service selects Pods via its selector. The EndpointSlice controller maintains the corresponding endpoint list and conditions such as `ready`, `serving`, and `terminating`.

When readiness fails, the Pod's `Ready` condition becomes `False` and the endpoint typically has `ready=False`. The cluster dataplane uses EndpointSlices to update traffic-serving backends. Updates propagating across the API server, controller, kube-proxy or alternative dataplane, and network components incur propagation latency.

Key things to remember:

- DNS for a ClusterIP Service can still resolve even when zero Ready endpoints exist.
- Pod phase `Running` does not mean the endpoint is `Ready`.
- EndpointSlices can keep terminating endpoints listed with corresponding conditions.
- External traffic routing outside the cluster may take longer to observe endpoint updates.
- Open TCP/HTTP connections may persist even after the endpoint stops accepting new connections.

Inspecting Service and EndpointSlices:

~~~bash
kubectl get service checkout-api -n production
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=checkout-api -o yaml
kubectl get pods -n production -l app=checkout-api -o wide
~~~

When debugging, compare the Pod `Ready` condition against EndpointSlice `ready`/`serving`/`terminating` flags. If the Pod is Ready yet the backend does not appear in external routing, inspect the controller, ingress/Gateway, or service mesh synchronizing endpoints.

## 5. Combining Deployment Rollouts with Readiness

A Deployment rolling update creates new-version Pods from the Pod template. Readiness determines whether new Pods are considered ready to serve. The Deployment uses availability status to orchestrate replacing old Pods.

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 4
  minReadySeconds: 15
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
        version: v3
    spec:
      containers:
        - name: api
          image: example/checkout-api:3.2.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
~~~

In this example:

- `replicas`: four desired Pods.
- `maxSurge: 1`: allows at most one extra Pod above desired replicas during rollout.
- `maxUnavailable: 0`: instructs the Deployment not to actively drop available Pods below desired count via rollout rules.
- `minReadySeconds`: a Pod must remain continuously Ready for at least 15 seconds before being counted as Available.
- `progressDeadlineSeconds`: the Deployment is marked as failed to progress if no progress occurs within the specified duration.

`minReadySeconds` does not replace the readiness probe. The probe determines whether the Pod is Ready at check time; `minReadySeconds` requires the Ready state to hold continuously for an extra window before the Deployment treats the Pod as Available.

Readiness does not verify traffic quality by percentage. It only determines whether an endpoint is eligible for traffic. If you need to shift traffic 5%, 25%, 50%, then 100%, you need a routing controller that supports weights.

## 6. Shifting Traffic with Canary

Canary deploys a new version alongside the stable version, then shifts a portion of traffic to canary for evaluation. Common sequence:

1. Create the canary backend with its own labels and Service.
2. Wait for canary Pods to complete startup and readiness.
3. Verify the canary Service's EndpointSlice has Ready backends.
4. Route a small percentage of traffic to canary.
5. Monitor errors, latency, saturation, and business indicators.
6. Gradually increase weight if results meet thresholds.
7. Shift all traffic or roll back to stable.

~~~mermaid
flowchart TD
    A["Deploy canary"] --> B["Wait for Pod Ready and healthy backends"]
    B --> C["Route 5% to canary"]
    C --> D["Measure error rate, latency, saturation"]
    D --> E{"Meets criteria?"}
    E -->|"Yes"| F["Increase weight 25% → 50% → 100%"]
    E -->|"No"| G["Set weight to 0%"]
    G --> H["Keep stable and investigate"]
    F --> I["Confirm new version stable"]
    I --> J["Terminate old backend per plan"]
~~~

### 6.1. Separating Stable and Canary Services

Use explicit labels so the two Services do not accidentally match all Pods:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-stable
  namespace: production
spec:
  selector:
    app: checkout-api
    track: stable
  ports:
    - name: http
      port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-canary
  namespace: production
spec:
  selector:
    app: checkout-api
    track: canary
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Stable and canary Pods need matching `track` labels. Each Service gets its own EndpointSlice, and only Ready endpoints are eligible for normal traffic. Before raising weight, verify the canary Service has Ready endpoints and backends answer test requests.

### 6.2. Weight Example with Gateway API

A Gateway API `HTTPRoute` can distribute traffic between two Services by weight if the Gateway implementation supports that feature:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - shop.example.com
  rules:
    - backendRefs:
        - name: checkout-stable
          port: 80
          weight: 95
        - name: checkout-canary
          port: 80
          weight: 5
~~~

In this example, the weight ratio is 95:5. This is a target routing ratio, not an exact guarantee for every group of five or one hundred requests. Actual distribution depends on implementation, load-balancing algorithm, connection reuse, and incoming traffic patterns.

Not every Ingress controller supports weights in the same way. The base Ingress API does not define a standard weight field shared across all controllers; many solutions use annotations or custom CRDs. Check the API and documentation of the controller running in your cluster before applying configuration.

### 6.3. Criteria to Promote or Halt a Canary

Do not increase traffic merely because Pods are Ready. Monitor at least:

- HTTP 5xx rates or business errors.
- P95/P99 latency of canary compared to stable.
- CPU, memory, throttling, and concurrent request count.
- Connection pool wait times and dependency errors.
- Restart counts, readiness flapping, and endpoint count.
- Transaction success rate or key business metrics.

If canary receives very little traffic, a handful of errors can swing percentages sharply. Ensure sufficient sample size and an adequate observation window before deciding. If severe errors appear, drop weight to 0 or roll back immediately per the runbook.

## 7. Blue-Green: Preparing Backends Before Switching Routes

Blue-green maintains two environments:

- **Blue:** the version currently serving traffic.
- **Green:** the new version deployed and tested before receiving traffic.

Once Green passes readiness and out-of-band checks, the router switches traffic from Blue to Green. Traffic can switch all at once or via intermediate steps depending on the routing system.

Workflow:

1. Deploy Green with a dedicated Service.
2. Wait for Ready Pods, EndpointSlice backends, and run smoke tests.
3. Verify schema, config, Secret, and dependency compatibility.
4. Switch the route or selector to Green.
5. Monitor errors and latency.
6. Retain Blue for a defined rollback window.
7. Delete Blue only when no traffic or connections remain to drain.

Blue-green allows fast rollback by switching the route back to Blue, but only safely if old and new versions remain compatible with the data schema during transition. If a migration breaks backward compatibility, reverting to the old version may no longer be safe.

## 8. Traffic Shifting Must Account for Open Connections

Readiness and weighted routing primarily affect backend selection for new traffic. Existing connections may remain bound to old Pods:

- HTTP keep-alive can reuse TCP connections.
- HTTP/2 multiplexes many requests over one connection.
- WebSockets or gRPC streams can be long-lived.
- Client connection pools may keep sockets open to old backends.
- Load balancers or proxies may cache endpoints temporarily.

Therefore, reducing weight to 0 does not necessarily finish all in-flight requests on the old version immediately. You need a connection-draining strategy and appropriate wait times.

### 8.1. Graceful Termination

When a Pod is deleted, the control plane and kubelet begin termination handling nearly concurrently. The EndpointSlice controller updates the endpoint with the `terminating` condition; terminating endpoints normally have `ready=False`, while `serving` can still reflect whether the application is serving. At the same time, kubelet runs lifecycle hooks if configured; after the hook completes, kubelet sends the termination signal to the process and waits up to `terminationGracePeriodSeconds` before forcibly killing the container. EndpointSlice updates and propagation to proxies/load balancers happen asynchronously, so there is no guarantee every router has stopped sending new connections before `preStop` begins.

The application should:

1. Receive SIGTERM or a drain request.
2. Stop accepting new requests/connections.
3. Finish in-flight requests or checkpoint work.
4. Close connections and flush required data.
5. Exit before `terminationGracePeriodSeconds` expires.

Configuration example:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: api
      image: example/checkout-api:3.2.0
      lifecycle:
        preStop:
          httpGet:
            path: /drain
            port: 8080
~~~

The `/drain` endpoint is application-implemented logic to stop accepting new requests or tell the server to begin shutting down. A `preStop` hook does not create drain mechanics on its own; if the application does not support that endpoint, the hook will not achieve the goal. Hook execution time also counts inside the termination grace period, so leave enough time for both the hook and finishing open requests.

### 8.2. Do Not Rely on One Fixed Sleep Across All Systems

Some deployments use `preStop` sleep to wait for EndpointSlice and load balancer updates. This can serve as a temporary buffer, yet propagation times are non-deterministic and a sleep does not verify traffic has stopped. Better approaches integrate drain state with proxies/load balancers, watch endpoint removal, and set the grace period based on the longest supported request duration.

For long requests or streams, define a maximum duration limit. If requests can outlive `terminationGracePeriodSeconds`, the system needs resumption, retry, or state-handoff mechanisms to avoid losing tasks.

## 9. Readiness Gates, Load Balancers, and Service Mesh

Some platforms run controllers managing target registration or proxy configuration. In those setups, a readiness gate prevents a Pod from being marked Ready until the controller confirms the external condition.

Example scenarios:

- A cloud load balancer needs to register the Pod's IP/port and wait for health checks.
- A service mesh needs the sidecar proxy to receive certificates and route configuration.
- A controller needs to confirm the Pod has been added to a pool.
- An application is ready only after cache warmup finishes.

Clearly define which component updates the condition, which check is performed, what the timeout is, and what happens if the controller disconnects. If the controller stops running, a readiness gate can leave all new Pods `NotReady` and block rollouts.

Do not equate a readiness gate with traffic weight. Readiness gates govern the Pod `Ready` condition; the Gateway/mesh still needs routing policies to shift traffic ratios.

## 10. Safe Deployment Sequence

A rollout with traffic shifting should have clear stages:

| Stage | Condition to Proceed | Action on Failure |
|---|---|---|
| Prepare | Image, config, Secret, and schema are compatible. | Halt deployment; fix artifact or migration. |
| Create new backend | Pods are scheduled and startup finishes. | Check image, resources, nodes, and startup probe. |
| Verify readiness | Pods are Ready and EndpointSlice has appropriate endpoints. | Check readiness probe, gates, and dependencies. |
| Smoke test | Test requests succeed through the expected access path. | Keep traffic weight at 0; investigate backend. |
| Small canary | Error/latency within thresholds. | Set weight to 0 and roll back. |
| Expand traffic | Consecutive observation windows pass criteria. | Hold weight or revert to stable. |
| Terminate old version | No new traffic remains; connections drained. | Wait longer or handle remaining connections. |
| Complete | New version stable; metrics normal. | Keep rollback option available for the defined window. |

Define which operator or controller authorizes weight increases. For progressive delivery, Argo Rollouts, Flagger, or service mesh/Gateway controller capabilities can be used. Regardless of tool choice, metric criteria and rollback thresholds must be established before deploying.

## 11. Verifying in Kubernetes

The following commands help verify Pod, Deployment, Service, and EndpointSlice state:

~~~bash
# View rollout and replica counts
kubectl rollout status deployment/checkout-api -n production
kubectl get deployment checkout-api -n production

# Watch Pods and readiness
kubectl get pods -n production -l app=checkout-api -w

# Inspect probe details, conditions, and events
kubectl describe pod <pod-name> -n production

# Inspect stable and canary backends
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=checkout-stable -o wide
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=checkout-canary -o wide

# Inspect route configuration
kubectl get httproute checkout -n production -o yaml

# View recent events
kubectl get events -n production --sort-by=.lastTimestamp
~~~

When checking results:

- Confirm new Pods are `Ready`, not just `Running`.
- Confirm the canary Service's EndpointSlice has appropriate `Ready`/`serving` endpoints.
- Verify the `HTTPRoute` or controller configuration picked up the new weights.
- Send smoke tests through the real hostname and routing path, not just Pod IPs.
- Cross-check access logs or metrics to verify requests actually reach the expected version.
- When reducing traffic to the old version, monitor remaining open connections and termination states.

Counting Pods is not enough to prove traffic shifted. Inspect both control-plane state (route config, EndpointSlices) and actual traffic telemetry (access logs, request counters, version labels).

## 12. Common Errors When Combining Readiness and Traffic Shifting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Pods Ready yet canary receives no traffic | Route not updated, wrong Service selector, or Gateway not reconciled. | Check `HTTPRoute`, controller status, and EndpointSlices. |
| Weight increased yet canary returns 503 | Backend lacks Ready endpoints or proxy has not received config. | Hold/stop weight; check service endpoints and controller. |
| Pods flap between Ready and NotReady | Probe too sensitive or unstable dependency. | Measure probe latency; adjust thresholds and readiness semantics. |
| Rollout makes no progress | New Pods not Ready, readiness gate not True, or insufficient capacity. | Check Pod conditions, events, and gate-updating controller. |
| Old version still receives requests after weight set to 0 | Keep-alive connections, HTTP/2, streams, or proxy cache. | Drain connections, set timeouts, and monitor actual traffic. |
| Traffic concentrates on few Pods | Some endpoints NotReady or session affinity/connection reuse skews distribution. | Check endpoint counts, connection distribution, and routing policy. |
| Rollback fails with app errors | Schema or data is not backward-compatible. | Use multi-version-compatible migrations and data rollback procedures. |
| Pods killed before finishing requests | Grace period too short or app ignores SIGTERM/drain. | Set reasonable grace period, implement graceful shutdown, and check request duration. |

## 13. Common Misconceptions

- **"Pod Ready means traffic is already reaching the Pod."** Ready only indicates endpoint eligibility; routing controllers and the dataplane must still update.
- **"Services automatically split traffic 5%/95%."** Basic Services do not define weighted routing across versions; a Gateway, ingress controller, or service mesh is required.
- **"A passing readiness probe is enough for a safe canary."** Smoke tests and live metrics are needed before increasing weight.
- **"Setting weight to 0 closes all connections to the old version."** Existing connections can persist.
- **"`minReadySeconds` is the probe interval."** It is the duration a Pod must remain continuously Ready before the Deployment counts it as Available.
- **"Readiness gates are updated automatically by Kubernetes."** A controller or integration component must update the custom Pod condition.
- **"PDBs control rolling updates."** Deployments use `maxSurge`/`maxUnavailable` for rollouts; PDBs primarily regulate voluntary evictions via the Eviction API.
- **"`preStop` automatically drains connections."** The hook only executes its configured action; the application/proxy must implement drain logic.
- **"Rollbacks are always safe."** Schema migrations and data must remain compatible with both old and new versions during transitions.
- **"Weight 5 means exactly 5 out of every 100 requests."** Weight is a target ratio; connection reuse, proxy algorithms, and traffic patterns can cause actual splits to vary.

## 14. Self-Check Questions

1. What condition does a readiness probe control, and how does it differ from traffic weight?
2. Why does a Ready Pod not prove a Gateway or load balancer has already shifted traffic to it?
3. How does EndpointSlice link Pod readiness to a Service?
4. When is a readiness gate used, and which component must update the custom Pod condition?
5. How does `minReadySeconds` differ from `readinessProbe`?
6. How do Deployment `maxSurge` and `maxUnavailable` interact with readiness during a rolling update?
7. Which metrics should a canary check before increasing traffic weight?
8. Why can HTTP keep-alive or gRPC streams continue hitting the old version after weight is set to 0?
9. How do `preStop`, `SIGTERM`, and `terminationGracePeriodSeconds` work together to drain requests?
10. Why must rollback consider schema and data compatibility?

Combining readiness conditions with traffic shifting requires controlling both backends and routers. Readiness probes and readiness gates confirm a Pod is eligible to serve; EndpointSlices and the dataplane update endpoint lists; Deployments manage Pod replacement; Gateways, ingress, or service meshes adjust traffic ratios; and graceful shutdown lets old versions terminate without dropping in-flight requests. When every step has verifiable conditions and clear rollback criteria, application updates proceed gradually, observably, and recoverably.
