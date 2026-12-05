# Readiness, Endpoint Changes, and In-Flight Calls

## Goal in the Load Balancing chapter

In the **SPRING_CLOUD_KUBERNETES** module, DiscoveryClient and Spring Cloud LoadBalancer help applications find and choose where to handle requests. When a Pod starts up, stops being ready, or prepares to shut down, the list of traffic targets must change too. However, readiness changes, endpoint updates, and completing an HTTP call are separate processes.

This lesson helps you understand that transition window and coordinate Spring applications with Kubernetes to reduce errors during deployments or Pod scale-downs. After this lesson, you will be able to:

- Distinguish readiness, liveness, endpoint status, and the application's actual serving capability.
- Explain why requests can still reach a Pod that just lost readiness.
- Separate new backend selection from already-open connections and in-flight requests.
- Coordinate graceful shutdown, `preStop`, Pod termination grace periods, and rollout policies.
- Observe changes from Kubernetes to the caller to identify where stale addresses remain in use.

Examples use caller application `checkout` and service `catalog` with two Pods A and B in the `learning` namespace. The main scope is regular HTTP requests through a selector-backed Service or DiscoveryClient. Timing values are illustrative numbers and must be tuned for your version, web server, network infrastructure, and actual request duration.

## 1. What does readiness control?

Readiness describes whether a Pod is ready to be selected for traffic by the corresponding mechanism. It is not a command broadcast to all HTTP clients to immediately close open connections.

| Signal or state | Meaning to understand | What cannot be inferred solely from this signal |
|---|---|---|
| Container `Running` | Container process is running | Business APIs are ready to serve |
| Pod `Ready` | Pod readiness conditions are met | All business call paths will succeed |
| Readiness probe fails | Readiness check condition is not met | JVM has died or in-flight requests must be aborted |
| Liveness probe fails past threshold | May trigger a container restart | An external dependency will be fixed by restarting |
| Endpoint marked unready | Target selector should reconsider endpoint usability | All callers updated their lists simultaneously |
| Graceful shutdown in progress | App is closing under a mechanism letting eligible work finish | Can wait indefinitely for all long-lived connections |

For instance, `catalog` might be running while still loading data required to serve. If readiness checks only whether TCP opens, the Pod may receive requests before it is truly ready to serve. Conversely, a health check overly coupled to a shared external system can make all Pods lose readiness at once when only one feature is impacted.

