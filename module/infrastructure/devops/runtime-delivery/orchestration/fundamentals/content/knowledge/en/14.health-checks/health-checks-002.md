# The Role of Startup, Liveness, and Readiness Checks

## Why Do Workloads Need Health Checks?

A container in the Running state does not guarantee that the application inside has finished initializing or can serve requests. The process might be loading data, opening connections, initializing caches, running preparation steps, or waiting for a required resource. An application can also hang after starting up, or remain running while temporarily ineligible to receive additional traffic.

Kubernetes provides three probe types so kubelet can evaluate different aspects of a container:

- **Startup probe** determines whether the application has completed its startup phase.
- **Liveness probe** determines whether the container is still operating according to application criteria or needs to be restarted.
- **Readiness probe** determines whether the container is ready to receive traffic.

These three probe types have distinct purposes. Startup protects slow-starting applications from premature liveness checks. Liveness helps detect hung or unrecoverable processes. Readiness controls whether a Pod is included in the endpoint set serving traffic. Choosing the wrong probe or configuring overly strict thresholds can cause continuous restarts, mistakenly remove healthy Pods from a Service, or route traffic to unready Pods.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to understand how kubelet executes probes, how container states affect Pods and Services, and how to design health endpoints and diagnose incidents when probes fail.

## Where Are Probes Executed?

Probes are declared in the configuration of each container within a Pod. Kubelet on the node running the Pod executes checks on the configured schedule and updates the corresponding status. Readiness results affect the Ready condition of the container and Pod; Pod status is then reflected in the endpoint objects used by Services.

~~~mermaid
flowchart TD
    Pod[Pod scheduled to node] --> Kubelet[Kubelet on node]
    Kubelet --> Startup[Startup probe]
    Startup -->|Not yet succeeded| Retry[Keep retrying within limit]
    Retry --> Startup
    Startup -->|Succeeded| Live[Liveness probe]
    Startup -->|Succeeded| Ready[Readiness probe]
    Live -->|Failed enough times| Restart[Restart container]
    Live -->|Succeeded| Running[Container keeps running]
    Ready -->|Succeeded| PodReady[Pod can be in Ready state]
    Ready -->|Failed| NotReady[Pod not ready]
    PodReady --> Endpoints[EndpointSlice / Service]
    NotReady --> Endpoints
~~~

The diagram illustrates the logical relationship. When a startup probe is present, kubelet does not run liveness and readiness probes for the container until the startup probe succeeds. Afterward, liveness and readiness operate independently according to their schedules. Probes run at the container level; Pod readiness can also depend on the readiness of other containers and readiness gates if the Pod uses them.

## Startup Probe: Confirming the Startup Phase Is Complete

Some applications need a long or variable startup time. For example, a database might need log recovery, a Java application might need to load many libraries, or a search service might need to load metadata and build an in-memory index. If a liveness probe begins checking too early, the application is still initializing normally, yet the probe can fail and cause the container to restart continuously.

A startup probe solves this situation. When a startup probe is declared, kubelet only starts liveness and readiness after the startup probe succeeds. If the startup probe fails consecutively up to **failureThreshold**, kubelet terminates the container and handles restarting according to the Pod's restart policy.

For example, an application needs up to roughly five minutes to complete initialization. You can configure a startup probe with a 10-second period and allow 30 consecutive failures:

~~~yaml
startupProbe:
  httpGet:
    path: /startup
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 30
~~~

The startup time budget for this configuration is approximately 300 seconds, not counting slight variations from probe start timing and node scheduling. If the application needs more time, review the retry count, period, and root causes of slow startup instead of increasing the threshold indefinitely.

The **/startup** endpoint should return success when required process initialization steps have completed. It does not necessarily have to prove every external service is healthy. If the application cannot complete startup while a dependency is unavailable, determine whether that is a true requirement or if the application can start first and reconnect later.

The startup probe only matters during startup. Once it succeeds, it stops checking and liveness/readiness take over subsequent duties.

## Liveness Probe: Determining When to Restart a Container

A liveness probe answers the question: **is the process inside the container still working well enough to keep running?** If the probe fails consecutively up to **failureThreshold**, kubelet terminates the container. For typical workloads such as Pods managed by a Deployment, the restart policy is Always, so the container is restarted within the Pod.

Liveness is suited for detecting failures that restarting the process can resolve, such as:

- An event loop that is deadlocked and no longer processing work.
- A process stuck in a hung state without self-recovery.
- An internal component failure leaving the application unable to continue.
- The application no longer responding on its local health endpoint.

Example:

~~~yaml
livenessProbe:
  httpGet:
    path: /live
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

