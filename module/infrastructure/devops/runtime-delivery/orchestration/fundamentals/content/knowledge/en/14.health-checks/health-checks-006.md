# Removing Unready Replicas from the Request Flow

A Pod can be running while still ineligible to handle requests. The application might be initializing caches, loading models, opening database connections, or experiencing overload. If a Service continues sending requests to that Pod, users may encounter timeouts, 5xx errors, or inconsistent data.

Kubernetes uses **readiness** to indicate whether a Pod can receive traffic. When readiness turns false, EndpointSlice marks the corresponding endpoint unready and the Service dataplane stops selecting that endpoint for new connections under normal behavior. The Pod can continue running and recovering; readiness does not restart containers on its own.

## 1. Readiness Is the Condition for Receiving Traffic

Readiness answers the question: **can this Pod handle the type of requests the Service sends to it right now?**

A Pod can be unready in many situations:

- The application has not finished initializing or loading required data.
- Connection pools to databases or dependent systems have not been established.
- Required caches or models have not been loaded yet.
- The process is overloaded and temporarily unable to accept more requests.
- The application is draining for an orderly shutdown.
- A required component in the same Pod is not yet ready.

Readiness separates the **running** state from the **able to serve** state. A container can be in the `Running` state while the Pod still has `Ready=False`.

| State | Meaning | How does the Service handle the endpoint? |
| --- | --- | --- |
| Container running, readiness succeeding | Process is active and reports it can accept requests | Endpoint can be selected to receive traffic |
| Container running, readiness failing | Process is alive but unable to serve yet | Endpoint is marked unready and normally excluded from Service selection |
| Container initializing with startup probe | Startup completion not yet confirmed | Readiness is not evaluated until the startup probe succeeds |
| Container judged unhealthy by liveness probe | Process is considered unable to continue operating normally | Kubelet terminates the container; the restart policy decides restarting |

Readiness is not a bug-fixing mechanism. It protects the request flow from an instance unable to serve and gives the application time to recover. If all Pods are unready, the Service will have no ready endpoints to serve requests.

## 2. Path from Readiness to Service

Readiness probes are executed by kubelet on the node. Probe results update container status; container statuses and readiness gates are aggregated into the Pod's `Ready` condition. The EndpointSlice controller watches Pods and Service selectors, then updates endpoint conditions. The Service dataplane uses ready endpoints to forward connections.

```mermaid
flowchart TD
    A[Kubelet runs readiness probe] --> B{Probe succeeded?}
    B -->|Yes| C[Container Ready]
    B -->|No| D[Container NotReady]
    C --> E{All containers and readiness gates pass?}
    D --> F[Pod Ready=False]
    E -->|Yes| G[Pod Ready=True]
    E -->|No| F
    G --> H[EndpointSlice endpoint ready=true]
    F --> I[EndpointSlice endpoint ready=false]
    H --> J[Service dataplane can select endpoint]
    I --> K[Service dataplane excludes endpoint from new traffic]
```

Components involved:

1. **Kubelet:** runs probes as configured in the Pod spec and updates container status.
2. **Pod status:** reflects `ContainersReady`, `Ready`, and related conditions.
3. **EndpointSlice controller:** identifies Pods matching the Service selector and updates endpoints and conditions.
4. **Service dataplane:** kube-proxy or an alternative dataplane like eBPF updates forwarding rules to eligible endpoints.
5. **Ingress/Gateway (if present):** routes requests to the Service; the Service continues selecting endpoints according to current state.

Services do not send HTTP health checks directly to each Pod. Services rely on endpoints and readiness conditions published by Kubernetes. CNI provides Pod network connectivity; readiness and EndpointSlices determine which Pods are considered ready endpoints for a Service.

### EndpointSlices reflect endpoint state

EndpointSlices have common conditions:

| Condition | Meaning |
| --- | --- |
| `ready` | Endpoint can receive normal traffic. This is a convenience state, typically corresponding to an endpoint that is serving and not terminating |
| `serving` | Whether the endpoint is serving; useful when an endpoint is in the terminating process |
| `terminating` | Endpoint is terminating its lifecycle |

