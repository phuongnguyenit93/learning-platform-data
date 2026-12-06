# Designing Check Endpoints That Accurately Reflect Measured State

In the DEVOPS_ORCHESTRATION_FUNDAMENTALS module, workloads need health checks so Kubernetes knows when an application has finished initializing, when it can receive traffic, and when a process is no longer functioning properly. These three states have different meanings. Using a single endpoint that returns an error for every situation can cause the system to restart Pods when only a dependency has a temporary issue, or continue sending traffic to an unready Pod.

Kubernetes provides three main probe types: startup, readiness, and liveness. Each answers a distinct question and triggers a different action. Good endpoint design starts by defining the state to measure, and only then choosing the protocol, response codes, check interval, and failure threshold.

## 1. Three Health Questions Are Not the Same

- **Startup:** has the application finished initializing and can it begin being checked under normal operating conditions?
- **Readiness:** at this moment, can the Pod receive and process the type of traffic that the Service exposes?
- **Liveness:** is the process still alive and able to continue making progress, or has it entered a state requiring a restart?

| Probe | State to measure | On failure | Restarts container? |
|---|---|---|---|
| Startup | Initialization process completed | Kubelet keeps retrying until failure threshold is reached | Yes, when failure threshold is exceeded |
| Readiness | Container/Pod can receive traffic | Pod is marked unready; normal serving endpoint is removed or marked unavailable | No |
| Liveness | Process still operates per internal criteria | Kubelet terminates container after failure threshold | Yes, depending on restartPolicy; standard Deployment workloads use Always |

Readiness failure does not mean the application is dead. An API might still be running while unable to connect to a database needed to serve requests. In that case, stopping new requests to the Pod is usually more appropriate than restarting repeatedly.

Liveness failure has a stronger impact because it instructs kubelet to terminate the container. If the root cause is simply an external database undergoing maintenance, restarting every Pod will not fix the database and can create extra connection load when the system recovers.

## 2. Designing Three Endpoints with Clear Contracts

An HTTP application can provide three internal paths:

| Endpoint | Success | Failure | What is checked |
|---|---|---|---|
| /health/startup | 200 | 503 | Configuration loaded, required migrations/initialization complete, internal resources ready |
| /health/ready | 200 | 503 | Application can serve new requests; not in drain mode; required dependencies capable of serving |
| /health/live | 200 | 503 | Process making progress; event loop or main processing mechanism not unrecoverably hung |

This is an illustrative contract. Response codes may vary by application, but must be consistent and easy to understand. For Kubernetes HTTP probes, status codes from 200 to 399 are considered successful. Therefore, check endpoints should return 200 directly when passing and 503 when failing, avoiding 302 redirects that could cause an unclear state to be treated as success.

Endpoints should:

- Respond quickly with a clear time limit.
- Not execute heavy queries or generate large load each time kubelet checks.
- Not require user cookies or interactive login.
- Not return passwords, tokens, connection strings, stack traces, or sensitive infrastructure information.
- Reflect current state rather than merely returning 200 because the process can accept HTTP connections.
- Have metrics/logs explaining why it is unready without exposing sensitive details via the endpoint.

If endpoints require a separate port, expose that port only within the appropriate node/cluster network scope. Do not publish internal diagnostic endpoints to the Internet unnecessarily.

## 3. Startup Probe: Distinguishing Slow Initialization from a Hung Process

An application may need time to read configuration, load models, restore data, run migrations, or build connection pools. During this interval, readiness and liveness may not yet pass even though the process is still initializing normally.

A startup probe gives the application dedicated startup time. When a Pod has a startup probe, kubelet does not run readiness and liveness probes for that container until the startup probe succeeds. If the startup probe fails consecutively beyond the failure threshold, kubelet terminates the container; the restart policy determines whether it restarts.

For example, an application needs up to roughly 150 seconds to load data:

~~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 30
~~~~

The check budget is approximately 30 cycles times 5 seconds, or around 150 seconds; initial probe timing, per-check handling time, and actual scheduling may cause observed time to differ slightly. Choose values based on initialization times measured under realistic load and node conditions, with reasonable headroom.

The startup endpoint should only return success when mandatory steps for the process to operate have completed. Do not wait on an optional dependency if the application can still start and serve core functionality without it.

## 4. Readiness Probe: Deciding Whether the Pod Receives Traffic

Readiness reflects the ability to accept new requests at check time. A Pod may be Running yet not Ready because the application is still initializing, loading config, draining, or unable to reach an essential dependency.

