# Designing Graceful Termination and Handling In-Flight Requests

## Why Must Applications Terminate Gracefully?

In Kubernetes, Pods can be terminated during Deployment rollouts, replica scale-downs, node drains, or manual workload deletions. When a Pod stops abruptly, in-flight requests can be severed, incomplete transactions can fail, and messages being processed can be lost or duplicated. A well-designed application must recognize when it is terminating, stop accepting new work, and finish active work within the allotted time limit.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, updating an application is not just creating new-version Pods. The system must also replace old Pods while keeping traffic flowing smoothly. Kubernetes provides termination signals and a grace window for processes to stop, but the application itself must implement graceful shutdown logic suited to its protocol and workload type.

Goals of a graceful termination process:

- Stop directing new requests to the Pod about to terminate.
- Give already-started requests or messages time to complete.
- Close connections, flush data, and release resources in order.
- Terminate the process before the termination grace period expires.
- Keep remaining replicas capable of serving load throughout a rollout or scale-down.

Graceful termination does not guarantee every request succeeds in all scenarios. Clients can still lose connections due to node failures, network partitions, or timeouts. Applications and clients still need timeouts, bounded retries, and idempotency mechanisms for operations that may be retried.

## 1. Events That Can Cause a Pod to Stop

A Pod can terminate for several reasons:

| Cause | Example | Initiating Component |
|---|---|---|
| Rolling update | Deployment changes image or Pod template | Deployment controller |
| Scale down | Reducing replicas or autoscaler shrinking workload | Deployment/ReplicaSet controller or autoscaler |
| Pod deletion | Operator runs `kubectl delete pod` | API request |
| Node drain | Node maintenance or replacement | Operator or automation |
| Eviction | Node out of resources or policy-based eviction | Kubelet or eviction manager |
| Job completion or termination | Batch workload finishes or is deleted | Job controller or API request |
| Node loss or severe failure | Server powers off abruptly or loses connectivity | Infrastructure or kubelet/node controller |

Graceful shutdown works when kubelet can still control containers and the runtime remains responsive. If a node loses power or suffers a kernel panic, the process never gets a chance to handle SIGTERM. Therefore, never rely on shutdown hooks as the sole protection for data; use transactions, checkpoints, replication, and retries at the application layer.

## 2. Pod Termination Lifecycle in Kubernetes

When the API server receives a Pod deletion request, the Pod is marked for termination and given a `deletionTimestamp`. The Pod typically shows `Terminating` status in `kubectl`. Kubelet on the node executes the container shutdown workflow according to the Pod's grace period.

General sequence:

1. API server records the deletion request and termination start timestamp.
2. Controllers observe the terminating Pod; the EndpointSlice controller updates the corresponding endpoint conditions.
3. Kubelet executes the `preStop` lifecycle hook if declared on the container.
4. Once `preStop` finishes, kubelet instructs the runtime to send a termination signal—typically SIGTERM—to the container's main process.
5. The application stops accepting new work, drains active requests, and closes resources.
6. If the process has not exited when the grace period expires, the runtime can force termination with SIGKILL.
7. Kubelet and the runtime clean up containers, the Pod sandbox, and associated resources.

~~~mermaid
sequenceDiagram
    participant API as API server
    participant ES as EndpointSlice controller
    participant K as Kubelet
    participant APP as Application
    participant RT as Container runtime
    API->>API: Record deletionTimestamp and grace period
    API-->>ES: Pod enters terminating
    ES->>ES: Update endpoint conditions
    API-->>K: Pod needs termination
    K->>APP: Run preStop if declared
    APP-->>K: preStop completes
    K->>RT: Request sending SIGTERM
    RT->>APP: SIGTERM to main process
    APP->>APP: Stop accepting new work and drain active work
    APP-->>RT: Process exits
    RT-->>K: Container stopped
~~~

These actions can occur concurrently across multiple components. Updating endpoints and kubelet running `preStop` do not form a cluster-wide synchronous transaction. Design the application to tolerate a transition window where some proxies or clients still know the old Pod's address.

