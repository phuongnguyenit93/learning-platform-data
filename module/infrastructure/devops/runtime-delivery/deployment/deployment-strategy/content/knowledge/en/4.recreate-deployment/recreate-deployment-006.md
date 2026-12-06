# Handling In-Flight Requests and Stopping New Work Before Termination

> **Chapter:** Recreate Deployment  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary across downtime, resources, and risk; practicing traffic shifting, health checks, release observability, ensuring data compatibility, and rolling back on Kubernetes or cloud platforms.

With the **Recreate** strategy, the platform stops instances of the old version before creating instances of the new version. During the transition, the service may have no instances ready to serve. Therefore, before the process terminates, the application must complete two tasks: **stop accepting additional new work** and **safely handle work already accepted**.

If a Pod stops immediately while processing a payment request, updating an order, or handling a queue message, the system may lose results, execute an operation twice, or leave an inconsistent state. A controlled shutdown workflow helps the application leave the serving path, finish in-flight work within the allowed deadline, close resources, and exit before being forcibly terminated.

After this lesson, learners will be able to:

- Distinguish stopping new requests from completing in-flight requests.
- Design drain sequences for HTTP APIs, long-lived connections, and queue workers.
- Configure readiness, `preStop`, `SIGTERM` handling, and `terminationGracePeriodSeconds` on Kubernetes.
- Calculate drain duration from routing propagation delay, maximum processing time, and cleanup steps.
- Ensure messages, transactions, and background tasks are acknowledged or handed over safely.
- Observe and rehearse stopping, restarting, and rolling back in Recreate.

## 1. Two Tasks to Complete Before Stopping a Process

### 1.1. Stop Accepting New Work

A running instance can typically receive work through multiple channels: HTTP requests, gRPC connections, WebSockets, message queues, scheduled jobs, or an internal orchestrator. When shutdown begins, the application must stop accepting new work from these sources.

For APIs, readiness must transition to unready so the Service or load balancer removes the instance from the serving backend pool. For queue workers, consumers must stop polling or pulling new messages. For schedulers, the instance must relinquish leadership or stop spawning new jobs according to the system's coordination mechanism.

Do not confuse **readiness** with **liveness**:

- **Readiness** answers whether the instance should receive new traffic. When draining starts, readiness switches to `false`.
- **Liveness** indicates whether the process needs to be restarted. Do not fail liveness merely to signal that an instance is draining, because kubelet may restart the process while it still needs to finish in-flight work.
- **Startup probe** protects the application during slow startup; it does not replace draining mechanisms during shutdown.

Readiness `false` does not automatically close every existing connection. It primarily affects endpoint selection for new traffic. Proxies, ingress controllers, service meshes, and load balancers take time to update; open keep-alive or HTTP/2 connections can also persist. The application must still control accepting new requests at the server layer.

### 1.2. Complete Already-Accepted Work

After stopping new work, the application handles in-progress work according to the workload's policy:

| Workload Type | In-Flight Work | Action During Drain |
|---|---|---|
| Short HTTP request | Request already in handler | Allow completion, commit result, and return response |
| Long or streaming request | Upload, export, data stream | Finish within deadline or cancel cleanly so client can retry |
| gRPC/HTTP/2 | Open RPC or stream | Stop accepting new RPCs, signal clean stream closure, and wait for current RPCs |
| WebSocket | Open bidirectional session | Send reconnect notice, finish in-progress messages, and close session with proper status code |
| Queue consumer | Received but unfinished message | Finish then ack; or stop and NACK/requeue so another consumer processes it |
| Long-running job worker | Multi-step task | Save safe checkpoint, hand over lease, or finish within deadline |
| Scheduler/leader | Periodic job or orchestration lock | Stop creating new jobs, yield leadership gracefully, and prevent two leaders writing concurrently |

The goal is to prevent the process from exiting while an operation is only partially executed. For write operations, clearly define when commit occurs and when success is confirmed. Never send an ACK to a queue before results have been durably persisted.

## 2. Graceful Shutdown Sequence

A common workflow includes the following steps:

1. **Begin drain.** Receive shutdown signal or hook; set internal state to draining.
2. **Remove from routing.** Readiness switches to false; EndpointSlice, ingress, or load balancer updates the backend list. Measure actual propagation delay.
3. **Stop accepting new work.** After the time needed for routes to update, the server stops accepting new connections/requests; consumers stop polling queues.
4. **Complete in-flight work.** Wait for current requests, RPCs, messages, or jobs to finish within the deadline; save checkpoints or return unfinished work to the queue.
5. **Close resources.** Flush logs/telemetry and close connection pools, transactions, files, and sockets in proper order.
6. **Exit cleanly.** The process terminates before the grace period expires.

Illustrative sequence diagram:

```mermaid
sequenceDiagram
    participant DC as Deployment controller
    participant K as Kubelet
    participant P as Old-version Pod
    participant R as Service / EndpointSlice / LB
    participant W as Running workload
    DC->>K: Delete old Pod per Recreate
    K->>P: Run preStop
    P->>P: Mark draining, readiness=false
    P-->>R: Endpoint no longer ready
    R-->>P: Update routes, stop picking endpoint
    K->>P: Send SIGTERM after preStop
    P->>P: Stop accepting new work
    P->>W: Finish or hand over in-flight work
    W-->>P: Result committed / message processed
    P->>P: Close resources and exit
    P-->>K: Process exit 0
    DC->>DC: Create new-version Pod after old Pod stops
```

For Deployments using Recreate, the controller waits for old Pods to terminate before creating new Pods. Consequently, drain duration is part of the transition interval and can extend downtime. Communicate and factor this time into the release plan.

## 3. Draining HTTP Requests and Open Connections

### 3.1. Readiness False Is Not Enough

When a Pod is deleted, Kubernetes updates endpoint status so routing components remove the Pod from normal traffic. Updates across EndpointSlice, kube-proxy, ingress, service mesh, or load balancers do not happen instantaneously everywhere. Some requests may still arrive during the transition window.

The application should maintain a dedicated drain state. Upon receiving the start-drain command:

- The `/ready` endpoint returns unready status.
- The instance continues serving during a short measured interval while routes update, if the design requires this window.
- Upon receiving `SIGTERM`, the server stops accepting new connections and rejects additional requests on open connections.
- In-flight requests are allowed to finish up to a deadline; new requests arriving after the stop-accept cutoff must be explicitly rejected or redirected for retry per the API contract.

If the application immediately returns 503 as soon as readiness turns false, requests can fail while the load balancer has not yet removed the endpoint. If it keeps accepting requests indefinitely, draining will never finish. Clearly define the route-withdrawal phase and the stop-accept cutoff.

### 3.2. Handling Connection Types

- **HTTP/1.1 keep-alive:** the server must stop accepting new requests on the connection once shutdown begins; it can send `Connection: close` in a manner supported by the HTTP library.
- **HTTP/2 and gRPC:** the server can send `GOAWAY` so clients do not open new RPCs on that connection, while letting active RPCs complete within a bounded time.
- **WebSocket:** send an application-level reconnect notice, stop accepting new messages, and close the socket cleanly. Clients need reconnect logic and deduplication.
- **Long uploads/downloads:** cap maximum processing time or support resumable transfers; do not assume all clients finish before the Pod stops.

Client retries need backoff and jitter to avoid all clients hammering new Pods simultaneously. For transaction-creating APIs, use idempotency keys or unique request IDs so retries do not create duplicate transactions.

### 3.3. Deadlines for In-Flight Requests

Set time limits per request and for the entire shutdown process. For example, if normal requests have a 20-second timeout, the system might allow up to 45 seconds for draining to finish most remaining requests, then cancel overdue requests and record incomplete results.

Do not let a request without a timeout hold a Pod indefinitely. Nor should drain timeout be shorter than the timeout clients are allowed to use, if that causes valid requests to be routinely cut off mid-flight.

## 4. Draining Queue Consumers and Background Workers

Queue workers must stop pulling new messages before finishing already-received messages. Typical sequence:

1. Set `draining=true`; the poll/receive loop stops fetching additional messages.
2. Wait for active handlers to finish or reach the deadline.
3. For successfully processed messages, durably commit results first, then ACK.
4. For unfinished messages, do not ACK; let the lease/visibility timeout expire or actively NACK/requeue per broker semantics.
5. Close consumers and connections once message states are clear.

