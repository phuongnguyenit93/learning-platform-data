# Avoiding Application Restarts Solely Due to Transient Dependency Failures

## A Dependency Failure Does Not Mean the Process Is Dead

An application running in Kubernetes typically depends on databases, caches, message brokers, authentication services, or external APIs. These components may temporarily slow down, lose connectivity, or undergo failover. Meanwhile, the application process can continue operating, accepting requests, returning cached data, writing requests to a queue, or restoring connections once the dependency becomes available again.

If health checks are poorly designed, a dependency outage can cause every Pod of the application to be marked unhealthy. In particular, when a **liveness probe** checks a database or external API directly, a brief disruption can cause kubelet to terminate and restart containers repeatedly. Restarting does not fix a failing database; it only loses in-process state, increases startup load, and can slow down system recovery.

In Kubernetes, three questions must be distinguished:

- **Startup:** has the application completed initialization so normal checks can begin?
- **Liveness:** is the process still alive and capable of continuing processing on its own?
- **Readiness:** can this instance currently accept and handle traffic for the functionality exposed by the Service?

The three probe types have different goals. They are not three severity levels of the same check. Proper design lets Kubernetes restart a container when the process is genuinely stuck, temporarily pause traffic to an instance unable to serve, and give the application time to ride out transient dependency failures.

## How Does Kubernetes Handle the Three Probe Types?

| Probe | Question answered | When consecutive probes fail |
|---|---|---|
| `startupProbe` | Has the application finished initializing? | Kubelet terminates the container after exceeding `failureThreshold`; the container is handled per `restartPolicy` |
| `livenessProbe` | Is the process still alive and able to self-recover? | Kubelet terminates the container; for workloads like Deployment with `restartPolicy: Always`, the container is restarted |
| `readinessProbe` | Can the container receive traffic right now? | Container keeps running; Pod is marked unready and normally excluded from Service traffic endpoints |

When a Pod has a startup probe, kubelet does not run liveness and readiness probes for that container until the startup probe succeeds. This mechanism lets an application start slowly without being prematurely judged unhealthy by the liveness probe.

Probes are executed by kubelet against the container on the node running the Pod. HTTP probes usually call the configured Pod address and port directly without passing through a Service or Ingress. Thus, probes verify the status of a specific instance; they do not verify the full user access path through load balancers, DNS, gateways, and Services.

## Liveness Should Only Check Whether the Process Can Continue on Its Own

Liveness probes are suited for detecting states where the process no longer has internal recovery capability, such as:

- A deadlocked event loop unable to process work.
- A stuck internal server failing to respond on its health endpoint even though the process exists.
- A worker entering an error state from which it cannot exit or recover.
- A critical internal component breaking where restarting the process is the appropriate recovery method.

Liveness should not become an aggregate check of every dependency. If the liveness endpoint queries a database, calls an authentication API, or waits on a cache response, a dependency outage gets interpreted as a failure of the process itself.

Example to avoid for liveness:

```text
GET /health/live
  -> SELECT 1 FROM database
  -> call identity-provider /health
  -> check cache
  -> return 500 if any dependency fails
```

When the database temporarily loses connectivity, all replicas may return liveness errors simultaneously. Kubelet will terminate the container in each Pod after enough failed probes. As containers restart, they try connecting to the database again; if the database is still recovering, the loop continues. An external dependency failure can therefore turn into a widespread restart wave.

Liveness should reflect internal process health, such as main loop responsiveness or a lightweight endpoint that does not need to call remote services. If the process is still running and can retry database connections on its own, keeping the process running is usually more helpful than restarting it.

## Readiness Decides Whether Traffic Should Be Sent to an Instance

A readiness probe checks current serving capability. When readiness fails, the container is not restarted solely because of that probe. The Pod is marked `Ready=False`; its endpoint is typically marked unready in EndpointSlice and is not selected by the Service dataplane for normal traffic.

Readiness can consider a dependency if that dependency is genuinely required for the requests the instance receives. For instance, an API may only handle critical requests while the primary database connection is active. If the database is unreachable, marking the Pod unready helps the Service stop sending new requests to that Pod.

However, evaluate application behavior before placing a dependency in readiness:

- If the application can serve read requests from cache or return controlled degraded results, it is not always necessary to mark the entire Pod `NotReady` when an auxiliary dependency fails temporarily.
- If only one group of features depends on an external service, the Pod can continue receiving traffic and return controlled errors for that feature instead of removing the whole instance from the Service.
- If a dependency is mandatory for every request, failing readiness may be the correct behavior. Ensure the application returns proper statuses and have a plan for when all replicas become `NotReady`.
- If all replicas check a failing dependency and transition to `NotReady` together, the Service may have no endpoints left. This is an intentional outcome only if the application truly cannot serve any requests.

Readiness is not a tool for fixing dependencies. It only controls whether an instance participates in receiving traffic. Clients still need timeouts, bounded retries, and error handling; dependencies still need independent recovery.

## Startup Probes Protect the Initialization Phase

Some applications need time to load data, run safe migrations, warm caches, replay journals, or build internal structures. If liveness starts too early, the container may be restarted before completing initialization.

A startup probe allows declaring a dedicated check window for this phase. While the startup probe has not yet succeeded, liveness and readiness are not executed. If the startup probe exceeds `failureThreshold`, kubelet terminates the container and handles restarts per Pod policy.

For example, an application needs about two minutes to initialize:

```yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 30
```

With a 5-second period and a threshold of 30 failures, the check budget is approximately 150 seconds, excluding factors such as response duration and actual execution scheduling. Set thresholds based on observed initialization times, with reasonable margin while still catching hung startups.

The startup probe should verify that initialization of the application itself has completed. Avoid letting the startup probe wait indefinitely on an external dependency if the application can start in degraded mode and retry the dependency later.

## Configuration Example with Three Independent Probes

An API can expose three separate endpoints:

- `/health/startup`: returns success when internal structures and required initialization steps are complete.
- `/health/live`: returns success when the process and main processing loop remain active.
- `/health/ready`: returns success when the instance can accept the traffic published by the Service; may consider essential dependencies per application policy.

Deployment example:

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
      containers:
        - name: api
          image: registry.example.com/orders-api:2.3.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 512Mi
