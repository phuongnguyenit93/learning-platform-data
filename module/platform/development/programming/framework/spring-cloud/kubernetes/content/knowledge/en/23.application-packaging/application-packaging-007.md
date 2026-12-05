# Startup time and application warm-up cost

## Lesson objectives

In the **Application Packaging** chapter of **SPRING_CLOUD_KUBERNETES**, startup time determines how quickly a new Pod can add serving capacity. Warm-up cost determines how much extra CPU, memory, and dependent-system resources are needed during each deployment, self-healing, or scale-out event.

After this lesson, you can:

- Distinguish Pod creation time, process startup, Spring initialization, becoming Ready, and reaching steady-state performance.
- Measure these stages with the same image and resource conditions.
- Identify the cost of reading ConfigMaps/Secrets, initializing DiscoveryClient, and Spring Cloud LoadBalancer.
- Configure startup, readiness, and liveness probes for their exact purposes.
- Choose warm-up, lazy initialization, or packaging optimizations based on data and operational trade-offs.

Code examples use Java 21, Spring Boot 3.5, Web starter, and Actuator. When adding Spring Cloud Kubernetes to the application, choose a release train and version compatible with the Spring Boot version in use. Shell commands in this lesson use Bash syntax; image names, Pod names, and numbers are all examples, not benchmark results measured for your system.

## 1. "The application has started" has multiple meanings

A log line `Started CatalogApplication` does not describe the entire time a user must wait. The image might still have to be pulled to the node before the process exists, or the first request may still have to build serializers, open connections, and populate caches.

### 1.1. Milestones to record separately

| Milestone | Meaning | Observation source |
| --- | --- | --- |
| T0 | Pod is created | `metadata.creationTimestamp` |
| T1 | Pod is scheduled to a node | `PodScheduled` condition, scheduler events |
| T2 | Application container starts running | `containerStatuses[].state.running.startedAt` |
| T3 | Spring completes part of context initialization and logs `Started` | Application logs, startup instrumentation |
| T4 | Required runners finish, app accepts traffic | Spring availability, readiness probe |
| T5 | Kubernetes records Pod Ready | `Ready` condition |
| T6 | Business path meets latency and throughput targets | Load test and per-Pod metrics |

T2 is close to when the container process starts, though it is not an internal JVM clock. T4 and T5 also do not match exactly: kubelet still has to run the probe and update status.

An illustrative timeline:

```text
Pod created ── wait for node/pull image ── container runs ── context ── runners ── Ready ── steady-state performance
  T0                                       T2                T3         T4         T5           T6
```

Internal stages may run in parallel. Do not sum the durations of all startup steps if they are nested or overlapping.

### 1.2. Choose metrics based on the operational question

```text
Pod provisioning time = T5 - T0
Process time to Ready ≈ T5 - T2
Post-Ready warm-up window = T6 - T5
```

Hypothetical example:

- Pod creation to container running: 12 seconds.
- Container running to Ready: 20 seconds.
- After Ready, another 15 seconds needed to hit target latency.

The result is 32 seconds to Ready and about 47 seconds to the desired performance state. Reporting only "Spring starts in 18 seconds" can hide wait time that directly affects scale-out.

If mandatory warm-up is moved before readiness, part of the cost shifts from `T6 - T5` to `T5 - T2`. Measure both instead of just trying to shrink one column.

## 2. Where does a Spring application spend time?

| Stage | Common work | Signs to investigate |
| --- | --- | --- |
| Pod preparation | Scheduling, image pull, init containers, volume mounts | No application logs yet |
| Config loading | Reading files, ConfigMap/Secret via API, property validation | Timeouts or retries before web server runs |
| JVM | Class loading, bytecode verification, allocation, JIT | High CPU, prominent class loading or GC |
| Spring context | Component scanning, auto-configuration, proxy and bean creation | One startup step group dominates duration |
| App infrastructure | DB pools, migrations, HTTP clients, DNS/TLS | Waiting on I/O or shared locks |
| Service discovery | Creating Kubernetes client, syncing service data | API latency, RBAC errors, broad namespace scope |
| First request | Initializing lazy beans, serializers, caches, connections | Fast Ready but slow first request |
| Steady operation | JIT keeps optimizing, caches warm up | Throughput climbs after load runs for a while |

