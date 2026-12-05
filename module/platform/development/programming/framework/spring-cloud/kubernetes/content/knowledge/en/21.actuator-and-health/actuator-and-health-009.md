# Distinguishing In-Application Signals from Pod Status

In the **Actuator and Health** chapter of the **SPRING_CLOUD_KUBERNETES** module, a common question is: why does Actuator report healthy while the Pod is not Ready, or why is the application refusing traffic while the Pod still shows phase `Running`? Those outcomes can be completely consistent because they describe different layers of the system.

The Spring application knows its internal state and the dependencies it checks. Kubelet knows probe outcomes and container lifecycle. Kubernetes aggregates additional conditions to represent Pod state; routing mechanisms have their own update timing. No single value should be treated as an instantaneous mirror of every other layer.

This lesson uses examples with **Spring Boot 3.5.x**, Java 17 or newer, and **Spring Cloud Kubernetes 3.3.x** under your project's compatible BOM. The application needs Actuator and a web server to serve HTTP probes. Connecting availability to probes belongs to Spring Boot and Kubernetes and does not require enabling every Spring Cloud Kubernetes feature.

After this lesson, you can:

- Distinguish availability state, health responses, probes, container state, Pod phase, and Pod conditions.
- Explain why `Running`, `UP`, and `Ready=True` are not synonymous.
- Predict the effect when readiness or liveness changes.
- Correlate application signals with multi-container Pods and EndpointSlices.
- Investigate discovery, RBAC, or configuration update errors without wrongly concluding the Pod must restart.

## 1. Name Each Signal Layer Accurately

| Layer | Example | Component Producing or Aggregating | What It Describes |
| --- | --- | --- | --- |
| In-app availability | `ReadinessState.REFUSING_TRAFFIC` | Spring Boot and application code | Internal state regarding ability or intent to serve |
| Health indicator/group | `UP`, `DOWN`, `OUT_OF_SERVICE` | Actuator and selected contributors | Check outcome within a specific scope |
| HTTP probe response | HTTP `200`, `503`, timeout | Application web server and network path | What kubelet actually observes through the endpoint |
| Container probe result | Pass/fail after thresholds | Kubelet | Outcome after schedule, timeout, and threshold evaluation |
| Container state | `waiting`, `running`, `terminated`; `ready` | Container runtime and kubelet | Container process along with its ready status |
| Pod phase | `Pending`, `Running`, `Succeeded`, `Failed`, `Unknown` | Kubernetes | Summary of Pod lifecycle |
| Pod conditions | `ContainersReady`, `Ready`, `Initialized` | Kubelet or responsible controller | Distinct conditions of the Pod |
| Endpoint state | `ready`, `serving`, `terminating` | Controller managing EndpointSlices | Information routing components can act upon |

For example, `readinessState` is a health contributor ID; `readiness` is a health group name; `ReadinessState` is a state enum in Spring Boot; and `Ready` is a Pod condition name. They are related, not the same data field.

When reporting incidents, avoid saying "health is red". Write specifically: "`/readyz` on Pod A returned HTTP 503 at 10:15:02, while `status.conditions[Ready]` read from the API at 10:15:03 was still True". That keeps source, timestamp, and scope intact for every observation.

## 2. In-Memory State Is Not a Network Check Result

### 2.1. Spring Boot Availability

Spring Boot maintains two commonly used availability states:

| Type | Value | Meaning Inside the Application |
| --- | --- | --- |
| Liveness | `CORRECT` | Internal state is considered valid to keep running |
| Liveness | `BROKEN` | Internal state is broken per availability model; needs appropriate recovery |
| Readiness | `ACCEPTING_TRAFFIC` | Application is ready to receive traffic |
| Readiness | `REFUSING_TRAFFIC` | Application does not want to receive traffic right now |

Per Spring Boot's lifecycle, an application may have initialized its context while still executing `ApplicationRunner` or `CommandLineRunner` beans. Thus, it can be live before it is ready. Lifecycle readiness flips to accepting traffic only after those startup runners finish. See [Spring Boot: Application Availability](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html#features.spring-application.application-availability).

This is not an automatic detector for every deadlock, business bug, or overload condition. If extra business conditions apply, the application must represent them via availability events or an appropriate health contributor.

### 2.2. Actuator Exposes State Through Health Groups