In this example, three consecutive failed checks cause kubelet to restart the container. Liveness is not a mechanism to fix application bugs. If the image has a logic bug or misconfiguration, the container may keep failing after each restart and enter CrashLoopBackOff.

### Do Not Use Liveness to Check Every Dependency

A common design mistake is making the liveness endpoint return failure when a database, cache, or external API is temporarily unreachable. When the dependency suffers an outage, every replica of the application may restart simultaneously. That generates extra connections, startup load, and pressure on the failing dependency, widening the outage.

Liveness should focus on the process's ability to continue operating on its own. If a database temporarily loses connectivity but the application can retry and recover, liveness should still succeed. Readiness can reflect that the application is currently unable to serve requests requiring the database, depending on how the application is designed.

Also avoid an overly simplistic liveness endpoint that only checks whether the HTTP process still replies while the main processing worker is deadlocked. The health endpoint should measure meaningful internal state, yet remain lightweight, fast, and free of complex added dependencies.

## Readiness Probe: Determining When to Receive Traffic

A readiness probe answers the question: **is the container ready to handle client requests?** When a readiness probe fails, the container is not restarted solely for that reason. Instead, the container and Pod are marked unready; the corresponding endpoint is typically not selected to receive traffic via a Service.

Readiness is useful in situations such as:

- The application is running but still loading configuration or data.
- Connections to required dependencies have not yet been established.
- Connection pools or caches need preparation time.
- The application is overloaded and wants to pause receiving new requests.
- A replica needs to complete synchronization before serving read queries.

Example:

~~~yaml
readinessProbe:
  httpGet:
    path: /ready
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 2
~~~

With this configuration, two consecutive successful checks are required to return the container to the ready state; two consecutive failures mark the container unready. A readiness probe can use **successThreshold** greater than 1 to reduce state flapping when an endpoint is unstable. Liveness and startup probes require **successThreshold** equal to 1.

### How Does Readiness Affect Services?

A Service selects Pods based on a selector, and EndpointSlices reflect the associated endpoints and their readiness states. When a Pod is not Ready, the endpoint typically has the condition **ready: false**, so the data plane does not select that Pod for new connections under standard Service behavior.

Readiness does not delete Pods and does not stop containers. A Pod can remain in the Running state while Ready is false. If every replica of a Service is unready, the Service may have no suitable endpoints left to serve traffic.

There are some exceptions and special configurations, such as Services using **publishNotReadyAddresses**; therefore, during investigation, inspect the actual Service and EndpointSlices rather than relying solely on Pod status.

## Comparing the Three Probe Types

| Criterion | Startup probe | Liveness probe | Readiness probe |
| --- | --- | --- | --- |
| Question | Has the application finished starting up? | Is the process still operating properly? | Can the application receive traffic yet? |
| Active period | During the startup phase | After startup probe succeeds, or from the start if no startup probe exists | After startup probe succeeds, or from the start if no startup probe exists |
| When threshold failures occur | Container is terminated and restarted per restart policy | Container is terminated and restarted per restart policy | Container/Pod is marked unready |
| Directly removes from Service endpoints? | Not its direct purpose; container hasn't passed startup so it isn't ready | No; container restarts and readiness reflects status | Yes, endpoints normally do not receive traffic when Pod is unready |
| Suitable scenario | Slow-starting applications | Deadlock or unrecoverable state | Not yet capable of serving requests |

A container may need all three probes. They do not replace one another: startup bounds initialization time; liveness decides when a restart helps; readiness controls traffic eligibility.

## Probe Execution Methods

Kubernetes supports multiple checking methods. Choose the method that accurately reflects the condition to verify.

### HTTP GET

Kubelet sends an HTTP GET to the container's address and port. An HTTP response considered successful per probe rules counts as passing; error responses, timeouts, or connection failures count as failing.

HTTP probes are suitable when the application has dedicated health endpoints such as **/startup**, **/live**, and **/ready**. Endpoints should respond quickly without heavy queries or side-effecting operations.

~~~yaml
readinessProbe:
  httpGet:
    path: /ready
    port: 8080
    scheme: HTTP
  periodSeconds: 5
  timeoutSeconds: 2
~~~

A named port can be used instead of a port number if the container declares a matching port name. If the application only serves HTTPS, configure the appropriate scheme.

### TCP socket

Kubelet attempts to open a TCP connection to the specified port. A successful connection counts as a passing probe; if the port is not listening or the connection times out, the probe fails.

TCP probes are useful for services without an HTTP health endpoint, such as certain brokers or databases. However, an open TCP port only proves a process is accepting connections on that port; it does not prove the application is ready to process queries or that data is consistent.

~~~yaml
livenessProbe:
  tcpSocket:
    port: 5432
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

### Exec command