When a Pod is unready, `ready` is normally false. When a Pod is deleted, the endpoint can be marked `terminating=true` and `ready=false`; the `serving` condition helps the dataplane or clients recognize whether the endpoint is still serving during termination.

You can observe this with commands:

```bash
kubectl get pods -l app=orders -o wide
kubectl get endpointslices -l kubernetes.io/service-name=orders -o yaml
```

EndpointSlices can contain multiple endpoints and be split across multiple objects when the backend group is large. Inspect all EndpointSlices matching the Service label rather than reading only one object.

## 3. Readiness Probe

`readinessProbe` resides in the container configuration of the Pod spec. Kubelet periodically runs the probe to decide whether the container is ready to accept traffic.

Kubernetes supports common probe types:

| Probe type | Check mechanism | When appropriate |
| --- | --- | --- |
| HTTP GET | Sends an HTTP request to a path and port on the container | Applications with health endpoints like `/readyz` |
| TCP socket | Attempts to open a TCP connection to a port | Applications without an HTTP health endpoint but with a listening port |
| Exec | Runs a command inside the container; exit code `0` is success | Need to check an internal condition with a lightweight command |
| gRPC | Calls the gRPC Health Checking Protocol | Applications exposing a compatible health service |

### Deployment example with a readiness probe

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: api
          image: example.com/commerce/orders:1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
              scheme: HTTP
            initialDelaySeconds: 3
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
```

The `/readyz` endpoint must be implemented by the application. It should return a success HTTP code when the instance can serve and an error code when the instance needs to pause accepting requests. The example uses `successThreshold: 2` to require two consecutive passing checks before marking it ready again, helping reduce rapid readiness toggling.

`initialDelaySeconds` delays the first probe; `periodSeconds` sets the interval; `timeoutSeconds` caps the wait duration; `failureThreshold` is the consecutive failures before transitioning to unready. `successThreshold` is the consecutive successes to restore status; readiness probes can set values greater than one.

If no readiness probe is declared, the container is considered ready while it is running and no other readiness conditions block the Pod. For applications with an initialization phase or external dependencies, this default can allow traffic to arrive too early.

### Choosing readiness endpoint contents

A readiness endpoint should check conditions that truly determine request-handling capability, such as:

- The HTTP server has bound its port and completed initialization.
- Core routes and components have been registered.
- Required caches or datasets are ready.
- Required dependencies are reachable if requests cannot be processed when those dependencies are down.
- Internal queues or concurrency limits still have capacity to accept more work.

Do not turn readiness into an overly deep integration check calling multiple services every few seconds. If every Pod checks the same failing dependency, all Pods may go NotReady together, stripping the service of all endpoints even if a subset of requests could still be handled. Distinguish required dependencies from optional ones and avoid generating heavy check load on dependent systems.

The readiness endpoint should be lightweight, have stable response times, and not require external client authentication. Do not return internal details, passwords, tokens, or infrastructure info in the health response body.

## 4. Distinguishing Readiness, Liveness, and Startup Probes

The three probes serve different purposes. Misusing a probe can turn a transient dependency error into a restart loop or let a Pod receive requests before it is ready.

| Probe | Question | On failure | Impact on traffic |
| --- | --- | --- | --- |
| Readiness | Can the instance accept requests? | Container becomes NotReady; Pod can transition to Ready=False | Endpoint is excluded from normal Service selection |
| Liveness | Is the process still operating properly and able to self-recover? | Kubelet terminates container; restart policy decides restarting | Container may stop serving during restart |
| Startup | Has the application finished its startup phase? | Kubelet terminates container if failure threshold is exceeded | Readiness/liveness do not run until startup probe succeeds |

A configuration can use all three:

```yaml
containers:
  - name: api
    image: example.com/commerce/orders:1.0
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /startupz
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 30
    readinessProbe:
      httpGet:
        path: /readyz
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 2
      successThreshold: 2
    livenessProbe:
      httpGet:
        path: /livez
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
```

The startup probe gives the application up to roughly 150 seconds per the check schedule in the example before startup is considered failed; actual time also depends on probe execution timing and timeouts. While startup has not yet succeeded, kubelet does not run readiness and liveness probes. Once startup succeeds, the remaining two probes begin operating as configured.

Liveness should check internal state where, upon failure, restarting is likely to restore the process—such as a hung event loop or deadlock. If liveness depends directly on a database or external API, a dependency outage can make all Pods restart continuously, increasing load and prolonging the incident.

### Readiness does not restart containers

If `/readyz` returns an error while `/livez` still succeeds, kubelet marks the container NotReady but keeps the process running. Once the dependency recovers and the readiness probe succeeds enough times, the Pod can return to Ready and its endpoint is restored to the Service.

If liveness fails past `failureThreshold`, kubelet terminates the container. For Deployments, StatefulSets, and DaemonSets, Pod templates use `restartPolicy: Always`, so kubelet restarts the container within the same Pod. The Pod UID may remain unchanged across this container restart.

## 5. How to Configure Probe Thresholds and Timings

Parameters should be chosen according to initialization time and application characteristics:

| Field | Meaning | Considerations |
| --- | --- | --- |
| `initialDelaySeconds` | Wait before running the first probe | Use when there is no startup probe and the app needs startup time; avoid setting too long if readiness must detect errors early |
| `periodSeconds` | Interval between probes | Short periods detect faster but generate more requests/commands |
| `timeoutSeconds` | Maximum time for a single probe | Must exceed normal endpoint latency yet stay short enough to catch hangs |
| `failureThreshold` | Consecutive failures before probe fails | Raise threshold to reduce false positives from jitter; trade-off is slower detection |
| `successThreshold` | Consecutive successes to recover | Readiness can use it to prevent endpoint oscillation; liveness/startup require value 1 |
| `terminationGracePeriodSeconds` | Container termination wait time on liveness/startup probe failure or Pod stop, depending on configuration | Gives the application a chance to close connections and finish tasks |

Common probe defaults are `periodSeconds: 10`, `timeoutSeconds: 1`, `failureThreshold: 3`, `successThreshold: 1`, and `initialDelaySeconds: 0`. Explicitly declare suitable values rather than relying on defaults for every application.

Overly sensitive probes can mark a Pod NotReady from one brief slowdown; overly loose probes can keep routing traffic to a broken instance. Measure health endpoint latency under load, test under slow dependencies, and verify behavior when nodes are busy.

## 6. Pod Ready, Readiness Gates, and Deployment Availability

Pods have distinct conditions. `ContainersReady` indicates whether containers in the Pod are ready; `Ready` reflects whether the Pod is eligible to be considered ready. Pod Ready typically requires containers to be ready and all conditions in `readinessGates` to be true.

### Readiness gates

`readinessGates` allows adding conditions managed by external controllers. For example, a system needing to wait for a sidecar proxy to be configured or needing confirmation of registration in an external discovery system outside the cluster can use a custom condition.

```yaml
spec:
  readinessGates:
    - conditionType: "network.example.com/ready"
  containers:
    - name: app
      image: example.com/apps/app:1.0
      readinessProbe:
        httpGet:
          path: /readyz
          port: 8080