```

In this configuration, the startup probe gives the application time to finish initializing. After startup succeeds, liveness checks the process every 10 seconds and only terminates the container upon three consecutive failures. Readiness checks traffic eligibility more frequently; it requires two consecutive successes to mark the Pod ready again after a failure.

`successThreshold` can be greater than 1 for readiness to reduce Pods flapping back and forth between Ready and NotReady when dependencies are unstable. For startup and liveness, `successThreshold` must be 1. Values in the example are a starting point; adjust them according to response times and actual application characteristics.

## Choosing the Appropriate Probe Type

Kubernetes supports multiple probe execution methods:

| Probe type | Check mechanism | Appropriate when | Limitations to note |
|---|---|---|---|
| HTTP GET | Sends an HTTP request to the declared address and path | Application has a lightweight health endpoint | Endpoint should not perform deep queries or wait long on dependencies |
| TCP socket | Attempts to open a TCP connection to a port | Need to confirm a server is listening on a port | An open port does not prove business requests can be processed |
| Exec | Runs a command inside the container; exit code 0 is success | Need internal checks without a network endpoint | Heavy commands or frequent process spawning can add overhead |
| gRPC | Calls gRPC's health checking protocol | Application implements a gRPC health service | Requires numeric port config; standard probe has no built-in TLS or authentication |

TCP probes only prove a TCP connection can be established. A server may have its port open while its request-handling threads are hung. HTTP probes let the application return results based more clearly on internal state. Exec probes are flexible, but commands must be kept lightweight, fast, and present in the image.

For gRPC, the application must implement the matching health checking protocol. Standard probes do not provide TLS or credential fields to call a protected health endpoint like a normal client; design the endpoint/protocol to suit the probe mechanism.

## Probe Parameters and Avoiding Flapping States

Important parameters include:

| Parameter | Meaning | How to choose |
|---|---|---|
| `initialDelaySeconds` | Wait before starting the probe | Use when there is no startup probe; if a startup probe exists, liveness/readiness are delayed until startup succeeds |
| `periodSeconds` | Interval between checks | Balance between detection speed and load generated by probes |
| `timeoutSeconds` | Maximum time to wait for one check | Must exceed normal response time without being so long as to delay failure detection |
| `failureThreshold` | Consecutive failures before the probe is considered failed | Increase threshold to tolerate brief fluctuations; avoid setting too high if fast failure detection is needed |
| `successThreshold` | Consecutive successes to transition back to success | For readiness, can increase to avoid flapping; startup/liveness require value 1 |
| `terminationGracePeriodSeconds` | Overrides container stop wait time when startup or liveness probe fails, if configured on the probe | Gives the application reasonable cleanup time; must be compatible with shutdown behavior. This field is not used for readiness probes |

Overly sensitive probes can turn momentary latency into failure events. For example, if a health endpoint occasionally takes 1.5 seconds while `timeoutSeconds` is only 1, liveness may fail even though the process is serving requests normally. Conversely, overly long timeouts delay detecting a hung process.

Do not choose `periodSeconds: 1` for every workload just to detect failures quickly. Each Pod will issue extra periodic requests or processes; as replica counts grow, probe costs rise too. Health endpoints must be lightweight and avoid contending for resources with the main request-processing path.

## Designing Health Endpoints That Do Not Amplify Dependency Errors

A good health endpoint needs clear semantics and bounded response time. Checks can be organized in layers:

1. **Process health:** are the event loop, thread pool, or main processing loop still running?
2. **Initialization state:** have configuration, internal schemas, and required components finished initializing?
3. **Serving capability:** can the instance receive requests according to its serving contract?
4. **Dependency diagnostics:** what state are databases, caches, brokers, or external APIs in? This information can be exposed via metrics or a separate diagnostic endpoint instead of forcing liveness to fail.

You do not need a single combined endpoint for every check type. Separating `/health/live`, `/health/ready`, and `/health/dependencies` helps operators understand root causes and pick appropriate policies. Diagnostic endpoints can require authentication or be exposed only on a management network; do not disclose sensitive dependency information to external clients.

If readiness must check a database, set a very short, bounded timeout. Do not let every probe execute a heavy query, open an unbounded new connection, or wait sequentially on multiple dependencies. You can use the latest connection status tracked by the connection pool, but limit state staleness so you do not report Ready based on outdated status.

## Handling Transient Dependencies at the Application Layer

When a database or external service fails temporarily, the application should have recovery mechanisms right at the layer calling the dependency:

- **Timeout:** set clear connection and request timeouts; never hold requests or threads indefinitely.
- **Bounded retry:** retry only transient errors and safe operations; use exponential backoff to avoid continuous hammering.
- **Jitter:** add randomness to retry intervals so replicas do not reconnect simultaneously at the exact same instant.
- **Circuit breaker:** temporarily pause sending requests to a failing dependency after crossing a threshold; periodically allow a few probe requests through to detect recovery.
- **Bulkhead:** cap the number of requests or connections allocated to a dependency so a slow service does not exhaust process resources.
- **Graceful degradation:** use caches, fallback data, queues, or limited functionality when business logic permits.
- **Idempotency:** ensure write operations can be safely reconciled if the client does not know whether a prior request completed.

For example, an orders API can keep serving product pages from cache while a promotions service fails temporarily, returning a clear notice for features needing live promotional prices. If the primary transactional database is unreachable, the API can reject write operations with controlled errors. Liveness continues succeeding because the process is still running; readiness depends on the serving contract the team has chosen.

Do not retry infinitely across multiple layers at once. If the client, API, database library, and proxy each retry multiple times independently, a single request can trigger far more calls than expected. Define an overall retry budget, end-to-end timeouts, and load limits for dependencies.

## Why Do Repeated Restarts Make Outages Worse?

Suppose a database undergoes a failover lasting 40 seconds. If the liveness probe calls the database, multiple Pods may fail together after a few checks. Kubelet restarts the containers; the application loses its connection pools, in-memory caches, and in-flight tasks. Upon restarting, every replica simultaneously creates new connections, loads config, and warms up. The newly recovered database immediately receives a wave of connections and may overload again.

```mermaid
flowchart TD
    A[Database brief disruption] --> B[Liveness endpoint calls database]
    B --> C[Probe fails across multiple Pods]
    C --> D[Kubelet restarts containers en masse]
    D --> E[Connection pools and in-process state are lost]
    E --> F[Replicas initialize and reconnect simultaneously]
    F --> G[Newly recovered database is hit by load spike]
    G --> H[Recovery time is prolonged]
    H --> A