| Shutdown Situation | Safe Handling | Risk If Done Wrong |
|---|---|---|
| Message committed but not yet ACKed | Broker may redeliver; handler must be idempotent or deduplicated | Task executed twice |
| Message received, not yet committed | Do not ACK; allow redelivery | Message lost if ACKed too early |
| Multi-step job | Save checkpoint and completed step state | Restarting from scratch may repeat side effects |
| Lease near expiration | Renew lease while still processing or hand over proactively | Another worker picks up the same job while old worker still runs |
| Queue backlog grows during downtime | Ensure retention, capacity, and consumer throughput after startup | Messages expire or backlog cannot drain fast enough |

For systems using visibility timeouts, leases, or distributed locks, these durations must align with processing and shutdown times. If a lease expires while the old worker is still running, a new worker may pull the same message. Use idempotency, fencing tokens, or proper locking to prevent two workers from writing results concurrently.

Recreate creates an interval with no consumers. Producers may continue publishing messages if the broker can hold the backlog. Verify retention, quotas, queue capacity, and processing throughput once the new version is ready. If backlog cannot be held long enough, pause producers or switch the system to maintenance mode.

## 5. Calculating `terminationGracePeriodSeconds`

Kubernetes grants a window for containers to stop cleanly. The timer starts when Pod termination is requested and includes `preStop` execution time. After the hook finishes, kubelet sends the termination signal (typically `SIGTERM`) to the main process. If the container has not exited when the grace period expires, kubelet forces termination with `SIGKILL`.

Conservative estimate:

```text
Minimum grace period
  >= preStop duration
   + route withdrawal propagation time
   + in-flight request/job drain time
   + resource cleanup time
   + safety margin
```

Example:

| Component | Expected Time |
|---|---:|
| Hook marks unready and waits for route update | 10 seconds |
| Remaining time needed for in-flight requests/jobs | 60 seconds |
| Close connection pools, flush telemetry | 10 seconds |
| Variance buffer | 20 seconds |
| **Target total** | **100 seconds** |

In this example, a 120-second grace period can be configured and verified through testing. Do not treat a sample number as a universal standard for every application. Use actual processing-time distributions, client timeout limits, and route convergence times in the running environment.

If the grace period is too short, requests/jobs may be killed mid-flight by SIGKILL. If too long, every Recreate prolongs downtime and slows release schedules. Jobs longer than the shutdown window must be handled separately: checkpointing, splitting jobs into short steps, handing off to another worker, or avoiding starting new jobs right before maintenance.

## 6. Kubernetes Configuration for Recreate Deployments

The example below illustrates an API whose readiness endpoint reads drain state. The application continues serving while waiting for routes to update, then handles `SIGTERM` by stopping new requests and draining in-flight ones.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: prod
spec:
  replicas: 3
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 2
            failureThreshold: 1
          lifecycle:
            preStop:
              exec:
                command:
                  - /bin/sh
                  - -c
                  - "touch /tmp/draining; sleep 10"
