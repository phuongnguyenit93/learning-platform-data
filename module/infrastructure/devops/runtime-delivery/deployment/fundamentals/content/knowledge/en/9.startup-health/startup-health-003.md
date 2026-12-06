# Liveness, Readiness, and Startup Checks

A running application process does not necessarily mean it can serve users. The application may have opened its port while still loading data, finishing database connections, or having a processing thread hung. Conversely, a service may temporarily stop accepting additional traffic while still healthy and not needing a restart. If the deployment platform only checks whether the process exists, it cannot easily distinguish these states.

In container environments, three types of health probes are commonly used to describe three different questions:

- **Startup probe:** has the application finished its startup phase?
- **Liveness probe:** is the process still operating in a way that can self-recover?
- **Readiness probe:** is the instance currently eligible to receive new requests?

The three probes have distinct goals. Using the right type helps the platform know when to wait, when to stop sending traffic, and when to restart a container. In module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, this is a key part of health checking, traffic coordination, and post-release verification.

## 1. Distinguishing the three health states

### Startup: has the application finished starting?

A startup probe checks whether the startup process has completed. It is useful for applications with long or variable startup times, such as:

- A JVM needing time to load classes, initialize the framework, and warm up.
- An application needing to read large datasets or load models into memory.
- A process that must complete internal initialization steps before it can serve.
- A workload needing to complete state recovery before becoming ready.

In Kubernetes, when a Pod has a startup probe, the kubelet does not run liveness and readiness probes for that container until the startup probe succeeds. This prevents a liveness probe from concluding a slow-starting application is hung and restarting it prematurely.

A startup probe does not mean all business preparation steps are complete. The startup endpoint should reflect the mandatory steps for the process to enter a stable operating state. If the application still needs time to safely accept traffic afterward, the readiness probe continues checking that condition.

### Liveness: can the process continue operating?

A liveness probe checks whether the application is in a state that requires a restart. For example:

- The event loop is blocked or the main worker thread is deadlocked.
- Internal processing loops stop making progress.
- The process loses necessary internal state and cannot self-recover.
- The HTTP server still has the port open, but the request dispatcher component is hung.

When a liveness probe fails for the configured number of consecutive times, the kubelet restarts the container. Liveness is therefore a recovery-by-restart mechanism.

Liveness should not depend directly on every external service. If the database temporarily loses connection, the application may still be running and able to reconnect on its own. If liveness treats an unreachable database as a dead application, all replicas may be restarted simultaneously, increasing load during a database outage and creating a failure loop.

### Readiness: can the instance accept new requests?

A readiness probe determines whether a container should receive traffic. When readiness fails, Kubernetes marks the Pod as not ready and removes the Pod from the Service's regular serving endpoints. The container keeps running; Kubernetes does not restart it solely because the readiness probe fails.

Readiness is useful in scenarios such as:

- The application has started but is still warming up caches.
- A mandatory dependency for core functionality is not ready yet.
- The instance is overloaded and should temporarily not receive more requests.
- The application is draining connections in preparation to stop.
- A state synchronization or configuration loading step is incomplete.

Readiness should reflect the instance's serving capability. If a non-essential secondary feature fails while core functions still operate, it is not necessarily right to mark the entire Pod not ready. Readiness scope should align with the application's serving contract.

## 2. Comparing the behavior of the three probes

| Probe | Question | On failure | Restarts container? | Primary effect |
| --- | --- | --- | --- | --- |
| Startup | Has startup completed? | Startup has not succeeded within the allowed window | Yes, after exceeding failure threshold | Protects long startup phases |
| Liveness | Is the process still operating and recoverable? | Consecutive failures exceed threshold | Yes | Triggers restart |
| Readiness | Can the instance accept new requests? | Consecutive failures exceed threshold | No | Stops routing new traffic to the Pod |

The lifecycle can be visualized as follows:

~~~mermaid
flowchart TD
    A["Container starts running"] --> B{"Has startup probe?"}
    B -- "Yes" --> C["Check startup"]
    C --> D{"Startup succeeded?"}
    D -- "Not yet" --> E{"Exceeded failure threshold?"}
    E -- "No" --> C
    E -- "Yes" --> R["Restart container"]
    D -- "Yes" --> F["Start readiness and liveness checks"]
    B -- "No" --> F
    F --> G{"Readiness passes?"}
    G -- "No" --> H["Pod does not receive new traffic"]
    G -- "Yes" --> I["Pod can receive traffic"]
    H --> F
    I --> J{"Liveness passes?"}
    J -- "Failed up to threshold" --> R
    J -- "Passes" --> I