## 3. EndpointSlice and Stopping New Traffic to a Pod

A Service selects backends via its selector or appropriately managed EndpointSlices. When a Pod begins terminating, the EndpointSlice controller updates endpoint conditions:

- `terminating=true` indicates the endpoint is in the process of terminating.
- `ready=false` indicates the endpoint is not considered ready for normal traffic.
- `serving` may remain `true` if the application continues serving during the termination phase.

A terminating endpoint is no longer a standard Ready endpoint. Some dataplanes can use terminating endpoints as a fallback when no other suitable endpoints remain; exact behavior depends on Kubernetes version and implementation. Hence, do not assume every proxy and load balancer stops sending traffic to the Pod at the exact same instant.

The EndpointSlice controller, kube-proxy or alternative dataplanes, ingress controllers, and external load balancers each have different observation/update cycles. Clients may also hold DNS caches, connection pools, or open TCP connections. Therefore, graceful shutdown needs two layers of protection:

1. Kubernetes and the dataplane stop selecting that Pod for new connections.
2. The application transitions itself into draining state, rejects or stops accepting new work, and protects in-flight requests.

Inspecting endpoints:

~~~bash
kubectl get endpointslices -n <namespace>
kubectl get endpointslices -n <namespace> -o yaml
kubectl describe service <service-name> -n <namespace>
~~~

When reading an EndpointSlice, check the endpoint addresses alongside `ready`, `serving`, and `terminating` conditions. Do not conclude an endpoint is still selected as a normal Ready backend merely because it still appears in the list.

## 4. terminationGracePeriodSeconds: The Shutdown Time Budget

The `terminationGracePeriodSeconds` field in the Pod specification defines the maximum time allowed for orderly Pod termination. The default is typically 30 seconds. Once this duration expires, still-running container processes can be forcibly killed.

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
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: example/api:v1
~~~

This budget must cover the entire process:

- `preStop` hook execution time.
- Time for endpoint and dataplane updates to propagate.
- Time for the application to stop accepting new requests.
- Time waiting for active requests or messages to complete.
- Time to close connections, flush data, and release resources.

`preStop` execution time counts inside the grace period, not as extra time added before the grace period starts. If `preStop` takes 15 seconds out of a 60-second budget, the application has roughly 45 seconds afterward to handle the signal and exit. Do not rely on the brief extra leeway kubelet may grant in some long-hook situations; design hooks to finish on time.

If the grace period is too short, the application can receive SIGKILL while requests are still in flight. If too long, nodes hold containers and resources longer than needed, stretching node drains and rollouts. Measure the longest request duration, flush time, and drain time under real load to choose an appropriate value.

## 5. How Do preStop Hooks and SIGTERM Coordinate?

`preStop` is a lifecycle hook executed by kubelet before sending the termination signal to the container process. A hook can call an HTTP endpoint, run a command inside the container, or perform an application-specific action.

Example calling an internal endpoint to start draining:

~~~yaml
lifecycle:
  preStop:
    httpGet:
      path: /internal/drain
      port: 8080
      scheme: HTTP
~~~

The `/internal/drain` endpoint is application-provided logic. When called, the application can:

- Set a draining flag so the readiness endpoint returns unready.
- Stop accepting new requests or messages per policy.
- Wait a bounded propagation buffer for proxies to update.
- Track in-flight request count and wait for completion.
- Return a response to the hook once the drain phase satisfies its criteria.

After the hook completes, kubelet sends SIGTERM. The application still must handle SIGTERM as the formal termination path, even if `preStop` already started draining. Avoid designs where both the hook and signal handler execute non-idempotent cleanup twice.

Another option is omitting `preStop`: the application receives SIGTERM, immediately switches readiness to false, stops accepting new work, and drains in-flight requests. This is simpler when the application has full control over shutdown. Either way, you must still account for asynchronous propagation of EndpointSlices and the dataplane.

### Do Not Use Sleep as a Substitute for Drain Logic

