# Separating Liveness and Readiness with Spring Boot Actuator

## Objectives and Scope

In the **Actuator and Health** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson helps you design health signals so Kubernetes takes the right action: temporarily stopping traffic to an instance or restarting that instance's container.

After this lesson, you can:

- Distinguish liveness, readiness, and startup probes by their operational effects.
- Configure two separate health groups using Spring Boot Actuator.
- Choose the appropriate path, port, and thresholds for a Java application.
- Observe readiness changes without increasing restart counts.
- Avoid turning ConfigMap, Secret, DiscoveryClient, or downstream outages into restart loops.

The examples use Java 17 or newer, Spring Boot **3.5.x**, and a Spring MVC application with HTTP port `8080` and the default context path. Dependencies are managed by the project's Spring Boot BOM. If your application includes Spring Cloud Kubernetes, keep the compatible Spring Boot/Spring Cloud version set chosen by the project; this lesson does not require adding a Kubernetes starter solely to provide probes.

## 1. Three Questions Leading to Three Actions

Suppose `orders-api` has three replicas. One replica is reloading local data while the other two can still serve. Restarting the replica that is loading data may force it to redo that work from scratch. Temporarily taking it out of the traffic target pool is more appropriate.

Conversely, if internal state is corrupted and the instance cannot recover on its own, keeping the container running indefinitely provides no benefit. Only then is a signal needed allowing the platform to restart it.

| Check | Question | Action When Failures Reach Threshold |
| --- | --- | --- |
| Liveness | Is the instance still in a state where it can operate or self-recover? | Kubelet terminates the failing container; restarting follows the restart policy |
| Readiness | Is the instance ready to receive traffic right now? | The container loses its ready status; the Pod is removed as a ready target of a normal Service |
| Startup | Has the instance cleared the protected startup phase? | The container is terminated if startup fails within the allowed budget |

