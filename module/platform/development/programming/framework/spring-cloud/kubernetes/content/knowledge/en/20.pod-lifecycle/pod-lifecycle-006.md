# preStop and terminationGracePeriodSeconds

A Spring application may still be processing requests when its Pod is replaced during a rolling update or scale-down. If the process stops immediately, in-flight requests can be cut off. If the process stops too slowly, Kubernetes may forcibly terminate the container before cleanup completes.

In the **Pod Lifecycle** chapter of the Spring Cloud Kubernetes module, `preStop` and `terminationGracePeriodSeconds` help design a bounded termination flow. To use them properly, pair them with Spring Boot's graceful shutdown and how traffic routing updates across the system.

The running example throughout this lesson is a service with 20-second requests. When deleting a Pod in the lab, the goal is to give already-accepted requests a chance to complete, reduce new requests sent to the stopping Pod, and exit the process within the chosen budget.

After this lesson, you will be able to:

- Explain the ordering between the `preStop` hook, the termination signal, and JVM shutdown.
- Calculate a shared budget covering hooks, request draining, and cleanup.
- Write manifests placing settings at the right Pod and container levels.
- Observe shutdown via application logs, Pod status, and EndpointSlices.
- Distinguish normal shutdown from failing hooks, processes not receiving signals, or forced termination.

## 1. What Is Each Configuration Responsible For?

| Component | Responsibility | Does Not Guarantee by Itself |
| --- | --- | --- |
| `lifecycle.preStop` | Runs an action before the path that sends the container stop signal | Completing transactions or removing the Pod from every routing cache |
| `terminationGracePeriodSeconds` | Sets the tolerance window for Pod termination | That the application actually uses that window to drain properly |
| `server.shutdown: graceful` | Tells the Spring Boot web server to shut down gracefully | That every background task knows how to stop or checkpoint |
| `spring.lifecycle.timeout-per-shutdown-phase` | Caps wait time per Spring shutdown phase | That total JVM shutdown time equals a single phase |
| Readiness and EndpointSlice | Propagate serving status to routing paths | That every client and open connection switches targets instantaneously |

`preStop` is declared **per container**. `terminationGracePeriodSeconds` in PodSpec is a **Pod-level** budget, defaulting to 30 seconds if omitted. The hook executes before the stop signal in the normal termination path, while the container is still running and has sufficient grace time remaining. [Pod termination process](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/).

The example assumes a Linux container running a JVM and using the standard `SIGTERM` stop signal. Custom images or stop-signal settings can change the actual signal; inspect them if customized.

## 2. What Happens When a Pod Is Deleted?

Do not imagine shutdown as a single global sequence of "all load balancers finished updating, and only then does the application stop." Two branches execute concurrently:

```mermaid
flowchart TD
    A[Pod marked terminating] --> B[Kubelet starts local termination path]
    A --> C[Control plane updates EndpointSlice]
    B --> D[Run preStop if applicable]
    D --> E[Send stop signal to main process]
    E --> F[Application drains requests and cleans up]
    C --> G[Proxies, ingress, and clients observe change]
    G --> H[Reduce new routing to terminating Pod]
    F --> I[Process exits before grace expires]
    F --> J[If still alive when grace expires: force termination]
```

There is no arrow from "everyone updated routing" to "hook is allowed to finish," because Kubernetes provides no such cluster-wide synchronization barrier.

On the kubelet branch, keep the core order in mind:

```text
grace budget starts
    → preStop
    → stop signal
    → application shutdown
    → normal exit or forced termination
```