Not every application performs all of the steps above. A service that only calls Services via DNS may not need DiscoveryClient; an application that only reads config from volumes may not need to call the Kubernetes API at startup.

Packaging fewer dependencies can reduce initialization work, but remove a library only after confirming it is unnecessary for application behavior. Dropping a dependency just to make seconds look prettier while breaking functionality is not optimization.

## 3. Spring Cloud Kubernetes-specific costs

### 3.1. ConfigMap and Secret: the read path determines where you wait

Two ways of delivering the same value carry different costs:

```text
Volume:
Kubernetes prepares data → mounts file → Spring reads file

API:
Spring initializes client → auth/RBAC → calls API → turns data into PropertySource
```

Using a volume shifts part of the work to Pod preparation; it does not make that cost vanish. Using the API adds network and authorization dependencies to the application's startup path.

When using ConfigMap PropertySource via API, check source names, namespace, timeouts, and retries. Spring Cloud Kubernetes provides fail-fast and retry settings; dependency requirements and specific behavior depend on version. See [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

Do not raise retry counts to mask `403 Forbidden`, wrong Secret names, or invalid values. Fix the root cause. Retries help with transient errors, but must have a total time cap.

Example of a self-designed retry budget, not a library default:

```text
4 attempts × max 2s each + backoffs of 1, 2, 4s
= up to ~15 seconds for one call sequence
```

If multiple sources are read sequentially, cumulative time can be higher. With parallel calls, evaluate the slowest execution path and concurrent load. Do not extrapolate the budget from a single timeout.

### 3.2. DiscoveryClient: limit to the necessary scope

Initializing discovery can involve reading or watching service catalogs. Scoping across many namespaces and many resources can increase processed data, cache memory, and API load.

Discover only the namespaces and services needed. The [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html) documentation describes namespace selection and filters. Do not enable cluster-wide discovery just to avoid declaring scope.

Distinguish:

- The application's web server has opened its port.
- DiscoveryClient has data for instance selection.
- A real business call successfully found an instance and connected.

These three must be observed separately. Also do not feed transient Kubernetes API errors into liveness, causing all Pods to restart together.

### 3.3. Spring Cloud LoadBalancer: eager init or pay on the first request?

Spring Cloud LoadBalancer creates a context per service ID and by default may initialize them the first time load balancing is needed. Eager loading can be chosen for critical service IDs. See [Spring Cloud LoadBalancer eager loading](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/loadbalancer.html#eager-loading-of-loadbalancer-contexts).

Example for an application that already integrates LoadBalancer:

```yaml
spring:
  cloud:
    loadbalancer:
      eager-load:
        clients:
          - inventory-service
          - pricing-service
```

In return, startup may do extra work and use extra memory. Early context creation also does not guarantee DNS, TLS, connection pools, discovery caches, or business paths are warm. Measure the actual first call to each critical service.

Do not list every service ID in the organization under eager loading. A rarely called service may suit on-demand initialization better.

## 4. Measure before changing configuration

### 4.1. Document experimental conditions explicitly

Every result must record:

- Image digest, JDK, Spring Boot, Spring Cloud versions, and configuration.
- CPU request/limit, memory limit, node type, and resource contention level.
- Whether the image was already cached on the node.
- State of dependencies, pools, caches, and test data.
- Number of Pods starting simultaneously, repetition count, and failures or restarts.
- Endpoint and load shape used to determine steady-state performance.

A new container is still a new JVM even if the node's image and filesystem caches are warm. "Cold start" needs defining: cold image, cold JVM, cold app cache, or cold downstream systems?

To compare two options for Spring, hold image cache conditions constant. Then separately measure the cold-node scenario if that is a real operational risk.

### 4.2. Collecting the Kubernetes timeline

Once the lab Pod exists, pick the exact name:

```bash
kubectl -n startup-lab get pods -l app=catalog-service

POD=catalog-service-REPLACE_WITH_POD_NAME

kubectl -n startup-lab get pod "$POD" \
  -o jsonpath='{.metadata.creationTimestamp}{"\n"}{.status.containerStatuses[?(@.name=="app")].state.running.startedAt}{"\n"}{.status.conditions[?(@.type=="Ready")].status}{"\n"}{.status.conditions[?(@.type=="Ready")].lastTransitionTime}{"\n"}'

kubectl -n startup-lab logs "$POD" -c app --timestamps

kubectl -n startup-lab get events \
  --field-selector involvedObject.name="$POD" \
  --sort-by=.metadata.creationTimestamp
```

`lastTransitionTime` only describes the most recent state transition, not the full history of readiness flapping. Events may be aggregated or expire after retention. For long-term analysis, collect time series and events via the platform's observability system.

Compare clocks between log sources and the control plane. Do not use timestamp differences across skewed clocks to conclude a step took only a few milliseconds.

### 4.3. Observing startup steps in Spring

Replace the `SpringApplication.run` call with bounded startup capture:

```java
package com.example.catalog;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;

@SpringBootApplication
public class CatalogApplication {

    public static void main(String[] args) {
        SpringApplication application =
                new SpringApplication(CatalogApplication.class);
        application.setApplicationStartup(
                new BufferingApplicationStartup(4096));
        application.run(args);
    }
}
```

In an internal measurement profile, expose `startup` alongside `health`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,startup
```

After startup, port-forward to the exact Pod:

```bash
kubectl -n startup-lab port-forward pod/"$POD" 8080:8080
```

In another terminal:

```bash
curl -fsS http://localhost:8080/actuator/startup
```

The endpoint requires `BufferingApplicationStartup`; the [Actuator endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html) documentation describes usage conditions. Allow diagnostic access only within a managed scope; the lesson's normal config exposes only `health`.

The buffer is bounded and instrumentation also carries overhead. This data excludes scheduler wait, image pull, and overall JVM CPU. Use it to find work buckets, not as a measurement of the entire Pod lifecycle.

If you need to correlate startup with class loading, GC, or allocation, you can use Java Flight Recorder and `FlightRecorderApplicationStartup` instead of the buffer. Measure the tool's overhead and avoid storing recordings containing sensitive data in public locations.

### 4.4. Measuring the first request and steady state

After the new Pod is Ready, send the first request to that exact Pod before its business path has been exercised:

```bash
curl -fsS -o /dev/null \
  -w 'ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  http://localhost:8080/api/catalog/SKU-001
```

Then apply representative load to measure p50, p95, throughput, and error rate. A `curl` loop opening fresh connections repeatedly can add connection setup cost; it does not replace a benchmark matching real client connection policies.

Measuring directly at the Pod isolates the newly started instance, while measuring via Service/Ingress reflects the user path. Do not compare the two paths directly and attribute the entire difference to Spring.

## 5. Warm-up needs scope, an end point, and a budget

### 5.1. Choosing useful warm-up work

| Task | Can run before readiness? | What to control |
| --- | --- | --- |
| Prepare serializers for critical DTOs | Yes, with synthetic data | Use the same mapper/types as the endpoint |
| Load required local rule sets | Yes | Size, timeouts, and data errors |
| Open a few required connections | Yes, if dependency is mandatory | Timeouts, total connections across rollout |
| Load an entire database table into cache | Only when truly needed | Memory, DB load, data staleness |
| Call order-creation or debit APIs | Do not use for warm-up | Business side effects |
| Run arbitrary loops to "force JIT" | No guaranteed benefit | CPU, unrepresentative profile, measurement noise |

Warm-up does not need to simulate full production traffic. It should address cold parts proven to matter and have verifiable results.

### 5.2. Local warm-up example before the app receives traffic

The example below uses a product price DTO and a controller returning dummy data for the lab. Each class lives in its corresponding Java file under package `com.example.catalog`.

```java
package com.example.catalog;

import java.math.BigDecimal;

public record CatalogPreview(
        String sku,
        BigDecimal price,
        String currency) {
}
```

```java
package com.example.catalog;

import java.math.BigDecimal;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CatalogController {

    @GetMapping("/api/catalog/{sku}")
    public CatalogPreview preview(@PathVariable("sku") String sku) {
        return new CatalogPreview(sku, new BigDecimal("12.50"), "USD");
    }
}
```

A runner using the application's own controller and mapper:

```java
package com.example.catalog;

import java.util.List;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class WarmupConfiguration {

    private static final Logger log =
            LoggerFactory.getLogger(WarmupConfiguration.class);

    @Bean
    @ConditionalOnProperty(
            name = "app.warmup.enabled",
            havingValue = "true",
            matchIfMissing = true)
    ApplicationRunner catalogWarmup(
            CatalogController controller,
            ObjectMapper objectMapper) {

        return arguments -> {
            long startedAt = System.nanoTime();

            for (String sku : List.of("WARMUP-001", "WARMUP-002")) {
                CatalogPreview sample = controller.preview(sku);
                byte[] encoded = objectMapper.writeValueAsBytes(sample);
                CatalogPreview decoded =
                        objectMapper.readValue(encoded, CatalogPreview.class);

                if (!sample.equals(decoded)) {
                    throw new IllegalStateException(
                            "Local warmup verification failed");
                }
            }

            long elapsedMs =
                    (System.nanoTime() - startedAt) / 1_000_000;

            log.info("local_warmup_completed duration_ms={}", elapsedMs);
        };
    }
}
```

This snippet is for Spring Boot 3.5 with Jackson 2. Do not copy Jackson imports verbatim to a different framework generation without checking the library in use.

The runner processes only two synthetic samples, calls no external services, prints no payloads, and has no retry loop. If a mandatory warm-up throws an exception, startup does not complete.

Per the Spring Boot lifecycle, `ApplicationReadyEvent` and the traffic-accepting state come after runners. See [SpringApplication event order](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html#features.spring-application.application-events-and-listeners).

What this runner **does not prove** is that DNS/TLS, servlet filters, security filters, connection pools, or all endpoints are warmed. Calling a controller method directly bypasses the HTTP pipeline. When applying to real business logic, move pure shared work into a service and warm that exact path.

This is a mechanism to place work before readiness, not a guarantee that two serializations will yield major gains. Keep warm-up only when measurements show a benefit.

### 5.3. When warm-up requires I/O

For DB or HTTP access, set client timeouts, cap item counts, and enforce an overall deadline. A "wait until it succeeds" task without bounds can keep the Pod unready forever.

Distinguish mandatory data from optional caches:

- Mandatory: without completion the app cannot serve correctly; keep readiness false and define a clear failure policy.
- Optional: can load in the background after Ready if the cold path remains correct and meets minimum requirements.

If running asynchronously, the runner returning does not mean warm-up is finished. An appropriate health indicator/readiness gate is needed if the background task remains mandatory. Do not declare Ready early just to make startup numbers look smaller.

## 6. Probes protect the lifecycle, not optimize initialization work

### 6.1. Application configuration

The lab's normal configuration exposes only the health endpoint:

```yaml
spring:
  application:
    name: catalog-service

app:
  warmup:
    enabled: true

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
```

Use the same port 8080 as business HTTP. If using Spring Security, grant kubelet access to the exact health probe paths. Do not expose the entire management API externally to fix probe errors.

### 6.2. Minimal Deployment for measurement

The lab app needs no Kubernetes API: there is no API-based config starter or DiscoveryClient in the minimal example. When adapting the manifest to an API-integrated app, configure ServiceAccount/RBAC accordingly instead of keeping token mounting disabled.

Save the illustrative manifest as `startup-lab.yml` and replace the image placeholder with a real digest before applying:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: startup-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
  namespace: startup-lab
spec:
  replicas: 1
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-service
  template:
    metadata:
      labels:
        app: catalog-service
    spec:
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.com/catalog-service@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 768Mi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 60
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            successThreshold: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-service
  namespace: startup-lab
spec:
  selector:
    app: catalog-service
  ports:
    - port: 8080
      targetPort: http
```

Resource levels are for experimentation only, not production sizing. Images in private registries also require your environment's image pull authentication mechanism.

```bash
kubectl apply -f startup-lab.yml
kubectl -n startup-lab rollout status deployment/catalog-service --timeout=300s
```

How to read the probes:

- The startup probe allows roughly `60 × 2 = 120` seconds for the liveness endpoint to start succeeding, subject to scheduling and timeout tolerances.
- Readiness controls eligibility to receive normal traffic via the Service; two consecutive successes delay Ready past the first successful endpoint response.
- Liveness detects when the application is no longer healthy after the startup phase.

While the startup probe has not yet succeeded, Kubernetes does not run liveness/readiness probes for that container. See [Kubernetes probe configuration guide](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Spring's liveness can pass before runners finish. Therefore, a startup probe using the liveness path is not a timer covering the whole warm-up. Readiness remains responsible for waiting on mandatory work. A runner hanging after liveness already passes needs its own deadline and rollout progress detection.

`minReadySeconds: 10` requires the Pod to stay Ready before the Deployment considers it available. It does not block traffic for 10 seconds after Ready and does not warm the application. `progressDeadlineSeconds` reports a stalled rollout; it does not auto-rollback. See [Deployment attributes](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#min-ready-seconds).

Do not mechanically add a DB or partner API into liveness. When a shared dependency fails, mass restarts create extra cold starts and can generate heavier recovery load.

## 7. CPU, memory, and warm-up cost

### 7.1. A low CPU limit can prolong startup

Startup often has a high CPU burst for class loading, bean creation, and JIT. A CPU limit enforces a usage ceiling; requests participate in scheduling and CPU sharing under contention. Requests are neither a cap nor a guarantee that startup always gets the desired CPU in every situation. See [Managing container resources](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

You can try raising the limit from `250m` to `1` under identical node conditions. If duration drops and throttling metrics drop correspondingly, that is noteworthy evidence. If waiting 15 seconds on an API, adding CPU may barely help.

Setting requests too high can also make the Pod wait longer for a node. Always check `T5 - T0`, not just the JVM execution phase.

### 7.2. Measure total work, not just wall-clock time

```text
CPU used for startup = integral of CPU usage over time
Unit: CPU-second

Cumulative memory usage = integral of memory over time
Unit: GiB-second or GiB-hour
```

Idealized example:

```text
0.5 avg CPU × 40 seconds = 20 CPU-seconds
1.0 avg CPU × 20 seconds = 20 CPU-seconds
```

The second option is faster without necessarily costing twice the CPU. Conversely, warm-up loading extra data or allocating more objects can raise total work even if readiness completes faster.

These are technical metrics, not direct billing conversions. Actual cost also depends on configured requests, node capacity, sharing, service pricing, and platform billing rules.

Do not use a single `kubectl top` snapshot to conclude peak CPU or peak memory. Use dense sampling or cumulative CPU counters, while separating the application container from sidecars.

### 7.3. Do not give the entire memory limit to heap

Beyond heap, the process uses metaspace, code cache, thread stacks, direct buffers, and native memory. Warm-up can push peak RSS higher than steady-state operation.

With a `768Mi` limit, setting `-Xmx768m` usually leaves too little room for other regions. Sizing must rely on measurements of the exact JDK and application, while monitoring GC, OOMKilled, and restarts.

Do not shrink heap just because the health endpoint works early on. Run both post-warm-up workload and rare but memory-heavy request paths.

## 8. Lazy initialization: shifting when you pay the cost

You can test:

```yaml
spring:
  main:
    lazy-initialization: true
```

Spring Boot defers many beans until needed. This can shorten startup, yet pushes latency and initialization errors to the first request. See [Lazy Initialization](https://docs.spring.io/spring-boot/reference/features/spring-application.html#features.spring-application.lazy-initialization).

Evaluate all three factors:

1. Does time to Ready decrease?
2. Do the first request and the first request of each business path stay within budget?
3. Are critical configuration errors detected too late?

A single health call does not instantiate every lazy controller, repository, or client. The application still needs enough memory once those beans are eventually created.

You can keep essential beans eagerly initialized and defer rarely used ones. Do not conclude from a single representative endpoint that the entire application is warmed.

## 9. Packaging optimization: pick the right problem layer

### 9.1. Image and dependencies

If `T2 - T0` is large due to image pulling, inspect image size, registry proximity to nodes, layer caching, and network conditions. Proper layering helps reuse unchanged library portions across releases.

If `T5 - T2` is large due to context startup, shaving a few megabytes off the image may not solve it. Look for auto-configurations, beans, or I/O sitting on the startup path.

Keep the same image digest across runtime configuration experiments. If you change image, CPU limit, and warm-up all at once, you cannot tell which choice caused the difference.

### 9.2. CDS on the JVM

With Java 21 and Spring Boot 3.5, you can test Class Data Sharing to reduce part of class-loading overhead. The illustrative workflow uses the packaged executable JAR:

```bash
java -Djarmode=tools -jar target/catalog-service.jar \
  extract --destination extracted

cd extracted

java -XX:ArchiveClassesAtExit=application.jsa \
  -Dspring.context.exit=onRefresh \
  -jar catalog-service.jar

java -XX:SharedArchiveFile=application.jsa \
  -jar catalog-service.jar
```

Both training and running use the extracted layout, not the original packaged JAR. The archive must match the application, classpath, and JVM; regenerate it whenever relevant inputs change. Refer to [Spring Boot 3.5 CDS](https://docs.spring.io/spring-boot/3.5/reference/packaging/class-data-sharing.html).

`spring.context.exit=onRefresh` exits before the example's warm-up runner. Thus, CDS training does not replace business warm-up. Also control beans that might connect to DBs/APIs during context refresh: a training build should not require production Secrets or runtime Kubernetes access.

CDS does not shorten network timeouts. This optimization requires its own experiment rather than being treated as a blanket cure for slow startup.

### 9.3. AOT and native image

Distinguish three approaches:

| Approach | Primary mechanism | What to evaluate |
| --- | --- | --- |
| CDS or JVM AOT cache | Reuses JVM preparation per JDK capabilities | Archive/cache compatibility and measured gain |
| Spring AOT | Prepares part of the application model at build time | Fixed configuration choices and library support |
| GraalVM native image | Builds a platform-specific executable | Build, reflection/resources/proxies, startup, and throughput |

Native images can improve startup and footprint, but have different compatibility requirements than the JVM. See [GraalVM native images in Spring Boot](https://docs.spring.io/spring-boot/reference/packaging/native-image/introducing-graalvm-native-images.html).

For systems using DiscoveryClient, HTTP clients, LoadBalancer, and config refresh, test the real paths on that packaging option. Do not infer from a working health endpoint that every integration is compatible.

Newer JDKs have JVM AOT cache capabilities different from Java 21. Follow guidance matching the exact JDK/Boot version; do not put another version's AOT cache flags into a Java 21 image. See [AOT cache per Spring Boot version](https://docs.spring.io/spring-boot/reference/packaging/aot-cache.html).

## 10. Warm-up affects rollouts and scale-out

### 10.1. Concurrent Pod count multiplies dependency cost

Suppose each Pod warms up with 20 queries:

```text
5 Pods starting together  → 100 warm-up queries
20 Pods starting together → 400 warm-up queries
```

Similarly, if each Pod pre-opens 10 connections, 20 new Pods can demand 200 connections, not counting existing Pods and other apps.

For rolling updates, evaluate `maxSurge`, replica counts, and remaining node/DB/API headroom. Add jitter and bound concurrency when warm-up makes out-of-process calls; do not let all Pods retry in lockstep.

### 10.2. Scale-out only helps once capacity is truly ready

Reaction time includes load detection, scaling decision, scheduling space, startup, and warm-up. If Pods are Ready while still slow, replica count metrics can make teams overestimate newly added capacity.

Consider standby headroom and minimum replica counts based on traffic bursts. Optimizing startup does not replace planning for traffic spikes faster than Pod provisioning time.

In an unloaded lab, startup can be fast. Measure again when nodes are busy and multiple Pods start concurrently; those are typically the conditions during incident recovery.

### 10.3. Does Configuration Watcher eliminate restarts?

Watcher can assist config refreshes in place of some rollouts. However, a refresh may recreate beans, swap clients, or chill caches, depending on config types and how the app uses them. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Measure refresh duration and traffic impact separately. Configurations that cannot refresh safely still need rollouts; the controller also needs appropriate permissions to watch resources. Do not enable Watcher just to hide startup costs from dashboards.

## 11. Reading results and avoiding optimizing the wrong target

The table below contains **hypothetical numbers for analytical practice**, not benchmarks of the lesson's code. Assume each option has 30 startups under identical node and image cache conditions; first-request p95 is computed from each Pod's first request.

| Option | p95 container to Ready | p95 first request | Avg CPU-seconds to Ready |
| --- | --- | --- | --- |
| A: low CPU limit, no warm-up | 48 s | 680 ms | 8.9 |
| B: higher CPU limit, rest unchanged | 23 s | 520 ms | 8.7 |
| C: like B, add targeted warm-up | 25 s | 140 ms | 9.2 |
| D: like C, add broad lazy initialization | 18 s | 390 ms | 8.8 |

If the target is Ready under 30 seconds and first request under 200 ms, C satisfies both in this example. D achieves faster readiness yet exceeds the first-request latency budget.

Before choosing C for production, you still need to know:

- How many startups failed and were excluded from the table?
- Are peak CPU/memory and steady-state latency within budget?
- Do results still hold on cold-image nodes and with many concurrent Pods?
- Does warm-up add load to the DB/Kubernetes API?
- Are gains repeatable across sufficient samples and representative load conditions?

30 samples is a starting point for a lab, not enough to guarantee tight tail estimates. Do not report seemingly precise p99 values from a tiny set of runs.

## 12. Quick diagnosis and hands-on exercise

### 12.1. From symptom to check

| Symptom | Check first | Evidence-based adjustment |
| --- | --- | --- |
| Pod has no logs yet | Scheduling, image pull, mounts, init containers | Fix Pod layer before tuning Spring |
| High CPU, prolonged startup | Throttling, class loading, startup steps | Try appropriate resources, trim redundant init |
| Low CPU yet long wait | API/DB timeouts, DNS, retries, migration locks | Bound wait times and fix failing dependencies |
| Fast Ready, slow first request | Lazy beans, mappers, LoadBalancer, DNS/TLS | Eager-load or warm the exact measured parts |
| Pod restarts during startup | Probe events, exit code, OOMKilled | Distinguish overly tight probes from memory exhaustion |
| Runner hangs while liveness stays green | Warm-up deadline, readiness, rollout progress | Bound mandatory work and fail clearly |
| Multiple Pods starting overload DB/API | Connection/query counts, concurrency, retries | Reduce fan-out, add limits, and pace rollouts |
| ConfigMap change raises latency | Beans/clients/caches recreated on refresh | Measure refresh and choose rollout if needed |

### 12.2. Controlled practice

1. Run the lab app with the same image digest and record T0, T2, and T5.
2. Measure the first request to `/api/catalog/SKU-001` and record connection conditions.
3. Run with `app.warmup.enabled=false` then `true` across two independent runs, comparing both Ready and first request.
4. Capture startup steps in an internal profile; locate major work items instead of summing all durations.
5. Change only the CPU limit in another run while holding memory and code constant; check node wait time as well.
6. If a real app uses LoadBalancer, test eager loading for one key service ID and measure the first call.
7. Test an API config with missing permissions in a permitted environment; identify the RBAC error rather than stretching probes to hide it.
8. Test launching multiple Pods concurrently within lab limits, observing total CPU, connections, and dependency call counts.
9. Record the final choice along with rationale, failure metrics, and a rollback plan to the prior config.

The exercise is complete when you can explain which layer owns each wait interval, where warm-up shifted the cost, and why your chosen configuration satisfies readiness, first request, and resource budgets together.