The startup probe only coordinates the initial phase. While it has not yet succeeded, kubelet does not run liveness or readiness probes. Once it succeeds, the other two probes operate independently; readiness failures do not trigger restarts by themselves. This is kubelet behavior, not a DiscoveryClient feature. [Source: Kubernetes — Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

```mermaid
flowchart TD
    S["Container starts"] --> P{"Startup probe succeeds?"}
    P -- "Not yet, within budget" --> P
    P -- "Failure threshold reached" --> X["Terminate container"]
    P -- "Yes" --> M["Periodically monitor two independent probes"]
    M --> L{"Liveness"}
    M --> R{"Readiness"}
    L -- "Pass" --> C["Keep running"]
    L -- "Failures reach threshold" --> X
    R -- "Pass" --> A["Can receive traffic via Service"]
    R -- "Failures reach threshold" --> B["Temporarily stop receiving traffic via Service"]
```

In a Deployment, a restart triggered by liveness usually happens inside the **same Pod**, so the Pod name can remain unchanged while `restartCount` increases. Do not use "the Pod name has not changed" to conclude the container never restarted. [Source: Kubernetes — Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

## 2. What States Does Spring Boot Provide?

Spring Boot provides `ApplicationAvailability`, storing two independent states in memory:

| State | Normal Value | Error or Refusing Value |
| --- | --- | --- |
| `LivenessState` | `CORRECT` | `BROKEN` |
| `ReadinessState` | `ACCEPTING_TRAFFIC` | `REFUSING_TRAFFIC` |

`BROKEN` expresses an internal state failure from which the application cannot recover on its own. `REFUSING_TRAFFIC` expresses that the instance does not currently want to accept traffic. These two values serve different purposes; they are not two names for a single "healthy" flag. [LivenessState](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/availability/LivenessState.html), [ReadinessState](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/availability/ReadinessState.html).

Actuator uses two health indicators to expose those states over HTTP:

- `LivenessStateHealthIndicator`: reads the liveness state.
- `ReadinessStateHealthIndicator`: reads the readiness state.

These are availability indicators, not a test suite for the application's entire business logic. A liveness endpoint returning success does not prove that all SQL queries, routes, or downstream connections work. [Liveness indicator](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/availability/LivenessStateHealthIndicator.html), [Readiness indicator](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/availability/ReadinessStateHealthIndicator.html).

By default, Boot marks the application live after the application context is refreshed; readiness switches to accepting traffic after `ApplicationRunner` and `CommandLineRunner` beans complete. If you launch a background task to load data after that point, Boot does not automatically know business data is still unready. Explicitly design a readiness signal for that task instead of assuming "Spring has started" equals "business is ready". [Source: Spring Boot — Application Availability](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html#features.spring-application.application-availability).

## 3. Configuring Actuator with Two Separate Groups

### 3.1. Dependencies

For a Spring MVC project that already uses Spring Boot dependency management, include these two starters:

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

Do not pin a separate version for Actuator if the project already manages versions via the Spring Boot parent/BOM. Actuator provides the endpoints; the Kubernetes manifest tells kubelet to use them. Adding the starter alone does not create probes in the Deployment. [Source: Spring Boot — Enabling production-ready features](https://docs.spring.io/spring-boot/3.5/reference/actuator/enabling.html).

### 3.2. Application Configuration

```yaml
server:
  port: 8080
  shutdown: graceful

spring:
  application:
    name: orders-api
  lifecycle:
    timeout-per-shutdown-phase: 20s

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
      show-components: never
      probes:
        enabled: true
        add-additional-paths: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState
```

This is the lesson's sample configuration; merge it into your application configuration rather than creating two duplicate `management` keys.

`probes.enabled: true` lets you use the same configuration when running locally. `add-additional-paths: true` exposes `/livez` and `/readyz` on the application port. The two `include` lists specify exactly which component determines each group. `show-details` and `show-components` keep probe responses lean without exposing health structure. [Source: Spring Boot — Common application properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html).

With this configuration:

| Path | Purpose |
| --- | --- |
| `/actuator/health` | Aggregated health, for observation/diagnostics per access policy |
| `/actuator/health/liveness` | Liveness health group |
| `/actuator/health/readiness` | Readiness health group |
| `/livez` | Additional liveness path on the application port |
| `/readyz` | Additional readiness path on the application port |

Without custom HTTP mappings, `UP` normally returns `200`, while `DOWN` and `OUT_OF_SERVICE` return `503`. Because aggregated health may include databases and other contributors, do not use `/actuator/health` for liveness. Boot does not add external system checks to the two probe groups by default. [Source: Spring Boot — Health and Kubernetes probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

### 3.3. Choosing the Port That Actually Needs Testing

If you set `management.server.port: 8081`, an administrative HTTP server might still respond while business port `8080` is impaired. In this lesson, kubelet calls `/livez` and `/readyz` on **8080**, even if the application later separates the management port.

Verify the actual path if you change the context path, base path, or proxy layer. Kubelet probes the Pod directly rather than going through an Ingress URL that might rewrite paths. Management port and path settings are described separately in [Spring Boot — Monitoring over HTTP](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html).

If Spring Security is active, allow kubelet to GET only the two probe URLs in accordance with the application's security policy. Verify the actual response: a login page, `401`, `403`, or a redirect is not an acceptable health signal. Do not solve this by opening all of `/actuator/**` or disabling authentication on business APIs. The sample configuration exposes only `health`; endpoints such as `env`, `configprops`, or `shutdown` are unnecessary for probes.

## 4. Sample Manifest and Understanding the Thresholds

The sample below targets a prepared `probe-lab` practice namespace. The image is a **placeholder**: replace it with an image of your application containing the configuration above that the cluster can pull. The numbers are starting points for the exercise, not optimal values for every system.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: probe-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: orders-api
          image: your-registry.example/orders-api:probe-lab
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 1
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: probe-lab
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

One replica makes state transitions easy to observe in the lab; deployments requiring high availability normally need multiple replicas.

How to read the example's choices:

- Startup has a budget of roughly `36 × 5 = 180 seconds` before being treated as a sustained failure. Tune using real startup measurements.
- Liveness requires three consecutive failures; a single slow response is not enough to restart.
- Readiness requires two failures to pull traffic, then two successes to become ready again. This reduces flapping when state oscillates.
- `timeoutSeconds: 2` requires the endpoint to respond quickly; do not put a long chain of network queries inside every probe.

Do not treat `failureThreshold × periodSeconds` as a stopwatch accurate to the second. Failure onset time, response timeout waiting, kubelet scheduling, and status updates all add latency. `successThreshold` for startup/liveness must be 1; readiness is permitted to use a higher threshold. [Source: Kubernetes — Configure probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Startup checks `/livez`, so it may succeed before business warm-up tasks finish. Readiness continues keeping the instance out of traffic during that period. There is no need to force liveness to fail merely because the application is still warming up.

## 5. Choosing Which Dependencies May Affect Probes

Start with one operational question: **If this check fails, will the action Kubernetes takes actually help?**

| `orders-api` Scenario | Liveness | Readiness and Recommended Handling |
| --- | --- | --- |
| Internal state corrupted with no self-recovery path | Can report failure | Should also stop receiving traffic |
| Rebuilding a local index that the API strictly requires | Keep live if process can recover | Refuse traffic until the index is usable |
| Shared database goes down | Do not tie database failure to liveness | Choose per service contract; weigh losing all ready replicas |
| Product recommendation service fails, order API has fallback | Keep live | Stay ready if committed core functionality still works |
| Kubernetes API temporarily unreachable, app still has cached config and addresses | Keep live | Do not pull traffic automatically if business behavior remains valid |
| New config is invalid, old config still works | Do not restart just because a refresh failed | Keep last valid version, log/metric it, and assess impact |

This table offers design guidance for hypothetical scenarios, not a built-in automatic algorithm in Spring Cloud Kubernetes.

For example, if every replica shares one database and all include `db` in readiness, a database outage makes every replica unready simultaneously. That decision can suit an API that can no longer do any useful work, yet it can also block routes that could still serve. Choose based on the API contract and fallback mechanisms rather than throwing every indicator into readiness by default.

Only once you accept that behavior and the application actually has the JDBC `db` health contributor should you consider:

```yaml
management:
  endpoint:
    health:
      group:
        readiness:
          include: readinessState,db
```

This is a **replacement** for the readiness section of the earlier configuration, not a second YAML block to append verbatim. Check the real contributor name; do not copy `db` into an application without a DataSource.

When an expensive dependency check is needed, you can design a background task that evaluates it with a finite timeout and have the indicator read the cached outcome. That design must bound result staleness, define recovery policy, and prevent replicas from hammering the dependency simultaneously. Probe endpoints should be cheap and add minimal load during an incident.

## 6. Putting Spring Cloud Kubernetes in Its Proper Role

Spring Cloud Kubernetes includes a Kubernetes health contributor providing context such as Pod, namespace, service account, and node. You can disable this contributor with `management.health.kubernetes.enabled=false` when not needed. Pod identity information does not replace a business readiness contract. [Source: Spring Cloud Kubernetes — Pod Health Indicator](https://docs.spring.io/spring-cloud-kubernetes/reference/pod-health-indicator.html).

Within this module's scope, distinguish:

- **DiscoveryClient** locates instances; **Spring Cloud LoadBalancer** picks instances client-side. They do not replace kubelet in deciding container restarts.
- **ConfigMap/Secret** supplies configuration; **Configuration Watcher** participates in the designed config update flow. One failed refresh does not by itself prove internal state is broken.
- **RBAC** governs permission to call the Kubernetes API. HTTP probes in this lesson do not require granting `get/list/watch` on Pods or Secrets to the application's service account.
- **Actuator** publishes signals. **Kubelet** reads signals as configured in the manifest.

If a service only needs HTTP probes, Spring Boot Actuator already covers that. Add Spring Cloud Kubernetes capabilities only when there is a clear application need, such as API-based discovery or the corresponding config loading/refresh mechanism.

## 7. Hands-On Exercise: Observing Two Different Behaviors

### 7.1. Prepare a State-Control Fixture

In an isolated lab application, place the following class in a component-scanned package. Enable the `probe-lab` profile for the exercise only. The fixture assumes no Spring Security; if your project uses Security, control POSTs must comply with project authentication and CSRF rules. Never ship fault-injection APIs to production or expose them via Ingress.

```java
package com.example.orders;

import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.LivenessState;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Profile;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("probe-lab")
@RequestMapping("/lab/availability")
public class AvailabilityLabController {

    private final ApplicationEventPublisher events;

    public AvailabilityLabController(ApplicationEventPublisher events) {
        this.events = events;
    }

    @PostMapping("/refuse")
    public ResponseEntity<Void> refuse() {
        AvailabilityChangeEvent.publish(
                events, this, ReadinessState.REFUSING_TRAFFIC);
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/accept")
    public ResponseEntity<Void> accept() {
        AvailabilityChangeEvent.publish(
                events, this, ReadinessState.ACCEPTING_TRAFFIC);
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/break")
    public ResponseEntity<Void> breakInstance() {
        AvailabilityChangeEvent.publish(
                events, this, ReadinessState.REFUSING_TRAFFIC);
        AvailabilityChangeEvent.publish(
                events, this, LivenessState.BROKEN);
        return ResponseEntity.noContent().build();
    }
}
```

`AvailabilityChangeEvent.publish` lets application components update availability state. Publishing the event does not directly call the Kubernetes API, does not restart the JVM by itself, and does not automatically block controller requests; the operational effect occurs when kubelet polls the probes and updates state. [Source: AvailabilityChangeEvent API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/availability/AvailabilityChangeEvent.html).

Package the fixture with the configuration, update the image in the manifest, and add to the lab container:

```yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: probe-lab
```

If the application needs other profiles, keep them in the profile list as appropriate. After deploying the lab manifest, wait for the Pod to become ready. The commands below use PowerShell and `curl.exe` to avoid the `curl` alias.

### 7.2. Capture a Baseline Before Injecting Faults

```powershell
kubectl -n probe-lab rollout status deployment/orders-api
kubectl -n probe-lab get pods -l app=orders-api

$probePod = kubectl -n probe-lab get pods -l app=orders-api -o jsonpath='{.items[0].metadata.name}'
kubectl -n probe-lab get pod $probePod -o jsonpath='{.metadata.uid}{" "}{.status.containerStatuses[0].restartCount}'
kubectl -n probe-lab describe pod $probePod
```

Record the Pod UID, restart count, and observation timestamp. The fixture has one container and one replica; if scaling the setup, select the right Pod and container.

Open a second terminal and keep port-forward running:

```powershell
kubectl -n probe-lab port-forward pod/$probePod 18080:8080
```

PowerShell variables are not shared across terminals. In the second terminal, reassign `$probePod` using the command above, or substitute the recorded Pod name directly.

From a third terminal:

```powershell
curl.exe -i http://127.0.0.1:18080/livez
curl.exe -i http://127.0.0.1:18080/readyz
```

Both should return `200` when the application is ready. If not, fix the path/port configuration before continuing.

### 7.3. Refuse Traffic While Keeping the Container Alive

```powershell
curl.exe -i -X POST http://127.0.0.1:18080/lab/availability/refuse
curl.exe -i http://127.0.0.1:18080/livez
curl.exe -i http://127.0.0.1:18080/readyz
kubectl -n probe-lab get pods -l app=orders-api -w
```

Expected results:

| Observation | Result |
| --- | --- |
| `POST /refuse` | `204` |
| `GET /livez` | `200`, status `UP` |
| `GET /readyz` | `503`, status `OUT_OF_SERVICE` |
| Pod after readiness fails threshold | `READY 0/1`; phase may remain `Running` |
| Restart count compared to baseline | Does not increase from this readiness failure |

Stop the watch with Ctrl+C, then inspect the EndpointSlice:

```powershell
kubectl -n probe-lab get endpointslices -l kubernetes.io/service-name=orders-api -o yaml
```

With the sample Service, the endpoint corresponding to the Pod will have `conditions.ready: false`; the address may still remain present in the EndpointSlice. Do not expect the address to disappear before concluding readiness took effect. This exercise does not use `publishNotReadyAddresses: true`, since that option changes published ready semantics. [Source: Kubernetes — EndpointSlice conditions](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/#conditions).

Port-forwarding to the **Pod** still allows calling the control API while the Pod is unready. That is handy for recovering the lab, but it does not prove the Service still routes traffic to the Pod. To test traffic routing, use another client inside the cluster calling `http://orders-api.probe-lab` and compare with EndpointSlice. When the sole replica is unready, the Service has no ready backend; the error a client observes depends on network path, proxy, and timeouts, not necessarily HTTP `503`.

### 7.4. Restore Readiness

```powershell
curl.exe -i -X POST http://127.0.0.1:18080/lab/availability/accept
curl.exe -i http://127.0.0.1:18080/readyz
kubectl -n probe-lab get pods -l app=orders-api -w
```

The readiness endpoint returns to `200` before kubelet necessarily records two consecutive successes. Wait for `READY 1/1`, stop watching, then recheck restart count and EndpointSlice. Success means the Pod returned to ready without restarting the container.

### 7.5. Report Broken Internal State

Run this only after recording evidence from the previous step:

```powershell
curl.exe -i -X POST http://127.0.0.1:18080/lab/availability/break
curl.exe -i http://127.0.0.1:18080/livez
kubectl -n probe-lab get pods -l app=orders-api -w
```

The fixture sets both readiness to refusing and liveness to broken. `/livez` returns `503` before the container is terminated, if you call it in time. After the liveness failure threshold is exceeded, observe the restart count increase, failed probe events, and the application restarting.

Port-forward may drop when the container restarts; reopen it to inspect. The fault state lives only in the fixture's memory, so after restarting, Boot runs its normal availability lifecycle again. This simulates the signal path, not a real deadlock test.

If you need to inspect the previous run:

```powershell
kubectl -n probe-lab logs $probePod -c orders-api --previous
kubectl -n probe-lab describe pod $probePod
```

Compare against the same Pod UID. If the UID changed, distinguish Pod replacement from a rollout/eviction versus a container restart inside the original Pod.

## 8. Readiness During Application Shutdown

During a rolling update or scale-down, a Pod may still be processing long-running requests. Coordinate readiness with graceful shutdown to reduce severed requests.

`server.shutdown: graceful` and `spring.lifecycle.timeout-per-shutdown-phase: 20s` in this lesson give the web server time to finish in-flight requests. The second property is a timeout **per shutdown phase**, not a guarantee that total shutdown always finishes in 20 seconds. How new requests are rejected also depends on the web server and open connections. [Source: Spring Boot — Graceful shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html).

`terminationGracePeriodSeconds: 30` in the manifest must be evaluated alongside termination hooks, shutdown phases, traffic draining time, and actual request characteristics. Do not reason "30 is greater than 20 so every request is guaranteed safe". Readiness and traffic-path propagation are not instantaneous; stale connections or clients hitting the Pod IP directly still need proper handling in the application.

## 9. Diagnosing by Observed Action

| Symptom | First Place to Check | Remediation by Cause |
| --- | --- | --- |
| Pod `Running` but `READY 0/1` | HTTP readiness, events, group membership | Find why traffic is refused; do not assume a restart is needed |
| Repeated restarts during startup | Startup/liveness events, previous logs, startup duration | Increase startup budget from metrics or fix stalled startup work |
| Database outage triggers mass restarts | Is liveness pointing to aggregated health? | Separate liveness from database checks |
| `/readyz` returns `404` | Probe config, additional paths, context path | Verify aliases are enabled and on the right port |
| Probe returns `401` or `403` | Security filters and permitted URLs | Permit GET on the probe paths per security policy |
| Probe succeeds yet API port is stalled | Is the probe hitting a separate management port? | Probe on the serving port and inspect thread/connection pressure |
| Readiness flaps continuously | Timeouts, thresholds, load, and dependency check cost | Reduce check cost, stabilize recovery thresholds, re-measure latency |
| Restart count rises while liveness is healthy | Last state, exit code, OOMKilled, events | Distinguish probes from self-exit, memory limits, and other causes |

Before raising timeouts, gather logs, events, and resource metrics. A liveness timeout caused by CPU starvation does not have the same fix as a corrupted internal state. Blindly tweaking probe parameters can mask symptoms without relieving resource pressure.

## 10. Practice Completion Criteria

You have met the objectives when you can explain and observe the following points:

1. Both probe URLs belong to separate health groups and use the right application port.
2. When explicitly refusing readiness, the Pod becomes unready while restart count stays unchanged.
3. When restoring readiness, EndpointSlice returns to ready after meeting the success threshold.
4. When explicitly reporting broken liveness, kubelet restarts the container after the failure threshold, backed by events and restart count.
5. A failed ConfigMap/Secret refresh or Kubernetes API error does not automatically report broken liveness.
6. Every dependency placed in readiness has a clear rationale tied to API behavior and the impact when all replicas lose that dependency simultaneously.
7. Fault-control APIs exist only in the lab fixture; real deployments keep probe endpoints minimal with proper access policies.

The core lesson is choosing **action-oriented signals**: readiness adjusts where traffic is routed; liveness should only permit restarts when restarting has a realistic chance of recovering the instance.
