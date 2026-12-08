# Optimizing Java Application Startup Time and Readiness

> **Chapter:** Java Deployment and Optimization  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Deploying Java/Spring Boot applications on Alibaba Cloud, particularly ECS, Container Service for Kubernetes (ACK), and load balancing services.

## 1. Problem: Running Process Does Not Mean Ready to Serve

A Java application can start successfully at the process level yet still not be ready to serve requests reliably. For example, after a Spring Boot Pod is created on ACK, the JVM is running and the HTTP port may be open, but the application is still building its ApplicationContext, connecting to required resources, loading background data, or JIT-compiling hot code paths. If it receives traffic too early, users may encounter HTTP 5xx errors, timeouts, or high latency on initial requests.

This is directly relevant to the **CLOUD_PROVIDERS_ALIBABA** module: building and operating applications on Alibaba Cloud requires coordinating Java code, container configuration, networking, permissions, observability, and traffic routing. Optimizing startup time enables faster scaling and new version rollouts; proper readiness ensures the system only routes requests to instances genuinely ready to serve.

After this lesson, learners can:

1. Distinguish between JVM startup time, Spring Boot readiness time, and the time until the application actually receives traffic.
2. Measure each stage to locate bottlenecks, then select appropriate optimization techniques.
3. Configure **startup**, **readiness**, and **liveness probes** according to their respective roles.
4. Combine Spring Boot Actuator, ACK Deployments, resource settings, and the rolling update process.
5. Verify with measurements, failure scenarios, and acceptance criteria before production deployment.

## 2. Distinguishing Startup, Readiness, and Liveness

| Concept | Question to Answer | Measurement Signal | Consequence if Misunderstood |
|---|---|---|---|
| **Process startup** | Has the JVM been created and is the process still running? | Process start timestamp, PID, JVM logs | Treating process existence as application usability |
| **Application startup** | Has Spring finished building the context and running initialization steps? | Spring Boot logs, startup events, startup steps | Missing bottlenecks in bean configuration, class loading, or migrations |
| **Readiness** | Can this instance **currently** accept additional requests? | HTTP 2xx from the readiness endpoint, Pod Ready condition | Routing traffic to Pods that are not initialized or are overloaded |
| **Liveness** | Is the process stuck and in need of a restart? | HTTP 2xx from the liveness endpoint | Mass Pod restarts caused by network glitches or transient dependency errors |
| **Startup probe** | Has the instance passed its expected startup phase? | Probe result within the allowed window | Liveness falsely concluding a slow-starting app is dead |
| **Traffic readiness** | Has the actual network path added the instance to active backends? | EndpointSlice, Ingress/ALB, and requests through the hostname | Pod is Ready, yet the load balancer is not yet distributing traffic properly |

On ACK, kubelet relies on the readiness probe to determine a container's Ready state; a Pod that is not Ready will not become an active backend for a Kubernetes Service under normal routing. When configured, a startup probe temporarily prevents liveness and readiness probes from running until it succeeds. Consecutive liveness failures cause kubelet to restart the container; readiness failures temporarily remove the Pod from receiving traffic without automatically triggering a restart solely for that reason.

Spring Boot Actuator provides two health groups based on application availability state: **liveness** and **readiness**. During startup, an application can be alive (liveness healthy) while still refusing traffic (readiness unhealthy). This is normal behavior, not an error.

~~~mermaid
flowchart LR
    A["ACK creates Pod"] --> B["JVM loads classes and initializes"]
    B --> C["Spring creates beans, configures, opens HTTP"]
    C --> D["Runs essential initialization tasks"]
    D --> E{"Readiness reached?"}
    E -- "Not yet" --> F["Pod receives no traffic; monitor and handle"]
    F --> E
    E -- "Yes" --> G["Pod Ready in Service"]
    G --> H["Ingress / ALB routes requests"]
~~~

**Distinguishing timeline milestones:** the time from deployment to serving requests also includes Pod scheduling, image pulling, volume/secret preparation, probe interval delays, and endpoint propagation at the network layer. Optimizing JVM time alone does not guarantee improvement across the entire rollout experience.

This can be approximated as:

~~~text
T_deploy_to_traffic =
  T_schedule_and_image_pull