~~~

A Pod can be running yet not ready. This is normal during startup or when the application temporarily cannot accept more traffic. A Pod can also be ready while certain secondary features are unavailable; that depends on how the application defines serving capability.

## 3. Probe check methods

Kubernetes supports several probe methods. Choose the method that fits the protocol and capabilities of the application.

### HTTP GET

Kubelet sends an HTTP GET to the configured address and port. An endpoint returning a success status code in the 200 to 399 range is treated as a probe success; codes outside that range are treated as failure.

~~~yaml
httpGet:
  path: /health/ready
  port: 8080
  scheme: HTTP
~~~

HTTP probes suit web services because they can inspect a dedicated endpoint and let the application return a result based on internal state. The endpoint should not perform heavy work or return configuration details, secrets, or sensitive internal data.

### TCP socket

Kubelet attempts to open a TCP connection to the specified port. A successful connection counts as a probe success.

~~~yaml
tcpSocket:
  port: 8080
~~~

TCP probes are simple and useful when an application has no HTTP health endpoint. However, they only prove the port can accept connections. They do not confirm the application processes requests properly, has finished loading data, or can reach dependencies.

### Exec command

Kubelet runs a command inside the container. Exit code 0 is success; non-zero is failure.

~~~yaml
exec:
  command:
    - /bin/sh
    - -c
    - test -f /tmp/app-ready
~~~

Exec probes are flexible when checking state via local tools or files. However, periodically spawning commands can create load, depend on a shell or binaries inside the image, and be hard to control if scripts are complex. Only use lightweight commands with bounded execution time and clear results.

### gRPC health check

For services using gRPC, Kubernetes can call the health checking protocol on the specified port. The application must implement the corresponding health check protocol.

~~~yaml
grpc:
  port: 50051
  service: orders.v1.Orders
~~~

gRPC probes suit gRPC-native applications and avoid standing up a separate HTTP endpoint solely for health checks. Ensure the service name and status are properly updated by the application.

## 4. Designing health endpoints

An application should separate endpoints by purpose, or at least separate evaluation logic per probe. For example:

| Endpoint | Purpose | Typical conditions |
| --- | --- | --- |
| /health/startup | Confirm mandatory initialization completed | Config loaded, listener initialized, internal recovery steps done |
| /health/live | Confirm process can continue operating | Main event loop/worker progressing, not in deadlock |
| /health/ready | Confirm instance can safely accept new requests | Startup complete, valid config, required resources ready |

Paths are only conventions. Different names may be used as long as semantics are consistent and documented.

### Startup endpoint

The startup endpoint should return success after the steps needed for the application to begin operating have completed. For example, if the application must load a schema cache or finish state recovery before operating, those steps can be part of startup conditions.

Do not make the startup endpoint wait for services not required for all functions. A slow optional dependency should not cause repeated container restarts if the process can still operate safely.

### Liveness endpoint

Liveness should check internal process state. It can use a heartbeat from the main worker, an event loop progress counter, or deadlock state detected by the application.

Avoid running database queries, calling external APIs, or checking a list of dependencies in the liveness endpoint. A dependency outage can trigger simultaneous restarts across replicas, making overload worse.

Liveness should also not always return success just because the HTTP server still accepts requests. If the main processing thread is deadlocked while the health handler runs on another thread, the probe may miss the failure. Choose an internal signal tied to actual recovery capability.

### Readiness endpoint

Readiness should check conditions required to process new requests. For an orders API, conditions might include:

- Production configuration is loaded and validated.
- Database connection pool is usable.
- Queues or services mandatory for the primary flow are reachable.
- The application is not in draining or maintenance mode.
- Capacity limits have not been exceeded to the point where more traffic cannot be accepted.

Avoid checking too many optional dependencies. If readiness depends on a non-essential secondary service, a failure of that service can mark every replica not ready even though the application can still serve most requests.

## 5. Configuring probes in Kubernetes

The following example describes an HTTP application with startup, liveness, and readiness probes:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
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
      terminationGracePeriodSeconds: 40
      containers:
        - name: orders-api
          image: registry.example.com/orders-api@sha256:4d3f...full-digest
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
            failureThreshold: 3
            successThreshold: 1
~~~

Values are only initial examples and need tuning based on the application's actual startup time and behavior.

In this example:

- The startup probe runs every 5 seconds and allows up to 30 consecutive failures before the container is restarted. This window is roughly 150 seconds, excluding details such as start timing and probe execution time.
- Once startup succeeds, liveness and readiness begin operating.
- Three consecutive liveness failures trigger a restart.
- Three consecutive readiness failures mark the Pod unready to receive traffic.
- Readiness requires one consecutive success to return to the ready state under this configuration.

When a startup probe is present, there is no need to set liveness `initialDelaySeconds` very long to protect slow-starting applications. The startup probe provides a dedicated startup window. However, if no startup probe is used, compute `initialDelaySeconds` and thresholds so the application is not restarted before it has a chance to finish starting.

## 6. Understanding timing parameters and thresholds

Key parameters:

| Parameter | Meaning | Effect when choosing values |
| --- | --- | --- |
| initialDelaySeconds | Wait time before the first probe | Too short may check before app starts; too long delays failure detection |
| periodSeconds | Interval between probes | Too short adds load; too long slows detection |
| timeoutSeconds | Maximum wait time for one probe | Too short can cause false negatives when system is busy |
| failureThreshold | Consecutive failures before applying failure action | Higher reduces restarts or traffic removal from transient glitches, but detects slower |
| successThreshold | Consecutive successes to return to passing state | Useful for readiness to avoid state flapping |
| terminationGracePeriodSeconds | Time for container to terminate gracefully | Needs enough time to drain and finish in-flight work |

For a periodic probe, the failure detection window is roughly related to `periodSeconds` times `failureThreshold`, plus check wait time and scheduling factors. This is a design estimate, not an exact wall-clock guarantee.

For example, a 10-second period and `failureThreshold` of 3 may take a few dozen seconds to confirm failure after a fault occurs. If the application needs faster detection, lower the period or threshold, but weigh transient errors and probe load.

Notes:

- `successThreshold` can only be greater than 1 for readiness probes; startup and liveness require 1.
- `timeoutSeconds` must exceed normal processing time under expected load, yet not be so large as to prolong failure detection.
- The startup probe's `failureThreshold` determines the allowed startup window. Base it on actual startup measurements, including under node load.
- Probes should be lightweight with predictable execution times.

## 7. Probes and the rollout process

Readiness directly affects how a Deployment replaces versions. During a rolling update, new Pods must become ready before counting as available toward the desired state. If readiness is wrong or overly strict, a rollout can stall even when the application can actually serve.

A typical deployment sequence:

1. Deployment creates a new Pod.
2. Container starts running and executes the startup probe.
3. Startup succeeds; readiness and liveness begin checking.
4. Once readiness succeeds, the Pod is added to serving endpoints.
5. The controller continues replacing old Pods per the rollout strategy.
6. If the new Pod does not become ready, the rollout may wait or halt progress depending on configuration and deployment progress.

Liveness is not a traffic management mechanism. If an application cannot serve requests yet can still self-recover, readiness should mark it not ready. Only use liveness to restart when the process genuinely needs restarting.

Probes do not replace rollout strategies such as rolling, canary, or blue-green. They provide health signals for the platform to decide each instance's state; the rollout strategy decides how and how fast traffic or versions change.

## 8. Readiness and dependencies: avoiding removing all replicas

A common design mistake is having readiness check every dependency of the application. Suppose an orders API has a primary database, payment gateway, and email sending service. When the email provider temporarily fails, the API can still create orders and process payments, yet if readiness requires the email provider to be working, every Pod could be marked not ready.

That can leave the Service with no endpoints, causing a wider outage than the initial error. Classify dependencies:

- **Mandatory for all primary requests:** can be a readiness condition if without it the instance cannot serve its core contract.
- **Mandatory only for specific features:** consider handling failures at the feature layer, not necessarily removing the entire instance.
- **Optional or degradable:** should not fail readiness if the application can still serve core functionality.

Readiness should also not execute deep, resource-intensive queries every few seconds. Connection state or an asynchronously updated health signal can be used. When a dependency recovers, the application updates readiness status without generating an overwhelming burst of concurrent check traffic.

## 9. Graceful shutdown and draining state

Probes are not only important at startup. During Pod termination or replacement, the application needs to stop accepting new requests before exiting the process.

A graceful shutdown process typically includes:

1. Receiving the stop signal or starting a lifecycle hook.
2. Setting readiness to false so the Pod stops receiving new traffic.
3. Giving endpoints and load balancers time to update state.
4. Stopping acceptance of new connections or requests.
5. Completing in-flight requests and closing connections within the deadline.
6. Stopping workers, flushing necessary data, and exiting before the termination grace period expires.