With standard probe configuration, `livenessState` and `readinessState` are exposed via the liveness and readiness groups. For instance, readiness refusing traffic can produce:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"status":"OUT_OF_SERVICE"}
```

However, an availability value existing in memory does not guarantee the HTTP endpoint is reachable. Before the web server starts or after it closes its connector during shutdown, kubelet can get connection refused or a timeout instead of JSON.

Conversely, JSON `UP` is only meaningful within the scope of the queried contributor or group. Aggregated health may include dependencies excluded from readiness. Do not use `/actuator/health` to infer `/actuator/health/readiness` without knowing the members of both scopes.

### 2.3. Kubelet Observes External Results

With HTTP probes, kubelet evaluates the HTTP response and request completion, without parsing JSON to infer business logic. A wrong path returning `404`, a security rule returning `401/403`, or a timeout can all fail the probe even while JVM readiness remains `ACCEPTING_TRAFFIC`.

Responsiveness also depends on timeout, period, and probe thresholds. [Kubernetes: Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) describes these parameters and how probes are evaluated.

Therefore, always separate two questions: **what is the application publishing, and can kubelet actually read it through the configured probe path?**

## 3. Reading Container State, Pod Phase, and Pod Conditions Properly

### 3.1. A Running Container Is Not Necessarily Ready

`status.containerStatuses` holds information per container, for example:

```yaml
containerStatuses:
  - name: app
    ready: false
    restartCount: 0
    state:
      running:
        startedAt: "2026-11-24T03:00:00Z"
```

This abbreviated snippet shows a container whose process is running yet does not meet readiness criteria. Failing readiness does not have to terminate the process.

When a container just restarted, also inspect `lastState`, reason, exit code, and timestamps to see how the previous run ended. A container restart inside the same Pod does not necessarily create a new Pod UID.

### 3.2. `Running` Is a Lifecycle Phase

A Pod in phase `Running` does not mean every container is healthy or the application is ready to handle requests. Phase is a lifecycle summary, not a success report for every business API.

The `STATUS` column in `kubectl get pods` can also display values such as `CrashLoopBackOff` or `Terminating`. Those are user-friendly display summaries, not all literal values of `status.phase`. See [Kubernetes: Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

For example, a Pod showing `STATUS=CrashLoopBackOff` indicates investigating a container backing off after repeated failures, whereas phase itself has no enum named `CrashLoopBackOff`. `Terminating` normally relates to deletion; check `metadata.deletionTimestamp` as well.

### 3.3. `Ready` Is a Pod Condition

Common conditions to inspect include:

| Condition | Diagnostic Question |
| --- | --- |
| `PodScheduled` | Has the Pod been scheduled onto a node? |
| `Initialized` | Have init steps in the Pod spec completed? |
| `ContainersReady` | Are the relevant containers marked ready? |
| `Ready` | Does the Pod meet Kubernetes readiness criteria? |

The exact list of conditions can vary by cluster version and features. Each condition has its own status—such as `True`, `False`, or `Unknown`—along with reason/message and transition timestamp.

For Pods declaring `readinessGates`, container readiness alone is insufficient: required custom conditions must also be satisfied. An un-updated gate from a controller can hold a Pod unready even when the application and every container are ready. See [Kubernetes: Pod Conditions](https://kubernetes.io/docs/concepts/workloads/pods/pod-condition/).

The `READY` column formatted like `1/2` or `2/2` in the Pod table primarily shows how many containers are ready. When gates exist, do not rely on that fraction alone instead of checking the `Ready` condition.

## 4. Probes Are a Bridge, Not Instant Synchronization

Typical readiness flow:

```text
Application changes ReadinessState
                  │
                  v
Actuator returns readiness group result
                  │
                  v
Kubelet calls the right endpoint and applies probe thresholds
                  │
                  v
Container ready status is updated
                  │
                  v
Pod Ready is aggregated with other containers and readiness gates
                  │
                  v