+ T_JVM_and_Spring_startup
+ T_essential_warmup
+ T_probe_and_endpoint_propagation
~~~

Segments may overlap or vary; use this formula to break down measurements rather than treating it as an exact identity across every architecture.

## 3. Establishing Measurements Before Optimizing

Do not change JVM flags or enable lazy initialization merely because you heard they speed up startup. First measure a reproducible baseline configuration.

### 3.1. Metrics to Record

| Metric | How to Obtain | What to Observe |
|---|---|---|
| Time from Java command to Spring started | Timestamped logs and application events | Class loading, bean creation, auto-configuration, connection initialization |
| Time to Spring ready | Micrometer metric `application.ready.time`, if a meter registry is configured | `ApplicationRunner`/`CommandLineRunner` tasks and Spring-level readiness |
| Time to HTTP 200 on `/readyz` | Poll endpoint from inside container or via kubelet | Actual readiness; includes custom initialization conditions |
| Time to Pod Ready | Pod conditions in ACK/Kubernetes | Probe intervals and status of other containers in the Pod |
| Time to successful request via Ingress/ALB | Send requests through the real user path | Ingress configuration, load balancing, backend updates |
| P50/P95/P99 latency of initial requests | Short load test after receiving traffic | Impact of cold caches and JIT |
| CPU throttling, RSS/heap, GC pauses | CloudMonitor/ARMS, Pod/JVM metrics, or equivalent tools | CPU starvation, memory limits, GC-prolonged startup |

Logs should record timestamps, image tags, CPU/RAM settings, and environment details. A valid measurement must control for Java version, replica count, DB data, cache state, network connectivity, and background load. Run multiple trials on newly created instances and report percentiles rather than just the single fastest run.

Note: **`application.ready.time`** reflects the milestone when Spring Boot becomes ready in the framework lifecycle. If a cache-loading task runs asynchronously after that point, this metric does not automatically include that task's duration; measure readiness separately.

### 3.2. Observing Spring Boot Startup Steps

Spring Boot supports recording initialization steps via `ApplicationStartup`. In Spring Boot 3.x applications, you can temporarily enable `BufferingApplicationStartup` for analysis in test environments:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;

@SpringBootApplication
public class JavaApiApplication {

    public static void main(String[] args) {
        SpringApplication app = new SpringApplication(JavaApiApplication.class);
        app.setApplicationStartup(new BufferingApplicationStartup(2048));
        app.run(args);
    }
}
~~~

When the application includes Spring Boot Actuator, you can expose the `startup` endpoint in a protected environment:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,startup
~~~

The `startup` endpoint reveals the steps recorded by Spring; this data does not replace CPU profilers or application tracing. **Do not expose detailed observability endpoints to the public Internet**: only expose them on management networks with access controls when analyzing, and disable them afterward if appropriate.

If startup steps do not reveal the cause, use Java Flight Recorder (JFR), flame graphs, query duration logs, and tracing to distinguish CPU work, I/O, thread contention, or waiting on external services.

### 3.3. Sample Before-and-After Comparison Table

The following data is **illustrative only** and does not represent default ACK or Spring Boot performance:

| Stage | Before Optimization | After Optimization | Reason for Change |
|---|---:|---:|---|
| Spring ready (P95) | 32 s | 19 s | Removed unused bean initialization, reduced sequential queries |
| Readiness HTTP 200 (P95) | 39 s | 23 s | Kept only strictly mandatory warm-up |
| Pod Ready (P95) | 44 s | 27 s | Tuned probes, ensured sufficient startup CPU |
| First request P95 | 1.8 s | 0.45 s | Preserved warm-up for critical paths |

Looking only at Spring ready would miss the seconds between application readiness, probes, and actual backend traffic. Optimization succeeds only when both **time-to-traffic** and **first-request error rate/latency** meet targets.

## 4. Common Sources of Slow Startup in Java Applications

### 4.1. Class Loading, Component Scanning, and Unused Dependencies

A heavy Spring Boot application can initialize hundreds to thousands of beans, scan broad package trees, and trigger auto-configuration from unnecessary libraries.

Recommended order of actions:

1. Use startup steps/profilers to confirm which segment consumes time.
2. Remove unused dependencies or starters, and narrow component scan scope appropriately.
3. Avoid heavy queries or HTTP calls in constructors or `@PostConstruct`; move them to purposeful, observable initialization tasks.
4. If calling external services at startup is required, set explicit timeouts, limit retries, and determine which conditions must truly finish before Ready.
5. Consider AOT, CDS/AppCDS, or native image after measuring and evaluating compatibility with current libraries.

You can test this configuration:

~~~properties
spring.main.lazy-initialization=true
~~~

Lazy initialization defers creating certain beans, which can make startup appear shorter but delays configuration errors and slows down initial requests. Only use it when measurements of both startup and request latency show net benefit; specifically check beans initialized for the first time on critical API paths.

### 4.2. Database Connections, Migrations, and Network Calls

On Alibaba Cloud, applications may connect to RDS, Redis/Tair, OSS, or internal services. Any synchronous call on the startup path can delay readiness, especially when DNS, TLS, connection pooling, or VPC networking is slow.

Categorize startup tasks:

- **Mandatory before traffic:** critical configuration, reference data indispensable for processing transactions correctly, schema compatible with the application version.
- **Can happen after traffic:** loading full caches with fallbacks, syncing reports, warming infrequently used API routes, loading data for background jobs.
- **Should not run in every replica:** large-scale schema migrations, one-off admin tasks, backfills, or global data synchronization.

For migrations, prefer a dedicated, controlled deployment step and backward-compatible schema changes. If multiple Pods run heavy migrations concurrently during scale-out, they easily contend on locks and prolong rollouts.

### 4.3. CPU, Memory, and JVM Settings

In containers, modern JVMs detect cgroup limits, but that does not mean allocated resources are sufficient. For instance, too low a CPU limit throttles class loading, decompression, code optimization, and Spring initialization. A heap that is too large relative to the container limit can cause `OOMKilled`; a heap that is too small triggers frequent GC right at startup.

Prioritized actions:

- Specify **CPU/memory requests and limits** on ACK; measure CPU throttling and peak RSS before adjusting up or down.
- Use a supported JDK and pin the version when comparing; size the heap while leaving room for metaspace, thread stacks, direct buffers, and native allocations.
- You may test `-XX:TieredStopAtLevel=1` to shorten compilation steps during startup, though it can reduce long-term peak performance. Keep it only if post-warm-up measurements confirm a global benefit.
- Do not combine multiple tuning flags without controlled experiments; it becomes hard to attribute regressions in latency or memory.

Optimizing the container image also matters: using a minimal JRE, structuring layer caches properly, excluding unnecessary files, and hosting images in an appropriate registry/region can reduce **image pull time**. This is part of deploy-to-ready even though it does not speed up JVM startup itself.

## 5. Designing Readiness Properly with Spring Boot Actuator

### 5.1. Adding Actuator and Enabling Probes

Applications using Spring Boot 3.x and Spring Web need Actuator:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
~~~

Sample configuration in `application.yml`:

~~~yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s

management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
~~~

With this configuration, health groups are exposed at:

| Endpoint | Purpose |
|---|---|
| `/actuator/health/liveness` | Liveness status |
| `/actuator/health/readiness` | Readiness status |
| `/livez` | Liveness on the **main HTTP port** |
| `/readyz` | Readiness on the **main HTTP port** |

The additional `/livez` and `/readyz` paths are useful when Actuator uses a separate management port: probing on the application port checks the exact HTTP serving path the Pod uses for traffic. Ensure the container actually listens on the declared port; when running behind a context path or security filters, verify actual HTTP statuses rather than guessing paths.

Local verification:

~~~bash
curl -i http://localhost:8080/livez
curl -i http://localhost:8080/readyz
~~~

Typically, healthy readiness returns HTTP 200 with status `UP`; when not ready, the group can return 503 with status `OUT_OF_SERVICE`. If you receive HTTP 401, 403, or 404, check security policies, endpoint settings, and ports before concluding the application is broken.

### 5.2. Attaching Real Warm-Up Conditions to Readiness

