# Draining Replicas from Traffic When Unready or Terminating

## Why Control Traffic Readiness State?

A workload can have multiple Pods serving a single Service. When a Pod has just started, encounters a transient error, or is about to terminate, the system must stop sending new requests to that Pod at the right time. If a Pod receives traffic before the application is ready, clients can experience connection or processing errors. If a Pod is stopped while still receiving new requests, in-flight requests may be cut off mid-execution.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, workload orchestration does not stop at creating the desired number of replicas. The cluster must also know which replicas can accept traffic and coordinate removing a replica from the Service when it can no longer serve. Kubernetes uses readiness probes, Pod status, EndpointSlices, and the Pod termination lifecycle to achieve this.

Core concepts:

- **Readiness probe:** checks whether a container is ready to accept requests.
- **Pod readiness:** the aggregate readiness status of a Pod, which can include conditions added by readiness gates.
- **EndpointSlice:** the list of endpoints a Service can use, along with conditions such as `ready`, `serving`, and `terminating`.
- **Graceful termination:** the process of giving an application time to stop accepting new requests and finish in-flight requests before the process exits.
- **Connection draining:** the process of stopping new connections or requests from being distributed to an endpoint while allowing existing connections to finish within an allowed limit.

Readiness and liveness answer two different questions. Readiness decides whether a Pod should receive traffic; liveness detects whether a container needs to be restarted. An application can still be alive while temporarily unready to serve.

## 1. Pod Ready and the Service Endpoint Set

A Service normally selects Pods using a label selector. The EndpointSlice controller watches matching Pods and creates or updates EndpointSlices to describe backend addresses. A Service data plane such as kube-proxy or an alternative uses the Service and its EndpointSlices to forward traffic.

When a Pod is ready, its corresponding endpoint can be marked Ready. When a Pod is not ready, the endpoint is no longer treated as a ready endpoint for normal traffic. Depending on update timing and implementation, the endpoint may still appear in the EndpointSlice with `ready: false`; this differs from removing the endpoint from the list entirely.

High-level flow:

~~~mermaid
flowchart TD
    P[Pod is created] --> S[Container starts]
    S --> R[Readiness probe and readiness gates]
    R --> Q{Pod Ready?}
    Q -- No --> U[Endpoint unready for Service traffic]
    U --> R
    Q -- Yes --> E[EndpointSlice marks endpoint Ready]
    E --> D[Service data plane can select endpoint]
    D --> F{Readiness or lifecycle changes?}
    F -- Not yet --> D
    F -- Yes --> U
~~~

Pod Ready does not guarantee the application will successfully process every request. Readiness is an operational signal defined by probe designers and readiness gates. Probes should genuinely test the application's ability to accept requests rather than merely checking that a process exists.

## 2. Readiness Probe: Receiving Traffic Only When Ready

Readiness probes are declared per container. Kubelet executes probes periodically and updates container and Pod status. When a readiness probe fails consecutively beyond the configured threshold, the container is marked unready; the Pod can transition to `Ready=false` and its endpoints are no longer selected as ready backends for normal Service traffic.

Common probe types:

| Probe type | How it checks | Suitable example |
|---|---|---|
| HTTP | Sends an HTTP request to a container path and port | An API exposing `/ready` that returns a success status when able to serve |
| TCP | Attempts to open a TCP connection to a port | Services that only need to confirm the listening socket is open |
| Exec | Runs a command inside the container and checks the exit code | Applications with an internal CLI/tool to inspect status |
| gRPC | Calls the gRPC Health Checking Protocol | Services implementing the standard gRPC health checking protocol |

A readiness probe can verify that the application has loaded configuration, finished initialization, opened its listener, and can serve requests. If a mandatory dependency causes all requests to fail, readiness may account for that dependency. However, do not turn readiness into an overly broad check across many external services: an outage of a non-essential dependency could pull every replica out of traffic at once.

### HTTP Readiness Probe Example

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: app
          image: example/catalog:v1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
              scheme: HTTP
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 1
~~~

In this example, the application needs to expose `/health/ready`. That endpoint should return success only when the instance can genuinely accept requests. If the application is loading data or in drain mode, the endpoint can return an unsuccessful status so the Pod is not selected for new traffic.

Key parameters:

- **initialDelaySeconds:** wait time before starting probes after container startup.
- **periodSeconds:** interval between probe attempts.
- **timeoutSeconds:** maximum wait time for a single probe attempt.
- **failureThreshold:** consecutive failures before the probe is considered failed.
- **successThreshold:** consecutive successes required to transition back to healthy. For readiness, this value can be 1 or greater.

Readiness probes should be fast enough to detect unserviceable instances without being overly sensitive to brief fluctuations. A timeout that is too low or a health endpoint performing heavy queries can mark a Pod `NotReady` even while the app processes normal requests fine.

## 3. Distinguishing Startup, Readiness, and Liveness

The three probes serve distinct purposes:

| Probe | Question | On failure |
|---|---|---|
| `startupProbe` | Has the application finished starting up? | Kubelet keeps retrying up to the threshold; exceeding it restarts the container |
| `readinessProbe` | Can the container accept traffic? | Container/Pod is marked unready; container is not restarted solely due to readiness failure |
| `livenessProbe` | Is the container still functioning properly or does it need a restart? | Kubelet restarts the container after consecutive failures exceed the threshold |

A startup probe is helpful for slow-starting applications. When `startupProbe` is configured, kubelet holds off running liveness and readiness probes until the startup probe succeeds. This prevents a liveness probe from mistakenly treating a slow-starting app as hung.

Example:

~~~yaml
containers:
  - name: app
    image: example/app:v1
    startupProbe:
      httpGet:
        path: /health/startup
        port: 8080
      periodSeconds: 5
      failureThreshold: 30
    readinessProbe:
      httpGet:
        path: /health/ready
        port: 8080
      periodSeconds: 5
      failureThreshold: 2
    livenessProbe:
      httpGet:
        path: /health/live
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
~~~

Readiness failure does not mean the container should restart. For instance, an application pausing intake to finish an internal refresh may still be healthy and need no restart. Using liveness to check an external dependency can trigger cascading container restarts across replicas when that dependency fails, making the outage worse.

## 4. Readiness Gates and Pod Readiness Conditions

Pod readiness does not depend solely on container readiness probes. A Pod can also declare **readinessGates** to require extra conditions updated by a controller or external component via Pod conditions.

For example, a system might mark a Pod Ready only after:

- Containers have passed their readiness probes.
- A sidecar proxy has finished configuring.
- A controller has finished registering the endpoint with the network or load balancer.
- An out-of-container data preparation step has completed.

A readiness gate specifies a `conditionType` that must be `True` on the Pod:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: app-with-gate
spec:
  readinessGates:
    - conditionType: networking.example.com/ready
  containers:
    - name: app
      image: example/app:v1
      readinessProbe:
        httpGet:
          path: /health/ready
          port: 8080
~~~

In this example, the `networking.example.com/ready` condition must be updated on the Pod status by a responsible controller. If the condition does not exist or is not `True`, the Pod is not considered Ready even if its containers pass their readiness probes.

Readiness gates must be designed together with the controller updating the condition. If the controller is down or unable to update status, Pods can remain `NotReady` indefinitely. Ensure observability, timeouts, and operational procedures for cases where external conditions are not updated.

## 5. How EndpointSlice Represents Unready and Terminating Endpoints

EndpointSlice is the API describing a Service's endpoints. Each endpoint can carry conditions helping the data plane and controllers understand serving state.

Three key conditions:

| Condition | Meaning |
|---|---|
| `ready` | Endpoint can receive normal traffic |
| `serving` | Endpoint is currently serving, independent of whether it is terminating |
| `terminating` | Pod/endpoint is in the process of terminating |

In principle, a terminating endpoint is not considered Ready for normal traffic. The `serving` condition can remain `true` during part of termination if the application is still serving existing connections. This lets certain data planes recognize that an endpoint is shutting down yet still capable of serving during draining.

Kubernetes versions and data plane implementations may differ in how they use these conditions. `kube-proxy` may use `serving`/`terminating` endpoints as a fallback when no non-terminating ready endpoints remain. Therefore, do not interpret `ready=false` as an absolute guarantee that all new packets immediately stop reaching that endpoint cluster-wide.

### publishNotReadyAddresses