EndpointSlice and routing components receive the update
```

Those arrows represent processing steps, not an atomic transaction. Within a brief window, two observers reading two different layers can see inconsistent results.

Probes have distinct roles:

| Probe | Effect When Threshold Fails | What Must Not Be Inferred |
| --- | --- | --- |
| Startup | Kubelet handles failed startup per applicable restart policy | Business readiness is complete merely because startup succeeded |
| Liveness | Kubelet terminates the container and applies restart policy | That a brand-new Pod object is definitely created |
| Readiness | Container becomes unready, contributing to Pod unreadiness | Automatic JVM restart or canceling all in-flight requests |

When a startup probe is present, Kubernetes defers liveness/readiness until startup succeeds. This lets you allocate a dedicated startup window. The mechanism is described in [Kubernetes: Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Without a configured readiness probe, Kubernetes does not automatically know which Actuator endpoint to call. Creating a health group in Spring Boot does not automatically add a `readinessProbe` to a Deployment.

## 5. Example Connecting Availability to Probes

### 5.1. Spring Boot Side

The configuration below intentionally uses only the two availability contributors to keep the bridge clear:

```yaml
server:
  port: 8080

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
      show-details: never
      show-components: never
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState
```

The two additional paths `/livez` and `/readyz` listen on the main serving port. This is helpful when Actuator uses a separate management port: a probe still succeeding on the management port does not prove the business port is accepting connections. See [Spring Boot: Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

If the application uses Spring Security, permit kubelet to reach the exact probe endpoints per system policy. `show-details: never` only limits payload content; it does not grant HTTP access or bypass login requirements.

### 5.2. Kubernetes Side

The snippet below is a **Pod spec fragment**, normally placed inside `spec.template.spec` of a Deployment. Merge it with your application manifest rather than using it as a complete Deployment:

```yaml
containers:
  - name: app
    image: registry.example.com/learning/order-api:1.4.2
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
    readinessProbe:
      httpGet:
        path: /readyz
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 2
      successThreshold: 2
```

Replace the illustrative image with a real image. With a standard Deployment, containers follow the workload's restart policy; this lesson does not alter that policy.

The startup probe here checks liveness, so it may succeed before business initialization tasks finish. Meanwhile, readiness can still fail until the application is genuinely ready. Those are two intentional milestones.

Do not interpret `periodSeconds × failureThreshold` as an exact state-transition timer guarantee. Probe scheduling, failure onset, timeouts, and status update loops all affect observed timing. `successThreshold: 2` can also create a brief wait after recovery before the Pod flips back to ready.

## 6. Example of Actively Refusing Traffic Inside the Application

A running application may need to stop receiving new traffic to perform a controlled administrative task. The example below updates availability only inside Spring, without calling the Kubernetes API or patching Pod status:

```java
package example.health;

import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;
import org.springframework.stereotype.Component;

@Component
public final class AdmissionControl {

    private final ApplicationContext context;

    public AdmissionControl(ApplicationContext context) {
        this.context = context;
    }

    public void refuseNewTraffic() {
        AvailabilityChangeEvent.publish(
                context, ReadinessState.REFUSING_TRAFFIC);
    }