Spring Boot's default readiness reflects `ApplicationAvailability`. For applications that must load essential data, you can add a `HealthIndicator` to the readiness group.

Illustrative example, assuming the project has an `EssentialDataLoader` bean containing the mandatory data-loading logic:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("startupWarmup")
public class StartupWarmupHealthIndicator implements HealthIndicator {
    private final AtomicBoolean loaded = new AtomicBoolean(false);

    @Override
    public Health health() {
        if (loaded.get()) {
            return Health.up().build();
        }
        return Health.outOfService()
                .withDetail("phase", "loading-essential-data")
                .build();
    }

    public void markLoaded() {
        loaded.set(true);
    }
}
~~~

The data-loading task runs in an `ApplicationRunner` before Spring Boot emits its final ready signal:

~~~java
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
public class EssentialWarmupRunner implements ApplicationRunner {
    private final EssentialDataLoader dataLoader;
    private final StartupWarmupHealthIndicator warmup;

    public EssentialWarmupRunner(
            EssentialDataLoader dataLoader,
            StartupWarmupHealthIndicator warmup) {
        this.dataLoader = dataLoader;
        this.warmup = warmup;
    }

    @Override
    public void run(ApplicationArguments args) {
        dataLoader.loadRequiredReferenceData();
        warmup.markLoaded();
    }
}
~~~

`EssentialDataLoader` is a **business component that must be implemented in the project**, not a built-in Spring Boot API. This example intentionally handles only data required before traffic. If loading fails and an exception escapes the runner, Spring Boot fails to start; decide explicitly whether this is the desired behavior. Set timeouts and choose fail-fast or bounded retries according to the criticality of the data.

Wire the indicator into the health group:

~~~yaml
management:
  endpoint:
    health:
      group:
        readiness:
          include: readinessState,startupWarmup
~~~

With this configuration added to the sample above, the application returns healthy readiness only when Spring Boot's readiness state is healthy **and** essential data is loaded. For background tasks running **after** application startup, keep the indicator unready until the task truly finishes; never mark `loaded` before the data is actually available.

Do not mechanically add external dependency checks to liveness. For example, transient RDS slowness does not mean the JVM needs a restart: if liveness depends on the DB, all Pods may restart simultaneously and worsen the outage. Even in readiness, avoid blindly pinging every shared service; during a widespread dependency outage, marking every Pod `NotReady` can wipe out all backends. Weigh circuit breakers, fallbacks, and each dependency's actual impact on serving capability.

## 6. Configuring Probes and Rolling Updates on Alibaba ACK

The following example deploys a Spring Boot API on ACK. Replace the image with the project's actual image path in Alibaba Cloud Container Registry (ACR); resource numbers and probe thresholds are starting points for measurement.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-api
spec:
  replicas: 3
  minReadySeconds: 5
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: java-api
  template:
    metadata:
      labels:
        app: java-api
    spec:
      terminationGracePeriodSeconds: 35
      containers:
        - name: java-api
          image: registry.example.com/cloud-providers-alibaba/java-api:1.0.0
          ports:
            - containerPort: 8080
              name: http
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "2"
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

**Explanation of choices:**

- **`startupProbe` `/readyz`:** waits for startup and essential warm-up to finish. With `periodSeconds = 5` and `failureThreshold = 30`, the probe-cycle budget is approximately 150 seconds, not an exact SLA; factor in timeouts, initial probe timing, and response times. If the application waits on a slow service longer than this budget, kubelet can restart the container. If you only need to protect liveness during startup, you can target `/livez` per Spring Boot documentation recommendations and let readiness block traffic independently.
- **`readinessProbe` `/readyz`:** the Pod joins ready backends only after meeting conditions. When it drops, it is removed from ready endpoints according to check/update cycles.
- **`livenessProbe` `/livez`:** detects persistently wedged containers; thresholds should be generous enough to avoid restarts on brief hiccups.
- **`maxUnavailable: 0` and `maxSurge: 1`:** provided the cluster has sufficient capacity and old Pods are healthy, rollout creates a new Pod before terminating an old replica. This is not a guarantee of zero downtime if nodes, storage, networking, or shared dependencies fail.
- **`minReadySeconds: 5`:** requires a new Pod to stay Ready for a minimum duration before being counted as available during rollout.
- **`terminationGracePeriodSeconds` paired with `server.shutdown: graceful`:** gives in-flight requests time to complete after termination starts. Check Service/Ingress/ALB propagation delay and actual termination timings.

