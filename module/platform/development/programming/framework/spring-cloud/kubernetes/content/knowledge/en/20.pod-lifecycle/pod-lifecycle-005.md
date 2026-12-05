# Graceful Shutdown and Refusing New Requests

A Pod can transition to `Terminating` while HTTP requests are still in flight. If the application immediately closes the web server or database connection pool, users may see errors even though an operation was almost finished. If the application keeps accepting new work until the very last second, the process may fail to exit within the time Kubernetes allows.

This lesson belongs to the **Pod Lifecycle** chapter of Spring Cloud Kubernetes. We use a two-replica `catalog-api` service to design the shutdown flow: reduce traffic to the old Pod, close the gate to new requests, finish accepted work, and release resources within a defined budget.

The Java examples use Spring Boot 3.5, Spring MVC, and embedded Tomcat. For WebFlux or other servers, verify the corresponding behavior. HTTP graceful shutdown is a Spring Boot capability; add Spring Cloud Kubernetes only when the application actually uses DiscoveryClient, Kubernetes configuration, Spring Cloud LoadBalancer, or other integration features.

## 1. Three Control Layers During Shutdown

| Layer | Responsibility | Limitation |
| --- | --- | --- |
| Service, EndpointSlice, Ingress, or load balancer | Reduce selection of the terminating Pod for new traffic | Changes take time to propagate; caches and existing connections may persist |
| Web server and admission gate | Stop allowing new requests into processing | Rejection behavior depends on server, protocol, and timing |
| Business logic and dependent resources | Complete, cancel, or checkpoint accepted work | Needs timeouts and a recovery policy for unfinished work |

**Readiness is not a switch that closes every connection.** Clients that know the Pod IP can still call the Pod directly; proxies may still hold old backends; already-established keep-alive connections do not automatically disappear when an endpoint changes state.

**Graceful shutdown has a time limit.** It gives in-flight work an opportunity to finish, rather than guaranteeing every request succeeds under every failure.

For write APIs, the database may have already committed while the Pod stops before the response reaches the client. The client will likely retry an operation that already succeeded. You need idempotency or a way to check business status, rather than treating "no response received" as "never executed."

## 2. Understanding Parallel Branches During Pod Termination

Assume the container receives SIGTERM under standard configuration without a custom stop signal:

```mermaid
sequenceDiagram
    participant O as Deployment or operator
    participant K as Kubernetes API
    participant N as kubelet
    participant R as EndpointSlice and router
    participant A as Spring Boot

    O->>K: Request Pod deletion
    par Stop the process
        K-->>N: Pod marked terminating
        N->>A: Run preStop if configured
        Note over N,A: Hook shares the Pod grace period budget
        N->>A: Send SIGTERM after hook finishes
        A->>A: Close admission for new work
        A->>A: Wait for in-flight requests within limit
        A->>A: Stop components and close resources
    and Update traffic routing
        K-->>R: Endpoint terminating
        R->>R: Update target list
        Note over R,A: Propagation delay and existing connections exist
    end
    Note over N,A: If still running when grace period expires, SIGKILL may follow
```