When a readiness probe fails, kubelet marks the container unready. The Pod's Ready status is also affected; the EndpointSlice of a Service selecting the Pod usually reflects that the endpoint is no longer Ready to receive normal traffic. The Service data plane and proxies need time to synchronize endpoint status, so some connections may still exist during the transition.

Readiness should check conditions genuinely required to accept new requests:

- Required configuration has been loaded and validated.
- The application has opened its listener and can process requests.
- Connection pools to essential databases or brokers are ready if every request needs that dependency.
- The Pod is not in draining or shutdown state.
- Internal queues have not exceeded a threshold where the application can no longer accept more work.

Not every dependency belongs in readiness. If an email-sending service fails while the API can still accept orders and write tasks to a queue, readiness does not necessarily need to fail. If a database is required to process every request, readiness can reflect inability to use the database. Clearly define the scope of traffic the Pod claims to be able to serve.

Readiness is a Pod/container-level state, typically affecting all Service endpoints selecting that Pod. If an application has multiple feature groups with different dependencies, a single boolean readiness may be too coarse. You can split workloads or Services by function, or let the application return controlled errors for a degraded feature rather than removing the entire Pod from all traffic paths.

## 5. Liveness Probe: Only Checking Conditions Requiring Restart

Liveness should detect states where the process is no longer making progress and needs to be restarted, such as a deadlock preventing the event loop from processing work or an unrecoverable internal state.

Liveness should not fail simply because:

- An external database is temporarily unreachable.
- A partner API timed out.
- A shared queue or cache is undergoing maintenance.
- The node experiences brief high load while the process still makes progress.
- A specific business request returned an error.

If liveness depends on a database, a database outage can cause all Pods to fail probes and restart simultaneously. When new Pods start up, they open connections to the failing database again, amplifying a connection storm and slowing system recovery.

A good liveness endpoint typically checks lightweight internal state: the process still responds, the event loop still processes callbacks, main workers are not deadlocked, and critical internal invariants hold. If the health handler runs on a completely separate thread independent of the main processing path, it might return 200 even when the worker pool is actually hung; design the measurement so it accurately represents the application's ability to make progress.

When liveness fails enough times, kubelet terminates the container. With a Deployment having restartPolicy Always, the container is restarted within the same Pod; the Pod is not necessarily deleted and recreated. Repeated restarts can lead to CrashLoopBackOff, where kubelet increases the wait time between restarts.

## 6. Why Avoid a Single Deep Health Endpoint for All Three Probes?

A combined endpoint might check the process, database, Redis, broker, partner APIs, and every dependent service, returning 503 if any component fails. This approach looks comprehensive but often produces undesirable behavior:

- An optional dependency failure removes Pods from the Service even though most features still work.
- A shared dependency failure makes every Pod fail readiness or liveness simultaneously.
- Liveness triggers mass restarts when the root cause lies outside the container.
- An endpoint calling many dependencies every few seconds adds load right when the system is degraded.
- A random timeout causes Pod Ready/NotReady status to flap continuously.

Separate the three purposes. Startup confirms initialization. Readiness evaluates ability to serve new requests under the service contract. Liveness evaluates internal progress and decides on restarts. Deep diagnostics can be a separate endpoint or dashboard, accessed under control and not wired directly to liveness.

## 7. Probe Parameters and Their Meaning

Kubernetes supports the following main parameters:

| Parameter | Default | Meaning |
|---|---:|---|
| initialDelaySeconds | 0 | Wait before the first probe; a startup probe is usually more appropriate for slow-starting apps |
| periodSeconds | 10 | Interval between probe executions |
| timeoutSeconds | 1 | Maximum time to wait for a single probe |
| failureThreshold | 3 | Consecutive failures to consider the probe failed |
| successThreshold | 1 | Consecutive successes to restore successful status |

For startup and liveness probes, successThreshold must be 1. Readiness probes can use successThreshold greater than 1 to avoid marking Ready immediately after a flaky single success.

Readiness may need a low failureThreshold to remove Pods from traffic early when they can no longer serve. Liveness should have enough threshold tolerance for jitter, GC pauses, and high load to avoid unnecessary restarts. Startup should have a budget sufficient for the largest measured initialization time.

Do not simply multiply periodSeconds by failureThreshold and treat it as an exact deadline. Probes also involve timeouts, scheduling latency, start times, and execution state. Test with timestamped logs and observe actual elapsed time from when the endpoint starts failing until kubelet changes status or restarts the container.