Sample verification commands:

~~~bash
kubectl apply -f deployment.yaml
kubectl rollout status deployment/java-api --timeout=5m
kubectl get pods -l app=java-api -w
kubectl describe deployment java-api
~~~

When probes fail, inspect Pod events and container logs:

~~~bash
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c java-api --tail=200
~~~

In the commands above, `<pod-name>` is a placeholder for the actual Pod name.

**Note on the traffic path:** Pod Ready is only one layer. If using ACK Ingress or Alibaba Cloud ALB/CLB with separate health checks, verify the path, port, success codes, timeouts, and backend updates at the load balancer layer as well. When deploying directly on ECS, readiness must be implemented via ALB/CLB health checks and backend registration/deregistration workflows; Kubernetes Deployment files do not apply to standalone ECS.

## 7. Choosing Probe Thresholds and Handling Startup Failures

No single set of `failureThreshold`/`periodSeconds` fits every application. Measure the **P99 cold-start time to readiness** in a production-equivalent environment, then add a reasonable margin for load changes, network jitter, and container runtime overhead.

For example, if P99 cold readiness is 65 seconds, a `startupProbe` budget of roughly 150 seconds provides headroom; however, a genuine infinite hang will take longer to detect. Balance wait time, restart counts, and rollout duration.

| Symptom | Hypothesis to Check | Action |
|---|---|---|
| Pod restarted before Spring Boot finishes | Liveness ran too early, `startupProbe` missing or budget too short | Add/adjust `startupProbe`, check P99 startup time and crash logs |
| Pod Running but not Ready | `/readyz` returning 503, warm-up incomplete, or wrong health group | Inspect local HTTP body, runner logs, readiness configuration |
| Local `/readyz` returns 200 but Pod not Ready | Wrong port/path, NetworkPolicy, multi-container, or probe timeout | Run `kubectl describe pod`, test probe on exact container port |
| Pod Ready but ALB requests still return 5xx | ALB/Ingress health check or backend propagation differs from Pod state | Check target health, routing, actual path, and access logs |
| Restarts spike when RDS has issues | Liveness checks DB or deadlocks with retries | Check only process health in liveness, add proper fallbacks/timeouts |
| First request slow despite fast readiness | Lazy beans, cold cache, JIT, or uninitialized pools | Measure first-request P95/P99 and warm up critical paths |
| Unusually slow cold start on scale-out | CPU throttling, cross-region image pull, waiting on migrations | Analyze scheduling, image pulls, CPU cgroup, and task ordering |
| Rollout stuck on some replicas | Insufficient capacity for `maxSurge` or probe cannot pass | Check `FailedScheduling` events, quotas, requests/limits, dependency status |

Distinguish **startup failures** from **runtime readiness failures**. If a running Pod experiences a transient dependency outage, it typically needs to pause receiving requests or enter degraded mode rather than enter a restart loop. If an error permanently breaks the process, liveness or process exit is the right signal.

## 8. Advanced Techniques and Trade-offs

### 8.1. Warming Up Critical Paths

Some paths are slow on the first call due to class loading, connection creation, deserialization, cache preparation, or JIT. High-impact paths can be warmed up beforehand, provided you:

- Execute only **side-effect-free operations**—avoid creating orders, sending emails, or writing real data.
- Bound warm-up volume to avoid causing a query storm when dozens of Pods scale out together.
- Set timeouts and observe CPU, memory, and connection usage.
- If warm-up is required for correctness, tie it to readiness; if it only improves performance, consider background warm-up while ensuring the first request can still be served.

### 8.2. Spring AOT, CDS, and Native Image

Spring AOT or GraalVM Native Image can dramatically alter the startup profile, but require validating libraries, reflection, dynamic proxies, build times, debuggability, and long-term throughput. CDS/AppCDS reuses pre-processed class data, though effectiveness depends on JDK version, classpath, and actual packaging. Adopt these only after data-backed benchmarks and full business test suites.