~~~mermaid
sequenceDiagram
    participant K as Kubernetes
    participant P as Pod
    participant S as Service/Endpoint
    participant C as Client
    K->>P: Send stop signal
    P->>P: Enter draining state
    P->>S: Readiness transitions to false
    S-->>C: Stop selecting Pod for new requests
    P->>P: Complete in-flight requests
    P->>P: Close connections and stop workers
    P-->>K: Process exits
~~~

The exact order also depends on `preStop` hooks, `SIGTERM` signals, endpoint propagation delay, and ingress or load balancer configuration. The application must handle stop signals idempotently and not assume traffic stops instantaneously after readiness becomes false.

## 10. Monitoring and diagnosing probes

When a probe fails, distinguish application errors from errors in the health check itself. Useful signals include:

- Pod and container status, restart count.
- Kubernetes events such as probe failed, BackOff, or Unhealthy.
- Application logs around the time of probe failure.
- Response time of health endpoints.
- CPU, memory, throttling, and thread/worker counts.
- Ready Pod ratio, endpoint count in the Service, and rollout progress.
- Dependency status, connection pool, and queue backlog.

Some observation commands:

~~~bash
kubectl get pods -l app=orders-api
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c orders-api --previous
kubectl get endpointslice -l kubernetes.io/service-name=orders-api
~~~

`logs` with `--previous` is useful when a container has restarted and you need logs from the previous run. Events and logs should be correlated along a timeline; looking only at current state can miss causes that happened earlier.

Do not use health endpoints as the sole source for user-facing monitoring. Probes typically run from node to container and evaluate only a slice of state. Add external synthetic transactions, SLI/SLO metrics, tracing, and business flow checks to know whether the service truly serves users.

## 11. Common misconfigurations

**Using the same endpoint for all three probes without distinguishing semantics:** the endpoint can cause a temporary dependency error to trigger a restart. Separate the goal and conditions of each probe.

**Liveness checking the database or external APIs:** a dependency outage can make all replicas restart simultaneously. Liveness should focus on the process's ability to self-recover.

**Readiness always returning success:** Pods may receive traffic while still warming up or missing essential dependencies. Readiness needs to reflect actual serving capability.

**Startup probe with too short a window:** slow-starting applications under high load will repeatedly restart. Measure startup time and set an appropriate `failureThreshold`.

**Timeout too low:** a healthy endpoint experiencing CPU throttling or a busy node can be marked failed. Choose timeouts based on real latency and failure detection budgets.

**Overly heavy probes:** querying many tables or calling multiple dependencies on every check can generate self-inflicted load. Use lightweight health signals and update state asynchronously.

**No draining design:** Pods are deleted while requests are still in flight, leading to connection errors or incomplete transactions. Combine readiness false, graceful shutdown, and an appropriate termination period.

**Assuming Pod Running equals Ready:** Running only means the container was created and is running; readiness is a separate state deciding whether the Pod should receive traffic.

## 12. Probe design and verification checklist

- [ ] Startup probe reflects mandatory initialization steps and has a sufficiently long window.
- [ ] Liveness probe detects unrecoverable process states.
- [ ] Liveness does not depend directly on all external services.
- [ ] Readiness reflects ability to accept new requests per the serving contract.
- [ ] Optional dependencies do not remove all replicas from the Service.
- [ ] HTTP, TCP, exec, or gRPC is chosen appropriately for the application.
- [ ] Endpoints are lightweight, do no heavy work, and expose no sensitive information.
- [ ] Period, timeout, `failureThreshold`, and `successThreshold` are based on measured data.
- [ ] Behavior is tested during slow startup, dependency outage, and hung processes.
- [ ] Rollout pauses or waits properly when new Pods are not yet ready.
- [ ] Graceful shutdown sets readiness to false and drains in-flight requests.
- [ ] Metrics, events, logs, and alerts exist to investigate probe failures.
- [ ] External checks and synthetic transactions exist for critical business flows.

## Conclusion

Startup, liveness, and readiness describe three different states: initialization completed, process still able to operate, and instance able to receive traffic. Startup protects the initialization phase; liveness triggers restarts when a process cannot self-recover; readiness controls adding or removing a Pod from serving endpoints. When endpoints are designed properly, probe thresholds are based on real metrics, and graceful shutdown is coordinated with draining, platforms can roll out and recover applications more safely.