## 8. Complete Deployment Configuration Example

The following manifest illustrates three separate endpoints for an API. The application is assumed to listen on an HTTP port named http:

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: ghcr.io/example/catalog-api:2.1.0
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
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 1
            failureThreshold: 2
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~~

In this configuration, the startup probe gives the application roughly 150 seconds to initialize based on the expected schedule. After startup succeeds, readiness and liveness begin operating. Readiness requires two consecutive successes before returning the Pod to ready state; two consecutive failures make the Pod unready. Liveness requires three consecutive failures before kubelet terminates the container.

The numbers are only a starting point. Tune them according to startup time, endpoint latency, load, GC, and the application's recovery objectives. If the health endpoint is throttled because CPU limits are too low, probes may time out even though the application is not broken; examine both resource metrics and logs before raising thresholds.

## 9. HTTP Probes and Response Codes

An HTTP probe sends a request to the configured Pod IP and port. Kubelet treats status codes from 200 to 399 as success. Therefore:

- Return 200 when the measured condition passes.
- Return 503 when startup is incomplete or the application cannot yet receive traffic.
- Return 503 for liveness when the process is no longer making progress and needs a restart.
- Avoid returning 302/307 from health endpoints; redirects can be treated as success.
- Do not return 401/403 due to endpoints requiring login if kubelet is not configured with a matching authentication mechanism.

Example response contract:

~~~~text
GET /health/live
200 OK
{"status":"ok"}

GET /health/ready when required database is not ready
503 Service Unavailable
{"status":"not_ready"}
~~~~

The response body should contain minimal information. Kubelet primarily relies on the probe result; operators need separate logs or metrics to know why readiness failed. Do not return details such as database hostnames, secret names, connection strings, or stack traces.

HTTP probes support declaring request headers. If the application routes by Host header, you can configure the Host header rather than changing the probe's target address. Avoid making health endpoints rely on complex host routing or redirects across an external domain.

## 10. TCP, Exec, and gRPC Probes

Not every application has an HTTP endpoint. Kubernetes supports other probe types:

| Probe type | Check mechanism | Suitable for | Limitations |
|---|---|---|---|
| HTTP GET | Sends request and inspects status code | Web/APIs with health endpoints | Does not prove all business logic works |
| TCP socket | Attempts to open TCP connection to port | Database proxies or servers without HTTP health endpoints | Open port does not prove application processes requests correctly |
| Exec | Runs command inside container; exit code 0 is success | Applications with an internal checking CLI | Costs process resources and command must exist in the image |
| gRPC | Calls gRPC Health Checking Protocol | gRPC services implementing the health service | Must follow protocol; native probe config has TLS/auth limits and uses numeric port |

TCP probe example:

~~~~yaml
livenessProbe:
  tcpSocket:
    port: 5432
  periodSeconds: 10
  failureThreshold: 3
~~~~

The example above only confirms a TCP connection can be opened to port 5432. It does not prove the database has finished recovering, accepts queries, or can commit transactions. If serving capability needs evaluation, use an appropriate application or database health protocol and clearly decide whether to bind the result to readiness or liveness.

Exec probe example:

~~~~yaml
readinessProbe:
  exec:
    command:
      - /app/bin/healthcheck
      - --mode=ready
  periodSeconds: 5
  timeoutSeconds: 2
~~~~

The command must exist in the image, finish quickly, and return reliable exit codes. Avoid commands that make network calls or run heavy queries on every cycle.

For gRPC, native probes use the gRPC Health Checking Protocol. The application must implement the health service and update the corresponding service status. The probe configures a numeric port; if TLS or special authentication metadata is required, check the limits of native gRPC probes and consider another suitable health endpoint solution.

## 11. Readiness and Service Endpoints

Services select Pods via label selectors. Readiness affects the endpoint status published in EndpointSlices; unready endpoints are normally not used for regular Service traffic. However, readiness does not immediately close already established TCP connections. Proxies, conntrack, and clients may still hold open connections to the Pod.

A multi-container Pod is typically considered Ready only when all relevant containers are ready and configured readiness gates also pass. If a sidecar proxy is not ready, the Pod may not receive traffic even though the main application container returns 200. When diagnosing, check the status of each container and the Pod's Ready condition.