```

For this example to work, the application must satisfy the following conditions:

- The `/ready` endpoint returns unready when `/tmp/draining` exists.
- During the 10-second wait, the application still processes incoming requests to avoid errors while routes finish updating.
- After receiving `SIGTERM`, the server stops accepting new requests, processes in-flight requests up to a deadline, and exits.
- The main process must receive `SIGTERM`. If the container runs a shell as PID 1, the shell must `exec` the application process or forward signals properly.
- The example image includes `/bin/sh`; if using distroless or a read-only filesystem, replace the hook with an appropriate drain helper/endpoint and provide a writable path if using a state file.

`sleep 10` is only an illustrative buffer for route update time, not a draining mechanism. Measure EndpointSlice, ingress, and load balancer update times and choose an appropriate buffer. `preStop` duration also counts toward the 120-second grace period.

To validate configuration before applying:

```bash
kubectl -n prod apply --dry-run=server -f deployment.yaml
kubectl -n prod diff -f deployment.yaml
```

When deploying in an authorized environment:

```bash
kubectl -n prod apply -f deployment.yaml
kubectl -n prod rollout status deployment/checkout-api --timeout=10m
kubectl -n prod get pods -l app=checkout-api -w
```

For queue workers, readiness should control consumer status and the poll loop should check `draining` before every message fetch. Do not copy the API configuration verbatim for workers; ACK, lease, and checkpoint rules depend on the broker and application.

## 7. Mapping to Cloud and Load Balancers

On cloud platforms, removing backends from target groups must be coordinated with in-app graceful shutdown.

| Component | Action During Drain | Evidence to Observe |
|---|---|---|
| Load balancer / target group | Mark target to stop receiving new connections; wait for connection draining or deregistration delay | Target changes status; active connections and new requests drop to 0 |
| Container orchestrator | Send stop signal and wait for grace period | Time from stop request to process exit; whether force-killed |
| HTTP server | Stop accepting new requests, finish in-flight requests | Active requests drop to 0 without abnormal error spike |
| Queue broker | Consumer stops polling, ACKs/NACKs at the right time | Unacked messages, redeliveries, and queue lag |
| Database / cache | Complete transactions, close connections | Open transactions, lingering connections, and commit errors |

Load balancer `deregistration delay` must be long enough for connection processing time without exceeding downtime limits. If a target is already removed from routing while the application has not finished requests, existing connections may stay alive depending on the load balancer type and protocol. If the application stops before the load balancer finishes draining, clients may experience resets or timeouts.

Cloud workflows typically include: marking the target draining, waiting for the target to finish requests per policy, sending a stop command to the instance/container, waiting for the application to exit, and then creating and verifying new-version targets. Exact state names and API order depend on the provider; confirm against the target platform's documentation.

## 8. Observing and Troubleshooting During Shutdown

Do not look solely at the Pod `Terminating` state. Observe traffic, running work, and data outcomes as well.

| Signal | Operational Question | Expected Result |
|---|---|---|
| Readiness and EndpointSlice | Has the Pod been removed from serving endpoints? | Ready false; endpoint terminating or no longer selected for new traffic |
| In-flight requests | How many requests remain open and how long does the longest take? | Counter drops to 0 before grace period expires |
| New requests | Does the Pod still receive new requests after the route-withdrawal phase? | None accepted after the defined stop-accept cutoff |
| Shutdown duration | How long do hooks and shutdown handlers take? | Fits within the grace period budget |
| Container termination | Did it exit cleanly or get SIGKILLed? | Normal exit, no grace-period timeout |
| Queue | Are unacked messages, redeliveries, or backlog spiking abnormally? | Messages ACKed after commit or requeued; backlog drops after new version runs |
| Data | Are any transactions/jobs half-finished or duplicated? | Reconciliation finds no unexpected loss or duplication |

Common inspection commands:

```bash
kubectl -n prod get pods -l app=checkout-api -w
kubectl -n prod describe pod <pod-name>
kubectl -n prod get endpointslice -l kubernetes.io/service-name=checkout-api -w
kubectl -n prod logs <pod-name> --since=15m
kubectl -n prod get deployment checkout-api
kubectl -n prod rollout history deployment/checkout-api
```

Also monitor application dashboards: active requests, request duration, rejected requests, connection count, shutdown duration, active jobs, queue lag, unacked messages, and business errors. Tag `pod`, `version`, and `release` in logs/metrics to distinguish old-version errors during drain from new-version errors after startup.

### 8.1. Common Failures

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Requests reset when Pod stops | Server exits before requests complete or load balancer has not finished draining | Increase grace period per measurements; fix `SIGTERM` handler; adjust deregistration delay |
| Pod stuck in `Terminating` for very long | Requests/jobs lack deadlines, hung hook, or shutdown waiting on resources | Set timeouts, log shutdown steps, and define overdue handling policy |
| Pod receives SIGKILL | Grace period shorter than total hook, drain, and cleanup time | Recalculate budget; measure duration of each stage |
| Readiness false yet new requests still arrive | Slow route updates or open keep-alive connections | Add propagation window, reject new requests after stop-accept cutoff, support retries |
| Duplicate queue processing | Worker committed but didn't ACK, or lease expired while old worker still ran | Idempotency/deduplication, lease renewal, and ACK after commit |
| Messages lost | ACKed before results were durably saved | Move ACK after commit; rehearse redelivery and reconciliation |
| Downtime longer than expected | Drain time plus new version's image/container creation and readiness time | Measure each phase separately, optimize startup, and update maintenance window |

## 9. Rollback After Recreate

If the new version fails health checks or post-deployment tests, revert the Deployment to the previous revision:

```bash
kubectl -n prod rollout undo deployment/checkout-api
kubectl -n prod rollout status deployment/checkout-api --timeout=10m
```

With Recreate, rollback also stops the new version before recreating the old version. The service may continue experiencing downtime during the reverse transition. Verify:

- Old version's image and configuration still exist and can be pulled/started.
- Secrets, ConfigMaps, service accounts, and permissions still match.
- Database schemas, messages/events, and data created by the new version remain compatible with the old version.
- Incomplete jobs are handed over or safely rerun.
- Once the old version is Ready, overall requests and business metrics return to baseline.

Code rollback does not automatically undo committed transactions, emitted messages, sent emails, or modified data. If the new version wrote data in a format the old version cannot understand, use a data repair/reconciliation/compensation plan or roll forward with a patched version. Do not run rollback solely because old Pods can start.

## 10. Practice Lab: Draining Before Recreate

Execute in staging with a test API and simulated queue. Generate requests/jobs with deterministic processing times; do not use production transactions or data.

1. **Establish baseline.** Run version v1 with multiple replicas; measure requests/sec, latency, concurrent requests, queue lag, and p95/p99 processing times.
2. **Add drain state.** Create a readiness endpoint that can flip to false; add mechanisms to stop polling queues and stop accepting new requests at the stop-accept phase.
3. **Handle termination signal.** Configure `preStop` to mark unready; implement a `SIGTERM` handler to stop listeners/consumers, wait for in-flight requests/jobs, and close resources.
4. **Calculate grace period.** Use route propagation time, longest request/job duration, cleanup, and safety margin to set `terminationGracePeriodSeconds`.
5. **Run Recreate.** Release version v2 in staging; watch EndpointSlices, hook logs, SIGTERM timestamps, in-flight request counts, and when new Pods begin creating.
6. **Verify queues.** Stop workers while messages are in flight; verify messages are ACKed after commit or redelivered without loss or duplicate side effects.
7. **Test controlled failures.** Generate requests exceeding deadlines, failing hooks, or workers needing checkpoints; verify behavior as the grace period nears expiration.
8. **Rollback.** Revert to v1, measure rollback downtime, and verify API, data, backlog, and job states.
9. **Report.** Compare expected vs. actual drain times, failed requests, job redeliveries, queue lag, SIGKILL occurrences, and time from Recreate start until the new version is Ready.

Record table:

| Metric | Result |
|---|---|
| EndpointSlice / load balancer update time | … |
| `preStop` duration | … |
| Time for in-flight requests/jobs to complete | … |
| Resource cleanup duration | … |
| Total Pod termination time | … |
| New requests arriving after drain starts | … |
| Requests reset/timed out/5xx | … |
| Messages ACKed, NACKed, redelivered | … |
| Peak queue lag and recovery time | … |
| Pods receiving SIGKILL or hook errors | … |
| Time from Recreate start until v2 Ready | … |
| Rollback duration and data verification | … |

**Completion criteria:** learners demonstrate that the application withdraws from routing before stopping new work; in-flight requests/jobs are completed or handed over per policy; grace period suffices based on measurements; no ACK precedes commit; and rollback is verified for both service and data.

## 11. Checklist Before Stopping the Old Version

- [ ] All work intake sources identified: HTTP, gRPC, WebSocket, queues, schedulers, and background workers.
- [ ] Readiness can flip to false when draining starts; liveness is not misused.
- [ ] EndpointSlice, ingress, service mesh, or load balancer update times have been measured.
- [ ] Application has a mechanism to stop accepting new requests after the route-withdrawal phase.
- [ ] Deadlines exist for in-flight requests, RPCs, messages, and jobs.
- [ ] Queue consumers stop polling; ACKs happen only after durable commit.
- [ ] Idempotency, deduplication, or checkpoints exist for work that may be redelivered.
- [ ] `SIGTERM` handler closes listeners, waits for running work, and closes resources.
- [ ] `preStop` and drain duration fit within `terminationGracePeriodSeconds`.
- [ ] Image contains tools required by hooks; hooks have been tested in a production-like environment.
- [ ] Active requests, jobs, queue lag, shutdown duration, and force kills are monitored.
- [ ] Old-version image/config and data handling plan remain ready for rollback.
- [ ] Total downtime from stopping old version to new version Ready has been measured.

**Operational principle:** remove the instance from work intake paths, finish or hand over already-accepted work, and only then let the process exit. Drain duration, grace period, and downtime must be measured in the workload's real environment; a `preStop` config or a Pod `Terminating` state alone does not prove safe shutdown.