```

The controller is responsible for updating the `network.example.com/ready` condition on Pod status. Until that condition is set to true, the Pod remains unready even when the container's readiness probe succeeds. Do not declare a readiness gate if no controller or component will update that condition.

### minReadySeconds differs from readiness probes

Deployments have `minReadySeconds` to require a Pod to stay Ready continuously for a period before counting as Available. This field affects rollout progress evaluation and Deployment availability; it does not replace a readiness probe and does not directly delay the endpoint from being marked ready.

If a Pod becomes Ready immediately after one passing probe yet the application commonly errors again a few seconds later, `minReadySeconds` helps prevent the Deployment from marking the replica Available too soon. However, Services still rely on readiness/EndpointSlices for endpoint selection.

## 7. Services and EndpointSlices Exclude Unready Pods

Services select Pods using selectors. The EndpointSlice controller watches those Pods and publishes endpoints along with status. When Pod Ready=False, the endpoint is normally marked `ready: false`.

Example Service pointing to three replicas:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
spec:
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Suppose three Pods `orders-a`, `orders-b`, `orders-c` all match the selector. If `orders-b` fails readiness:

| Pod | Pod Ready | EndpointSlice ready | Selected by Service for new connections? |
| --- | --- | --- | --- |
| `orders-a` | True | True | Yes |
| `orders-b` | False | False | Not under normal behavior |
| `orders-c` | True | True | Yes |

When `orders-b` recovers readiness, EndpointSlice is updated and the dataplane can return the endpoint to the backend pool. Updates incur latency because kubelet, API server, EndpointSlice controller, and dataplane must synchronize state.

### publishNotReadyAddresses

A Service with `publishNotReadyAddresses: true` requests publishing endpoints even when Pods are unready. This setting can be useful for discovering StatefulSet members that need to see each other during initialization. It alters normal endpoint readiness semantics; do not enable it on Services handling end-user requests without understanding the implications.

### Direct access to Pod IP

Readiness removes endpoints from normal Service flows. If clients call Pod IPs directly, use host networking, or rely on another discovery mechanism that ignores EndpointSlice readiness, requests can still reach an unready Pod. Applications should therefore use Services/Gateways or discovery mechanisms that respect readiness state unless there is a clear reason to access Pods directly.

## 8. Readiness During Rollouts

When a Deployment updates its Pod template, the controller creates a new ReplicaSet and replaces replicas according to `strategy`. Readiness tells the Deployment whether new Pods can serve yet.

Example rolling update strategy:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 4
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: api
          image: example.com/commerce/orders:2.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
```