```

This is a failure amplification loop. Restarts help when a process is stuck and cannot self-recover; restarts are not the default remedy for every dependency error. Kubelet backoff can slow the restart cadence, but it does not replace timeouts, retries, and circuit breakers at the application layer.

## Coordinating Readiness with Rollouts and Autoscaling

Readiness affects whether a Pod receives traffic and counts as ready during a rollout. Deployments typically wait for new Pods to reach Ready before continuing to replace old Pods per the update strategy. If readiness checks a disrupted dependency, rollouts can stall even though the application process started successfully.

When all Pods become `NotReady`, a Service may have no ready endpoints left. That may be right if the application cannot handle any requests; however, if the application can still serve partial functionality, overly broad readiness can cause unnecessary loss of availability. Clearly define which contract "Ready" means an instance satisfies, rather than simply "every dependency is green."

Autoscaling also needs to be evaluated alongside dependencies. If an API scales from 5 to 50 Pods, total database connections may increase tenfold. An HPA based on CPU or request rate does not automatically know the database is nearing its connection limit. You may need max replica limits, per-Pod connection pooling, queue-based scaling, or custom metrics reflecting dependency capacity.

Readiness is not a direct signal for HPA to scale down replicas. It mainly affects traffic routing and rollout state; HPA uses configured metrics to decide replica counts. If a slow dependency makes Pods unready, inspect autoscaling behavior separately to avoid having the system keep scaling up replicas and adding load onto a weakened dependency.

## Distinguishing Health Probes from Monitoring and Alerting

Probes are node/kubelet-level workload lifecycle control mechanisms. Monitoring collects metrics and logs so operators can observe trends, while alerting detects conditions requiring response. A health endpoint returning `200` does not prove the entire system is healthy; an endpoint returning `503` also does not automatically indicate the container needs restarting.

Also track:

- Liveness/readiness/startup probe failure rates by Pod and container.
- Restart counts, `lastState`, exit codes, and container reasons.
- Counts of Ready/NotReady Pods and ready endpoints on the Service.
- Health endpoint response times and timeout rates.
- Dependency status: latency, error rate, connection count, queue depth, and circuit breaker state.
- Rollout duration, updated replica counts, and available replica counts.

These metrics help distinguish a genuinely hung process from a failing dependency, overly sensitive probe settings, or an application that has not finished initializing.

## Diagnosing When Pods Restart or Lose Readiness

When observing continuous container restarts, first determine which probe failed and why kubelet terminated the container. Do not rely solely on overall Pod status.

```bash
# View Pods, status, and restart counts
kubectl get pods -n production -o wide

# View probes, events, and container Last State
kubectl describe pod <pod-name> -n production

# Read logs from the current run
kubectl logs <pod-name> -n production -c api

# Read logs from the container before the most recent restart
kubectl logs <pod-name> -n production -c api --previous

# View Pod conditions and container statuses
kubectl get pod <pod-name> -n production -o yaml

# Check Service endpoints
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api