The kubelet runs `preStop` before sending the termination signal to that container. At the same time, the control plane updates endpoints. There is no synchronization barrier guaranteeing every router has dropped the Pod before Spring begins shutdown. [Kubernetes — Pod Termination Flow](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/#pod-termination-flow).

EndpointSlice includes the `terminating`, `ready`, and `serving` conditions. For a standard Service, a terminating endpoint is no longer Ready for new traffic; some proxies may use a terminating-but-serving endpoint if no other target exists. `publishNotReadyAddresses` also changes how Ready is represented. [Kubernetes — EndpointSlice conditions](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/#conditions).

Therefore, reading `ready=false` once does not prove every call path has stopped. Measure traffic at the Pod, on the caller side, and at the actual router.

## 3. Enabling Spring Boot's HTTP Graceful Shutdown

The sample application needs Web and Actuator, with versions managed by an appropriate Spring Boot BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

`application.yml`:

```yaml
server:
  port: 8080
  shutdown: graceful

spring:
  application:
    name: catalog-api
  lifecycle:
    timeout-per-shutdown-phase: 20s

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
```

Declaring `server.shutdown: graceful` explicitly makes the configuration intent clear to readers. In the referenced Boot 3.5 branch, graceful shutdown is supported for embedded web servers and occurs when the application context closes. `timeout-per-shutdown-phase` caps the wait time per phase. [Spring Boot 3.5 — Graceful Shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html).

Understand two limits accurately:

- `20s` is not the per-request timeout during normal operation.
- `20s` is not the maximum duration for the entire shutdown. Multiple phases can extend total shutdown time, not counting hooks and other resource-closing steps.

Each processing path still needs appropriate business timeouts, downstream call timeouts, and transaction timeouts. Graceful shutdown does not turn an infinitely hanging I/O operation into work with a predictable completion time.

### Rejecting New Requests Is Not Always HTTP 503

In the referenced branch, Tomcat, Jetty, and Reactor Netty reject new requests at the network layer; Undertow may accept the connection and return `503`. What the client observes also depends on proxies and reused connections.

Specifically for Tomcat, the graceful shutdown API describes rejecting new connections and requests arriving on idle existing connections. Test both new connections and persistent connections according to how your system uses them. [TomcatWebServer — shutDownGracefully](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/web/embedded/tomcat/TomcatWebServer.html).

Do not require that every rejected request receive `503`. Clients may see closed connections, connection refused, or proxy errors.

## 4. Using Readiness and Liveness for Their Intended Purposes

With the configuration above, the application port exposes:

| Path | Purpose |
| --- | --- |
| `/livez` | Reflects liveness |
| `/readyz` | Reflects readiness |

`add-additional-paths` exposes the health groups on the main port. If a separate management port is configured, the management server still responding does not prove the business port is still working. Spring Boot manages `ACCEPTING_TRAFFIC` and `REFUSING_TRAFFIC` within the application lifecycle. [Spring Boot — Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

Once shutdown has started, probes may become unreachable because the web server itself is stopping. Do not require always observing a `503` readiness response.

Policy for the sample service:

- Readiness indicates whether the replica should receive new traffic.
- Liveness must not turn unhealthy merely because the replica is draining.
- A shared database outage must not automatically turn into a liveness failure and cause mass restarts.
- Health paths must remain reachable per the security configuration intended for the kubelet; a `401` or `403` from mistakenly blocking probes is not proof of successful draining.

If you add a downstream check to readiness, evaluate the case where all replicas become NotReady together. That is a serving-capability decision, not a default prerequisite for graceful shutdown to work.

## 5. Pairing with Deployment and Service

The manifest targets an existing `lifecycle-lab` namespace. The image must contain the sample application and configuration above:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: lifecycle-lab
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 75
      containers:
        - name: app
          image: your-registry/catalog-api:your-tested-tag
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 1
          lifecycle:
            preStop:
              exec:
                command: ["sh", "-c", "sleep 5"]
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: lifecycle-lab
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

`maxUnavailable: 0` and `maxSurge: 1` allow replacement replicas to become Ready before scaling down old replicas during a rollout, provided the cluster has capacity. They do not replace draining and do not guarantee sufficient capacity if another failure happens simultaneously.

Images using `preStop.exec` must include `sh` and `sleep`. For distroless images, choose another suitable approach. If the cluster supports the lifecycle sleep handler, you can use the native handler instead of a shell; verify support on your cluster version.

### What Does Five Seconds of preStop Actually Do?

It delays SIGTERM, giving routing updates time to propagate while the application is still serving. Spring does not enter graceful shutdown on its own just because `sleep` is running.

A request arriving at the Pod during this window can still be accepted. If the goal is to reduce errors while proxies still hold old backends, keeping the server serving before closing the port can be the desired behavior.

Five seconds is only an illustrative number. Measure endpoint propagation delay, Ingress/load balancer propagation, and client connection patterns to choose the buffer. [Spring Boot — Kubernetes Container Lifecycle](https://docs.spring.io/spring-boot/3.5/how-to/deployment/cloud.html#deployment.cloud.kubernetes.container-lifecycle).

If business logic must stop accepting work immediately when an active drain starts, you need a local admission gate and an explicit trigger. Increasing `sleep` does not implement that policy.

## 6. Budgeting the Entire Shutdown Process

`terminationGracePeriodSeconds` covers the Pod termination process; the clock starts before `preStop` finishes. It is not a separate window added after the hook. [Kubernetes — Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/).

A conservative budget formula:

```text
T_pod
  > T_preStop
  + T_HTTP_drain
  + T_remaining_phases
  + T_resource_cleanup
  + T_buffer
```

This is a design budget, not a claim that every activity runs sequentially. If there are multiple containers or a service mesh, also factor in their shutdown order and duration.

Example for an application with one background worker:

| Work Item | Budget |
| --- | --- |
| preStop waiting for routing propagation | 5 seconds |
| HTTP drain phase | Up to 20 seconds |
| One bounded worker shutdown phase | Up to 20 seconds |
| Closing remaining resources, per measurements | 5 seconds |
| Buffer for scheduling and load | 10 seconds |
| Total estimate | 60 seconds |

`75` seconds in the manifest leaves headroom above this estimate. HTTP-only applications may need less. Whenever you add a phase or change a timeout, recalculate.

Cross-check timeouts across other layers too. If a request finishes after 15 seconds while the Ingress times out at 10 seconds, the client still sees an error even if the server drains for 20 seconds. Retries can also amplify load while capacity is shrinking.

For requests lasting minutes or indefinitely, design checkpoints, stateful asynchronous jobs, or reconnect protocols. Very large grace periods slow down rollouts without helping in a node crash scenario.

## 7. Ensuring the JVM Receives the Shutdown Signal

When writing a custom entrypoint for an executable jar, prefer exec form:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

If a script is needed, use `exec` for the final command:

```sh
#!/bin/sh
set -eu
exec java -jar /app/app.jar
```

The goal is for Java to receive signals directly or have them forwarded properly by init/launcher. A shell acting as the parent process without forwarding signals can prevent the JVM from shutting down as expected. With buildpacks or built-in launchers, inspect the actual mechanism rather than overriding the entrypoint arbitrarily. [Docker — JSONArgsRecommended](https://docs.docker.com/reference/build-checks/json-args-recommended/).

Do not treat an IDE stop button as sole proof because its termination signal may differ from SIGTERM. SIGKILL and OOM kills give the application no chance to run shutdown callbacks.

## 8. Request Admission Gate for Proactive Draining

Boot's configuration is the foundation for HTTP graceful shutdown. Some applications also need to close business admission before the context closes, or share that state with internal producers.

The class below provides an idempotent `beginDrain()` method. It publishes readiness and holds an application admission-closed flag:

```java
package example.catalog;

import java.util.concurrent.atomic.AtomicBoolean;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;
import org.springframework.context.event.ContextClosedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class RequestAdmission {

    private static final Logger log =
            LoggerFactory.getLogger(RequestAdmission.class);

    private final AtomicBoolean draining = new AtomicBoolean();
    private final ApplicationContext context;

    public RequestAdmission(ApplicationContext context) {
        this.context = context;
    }

    public boolean isDraining() {
        return draining.get();
    }

    public void beginDrain() {
        if (draining.compareAndSet(false, true)) {
            AvailabilityChangeEvent.publish(
                    context, ReadinessState.REFUSING_TRAFFIC);
            log.info("Business request admission is closed");
        }
    }

    @EventListener
    public void onContextClosed(ContextClosedEvent event) {
        if (event.getApplicationContext() == context) {
            beginDrain();
        }
    }
}
```

Spring Boot allows applications to publish `AvailabilityChangeEvent` to update availability. The event represents state; the components admitting work must still enforce the corresponding decision. [AvailabilityChangeEvent API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/availability/AvailabilityChangeEvent.html).

With Spring MVC, check before letting business requests proceed:

```java
package example.catalog;

import java.io.IOException;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class DrainingRequestFilter extends OncePerRequestFilter {

    private final RequestAdmission admission;

    public DrainingRequestFilter(RequestAdmission admission) {
        this.admission = admission;
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        String prefix = request.getContextPath() + "/api/";
        return !request.getRequestURI().startsWith(prefix);
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {
        if (admission.isDraining()) {
            response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            response.setContentType("application/json");
            response.getWriter().write(
                    "{\"code\":\"INSTANCE_DRAINING\"}");
            return;
        }
        chain.doFilter(request, response);
    }
}
```

The filter applies only to `/api/`; `/livez` and `/readyz` are not blocked. Requests that passed the check before the gate closed are considered admitted and allowed to continue within the drain limit.

Limitations of this example:

- The filter does not track async requests, stop consumers, or close WebSockets.
- When the server rejects at the network layer, requests do not reach the filter and do not receive this JSON body.
- Another component publishing `REFUSING_TRAFFIC` does not automatically flip the `draining` flag. A single consistent coordination path is needed.
- `ContextClosedEvent` closes the gate on shutdown; it does not run at the start of `preStop.sleep`.
- To call `beginDrain()` before SIGTERM, you need a controlled internal trigger and a follow-up shutdown plan. The example intentionally avoids exposing a public HTTP drain endpoint.

The listener should transition state quickly. Do not wait on a long drain inside `ContextClosedEvent`; place bounded waits in the appropriate lifecycle mechanism.

For WebFlux, use the corresponding reactive filter component and avoid blocking the event loop. This Servlet filter does not apply to a WebFlux pipeline.

## 9. HTTP Completion Does Not Guarantee Background Work Is Done

A controller might return `202 Accepted` and hand work off to an executor. HTTP is finished, yet business processing is still running.

| Work Source | What to Stop | What to Verify for Accepted Work |
| --- | --- | --- |
| Synchronous HTTP | Accepting new requests | Responses, transactions, and downstream calls completed |
| Executor or `@Async` | Submitting new tasks | Futures, interruptibility, checkpoints |
| Scheduler | Launching new runs | Batch stopping points and durable progress |
| Message consumer | Polling or receiving more per client | Ack/commit after processing, redelivery support |
| WebSocket, SSE, streaming | Opening new sessions/streams | Termination notification, reconnect, deadline |

Do not close the datasource or HTTP client while in-flight requests still need them. Self-managed workers can implement `SmartLifecycle` to order shutdown: higher phases stop before lower phases; `stop(Runnable)` must invoke its callback after stopping completes. Bean dependency relationships also influence ordering. [Spring Framework — SmartLifecycle](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/context/SmartLifecycle.html).

A `@PreDestroy` containing `Thread.sleep` is no substitute for proper task lifecycle management. By the time that hook runs, stop steps of other lifecycle components may have already executed.

When the budget expires, make an explicit choice: cancel safely, roll back, save a checkpoint, or accept redelivery. A thread holding work in RAM is not durable storage for an acknowledged task.

## 10. Relationship to Spring Cloud Kubernetes

If callers use Service DNS, the application typically does not have to "deregister from the Service" via the API itself. Services and endpoint controllers manage Pod selection; callers still must handle update propagation delay and connection errors during handoff.

If callers use DiscoveryClient and Spring Cloud LoadBalancer to select Pods directly, also check instance lists, caches, and connection reuse. In the Spring Cloud Kubernetes 3.3 branch, `spring.cloud.kubernetes.discovery.include-not-ready-addresses` defaults to `false`; enabling it can cause callers to pick unready addresses. [Spring Cloud Kubernetes 3.3 — Application Properties](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html).

A watcher receiving an event does not prove every caller has updated its cache. Confirm whether discovery is reading Endpoints or EndpointSlices based on your actual version and configuration.

ConfigMaps and Secrets can deliver application configuration through an appropriate deployment mechanism, but they do not replace lifecycle management. Do not assume a dynamic config change immediately reconfigures the web server or objects created at startup.

Configuration Watcher does not drain HTTP. If a configuration-update strategy restarts the application or replaces Pods, the shutdown path still needs verification. You do not need RBAC permissions to modify Pods, modify endpoints, or read Secrets just to use standard graceful shutdown.

## 11. Slow Endpoint for Hands-On Practice

A lab-only endpoint that performs no writes and returns the handling Pod's name:

```java
package example.catalog;

import java.util.Map;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class ShutdownLabController {

    private static final Logger log =
            LoggerFactory.getLogger(ShutdownLabController.class);

    private final String podName;

    public ShutdownLabController(
            @Value("${POD_NAME:local}") String podName) {
        this.podName = podName;
    }

    @GetMapping("/api/lab/slow")
    public Map<String, Object> slow(
            @RequestParam(defaultValue = "8") int seconds,
            @RequestHeader(
                    value = "X-Request-ID", defaultValue = "lab") String id)
            throws InterruptedException {
        if (seconds < 0 || seconds > 40) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "seconds must be from 0 to 40");
        }

        log.info("request-start pod={} id={} seconds={}",
                podName, id, seconds);
        Thread.sleep(seconds * 1000L);
        log.info("request-end pod={} id={}", podName, id);

        return Map.of("pod", podName, "requestId", id, "seconds", seconds);
    }
}
```

`Thread.sleep` intentionally creates an easily observable slow request. It is not how background work should be handled or how to write blocking code in WebFlux.

Prepare two Ready replicas and a client Pod with `curl` in the same namespace, named `lifecycle-client`. Images must be prepared beforehand; use test data when triggering shutdown.

### Test A: An Accepted Request Completes Before the Process Exits

Pick the actual target Pod:

```powershell
$labNamespace = 'lifecycle-lab'
kubectl -n $labNamespace get pods -l app=catalog-api -o wide

$targetPod = 'catalog-api-replace-with-observed-pod'
$targetIp = kubectl -n $labNamespace get pod $targetPod -o 'jsonpath={.status.podIP}'
```

First terminal sends directly to the selected Pod:

```powershell
kubectl -n $labNamespace exec lifecycle-client -- curl --max-time 45 -sS -H 'X-Request-ID: graceful-001' "http://${targetIp}:8080/api/lab/slow?seconds=8"
```

Second terminal re-declares `$targetPod` or substitutes the Pod name directly, since variables are not shared across terminals. Check logs to confirm the request started, then delete the Pod gracefully:

```powershell
kubectl -n lifecycle-lab logs $targetPod --since=2m
kubectl -n lifecycle-lab delete pod $targetPod --wait=false
```

Correlate `request-start`, when graceful shutdown began, `request-end`, and the client response. Because `preStop` sleeps five seconds, confirm the request was still running when Spring began graceful shutdown for the test to prove the drain wait.

Calling the Pod IP tests server lifecycle, not Service target shifting.

### Test B: New Traffic Through the Service

From the client:

```powershell
kubectl -n lifecycle-lab exec lifecycle-client -- curl --max-time 10 -sS 'http://catalog-api/api/lab/slow?seconds=0'
```

Repeat under controlled load during a rollout or while deleting one Pod. Watch in appropriate terminals:

```powershell
kubectl -n lifecycle-lab get pods -l app=catalog-api -w
kubectl -n lifecycle-lab get endpointslices -l kubernetes.io/service-name=catalog-api -o yaml
kubectl -n lifecycle-lab logs -l app=catalog-api --all-containers=true --prefix=true --since=5m --max-log-requests=6
```

`-w` runs continuously, so place it in its own terminal. Use a load generator to test concurrency and persistent connections; a single sequential call does not represent every connection pattern.

Record requests reaching the terminating Pod, rejected requests, and requests shifted to another Ready Pod. If an Ingress or service mesh is present, also test through that exact path.

`kubectl port-forward service/...` picks one Pod for the forwarding session; do not use it as evidence of Service load balancing or traffic shifting.

### Test C: Request Exceeding the HTTP Drain Timeout

Send a `seconds=35` request and terminate the Pod after confirming the request started. With a five-second `preStop` and a 20-second HTTP phase, the request can exceed the drain window.

Observe timeouts, truncated responses, or closed connections depending on the server and proxy. Do not assume the request always receives `503` or that a timeout rolled back every side effect.

This test does not necessarily cause SIGKILL: the server may hit its wait timeout and close the application before the Pod grace period expires. To test forced termination, you need a dedicated fault-injection scenario and evidence that the process was killed.

## 12. Diagnosing When Rollouts Still Fail

| Symptom | What to Investigate |
| --- | --- |
| No Spring shutdown logs | Signal delivery to JVM, entrypoint, launcher, crash, OOM |
| `FailedPreStopHook` | Image contains required tools, command syntax, execute permissions |
| Almost no time left for HTTP drain | Seconds spent in hook, grace period, and other phases |
| Client fails despite `request-end` | Full response flushed, proxy/client timeouts, other connection layers |
| Requests received during `preStop` | Distinguish intentional serving window from post-gate-closure |
| Work accepted after admission gate closed | Unchecked admission path or active background producer |
| Service has no serving endpoints left | New replica readiness, capacity, rollout strategy |
| HTTP stopped yet Pod stays hung | Workers, executors, consumers, non-daemon threads, callbacks |
| Exit code `137` | Possibly SIGKILL; inspect reason, OOMKilled, events, and timing |
| PDB configured yet requests still drop | PDB does not manage HTTP draining or protect against every Pod deletion |

Collect evidence:

```powershell
kubectl -n lifecycle-lab describe pod $targetPod
kubectl -n lifecycle-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n lifecycle-lab get deployment catalog-api -o yaml
```

Collect logs and status before the Pod is completely removed, or use centralized logging. `kubectl logs --previous` reads the previous container in an existing Pod; it cannot retrieve logs from Pods that have already been deleted.

Useful metrics include in-flight HTTP requests, running background tasks, when drain started, rejected request counts, and total shutdown duration. Distinguish custom-defined metrics from metrics actually emitted by libraries.

## 13. Completion Criteria

A deployment meets expectations when you can prove:

1. SIGTERM reaches the JVM and Spring performs graceful shutdown.
2. You can distinguish the serving `preStop` window from the point where new requests are rejected.
3. Accepted requests that are short enough finish within the measured budget.
4. Overly long requests have a deterministic failure and recovery path.
5. Readiness, endpoints, and callers are observed along the actual call path.
6. Workers, consumers, and dependent resources have an explicit shutdown order if used.
7. Hooks, shutdown phases, and buffer fit inside the Pod grace period.
8. Write APIs do not rely on graceful shutdown to guarantee exactly-once processing.

A verifiable design must explain: when a Pod stops being chosen as a target, when the application stops admitting new work, what work gets finished, and what work gets retried or reprocessed. That is the foundation for controlled rollouts, scale-downs, and configuration updates.