A Service can set `publishNotReadyAddresses` to advertise unready endpoints for discovery purposes. This mechanism is often useful with headless Services and StatefulSets when members need to discover one another during initialization, even before they are ready for application traffic.

This is an explicit exception to understand clearly. Do not enable `publishNotReadyAddresses` on standard load-balanced Services if the goal is to exclude unready Pods from traffic. On such Services, advertising unready endpoints can cause clients to discover and connect to Pods that are still initializing.

You can inspect EndpointSlices with:

~~~bash
kubectl get endpointslices -n <namespace>
kubectl describe endpointslice <endpoint-slice-name> -n <namespace>
kubectl get endpointslices -n <namespace> -o yaml
~~~

When inspecting, check the `service-name` label, endpoint addresses, ports, and `ready`/`serving`/`terminating` conditions. If a Service has no selector, endpoints may be managed manually or by another controller; do not assume EndpointSlices are always generated by a Service selector.

## 6. Pod Deletion: From Terminating to Container Exit

When an operator deletes a Pod or a controller replaces it, the API server records the deletion request and the Pod enters termination. The Pod receives a `deletionTimestamp` and appears with status `Terminating` in inspection tools.

General termination sequence:

1. The API server records `deletionTimestamp` and the grace period duration.
2. The EndpointSlice controller observes the terminating Pod and updates endpoint status; the endpoint is no longer treated as normally Ready.
3. Kubelet on the node starts container termination.
4. If a `preStop` lifecycle hook is defined, kubelet runs the hook before sending the process termination signal.
5. Kubelet instructs the container runtime to send `SIGTERM` to the container process.
6. The application has time to handle shutdown and finish in-flight requests.
7. Once the grace period expires, remaining processes can be terminated with `SIGKILL`; the runtime cleans up containers and the Pod.

~~~mermaid
sequenceDiagram
    participant API as API server
    participant ES as EndpointSlice controller
    participant K as Kubelet
    participant APP as Application in Pod
    participant DP as Service data plane
    API->>API: Record deletionTimestamp and grace period
    API-->>ES: Pod is terminating
    ES->>ES: Update endpoint conditions
    ES-->>DP: Endpoint no longer normally Ready
    API-->>K: Pod must terminate
    K->>APP: Run preStop if configured
    K->>APP: Send SIGTERM after preStop
    APP->>APP: Stop new requests, drain in-flight requests
    APP-->>K: Process exits
    K->>K: Runtime cleans up container
~~~

Updating EndpointSlices and stopping the process happen asynchronously. Marking an endpoint terminating and kubelet starting hooks do not create a strict synchronous barrier across all nodes, proxies, or load balancers. Applications must tolerate a brief window where new requests may still arrive at a draining endpoint.

## 7. Grace Period and preStop Lifecycle Hook

The `terminationGracePeriodSeconds` field in a Pod spec defines the maximum time allowed for orderly Pod termination. The default is typically 30 seconds if not specified.

Kubelet executes any `preStop` hook before sending the termination signal to the container process. Hook execution time counts toward the termination grace period. If the hook and application shutdown take longer than this duration, the container may be forcefully killed.

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: example/api:v1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: http
                scheme: HTTP
~~~

This example assumes the application implements an `/internal/drain` endpoint. When invoked, that endpoint should switch the instance into drain mode: the readiness endpoint begins returning unready, the application stops accepting new work according to its policy, and it waits for in-flight requests to finish or reach a configured limit. The hook must complete before kubelet sends `SIGTERM`.

`preStop` does not automatically cause all external load balancers to stop sending traffic immediately. The EndpointSlice controller, kube-proxy, Ingress controller, and external load balancer can update at different times. If propagation time is needed, the application's drain endpoint can wait for a tested duration. That wait time must fit within the grace period.

Do not use `preStop` solely to `sleep` for an arbitrary interval without application-level draining. Sleeping can buy time for endpoint propagation, but it does not guarantee existing connections finish or that the application stops accepting new requests cleanly.

## 8. Applications Must Handle SIGTERM and In-Flight Requests

Kubernetes can signal Pod termination, yet the application must perform most of the graceful shutdown work:

- Stop accepting new connections or reject new requests according to the protocol and application policy.
- Allow in-flight requests to finish within a bounded time.
- Stop polling new messages from queues or consumer groups for background worker workloads.
- Flush required data, logs, or state.
- Close connection pools and external resources.
- Exit before the grace period expires.

For HTTP servers, a common implementation on receiving `SIGTERM` is switching the server to draining mode, closing the listener to reject new connections while keeping in-flight requests alive until completion or timeout. For queue workers, the application can stop polling new messages, finish the current message, and ack or return it to the queue per system semantics.

If the application ignores `SIGTERM`, the process may exit abruptly or keep running until killed by `SIGKILL`. Inspect the runtime, entrypoint, and PID 1 behavior inside the container; a shell wrapper that fails to forward signals properly can prevent the application process from ever receiving `SIGTERM`.

### Shutdown Coordination Order

A typical draining workflow follows these steps:

1. Mark the instance no longer ready to receive new traffic.
2. Wait for EndpointSlice and relevant data plane updates to propagate within the designed window.
3. Stop accepting new connections/requests in the application.
4. Wait for in-flight requests to complete or reach the drain timeout.
5. Close dependencies and exit the process.

In Kubernetes, endpoint updates and termination startup can happen concurrently rather than in a strictly synchronous sequence. Therefore, applications still need to tolerate a few incoming requests during the transition window. Readiness and endpoint removal reduce the likelihood of new traffic; graceful shutdown protects requests already started.

## 9. Rolling Updates and Replica Replacement

A Deployment executes a rollout when its Pod template changes. With the `RollingUpdate` strategy, the controller creates new replicas and scales down old replicas according to `maxSurge` and `maxUnavailable`.

- **maxSurge:** the number of Pods above `desired` replicas that may be created during a rollout.
- **maxUnavailable:** the maximum number of Pods allowed to be unavailable during a rollout.

Readiness directly governs rollout progress. Unready new Pods are not counted as ready replicas; the Deployment controller can wait for new Pods to pass readiness before scaling down additional old Pods, depending on strategy and rollout state. `minReadySeconds` can require a Pod to stay Ready for a duration before being considered available.

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 4
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example/web:v2
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
~~~

With `maxUnavailable` set to `0`, the controller attempts to preserve available replica count during the rollout by creating new Pods before removing old ones. If new Pods never become Ready, the rollout stalls. In that situation, inspect readiness probes, Pod events, images, application configuration, and node resources.

## 10. PodDisruptionBudget Does Not Replace Readiness or Draining

A `PodDisruptionBudget` (PDB) caps how many Pods can be unavailable during certain voluntary disruptions, such as node draining. PDBs protect workload availability during controlled maintenance operations.

A PDB does not:

- Check whether the application is ready to accept requests.
- Replace readiness probes.
- Directly control Service endpoints.
- Guarantee zero disruption during sudden node or application failures.
- Replace application `SIGTERM` handling and request draining.

Readiness governs whether a Pod receives traffic. PDB governs the voluntary disruption budget during evictions. The two mechanisms complement each other but solve different problems.

## 11. Inspecting Readiness Status and Draining Behavior

When a Pod receives no traffic or keeps receiving traffic while stopping, inspect from Pod conditions to EndpointSlices and the application.

~~~bash
# View Pod status, node, and IP
kubectl get pods -n <namespace> -o wide

# View probes, conditions, events, and Pod lifecycle
kubectl describe pod <pod-name> -n <namespace>

# View Service selector and ports
kubectl describe service <service-name> -n <namespace>

# Check endpoint conditions
kubectl get endpointslices -n <namespace> -o yaml

# Monitor rollout progress
kubectl rollout status deployment/<deployment-name> -n <namespace>

# View application logs during shutdown
kubectl logs <pod-name> -n <namespace> --since=10m
~~~

Common symptoms:

| Symptom | Possible cause | What to check |
|---|---|---|
| Pod Running but `Ready=false` | Readiness probe failing or readiness gate not `True` | Probe path/port, app logs, Pod conditions, and gate-updating controller |
| New Pod not added to Ready Service endpoints | Label selector mismatch or Pod not Ready | Service selector, Pod labels, and EndpointSlice conditions |
| Pod stuck Terminating for a long time | `preStop` hook unfinished, app not exiting, or slow volume/network cleanup | Pod events, hooks, termination grace period, and kubelet/runtime logs |
| New requests still reach Terminating Pod | Incomplete propagation, client keeping connections open, data plane/LB semantics | EndpointSlice conditions, connection reuse, ingress/LB health checks, and app draining |
| In-flight requests dropped during rollout | Grace period too short or app not draining properly | `SIGTERM` handling, request timeouts, `preStop`, and `terminationGracePeriodSeconds` |
| Rollout stalled because new Pods not Available | Readiness probe failing or `minReadySeconds` not yet reached | Deployment conditions, ReplicaSet, Pod events, and readiness |
| All replicas NotReady simultaneously | Probe shares a failing dependency or probe config is wrong | Inspect health endpoint, dependencies, and probe thresholds; recover safely in order |

Do not fix issues by deleting a readiness probe just to force a Pod Ready. That can route traffic to an instance unable to serve. Instead, fix the health check condition or underlying application error causing the probe to fail.

## 12. Deliberate Readiness and Graceful Shutdown Design

A sound configuration balances failure detection speed, propagation time, and request completion time.

### What Should a Readiness Endpoint Check?

- The application has finished initializing and opened its listener.
- Essential configuration has been loaded.
- The instance is not in drain or shutdown mode.
- Dependencies strictly required to handle requests are operational.
- Queue consumers or workers are ready to accept new work if it is a background workload.

Do not include optional dependencies in readiness. If an analytics service or non-essential API fails, every replica could be marked `NotReady` even while core functionality still works.

### Timings Must Be Budgeted Together

`terminationGracePeriodSeconds` must be large enough for:

- The `preStop` hook.
- Endpoint and data plane update propagation time.
- Stopping acceptance of new requests.
- Draining in-flight requests.
- Closing connections and resources.

These phases can overlap partially. When designing, measure actual behavior under load and set reasonable limits. If the grace period is too short, kubelet may forcibly kill the process before requests finish. If it is too long, nodes may hold resources for terminating Pods longer than necessary.

### Avoiding Pulling All Replicas at Once

Overly sensitive readiness probes, a shared failing dependency, or a bad configuration rollout can mark many Pods `NotReady` simultaneously. When zero Ready endpoints remain, the Service has no normal backends to serve traffic. Combine:

- Rollouts with appropriate `maxUnavailable`.
- Readiness probes with sensible timeouts and failure thresholds.
- `PodDisruptionBudget` for voluntary disruptions.
- Spreading replicas across nodes/zones to reduce shared failure domains.
- Monitoring Ready endpoint counts and request error rates.
- Rollback mechanisms when a rollout fails to progress.

A PDB does not prevent simultaneous outages caused by application bugs or node failures; it only governs voluntary evictions within the disruption API's scope.

## 13. Check Your Understanding

1. Does a failing readiness probe automatically restart a container? **No.** It marks the container/Pod unready and affects endpoint selection; `livenessProbe` triggers restarts on failure.
2. Can a Pod that is `Running` with `Ready=false` receive normal Service traffic? **The Pod is not treated as a normal Ready endpoint; verify EndpointSlice and exceptions such as `publishNotReadyAddresses`.**
3. Can an EndpointSlice still list a terminating endpoint? **Yes.** An endpoint can have `terminating=true` while `serving` reflects its ability to serve during termination; `ready` no longer indicates normal readiness.
4. Does `preStop` run after `SIGTERM`? **No.** Kubelet runs `preStop` before sending the termination signal to the container process.
5. Why do new requests occasionally still reach a `Terminating` Pod? **Endpoint and data plane updates are asynchronous; clients may reuse existing connections or load balancers may have their own update intervals.**
6. Does a PDB replace graceful shutdown? **No.** A PDB protects the voluntary disruption budget; applications must still handle `SIGTERM` and drain requests.

When a Pod is unready, readiness probes and readiness gates ensure it is marked ineligible for traffic. When a Pod is deleted, EndpointSlices update conditions and kubelet coordinates `preStop`, `SIGTERM`, and the grace period so the application exits cleanly. Endpoint removal is not instantaneous across all data planes, so applications must manage new connections and in-flight requests themselves. Combining readiness, rollouts, PDBs, and graceful shutdown minimizes errors during startup, replacement, and workload maintenance.