Some configurations use `preStop` sleep to wait for endpoint propagation. A delay can reduce race conditions, but does not ensure active connections finish nor cause the application to stop accepting new requests.

If a propagation buffer is needed, set its duration from observed ingress/load-balancer propagation times and pair it with an in-app draining flag. Keep buffers short, bounded, and within the grace period. Never use long sleeps as a replacement for readiness, endpoint updates, or SIGTERM handling.

## 6. Handling SIGTERM Properly Inside Containers

Kubelet asks the runtime to send the termination signal to the container's main process. On Linux, the default signal is typically SIGTERM. Applications must register a signal handler or use a framework supporting graceful shutdown.

Upon receiving SIGTERM, the application should:

1. Switch internal state to draining.
2. Stop accepting new connections or jobs.
3. Allow in-flight requests/messages to finish within a time limit.
4. Close listeners, connection pools, and dependencies in proper order.
5. Flush logs, metrics, or data needing persistence.
6. Exit with an appropriate exit code.

### Ensuring the Signal Reaches the Right Process

If an image runs a shell wrapper as PID 1 and the shell launches the application as a child process, signals may not be forwarded properly. Use `exec` in the entrypoint to replace the shell with the application process, or use a minimal init process capable of forwarding signals and reaping zombie processes.

Shell entrypoint example:

~~~sh
#!/bin/sh
set -eu

# Prepare environment if needed
exec /app/server
~~~

The `exec` command replaces the shell with `/app/server`, ensuring the application process receives signals directly. Verify the actual behavior of your image, especially when using shell scripts, process supervisors, or multiple processes in one container.

If an application must run multiple independent processes, use a supervisor/init process designed to forward signals and manage child processes. Do not assume every shell wrapper automatically forwards SIGTERM to the entire process tree.

## 7. Draining In-Flight HTTP Requests

For an HTTP server, graceful shutdown typically involves stopping new connections and letting active requests finish:

1. Mark server state as draining.
2. Have the readiness endpoint return unready.
3. Stop accepting new connections on the listener or instruct proxies to send no further requests.
4. Keep in-flight requests running.
5. Wait until in-flight request count reaches 0 or the drain timeout expires.
6. Close listeners and connection pools.
7. Terminate the process.

Closing a listener does not necessarily sever already-accepted connections. How a server handles keep-alive, request pipelining, and connection pools depends on the framework.

### HTTP/1.1 Keep-Alive

A client can hold a TCP connection open and send sequential requests over the same connection. Once draining begins, the server can stop accepting new requests on that connection, return an appropriate `Connection: close` header, and close the socket after the active response finishes. Avoid closing sockets immediately while a response is still being written.

### HTTP/2 and gRPC

HTTP/2 permits multiple concurrent streams over a single connection. Closing the TCP connection abruptly interrupts multiple requests/streams. Servers or proxies supporting graceful shutdown can send an HTTP/2 `GOAWAY` frame telling clients not to open new streams on that connection, then wait for existing streams to finish within limits.

For gRPC, use the server library's graceful stop/shutdown mechanism. Clients need deadlines, retry policies, and proper handling of `UNAVAILABLE` errors. Not all retries are safe; write operations require idempotency keys or deduplication mechanisms.

### WebSockets and Long-Lived Connections

WebSockets, server-sent events, and streaming connections can outlive typical HTTP requests. Applications need dedicated policies: send a close frame or reconnect notice, set a drain deadline, and let clients reconnect to the Service. If connections cannot finish within the grace period, accept interruption and design resume/checkpoint mechanisms when business requirements demand them.

## 8. Handling In-Flight Requests and Transactions

Not every request should be allowed to run indefinitely until completion. Applications must bound remaining processing time:

- Set maximum request deadlines and propagate deadlines to dependencies.
- Do not start new transactions after entering draining state.
- Allow active transactions to commit or roll back per business logic.
- If commit status is unknown due to connection loss, clients must check status or use an idempotency key before retrying.
- Close connection pools after in-flight requests finish.