The Deployment can create at most one extra Pod above desired replicas (`maxSurge: 1`) and allow at most one replica unavailable during the update (`maxUnavailable: 1`). An unready new Pod does not count as an available replica; the controller waits for readiness before continuing replacements per the strategy.

If the readiness endpoint is misconfigured or the application never reports ready, the rollout can stall. `progressDeadlineSeconds` sets how long the Deployment waits for progress before reporting condition `ProgressDeadlineExceeded`; it does not automatically roll back the revision.

Readiness protects traffic during rollouts, while `maxSurge`, `maxUnavailable`, `minReadySeconds`, and `progressDeadlineSeconds` govern how the Deployment proceeds and evaluates updates.

## 9. Stopping Traffic and Graceful Shutdown

When a Pod is deleted or replaced, Kubernetes starts termination. EndpointSlice updates endpoint status so the Service stops choosing the terminating Pod for new traffic. Kubelet runs any `preStop` hook if defined, sends `SIGTERM`, and waits up to `terminationGracePeriodSeconds`; after the deadline, remaining running processes can be forcefully killed.

Applications need to coordinate readiness and shutdown:

1. When receiving a signal to begin draining, the application flips readiness status to false so it stops receiving new requests.
2. EndpointSlices and the dataplane need time to update; the application can continue finishing in-flight requests.
3. The application stops accepting new connections, closes listeners, or reports draining status as designed.
4. Upon receiving `SIGTERM`, the application closes connection pools, flushes data, and finishes running tasks within the grace period.
5. If the deadline expires, kubelet may send `SIGKILL`.

The `preStop` hook executes within the grace period and does not automatically extend that deadline. If the hook instructs the application to drain, account for hook runtime, endpoint propagation, and request completion time within the same termination budget.

Readiness does not close existing TCP connections. It primarily affects endpoint selection for new connections. HTTP keep-alive, WebSockets, gRPC streams, or long-lived connections can remain open; the application or proxy needs an appropriate drain policy to close them cleanly.

Do not add a fixed `sleep` to every Pod as the sole drain mechanism. Endpoint propagation times vary by cluster and dataplane. Measure in practice, use application readiness/shutdown signals, and set an appropriate grace period.

## 10. Readiness, Autoscaling, and Serving Capacity

Readiness and autoscaling are related but do not replace each other:

- Readiness removes Pods unable to accept requests from the endpoint pool.
- Horizontal Pod Autoscaler (HPA) adjusts replica counts based on metrics and scaling policies.
- Scheduler finds suitable nodes for new Pods.
- Cluster Autoscaler or node provisioning mechanisms can add capacity when the cluster lacks room, if installed and configured.

If a shared dependency fails and makes every Pod NotReady, HPA scaling up replicas may fail to solve the root cause while adding more connections to the overloaded dependency. Identify metrics reflecting real load and cap retries to avoid amplifying incidents.

Readiness can also affect HPA average metrics when metrics are computed over Pods reporting data. Check the metric adapter, Pod status, and how HPA handles missing metrics before assuming NotReady will automatically trigger scale-up.

## 11. Common Mistakes When Writing Readiness Checks

- **Using the same endpoint for readiness and liveness:** if the endpoint checks external dependencies, a dependency failure can trigger mass container restarts. Separate serving criteria from process-liveness criteria.
- **Readiness always returning 200 as soon as the port opens:** Pods can receive traffic before initializing data or required dependencies.
- **Readiness checking too many services:** probes can create check load and make all replicas NotReady together when a shared system fails.
- **Probes running too frequently or with overly short timeouts:** busy nodes or minor network latency can cause flapping.
- **Ignoring other containers in the Pod:** an unready sidecar can leave the Pod unready even when the main application container is healthy.
- **Using overly heavy `exec` probes:** commands spawning processes or scanning the filesystem repeatedly can consume CPU and overload nodes.
- **Forgetting the Service selector:** a Ready Pod that does not match the selector will not become an endpoint of the Service.
- **Enabling `publishNotReadyAddresses` on user-facing Services:** can publish unready Pods and bypass normal endpoint exclusion.
- **Assuming readiness closes open connections:** existing connections can persist; graceful shutdown or connection draining is required.
- **Assuming `minReadySeconds` replaces readiness probes:** this field only governs how Deployment computes Available; it does not check container health.

## 12. Diagnosing When a Pod Is Unready or Still Receiving Traffic

When a Pod is NotReady yet still receives requests, or a Pod is Ready yet receives no traffic, trace state from probes through EndpointSlices to the dataplane.

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Pod `Running` but `0/1 Ready` | Readiness probe failed, container not ready, or readiness gate not true | `kubectl describe pod`; inspect probes, `ContainersReady`, `Ready`, and custom conditions |
| Pod Ready=False with no probe errors | Readiness gate or another container in the Pod is unready | Inspect all container statuses and `spec.readinessGates` |
| NotReady Pod still receives requests via Service | Client calling Pod IP directly, `publishNotReadyAddresses`, endpoint/dataplane out of sync, or client reusing old connection | Inspect EndpointSlice conditions, Service spec, routes, and connection reuse |
| Pod Ready but Service has no endpoints | Labels do not match selector, wrong namespace, or EndpointSlice not yet updated | `kubectl describe service`; check Pod labels and EndpointSlices |
| EndpointSlice ready=false despite Pod looking healthy | Pod condition not true, sidecar unready, or missing readiness gate | `kubectl get pod -o yaml`; inspect `conditions` and container statuses |
| Rollout stuck on new revision | New Pod not Ready, image/config error, or wrong probe endpoint | `kubectl rollout status`; `kubectl describe deployment`; inspect Pod events/logs |
| Pod toggling Ready/NotReady repeatedly | Probe flapping, timeout too short, overloaded app, or unstable dependency | Inspect probe events, endpoint latency, resource pressure, and application logs |
| Pod restarted when only external dependency failed | Liveness probe improperly checking dependency | Decouple readiness from liveness and check restart cause |
| Pod terminated before finishing requests | Grace period too short, shutdown handler not draining, or `preStop` taking too long | Check termination events, SIGTERM handling, and request processing time |

Common commands:

```bash
# View readiness status and restart counts
kubectl get pods -l app=orders -o wide

# View probe failures, conditions, and events
kubectl describe pod <pod-name>

# View detailed Pod conditions
kubectl get pod <pod-name> -o jsonpath='{.status.conditions}'

# Check Service selector and endpoints
kubectl describe service orders
kubectl get endpointslices -l kubernetes.io/service-name=orders -o yaml

# Check rollout
kubectl rollout status deployment/orders
kubectl describe deployment orders

# View application logs and previous container logs if restarted
kubectl logs <pod-name> -c api
kubectl logs <pod-name> -c api --previous
```