    public void acceptNewTraffic() {
        AvailabilityChangeEvent.publish(
                context, ReadinessState.ACCEPTING_TRAFFIC);
    }
}
```

Place this class within component-scan scope. Designed administrative workflows or business code can inject the bean and call its methods after startup completes. The event publishing API is documented at [Spring Boot: AvailabilityChangeEvent](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/availability/AvailabilityChangeEvent.html).

Do not expose an arbitrary public management endpoint just to call these two methods. When recovering, publish `ACCEPTING_TRAFFIC` only after all serving criteria are met. If multiple components control readiness, establish a clear aggregation mechanism and state ownership; one component must not accidentally re-enable traffic while another still needs refusal.

Assuming the group and probe configuration from the previous section, calling `refuseNewTraffic()` triggers:

1. In-app readiness switches to `REFUSING_TRAFFIC`.
2. The readiness endpoint reflects the non-serving state, typically HTTP 503 under default mapping.
3. Liveness can keep returning 200 because liveness state did not change.
4. After the configured checks and updates, the container/Pod transitions to unready.
5. Pod phase can stay `Running`; no restart is needed merely because readiness failed.

`REFUSING_TRAFFIC` expresses application intent via the readiness API, as defined in [Spring Boot: ReadinessState](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/availability/ReadinessState.html). By itself, that event is not a request blocker inside the web server. While routing has not converged, over existing persistent connections, or when calling the Pod IP directly, requests can still reach the application.

If business rules require hard-blocking an operation, enforce admission in the request handler itself alongside readiness. Also handle message consumers or background workers separately: HTTP readiness does not automatically pause them.

## 7. Interpreting Seemingly Contradictory Combinations

The table below gives illustrative scenarios, not a guarantee that only one root cause ever produces a combination:

| Observation | Possible Explanation | Next Thing to Check |
| --- | --- | --- |
| Pod `Running`, `/readyz` returns 503 | Process is alive, yet app is not accepting traffic | Startup tasks, readiness state, and group contributors |
| `/readyz` already 503 while Pod Ready temporarily stays True | Threshold not yet met or status not yet synced | Actual probe, timestamps, failure threshold |
| `/readyz` already 200 while Pod Ready stays False | Waiting for success threshold, another container unready, or gate unmet | Every container and all conditions |
| `/actuator/health` reports DOWN while Pod Ready True | Root group includes a failing contributor outside readiness | Exact endpoint the probe calls and members of each group |
| App Actuator reports UP while kubelet probe fails | Wrong path/port, timeout, security, or network path difference | Events and probe config, not just JSON via port-forward |
| Container `app` ready yet Pod shows `1/2` | Another container is not ready | Status and logs of that exact other container |
| All containers ready yet Pod Ready False | A readiness gate is unmet or another transition condition applies | `readinessGates`, reason/message, and gate controller |
| Restart count rises while Pod UID stays the same | Container restarted inside the same Pod object | `lastState`, `--previous` logs, reason, and exit code |
| Pod has complete labels/metadata yet receives no traffic | Identifying metadata does not govern readiness or matching selectors | Probes, conditions, Service selector, and endpoints |
| Pod Ready True yet a business API still fails | Probes do not verify all business features or dependencies | Real requests, logs, metrics, and health check scope |

The fourth example does not mean dependency failures are ignored. It shows the system separates two policies: minimal conditions to serve versus broader diagnostic signals. Operators must verify whether that policy matches the service contract.

Similarly, `Ready=True` is not an end-to-end test and does not prove every client can call the application. DNS, Service ports, network policies, ingress, TLS, or client configuration can still cause failures at other layers.

## 8. Spring Cloud Kubernetes Signals Must Be Read in Scope

### 8.1. Pod Health Indicator Is Not a Copy of Pod Ready

Spring Cloud Kubernetes includes a health contributor providing environment identity info such as Pod name, address, namespace, service account, and node. Documentation describes this scope in [Spring Cloud Kubernetes 3.3: Pod Health Indicator](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/pod-health-indicator.html).

Seeing that contributor in Actuator does not mean it inspected all containers or mirrored the Pod's `Ready` condition into the application. Nor does it prove every required ConfigMap/Secret was loaded or every business dependency works.

When this contributor is unneeded, disable it with the documented property:

```properties
management.health.kubernetes.enabled=false
```

That changes contributor scope, not a command changing Pod Ready. If the contributor is explicitly listed in a health group, update group membership accordingly when disabling it.

### 8.2. DiscoveryClient and LoadBalancer Have Their Own View

A client may still be reading cached discovery data right after a target Pod changes readiness. Refresh cadence, ready-address filtering, LoadBalancer behavior, and routing via Kubernetes Services determine when callers stop picking that address.

Do not assume DiscoveryClient calls every instance's health endpoint directly before returning a list. Nor should you infer a `Running` Pod definitely belongs in the target list.

If calling Pod IPs directly from a cached list, verify whether the client respects endpoint readiness and how fast updates propagate. If calling through a Service, inspect Service selector, target port, and endpoints too. Both paths can behave differently during transitions.

### 8.3. Config or RBAC Errors Do Not Mean Liveness Is Broken

A ConfigMap read returning `403` indicates an authorization or request-scope issue. If the application still holds valid loaded configuration and policy permits continuing with it, the JVM can remain live and ready while refresh fails.

If the application lacks a mandatory Secret or active configuration is no longer permitted for use, it may need to refuse traffic or fail startup by design. Decisions depend on current serving capability, not solely on whether an API call just failed.

Restarting an application cannot fix a RoleBinding missing permissions. Keep permission errors in the diagnostic channel and fix the exact namespace, service account, resource, and verbs needed.

### 8.4. Watcher Ready Does Not Prove Target Applications Refreshed

Configuration Watcher is a separate workload. A Ready watcher Pod describes only the watcher's own status under its probes/gates. To confirm a target application applied configuration, inspect evidence from the target instance itself, such as a successful apply event or active configuration version.

Do not collapse watcher health, notification delivery, and configuration application outcomes into a single signal. If you only need Service DNS and mounted config files, do not enable a Kubernetes client just to read the application's own Pod status back.

## 9. Pod Ready and Traffic: Understand Both EndpointSlice and Termination

For selector-based Services with controller-managed endpoints, EndpointSlice stores addresses alongside conditions such as `ready`, `serving`, and `terminating`. Endpoint consumers use those signals to pick targets. `publishNotReadyAddresses` is a special setting to check before assuming unready addresses are omitted. See [Kubernetes: EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Do not interpret a Pod losing Ready as "every packet stops instantaneously". Multiple layers must converge, and existing connections, in-flight requests, or client-cached addresses may still exist. How proxies treat terminating endpoints also depends on conditions and implementation.

### 9.1. Terminating Does Not Mean the Process Is Dead

During a rollout or scale-down, a Pod may already have a deletion timestamp while the application finishes in-flight work. Endpoints can carry `terminating=true` and `ready=false`, while serving signals used during draining must be evaluated separately. Kubernetes illustrates this in [Explore Termination Behavior for Pods And Their Endpoints](https://kubernetes.io/docs/tutorials/services/pods-and-endpoint-termination-flow/).

Therefore, seeing `Terminating`, an active Java log stream, and an older request completing is not necessarily an error. Determine whether the request is new or existing, which routing path it used, and how much termination budget remains.

### 9.2. Availability and Graceful Shutdown Need Coordination

Spring Boot supports graceful shutdown of the web server. Configure it explicitly per project:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
```

