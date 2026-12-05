# Liveness and Avoiding Restarts Caused by External Dependency Outages

## Lesson Objectives

In the **Pod Lifecycle** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you through designing liveness so Kubernetes restarts a container only when doing so has a sound basis for helping the application recover.

After this lesson, you will be able to:

- Distinguish internal process failures from failures of databases, brokers, DNS, or external HTTP APIs.
- Separate liveness, readiness, and startup probes in a Spring application.
- Avoid using aggregate health as a restart signal.
- Keep the application responsive when dependencies are slow or disconnected.
- Verify behavior using probes, Kubernetes events, and restart counts.

The configuration examples use Spring Boot **3.5.x** with Actuator; references to Spring Cloud Kubernetes use the **3.3.x** branch context. Select library versions according to your project's compatible BOM rather than mixing versions based solely on feature names.

## 1. Liveness Is a Recovery-by-Restart Decision

When designing liveness, ask yourself:

> If this container is restarted right now, is the failure likely to be resolved by recreating the process's internal state?

A shared database being down is not fixed by restarting every application connected to it. Likewise, restarting the JVM will not restore a disrupted partner service or a misconfigured DNS record.

Liveness should focus on the process's ability to keep running or recover internally. An internal state that cannot recover through built-in mechanisms can be a valid reason to restart. A single failed network call usually is not.

### Three Probe Types Lead to Three Different Actions

| Probe | Primary Question | Action When Failures Reach Threshold |
| --- | --- | --- |
| Startup | Has the container passed the startup phase represented by the probe? | Container is stopped, then handled per restart policy |
| Liveness | Is the container still capable of operating per the designed signal? | Container is stopped, then handled per restart policy |
| Readiness | Should this instance receive serving traffic right now? | Instance is marked unready; probes continue |

