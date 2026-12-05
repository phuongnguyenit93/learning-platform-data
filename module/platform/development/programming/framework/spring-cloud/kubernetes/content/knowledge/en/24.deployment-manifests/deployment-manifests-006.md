# Requests, Limits, and Application Concurrency Limits

## Objectives and context

In the **Deployment Manifests** chapter of the **SPRING_CLOUD_KUBERNETES** module, resource configuration must accompany how the application admits work. A Pod with bounded CPU and memory can still accept too many requests, spawn too many tasks, or exhaust a dependent service's connection pool.

This lesson guides you through coordinating three layers: **container resource budgets**, **JVM memory and thread budgets**, and **the number of concurrent work items the application allows**. The examples tie into DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher to clarify which features need to be factored into the deployment budget.

After this lesson, you will be able to:

- Set requests/limits with the right units and explain their effects.
- Distinguish CPU throttling, container OOM, Java heap OOM, and queue overload.
- Set in-flight, thread pool, task queue, and connection pool limits at the right scope.
- Recalculate system-wide budgets during scaling or rolling updates.
- Verify with load data, Pod status, and observable application metrics.

The examples use a Linux container, Java 21, Spring Boot compatible with Spring MVC/Tomcat, and Actuator. The virtual threads configuration section applies to Spring Boot versions that support them, such as line 3.2 onward. The numbers are lab starting points and must be measured before production use.

## 1. What do requests and limits control?

| Field | Primary role | Does not automatically do |
| --- | --- | --- |
| `requests.cpu` | Scheduling input and CPU weight under contention | Limit HTTP request rate |
| `limits.cpu` | Caps CPU usage, typically via throttling | Automatically reject excess requests |
| `requests.memory` | Declares memory need for scheduling | Pre-allocate matching Java heap |
| `limits.memory` | Container memory ceiling; can lead to OOM kill | Cap Java heap alone |