Hook execution time is subtracted from the remaining time available to the container. This is also the behavior implemented in kubelet code: compute grace, run hooks, and pass the remaining time to the container runtime to stop the container. [Container stop handling source code](https://raw.githubusercontent.com/kubernetes/kubernetes/v1.35.0/pkg/kubelet/kuberuntime/kuberuntime_container.go).

On the routing branch, EndpointSlice carries `ready`, `serving`, and `terminating` conditions. For a standard Service, a terminating endpoint is no longer considered a ready target for regular traffic; it can still appear in the EndpointSlice during draining. Some proxies have specific handling for endpoints that are both serving and terminating. [EndpointSlice conditions](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Two practical consequences:

1. An endpoint still appearing in the list does not mean it is still a normal target; check its conditions.
2. Updating an EndpointSlice does not force every connection pool, keep-alive connection, ingress, or discovery cache to switch state instantaneously.

A brief wait before the JVM closes its port can shrink the window where requests hit a just-stopped server. It is not a guarantee of zero failed requests.

## 3. preStop Shares the Budget with the Application

A common mistake:

```text
preStop sleeps 10 seconds
terminationGracePeriodSeconds = 30
→ assuming the JVM still gets a full 30 seconds after the hook
```

A sounder calculation:

```text
G ≥ H + A + M

G: termination grace budget
H: preStop duration
A: total time the application needs after the stop signal
M: margin for latency and variance
```

This is a planning formula, not a second-accurate stopwatch. `A` must include all actual draining and cleanup steps, not just a single timeout copied from config.

An illustrative lab budget:

| Work Item | Planned Budget |
| --- | --- |
| Wait for routing propagation in `preStop` | 10 seconds |
| Spring Boot HTTP drain phase | Up to 30 seconds per config |
| Other cleanup steps measured in the lab | Around 5 seconds |
| Safety margin | 15 seconds |
| Initial `terminationGracePeriodSeconds` chosen | 60 seconds |

One possible timeline:

```text
t ≈ 0s    kubelet starts stop path; routing updates run concurrently
t ≈ 0–10s preStop waits; application can still process requests
t ≈ 10s   SIGTERM is sent; Spring begins graceful shutdown
t ≈ 10–40s remaining requests drain within the HTTP phase limit
t ≈ 40–45s other cleanup in the example
t < 60s   process exits with margin remaining
```

This is a budget allocation example, not a requirement that the application always consume every interval. If no requests remain, graceful shutdown can finish early.

Do not rely on the brief extension the kubelet may grant when a hook overruns. If hooks and cleanup legitimately need longer, configure an adequate budget and verify it with measurements.

### Why Spring's Timeout Is Not Total Shutdown Time

Spring manages `SmartLifecycle` beans by phase. The per-shutdown-phase timeout applies to the group of beans in that phase; multiple phases plus destruction callbacks can push total shutdown time past a single timeout value. [Phase-based lifecycle management API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/context/support/DefaultLifecycleProcessor.html).

Therefore, setting `spring.lifecycle.timeout-per-shutdown-phase: 30s` does not guarantee the entire JVM will exit within 30 seconds. Measure from when the stop signal arrives until the process actually exits.

## 4. Choosing a preStop Handler

### Native Sleep

The main example targets Kubernetes 1.34 or newer, where `PodLifecycleSleepAction` is stable:

```yaml
lifecycle:
  preStop:
    sleep:
      seconds: 10
```

Native sleep is executed by the kubelet, so the image needs no shell or `sleep` binary. It delays the subsequent step of sending the stop signal; **it does not freeze the JVM or pause request-handling threads**. [SleepAction feature status](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates/), [Lifecycle handler source code](https://raw.githubusercontent.com/kubernetes/kubernetes/v1.35.0/pkg/kubelet/lifecycle/handlers.go).

For older clusters, verify actual feature support and feature gates, not just your `kubectl` version.

### Exec Running a sleep Command in the Image

If you choose to run a command inside the container:

```yaml
lifecycle:
  preStop:
    exec:
      command: ["/bin/sh", "-c", "sleep 10"]
```

This requires both `/bin/sh` and the `sleep` command to work inside the image. Minimal or distroless images may lack them. If an image has a `sleep` binary without a shell, you can invoke the real binary path directly as the command; do not assume the path is identical across all images.

Choose only **one** appropriate handler; never declare both `sleep` and `exec` on the same hook.

### HTTP Hook

An HTTP hook fits when the application has a dedicated stop-preparation action, such as closing an internal background-work intake gate or entering drain mode.

That action must:

- Return quickly and with bounded time.
- Tolerate repeated calls.
- Clearly distinguish "signal drain start" from "entire application already stopped."
- Work over the right port, path, and kubelet access policy.

Kubernetes `httpGet` issues a GET request, so it cannot replace a POST-only API. Never add a publicly accessible administrative endpoint with side effects solely so a hook can call it.

For the pure-HTTP example in this lesson, a dedicated drain API is not needed yet. Native sleep plus graceful shutdown are sufficient to demonstrate the phases.

### A Hook Is Not an Exactly-Once Transaction

Hooks may be delivered more than once in certain situations. Design them to be idempotent: a second call must not trigger unwanted business side effects. Nor is a hook the right single place to persist critical job state. [Lifecycle hook delivery semantics](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/).

## 5. Configuring Spring Boot Graceful Shutdown

The example uses Spring Boot 3.5 with an embedded web server on Java 17 or newer. In a Boot project with an appropriate parent or BOM, include:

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

Application configuration:

```yaml
server:
  port: 8080
  shutdown: graceful

spring:
  application:
    name: catalog-drain
  lifecycle:
    timeout-per-shutdown-phase: 30s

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

Setting `server.shutdown` explicitly makes the configuration intent clear to readers. When the context closes, the web server gives accepted requests time to complete and stops accepting new requests per server behavior. Tomcat, Jetty, Reactor Netty, and Undertow do not necessarily reject new requests with the same HTTP code or the same network-layer behavior. [Spring Boot graceful shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html).

The `/livez` and `/readyz` paths are used on the main port in the manifest. If the application has custom security or filters, ensure probes have proper access per policy; never expose all of Actuator just to fix a probe error.

### Ensuring the JVM Receives the Stop Signal

If writing your own entrypoint for an image running Java directly, the instruction can be:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

If using a wrapper shell script to prepare the environment, the final command should replace the shell with the JVM:

```sh
exec java -jar /app/app.jar
```

If a wrapper keeps the JVM as a child process without forwarding signals, the runtime may send the signal to the wrapper while the JVM never enters the intended shutdown path. Increasing grace cannot fix that bug. For images using an init process or buildpack launcher, inspect the real signal-forwarding behavior rather than arbitrarily replacing the entrypoint. [ENTRYPOINT and signal handling](https://docs.docker.com/reference/dockerfile/).

### preStop Differs from @PreDestroy

`preStop` is a hook orchestrated by Kubernetes before stopping the container. `@PreDestroy` is a Spring-managed bean destruction callback invoked when the context closes. They belong to two different lifecycle layers; adding the annotation does not create a Kubernetes hook. [Destruction callbacks with @PreDestroy](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/postconstruct-and-predestroy-annotations.html).

Never let `@PreDestroy` wait indefinitely on I/O. Every callback still runs within the container's remaining lifetime, and `SIGKILL` gives the JVM no chance to finish callbacks.

## 6. Manifest Placing Budget and Hook at the Right Levels

The example below targets an existing `demo` lab namespace, Kubernetes 1.34 or newer, and an application image containing the lab controller from the next section. Replace the image with a real image your cluster can pull.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-drain
  namespace: demo
spec:
  replicas: 2
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-drain
  template:
    metadata:
      labels:
        app: catalog-drain
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: app
          image: your-registry/catalog-drain:lab
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: termination-lab
          lifecycle:
            preStop:
              sleep:
                seconds: 10
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-drain
  namespace: demo
spec:
  selector:
    app: catalog-drain
  ports:
    - name: http
      port: 80
      targetPort: http
```

Configuration locations to verify:

```text
Deployment.spec.template.spec.terminationGracePeriodSeconds
Deployment.spec.template.spec.containers[i].lifecycle.preStop
```

Do not place `terminationGracePeriodSeconds` alongside `replicas`, nor put Pod-level grace inside `lifecycle`.

The probes in the example serve health observation; they do not replace hooks or graceful shutdown. You do not need to deliberately fail liveness to trigger the rollout flow. Deleting a Pod normally already triggers the termination path to observe.

For multi-container workloads, do not add an independent grace budget per container. Nor do regular app containers have a default stop order suited to every dependency. If proxies or sidecars are present, design and verify termination ordering according to the specific sidecars used.

## 7. Lab Controller Creating Requests Long Enough to Observe

Place the controller in a package scanned by Spring Boot. The `termination-lab` profile separates the simulation endpoint from real deployment configuration.

```java
package example.catalog;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@Profile("termination-lab")
public class SlowWorkController {

    private static final Logger log =
            LoggerFactory.getLogger(SlowWorkController.class);

    private final String pod;

    public SlowWorkController(@Value("${HOSTNAME:local}") String pod) {
        this.pod = pod;
    }

    @GetMapping("/work")
    public Map<String, Object> work(
            @RequestParam(name = "seconds", defaultValue = "20")
            int seconds) throws InterruptedException {
        if (seconds < 1 || seconds > 90) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "seconds must be between 1 and 90");
        }

        String requestId = UUID.randomUUID().toString();
        log.info("work_started pod={} requestId={} seconds={}",
                pod, requestId, seconds);

        TimeUnit.SECONDS.sleep(seconds);

        log.info("work_completed pod={} requestId={}", pod, requestId);
        return Map.of(
                "pod", pod,
                "requestId", requestId,
                "seconds", seconds);
    }
}
```

This snippet only simulates a synchronous request using a bounded sleep. It does not mutate data, prove transaction correctness, or model tasks handed off to an independent executor.

Logging a request ID lets you pair each start with its completion. Even with `work_completed`, check the client-side outcome too: finishing a log line does not prove the entire response reached the caller.

## 8. Lab: Do In-Flight Requests Finish When Deleting a Pod?

The following commands are for a practice environment. Assume you have packaged the application and saved the manifest as `catalog-drain.yaml` with a valid image.

### Step 1: Deploy and Pick the Exact Pod

```bash
kubectl apply -f catalog-drain.yaml
kubectl rollout status deployment/catalog-drain -n demo --timeout=5m
kubectl get pods -n demo -l app=catalog-drain -o wide
```

Pick a Ready Pod. Use that exact name for `<pod-name>` throughout a single test run so you do not send requests to one Pod and delete another.

Tail the chosen Pod's logs in a dedicated terminal:

```bash
kubectl logs <pod-name> -n demo -c app --timestamps=true -f
```

Before deleting, you can also start an EndpointSlice watch:

```bash
kubectl get endpointslices -n demo -l kubernetes.io/service-name=catalog-drain -o yaml --watch
```

### Step 2: Send a Request Directly to the Chosen Pod

Open a port-forward:

```bash
kubectl port-forward pod/<pod-name> -n demo 18080:8080
```

In another terminal, start a 20-second request:

```bash
curl --max-time 90 -i "http://localhost:18080/work?seconds=20"
```

When you see `work_started` in the logs, switch to the management terminal and delete the Pod within the next few seconds:

```bash
kubectl delete pod <pod-name> -n demo --wait=false
```

Do not use force delete for this graceful test. `--wait=false` only makes the command return early so you can keep observing; it does not set grace to 0.

With 60 seconds of grace, a 10-second hook, and a 30-second HTTP phase timeout, the 20-second request accepted before deletion has a chance to finish. Evidence to collect:

- Client receives HTTP 200 with the observed request ID.
- Corresponding `work_completed` log entry exists.
- Graceful shutdown logs start after the hook window.
- JVM exits before the grace budget expires.
- Deployment creates or keeps a replacement replica at Ready.

This is a result to verify in your own environment, not a guarantee that every 20-second request succeeds under all node, network, and server conditions.

### Step 3: Read EndpointSlice by Condition

While the Pod is terminating, the old endpoint may remain with an illustrative state like:

```yaml
conditions:
  ready: false
  serving: true
  terminating: true
```

This can match the period when the container is still serving draining connections. Once the application stops serving, `serving` can also change before the endpoint disappears. Do not demand immediate removal of the IP entry before considering it withdrawn from normal traffic. [Pod and endpoint termination flow tutorial](https://kubernetes.io/docs/tutorials/services/pods-and-endpoint-termination-flow/).

Port-forward tests request completion directly on a Pod. It bypasses Service routing, so it does not prove an ingress, Service, or Spring Cloud LoadBalancer stops selecting the Pod at the right moment.

To test routing, run a separate observation pass through a real Service or ingress, logging which Pod answers each request and comparing against the deletion timestamp. Do not use `port-forward` to a Service to draw conclusions about load balancing: the tool may pick a single Pod for that tunnel.

### Step 4: Compare Against an Overly Short Stop Budget

Wait for the Deployment to have Ready replicas, pick a Pod again, and re-establish port-forwarding and logs for that Pod. Start a longer request:

```bash
curl --max-time 90 -i "http://localhost:18080/work?seconds=45"
```

Once `work_started` appears, issue a deletion with a short grace period in the lab:

```bash
kubectl delete pod <pod-name> -n demo --grace-period=15 --wait=false
```

If the hook uses around 10 seconds, the application has very little time left within the 15-second budget to drain a 45-second request. The client may see a connection error or an incomplete response. Even with a 60-second grace period, a 45-second request is not guaranteed to finish, because the example's HTTP phase only waits up to 30 seconds after graceful shutdown begins.

This test illustrates **two distinct limits**: the platform limit and the application limit. Both must be configured to match real requirements.

After each deletion, the old Pod may already be removed from the API and unavailable for status queries. Capture logs and observations during the run or use the lab's centralized logging. `kubectl logs --previous` helps for container restarts inside an existing Pod; it cannot retrieve logs of a Pod that has already been deleted.

## 9. Measure to Choose Wait Times and Grace

A setup like "sleep 10, grace 60" is only a starting point. To tune it, measure at least these intervals:

| Measured Interval | Used to Decide |
| --- | --- |
| From when the Pod starts terminating until new requests practically stop arriving via the active routing path | Wait time before closing the application gate |
| From receiving the signal until the final request completes | HTTP drain duration |
| Time to stop consumers, schedulers, and executors | Background task budget and lifecycle ordering |
| Time to close connections, perform bounded flushes, and other cleanup | Remaining application shutdown time |
| From start of termination path until the process exits | Verifying total grace budget |

Distinguish **newly routed** requests from requests continuing over already-open connections. A discovery cache that drops a Pod does not necessarily close existing connections inside a connection pool right away.

Run multiple trials with realistic load and track appropriate percentiles. A single successful curl call is insufficient to conclude there are no errors during rolling updates under load. Specifically test HTTP keep-alive, long-lived connections, streaming, or WebSockets if your application uses them.

If requests can run for tens of minutes, holding an HTTP request open until completion during every rollout may not be the right design. You may need to split work into jobs, return a tracking ID, and persist progress durably. Very large grace periods also slow down scale-downs, updates, and resource reclamation.

## 10. Relationship to Spring Cloud Kubernetes

Module features must coordinate according to their responsibilities:

- **DiscoveryClient and Spring Cloud LoadBalancer:** clients may hold their own instance lists or connections. Measure actual update paths and instance selection rather than assuming every client switched targets from a single EndpointSlice read.
- **ConfigMap and Secret:** shutdown settings must be read from the intended source, have valid values, and stay consistent with the manifest. Do not assume updating a timeout in Spring also changes PodSpec.
- **Configuration Watcher:** an in-process refresh inside a live JVM does not mean the kubelet is terminating the container. Do not expect `preStop` to run on configuration refreshes.
- **Leader election and background tasks:** must close work admission, drain in-flight work, and yield leadership per design. Sleeping before SIGTERM does not automatically stop schedulers or prevent a leader from taking new work.

Native sleep and JVM signal delivery do not require the application's ServiceAccount to have permission to delete Pods or edit EndpointSlices. API permissions for discovery or reading config sources are separate. Lab operators need appropriate permissions to inspect status, read logs, port-forward, and delete Pods.

Enable only the Spring Cloud Kubernetes components your application genuinely uses. An HTTP service can use Kubernetes lifecycle hooks and Boot's graceful shutdown without adding DiscoveryClient just to shut down cleanly.

## 11. Termination Paths You Must Distinguish

### Probe Failures Can Use a Different Budget

Hooks are not tied solely to Pod deletion commands; some kubelet paths that stop a container due to liveness/startup failures can also run `preStop`. If `terminationGracePeriodSeconds` is configured directly on a startup or liveness probe, that value can override the Pod-level budget for probe-triggered stops. [Probe-level grace](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Therefore, do not inspect only the 60-second grace in PodSpec and assume every termination path gets 60 seconds. An overly long hook can also delay recovery of a genuinely unhealthy container.

### Failing or Repeated Hooks

An `exec` missing a shell, wrong script path, or rejected HTTP hook can produce `FailedPreStopHook`. A failed hook does not grant extra time to the JVM. Administrative actions inside a hook must tolerate retries, and "hook invoked" must never be treated as proof that cleanup completed.

Hook command output does not automatically appear as business logs in `kubectl logs`. Inspect Events for hook failures and add intentional logs or metrics inside the component managing drain. Do not merely add `echo` and expect to see it in Java process logs.

### Force Delete, Node Loss, or Dead Process

An already-dead container cannot run Java cleanup. When a node fails abruptly or the process is killed directly, you cannot expect hooks or destruction callbacks to execute.

Force deletion is likewise not a test of graceful shutdown. A Pod object disappearing from the API does not prove the process on the node has stopped, especially when the node is unreachable. [Limitations of force deletion](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/).

For work with external side effects, rely on checkpoints, idempotency, or storage-side guards. Never let system correctness depend on assuming "`preStop` always runs exactly once and flushes everything."

## 12. Symptom-Based Diagnosis

| Observation | Investigation Path |
| --- | --- |
| No graceful shutdown logs despite wait hook | Actual signal delivered, entrypoint/wrapper, JVM still alive, and Boot config |
| Hook finishes yet JVM gets cut off mid-drain | Does total grace cover both the hook and all cleanup phases? |
| `FailedPreStopHook` | Binary/shell present, script executable permissions, HTTP path/port/security correct |
| Requests still arrive at Terminating Pod | Routing propagation delay, client caches, keep-alive, or direct access |
| Endpoint IP still in EndpointSlice | Inspect `ready`, `serving`, `terminating`; do not look only at the IP list |
| HTTP drains cleanly yet background jobs duplicate | Missing worker lifecycle, checkpoints, or deduplication rules |
| Pod takes long to stop even with no HTTP requests | Hooks, destruction callbacks, other phases, executors, or sidecars |
| Client sees error yet logs show `work_completed` | Response flushing, closed connections, and client/proxy timeouts |
| Exit code 137 | Cross-check reason and Events; do not infer from this code alone that grace expired |
| Very large grace yet Pods still break mid-flight | Distinguish coordinated shutdown from node failures or sudden process kills |

Do not try to fix things merely by raising every timeout. Identify which phase is consuming time, which termination path is occurring, and which component is holding requests or work from exiting.

## 13. Self-Check Questions

1. `preStop` sleeps 10 seconds and Pod grace is 30 seconds: does the JVM get a full extra 30 seconds after the hook?  
   **No.** The hook consumes part of the shared budget.

2. Does native sleep stop the JVM from processing requests during those 10 seconds?  
   **No.** It delays the next stop step; the process can continue handling work.

3. Does `spring.lifecycle.timeout-per-shutdown-phase=30s` cap total shutdown at 30 seconds?  
   **No.** You must account for all actual phases and callbacks.

4. Is a terminating endpoint still appearing in an EndpointSlice always a bug?  
   **No.** Inspect its conditions and how routing consumers behave.

5. What does port-forwarding to a Pod and deleting that Pod prove?  
   **It proves part of the drain behavior on that selected Pod.** It does not confirm that every Service, ingress, or client path shifts routing on time.

6. Does sleeping in a hook replace graceful shutdown and worker lifecycle management?  
   **No.** The application must still stop admitting new work, finish or cancel work within bounds, and exit.

A proper termination setup requires enough budget for the entire stop path, signals reaching the right process, and proof that requests and background work are handled as required. `preStop` creates the preparation window; grace sets the outer limit; the application decides how to spend the remaining time.