Kubelet runs a command inside the container. Exit code 0 is considered success; a non-zero exit code or timeout is considered failure.

Exec probes are useful when the application provides an internal checking tool or needs to verify a local condition. However, each check spawns a new process inside the container. If run too frequently or if a script does heavy work, the probe can consume resources and increase load.

~~~yaml
readinessProbe:
  exec:
    command:
      - sh
      - -c
      - test -s /var/run/app/ready
  periodSeconds: 5
  timeoutSeconds: 2
~~~

The command above checks that a readiness file exists and is non-empty. This approach is only suitable if the application updates the file reliably and removes or invalidates it when no longer ready. A stale leftover file can cause the probe to report success falsely.

### gRPC health check

For applications implementing the gRPC Health Checking Protocol, Kubernetes can issue a gRPC probe to the container's port. The application must implement the corresponding health service. A service name can be specified to distinguish overall status from individual logical services if the application supports it.

~~~yaml
readinessProbe:
  grpc:
    port: 50051
    service: catalog.v1.CatalogService
  periodSeconds: 5
  timeoutSeconds: 2
~~~

gRPC probe availability depends on the Kubernetes version and cluster requirements. Check the running version and how the application implements health checking before using it.

## Probe Configuration Parameters

A probe has several parameters controlling frequency, timeout, and consecutive successes/failures:

| Field | Meaning | Design notes |
| --- | --- | --- |
| **initialDelaySeconds** | Wait time before starting the probe | Useful when not using a startup probe; avoid setting arbitrarily long waits |
| **periodSeconds** | Time interval between probes | Too short a period increases load; too long delays failure detection |
| **timeoutSeconds** | Maximum time for a single probe | Must be sufficient for a lightweight endpoint under normal conditions |
| **failureThreshold** | Consecutive failures before the probe is considered failed | Determines tolerance for transient errors |
| **successThreshold** | Consecutive successes to transition to success | Can be greater than 1 for readiness; must be 1 for startup/liveness |

Values should be chosen based on startup time and application characteristics. For instance, an application taking 90 seconds to start with a startup probe allowing only about 30 seconds will be restarted before finishing. Conversely, liveness with a long period and overly large failure threshold can delay deadlock detection.

One way to estimate the allowed startup time is:

\[
T_{\text{startup}} \approx \text{failureThreshold} \times \text{periodSeconds}
\]

This is a period-based budget estimate, not an exact guaranteed duration. Probe start time, timeout, and kubelet scheduling also affect actual timing.

Do not configure all probes with the same template set of parameters. Startup may need a large budget, readiness needs fast reaction when the application can no longer serve, and liveness should avoid reacting to a brief self-recoverable error.

## Deployment Example Using All Three Probes

The following example deploys three replicas of a catalog application. The startup probe allows the application up to roughly five minutes to initialize. Once startup succeeds, readiness checks traffic eligibility and liveness monitors process health.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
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
      terminationGracePeriodSeconds: 30
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:v2.1.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /ready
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
              cpu: "1"
              memory: 1Gi
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: shop
spec:
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

The endpoints in the example must be implemented by the application with separate meanings:

- **/startup** returns success when required initialization has completed.
- **/live** returns success when the process can continue processing and is not in a state requiring restart.
- **/ready** returns success when the application can accept requests according to its defined serving contract.

Readiness has **successThreshold: 2**, so a single successful check is not enough to return the container to Ready. This helps reduce flapping when serving status changes briefly. Liveness uses **failureThreshold: 3** to avoid restarts due to a transient check failure.

## Readiness, Rollouts, and Pod Termination

Readiness probes play an important role in rollouts. When a Deployment creates a new Pod, an unready Pod will not become an endpoint receiving normal Service traffic. Once the probe succeeds and the Pod reaches Ready, endpoints are updated to accept connections. The deployment controller can rely on readiness status to continue the rollout according to the declared strategy and limits.

When a Pod is deleted or replaced, Kubernetes updates endpoint status and begins termination. The application should handle stop signals, stop accepting new requests, finish or safely cancel running work, and close connections within the grace period. Readiness does not replace graceful shutdown: a Pod needs to stop receiving new requests while simultaneously handling existing requests as supported by the application.

For applications handling long-running tasks, consider readiness, connection drain time, load balancer/gateway timeouts, and **terminationGracePeriodSeconds**. If a process is terminated before completing work, retry or idempotency mechanisms are needed to avoid losing or duplicating tasks.

## Designing Meaningful Health Endpoints

A good health endpoint should accurately reflect the probe's purpose and not cause significant load. Some principles:

- Separate startup, liveness, and readiness endpoints if each needs to check different conditions.
- Respond quickly; avoid large queries, data scans, or calling external service chains on every probe.
- Liveness focuses on the process's ability to continue on its own; do not restart just because a dependency is temporarily unavailable.
- Readiness reflects actual serving capability, including required dependencies without which the application cannot handle failures.
- Startup confirms necessary initialization steps are done; it does not replace readiness checks.
- Do not include sensitive information, tokens, internal configuration, or stack traces in health responses.
- Ensure endpoints are not blocked by end-user authentication in a way that prevents kubelet from checking them; if custom headers or dedicated access mechanisms are needed, configure them intentionally.
- Test both success and failure scenarios, including dependency disconnection, slow startup, and hung processes.

Some systems use the same endpoint for liveness and readiness. This is simple but only appropriate when both probes truly share the same semantics. If readiness depends on a database while liveness only needs to confirm the event loop is active, sharing an endpoint easily causes temporary database errors to trigger unnecessary restarts.

## Diagnosing Probe Failures

When a Pod is not Ready or a container restarts continuously, start with Pod status, events, and logs. Then identify which probe failed, which endpoint was called, and what condition caused the application to return that result.

Common commands:

~~~bash
# Observe Pod status and restart counts
kubectl get pods -n shop -o wide
kubectl get pods -n shop -w

# View probe configuration, status, and events
kubectl describe pod <pod-name> -n shop
kubectl get events -n shop --sort-by=.lastTimestamp

# Read logs from the current container and previous run
kubectl logs <pod-name> -n shop -c catalog
kubectl logs <pod-name> -n shop -c catalog --previous

# Check endpoints usable by the Service
kubectl get endpointslices -n shop -l kubernetes.io/service-name=catalog
kubectl describe service catalog -n shop
~~~

Common symptoms:

| Symptom | Possible cause | Action |
| --- | --- | --- |
| Startup probe failed | Application starts slowly, wrong endpoint, or init step incomplete | Check startup logs, verify endpoint, and startup budget |
| Liveness probe failed then restart | Process hung, endpoint unresponsive, timeout too short, or dependency mistakenly placed in liveness | Check logs, resources, health handler, and liveness semantics |
| Pod Running but 0/1 Ready | Readiness failed, dependency unready, or misconfigured endpoint | Check events, readiness endpoint, and dependency status |
| CrashLoopBackOff | Container exits repeatedly or is terminated by liveness/startup | Check `--previous` logs, exit code, probes, and configuration |
| Pod Ready but requests still fail | Probe does not check sufficient serving conditions or error is in Service/network/app | Check EndpointSlice, Service, NetworkPolicy, and test actual requests |
| Unstable probe timeouts | Endpoint overloaded, CPU throttled, timeout too low, or node under pressure | Correlate CPU/memory metrics, latency, and health handler load |

Do not simply increase **failureThreshold** when probes fail. First determine whether the endpoint accurately reflects the condition being measured, whether it is blocked by heavy tasks, and whether parameters match normal response times.

## Distinguishing Health Probes from End-to-End Service Monitoring

Kubelet probes primarily answer questions about containers and Pods on a node. They do not prove that users outside the cluster can reach the application, that DNS works on every node, that the database processes transactions properly, or that the entire service chain is error-free.

A production system typically requires multiple observability layers:

- **Container probes:** startup, liveness, and readiness for kubelet to manage container lifecycle and traffic eligibility.
- **Service-level monitoring:** track error rates, latency, request counts, queue depth, and application throughput.
- **Synthetic/end-to-end checks:** issue test requests from a client or external perspective to verify DNS, gateway, authentication, and business flows.
- **Dependency monitoring:** monitor databases, caches, brokers, storage, and external services.

Do not replace end-to-end checks with internal probes. Both types of checks provide different signals and should be correlated when investigating incidents.

## Principles for Selecting and Operating Probes

- Use startup probes for applications with long or variable startup times.
- Use liveness to detect process states that a restart is likely to resolve.
- Use readiness to decide whether a Pod can receive traffic or needs to be temporarily withdrawn from a Service.
- Do not put every external dependency into liveness; avoid creating restart loops when dependent services fail.
- Choose HTTP, TCP, exec, or gRPC based on the application's actual check capabilities.
- Tune period, timeout, and thresholds based on normal latency and recovery time.
- Check EndpointSlices when a Pod is Running but not receiving traffic.
- Combine probes with graceful shutdown, rollout strategies, and end-to-end monitoring.
- Test behavior under slow startup, lost dependencies, overload, and hung processes before going to production.

The startup probe confirms the application has finished initializing; the liveness probe helps kubelet know when to restart the container; the readiness probe controls whether the Pod is placed into service. Properly separating these three purposes helps workloads recover under control, stabilizes rollouts, and avoids unnecessary restarts or traffic drops in a Kubernetes cluster.