Containers can consume above their requests when resources allow. CPU and memory have different enforcement mechanisms: CPU can be throttled; exceeding memory capacity can cause the kernel to terminate the process. Requests are not usage ceilings. See [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

Example:

~~~yaml
resources:
  requests:
    cpu: 500m
    memory: 512Mi
  limits:
    cpu: "1"
    memory: 768Mi
~~~

`500m` CPU is `0.5` CPU units, not 500 milliseconds. `"1"` is one CPU unit. `Mi` and `Gi` are binary units for memory; do not write `500m` meaning 500 MiB of memory.

With the declaration above, the scheduler accounts for `500m` CPU and `512Mi` memory for this container. When determining whether a Pod fits on a node, other containers, init containers, and applicable overhead must also be counted. If requests exceed available node capacity, the Pod can remain Pending even if some containers currently use little.

A namespace's LimitRange or ResourceQuota may inject defaults, constrain, or reject declarations. Read the live Pod after admission rather than relying solely on the initial YAML file.

### 1.1. CPU throttling differs from application errors

A CPU limit does not create extra processing capacity. When many threads demand CPU beyond the budget, processing time can climb even when the node still has idle CPU. Increasing the thread pool in that situation can worsen contention, queueing, and GC time.

Do not treat all high latency as throttling. Correlate CPU usage, throttling data if exposed by the runtime, I/O wait time, and pool states.

### 1.2. QoS does not replace overload control

With the per-container declaration in the example, requests and limits are unequal, so the Pod falls into the Burstable class unless other configuration changes its classification.

Guaranteed requires satisfying the corresponding Pod-level resource conditions, not merely setting one request equal to one limit. A QoS class name does not mean the application is immune to OOM, gets dedicated CPUs, or needs no load limiting. See [Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/).

## 2. Concurrency differs from thread count, connection count, and rate

**In-flight** is the number of work items admitted but not yet completed within a specific boundary.

| Metric | Example | Meaning |
| --- | --- | --- |
| Request rate | 30 requests/sec | Number of requests per unit of time |
| In-flight requests | 16 requests | Number of requests currently occupying processing slots |
| Worker threads | 32 Tomcat threads | Number of processing threads in an executor |
| HTTP connections | 128 connections | May include idle keep-alive connections not handling a request |
| JDBC connections | 8 connections | Open connections in a database pool |
| Task queue | 16 items | Work waiting for an executor to run |

These quantities are not equal. With HTTP/2, one connection can carry multiple streams; with asynchronous I/O, one thread can participate in many requests. Rate limiting also does not automatically cap in-flight concurrency when processing time increases.

A simple admission flow:

~~~text
Client
  → HTTP server connections and accept queue
  → request-handling workers
  → business work-limiting gate
  → connection pool / bulkhead of dependent service
  → complete or reject within bounded time
~~~

Limits at the application layer do not eliminate queues ahead of it. Proxies, connectors, executors, and clients still need appropriate timeouts and wait budgets.

### 2.1. Using the relationship between load and processing time to estimate

Under steady-state conditions and within the same measurement boundary, Little's Law states:

~~~text
Average work items in the system
    = average completion rate × average time in the system

L = λ × W
~~~

For example, a Pod completing an average of `30 requests/s`, with each request spending an average of `0.2 s` within the measured boundary:

~~~text
L = 30 × 0.2 = 6 requests
~~~

This is an average value, not a guaranteed ceiling covering every burst. You can start by testing a cap of `16` and measuring latency, rejection rate, CPU, and memory. Do not plug p95 into `W` instead of the mean and treat the equality as still holding.

If a downstream service slows down, in-flight count can rise even when arrival rate does not increase. An unbounded queue merely holds more work in RAM; it does not make the downstream faster.

## 3. Separating container memory budget and Java heap

An illustrative budget for a `768Mi` limit:

| Expected component | Budget |
| --- | --- |
| Maximum Java heap | `384Mi` |
| Metaspace, code cache, thread stacks, direct/native buffers, and other | Reserve `192Mi` |
| Safety margin for spikes | Reserve `192Mi` |
| Total design budget | `768Mi` |

Both reserves must be replaced with measurements. Setting aside a line item does not automatically enforce that each native component stays within that exact allocation.

You can start with:

~~~text
-Xms128m -Xmx384m -XX:+ExitOnOutOfMemoryError
~~~

`-Xmx` caps only the heap. `MaxRAMPercentage` is another option to size heap relative to memory detected by the JVM; do not treat it as a whole-process limit. Check the effective flags of your exact JVM/image, especially when a launcher or buildpack already computes a memory budget. Do not stack multiple heap-sizing mechanisms without knowing which one wins. See [JDK 21 java command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html).

Distinguish carefully:

- **Java heap OOM:** the JVM cannot allocate in the heap; may produce `OutOfMemoryError` and JVM logs.
- **Container OOM kill:** the kernel terminates the process due to memory limits or pressure; the JVM may not have time to write a heap dump.
- **Node pressure/eviction:** Pod lifecycle is impacted by node-level resource pressure; read the specific events and reasons.

Exit code `137` is merely a signal associated with SIGKILL termination; it is not enough on its own to conclude the cause was OOM. Inspect `lastState`, reason, events, and memory data.

Increasing platform threads can also increase stack/native memory demand. Files in `emptyDir` backed by RAM when `medium: Memory` is chosen must also be counted in the relevant budget; it is not free storage outside container memory.

## 4. Calculating limits across all load-contributing replicas

Local limits usually apply **per JVM or per Pod**, and do not automatically become cluster-wide limits.

Suppose a database grants this application group a budget of `80` connections. The deployment plan includes:

- From `2` to `6` replicas.
- Rolling updates using `maxSurge: 1`.
- An allowance for terminating Pods still holding open connections.
- An initial design budget of at most `9` processes simultaneously contributing connections across considered scenarios.

If each process has a pool capped at `8` connections:

~~~text
9 × 8 = 72 connections
72 ≤ 80
~~~

The number `9` is a capacity assumption that must be verified and enforced through deployment procedures, not a hard cap automatically guaranteed by Deployment. Terminating Pods can push actual total Pods above `replicas + maxSurge`. Overlapping rollouts or slow connection closing can invalidate the assumption. See [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

General calculation:

~~~text
Total potential connections
  = sum of every pool in every process still holding connections

Per-Pod pool budget
  ≤ workload's share of budget / expected load-contributing Pod count
~~~

If the application has multiple datasources, background jobs, multiple pools to the same database, or other workloads sharing the budget, add them all together.

Similarly, with a budget of `60` concurrent downstream calls and `9` processes, a bulkhead capped at `6` calls/process gives a potential level of `54`. That is a calculation for the outbound bulkhead, not a reason to set every kind of concurrency in the application to `6`.

Autoscaling can reduce load per Pod while increasing total connections, total tasks, and total calls to target systems. DiscoveryClient and LoadBalancer help find and select instances; they do not protect downstream system-wide budgets by themselves.

## 5. Coordinating limits in Spring

### 5.1. HTTP layer

The lab uses Tomcat with platform threads:

~~~yaml
server:
  tomcat:
    threads:
      max: 32
      min-spare: 4
    max-connections: 128
    accept-count: 32
spring:
  threads:
    virtual:
      enabled: false
app:
  concurrency:
    max-in-flight: 16
~~~

`app.concurrency.max-in-flight` is a custom-defined property and only takes effect because the application code in section 6 reads it. Spring Boot does not automatically interpret an arbitrary property and turn it into a request limit.

`threads.max` controls worker threads; `max-connections` controls connections; `accept-count` relates to the connection backlog when the connector is saturated. Do not add them up into a single max request count, and do not treat `accept-count` as the sum of all queues inside Tomcat. Check [Spring Boot Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/) for your version.

When virtual threads are enabled, corresponding Tomcat thread pool properties may no longer apply. Virtual threads also do not give databases, HTTP clients, or downstreams infinite capacity. With WebFlux, limit based on reactive streams and actual resources; do not treat the event-loop thread count as a request cap.

### 5.2. Background tasks and queues

If using the executor auto-configured by Spring Boot, one starting point could be:

~~~yaml
spring:
  task:
    execution:
      pool:
        core-size: 4
        max-size: 8
        queue-capacity: 16
~~~

With a standard `ThreadPoolTaskExecutor`, after reaching core size, tasks typically enter the queue before the pool grows toward max size. A bounded queue caps waiting work, though you still must handle submission rejections.

This configuration does not automatically limit arbitrary `CompletableFuture` calls, custom executors, schedulers, or message listeners. Identify which executor runs each task. When virtual threads are enabled, the executor mechanism may differ; see [Task Execution and Scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html).

Do not use an in-memory queue as an unbounded intake for work already durably promised to clients. If work must be accepted for later processing, design durable queues, consumer limits, and proper backpressure handling.

### 5.3. Database pools and outbound clients

When the application actually uses a HikariCP datasource, configure it separately:

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 8
      minimum-idle: 0
      connection-timeout: 500
~~~

`connection-timeout` in the example is the wait time in milliseconds to borrow a connection, not the SQL execution timeout. `minimum-idle: 0` is a lab choice to minimize idle maintained connections, not a universal optimal default for every system. See [HikariCP documentation](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby).

A database pool does not limit requests that do not touch the database. A request can also hold a connection too long if it wraps slow HTTP calls inside a transaction. Shorten resource hold times instead of simply enlarging the pool.

For HTTP clients:

- Configure connection limits, borrow wait times, connect timeouts, and response timeouts on the exact client in use.
- If you need to cap concurrent calls, use a bulkhead/semaphore at the appropriate outbound scope.
- With HTTP/2 or multiplexing, limiting connections does not mean limiting concurrent calls.
- Do not assume settings for one `RestClient`/`WebClient` automatically apply to every other client.

## 6. Example concurrency gate for synchronous work

The example below is for **synchronous Spring MVC processing**. The application already has a Spring Boot startup class and Actuator. Place the controller in a component-scanned package.

~~~java
package example.resourcebudget;

import java.util.Map;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class WorkController {
    private final int limit;
    private final Semaphore slots;
    private final AtomicInteger active = new AtomicInteger();
    private final AtomicInteger maxObserved = new AtomicInteger();
    private final AtomicLong rejected = new AtomicLong();
    private final String pod =
            System.getenv().getOrDefault("POD_NAME", "local");

    public WorkController(
            @Value("${app.concurrency.max-in-flight:16}") int limit) {
        if (limit <= 0) {
            throw new IllegalArgumentException("Concurrency limit must be positive");
        }
        this.limit = limit;
        this.slots = new Semaphore(limit);
    }

    @GetMapping("/api/work")
    public ResponseEntity<Map<String, Object>> work(
            @RequestParam(name = "delayMs", defaultValue = "200") int delayMs) {
        if (delayMs < 0 || delayMs > 1000) {
            return ResponseEntity.badRequest()
                    .body(Map.of("status", "invalid-delay"));
        }

        if (!slots.tryAcquire()) {
            rejected.incrementAndGet();
            return ResponseEntity.status(503)
                    .header("Retry-After", "1")
                    .body(Map.of("status", "busy", "pod", pod));
        }

        int admitted = active.incrementAndGet();
        maxObserved.accumulateAndGet(admitted, Math::max);
        try {
            // Only simulates I/O wait work in the lab.
            Thread.sleep(delayMs);
            return ResponseEntity.ok(Map.of(
                    "status", "ok",
                    "pod", pod,
                    "limit", limit,
                    "inFlightAtAdmission", admitted));
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return ResponseEntity.status(503)
                    .body(Map.of("status", "interrupted", "pod", pod));
        } finally {
            active.decrementAndGet();
            slots.release();
        }
    }

    @GetMapping("/internal/concurrency")
    public Map<String, Object> concurrency() {
        return Map.of(
                "pod", pod,
                "limit", limit,
                "active", active.get(),
                "maxObserved", maxObserved.get(),
                "rejected", rejected.get());
    }
}
~~~

`tryAcquire()` rejects immediately when permits are exhausted; `finally` releases the permit when synchronous work completes, even on error. See [Java SE 21 Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html).

Scope to understand clearly:

- Controllers are singletons by default, so requests to this method within the same JVM share one semaphore.
- Each Pod has its own semaphore; `16` is not a cluster-wide cap.
- Only `/api/work` is gated. Other endpoints or tasks do not automatically share the cap.
- `Thread.sleep` simulates wait time, not CPU load.
- The diagnostic endpoint is only for labs or protected internal channels.

Do not apply this exact permit lifecycle unchanged to `Mono`, `CompletableFuture`, Servlet async, or streaming. When a method returns before work finishes, you must retain the permit until the actual completion/cancellation signal while handling timeouts and cancellation.

Status `503` here indicates the service temporarily lacks capacity. `429` is typically used for client rate-limit policies; choose status codes and retry contracts consistent with your API. Do not require every client to retry immediately just because `Retry-After` is returned.

## 7. Manifest tying resources to application configuration

Prepare an image `resource-demo:lab` containing the controller from section 6, web server, and Actuator. The image must be Java 21 compatible, runnable with UID/GID `10001`, and require no writes outside the provisioned temporary volume.

The manifest uses a ConfigMap via volume so Spring Boot loads configuration. The application does not need to call the Kubernetes API itself, so the token is automatically disabled. If a real workload uses DiscoveryClient or reads configuration via the API, configure a dedicated ServiceAccount/RBAC for that feature.

Save the contents as `resource-demo.yaml` in your practice environment:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: resource-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: resource-demo
  namespace: resource-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: resource-demo-config
  namespace: resource-lab
data:
  application.yaml: |
    spring:
      application:
        name: resource-demo
      threads:
        virtual:
          enabled: false
      task:
        execution:
          pool:
            core-size: 4
            max-size: 8
            queue-capacity: 16
      lifecycle:
        timeout-per-shutdown-phase: 20s
      cloud:
        loadbalancer:
          retry:
            enabled: false
    server:
      port: 8080
      shutdown: graceful
      tomcat:
        threads:
          max: 32
          min-spare: 4
        max-connections: 128
        accept-count: 32
    management:
      endpoints:
        web:
          exposure:
            include: health,metrics
      endpoint:
        health:
          probes:
            enabled: true
          show-details: never
    app:
      concurrency:
        max-in-flight: 16
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: resource-demo
  namespace: resource-lab
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: resource-demo
  template:
    metadata:
      labels:
        app: resource-demo
    spec:
      serviceAccountName: resource-demo
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: resource-demo:lab
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              value: file:/etc/app-config/
            - name: JAVA_TOOL_OPTIONS
              value: "-Xms128m -Xmx384m -XX:+ExitOnOutOfMemoryError -Djava.io.tmpdir=/tmp"
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 768Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
          volumeMounts:
            - name: config
              mountPath: /etc/app-config
              readOnly: true
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: config
          configMap:
            name: resource-demo-config
            defaultMode: 0444
        - name: tmp
          emptyDir:
            sizeLimit: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: resource-demo
  namespace: resource-lab
spec:
  selector:
    app: resource-demo
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Load the image onto the local cluster node or replace `image` with the registry/digest of the prepared artifact. Building on the host does not prove the node already has the image.

Executor settings only take effect when tasks are submitted to that exact executor. The lab does not create background jobs or datasources, so those pools are not yet exercised. The HikariCP configuration in section 5 should only be added to applications with a real datasource and an agreed-upon connection budget.

Points to cross-check:

- Memory limit `768Mi` and heap `384m` are two distinct budgets.
- The business gate has a cap of `16`, whereas Tomcat workers have a max of `32`.
- Actuator does not pass through `/api/work`'s semaphore, yet still consumes application resources.
- Spring shutdown has a `20s` budget inside the Pod's `30s` termination grace period; account for any additional shutdown steps if present.
- Only the ConfigMap is mounted; do not grant broad RBAC when the application only reads files.

Separating probes from the business cap does not absolutely guarantee probes will always be served if CPU, connectors, or RAM are saturated. Do not wire “out of permits” or transient downstream errors directly into liveness so Pods keep restarting continuously.

## 8. Testing the manifest and limits on a single Pod

### 8.1. Deploying and inspecting live configuration

The following commands are for a practice cluster:

~~~powershell
kubectl apply -f resource-demo.yaml
kubectl rollout status deployment/resource-demo -n resource-lab --timeout=180s
kubectl get pods -n resource-lab -l app=resource-demo
kubectl get deployment resource-demo -n resource-lab -o yaml
kubectl top pods -n resource-lab --containers
~~~

`kubectl top` requires a compatible Metrics API in the cluster. No output from this command does not mean the application uses zero CPU or memory.

If a Pod is Pending, read events with `kubectl describe pod` for the exact Pod name. If the process starts and exits, read container logs and status; do not blindly raise requests or heap from a generic error message alone.

Pick one Pod to test the local cap:

~~~powershell
$PodSnapshot = kubectl get pods -n resource-lab -l app=resource-demo -o json | ConvertFrom-Json
$ProbePod = $PodSnapshot.items[0].metadata.name
kubectl port-forward -n resource-lab "pod/$ProbePod" 18080:8080
~~~

In another terminal:

~~~powershell
Invoke-RestMethod http://127.0.0.1:18080/internal/concurrency
Invoke-RestMethod http://127.0.0.1:18080/actuator/health/readiness
Invoke-RestMethod "http://127.0.0.1:18080/api/work?delayMs=200"
~~~

The `limit` value must be `16`. If you see another value, check the ConfigMap, path, environment variables, and override sources before evaluating performance.

Port-forwarding to a single Pod tests that specific Pod. Port-forwarding to a Service or Deployment also does not replace measuring actual load distribution across multiple backends.

### 8.2. Generating a bounded burst of overlapping requests

The example requires **PowerShell 7**, using `ForEach-Object -Parallel` and `-SkipHttpErrorCheck` to record `503` responses as well:

~~~powershell
$Results = 1..120 | ForEach-Object -Parallel {
    $watch = [System.Diagnostics.Stopwatch]::StartNew()
    try {
        $response = Invoke-WebRequest -Uri "http://127.0.0.1:18080/api/work?delayMs=1000" -SkipHttpErrorCheck -TimeoutSec 10
        [pscustomobject]@{
            Status = [string][int]$response.StatusCode
            Milliseconds = $watch.ElapsedMilliseconds
        }
    } catch {
        [pscustomobject]@{
            Status = "transport-error"
            Milliseconds = $watch.ElapsedMilliseconds
        }
    } finally {
        $watch.Stop()
    }
} -ThrottleLimit 48

$Results | Group-Object Status | Select-Object Name, Count
$Results | Where-Object Status -eq "200" |
    Measure-Object -Property Milliseconds -Average -Maximum
Invoke-RestMethod http://127.0.0.1:18080/internal/concurrency
~~~

This is a batch with up to `48` concurrent client tasks, not a constant-arrival-rate load generator. The client machine, port-forward, and runspace startup time affect results.

Expected observations when sufficient request overlap occurs:

- Some requests complete normally and some are rejected because permits are exhausted.
- `maxObserved` does not exceed `16` on the measured Pod.
- After load ends, `active` returns to `0`.
- New requests continue to be served and the Pod does not repeatedly restart.
- `503` responses from the limiting gate can be distinguished from infrastructure connection errors.

If all requests succeed, the cap is not necessarily broken; the load may simply not have created enough overlap. Check `maxObserved` and actual concurrency before drawing conclusions.

Do not lump fast `503` latencies together with successful requests and conclude p95 of successful work improved. Analyze successful requests, rejected requests, and transport errors separately.

Using `Thread.sleep` makes this test primarily check in-flight limits while waiting. To evaluate CPU limits, GC, or database pools, use workloads representative of CPU work, data sizes, and real or appropriately stubbed dependent systems.

### 8.3. Data needed beyond the top command

| Signal group | Question to answer |
| --- | --- |
| Request rate, p95/p99, `503/429` count | Are wait times and rejection rates within contract? |
| CPU usage and throttling | Is CPU genuinely busy or throttled by quota? |
| Container memory and heap | Does total memory have enough safety margin? |
| GC, thread count, pause times | Is the JVM paying a penalty for work retained in RAM? |
| Executor active/queued/rejected | Are queues growing persistently or rejecting as expected? |
| JDBC active/pending and borrow time | Is the database or pool the bottleneck? |
| Outbound in-flight, timeouts, and retries | Is downstream load being amplified? |
| Restarts, OOMKilled, and evictions | Are resource settings destabilizing the Pod lifecycle? |

Actuator/Micrometer exposes JVM, HTTP, executor, or datasource metric groups when the corresponding components are integrated; names and granularity depend on versions and libraries. See [Spring Boot Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).

`jvm.memory.used` is not total container memory. Conversely, memory figures from `kubectl top` are not enough to explain heap/native components or very short spikes. Combine multiple perspectives.

## 9. Requests affect how HPA reads load

If the cluster has a Metrics API, you can test HPA after understanding local limits:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: resource-demo
  namespace: resource-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: resource-demo
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
~~~

For an application container with CPU request `500m`, usage of `350m` corresponds to `70%` of the request, not `70%` of the `1` CPU limit. Changing the CPU request can alter HPA behavior even when traffic is unchanged.

HPA requires requests and appropriate metric data to compute utilization. When adding sidecars, review the metric scope and resources of all containers. See [Horizontal Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/).

Operational consequences:

- HPA reacts on sampling intervals and control conditions; it does not replace an immediate load-shedding gate.
- I/O-bound workloads can saturate permits while CPU remains low, so CPU-only HPA may not reflect full demand.
- Adding Pods can exceed database or downstream budgets if total pool counts are not accounted for.
- HPA does not add nodes itself; new replicas can still stay Pending.
- When HPA manages replicas, avoid deployment processes that repeatedly overwrite `spec.replicas`.

Measure load through Service/Ingress or an in-cluster load generator to evaluate multiple Pods. Inspect actual distribution, as keep-alive, HTTP/2, and load balancing algorithms can skew traffic across Pods.

## 10. Retries, discovery, and config updates in Spring Cloud Kubernetes

### 10.1. Retries can amplify rejected load

One business request can trigger multiple attempts downstream. With multiple retry layers across gateway, client, and service, actual work can vastly exceed initial traffic.

Spring Cloud LoadBalancer selects instances and offers retry options depending on integration/configuration; it does not turn into a bulkhead by itself. The lab configuration disables `spring.cloud.loadbalancer.retry.enabled` to observe limits without extra retries from this layer. That does not disable retries in every HTTP client or proxy. See [Spring Cloud LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

If production requires retries:

- Bound attempt counts and total deadlines.
- Evaluate operation idempotency.
- Use backoff/jitter per client design.
- Do not immediately retry bursts of overload responses.
- Budget both attempt counts and active in-flight calls.

### 10.2. Count all background components actually enabled

DiscoveryClient, watchers, Kubernetes HTTP clients, caches, and background executors can all consume connections, threads, or memory. Only include and enable features needed for the deployment, and measure their impact.

If the application only needs Kubernetes Service DNS and a ConfigMap via volume, the lab does not need API read permissions to prove resources/concurrency work.

If Configuration Watcher is present, test the watcher workload separately and test the application update flow as well. Watcher capacity does not become the request limit of workloads receiving refreshes.

### 10.3. Changing config does not mean changing the running limiter

The semaphore in the controller is created in the constructor. Changing the ConfigMap or calling refresh does not properly update the permit count.

For the lab, update the ConfigMap and roll out the Deployment to initialize a new limiter version. During the rollout, old and new versions coexist, so total load must still be budgeted across both configurations.

Do not place a semaphore inside a recreated bean and assume refresh is safe: older requests may still hold permits from the old limiter while new requests use the new limiter. If in-place cap changes are required, use an update mechanism that explicitly manages work lifecycle and verify it under load.

JVM flags and `resources` also have their own update lifecycles. In this lesson's Deployment workflow, modifying the Pod template triggers a rollout; editing the ConfigMap alone does not produce that same effect.

## 11. Diagnosing by symptom

| Symptom | What to check first | Evidence-based change |
| --- | --- | --- |
| Pod Pending due to insufficient CPU/RAM | Requests, node capacity, quotas, and other containers | Adjust resource plan or measured demand |
| CPU near limit, latency rising | Throttling, work CPU cost, GC, and contention | Reduce contention, optimize work, or raise CPU based on data |
| Heap low yet container near limit | Native/direct memory, stacks, caches, RAM-backed files | Measure off-heap usage and adjust total budget |
| `OOMKilled` | Container memory and previous run state | Reduce retained data/in-flight work or provide sufficient budget |
| Java reports heap OOM | Heap, retained objects, queues, and leak signs | Analyze root cause before only raising `-Xmx` |
| Many requests waiting on JDBC | Pool pending count, queries, transactions, and total connections | Shorten connection hold time or reduce load |
| Many `503`s from gate, low CPU | Slow downstream, cap, load distribution | Inspect bottleneck and downstream budget before scaling |
| Queue grows while throughput stays flat | Queue masking a bottleneck | Cap queue, deadlines, and admission rate |
| Pods restart under rising load | Liveness, resource starvation, application errors | Distinguish overload from unrecoverable state |
| Scaling up degrades the database | Total pools/attempts across all Pods | Lower per-Pod budget or adjust scale limits |

Lowering requests does not make an application use less CPU/RAM. Raising limits does not make pools more sensible. Raising caps does not increase throughput if the bottleneck is CPU or a downstream service.

When changing settings, state a clear hypothesis, keep workloads comparable, and change one related parameter group at a time. Compare latency, rejection rate, successful throughput, and stability rather than looking only at average CPU.

## 12. Hands-on lab and completion criteria

1. Explain why `500m` CPU request, `1` CPU limit, and `16` in-flight requests are three independent numbers.
2. Deploy the manifest and confirm actual resources, Ready status, and application cap.
3. Generate load against one Pod, recording `maxObserved`, rejection counts, and recovery after load.
4. Test a cap of `8` and then `16` on the same workload; compare successful throughput and latency rather than assuming a higher cap is always better.
5. Also evaluate a suitable CPU or downstream workload to see the difference from the `Thread.sleep` test.
6. Recalculate total database pools and outbound concurrency with autoscaling, surge, and terminating Pods.
7. Describe the mechanism for updating caps, how retries are bounded, and which Spring Cloud Kubernetes components genuinely need to be enabled.

Completed when you present a manifest set and application configuration with a consistent budget, accompanied by evidence that limits operate within the chosen boundaries. Resource and concurrency decisions must protect both the Pod and dependent systems under realistic load, scaling, and rollout conditions.
