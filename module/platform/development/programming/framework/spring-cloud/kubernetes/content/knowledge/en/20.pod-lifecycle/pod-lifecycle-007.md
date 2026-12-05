# In-Flight Requests When a Pod Is Removed from a Service

## Lesson Objectives

In the **Pod Lifecycle** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson explains what happens to an HTTP request that has already reached the application when the Pod is no longer selected as a Service backend.

After this lesson, you will be able to:

- Distinguish readiness changes, endpoint changes, and process termination.
- Explain why an in-flight request can still complete after the Pod is removed from the serving target set.
- Coordinate Spring Boot graceful shutdown with Pod termination timing.
- Verify behavior using request IDs, logs, EndpointSlices, and client outcomes.
- Handle cases where a response is lost even though business side effects already committed.

The application example uses Spring Boot **3.5.x**, Spring MVC, and embedded Tomcat. When using a different version, web server, or service mesh, re-verify how new requests are rejected and how connections close.

## 1. Removal from a Service Is Not a Request-Cancellation Command

Suppose a client sends request R through a Service to Pod A. Pod A receives the request, enters the controller, and is executing an operation that takes 20 seconds. Afterward, A's readiness flips to false.

What changes is A's eligibility to be picked for new traffic by routing paths that honor readiness state. Kubernetes does not send a "cancel R" command into the running controller.

If the process stays alive, the connection stays open, and no layer hits a timeout, R can finish normally on A. Nor is the request automatically migrated to Pod B.

Keep three kinds of state separate:

| State | Meaning | Does It Automatically Cancel In-Flight Requests? |
| --- | --- | --- |
| Application/Pod readiness | Whether this instance should receive serving traffic right now | No |
| Endpoints and routing data | Which backends are used to choose targets | Not an in-app task-cancellation protocol |
| Process and web server state | Still accepting requests, still waiting on existing ones, or already exited | Can allow requests to finish or interrupt them |

The phrase "a Pod is removed from the Service" is usually shorthand. A Service does not own an application HTTP transaction. For a Service with a selector, the backend list is published via EndpointSlices and consumed by routing components.

### Four Scenarios That Can Look Similar Yet Differ Fundamentally

| Scenario | Process Still Running? | Already-Accepted Request |
| --- | --- | --- |
| Readiness flips to false only | Usually yes | Continues per application logic; no automatic shutdown yet |
| Pod removed from Service selector | Possibly yes | Not automatically canceled merely by label change |
| Normal Pod deletion flow | Alive for a termination window | Has a chance to finish if graceful shutdown and grace time allow |
| Sudden process crash, node failure, or forced kill | May stop immediately or become unreachable | Connection may drop with an ambiguous outcome |

From a snapshot showing "endpoint is no longer ready," you cannot infer whether a request completed, rolled back, or never reached the server.

## 2. Control Plane and Network Connections Do Not Change Instantaneously Together

A request traverses multiple layers:

```text
Client
  -> ingress or gateway, if present
  -> Service or proxy backend selection
  -> connection to Pod A
  -> HTTP server
  -> controller / transaction / outbound calls
```

When backend state changes, controllers, proxies, and client caches need time to observe and apply the change. During that window, some callers may still select A.

For already-established connections, behavior also depends on routing mechanics, connection tracking, proxies, and protocols. Updating the target list for new connections does not automatically move an existing TCP connection bound to A.

### A Connection Is Not Synonymous with a Request

- An in-flight request is one specific unit of HTTP processing.
- An HTTP/1.1 keep-alive connection can be reused across many sequential requests.
- HTTP/2 can multiplex many streams over the same connection.
- A gateway may maintain a backend connection pool separate from its client-side pool.

Therefore, "no new connections opened to A" does not guarantee "no more requests arriving at A over old connections." Web servers, gateways, and clients must coordinate closing admission for new requests or streams.

Do not assume a keep-alive connection is always kept alive or always closed immediately when an endpoint changes state. Verify this behavior along your real network path.

### What Does EndpointSlice Show?

With the standard Service configuration in this example, you can observe illustrative states like:

| Phase | ready | serving | terminating |
| --- | --- | --- | --- |
| Pod serving normally | true | true | false |
| Pod unready but not being deleted | false | false | false |
| Pod terminating yet still able to serve | false | may be true | true |
| Pod terminating and no longer serving | false | false | true |