For example, a payment API may have already sent a transaction to a provider without receiving the response when the Pod is stopped. If the client retries without an idempotency key, the transaction could be executed twice. Graceful shutdown reduces interruption risk, but does not replace business-level deduplication.

### Requests Longer Than the Termination Grace Period

If a request can run for several minutes while the grace period is only tens of seconds, it remains at risk of being cut off. Three design options exist:

1. Cap request duration so it can finish within the drain budget.
2. Convert long work into asynchronous jobs/messages with checkpoints.
3. Let clients resume or poll status via a new request after the old connection closes.

Do not raise the grace period endlessly to protect unbounded requests. Shutdown times must fit cluster operational limits and node maintenance workflows.

## 9. Workers and Message Consumers: Stopping New Work

For queue workers, the equivalent of an in-flight request is a message already pulled but not yet completed.

A safe shutdown workflow:

1. Stop polling or pulling new messages.
2. Do not acquire additional leases once draining starts.
3. Complete the current message if sufficient time remains.
4. Persist results and ACK after successful processing.
5. If unable to finish, NACK or let the lease/visibility timeout expire per queue semantics so the message is redelivered.
6. Close consumers and connections, then exit the process.

Never ACK a message before business data is durably persisted if the system requires at-least-once processing. If the process stops after ACK yet before commit, the message is lost from the queue without completing the work. Conversely, if commit finishes without ACK, the message may be redelivered; consumers must be idempotent.

For lease-based workers, drain time must account for lease expiration and renewal mechanisms. If processing takes longer than the grace period, checkpoint progress or split work into smaller units.

## 10. Designing Readiness During the Drain Phase

Readiness reflects whether a Pod should receive new traffic. Once the application starts draining, the readiness endpoint should switch to failing or unready. This allows EndpointSlice to mark the endpoint not Ready and the dataplane to stop choosing the Pod for normal traffic.

Conceptual readiness logic reading internal state:

~~~text
if process_is_starting:
    return NOT_READY

if process_is_draining:
    return NOT_READY

if required_dependencies_are_unavailable:
    return NOT_READY

return READY
~~~

This is illustrative logic; the actual endpoint must respond quickly and avoid heavy work. The draining flag should be set once in a thread-safe manner and never transition back to Ready during termination.

Readiness does not close existing connections. Clients can hold keep-alive connections to the Pod even after the endpoint leaves the active backend list. Therefore, the server still needs logic to reject new requests or close connections per protocol while completing active requests.

Do not use liveness to indicate draining. Liveness failure triggers a restart, whereas the goal is letting the process finish work and exit cleanly.

## 11. Example Deployment with preStop and Grace Period

The example below assumes the application exposes a `/internal/drain` endpoint, a `/health/ready` readiness endpoint, and a signal handler for SIGTERM:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: commerce
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: app
          image: example/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: http
                scheme: HTTP
~~~

When a Pod terminates, `preStop` calls the drain endpoint. The application enters draining state, readiness turns NotReady, and the server stops accepting new work as designed. The hook can wait within allowed limits for active requests to finish. Kubelet then sends SIGTERM; the signal handler finishes shutdown if any work remains or closes remaining resources.

The example omits a hardcoded sleep because the application tracks active request counts directly and decides when draining is done. If waiting for proxy propagation is needed, a short, measured buffer can be added inside the 60-second grace budget.

`maxUnavailable: 0` helps the Deployment keep desired available replicas during rollouts by creating new Pods before terminating old ones, provided the cluster has surge capacity. This does not replace graceful shutdown; when old Pods terminate, the application still must handle in-flight requests.

## 12. Sidecar Proxies and Container Shutdown Ordering

A Pod may contain the application alongside sidecars such as a service mesh proxy, log collector, or agent. When the Pod terminates, the application and sidecars must coordinate so the proxy does not close connections before the application finishes requests.

With a sidecar proxy:

- The proxy must stop accepting new connections or update endpoint state per mesh rules.
- The application must finish in-flight requests before the proxy closes connections.
- Drain times of the proxy and application must fit within the termination grace period.
- If the sidecar exits too early, requests running through the proxy can drop even while the application remains alive.