# Check rollout
kubectl rollout status deployment/orders-api -n production
```

In `kubectl describe pod`, watch for events like `Liveness probe failed`, `Readiness probe failed`, or `Startup probe failed`. Inspect `Last State`, `Reason`, `Exit Code`, start/finish times, and `--previous` logs to determine whether the container was terminated by kubelet or exited on its own.

| Symptom | Interpretation | Investigation path |
|---|---|---|
| `Liveness probe failed` then restart count rises | Kubelet terminated the container after liveness exceeded failure threshold | Check whether the endpoint calls dependencies, timeouts, deadlocks, and resources |
| `Readiness probe failed`, restart count unchanged | Container still runs, but Pod is not ready to receive traffic | Check essential dependencies, readiness endpoint, and EndpointSlices |
| `Startup probe failed` then restart | Application did not report initialization complete within allowed budget | Check startup duration, migrations, warm-up, and probe thresholds |
| Probe timeouts spike under high load | Health endpoint slowed by CPU/thread contention or overly heavy checks | Check resource limits, endpoint latency, and probe load |
| Multiple Pods go NotReady together during a dependency error | Readiness may depend too broadly on the same dependency | Identify which features genuinely cannot be served and whether degraded mode exists |
| Multiple Pods restart together during a dependency error | Liveness may be reflecting dependency errors instead of process errors | Decouple liveness from dependencies; add timeouts/retries/circuit breakers |

When suspecting liveness is checking a dependency, compare health endpoint logs with database/API connection logs and restart timestamps. Inspect the endpoint handler code: does it make network calls, open new connections, or run queries on every probe? If so, consider moving that check to readiness or diagnostics depending on the serving contract.

## Workflow for Designing and Testing Health Checks

1. **Identify application states:** list initialization completion criteria, signs the process cannot self-recover, and conditions under which the instance can receive traffic.
2. **Separate endpoints:** create startup, liveness, and readiness with distinct semantics; avoid sharing one endpoint that runs all dependency checks.
3. **Identify required dependencies:** classify which dependencies are needed for every request, which serve only one feature, and which can be substituted by cache/queue.
4. **Set timeouts and thresholds:** measure real response times and choose appropriate `timeoutSeconds`, `periodSeconds`, `failureThreshold`, and `successThreshold`.
5. **Test dependency outages:** in a test environment, simulate database or external API timeouts; verify containers do not restart solely because a dependency fails temporarily.
6. **Test process failures:** simulate a deadlock or make the liveness endpoint fail; verify kubelet restarts the container under the right conditions.
7. **Test slow startup:** increase warm-up time; verify the startup probe allows completion within budget and liveness does not intervene prematurely.
8. **Test readiness:** make an instance unable to serve; verify the Pod transitions to NotReady and Service endpoints update properly.
9. **Test recovery:** restore the dependency; verify bounded retries, circuit breakers closing, and readiness returning stably to Ready.
10. **Observe rollouts and autoscaling:** verify Pod replacements and replica scale-ups do not create connection surges onto dependencies.

## Integrated Scenario: Temporary Database Disruption

A system has three API replicas. The primary database performs a failover lasting about 30 seconds. During this period, connection pools lose connectivity and write requests cannot complete.

An appropriate design may include:

- Liveness only checks the API's event loop and internal processing capability; it does not call the database.
- Readiness checks whether the application can serve requests exposed by the Service. If every request requires the database, readiness can fail after a short timeout; if the application supports reading from cache and only certain write operations are affected, the instance can stay Ready and return controlled errors for write operations.
- The application uses connection timeouts, bounded retries, exponential backoff, and jitter; it does not continuously open new connections while the database is failing over.
- A circuit breaker temporarily stops requests to the database after crossing an error threshold and allows controlled retries.
- Once the database recovers, the connection pool opens new connections at a bounded rate; the application retries operations that are safe to retry.
- Metrics and alerts record dependency outage duration, connection failures, query latency, Pod readiness, and restart counts.

```mermaid
flowchart TD
    A[Temporary database failover] --> B[API keeps process running]
    B --> C[Timeouts and bounded retries]
    C --> D[Circuit breaker reduces requests to dependency]
    D --> E{Can API still serve any requests?}
    E -->|Yes, in degraded mode| F[Keep Ready per serving contract]
    E -->|Cannot serve| G[Readiness transitions to NotReady]
    F --> H[Database recovers]
    G --> H
    H --> I[Reconnect with backoff and jitter]
    I --> J[Readiness returns to Ready when conditions met]
    J --> K[Traffic continues normally]
```

The desired outcome is that processes are not restarted merely because the database experienced a disruption. Kubernetes continues managing the Pod lifecycle; the application handles dependency errors; readiness controls traffic reception according to real capability; monitoring informs operators when the system degrades and recovers.

## Final Selection Principles

Use liveness to detect processes needing restarts, readiness to decide whether an instance should receive traffic, and startup to protect the initialization phase. Transient dependencies should be handled with timeouts, bounded retries, backoff, circuit breakers, and business-appropriate degraded serving modes.

Before deploying probes to production, clearly establish what happens when a probe fails. If liveness fails, the container can be terminated and restarted; if readiness fails, the Pod can be removed from Service endpoints; if startup fails, the container does not advance to normal probing. When these impacts are understood in advance and both process failures and dependency failures are tested, health checks enable Kubernetes to self-heal at the right time without amplifying a transient hiccup into a system-wide outage.