If an endpoint is marked NotReady while clients still receive traffic, check whether clients call via the Service or Pod IP, whether the Service enables `publishNotReadyAddresses`, and whether the dataplane has received EndpointSlice updates. Also distinguish new requests from connections established before readiness turned false.

## 13. Common Misconceptions

- **Pod Running means it can receive traffic:** false. A Pod can be Running with Ready=False.
- **Readiness failure restarts the container:** false. Readiness removes the endpoint from traffic; liveness or startup probes are what cause kubelet to terminate containers.
- **Services check Pod HTTP health themselves:** false. Kubelet runs probes, and Pod conditions and EndpointSlices propagate status to the dataplane.
- **Pod Ready=True always means every dependency is healthy:** false. That depends on readiness logic defined by the application and readiness gates.
- **Readiness blocks all connections to the Pod:** false. It affects Service endpoint selection; direct Pod IP access or open connections can still work.
- **Readiness turning false updates every node instantaneously:** false. Status propagates through the API, EndpointSlice controller, and dataplane; there is propagation delay.
- **Liveness should check the database to tell if the app can serve:** usually inappropriate. A dependency outage can cause all containers to restart and worsen the incident.
- **`minReadySeconds` is the wait time before a Service sends traffic:** false. It affects Deployment availability, not endpoint readiness.
- **`publishNotReadyAddresses` is just a harmless DNS option:** false. It alters how unready endpoints are published and should be used strictly for valid discovery needs.

## Self-Check

**Scenario 1:** A Pod is in `Running` state but `0/1 Ready`. Readiness probe `/readyz` returns HTTP 503 because the application has not finished loading its cache. Will the Pod be restarted? How does the Service handle that endpoint?

**Scenario 2:** An API cannot reach its database for 30 seconds. If both readiness and liveness check the database, what can happen? How should the two endpoints be separated?

**Scenario 3:** EndpointSlice for Service `orders` shows an endpoint with `ready=false`, yet a client still receives responses from that Pod. List the possibilities to inspect.

**Scenario 4:** A Deployment updates to a new version, but the rollout makes no progress because new Pods are not Ready. Which fields and statuses help diagnose this?

**Scenario 5:** When a Pod is deleted, the application needs to finish in-flight requests before stopping. Why is readiness alone insufficient and which mechanisms must coordinate?

Suggested answers:

1. The Pod is not restarted solely for readiness failure. The Pod has Ready=False and its endpoint is typically marked ready=false so the Service stops selecting it for new connections; the container keeps running to finish initialization.
2. Readiness failure removes the Pod from traffic; liveness failure as well can cause kubelet to restart containers en masse even though the cause is the database. Readiness should check ability to accept requests; liveness should check internal process state capable of self-recovery.
3. The client may be calling the Pod IP directly, the Service may have `publishNotReadyAddresses` enabled, the dataplane may not have synced EndpointSlice changes yet, or the client may be reusing a previously opened TCP/HTTP connection. Inspect Service, EndpointSlices, dataplane, and request path.
4. Inspect `kubectl describe deployment`, the new ReplicaSet, Pod events, readiness probe path/port, `failureThreshold`, `timeoutSeconds`, container logs, `minReadySeconds`, `maxSurge`, `maxUnavailable`, and `progressDeadlineSeconds`.
5. Readiness only prevents endpoint selection for new connections; it does not close existing connections. The application needs to enter draining, handle `SIGTERM`, use `preStop` when appropriate, and set `terminationGracePeriodSeconds` long enough for requests to complete.

Readiness is the signal Kubernetes uses to admit capable replicas into a Service and temporarily remove replicas unable to serve. For stable behavior, design health endpoints to match their purpose, distinguish readiness from liveness/startup, observe EndpointSlices, and coordinate graceful shutdown so in-flight requests are not disrupted.