`serving` reflects serving capability without folding in termination status; `terminating` indicates the endpoint is terminating. The endpoint may still appear during this period. `serving: true` is not an active-request counter or a receipt confirming every response has been delivered. [Kubernetes: EndpointSlices — Conditions](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/#conditions).

There are exceptions to know when reading status: `publishNotReadyAddresses` alters how ready is published; some service proxies may route to endpoints that are both serving and terminating if all available endpoints are terminating. The lab example leaves `publishNotReadyAddresses` disabled and always keeps another replica serving.

## 3. When Deleting a Pod, Routing and Shutdown Run Concurrently

For a normal Pod deletion, picture two concurrent branches of work:

```mermaid
flowchart TD
    A[Pod deletion requested] --> B[API marks Pod terminating]
    B --> C[Control plane updates endpoint status]
    C --> D[Proxies and clients observe change]
    D --> E[Reduce picking Pod for new traffic]
    B --> F[Kubelet starts termination on node]
    F --> G[Run preStop if configured]
    G --> H[Send stop signal to process]
    H --> I[Spring begins graceful shutdown]
    I --> J[Wait for accepted requests within budget]
    J --> K[Process exits]
    F --> L[Finite termination budget]
    L --> M[Force stop if not exited in time]
```

There is no global barrier ensuring all proxies have updated endpoints before the application receives the stop signal. Conversely, a proxy stopping selection of a Pod does not prove the process has begun shutting down.

The kubelet runs `preStop` before sending the standard stop signal to the main process; hook time counts against the Pod termination grace budget. If time expires before the container stops, it may be forcibly terminated. [Kubernetes: Pod Termination Flow](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/#pod-termination-flow).

The timeline below illustrates one sample run, not an ordering guaranteed by Kubernetes:

```text
t=0s   Request R enters Pod A.
t=4s   Deletion is requested for A.
t=5s   One proxy applies the updated endpoint; another may not have updated yet.
t=4..9s  preStop gives the application an extra window where it still serves.
t=9s   Application receives stop signal, stops accepting new requests, and drains.
t=20s  R completes on A; response can return to client.
t>20s  Application exits after shutdown steps finish.
```

If the client hits its deadline at t=15s, it may already report a timeout before A completes. If a proxy closes the connection early, the server may finish the work yet have no path left to deliver the response.

### Readiness False Does Not Start Graceful Shutdown

An application explicitly publishing `REFUSING_TRAFFIC` only updates its readiness state. As long as the context has not closed, the web server can still accept requests arriving via Pod IP or a routing path holding stale data.

If you need to stop accepting new work inside the application itself prior to stopping, implement a corresponding admission/drain gate. That gate must distinguish new work from already-accepted work; never cancel everything merely because readiness just flipped to false.

## 4. What Does Spring's Graceful Shutdown Protect?

Sample configuration for Spring Boot 3.5.x:

```yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 40s

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState
```

The application needs `spring-boot-starter-web` and `spring-boot-starter-actuator`, with versions managed by your project's compatible Spring Boot/BOM configuration.

In Spring Boot 3.5, graceful shutdown is tied to closing the application context and gives existing requests a window to complete. How new requests are rejected varies by web server; persistent connections also affect behavior. This example uses Tomcat to bound the practice scope. [Spring Boot 3.5: Graceful Shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html).

`timeout-per-shutdown-phase` is a timeout **per phase**, not a guarantee that the total time to stop the entire application is only 40 seconds. Besides the HTTP server, there may be lifecycle beans, executors, and other resource cleanup steps.

During graceful shutdown, Spring transitions readiness per the application lifecycle; the HTTP endpoint may also stop accepting connections, so you may not necessarily be able to read probe status over HTTP at that point. [Spring Boot 3.5: Application Lifecycle and Probe States](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes.lifecycle).

### What This Configuration Does Not Guarantee on Its Own

- That gateways, load balancers, or clients will wait long enough to receive the response.
- That requests spawning background tasks will continue to be tracked by the web server until those tasks finish.
- That an already-committed transaction will roll back if the client disconnects.
- That WebSockets, SSE, or infinite streams will finish within the budget.
- That queue consumers and schedulers will automatically stop taking work based on HTTP readiness.

Executors, consumers, and schedulers need their own rules for closing intake, waiting on in-flight work, and recovering. A controller returning `202 Accepted` after persisting durable work also has a different contract from a synchronous request awaiting a response.

### The Stop Signal Must Reach the JVM

For standard Java containers, make the JVM the main process or ensure any wrapper forwards signals properly. Example exec-form entrypoint:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

If a shell wrapper fails to forward signals, the application may never enter the graceful shutdown path before time expires. Verify with shutdown start and completion logs rather than just looking at YAML properties.

## 5. Allocating a Shared Budget for the Termination Process

A budget model for a specific deployment:

```text
T_grace >= T_preStop
           + T_HTTP_drain
           + T_other_shutdown
           + T_buffer
```

This is a planning model, not an internal Kubernetes formula. If steps run concurrently, actual elapsed time differs; if multiple phases wait sequentially, sum every phase that can occur.

Example selection:

| Budget Item | Sample Value | Assumption |
| --- | --- | --- |
| preStop | 5 seconds | Window to assist routing update propagation |
| Waiting for in-flight HTTP | Up to 40 seconds per configured phase | Valid requests have compatible remaining duration |
| Other shutdown steps | 10 seconds | Measured for the specific application |
| Buffer | 10 seconds | Scheduling latency and variance |
| terminationGracePeriodSeconds | 65 seconds | No other phase pushes past the planned total |

Do not set `preStop: sleep 30` alongside a 30-second grace period and expect Spring to still have 40 seconds to drain. The hook consumes most of the budget before the JVM starts processing the stop signal.

Five seconds is only an illustrative value. It does not prove every ingress, proxy, or cache has finished updating. Measure the delay from when the endpoint changes state until no new requests are routed to the Pod.

If requests take many minutes, increasing the grace period may not be practical for rollouts. Consider moving the work to an asynchronous model with persisted state and a status-lookup API.

### Sample Deployment and Service

The `training` namespace already exists. Replace the image with your test application image; the image needs `/bin/sh` and `sleep` to run the illustrative hook.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-api
  namespace: training
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: report-api
  template:
    metadata:
      labels:
        app: report-api
    spec:
      terminationGracePeriodSeconds: 65
      containers:
        - name: app
          image: registry.example.com/training/report-api:1.0.0
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: SPRING_PROFILES_ACTIVE
              value: termination-lab
          ports:
            - name: http
              containerPort: 8080
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 1
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
---
apiVersion: v1
kind: Service
metadata:
  name: report-api
  namespace: training
spec:
  selector:
    app: report-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

During Pod deletion, the endpoint's terminating status is handled by the control plane; a sleep hook does not flip readiness itself. When proactively pulling a Pod out of service without deleting it, you need a readiness-changing mechanism like the one in the lab below.

`maxUnavailable: 0` and `maxSurge: 1` help planned rollouts preserve serving capacity, but they do not guarantee every request succeeds and do not act as a guard against arbitrary Pod deletions or node failures.


## 6. Test Application with Slow Requests and Readiness Control

Place the following controller in a package scanned by Spring Boot. The `termination-lab` profile is for practice environments only; control endpoints must stay within that environment's administrative access scope.

```java
import java.util.Map;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@Profile("termination-lab")
@RequestMapping("/lab")
public class TerminationLabController {

    private static final Logger log =
            LoggerFactory.getLogger(TerminationLabController.class);

    private final ApplicationEventPublisher events;
    private final String podName =
            System.getenv().getOrDefault("POD_NAME", "local");

    public TerminationLabController(ApplicationEventPublisher events) {
        this.events = events;
    }

    @GetMapping("/slow")
    public Map<String, Object> slow(
            @RequestParam(name = "seconds", defaultValue = "20") int seconds,
            @RequestHeader(name = "X-Request-Id", required = false)
                    String suppliedId) throws InterruptedException {

        if (seconds < 1 || seconds > 90) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "seconds must be in [1, 90]");
        }

        String requestId = suppliedId == null || suppliedId.isBlank()
                ? UUID.randomUUID().toString()
                : suppliedId;

        log.info("START requestId={} pod={} seconds={}",
                requestId, podName, seconds);

        Thread.sleep(seconds * 1000L);

        log.info("END requestId={} pod={}", requestId, podName);
        return Map.of(
                "requestId", requestId,
                "pod", podName,
                "seconds", seconds);
    }

    @PostMapping("/drain")
    public Map<String, String> drain() {
        AvailabilityChangeEvent.publish(
                events, this, ReadinessState.REFUSING_TRAFFIC);
        return Map.of("pod", podName, "state", "REFUSING_TRAFFIC");
    }

    @PostMapping("/resume")
    public Map<String, String> resume() {
        AvailabilityChangeEvent.publish(
                events, this, ReadinessState.ACCEPTING_TRAFFIC);
        return Map.of("pod", podName, "state", "ACCEPTING_TRAFFIC");
    }
}
```

The `AvailabilityChangeEvent.publish` API publishes the new state via the application event publisher. [Spring Boot 3.5: AvailabilityChangeEvent](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/availability/AvailabilityChangeEvent.html).

In the example:

- `/lab/slow` only simulates synchronous processing with sleep; it produces no business side effects.
- `/lab/drain` flips readiness; it does **not** close the server or install a filter rejecting new requests inside the application.
- `/lab/resume` restores readiness to prepare for the next test; it is not meant to reverse a shutting-down context.
- The `X-Request-Id` header is only for correlating logs, not an automatic deduplication mechanism.

Sleeping inside a controller serves request-lifecycle observation, not how long-running work should be implemented in production.

## 7. Lab One: Changing Readiness Only

The steps below describe an experiment to run in a test environment, not pre-executed results.

### 7.1. Prepare the Call Path and Observation Terminals

In addition to the sample Deployment and Service, prepare a `traffic-client` Pod in the `training` namespace with `curl` and network access to both the Service and application Pod IPs.

This client uses actual Service DNS:

```text
http://report-api.training.svc.cluster.local
```

Use separate terminals to watch:

```bash
kubectl -n training get pods -l app=report-api -o wide
kubectl -n training get endpointslices -l kubernetes.io/service-name=report-api -o yaml
kubectl -n training logs -l app=report-api -c app --prefix --since=2m --tail=100
```

Inspect all EndpointSlices for the Service, not just any single slice. Record each Pod name, UID, and IP.

Do not use `kubectl port-forward service/report-api ...` as proof that the Service stopped picking a Pod. Port-forward picks one Pod and creates a dedicated tunnel; it does not fully model the Service routing path under test. A port-forward attached to a Pod being deleted may also drop its connection and distort interpretation of results.

### 7.2. Start a Request Long Enough to Observe

In the caller's terminal:

```bash
kubectl -n training exec traffic-client -- curl -v --max-time 90 -H "X-Request-Id: readiness-001" "http://report-api.training.svc.cluster.local/lab/slow?seconds=25"
```

As soon as `START requestId=readiness-001` appears in the logs, identify Pod A that received the request and look up A's Pod IP. Do not pick a different Pod and draw conclusions about this request.

### 7.3. Flip Readiness on That Exact Instance

Suppose A's IP is `10.244.1.12`; this is an illustrative value, so replace it with the IP you looked up:

```bash
kubectl -n training exec traffic-client -- curl -sS -X POST "http://10.244.1.12:8080/lab/drain"
```

Call the Pod IP directly in this control step to ensure you change A specifically. Calling the drain endpoint via the Service could route to the other replica.

Watch until A's Pod readiness and endpoint reflect not ready. There is latency from the in-app event to the next probe and routing update; do not wait only for `/lab/drain` to return and assume all layers updated.

### 7.4. Compare Old and New Requests

Request `readiness-001` can still complete on A and return JSON containing A's name. Meanwhile, issue a new request through the Service over a fresh connection:

```bash
kubectl -n training exec traffic-client -- curl -sS --http1.1 -H "Connection: close" -H "X-Request-Id: readiness-002" "http://report-api.training.svc.cluster.local/lab/slow?seconds=1"
```

Once routing updates have propagated, new requests under the sample setup should go to the remaining ready replica. Observe multiple calls with distinct IDs rather than inferring from a single response.

While A is still running with only readiness flipped, a new direct call to A can still succeed:

```bash
kubectl -n training exec traffic-client -- curl -sS "http://10.244.1.12:8080/lab/slow?seconds=1"
```

That matches the sample controller: readiness is not a network blocker or an in-app rejection filter for all requests.

Restore A's readiness before running the next experiment:

```bash
kubectl -n training exec traffic-client -- curl -sS -X POST "http://10.244.1.12:8080/lab/resume"
```

Wait until the Pod is recognized as ready again. This test succeeds when you verify both: the old request was not canceled solely because readiness became false, and new requests through the Service route according to the converged state.

## 8. Lab Two: Deleting a Pod and Waiting for In-Flight Requests

### 8.1. Start an In-Flight Request Before Deletion

Start a new request through the Service:

```bash
kubectl -n training exec traffic-client -- curl -v --max-time 90 -H "X-Request-Id: deletion-001" "http://report-api.training.svc.cluster.local/lab/slow?seconds=25"
```

From the START log, identify the Pod handling `deletion-001`. In observation terminals, follow that exact Pod's logs and EndpointSlice changes.

PowerShell example; replace the placeholder Pod name with the actual name:

```powershell
$targetPod = 'report-api-abc123-xyz89'

kubectl -n training logs -f $targetPod -c app --timestamps
```

Keep the log stream or centralized log collection active before deleting, because a deleted Pod may no longer be queryable by name later.

### 8.2. Delete Using the Normal Flow

In another terminal:

```powershell
$targetPod = 'report-api-abc123-xyz89'

kubectl -n training delete pod $targetPod --wait=false
```

This command does not override the Pod's declared grace period. Never use forced deletion to test normal graceful shutdown.

Watch for the evidence:

1. The Pod is marked terminating.
2. The Pod's endpoint updates its conditions; it may remain in the EndpointSlice for a while.
3. The hook finishes, the JVM receives the signal, and graceful shutdown logs start.
4. Request `deletion-001` logs END and the client receives the full response.
5. Shutdown steps complete, then the process exits.

In the sample configuration, a 25-second request started before deletion has a chance to finish within the budget. The condition is that remaining time, proxy timeouts, and network path allow it; YAML is no substitute for measured results.

The ReplicaSet may create a replacement Pod. The new Pod does not take over the call stack, TCP connection, or in-flight transaction of a request running on the old Pod.

### 8.3. Exceed the Budget to Understand Limits

Repeat with a longer request, such as 80 seconds, then delete immediately after seeing START:

```bash
kubectl -n training exec traffic-client -- curl -v --max-time 100 -H "X-Request-Id: deletion-long-001" "http://report-api.training.svc.cluster.local/lab/slow?seconds=80"
```

The remaining duration can exceed both the HTTP budget and the Pod termination budget. The client may encounter a connection error or an incomplete response. Do not expect an exact failure timestamp or a fixed HTTP code, because multiple layers are involved.

Compare shutdown logs, process exit timing, and client outcome. Simply seeing a new Pod Running does not prove the request on the old Pod finished.

### 8.4. Test Through the Real Ingress/Gateway

After testing the Service path, repeat through the path real users actually take. Check at least:

- Requests that reached the backend before endpoint state changed.
- New requests arriving during the propagation window.
- Keep-alive connections and fresh connections.
- HTTP/2 or streaming protocols if used in production.
- Client deadlines, proxy timeouts, and backend wait budgets.

A test through ClusterIP does not prove that a cloud load balancer or service mesh is configured correctly for draining.

## 9. A Lost Response Leaves the Business Outcome Ambiguous

The lab uses sleep and performs no writes. In real applications, the following sequence can happen:

```text
1. Pod A receives a POST creating operation K.
2. A commits the change in the database.
3. A begins sending the response.
4. The connection closes during Pod termination.
5. The client sees an error and does not know whether K succeeded.
```

No response does not mean the transaction rolled back. Conversely, an END log before flushing the response to the network does not prove the client received the full response.

A client retrying a POST without deduplication can apply the side effect a second time. Systems should have stable operation identifiers, idempotency rules on write paths, and a way to query committed outcomes.

Distinguish the identifiers:

| Identifier | Purpose |
| --- | --- |
| Request/attempt ID | Trace a single call and correlate logs |
| Operation/idempotency key | Recognize the same business operation across retries |
| Pod UID | Identify the lifecycle of the executing instance |
| Transaction/result ID | Look up durably stored results |

Retries must stay within defined deadlines and budgets; never assume a gateway can safely replay every request to another replica. Even read operations can consume heavy resources if multiple layers retry simultaneously.

If business logic has side effects outside the database, such as publishing messages or calling other services, HTTP graceful shutdown does not create a distributed transaction across those systems. Design side-effect protection and recovery explicitly.

## 10. Long Requests, Streaming, and Background Work

### Synchronous HTTP Requests with Bounded Duration

Set maximum processing times and shutdown budgets that fit the remaining duration of accepted requests. If a request can wait indefinitely on a dependency, draining has no reliable completion point either.

Clients or proxies may time out before the server. Whether client cancellation propagates to server-side work depends on the stack and application logic; never infer that work stopped from a client-side error.

### WebSockets, SSE, and Long-Lived Streams

Long-lived connections may not finish naturally before a rollout. Applications need a clean close or session handoff protocol: send a close notice, let clients reconnect, resume from an acknowledged offset, and bound wait times.

Infinite streams cannot be solved simply by setting a "long enough" grace period. Decide what state must be durably persisted so a reconnect neither loses nor duplicates critical data.

### Work Detached from the HTTP Request

If a controller submits work to an executor and returns a response, that work is no longer tied to an active HTTP request. Manage the executor lifecycle and job state explicitly.

A sound shutdown flow can look like:

```text
close admission for new work
  -> wait for or checkpoint running work
  -> return/record unfinished work for recovery
  -> close dependent resources in proper order
  -> exit process
```

Do not close the datasource or HTTP client before tasks needing them finish. Do not allow a scheduler loop to keep generating new work while the system is trying to drain.

## 11. Relationship to Spring Cloud Kubernetes

### DiscoveryClient and Spring Cloud LoadBalancer

Distinguish two call styles:

- The client calls a Service name and lets Kubernetes Service infrastructure pick the backend.
- The client fetches an instance list, picks an instance, and calls a Pod address directly.

With the second path, discovery caches, refresh intervals, and client instance filtering govern when a Pod stops being picked. A Service updating its backend set does not automatically fix a Pod address held by a client or an already-open connection pool.

Verify the discovery data source and instance-selection policy of your actual version. If RBAC prevents a client from watching resource changes, detect update failures rather than assuming backend lists are always fresh.

Regardless of how the backend was chosen, a request already running on A still depends on A's lifecycle to finish cleanly. Spring Cloud LoadBalancer does not migrate an in-flight request over to B.

### ConfigMap, Secret, and Configuration Watcher

A configuration change may only be refreshed, or it may trigger an intentionally deployed restart mechanism. Identify the actual action rather than treating all updates as having the same effect on requests.

If an update actually closes the context or replaces Pods, verify the corresponding graceful shutdown path. For in-flight requests, also define which configuration snapshot they use, avoiding mutating actively used resources without a clear lifecycle.

### Pod Health and Observability

Pod metadata helps tie requests to the right instance. Healthy or ready status is not proof that all prior requests have finished returning responses.

A useful log/trace record should connect the request ID, operation key if any, Pod UID, processing start time, commit time, processing end time, and shutdown start time. Final client outcomes remain a separate source of evidence.

You do not need to enable discovery, watchers, or a reload mechanism just to get HTTP graceful shutdown. Choose Spring Cloud Kubernetes features based on your deployment's actual needs.

## 12. Reading Results and Handling Common Failures

| Observation | Possibility to Check | Appropriate Action |
| --- | --- | --- |
| Old request completes after readiness becomes false | Usually expected behavior | Confirm the exact Pod and that the client received the response |
| New requests still reach Pod after state change | Not converged yet, connection reuse, direct Pod calls, or other routing policy | Classify connection types and measure propagation delay |
| Short requests cut off immediately on stop | JVM missed signal, graceful not active, or proxy closed early | Check entrypoint, shutdown logs, and every timeout |
| preStop ends very late, leaving little drain time | Hook budget consumed most of the grace period | Recalculate total budget and shrink hook work |
| END log present yet client reports error | Response not fully flushed or client hit deadline | Inspect network/proxy traces and business state |
| Streams delay Pod exit | No close protocol or unbounded connection lifetime | Design draining and session resumption |
| Pod disappears from API without confirming old process stopped | May involve forced deletion or unreachable node | Verify state on the node and guard writes from old instances |

Forced deletion does not wait for full confirmation that the old process stopped on the node; therefore, never treat a Pod disappearing from the API as proof that work ended. [Kubernetes: Forced Pod termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/#forced-pod-termination).

EndpointSlice conditions during termination can be cross-checked using [Kubernetes's tutorial on observing Pods and endpoints during termination](https://kubernetes.io/docs/tutorials/services/pods-and-endpoint-termination-flow/). Use endpoint state to understand routing; use logs, committed data, and client results to understand the fate of requests.

A complete design must achieve all three together: reduce admitting new work into the withdrawing instance, give already-accepted work a bounded window to finish, and provide recovery when outcomes remain ambiguous. Removing a Pod from the Service's target set addresses only part of that process.