This timeout applies per Spring shutdown phase, not the Pod's entire remaining lifetime. The Pod needs an adequate `terminationGracePeriodSeconds` for stopping, any hooks, and remaining work; a `preStop` hook also consumes the termination budget.

Do not just set two numbers equal and assume draining is guaranteed. Verify termination signals reach the JVM, measure real request durations, and account for route propagation delay. How new requests are rejected during graceful shutdown also depends on the web server and persistent connections. See [Spring Boot: Graceful Shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html).

Once the connector closes, a final readiness JSON response may no longer be readable. Connection refused during that window can be normal shutdown behavior, not proof the application failed to publish readiness earlier.

## 10. Investigation Workflow from Application Out to Infrastructure

Examples use namespace `shop`, Service `order-api`, and container `app`. Replace `POD_NAME` with the actual Pod. The commands below serve observation; changing readiness uses the application's designed, secured test or administrative mechanism.

### Step 1: Lock Down Identity and Timestamps

```powershell
kubectl -n shop get pod POD_NAME -o wide

$podSnapshot = kubectl -n shop get pod POD_NAME -o json | ConvertFrom-Json
$podSnapshot.metadata.uid
$podSnapshot.metadata.deletionTimestamp
$podSnapshot.status.phase
```

Note that if a Deployment replaced the Pod or recreated one with the same name, cross-check UIDs. Never correlate old-run logs with a new object's status merely because names look similar.

### Step 2: Inspect Conditions and Each Container

```powershell
$podSnapshot.status.conditions |
    Format-Table type,status,reason,lastTransitionTime

$podSnapshot.status.containerStatuses |
    Select-Object name,ready,restartCount,state,lastState |
    ConvertTo-Json -Depth 6

kubectl -n shop describe pod POD_NAME
```

In `describe`, verify probe paths/ports, events, reasons, and messages. When init containers or sidecars exist, inspect their corresponding status blocks; logs from container `app` alone cannot explain every Pod failure.

`lastTransitionTime` marks when a condition changed state, not the timestamp of every probe attempt. The snapshot read from the API is recorded state; it is not a live query into the JVM at the exact instant you ran the command.

### Step 3: Read Current Logs and Previous Container Logs if Needed

```powershell
kubectl -n shop logs POD_NAME -c app --tail=100
kubectl -n shop logs POD_NAME -c app --previous --tail=100
```

`--previous` only works when a prior container run exists and logs are retained. Compare startup timestamps, config-loading errors, shutdown signals, and probe events; never infer a restart from a single undated stack trace.

### Step 4: Query the Exact Endpoint of the Exact Pod

```powershell
kubectl -n shop port-forward pod/POD_NAME 18080:8080

# Run in another terminal.
curl.exe -i http://localhost:18080/livez
curl.exe -i http://localhost:18080/readyz
curl.exe -i http://localhost:18080/actuator/health
```

Cross-check both HTTP status and body. Port-forwarding picks the exact Pod, yet it does not reproduce the path from kubelet to Pod, from Service to backend, or through Ingress. If curl succeeds while kubelet times out, check network path, ports, and timing instead of ignoring events.