A Service can use publishNotReadyAddresses in certain peer-discovery cases, such as a StatefulSet needing to find unready members to bootstrap. This setting changes how endpoints are published and requires careful consideration; do not apply it to Services serving regular client traffic without understanding the consequences.

## 12. Dependency Checks: How Deep Should Checks Go?

A dependency should appear in readiness when its absence prevents the Pod from serving the kind of requests that Service receives. For example:

- An order read/write API needs the database to handle every request: the database connection pool can be a readiness condition.
- An API can accept requests and store tasks in a queue even when an email provider fails: the email provider may not need to fail readiness.
- A cache only accelerates reads while the database still responds: cache disconnection may degrade performance without necessarily making the Pod unready.
- A read-only service during write-system maintenance: define readiness according to the serving capability of the specific endpoint/Service, without conflating all features.

Do not check a dependency using a heavy query on every probe. You can maintain connection status from the connection pool, use a lightweight check with a timeout, or update health state asynchronously. Avoid having all Pods execute a burst of health queries simultaneously as soon as a dependency recovers.

If a shared dependency fails, all Pods may go NotReady simultaneously. This can be the right outcome if no Pod can serve requests, but separate observability is needed to distinguish application bugs from dependency outages. Liveness should still reflect internal progress rather than mirroring readiness.

## 13. Initialization and Readiness for Stateful Applications

Stateful applications may need to replay logs, synchronize data, elect a leader, or join a quorum before receiving traffic. Startup should reflect that local initialization is complete; readiness should reflect whether the current role is eligible to serve requests.

For example, a database replica may have started its process while still replaying logs. Startup should not succeed until local recovery is finished. Afterward, a follower can be Ready for peer traffic while unsuitable for write requests. A new leader can be Ready for client writes once confirmed by the protocol and able to commit according to system rules.

Do not let liveness fail just because a replica has not been elected leader. Being a follower is a valid state, not a hung process. If every follower restarts because it is not the leader, the cluster may never form a stable quorum.

For systems with multiple traffic types, you can separate peer Services and client Services, use separate endpoints/routing, or have the application reject inappropriate operation types. Pod readiness remains a shared state; design endpoint publication and replica roles clearly.

## 14. Graceful Shutdown and Transitioning Readiness to False

When a Pod is deleted or rolled out, Kubernetes places the Pod into terminating state and EndpointSlices are updated to reflect that the endpoint is no longer Ready for normal traffic. Applications still need to handle open connections and propagation delays across network components.

An application can proactively transition readiness to false upon receiving a shutdown signal or beginning to drain:

1. Set a draining flag so the readiness endpoint returns 503.
2. Stop accepting new requests or jobs.
3. Wait an appropriate interval for EndpointSlices and proxies to update.
4. Finish in-flight requests, transactions, or streams.
5. Close listeners and dependencies before the termination grace period expires.

Do not use liveness to signal draining state; if liveness returns an error, kubelet may terminate the container even while the application is gracefully completing requests. Shutdown should coordinate with preStop, SIGTERM, and terminationGracePeriodSeconds.

## 15. Common Anti-Patterns

| Anti-pattern | Consequence | Better design |
|---|---|---|
| Using one /health checking every dependency for both readiness and liveness | Dependency failure causes mass restarts | Separate startup, readiness, and liveness by goal |
| Liveness depending on database or partner APIs | Restart storm when external systems fail | Liveness only checks internal progress |
| Readiness always returning 200 while process is alive | Traffic reaches Pods unable to serve | Check configuration, initialization, drain, and essential dependencies |
| Probe running heavy queries | Adds load when the system is already degraded | Use lightweight checks with timeouts and updated state |
| Probe timeout too short | False negatives under high node load or GC pauses | Measure latency and set timeout with headroom |
| Missing startup probe or budget too low | Slow-starting apps get restarted | Use startup probe with a data-backed budget |
| Endpoint returning redirects | 3xx can be treated as success | Return 200 or 503 directly |
| Health endpoint exposing error details publicly | Leaks internal information | Return minimal status; keep diagnostics in controlled logs/metrics |
| Using TCP probe to conclude business logic is healthy | Port is open but app does not process properly | Use appropriate health protocol or HTTP endpoint |

## 16. Diagnosing Probe Failures

When a Pod restarts continuously or is not Ready, check probe status and root cause before increasing thresholds:

~~~~bash
# View Pods, nodes, and restart counts
kubectl get pods -l app=catalog-api -n shop -o wide

# View probes, container status, and Events
kubectl describe pod <pod-name> -n shop