Spring Boot provides health groups for liveness and readiness. Which dependencies belong in readiness should tie directly to serving capability; liveness should avoid depending on the health of a shared external system. See [Kubernetes probes in Spring Boot](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

## 2. From readiness to backend selection is an update chain

```mermaid
flowchart LR
    A[Application readiness state] --> B[Kubelet observes probe]
    B --> C[Pod condition and endpoint resource]
    C --> D[Network or discovery mechanism observes change]
    D --> E[Target list at selector is updated]
    E --> F[Target selected for next call]
```

There is no single shared instant when every layer in the diagram changes state together. The actual chain may include:

- Probe period and success/failure thresholds.
- Updating Pod status and endpoint resources.
- Watch, informer, or resync latency.
- Caches in Discovery Server, DiscoveryClient, or LoadBalancer suppliers.
- Service routing mechanisms and connections reused by HTTP clients.

An estimation model can help frame observation questions:

```text
Delay to stop selecting old Pod
  ≈ detecting readiness change
    + propagating/updating state
    + refreshing the list on the caller's active path
```

This is not a guaranteed formula or a strictly linear sum. Some tasks happen concurrently, and some layers have independent update mechanisms. What matters is measuring when the caller actually stops selecting that Pod, not merely when `kubectl` displays `Ready=False`.

Removing an endpoint from the candidate set does not move an already-selected request over to another Pod. Once a request is sent, the application is handling a specific connection and business context.

## 3. Reading EndpointSlice conditions accurately

EndpointSlice contains addresses, ports, and endpoint conditions. Three important conditions are:

| Condition | How to read it |
|---|---|
| `ready` | Convenient signal for choosing ready endpoints for normal traffic |
| `serving` | Signal indicating currently serving, useful when evaluating termination separately |
| `terminating` | Endpoint is in the process of terminating |

Normally `ready` corresponds to `serving` and not `terminating`; Services with `publishNotReadyAddresses: true` are an exception to check. Proxies normally skip terminating endpoints, though they may use endpoints that are both `serving` and `terminating` when all available endpoints are terminating. See [EndpointSlice conditions](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/#conditions).

Abbreviated example of an endpoint terminating yet still serving eligible work:

```yaml
endpoints:
  - addresses:
      - 10.42.2.17
    conditions:
      ready: false
      serving: true
      terminating: true
```

This is illustrative data for reading status, not an instruction to manually edit controller-managed EndpointSlices.

Three points to keep in mind when diagnosing:

1. An endpoint still existing in the resource does not mean it remains in the ready target set.
2. An endpoint unready due to a failed probe differs from an endpoint terminating; read both conditions and Pod lifecycle.
3. Consumers interpret conditions according to their implementation; do not assume every DiscoveryClient or proxy behaves identically across all versions.

If a Service has multiple EndpointSlices, inspect all slices belonging to the Service, not just a single resource with a convenient name. New and old Pods can appear in different slices.

## 4. POD and SERVICE have different update points

| Call path | Who selects the Pod-related target? | Where stale data may persist |
|---|---|---|
| LoadBalancer `POD` mode | Application selects instance from discovery | Discovery data, supplier, caller-side caches |
| LoadBalancer `SERVICE` mode | Application selects Service; network infra handles path to backend | Service/endpoint state in network infra, existing connections |

In `POD` mode, a cached instance may still hold Pod A's IP after A loses readiness. If the caller picks from that list, it may still open a direct connection to A during the transition window.

In `SERVICE` mode, Service DNS usually stays stable while backends change. The caller does not necessarily need to change hostnames, yet that does not mean readiness synchronized instantly across every routing component. Existing connections to the old backend also have their own lifecycle.

### 4.1. Do not accidentally route business traffic to unready endpoints

With Spring Cloud Kubernetes DiscoveryClient, understand this setting:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        include-not-ready-addresses: false
```

This property defaults to `false` per documentation; setting `true` can help when observing unready instances, but should not be used to cure an empty business list. When using HTTP DiscoveryClient, configure this appropriately on the side producing discovery data. See [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Also check `publishNotReadyAddresses` on the Service and the actual endpoint source used by the implementation. A client flag is no substitute for understanding what Kubernetes is publishing.

### 4.2. Client-side caches and health checks

Spring Cloud LoadBalancer includes instance-list caching and can be configured with a health-check supplier. These are separate layers; an endpoint change event does not prove every cache invalidates at the same instant. See [Spring Cloud LoadBalancer cache and instance health checks](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

When evaluating a call path, determine:

- Which caches exist and how entries expire or refresh?
- Is client health checking actually enabled with the right supplier?
- Which path, port, and protocol does it probe?
- Does the health endpoint reflect the required business readiness?

A TCP check or generic `/actuator/health` can give different results from `/actuator/health/readiness`. When adding client-side health checks, weigh the cost against caller count and instance count; do not turn them on just to add another check layer.

Lowering TTL can reduce stale-list age while increasing lookups and related load. A small TTL does not eliminate races between instance selection time and request dispatch time.

## 5. What happens to an in-flight call?

Separate the stages of a request:

| Stage when Pod A loses readiness | What can happen |
|---|---|
| Backend not yet selected | May choose B if list updated; may still choose A if info is stale |
| Selected A, connection not yet established | Connect may succeed, be refused, or time out depending on listener/network state |
| Request already accepted by A | Can continue processing if the process and required resources remain active |
| Data written, response not yet returned | Caller may not receive a result even though business side effects happened |
| Keep-alive or HTTP/2 connection still open | Behavior for next request/stream depends on client, web server, and drain mechanics |
| Long-lived streaming connection | Needs termination, reconnect, or session-resumption policy per protocol |

Readiness does not migrate an in-flight transaction from A to B. LoadBalancer can select an instance for a new attempt, but that is a fresh execution, not a transfer of memory, transactions, or partially built responses.

If A stays alive and is configured to shut down cleanly, already-accepted requests have a chance to finish. If A is killed, crashes, or its node disconnects, application graceful shutdown may not run completely. Test these scenarios separately with intentional rollouts.

A request outlasting the drain window or caller deadline can still be cut off. Do not set a goal of “zero lost calls” solely by enabling a readiness probe.

## 6. Illustrative timeline of the transition window

Suppose R1 is being handled by Pod A when the application reports unready. The caller still holds an old list briefly:

| Illustrative time | Event | Meaning |
|---|---|---|
| `t0` | A accepts R1 | R1 already has a handler |
| `t1` | A's readiness turns unready | Does not prove all callers received the change |
| `t2` | Caller with stale list selects A for R2 | R2 may reach A or error depending on listener state |
| `t3` | Target selector removed A; R3 goes to B | Applies only to new selections on the observed path |
| `t4` | R1 finishes on A during drain window | No migration of R1 to B occurred |
| `t5` | A exits after finishing permitted work | New requests require another backend |

This is one plausible scenario, not a mandatory synchronized sequence across every layer. When a Pod is deleted, endpoint updates and container termination proceed across different components.

To analyze R2 accurately, you need to know when the caller chose the backend, when the connection opened, when the server received the request, and when graceful shutdown began. Having only the caller request start time and a “Pod terminating” line is rarely enough to pinpoint the cause.

## 7. Coordinating graceful shutdown with the Kubernetes lifecycle

### 7.1. Two goals that must be achieved together

An effective drain process needs to:

1. Reduce/stop sending new work to the departing Pod.
2. Preserve enough time and resources for accepted work to finish within allowed limits.

Stopping the process immediately before target selectors update can cause connection refused or reset errors for new requests. Merely reporting unready without a termination plan can leave the Pod holding connections and resources for too long.

### 7.2. preStop and termination grace period

During normal termination, `preStop`, if defined, must finish before TERM is sent to the container. The `terminationGracePeriodSeconds` countdown starts before the hook runs, so hook duration draws from the same budget as application shutdown time. See [Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/).

Endpoint state updates and kubelet stopping the container are not a sequential transaction guaranteeing the application is fully deregistered before TERM. See [Pod termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/) and measure on real infrastructure.

A short wait in `preStop` is sometimes used to allow routing updates time to propagate. It does not verify that all callers have updated. Never treat `sleep 5` as proof that draining is complete.

The application must also receive the stop signal properly. Check the container entrypoint and signal forwarding to the JVM; do not assume pressing Stop in an IDE behaves identically to Pod termination.

### 7.3. Illustrative Spring Boot configuration

Example for an HTTP application with Spring Boot Actuator and a supported web server:

```yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
management:
  endpoint:
    health:
      probes:
        enabled: true
```

Graceful shutdown lets existing requests finish within the wait period and stops accepting new requests according to web server mechanics. How new requests are rejected, especially on persistent connections, depends on the implementation. The timeout property above applies to **each shutdown phase**, not automatically as a total cap across all shutdown activity. See [Spring Boot Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html).

Background tasks detached from the HTTP request lifecycle, consumers, schedulers, or separate async processing need their own shutdown mechanisms. Do not assume all work is waited on by the web server just because HTTP graceful shutdown is enabled.

### 7.4. Allocating the shutdown budget

One design constraint to verify is:

```text
preStop duration
  + actual application shutdown duration
  + safety margin
  ≤ terminationGracePeriodSeconds
```

For example, a Pod has a 45-second budget. The team might allocate 5 seconds for the hook, up to 20 seconds for HTTP drain, 10 seconds for other shutdown tasks, and 10 seconds of headroom. This is an allocation to measure and test, not a guarantee automatically produced by setting `20s`.

If multiple phases wait sequentially, actual shutdown duration can exceed expectations. When the allowed period expires, an unstopped process can be forcefully terminated. Do not rely on tiny extra delays or exceptional behavior as normal operating headroom.

Caller timeouts must align as well: a server waiting 20 seconds will not help an 8-second request succeed for a caller that times out after 2 seconds. In that case, the business work may finish while the response never reaches the caller.

## 8. Illustrative rollout and probe configuration

The excerpt below illustrates fields inside a Deployment that already has appropriate image, selector, labels, and resources. The app is assumed to serve both HTTP and Actuator on port `8080`:

```yaml
spec:
  replicas: 2
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: catalog
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
```

This `exec` hook only works if the image contains `/bin/sh` and `sleep`. For images lacking those binaries, choose a different hook or drain mechanism. It illustrates waiting during Pod termination and does not alter the readiness of a normally running Pod.

Meaning of the rollout policy in the example: one extra Pod can be created while available Pods in the Deployment are not intentionally dropped below the required level during a rolling update; `minReadySeconds` requires a Pod to stay ready before counting as available under that policy. See [Deployment RollingUpdate](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-update-deployment).

`minReadySeconds` does not block a Service from sending traffic to an already-Ready Pod. It governs Deployment rollout progression. Nor is there a guarantee that two replicas always hold enough capacity if one Pod fails unexpectedly or the cluster lacks resources to schedule a new Pod.

Probe period and thresholds affect detection time, but do not establish a hard convergence bound for all callers. Tune them based on application latency and recovery speed, avoiding overly sensitive probes that bounce Pods in and out of the endpoint set.

If Actuator runs on a separate management port, a green probe on that port might not reflect ability to accept requests on the business port. Verify both the probe path and live traffic path, along with authentication so kubelet can reach the required endpoint.

## 9. Changing readiness inside a Spring application

Availability events can be published when an application intentionally prepares to leave the traffic-receiving set. Example component enabled only under a lab profile:

```java
package example.catalog;

import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("drain-lab")
public class ReadinessLabControl {

    private final ApplicationEventPublisher eventPublisher;

    public ReadinessLabControl(ApplicationEventPublisher eventPublisher) {
        this.eventPublisher = eventPublisher;
    }

    public void markNotReady() {
        AvailabilityChangeEvent.publish(
                eventPublisher, this, ReadinessState.REFUSING_TRAFFIC);
    }
}
```

The method must be invoked from a defined lab or internal admin mechanism; declaring the component does not call the method on its own. Availability events are described in [Spring Boot Application Availability](https://docs.spring.io/spring-boot/reference/features/spring-application.html#features.spring-application.application-availability).

The event updates the application's readiness state so corresponding health indicators/probes reflect that state. It does not call the Kubernetes API, delete endpoints, or close all HTTP connections by itself. If new work must be rejected immediately at the application layer, implement admission controls and drain mechanics beyond publishing state.

Similarly, `Ready=False` from a failed probe does not automatically emit SIGTERM to start graceful shutdown. Testing readiness changes alone and testing Pod termination are two different scenarios.

Do not expose an unauthenticated endpoint toggling this state just for convenience. If a real management API is required, design explicit access control and operational lifecycle; the code above illustrates only the in-app state update point.

## 10. Errors, retries, and business correctness

During the transition window, a caller may encounter connection reset, refused, timeout, or a service-unavailable response. Before retrying, determine how far the request progressed and whether repeating the operation is safe.

For example, `checkout` sends an order-creation command to A. A writes the order to the database but stops before sending the response. The caller sees a connection error and retries against B. Without deduplication, the system may create two orders even though both sides enabled readiness and graceful shutdown.

A retry policy should clarify:

- Which errors are retried and whether a different backend is picked for the retry.
- Attempt limit, backoff, and total deadline.
- Idempotency key or business guard preventing duplicate effects on write operations.
- Preserving the same operation identifier when switching to another instance.

Do not assume a retry will pick B: if the list has not updated or the retry mechanism pins the old instance, the retry can still go to A. Retries also cannot resume a half-transmitted stream without protocol/business continuation mechanisms.

If no usable endpoints remain, return a dependency error or a properly designed fallback result. Never turn “no backend available” into empty business data, nonexistent product errors, or falsely succeeded operations.

Readiness and graceful shutdown reduce operational risk. Correctness of write operations still requires transactions, idempotency, and proper reconciliation.

## 11. Practice observing endpoint changes and requests

The steps below are for a test environment with multiple replicas, a caller integrated with Spring Cloud LoadBalancer, and a lab endpoint returning the handling Pod's identity. Do not treat illustrative outputs as logs from a verified cluster.

### Step 1: Record initial state

Read-only commands, run in separate watch terminals as needed:

```bash
kubectl get pods -n learning -l app=catalog -o wide --watch

kubectl get endpointslices -n learning \
  -l kubernetes.io/service-name=catalog -o yaml --watch

kubectl get service catalog -n learning -o yaml
```

If the implementation uses Endpoints or another data source, watch that resource as well. For discovery reading the Kubernetes API, verify `get`, `list`, `watch` permissions on required resources and namespaces; for HTTP DiscoveryClient, check the Discovery Server performing the reads.

Record Pod UID, name, IP address, and status so new Pods are not confused with old Pods. IPs can be reused over time; a name or address alone does not always uniquely identify one Pod lifetime.

### Step 2: Create two observable request types

Prepare in the test application:

- A short request returning backend identity and request ID.
- A request with bounded processing time, e.g., around 8 seconds, to track in-flight work.

Send requests through the load-balancer-integrated HTTP client itself. Caller logs should include selection timestamp, chosen instance, attempt number, and outcome. Backend logs should include start/end timestamps, request ID, and Pod identity.

If you only run `curl` straight against Service DNS, you are testing Service load balancing; that test does not prove Spring Cloud LoadBalancer `POD` mode's instance list changed.

### Step 3: Test readiness and Pod termination separately

In the lab, use the prepared mechanism to flip A's readiness without stopping the process yet. Observe endpoint changes, when the caller stops picking A, and whether in-flight R1 completes.

Next, run a controlled rollout to observe real termination lifecycle. Cross-check when the Pod receives termination, hook start/end, graceful shutdown start, active request count, and process exit time.

For the 8-second request, confirm the caller deadline and remaining drain budget are sufficient for the test. If testing a request longer than the drain window, record how it is terminated and how the caller reacts rather than assuming it will complete.

### Step 4: Correlate on a shared timeline

| Evidence | Timestamp to record |
|---|---|
| App changes readiness | When state is published or probe begins failing |
| Kubernetes observes change | Pod condition and EndpointSlice condition change |
| Caller updates | Last selection of A, first use of list without A |
| In-flight request | When A accepts and when request completes |
| Termination process | Hook, stop signal, drain start/end, process exit |
| Outermost outcome | Status/exception and latency actually seen by caller |

Synchronize component clocks appropriately, correlate via trace/request IDs, and avoid inferring order solely from delayed log collection. Separate “when the event happened” from “when the operator saw it.”

### Step 5: Test meaningful variations

Compare a valid cache against a refreshed cache, reused connections against fresh connections, short requests against long requests, and one Pod departing against all backends becoming unready. When meshes, Ingress, or proxies sit in the path, observe their drain mechanics too.

The acceptance goal is understanding the transition window and keeping errors/latency within agreed bounds. Do not set the criterion simply as “no old IP left in one EndpointSlice snapshot.”

## 12. Diagnosis and choosing appropriate actions

| Symptom | Hypothesis to check | Direction to take |
|---|---|---|
| Pod `Ready=False` yet new requests still arrive | Probe/endpoint not converged, stale cache, open connections, or proxy behavior | Compare timeline at exact selector and transport |
| Endpoint changed yet POD mode still calls old IP | Discovery/supplier/cache unrefreshed or picked prior to change | Observe instance source and selection timestamp |
| SERVICE mode still sends traffic to old Pod | Old connections, update latency, or terminating endpoint policy | Inspect network path and connection lifecycle |
| In-flight requests reset during rollout | Missing graceful shutdown, signal missed by JVM, short drain budget, or proxy exited early | Inspect full shutdown chain |
| `preStop` exists yet Pod still killed | Hook consumes budget, multi-phase shutdown, or work too long | Measure actual times and reallocate budget |
| New Pod gets traffic before ready to serve | Readiness check too shallow or misses business warmup | Redesign readiness conditions |
| Readiness flaps continuously | Probe too sensitive, overload, or unstable shared dependency | Adjust based on root cause and metrics |
| Caller sees error yet data was written | Response lost after business action ran | Reconcile by operation ID and ensure idempotency |
| All Pods lose readiness together | Shared dependency or overly broad health config | Review feature scope, remaining capacity, and error policy |

ConfigMap can supply probe or client configs; Secret can supply TLS material; Configuration Watcher can participate in a designed config-update mechanism. They do not replace endpoint watches, draining, or open-connection management.

When changing configuration, know which components require a rollout, which reload dynamically, and which caches still retain old values. Add extra health checks, caches, or watchers only when they solve an identified problem; more layers can also add latency and blind spots.

A properly designed departure from the serving set clarifies when target selection stops for new work, how long existing work waits, and what happens when limits expire. Readiness provides the signal; networking, discovery, the HTTP client, and the application together determine the behavior callers actually experience.