Access must obey application security. If a probe path returns 401/403 or redirects to login, fix the policy for the required endpoints; do not open all of Actuator to mask the root cause.

### Step 5: Cross-Check Service and Endpoints

```powershell
kubectl -n shop get service order-api -o yaml
kubectl -n shop get endpointslices -l kubernetes.io/service-name=order-api -o yaml
```

Inspect selectors, port/targetPort, `publishNotReadyAddresses`, endpoint conditions, and `targetRef` for the exact Pod. A Service failing to match a Pod due to wrong labels is a different problem from a Pod excluded due to readiness.

If the application calls via DiscoveryClient/LoadBalancer, also check the target data currently held by the client and its refresh timestamp. Do not assume an EndpointSlice snapshot in the API matches the client's cached list instantaneously.

### Step 6: Conclude Following the Evidence Chain

A clear summary might read:

> The application process is running and liveness returns 200. Readiness returns 503 because the application actively refused traffic. After reaching the readiness threshold, the container became unready and Pod Ready=False; phase stayed Running, and restart count did not rise. The Pod's endpoint transitioned accordingly after the update. Thus, this is an intentional traffic-admission change, not a crash.

This is a sample interpretation pattern, not an executed experiment log from this lesson. Real incident reports should include timestamps, Pod UIDs, and observation sources.

## 11. Practicing Signal Reading with Controlled Scenarios

Use a test environment configured per the examples and a controlled mechanism to invoke `AdmissionControl`. Never inject faults in production merely to verify concepts.

| Scenario | Inside the Application | What to Observe in Kubernetes | What Must Not Be Concluded |
| --- | --- | --- | --- |
| Running startup tasks | Not yet accepting traffic per lifecycle | Container may be running yet unready | That app is ready solely because Java started |
| Calling `refuseNewTraffic()` post-startup | Readiness refuses, liveness can stay healthy | Ready flips after probe; restart count does not rise solely from readiness | That the process terminated |
| Calling `acceptNewTraffic()` when criteria met | Readiness accepts | May wait for success threshold before Ready=True | That API status updates instantaneously with the Java call |
| Sidecar container unready | `app` endpoint may remain healthy | Pod unready due to the affected container/gate | That the fault definitely lies in Spring Boot |
| Probe hits wrong path | Internal availability may be healthy | Events show HTTP error or timeout | That the application declared itself unready |
| Overall database health fails outside readiness | Overall health may be DOWN, readiness stays UP | Pod can remain Ready | That every business feature still succeeds |
| ConfigMap refresh fails while old data remains usable | Refresh signal fails, availability depends on policy | Pod can remain Running and Ready | That Kubernetes applied the new config successfully |
| Container restarts inside same Pod | A fresh JVM run starts | UID may stay the same, restart count increases | That Deployment definitely created a new Pod |

The goal is assembling observations into one coherent timeline, rather than forcing every layer to share the same terminology or transition instantaneously.

## 12. Misconceptions to Eliminate

| Misconception | More Accurate Understanding |
| --- | --- |
| `UP` equals Pod Ready | `UP` belongs to the queried contributor or group; Pod Ready aggregates additional Kubernetes signals |
| `Running` equals receiving traffic | Running is a lifecycle phase; inspect readiness, conditions, and routing paths |
| Failing readiness restarts the application | Readiness controls traffic eligibility; restarts follow separate causes and policies |
| Publishing an availability event patches the Pod directly | Events update in-app state; probes and kubelet bridge that state in this setup |
| Pod Health Indicator checks the entire Pod | The contributor has a specific scope and does not replace the Pod's Ready condition |
| Ready=False blocks every request immediately | Convergence takes time, existing connections persist, and direct paths may bypass Services |
| All containers ready means all readiness gates passed | Gates are separate conditions and must be checked independently |
| A container restart always creates a new Pod | One Pod can host multiple sequential runs of a container |
| RBAC errors should be cured with restarts | Fix permissions and scope; base availability decisions on serving capability |

A sound health conclusion specifies whether it refers to the application, endpoint, container, Pod, or routing layer. When those layers are cleanly separated, values like `UP`, `Running`, `Ready=False`, or `Terminating` become pieces of evidence that fit together cleanly, making Spring Cloud Kubernetes operations far more accurate.