Kubernetes supports native sidecar containers via init containers with `restartPolicy: Always` in supported versions. With this model, kubelet can apply proper shutdown ordering so sidecars terminate after primary application containers. Behavior depends on cluster version and manifest configuration; sidecars deployed under the legacy pattern as regular containers should not be assumed to follow the desired shutdown order.

Consult the documentation of your service mesh or sidecar. Some platforms provide dedicated annotations or endpoints to control proxy draining; those mechanisms are not standard Kubernetes fields shared across all implementations.

## 13. Rolling Updates and Disruption Budgets

In a Deployment `RollingUpdate`, the controller creates new Pods and scales down old Pods per `maxSurge` and `maxUnavailable`. When old Pods terminate, graceful shutdown reduces errors while requests shift to new replicas.

| Field | Impact |
|---|---|
| `maxSurge` | Maximum extra Pods during rollout; adds capacity but may increase startup load |
| `maxUnavailable` | Maximum unavailable Pods during rollout; low values preserve capacity |
| `minReadySeconds` | Duration a Pod must stay Ready before counting as Available |
| `terminationGracePeriodSeconds` | Time budget allocated per Pod for orderly termination |
| `progressDeadlineSeconds` | How long Deployment waits for rollout progress; expiry marks rollout stalled without auto-rollback |

`PodDisruptionBudget` (PDB) helps limit voluntary disruptions such as evictions during node drains. A PDB does not replace readiness, connection draining, or SIGTERM handling; nor does it prevent disruptions from node failures or application crashes.

During rollouts, account for total update and termination time. If each Pod needs 45 seconds to drain and a rollout replaces many Pods sequentially, progression can take a while. Pick an appropriate `progressDeadlineSeconds` and monitor `kubectl rollout status`.

## 14. Limits and Situations Where Graceful Shutdown Cannot Run

Graceful shutdown only works when the process still has a chance to execute. Several cases can bypass or cut short the process:

- The node loses power, suffers a kernel crash, or undergoes hard reset.
- The process receives SIGKILL from the OS or runtime.
- `terminationGracePeriodSeconds` expires before draining completes.
- An operator deletes the Pod with grace period 0 or force deletion.
- The application never receives SIGTERM due to an entrypoint or process wrapper.
- A `preStop` hook fails or hangs indefinitely.
- A sidecar/proxy closes connections before the application finishes.

Force deletion only removes the Pod object from the API forcefully; it does not prove the process on the node has stopped. If the node remains alive yet unreachable from the control plane, the old process can keep running. For workloads that write data or hold locks, implement fencing and concurrency protection at the application/storage layer.

Do not use force deletion routinely for slow `Terminating` Pods. First inspect kubelet, runtime, hooks, volume teardown, and node health.

## 15. Diagnosing Dropped Requests During Rollout or Scale-Down

Start by observing the Deployment, Pods, endpoints, and application logs:

~~~bash
# Monitor rollout
kubectl rollout status deployment/checkout -n commerce
kubectl describe deployment checkout -n commerce

# View Pods, nodes, and creation time
kubectl get pods -n commerce -l app=checkout -o wide

# Inspect status and events of Terminating Pod
kubectl describe pod <pod-name> -n commerce

# View EndpointSlice conditions
kubectl get endpointslices -n commerce -o yaml

# View app logs before and during shutdown
kubectl logs <pod-name> -n commerce -c app --since=10m
kubectl logs <pod-name> -n commerce -c app --previous

# View namespace events
kubectl get events -n commerce --sort-by=.lastTimestamp
~~~