### 8.3. Connection Reuse and Avoiding Unnecessary Startup Blocking

Connection pools can initialize faster with proper sizing, yet opening too many connections concurrently during scale-out increases pressure on RDS. What needs optimization is handling the first request within expected resource budgets, not eagerly opening the largest possible pool.

Across ECS, ACK, or Alibaba Cloud serverless platforms, measurement and readiness orchestration points differ. ACK has kubelet probes; ECS usually coordinates load balancer or orchestrator health checks; serverless environments can exhibit platform-level cold starts. Apply configurations tailored to the active platform.

## 9. End-to-End Hands-On Workflow on ACK

Assume a Spring Boot Java REST API connecting to RDS, caching product configuration, and running three replicas behind an ALB Ingress.

**Step 1 – Capture baseline:** deploy a pinned image and record timestamps for JVM start, Spring ready, `/readyz` 200, Pod Ready, successful request through ALB, and first-request P95/P99. Repeat across rollout and scale-out scenarios.

**Step 2 – Analyze slowness:** enable startup steps in a test environment; use JFR, query logs, and CPU observation. If loading the entire product table takes the most time, verify whether only essential catalog data is needed before traffic.

**Step 3 – Separate initialization:** load essential data in `ApplicationRunner` and report status via `StartupWarmupHealthIndicator`. Move non-correctness-critical preloading to a bounded background task. Do not run independent migrations in every Pod.

**Step 4 – Configure probes:** expose `/livez` and `/readyz` on the main port; tie readiness to mandatory tasks; tune `startupProbe` based on P99. Deliberately slow down warm-up to verify Pods do not receive traffic early.

**Step 5 – Deploy safely:** set measured requests/limits; configure rolling update, graceful shutdown, and monitor events. Separately verify ALB/Ingress health checks.

**Step 6 – Controlled failure testing:** simulate slow RDS, delete a Pod, deploy a new version, and start multiple replicas simultaneously. Verify that healthy backends remain available, in-flight requests are handled as designed, and no restart storm occurs.

**Step 7 – Compare and decide:** report P50/P95/P99 deploy-to-ready, first-request latency, HTTP 5xx rate, CPU, memory, and restart count. Keep optimizations only if they yield real benefits without degrading reliability or throughput.

## 10. Completion Criteria and Self-Check Questions

A deployment-ready configuration must demonstrate:

- A clear definition of the **Ready condition** aligned with business needs; an open port alone is insufficient for Ready.
- Liveness and readiness endpoints returning appropriate status codes, running on the right port/path, and protected against leaking sensitive details.
- A startup probe that avoids false restarts during valid startup; readiness that blocks traffic until critical initialization completes.
- Liveness that does not unconditionally depend on RDS/Redis/OSS or external services.
- ACK rolling updates capable of keeping healthy backends available, with graceful shutdown handling in-flight requests.
- Repeated measurements, before/after data, and realistic failure tests across the full ALB/Ingress path.
- Performance targets recorded as system SLOs or operational thresholds rather than copied probe parameters from another app.

Answer these questions for yourself:

1. Why can a Pod in the `Running` state still return `/readyz = 503`, and why might that be correct behavior?
2. During a brief RDS outage, what happens if both liveness and readiness ping RDS?
3. Enabling lazy initialization speeds up Spring ready time, but first-request latency increases fourfold: which metrics should you inspect before deciding?
4. When a Pod is Ready yet ALB still returns 502/503, which layers must be checked in order?
5. When scaling out from three to thirty replicas, which warm-up tasks risk overloading RDS and how should they be bounded?

## References

- [Spring Boot Reference – Actuator Endpoints and Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): liveness/readiness states, health groups, `/livez` and `/readyz` paths, and considerations for dependency checks.
- [Spring Boot Reference – Application Startup](https://docs.spring.io/spring-boot/reference/features/spring-application.html): startup events and startup observation mechanisms.
- [Kubernetes – Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): how kubelet evaluates and reacts to each probe type.
- [Alibaba Cloud ACK – Create a Stateless Application by Using a Deployment](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-stateless-application-by-using-a-deployment): probe configuration, rollouts, and operating workloads on ACK.