# View current logs
kubectl logs <pod-name> -c api -n shop

# View previous run logs if the container restarted
kubectl logs <pod-name> -c api -n shop --previous

# View rollout status
kubectl rollout status deployment/catalog-api -n shop

# View endpoints published by the Service
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=catalog-api -o yaml

# Check node and Pod resources
kubectl top pod -n shop
kubectl top node
~~~~

In Events, look for messages like Startup probe failed, Readiness probe failed, or Liveness probe failed. Correlate timestamps with application logs, CPU throttling, memory pressure, GC pauses, and dependency errors.

| Symptom | What to check |
|---|---|
| Startup probe failed | Initialization time, config, migrations, volumes, DNS/required dependencies, and startup budget |
| Readiness failed while container keeps running | Essential dependencies, draining state, connection pools, queue saturation, and endpoint logic |
| Liveness failed then container restarted | Deadlock, event loop, endpoint timeout, CPU throttling, GC pauses, and overly short timeout |
| Pod Ready but requests still fail | Overly shallow readiness contract, Service selector, EndpointSlice, proxy, application, and dependencies |
| Pod flapping Ready/NotReady | Low probe threshold, flaky dependency, timeout lacking headroom, or unstable health state |
| Probe timeout under high node load | CPU/memory pressure, limits, scheduling contention, and endpoint handling time |

Do not increase failureThreshold to mask errors before knowing the cause. Raising thresholds can be appropriate once normal jitter has been measured, but it can also slow down incident detection. Any change should be evaluated against the workload's recovery objectives and fault tolerance.

## 17. Observing Health Beyond Probes

Probes are only control signals for kubelet and Service endpoints. They do not replace monitoring, alerting, logs, traces, or user-perspective synthetic checks.

Also monitor:

- Probe failure rate by type and by Pod.
- Container restart counts and time spent in CrashLoopBackOff.
- Time from Pod start to startup success and Ready.
- Ratio of Ready Pods to desired replicas for the workload.
- Latency and error rate of business endpoints.
- Errors and latency of critical dependencies.
- CPU throttling, memory working set, OOMKilled, and node pressure.
- Drain duration and number of interrupted requests/streams during rollouts.

A readiness endpoint returning 200 does not prove users can complete transactions from the Internet. External synthetic monitoring must verify the actual path through DNS, load balancer, gateway, and application; internal probes help Kubernetes manage the Pod lifecycle.

## 18. Health Endpoint Design Workflow

When designing for a new workload, proceed in order:

1. List initialization phases and define startup completion criteria.
2. Identify the request types the Service sends to the Pod and which dependencies are truly required to process them.
3. Determine which internal state indicates the process is no longer making progress and needs a restart.
4. Create separate endpoint contracts for startup, readiness, and liveness; define success/failure codes.
5. Choose HTTP, TCP, exec, or gRPC based on protocol and required check capability.
6. Measure endpoint response times, startup times, and normal latency under load.
7. Select period, timeout, failureThreshold, and successThreshold based on recovery objectives.
8. Test dependency outages, slow startup, deadlocks, CPU throttling, and shutdown/rollout.
9. Verify EndpointSlices and Service behavior when readiness changes state.
10. Add logs/metrics explaining probe failures without exposing sensitive data.

## 19. Key Takeaways

- Startup confirms the application finished initializing; readiness confirms it can receive traffic; liveness confirms the process is making progress and whether a restart is needed.
- A startup probe delays readiness and liveness until startup succeeds.
- Readiness failure removes the Pod from normal ready endpoints; it does not restart the container.
- Liveness failure causes kubelet to terminate the container after the failure threshold; the restart policy decides subsequent behavior.
- Essential dependencies can affect readiness; optional dependencies or external errors should generally not fail liveness.
- HTTP probes treat codes 200–399 as success; health endpoints should return 200/503 directly and avoid redirects.
- TCP probes only verify an open port; exec and gRPC probes require matching commands or health protocols.
- Timeouts and thresholds must be based on real measurements; overly sensitive probes cause false positives, while overly loose probes delay failure detection.
- Probes are internal control signals that must be paired with monitoring, logging, tracing, and synthetic checks.

When endpoints accurately reflect the measured state, Kubernetes can wait for applications to initialize, route traffic only to ready Pods, and restart processes that have genuinely lost the ability to progress. This reduces disruptions caused by faulty probes and makes workload self-healing behavior more predictable.