Common symptoms:

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| New requests still reach Terminating Pod | Endpoints/dataplane not updated yet or client holds connection | EndpointSlices, ingress/LB logs, keep-alive, and drain state |
| In-flight requests reset | Server closed socket early, grace period too short, or SIGKILL | App shutdown logs, in-flight counts, timeouts, and grace period |
| Pod stays Terminating too long | `preStop` waiting, app draining endlessly, or process won't exit | Hooks, SIGTERM handler, active requests, and kubelet events |
| New Pods Ready slowly, rollout stalls | Startup/readiness failing or insufficient resources | Probes, logs, events, requests, and surge capacity |
| Some requests error right during rollout | Uncontrolled client retries or endpoint propagation lag | Correlate request IDs, Pod termination timestamps, and proxy logs |
| Workers process duplicate messages | Message committed yet not ACKed before stopping | Idempotency, ACK ordering, leases, and checkpoints |
| Container stops immediately despite grace period | Entrypoint doesn't forward signals or app exits abruptly | PID 1, shell scripts, process supervisor, and exit codes |
| Sidecar exits before application | Sidecar shutdown mechanism uncoordinated | Sidecar logs, service mesh drain config, and container ordering |

Do not blindly increase `terminationGracePeriodSeconds` without knowing which requests failed and at which stage. Measure timestamps from when the Pod received `deletionTimestamp` to when the endpoint stopped being selected, when SIGTERM arrived, when the last request finished, and when the process exited.

## 16. Designing Clients to Tolerate Endpoint Changes

Even when Pods drain well, clients can still encounter network errors while connections shift backends. Clients should:

- Set connection timeouts and overall request timeouts.
- Retry transient failures with exponential backoff and jitter.
- Avoid infinite or synchronized retries when the entire backend is overloaded.
- Use idempotency keys for write operations that may be retried.
- Support reconnection for WebSockets, gRPC streams, or long-lived connections.
- Distinguish retryable errors from non-retryable business errors.

When a client calls Service DNS, DNS only resolves the Service address; already-open connections do not move automatically to another Pod when an old endpoint terminates. Retries typically open a new connection so the dataplane selects another healthy backend if available.

## 17. Metrics to Monitor During Shutdown

To verify draining is effective, monitor:

- In-flight request count per Pod.
- Open TCP/HTTP/2/WebSocket connection counts.
- Duration from receiving SIGTERM to process exit.
- `preStop` execution duration and hook failure rate.
- Reset, timeout, or retried request counts during rollouts.
- Counts of Ready, serving, and terminating endpoints.
- In-flight message counts, ACK/NACK counts, and redelivered message counts.
- Container terminations due to SIGKILL or grace period expiration.
- Rollout duration and Available replica count.

Shutdown logs should record clear milestones such as `drain_started`, `listener_closed`, `inflight_zero`, `connections_closed`, and `shutdown_complete`. Never log request payloads, tokens, or sensitive data solely to diagnose shutdowns.

## 18. Self-Check Questions

1. Does kubelet run `preStop` before or after sending SIGTERM? **`preStop` runs before; hook execution time counts inside the termination grace period.**
2. Does a Pod marked `Terminating` mean all proxies have stopped sending traffic immediately? **No.** EndpointSlices and dataplanes update asynchronously; clients may also keep existing connections open.
3. Does `Readiness=false` close existing connections? **No.** Applications still need protocol-appropriate drain logic.
4. Why must the main process handle SIGTERM? **So the application can stop accepting new work, complete active work, and close resources before being forcibly killed.**
5. Why should shell entrypoints use `exec`? **So the application process replaces the shell and receives termination signals directly.**
6. When should a queue worker ACK a message? **After work and required data have been durably persisted; if incomplete, redelivery or checkpointing is required.**
7. Does a PDB replace graceful shutdown? **No.** PDBs limit voluntary disruptions; applications still must drain requests and handle SIGTERM.
8. What happens if the grace period expires while requests are still running? **Containers can be forcibly terminated, cutting off requests; set appropriate timeouts and drain budgets.**

Designing graceful termination requires coordinating endpoint readiness, EndpointSlices, the dataplane, and application shutdown logic. Kubernetes provides the window for `preStop` and SIGTERM handling, but the application must stop taking new work, drain active requests or messages, and exit before the grace period expires. HTTP, gRPC, WebSockets, and queue workers drain differently; all require timeouts, observability, and safe retry handling. Pairing these mechanisms with rollout strategies lets you update workloads while reducing dropped requests and lost work.