When a startup probe is present, liveness and readiness do not run until startup succeeds. A readiness failure by itself does not instruct the kubelet to restart the container. For a standard Deployment, the restart policy is `Always`. [Kubernetes: Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

A liveness failure normally restarts the **container inside the Pod**; it does not mean a new Pod with a new UID is created. During investigation, distinguish container restarts, Deployment rollouts, evictions, and Pods deleted and replaced by a controller.

## 2. Why Putting External Dependencies in Liveness Causes Cascading Failures

Suppose `report-api` has three replicas, sharing PostgreSQL and a data-provider API. You configure:

```yaml
# Poor design example if aggregate health includes dependency checks.
livenessProbe:
  httpGet:
    path: /actuator/health
    port: 8080
  periodSeconds: 10
  failureThreshold: 3
```

The aggregate endpoint may include a `db` indicator or a custom indicator making HTTP calls. When PostgreSQL goes down, aggregate health transitions to a failing state even though the JVM can still handle HTTP and wait for the database to recover.

The resulting cascade can look like:

1. All three replicas report liveness failure.
2. Kubelet stops the containers after hitting the threshold.
3. New instances reopen connection pools, reload caches, and run initialization logic.
4. The database is still down, or just recovering only to be hit by many simultaneous connections.
5. Applications keep restarting; recovery time for the entire system lengthens.

```mermaid
flowchart TD
    A[Shared database outage] --> B[Aggregate health reports failure]
    B --> C[Liveness mistakenly uses aggregate health]
    C --> D[Multiple containers get restarted]
    D --> E[Reopen connections and reload data]
    E --> F[Increase load while dependency is recovering]
    F --> A
    A --> G[Keep liveness tied to internal state]
    G --> H[Apply timeouts and isolate outbound calls]
    H --> I[Adjust readiness or degrade gracefully per policy]
    I --> J[Process stays alive to recover]
```

This is an analysis of the sample scenario: replica count, initialization load, and pool usage determine the real-world impact. A design does not have to hit an infinite loop to be flawed; even a few simultaneous restarts can take down features that could otherwise keep serving.

### When Is Restarting More Justified?

| Scenario | Preferred Handling | Should It Be Wired Directly to Liveness? |
| --- | --- | --- |
| Shared database loses connectivity | Timeouts, connection recovery, readiness per serving contract | No |
| Partner API returns transient errors | Circuit breaker, bounded retries, valid fallback | No |
| External cache down while source data still works | Bypass cache or degrade gracefully | No |
| Kubernetes API server temporarily unreachable | Keep working state if design permits; bounded retries | Not solely because the API server is unreachable |
| Essential worker permanently broken, internal recovery failed | Reliable internal signal and recovery plan | Possibly |
| HTTP server unresponsive due to wedged internal state | Investigate resources and restart conditions | Possibly |
| Wrong credentials from deployment config | Fix config or perform an intentional rollout | Repeated restarts usually do not fix the root cause |

Do not infer "restart is appropriate" from a single exception. Identify whether the fault belongs to this process, what the recovery conditions are, and whether evidence shows recreating the process resolves it.

## 3. Using Spring Boot's Dedicated Health Groups

Spring Boot provides availability states and dedicated health groups for probes. This example separates liveness and readiness groups instead of having the kubelet call aggregate health.

Add Actuator to an application that already uses a Spring Boot parent or BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Application configuration:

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

Paths used in the example:

| Purpose | Path |
| --- | --- |
| Aggregate health for monitoring | `/actuator/health` |
| Liveness group | `/actuator/health/liveness` |
| Readiness group | `/actuator/health/readiness` |
| Liveness on the application port | `/livez` |
| Readiness on the application port | `/readyz` |

`probes.enabled` enables probes even when running outside Kubernetes. `add-additional-paths` exposes `/livez` and `/readyz` on the application port. Spring Boot does not add other indicators to the two probe groups by default; the example lists the group members explicitly to show intent. [Spring Boot 3.5: Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

`livenessState` and `readinessState` in the group lists are health contributor IDs and must be spelled accurately. They are not Pod names, Service names, or leader role names.

### Aggregate Health Can Fail While Liveness Remains Healthy

Suppose the application has an active database indicator and only the connection to the database breaks:

```text
/actuator/health           -> DOWN
/actuator/health/liveness  -> UP
/livez                    -> UP
```

This can be a completely valid result. Aggregate health indicates a dependency issue; liveness indicates that restarting the process is not the remedy for that issue.

With a readiness group containing only `readinessState`, a database failure does not automatically flip readiness either. The application must decide separately whether it can still honor its published contract or must temporarily leave the request-serving pool.

You do not have to disable all health indicators to keep liveness independent. Keep database or broker health details for monitoring while pointing the kubelet to the right groups.

## 4. Availability State Is Not a Detector for Every Hang

Spring Boot treats a successfully refreshed context as a valid liveness milestone; readiness is additionally tied to completing startup runners. Applications can read or publish availability state changes. [Spring Boot 3.5: Application Availability](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html#features.spring-application.application-availability).

From this, understand two limitations:

- `LivenessState.CORRECT` does not mean Spring automatically detects every deadlock, dead worker, or logic error.
- A health group only evaluates its selected contributors; if a critical worker gets stuck while the HTTP server still responds, the probe can still succeed.

If the application needs a progress signal for an essential worker, define clearly what condition that signal represents. For example, whether the worker still updates progress state when work exists, whether it is intentionally in a valid idle wait state, and what internal self-recovery mechanisms have already been attempted.

A heartbeat that updates only after each successful database call sneaks the database back into liveness indirectly. When the database disconnects, the heartbeat stops and the application may be restarted even though the worker itself is handling the error as designed.

Similarly, do not publish `LivenessState.BROKEN` just because a partner HTTP call timed out. Fault classification must rest on process recoverability, not merely whether a task succeeded.

## 5. Configuring Three Probes for a Deployment

Assume the application already contains the Actuator configuration above, uses default paths, and listens on port 8080. The `training` namespace already exists. The image below is a placeholder; replace it with the actual application image before deploying.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-api
  namespace: training
spec:
  replicas: 3
  selector:
    matchLabels:
      app: report-api
  template:
    metadata:
      labels:
        app: report-api
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: registry.example.com/training/report-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
            successThreshold: 1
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
            failureThreshold: 3
            successThreshold: 2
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

These values are a starting point for practice, not universal defaults for every workload.

- The startup probe provides a startup budget of roughly `60 × 5 = 300` seconds. It uses liveness to check the internal startup milestone.
- Once startup succeeds, liveness runs periodically and requires three consecutive failures before triggering a restart.
- Readiness requires two consecutive successes to be considered ready again after an error period, helping dampen flapping.

Failure detection time is not an exact clock equal to threshold times period. It also depends on when the fault began, how long each check takes, and kubelet scheduling. Container shutdown time, restart time, and backoff also sit outside this simple product.

The startup probe can succeed before all runners finish; readiness continues blocking traffic while not yet ready. The startup probe also has a finite budget: if the application cannot open its HTTP server because it waits forever on a dependency, fix that initialization logic.

`timeoutSeconds`, `periodSeconds`, `failureThreshold`, and `successThreshold` each have specific semantics; liveness and startup only allow `successThreshold: 1`. HTTP probes evaluate response codes rather than parsing the application's JSON health semantics. [Kubernetes: Configure Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

## 6. Readiness Should Follow the Serving Contract

Separating the database from liveness does not mean every instance must always receive traffic when the database is broken. Readiness should reflect whether the instance can serve useful work.

### Case A: The Dependency Is Optional or Has a Valid Fallback

If the API can still serve finalized reports from local data while the report-refresh feature is failing, you can keep readiness up and return errors only for the affected operation.

The condition is that the fallback makes business sense, has clear staleness bounds, and responses do not mislead callers about data quality. A fast response with wrong data is not a successful recovery.

### Case B: The Dependency Is Mandatory for All Requests

If every useful request requires PostgreSQL and there is no fallback, you can include `db` in readiness:

```yaml
management:
  endpoint:
    health:
      group:
        readiness:
          include: "readinessState,db"
```

This changes only the readiness group, while the liveness group continues checking internal state only. The configuration is valid only when the `db` contributor actually exists; a matching datasource and health contributor are required.

Because the database is shared, an outage can turn every replica unready. Define upfront what the caller experience should be when zero ready endpoints remain; error codes and how errors are returned depend on the Service, ingress, gateway, and connection path. Do not assume every layer returns HTTP 503.

### Case C: Only One Instance Has a Broken Connection Path

If one Pod has trouble reaching the database while other Pods still serve properly, readiness can shift traffic toward healthy instances. However, whether restarting that Pod will fix it remains a separate question.

### Readiness Does Not Control All Sources of Work

Readiness mainly participates in traffic routing through components that honor readiness state. It does not automatically stop schedulers, queue consumers, or clients calling Pod IPs directly.

If DiscoveryClient and Spring Cloud LoadBalancer are used for client-side instance selection, verify the instance-selection policy of your actual configuration. Do not assume every client flow behaves identically to routing through a Kubernetes Service.


## 7. Keep Liveness Independent at the Execution Resource Level Too

Changing the probe path alone is not enough if all HTTP threads are held by outbound calls. For example, if a partner API stops responding, each request occupies a thread, and every HTTP serving thread blocks indefinitely.

At that point `/livez` does not call the partner API, yet it has no resources left to respond. The kubelet can still time out and restart the container. The external dependency has impacted liveness **through resource exhaustion**, rather than through a health indicator.

### Defensive Layers to Combine

| Mechanism | Purpose | Limitation to Understand |
| --- | --- | --- |
| Connect timeout | Caps overly slow connection setup | Does not replace read timeout or overall request deadline |
| Read/response timeout | Caps waiting for a response per client capability | Does not necessarily cover waiting to acquire a connection or queuing |
| Overall deadline | Caps the time budget for the whole operation | Must be propagated and enforced across involved steps |
| Bounded connection pool | Limits connections and connection wait times | Too small creates queues; too large can overload the dependency |
| Bulkhead | Isolates concurrency limits per dependency or workload type | An unbounded queue can still exhaust memory |
| Circuit breaker | Fails new calls fast once enough failure evidence exists | Does not automatically cancel calls already stuck in flight |
| Budgeted retry | Retries recoverable failures | Retrying across multiple layers easily multiplies call volume |
| Backoff and jitter | Reduces simultaneous retries across instances | Does not make a broken dependency healthy |

Apply these mechanisms on outbound business paths; never add such outbound calls into probes. Measure total request time, including acquiring a connection, queue wait time, retries, and response handling.

Kubelet's `timeoutSeconds: 2` is only the deadline for a single probe check. It does not configure timeouts for JDBC or HTTP clients inside the application, nor does it prove server-side tasks get canceled when a caller times out.

### Same Application Port or Separate Management Port?

If you only probe a separate management server that is still alive while the business port can no longer accept connections, probes may report healthy while the service cannot serve requests.

Serving `/livez` on the business port lets you observe the responsiveness of the primary HTTP infrastructure. In return, you must control load so a slow dependency cannot exhaust that infrastructure. If you intentionally use a separate management port, add another way to verify the business port's serving capability.

Probe endpoints should have a short execution path and never wait on a database, external DNS, the Kubernetes API, or a remote auth service. Their overhead must be low enough to keep responding under designed load conditions.

If there are 50 Pods and each probe runs a database query every 5 seconds, probes alone generate about 10 queries per second. That is a calculation for the sample scenario, before counting other monitors or retries. When the system is already degraded, this repetitive load deserves special care.

## 8. Relationship to Spring Cloud Kubernetes Components

Spring Cloud Kubernetes helps integrate an application with the Kubernetes environment, but each feature has a distinct role in the operational lifecycle.

### Pod Health Indicator Does Not Replace the Liveness Contract

In the 3.3.x branch, the Kubernetes HealthContributor exposes details such as Pod name, address, namespace, ServiceAccount, node, and whether the application is running inside or outside Kubernetes. The documentation also provides `management.health.kubernetes.enabled` to enable or disable this contributor. [Spring Cloud Kubernetes 3.3: Pod Health Indicator](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/pod-health-indicator.html).

Having Pod metadata in a health response does not prove business logic is making progress. Conversely, failing to fetch Kubernetes metadata does not prove the JVM needs a restart.

Check the actual membership of your health groups rather than assuming every contributor in aggregate health appears in liveness. This lesson's example explicitly selects `livenessState`, so the Kubernetes contributor is not automatically included in that liveness group.

Standard HTTP probes call an endpoint on the application; they do not require the application to call the Kubernetes API server on every check. RBAC permissions needed by DiscoveryClient or config reading are a separate concern.

### DiscoveryClient and Spring Cloud LoadBalancer

When the API server or instance-list updates are disrupted, the application can continue using previously known data if its design and configuration allow it. Empty lists, stale lists, and refresh failures must all be handled explicitly on the service-calling path.

Never use "the latest discovery refresh failed" as the sole reason to fail liveness. If no valid target exists, affected requests should fail cleanly or use an appropriate fallback.

### ConfigMap, Secret, and Configuration Watcher

Distinguish two points in time:

- **Startup:** the application may be unable to start if mandatory configuration is missing or a required Secret cannot be read.
- **Runtime:** a failed watch or update does not necessarily render the already-loaded configuration unusable.

If current credentials are revoked and mandatory operations can no longer run, handle readiness or business errors according to the contract. If the application has never initialized successfully due to missing configuration, fix the configuration supply and startup policy; never fake healthy liveness to mask the error.

A deployment or configuration-update mechanism may also intentionally trigger an application restart. Distinguish that action from a liveness restart using events, configuration change timestamps, and container status.

Only include the Spring Cloud Kubernetes features your deployment actually needs. An application that only needs Spring Boot probes does not need discovery, reload, or watcher enabled just to have liveness.

## 9. Probe Paths Must Be Reachable and Return the Right Signal

### Avoid Authentication Breaking Probe Semantics

If the application uses Spring Security, probe endpoints need an access policy suitable for the kubelet. Do not make the probe path depend on an external authentication server.

Test `/livez` and `/readyz` specifically, not only `/actuator/health/**`. If you permit unauthenticated probes, keep their responses minimal and continue enforcing security policies on other management endpoints.

Common misconfiguration symptoms:

- `404`: mismatched path or base path, probes not enabled, or wrong port.
- `401/403`: authentication or authorization policy does not allow probes.
- Redirect to a login page: the check path no longer directly reflects application state.
- Connection refused: application not listening yet, bound to the wrong address, wrong port, or process stopped.
- Timeout: distinguish slow application processing, resource exhaustion, and network issues.

HTTP probes treat status codes from 200 up to (below) 400 as success per Kubernetes rules. Therefore, inspect both the actual response and redirect behavior so a login page returning success is never mistaken for healthy status. [Kubernetes: HTTP liveness probe](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/#define-a-liveness-http-request).

### Right Network Path

In typical setups, the kubelet probes the Pod IP and declared port rather than going through the application's public ingress. A successful call through the ingress does not prove the kubelet can reach the same endpoint.

If there is a service mesh, proxy, or network policy, check how it affects probes in the real environment. Never point liveness to a call through the application's own Service: that request could be routed to a different replica and hide the fact that the probed replica is broken.

Do not switch to a TCP probe merely to hide an HTTP probe error without understanding the root cause. An open port only shows a TCP connection can be established; it does not prove the HTTP handler under test is working.

## 10. Hands-On: Dependency Outage Without Container Restarts

This exercise is for a test environment. The commands and expected outcomes below describe how to verify behavior, not a claim that they were already run on your cluster.

### 10.1. Prepare and Capture Initial State

Prepare:

- Three `report-api` replicas with the health group and probe configuration shown above.
- A test dependency you can deliberately disconnect or slow down.
- If using PostgreSQL, a datasource and `db` indicator; the client must have bounded timeouts.
- A business API to test both unaffected features and the affected feature.
- Do not roll out, scale, or replace Pods while measuring the outage, so the cause of any change stays clear.

Observe state:

```bash
kubectl -n training get pods -l app=report-api -o wide
kubectl -n training get endpointslices -l kubernetes.io/service-name=report-api
```

Record Pod names, UIDs, the `app` container's restart count, and the start timestamp. When multiple containers exist, inspect the right application container instead of looking only at an aggregate number.

Start port-forwarding in a separate terminal:

```bash
kubectl -n training port-forward deployment/report-api 18080:8080
```

Then check the endpoints. On Windows PowerShell use `curl.exe`; in environments with standard curl you can use `curl`:

```powershell
curl.exe -i --max-time 3 http://localhost:18080/livez
curl.exe -i --max-time 3 http://localhost:18080/readyz
curl.exe -i --max-time 3 http://localhost:18080/actuator/health
```

Port-forwarding to a Deployment picks one Pod and does not check all three replicas. To compare individual replicas, port-forward to each specific Pod. Nor does calling this way replace verifying the network path from the kubelet.

### 10.2. Disconnect an Optional Dependency

In the test environment, disconnect an optional dependency or one with a defined fallback. Observe longer than the liveness failure detection window.

Expected outcomes:

- `/livez` continues responding successfully within the timeout.
- `/readyz` remains successful if the instance continues meeting its serving contract.
- Dependent APIs use the fallback or return controlled errors; unrelated APIs keep working.
- The application container's restart count does not increase due to this dependency failure.

If the corresponding indicator is in aggregate health, `/actuator/health` may report failure. That does not mean the experiment failed as long as the right probes stay healthy and business behavior matches policy.

### 10.3. Disconnect a Mandatory Dependency

In the application variant where PostgreSQL is required for every request, use a readiness group containing `readinessState,db`. Prepare this variant before measuring so you do not confuse rollout restarts with outage restarts.

During the database outage, expect:

```text
liveness:     remains successful
readiness:    fails after the configured threshold
restartCount: does not increase due to the database outage
traffic:      handled per policy when Pods are unready
```

When the database recovers, verify that the connection pool resumes working, readiness recovers, and business requests succeed without manual restart intervention.

### 10.4. Make the Dependency Respond Very Slowly

A "no response" fault often exposes missing timeouts better than an immediate HTTP 500. Generate controlled load alongside dependency latency and watch:

- In-flight calls, pool utilization, and queue depth.
- `/livez` latency on the application's own port.
- CPU, memory, GC pauses, and active threads.
- Retries, circuit breaker rejections, and request errors.

If liveness times out, inspect resource limits and total wait budgets. Raising `failureThreshold` may delay a restart, but it will not fix unbounded queues or threads held too long.

### 10.5. Test Internal Faults and Slow Startup

You must also test the opposite direction: does liveness detect an internal condition you intentionally designed to trigger a restart?

In a test build with a controlled fault-injection hook, render the HTTP server or the component represented by liveness unrecoverable. Verify that the probe fails past the threshold, events record the right reason, and the container is restarted per policy. Do not use a database outage as a substitute for an internal fault.

For slow startup, inject delay at the appropriate stage within the startup probe budget. Expect no premature liveness kills, no traffic received while unready, and eventual serving readiness. Also test exceeding the startup budget to observe behavior when the application fails to start.

### Acceptance Matrix

| Scenario | Liveness | Readiness | Restart Due to Probe |
| --- | --- | --- | --- |
| Normal operation | Succeeds | Succeeds | No |
| Optional dependency fails, still serves per contract | Succeeds | Can stay successful | No |
| Mandatory dependency fails and is included in readiness | Succeeds | Fails | Not from readiness |
| HTTP server wedged long-term, probe unresponsive | Fails | Likely fails | Yes, once threshold met |
| Startup probe not passed yet | Not run yet | Not run yet | Only if startup exceeds threshold |
| Misconfigured probe path or blocked by auth | Can fail while app still runs | Can fail | Possible; fix configuration |

An experiment passes only when it both avoids unnecessary restarts and preserves bounded responsiveness and post-outage recovery. Zero restart count while every request hangs indefinitely is still a design failure.

## 11. Investigating Restarts Using Evidence

When a container restarts during a database outage, do not immediately conclude the database is in liveness. Multiple causal chains can produce that symptom.

The PowerShell example below uses a sample Pod name; replace it with the actual Pod under investigation:

```powershell
$podName = 'report-api-abc123-xyz89'

kubectl -n training describe pod $podName
kubectl -n training get pod $podName -o yaml
kubectl -n training logs $podName -c app --previous
kubectl -n training get events --field-selector "involvedObject.name=$podName" --sort-by=.lastTimestamp
```

`--previous` helps only when logs from the previous container run are still retained. Kubernetes events also have finite retention; collect them around the time of the failure.

| Evidence | Investigation Direction |
| --- | --- |
| Liveness probe failed event followed by container stop | Verify path/port, HTTP status, response time, health group members |
| Readiness probe failed while restart count stays flat | May be expected behavior under serving policy |
| Terminated state shows reason `OOMKilled` | Memory pressure, heap/native memory, container limits |
| Application exits on its own with a stack trace | Startup or runtime exception, not necessarily a probe |
| New Pod has a different UID | Rollout, eviction, Pod deletion, or controller replacement |
| Probe timeouts under load and slow dependency | Thread/pool exhaustion, CPU throttling, GC, or network fault |
| `CrashLoopBackOff` | Backoff state after repeated stops; find the reason for earlier stops |

Do not use exit code 137 alone to assert OOM; cross-check the termination reason, events, and resource metrics. Also do not compare the restart count of an old Pod with a new Pod and conclude the fault is gone, because a new Pod starts a fresh lifecycle.

Useful operational signals include request error rate, per-dependency latency, readiness state, probe latency, per-container restarts, and the number of actually serving replicas. Align them along a timeline to separate cause from effect.

## 12. Design Rules to Apply to Your Project

A sound liveness configuration has four properties:

1. **Recovery-targeted:** failure represents a condition that restarting the process can reasonably resolve.
2. **Independent of external outages:** never check databases, brokers, discovery, or partner APIs directly just to decide whether to restart.
3. **Bounded responsiveness:** probe paths stay short; business paths enforce timeouts, concurrency limits, and queues so probes are not starved.
4. **Verified in both directions:** dependency outages do not trigger mass restarts, while internal faults designed for restart are still detected.

Readiness decides whether to accept serving work right now; startup protects the initialization phase; liveness decides when the process needs to be recreated. Keeping those boundaries clear ensures a Spring application on Kubernetes remains observable and self-healing even while its dependencies are disrupted.
