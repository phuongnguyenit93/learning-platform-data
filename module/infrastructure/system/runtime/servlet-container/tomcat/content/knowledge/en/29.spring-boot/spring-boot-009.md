# Actuator, Readiness State, and Tomcat Metrics

A Spring Boot application using Apache Tomcat may be running, with its HTTP port open and `/actuator/health` returning `UP`, yet users still hit timeouts because the database connection pool is exhausted, all Tomcat worker threads are busy, or requests are continuously stalled by GC pauses. Conversely, a newly started application can be completely healthy while **not yet ready to receive traffic**: the JVM and Spring context are still finishing initialization. During a rolling deployment, confusing "process is alive" with "capable of handling new requests" causes the load balancer to route traffic too early or restart healthy instances en masse.

**Spring Boot Actuator** is a set of features for observing and managing an application via health indicators, application availability, metrics, HTTP/JMX endpoints, and Micrometer integration. In a Tomcat environment, Actuator adds a Spring application-level view alongside the connector, servlet container, and Tomcat MBeans. It does not replace JMX/JULI, access logs, tracing, JVM/host monitoring, or a readiness design tailored to business dependencies.

This lesson belongs to the **Spring Boot** chapter of module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, focusing on the architecture and operations of Apache Tomcat as a servlet container for Java web apps: how Actuator runs in embedded Tomcat or a WAR on standalone Tomcat; distinguishing health/liveness/readiness/startup; integrating probes into Kubernetes/load balancers; enabling and reading `tomcat.*` metrics; combining HTTP/JVM/DB metrics; securing monitoring endpoints; designing dashboards, alerts, tests, and production runbooks.

Example configurations target Spring Boot 3.5/4.x, Micrometer, and Tomcat 10.1/11 on Java 17+ as compatible stacks. **For a specific Spring Boot release, use the exact supported dependency set, Spring Framework/Jakarta APIs, and Tomcat version.** Meter names, tags, and security configurations can differ across versions and exporters; always verify against the actual application.

## 1. Where Does Actuator Sit in Tomcat Architecture?

~~~mermaid
flowchart TD
    C["Client / API / Browser"] --> L["Ingress / reverse proxy / load balancer"]
    L --> T["Tomcat HTTP Connector / Executor"]
    T --> F["Servlet Filter + Spring DispatcherServlet"]
    F --> A["Controllers / Services / Dependencies"]
    T --> M["Tomcat MBeans: connectors, threads, requests, sessions"]
    A --> H["Spring Boot Actuator: Health + Availability"]
    A --> O["Micrometer Observation + Metrics"]
    M --> O
    O --> P["Prometheus / OTel collector / monitoring agent"]
    H --> K["Kubernetes / LB health probes"]
    P --> D["Dashboards + alerts"]
    A --> DB[("DB / Cache / Broker")]
~~~

The diagram separates **traffic serving** from **state observation**. HTTP requests to Actuator still enter the application's network stack/Servlet layer, though they may use a dedicated management port or Spring management context. Kubelet/LBs use health responses for routing/orchestration, while Prometheus uses metrics to measure trends; **a probe returning 200 alone never guarantees p99 latency, GC health, queued requests, or business data correctness**.

### Concepts That Must Not Be Equated

| Concept | Scope | Question Answered |
|---|---|---|
| Tomcat Connector | HTTP/TLS, connections, request threads | Can the server accept and serve requests? |
| Spring application context | Beans, lifecycle, services | Has the business application initialized and can it process work? |
| Actuator `health` | Aggregate of `HealthIndicator`s | What do the configured checks report? |
| Actuator `liveness` | `LivenessState` | Is the instance in a state that requires restarting? |
| Actuator `readiness` | `ReadinessState` and selected indicators | Should new requests be routed to this instance? |
| Micrometer `tomcat.*` | Container MBean-derived measurements | How are thread pools, sessions, and connector statistics behaving? |
| Micrometer `jvm.*` | JVM memory, GC, threads, and class loading | Does the JVM have headroom and is there GC pressure? |
| Micrometer `http.server.requests` | Requests passing through the instrumented web framework | What are per-route request rates, outcomes, and latencies? |
| Logs/traces | Request/error events and context | Where are the root cause and request path? |

**Actuator is not automatically installed on every Tomcat.** It is a feature inside a **Spring Boot application**; a Tomcat running a plain Java Servlet WAR will not spontaneously expose `/actuator/*`. If one Tomcat deploys multiple WARs, only WARs configured with Actuator expose those endpoints.

## 2. Embedded Tomcat (Executable JAR) vs. External Tomcat (WAR)

These two deployment models have different boundaries and configurations:

~~~text
Model A: executable JAR / embedded Tomcat
  java -jar shop.jar
    └── Spring Boot application context
          ├── Embedded Tomcat server (created and configured by Spring Boot)
          ├── DispatcherServlet / Controllers
          └── Actuator endpoints + Micrometer

Model B: WAR in standalone Tomcat
  $CATALINA_BASE/bin/catalina.sh run
    └── Standalone Tomcat Engine / Host / Connector
          ├── /shop WAR: Spring Boot context + Actuator
          └── /admin WAR: another Java Servlet app
~~~

| Difference | Embedded JAR | External WAR |
|---|---|---|
| Tomcat started by | Spring Boot launcher | Tomcat service/systemd/container/Windows service |
| Connector and pool | Spring Boot properties/customizers and container | `server.xml`, Context/Executor on Tomcat host |
| Tomcat MBean registry | Boot property `server.tomcat.mbeanregistry.enabled` | Configured by standalone Tomcat/JMX; Boot does not own the whole Engine |
| `server.port` | Typically routes the embedded server | Does not govern external Tomcat Connector ports |
| Context path | `server.servlet.context-path` for embedded app | Governed by WAR context mapping/deploy name/Host config |
| Actuator URL | Usually `/actuator/health` on app port | E.g. `/shop/actuator/health` per WAR context |
| Restart/rollout | Replace JAR process/pod | Redeploy WAR or restart whole standalone Tomcat instance |
| `tomcat.*` metrics | Can be bound by Boot when MBean registry is enabled | Do not assume identical auto-binding as embedded; verify Tomcat JMX and app/exporter |

A health probe working on an executable JAR can break after moving to a WAR if the probe still calls `/actuator/health` instead of `/shop/actuator/health`. Where `management.server.port` creates a separate management web server in embedded mode, **do not assume** that property opens a new port/Connector in standalone external Tomcat; verify behavior for your Spring Boot version and container.

### Shared Runtime Across Multiple WARs

If two Spring Boot WARs share one Tomcat JVM, each WAR has its own Spring context, health endpoint, and Micrometer registry, yet shares the JVM heap, Tomcat Connector, thread pool, and container infrastructure. Consequently:

- `jvm.memory.used` in each WAR may report the **same JVM**; never sum them twice claiming that is total heap.
- One healthy WAR does not guarantee another WAR is healthy.
- Node-level LB readiness and per-Context readiness can differ.
- Tomcat Connector metrics belong to the container/shared Executor and cannot always be attributed per WAR.
- Upgrading/restarting the Tomcat host impacts every WAR, even when only one WAR needs releasing.

To observe per application, rely on `http.server.requests`, business metrics, and per-Context health groups. To observe the whole Tomcat instance, use a container JMX/agent and OS/JVM metrics without double counting.

## 3. Adding Actuator and the Prometheus Registry

For Spring Boot 3.x web MVC using embedded Tomcat, minimal Maven dependencies usually include:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <!-- Only needed if exposing a Prometheus scrape endpoint. -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
~~~

This is an illustrative `pom.xml` snippet, **not a complete project**: Spring Boot parent/BOM, plugins, Java version, packaging, security, and other dependencies must be managed in the real build. Spring Boot 4.x alters/splits some starters, such as `spring-boot-starter-webmvc`; use the exact starter matching your chosen BOM and migration guide rather than copying a 3.x Maven fragment blindly into 4.x.

Gradle equivalent (for Spring Boot 3.x):

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

Adding Actuator does not expose every endpoint over HTTP. By default Spring Boot exposes only a small subset—**health** is typically exposed over HTTP by default. Accessing `metrics`/`prometheus` requires the dependency and explicit exposure; **never** set `management.endpoints.web.exposure.include=*` to debug in production without access control.

### Controlled Lab Configuration

~~~yaml
# application.yml: example for a Spring Boot embedded-Tomcat service.
server:
  port: 8080
  tomcat:
    mbeanregistry:
      enabled: true

management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
~~~

With this configuration and corresponding dependencies:

~~~text
GET /actuator/health              # Aggregate health
GET /actuator/health/liveness     # Liveness group
GET /actuator/health/readiness    # Readiness group
GET /livez                        # Liveness on main server port
GET /readyz                       # Readiness on main server port
GET /actuator/metrics             # Micrometer meter-name diagnostics
GET /actuator/prometheus          # Prometheus scrape when registry is present
~~~

Actual URLs depend on `management.endpoints.web.base-path`, server/management port, application context path, reverse proxy, and version. **Do not treat URL existence as permission to expose them publicly.** `/actuator/metrics` and `/actuator/prometheus` must be restricted via network/security policy or a read-authorized management plane.

### Notes on Changes Across Spring Boot Versions

Spring Boot 3.x automatically enables Kubernetes probe groups when detecting Kubernetes, and lets you enable them manually via `management.endpoint.health.probes.enabled=true` elsewhere. Newer Spring Boot 4.x docs may configure availability/health groups with different defaults. Setting them **explicitly** in examples keeps labs consistent; for a specific production release, verify reference docs and runtime output rather than assuming defaults carry across versions.

## 4. Health Endpoint: `UP`/`DOWN` Does Not Equal Liveness

Actuator `/actuator/health` aggregates registered `HealthIndicator`s, such as disk space, database, app-specific dependencies, and availability indicators when enabled. Basic output:

~~~json
{"status":"UP"}
~~~

When a critical indicator reports `DOWN`, aggregate health can flip to `DOWN`. Yet **not every aggregate health failure warrants restarting the JVM**. If a shared database glitches, all replicas may report `DOWN`; restarting them all simultaneously creates a connection storm when the database recovers.

| Common Health Status | General Meaning | Default HTTP |
|---|---|---|
| `UP` | Checked indicators are healthy per contract | Usually 200 |
| `DOWN` | An indicator reported failure | Usually 503 |
| `OUT_OF_SERVICE` | Not serving traffic per policy | Usually 503 |
| `UNKNOWN` | Indeterminate | Usually 200 unless custom-mapped |

HTTP status mappings can be customized via `HttpCodeStatusMapper`/corresponding properties; whenever changing mappings, test kubelet/LBs rather than assuming defaults. Adding custom mappings while omitting `DOWN` and `OUT_OF_SERVICE` can accidentally tell LBs a failing node is healthy.

### Health Components and `show-details`

With proper permissions and `show-details=always`/`when-authorized`, output can include components like DB/disk and error info. In production, **keep details hidden from untrusted callers**; require an auth role or a management-only interface. Health responses can leak JDBC URLs, internal hostnames, or exceptions if custom indicators are careless.

Health endpoints are also not full synthetic transactions: a DB ping returning `UP` does not prove business query p99 is good, migrations match, or checkout works safely. Verify those via HTTP request latency, traces, pool metrics, and controlled functional synthetics.

## 5. Liveness and Readiness Are Two Different Operational Decisions

Spring Boot uses `ApplicationAvailability` to represent:

- `LivenessState.CORRECT` or `BROKEN`: is the instance in a sound internal state to keep running?
- `ReadinessState.ACCEPTING_TRAFFIC` or `REFUSING_TRAFFIC`: should the instance accept **new requests**?

Actuator maps these into health groups:

~~~text
ApplicationAvailability
├── LivenessStateHealthIndicator  -> /actuator/health/liveness
└── ReadinessStateHealthIndicator -> /actuator/health/readiness
~~~

### Simplified Lifecycle

| Phase | Liveness | Readiness | Orchestrator Expectation |
|---|---|---|---|
| JVM/context starting | `BROKEN` or probe not responding | `REFUSING_TRAFFIC` | Do not route; apply startup allowance |
| Spring context initialized yet init runners running | `CORRECT` | `REFUSING_TRAFFIC` | Do not route |
| `ApplicationReadyEvent` finished | `CORRECT` | `ACCEPTING_TRAFFIC` | Eligible to receive traffic |
| App draining/shutting down | May remain `CORRECT` | `REFUSING_TRAFFIC` | Stop routing new requests; wait on in-flight |
| JVM entered unrecoverable state | `BROKEN` | Unreliable | May restart per policy |

**Liveness should not depend on an external service.** If a database or cache blips, automatically marking every pod `BROKEN` causes kubelet to restart the whole fleet and prolong the outage. Readiness may consider critical dependencies, yet evaluate the tradeoff: if a cluster-wide DB drops, all nodes become not-ready and the LB loses all backends; decide that fail-fast vs. degraded-service policy upfront.

### Default Readiness Does Not Check Every Dependency Automatically

Spring Boot supplies `ReadinessStateHealthIndicator`; the readiness group **does not include external health indicators like `db` or `redis` by default** merely because they exist in aggregate health. This prevents cascading failures. If the business genuinely cannot serve when a dependency dies, add only the chosen indicator to the readiness group explicitly.

## 6. Putting Readiness/Liveness on the Application's Main Port

Spring Boot can run Actuator on a separate management port:

~~~properties
server.port=8080
management.server.port=9090
~~~

A probe hitting `:9090/actuator/health/readiness` can return `UP` **while** connector `:8080` is saturated, its port firewall is broken, or the app request pipeline is dead. A separate management context/port can use separate infrastructure, making false positives completely possible.

To close that gap, Spring Boot supports:

~~~properties
management.endpoint.health.probes.enabled=true
management.endpoint.health.probes.add-additional-paths=true
~~~

This creates `/livez` and `/readyz` on the **main application port** in embedded web server setups, alongside the health group routes on Actuator's management port. Group `additional-path` can be customized depending on version; avoid colliding with existing Controller routes.

### Things Still Left Unchecked

A probe returning `UP` on the main port proves requests traversed part of the shared HTTP stack, yet does not guarantee:

- Every Servlet/controller route works.
- The database pool has free connections under peak load.
- Users keep sessions/CSRF tokens across rolling deploys.
- JSP compilation, WebSocket/SSE, or file uploads succeed.
- Tomcat `currentThreadsBusy` is not near its limit.
- p95/p99 latency meets SLOs under rising concurrency.

Keep readiness cheap and stable, pair it with separate synthetic functional checks, and combine with metrics/alerts. **Never cram full load tests or heavy SQL scans into liveness/readiness probes.**

## 7. Creating a Custom `HealthIndicator` for Readiness

An app may have readiness prerequisites beyond default lifecycle, such as loading routing tables, feature catalogs, or verifying schema/serializer compatibility with sessions still in the store. Spring Boot supports custom `HealthIndicator`s. Example using a state flag updated by another component:

~~~java
package com.example.shop.monitoring;

import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("shopReady")
public class ShopReadyHealthIndicator implements HealthIndicator {
    private final AtomicBoolean initializationComplete =
            new AtomicBoolean(false);

    // Only a trusted lifecycle coordinator should invoke this method.
    public void markInitialized() {
        initializationComplete.set(true);
    }

    public void beginDraining() {
        initializationComplete.set(false);
    }

    @Override
    public Health health() {
        return initializationComplete.get()
                ? Health.up().build()
                : Health.outOfService()
                        .withDetail("reason", "initializing-or-draining")
                        .build();
    }
}
~~~

This is an **isolated indicator example**, without the lifecycle coordinator wired in. If `markInitialized()` is never called after successful startup, readiness stays `OUT_OF_SERVICE` forever. In practice, let a tested lifecycle component drive state rather than allowing arbitrary HTTP requests to flip readiness.

Include the indicator in the **readiness group**, never in liveness:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: "readinessState,shopReady"
~~~

Be careful when specifying `include`: the group will contain only the listed indicators. Include `readinessState` to retain `ApplicationAvailability` signals, and match bean IDs exactly. Adding `db`, `redis`, or `diskSpace` to readiness is a **policy change** that can mark every replica not-ready simultaneously if a shared dependency fails.

### Readiness Indicators Should Be Fast and Bounded

A synchronous `HealthIndicator` occupies a Tomcat request thread. Never:

- Scan multi-million-row database tables every 5 seconds.
- Call an external HTTP API with no timeout.
- Write files/transactions solely to check health.
- Run migrations or mutate state inside a probe handler.
- Acquire a global lock that lets health probes block primary traffic.

Better practice is maintaining **check results** in a state cache refreshed on a controlled cadence by startup/reconciliation logic, or running a lightweight timeout-bounded check while tracking cache staleness. If a buggy indicator always returns `UP`, readiness becomes decorative; test failure injection in staging.

## 8. `ApplicationAvailability` and State Transition Events

Spring Boot tracks `ApplicationAvailability` and emits `AvailabilityChangeEvent`s on lifecycle transitions. Application code can read current state, for example:

~~~java
import org.springframework.boot.availability.ApplicationAvailability;
import org.springframework.boot.availability.LivenessState;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.stereotype.Service;

@Service
public class AvailabilitySnapshot {
    private final ApplicationAvailability availability;

    public AvailabilitySnapshot(ApplicationAvailability availability) {
        this.availability = availability;
    }

    public boolean acceptingTraffic() {
        return availability.getReadinessState()
                == ReadinessState.ACCEPTING_TRAFFIC;
    }

    public boolean live() {
        return availability.getLivenessState()
                == LivenessState.CORRECT;
    }
}
~~~

`acceptingTraffic()` reflects **Boot's known state**; it does not replace testing the connector's HTTP endpoint or running synthetic transactions.

When an app coordinates a custom drain workflow, it can publish the event:

~~~java
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;

public final class DrainCoordinator {
    private final ApplicationContext context;

    public DrainCoordinator(ApplicationContext context) {
        this.context = context;
    }

    public void stopNewTraffic() {
        AvailabilityChangeEvent.publish(
                context, ReadinessState.REFUSING_TRAFFIC);
    }
}
~~~

This is a **coordinator fragment**, not a complete service shutdown: it is not automatically invoked by Spring Boot when operators drain a backend, does not wait for in-flight requests, and does not shut down Tomcat. A release controller/lifecycle hook must invoke it at the right time; never expose a public endpoint letting anyone trigger `stopNewTraffic()`.

### Spring Boot Shutdown and Readiness

Spring Boot can transition readiness to `REFUSING_TRAFFIC` during its shutdown lifecycle. With graceful shutdown enabled, embedded Tomcat stops admitting new requests and lets active requests finish within the configured phase. Still, this state **does not propagate instantly to every proxy/EndpointSlice/LB** and does not guarantee WebSockets/SSE or long jobs finish before the deadline.

Sequence matters: mark not-ready/drain at the gateway, wait for routing propagation and in-flight drain metrics, then shut down with a grace period. Calling `System.exit(0)` or killing the process the instant the endpoint returns 503 still leaves lingering traffic hitting the node.

## 9. Kubernetes Probes: Startup, Liveness, Readiness

For an executable JAR using embedded Tomcat, Kubernetes can target `/livez` and `/readyz` enabled earlier on the **main port**:

~~~yaml
# Fragment inside Deployment.spec.template.spec; not a complete manifest.
containers:
  - name: shop
    image: registry.example.test/shop:release-2026-11-28
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /livez
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 30
    livenessProbe:
      httpGet:
        path: /livez
        port: http
      periodSeconds: 15
      timeoutSeconds: 2
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /readyz
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 2
~~~

`registry.example.test` is an image placeholder. Numbers 5/15/30 are illustrative and must be chosen from startup distributions, SLOs, and resources. Avoid setting `startupProbe` too short (causing restart loops during valid slow startups) or overly huge (leaving hung nodes unalerted for tens of minutes).

| Probe | What Kubernetes Normally Does on Repeated Failures | Meaning |
|---|---|---|
| Startup | Holds off liveness/readiness until startup succeeds; may restart if budget expires | App may need initialization time |
| Liveness | Restarts container after `failureThreshold` | Only for unrecoverable in-process faults |
| Readiness | Removes Pod from eligible Service traffic endpoints | Stops new traffic without restarting container |

### Watch Paths When Deploying a WAR

If a Spring Boot WAR runs at Context `/shop` in external Tomcat, the URL may be `/shop/actuator/health/readiness`, **not** `/readyz` at the server root. An external Tomcat hosting multiple WARs also has multiple readiness endpoints. Kubernetes probes must target the exact path/port of the deployed workload; test 200/503 responses in staging rather than copying embedded JAR snippets verbatim onto a WAR.

### `readiness=false` Does Not Replace Graceful Drain

- Service/Ingress takes time to propagate endpoint changes.
- Keep-alive connections/HTTP2 streams can remain open.
- Open WebSocket/TCP connections do not "hot-migrate" to another Pod.
- Sticky sessions and session stores are separate concerns.
- `terminationGracePeriodSeconds` only grants shutdown time; it does not guarantee the app stops generating side effects past the deadline.

Define **`maxUnavailable`, `maxSurge`, `PodDisruptionBudget`, `preStop`/termination, idempotency, and session affinity** together per your system's availability strategy.

## 10. Tomcat Metrics Require the MBean Registry on Embedded Servers

Spring Boot auto-configures Micrometer JVM metrics, whereas Tomcat-specific metrics come from the **Tomcat JMX/MBean registry**. On **embedded Tomcat**, that registry is normally disabled by default to save overhead. To emit `tomcat.*` metrics via auto-configuration:

~~~properties
server.tomcat.mbeanregistry.enabled=true
~~~

or:

~~~yaml
server:
  tomcat:
    mbeanregistry:
      enabled: true
~~~

Enabling this property **does not turn on remote JMX over the network**, nor open port 1099. It registers embedded Tomcat's MBeans locally inside the JVM so Micrometer's Tomcat binder can read them. Remote JMX exposure is a separate security configuration and should never be opened publicly just to scrape metrics.

### Common Tomcat Metric Families

| Micrometer-Style Meter Name | Meaning | Things to Watch |
|---|---|---|
| `tomcat.threads.busy` | Worker threads currently processing | May differ from JVM platform thread counts |
| `tomcat.threads.current` | Existing threads in the exposed executor/pool | Depends on connector and MBean name |
| `tomcat.threads.config.max` | Configured max threads when applicable | Shared Executors/virtual threads have different semantics |
| `tomcat.connections.current` | Open connections in the Connector if supported by binder | One connection does not always equal one request |
| `tomcat.connections.config.max` | Configured connection cap | Does not replace thread pool headroom |
| `tomcat.global.request` | Request counter on the request processor | Check the binder's tag set/type |
| `tomcat.global.error` | Tomcat error counter | Does not map 1:1 to business errors/HTTP 4xx |
| `tomcat.sessions.active.current` | Active `HttpSession` count of a Manager when found | Not total sessions across all WARs if each has its own registry |
| `tomcat.sessions.active.max` | Peak active sessions recorded | Not necessarily the `maxActiveSessions` hard limit |
| `tomcat.sessions.created/expired/rejected` | Cumulative session lifecycle counters | Counters reset on restart |

Names in the table reflect **common meter families**, not a guarantee every Boot/Micrometer/Tomcat release exposes every meter. For example, `tomcat.sessions.*` may be absent before a Servlet Context/Manager initializes or if the binder cannot locate a Manager; certain gauges may be absent under a virtual-thread executor.

### Specifically: `tomcat.threads.busy` Differs from `jvm.threads.live`

~~~text
JVM live platform threads    = 340
Tomcat current threads       = 200
Tomcat busy threads          = 198
DB connection pool active    = 30 / 30
CPU process                  = 35%
HTTP p99                     = 4.5 s
~~~

This hypothetical snapshot suggests request workers are blocked waiting on the DB pool or external I/O despite low CPU. Immediately raising `server.tomcat.threads.max` will likely make more requests wait. Inspect DB wait times, request queues, thread dumps, and traces first.

**Do not use JVM `ThreadMXBean` to count Java 21 virtual threads.** When using a virtual-thread executor, Micrometer needs dedicated binders/JFR/JDK-specific metrics, and `maxThreads` no longer carries the same meaning as a traditional platform thread pool.

## 11. Verifying Whether Tomcat Meters Are Actually Exported

In a lab with secured Actuator `metrics`:

~~~bash
# URLs use localhost lab; if server requires auth, pull credentials from vault.
curl --fail-with-body --silent \
  http://127.0.0.1:8080/actuator/metrics

# Example meter names; data exists only if the binder registered them.
curl --fail-with-body --silent \
  http://127.0.0.1:8080/actuator/metrics/tomcat.threads.busy

curl --fail-with-body --silent \
  http://127.0.0.1:8080/actuator/metrics/tomcat.sessions.active.current
~~~

Hypothetical response:

~~~json
{
  "name": "tomcat.threads.busy",
  "measurements": [
    {"statistic": "VALUE", "value": 7.0}
  ],
  "availableTags": [
    {"tag": "name", "values": ["http-nio-8080"]}
  ]
}
~~~

If a meter returns 404, do not jump to concluding Tomcat is not running. Check:

1. Does the Spring Boot app actually run **Tomcat**, or Jetty/Undertow/Netty?
2. Is this **embedded** Tomcat or an external standalone WAR?
3. Was `server.tomcat.mbeanregistry.enabled=true` applied to the active profile/release on embedded Tomcat?
4. Is the Actuator dependency present, `metrics` exposed, and auth permitting access?
5. Are Tomcat MBeans registered in the JVM with matching Connector/Manager?
6. Was the metric disabled/filtered via `management.metrics.enable.*` or a `MeterFilter`?
7. Are you calling the wrong port/context path/proxy route?
8. Did the Micrometer version rename or change tags on that meter?

### Actuator Metric Names Differ from Prometheus Names

In `/actuator/metrics`, Micrometer uses **dot-separated names**, such as `jvm.memory.max`. In `/actuator/prometheus`, the Prometheus registry normalizes per its conventions, typically converting dots to underscores and appending unit/counter suffixes:

~~~text
Micrometer:
  tomcat.threads.busy
  jvm.memory.used
  http.server.requests

Prometheus (illustrative, depends on version/type):
  tomcat_threads_busy_threads
  jvm_memory_used_bytes
  http_server_requests_seconds_count
  http_server_requests_seconds_sum
~~~

Never blindly convert names by replacing dots with underscores and guessing suffixes. **Inspect the actual output of `/actuator/prometheus`** before writing PromQL or alerts; Micrometer naming, base units, tags, and histogram options change across versions.

## 12. View JVM, HTTP, DB, and Tomcat Metrics Together

Non-Tomcat metrics remain vital to locating bottlenecks:

| Micrometer Group | Examples | Interpretation |
|---|---|---|
| JVM heap | `jvm.memory.used/max/committed` | Heap/non-heap totals by memory pool/area |
| JVM GC | `jvm.gc.pause`, allocation/promotion if present | Pauses/events; watch p95/p99 and post-GC live set |
| JVM threads | `jvm.threads.live/daemon/peak` | Platform threads; excludes all virtual threads |
| Process/system | `process.cpu.usage`, `system.cpu.usage`, uptime | JVM CPU and node CPU; not full cgroup throttling |
| Tomcat | `tomcat.threads.*`, `tomcat.connections.*`, `tomcat.sessions.*` | Connector/Executor and session Manager |
| HTTP server | `http.server.requests` | Route-level RPS, latency, status/outcome |
| DB pool | `jdbc.connections.active/idle/max`, `hikaricp.*` | Connection saturation and borrow/pool wait |
| Application | `application.started.time`, `application.ready.time` | Startup and readiness durations |
| Security/business | Login failures, cart errors, payment errors | Correctness beyond JVM metrics |

**No single telemetry source explains everything.** If HTTP p99 climbs and Tomcat busy threads near max while GC looks calm, check the database/external services. If active sessions grow alongside Old Gen live set, inspect session attributes/TTLs. If a container gets `OOMKilled` while `jvm.memory.used` looks modest, inspect RSS/cgroup, Metaspace, direct buffers, and native thread stacks.

### Application Metrics in Multi-WAR Tomcat

`/shop`'s Actuator exposes HTTP timers only for requests passing through `/shop`'s Spring MVC. Servlet filters/valves and sibling WARs are not necessarily recorded under that same metric. Tomcat's `GlobalRequestProcessor` metric measures at the connector level across all webapps. Avoid expecting two counters at different scopes to match byte-for-byte.

Similarly, if one Tomcat serves multiple Contexts, never sum `jvm.memory.used` across WARs—all reflect the same JVM, causing double counting.

## 13. Prometheus: Scraping, Histograms, and Dashboards

For Prometheus to scrape metrics, the app needs `micrometer-registry-prometheus` and an accessible `prometheus` endpoint on the **observability network**. Sample Prometheus config:

~~~yaml
# Excerpt from staging prometheus.yml, not a complete security config.
scrape_configs:
  - job_name: "shop-spring-boot"
    metrics_path: "/actuator/prometheus"
    scrape_interval: 15s
    static_configs:
      - targets:
          - "10.20.0.11:8080"
          - "10.20.0.12:8080"
        labels:
          service: "shop"
          environment: "staging"
~~~

IPs are examples, not a requirement to have those two addresses. When pod/container IPs are dynamic, use Kubernetes service discovery/`ServiceMonitor`/`PodMonitor` instead of static lists. When a WAR uses context path `/shop`, `metrics_path` may need to be `/shop/actuator/prometheus`; with a separate management port, target that port/path.

### Risk of Scraping Through a Public Load Balancer

If Prometheus scrapes a single load-balanced VIP and the LB rotates backends each scrape, `jvm.*`/`tomcat.*` time series bounce across JVMs and cumulative counters appear to reset unpredictably per node, corrupting charts. **Scrape each JVM/pod individually** via a secured endpoint, attach `instance`/`pod`/`release`, and block Internet access to metrics.

On a Tomcat host running multiple WARs, decide where container/JVM metrics are exported to prevent duplication. When Spring Boot apps A and B share one JVM, both may export `jvm.*`, doubling numbers in `sum()` queries. Classify metrics as **process-level** vs. **application-level**.

### Illustrative PromQL Queries

All queries below assume matching metric names/tags; check `/actuator/prometheus` before deploying.

**Requests/second per instance:**

~~~promql
sum by (instance) (
  rate(http_server_requests_seconds_count{uri!~"/actuator.*|/livez|/readyz"}[5m])
)
~~~

**HTTP 5xx ratio:**

~~~promql
100 * sum by (instance) (
  rate(http_server_requests_seconds_count{status=~"5..",uri!~"/actuator.*|/livez|/readyz"}[5m])
) / clamp_min(
  sum by (instance) (
    rate(http_server_requests_seconds_count{uri!~"/actuator.*|/livez|/readyz"}[5m])
  ),
  0.001
)
~~~

If your stack uses `outcome` rather than `status` labels like `"500"`/`"503"`, adjust to match exposed series. Denominator and numerator must cover the exact same traffic slice; both sides here exclude probes to avoid diluting user-facing API ratios. `clamp_min` prevents divide-by-zero, though low-traffic windows must be displayed as insufficient sample size rather than "100% healthy."

**Tomcat thread utilization:**

~~~promql
100 *
tomcat_threads_busy_threads
/
clamp_min(tomcat_threads_config_max_threads, 1)
~~~

Meaningful only when the connector/thread pool exposes both gauges with matching labels and platform-pool max thread semantics. When using a shared Executor or virtual threads, do not blindly alert at 90% against a Connector `maxThreads` metric that no longer controls the real executor.

**Heap usage per instance:**

~~~promql
sum by (instance) (
  jvm_memory_used_bytes{area="heap"}
)
~~~

To compute heap max percentage, verify valid pool `max` values and matching numerator/denominator scopes; some pools report `max=-1` or undefined. Never divide by a negative denominator or sum two exporters from the same JVM.

### HTTP p99 Requires Histogram Buckets

A Micrometer timer with only `_sum` and `_count` yields **mean duration**, insufficient for p99. To query:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, instance) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

actual `_bucket` histogram series must exist. To enable histograms for a defined meter, configure per your version's docs:

~~~properties
# Illustrative only; verify exact naming in your Spring Boot release.
management.metrics.distribution.percentiles-histogram.http.server.requests=true
~~~

Histograms multiply time series and scrape/storage cost. Pick buckets/SLO boundaries around latency objectives rather than enabling histograms on high-cardinality tagged meters. When calculating service-wide p99 from histograms, sum **buckets** first and then compute the quantile—never average per-pod p99s.

## 14. Minimum Tomcat/Spring Boot Dashboard

A dashboard helps on-call answer **is the server ready**, **are users impacted**, and **where is the limit**:

| Section | Charts / Values | Read Alongside to Avoid Misreading |
|---|---|---|
| Release & availability | Ready replica count, version, restarts, transition times | Rollout/drain, app failures |
| HTTP | RPS, 4xx/5xx, p50/p95/p99, inflight if present | By URI template, status, instance |
| Tomcat workers | busy/current/max, connection count, queued requests if present | DB waits, CPU, servlet async |
| Sessions | active, created, expired, rejected | Session TTL, logout, Old Gen |
| JVM | heap used/committed/max, GC pauses, threads, Metaspace | RSS/cgroup OOM, JFR/GC logs |
| Dependencies | DB active/idle/max, connection waits, outbound HTTP latency | Worker thread blocking |
| Observability health | Prometheus scrape `up`, exporter errors, gaps | Missing metrics are not zero |
| Business | Login success, cart/checkout errors, idempotency mismatches | Post-rollout correctness |

### Dashboards Should Drill Down by Node/Context

If node A's `busyThreads` hits 195/200 while B sits at 30/200, inspect sticky sessions, load balancer weights, long-lived connections/WebSockets, and app-specific traffic; an aggregate `225/400` looks fine while A is timing out. When multiple WARs share a pool, separate container metrics from per-WAR request metrics to pinpoint which Context drives load.

### Alert on SLOs, Not Just Heap %

- **Ready replicas below N-1 capacity:** service is fragile if one more node fails.
- **Readiness flapping:** a node flipping UP/DOWN repeatedly; check dependencies and probe timeouts.
- **High sustained Tomcat busy/max alongside rising HTTP p99:** suspect queues, DB pool waits, or blocking Servlets.
- **GC pause p99 rising alongside request latency:** inspect JFR/GC logs and post-GC live set.
- **HTTP 5xx, session errors, or login failures rising post-release:** canary rollback gate.
- **Rising Tomcat rejected sessions:** inspect `maxActiveSessions`, unintended session creation, capacity.
- **Prometheus scrape `up=0` while app still serves requests:** exporter/ACL/mTLS mismatch or broken management endpoint.

Thresholds and sustain durations must come from baselines/load tests rather than universal constants across all JVMs. Low CPU does not prove Tomcat has spare serving capacity if requests block on external services.

## 15. Customizing Micrometer: Meter Naming, Tags, and Sustainability

Micrometer is the metrics API; Actuator handles Boot auto-binding. Metric names/types depend on **what is measured**:

- **Gauge:** instantaneous value such as busy threads, active sessions, heap used.
- **Counter:** cumulative events since process start such as sessions created or request count; resets on restart.
- **Timer/DistributionSummary:** counts, total time/amount, and histograms depending on config.
- **Long-task timer:** measures actively running long tasks when suited to the workload.

### Business Metric Example

A service can count successfully processed orders:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderMetrics {
    private final Counter ordersSucceeded;

    public OrderMetrics(MeterRegistry registry) {
        this.ordersSucceeded = Counter.builder("shop.orders.succeeded")
                .description("Number of successful order transactions")
                .tag("source", "web")
                .register(registry);
    }

    public void recordCommittedOrder() {
        // Call ONLY AFTER confirming the transaction committed successfully.
        ordersSucceeded.increment();
    }
}
~~~

This snippet only illustrates instrumentation patterns; it **does not** provide exactly-once transactions. Incrementing the counter before DB commit makes dashboards report success even when transactions roll back. For audit guarantees, use durable business events/outbox rather than in-process counters alone.

### Controlling Cardinality

Prefer low-cardinality tags such as `service`, `instance`, `environment`, `outcome`, `method`, and templated `uri` (`/orders/{id}`). Never use:

- Session IDs, JWTs, cookies, CSRF tokens.
- User IDs/emails/personal IPs.
- Unbounded raw URL paths with millions of IDs or query parameters.
- Exception stack traces, SQL query strings.
- Per-request/per-sample changing thread names or connection IDs.

Creating a new time series per request or user triggers cardinality explosion in Prometheus, exhausting memory and degrading observability.

### Using `MeterFilter`/Observations Purposefully

To enforce tag rules or filter meters, use Micrometer `MeterFilter`/Spring Observation configuration matching your version. Be cautious when dropping meters: dashboards and alerts lose visibility rather than the app getting healthier. Align names, labels, and ownership between app teams and SREs.

## 16. Probe Traffic Also Affects Metrics

Kubelet calls liveness/readiness every few seconds, and Prometheus scrapes every 10–30 seconds. Computing RPS or errors across raw `http.server.requests` without filtering routes lets probes dominate samples on low-traffic services:

~~~text
Business requests:  10 requests/min
Readiness probes:   12 requests/min
Liveness probes:     4 requests/min
Metrics scrapes:     4 requests/min
-------------------------------
Total HTTP events:  30 requests/min
~~~

Numbers are illustrative; across many Pods and multi-layer probes/LBs, health hits can be even higher. Check whether Actuator endpoints record into `http.server.requests` in your actual version/instrumentation, then filter by route label or configure an Observation filter accordingly.

### False Alerts from Probes

When a node is draining, readiness 503 can be **intentional**; counting those 503s inside a "user-facing HTTP 5xx" alert without excluding probe routes triggers noisy rollout alerts. Conversely, never strip all 503s unconditionally, or genuine API 503 outages go unseen.

### Direct Response Check

~~~bash
# On a machine authorized to inspect private endpoints.
curl -i --max-time 3 http://127.0.0.1:8080/livez
curl -i --max-time 3 http://127.0.0.1:8080/readyz
curl -i --max-time 3 http://127.0.0.1:8080/actuator/health
~~~

Check both **HTTP status code** and response time, not just `"UP"` in the JSON body. Also test public LB paths/Host/TLS from real clients when needed, since localhost bypasses proxies, WAFs, and TLS termination.

## 17. Securing Actuator and the Management Port

Actuator exposes highly sensitive endpoints if left open:

| Endpoint | Risk |
|---|---|
| `health` with details | Leaks dependency names, internal hostnames, sensitive status |
| `info` | Can reveal version/git/build metadata if overly verbose |
| `metrics`/`prometheus` | Reveals traffic patterns, JVM sizing, backend identities |
| `env`/`configprops` | Can leak internal config despite sanitization |
| `beans`/`mappings` | Exposes class topology and application routes |
| `threaddump` | Stack traces, class names, internal addresses/requests |
| `heapdump` | Can contain passwords, session tokens, and user data |
| `loggers` | Alters log levels if writes allowed; affects volume and leakage risk |
| `shutdown` | Stops service if enabled and caller authorized |

### Exposure Is Not Authentication

Configuring:

~~~properties
management.endpoints.web.exposure.include=health,metrics,prometheus
~~~

only decides which endpoints are routed over HTTP—it **does not authenticate callers**. Production requires network ACLs/Private Services/Ingress rules, Spring Security authorization, mTLS, or a monitoring gateway. Never route `/actuator/prometheus` through a public load balancer simply so Prometheus can scrape.

When using Spring Security:

- When defining a custom `SecurityFilterChain`, explicitly secure Actuator paths rather than relying on default auto-security behavior.
- Grant a dedicated read-only monitoring role rather than giving scrapers management/admin privileges.
- Ensure `/livez`/`/readyz` stay reachable by kubelet/LB per network policy without exposing diagnostics publicly.
- Never share health probe credentials with deploy/DB admin roles.
- Consider `management.server.address` to bind a private interface when using a separate management port in supported deployments.

### Spring Boot 4 Supports Granular Access Controls

In newer Spring Boot versions supporting management endpoint access policies, you can restrict endpoints to `read-only` or `none` via `management.endpoint.<id>.access` and `management.endpoints.access.*` independently of exposure lists. When upgrading from Boot 3.x to 4.x, check changed properties and verify actual accessibility per role, port, and HTTP method.

**Never copy an "expose everything" profile from staging into production.** `heapdump`, `threaddump`, `env`, `loggers`, `mappings`, `configprops`, and `shutdown` require strict isolation, auditing, rate limits, and TLS.

### Heap Dumps Are Not Ordinary Log Data

Heap dumps can hold entire `HttpSession` attributes, credentials, user data, and tokens. If investigating an OOME via Actuator/JDK, collect dumps in restricted environments, store encrypted with strict retention, and avoid downloading over public HTTP. Never enable `heapdump` just to get extra metrics.

## 18. Graceful Shutdown and Readiness in Rolling Deployments

During a rolling deploy of a Spring Boot service embedding Tomcat, readiness steers LBs away from sending new traffic to the stopping instance, while graceful shutdown gives active requests time to complete. Spring Boot supports:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s

management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
~~~

`server.shutdown=graceful` illustrates explicit intent; in Spring Boot 3.x check your release's default, while newer Spring Boot 4.x docs note graceful shutdown is enabled by default for supported embedded web servers. `timeout-per-shutdown-phase` allocates time per shutdown phase; **it does not mean all streaming/WebSockets/long requests finish within 30 seconds**.

### Properly Ordered Deployment Sequence

~~~mermaid
sequenceDiagram
    participant Ops as Release controller
    participant LB as LB / Kubernetes Service
    participant A as Spring Boot + Tomcat A
    participant B as Spring Boot + Tomcat B
    participant U as Client

    Ops->>A: Begin drain / readiness refuses traffic
    A-->>LB: Readiness 503 or EndpointSlice terminating
    LB->>B: Pick B for new requests
    U->>A: An older request still in flight
    A-->>U: Finish request within grace window if possible
    Ops->>A: SIGTERM / stop application context
    A-->>Ops: Shutdown complete
    Ops->>A: Deploy/start new release
    A-->>LB: /readyz 200 after init
    LB->>A: Return traffic per policy
~~~

This sequence is an operational target, not a guarantee for every Ingress. EndpointSlice/health propagation delays and connection reuse can still send old traffic to the instance during draining; monitor **actual in-flight requests, timeouts, and grace periods**.

### How Do Sessions Impact Rolling Deploys?

If Spring Boot stores `HttpSession` in Tomcat's local `StandardManager`, replacing A with a new Pod loses A's sessions; node B staying up does not mean B holds A's state. Sticky sessions reduce node hopping during normal traffic, yet surviving A's termination requires Tomcat replication or an external session store (such as Spring Session) **and testing serialization compatibility** during mixed-version windows.

When two releases share a Redis/JDBC session store, R2 must read R1's data; on rollback to R1, R1 may need to read R2-written data. Never assume Actuator readiness `UP` automatically proves serialized object/auth token compatibility.

### In-Flight POSTs When a Node Is Killed

A POST may commit an order in the DB right before the LB disconnects. If the proxy retries against another node, **duplicate orders/payments** can occur. Enforce idempotency keys, unique constraints, and business deduplication; never blindly turn on retries for non-idempotent requests just to mask rollout 502/504s.

## 19. Actuator in an External Tomcat WAR: Operational Notes

A Spring Boot WAR typically extends `SpringBootServletInitializer` (per that release's WAR packaging guide), uses the Servlet API supplied by the Tomcat container, and deploys under a Context path. Actuator lives inside the WAR's Spring context rather than managing the entire Tomcat host lifecycle.

### Notable Differences

| Aspect | WAR on External Tomcat |
|---|---|
| Probe URL | E.g. `/shop/actuator/health/readiness`, must include Context |
| Main connector | Managed by standalone Tomcat `server.xml`/Executor |
| `server.tomcat.mbeanregistry.enabled` | Embedded property does not alter standalone Tomcat's MBean registry config |
| Multiple WARs | Each WAR has its own health/app metrics; shared container/JVM |
| Restart | Redeploying a WAR vs. restarting Tomcat are distinct actions |
| `server.shutdown` | Does not control external container like an embedded server |
| Tomcat JMX | MBeans may be exposed by container; control attach/exporters carefully |
| Servlet/Tomcat API | Jakarta `jakarta.servlet.*` and WAR dependencies must match container version |
| Spring Security | WAR paths/management endpoints must be secured within the Context itself |

A deployment may separate **node readiness** (the whole Tomcat host) from **application readiness** (Context `/shop`):

~~~text
Tomcat host A:
  /shop/actuator/health/readiness    -> is shop WAR ready?
  /billing/actuator/health/readiness -> is billing WAR ready?

Node-level Connector metrics:
  Catalina MBeans / monitor agent -> is Tomcat host busy, erroring, out of threads?
~~~

LBs routing `/shop` and `/billing` may use separate pools/health checks. Checking `/shop` alone never certifies `/billing` is healthy. Conversely, checking only Tomcat Manager server status can miss a WAR that failed initialization while the Engine keeps serving other routes.

### Micrometer/Tomcat Metrics in an External Container

Do not set `server.tomcat.mbeanregistry.enabled=true` in a WAR thinking that is the sole way standalone Tomcat gets MBeans. Standalone Tomcat manages its own MBean registry lifecycle and configuration; observe it with a dedicated JMX exporter/management agent alongside app-level Micrometer metrics.

When binding a WAR's meter registry to container MBeans, remember:

- Application meter registries are destroyed on WAR redeploy.
- Connector MBeans exist at the JVM/Engine level.
- ObjectNames depend on Host, Service, Connector, and app Context.
- Two WARs exporting identical container MBeans create **duplicate samples** if aggregated carelessly.
- Classloader/webapp lifecycle leaks can leave listeners/threads/metrics behind without proper cleanup.

An effective pattern is having Spring Actuator expose per-WAR HTTP/business/health metrics, while a single **per-Tomcat-JVM** JMX exporter collects Connector/session MBeans and GC/threads, joining them cleanly via controlled `instance`/`context` labels.

## 20. When a Spring Boot App Does Not Use Tomcat

Spring Boot can run with Jetty, Undertow (depending on release), or Reactor Netty (WebFlux) instead of Tomcat. Thus, seeing `spring-boot-starter-actuator` and a valid `/actuator/health` **does not prove** the app runs on Tomcat.

### Runtime Verification

- Startup logs/`ServletWebServerApplicationContext` and dependency lists reveal the embedded server provider.
- JMX `Catalina:type=ThreadPool,...`/Servlet Tomcat MBeans exist only if Tomcat actually runs and registers MBeans.
- `tomcat.*` meters are absent when using Netty/Jetty; use their corresponding metric families instead.
- Tomcat-specific `server.tomcat.*` properties do nothing on other web servers.
- Spring WebFlux can run on Reactor Netty by default even while the application layer uses Actuator.

Never diagnose "missing Tomcat busy threads" when the app is actually running the Reactor Netty event loop. Identify the runtime first before choosing metrics, tuning, and runbooks.

## 21. Four Production Diagnostic Scenarios

### Scenario A — Readiness UP Yet API Returns 504

~~~text
/readyz                           200
/actuator/health                  UP
HTTP /api/orders p99              8.0 s
Tomcat busy threads               197 / 200
Hikari active connections         30 / 30
Hikari pending connections        rising
Process CPU                       35%
~~~

Hypothesis: workers are blocking on DB or downstream calls; readiness does not verify **capacity under load**. Verification steps:

1. Correlate timestamps of rising `tomcat.threads.busy`, DB wait, and HTTP p99.
2. Inspect thread dumps/JFR/traces to pinpoint blocked stacks.
3. Check slow queries, connection leaks/long transactions, and pool max.
4. Optimize SQL/downstream calls, timeouts, and concurrency/backpressure.
5. Evaluate whether a hysteresis-protected overload/queue-saturation signal belongs in readiness; **never flip to 503 instantaneously on a 1-second spike**.

Do not multiply `maxThreads` by 5 or restart all pods merely because CPU is not high.

### Scenario B — DB Outage Triggers Continuous Pod Restarts

Someone added DB connectivity into `liveness`. During a brief database blip, liveness returned `DOWN` on every node; kubelet restarted the entire fleet, every starting pod opened fresh connections, and the DB stayed crushed.

Fix:

- Remove external DB indicators from liveness; keep liveness tied to `LivenessState`/unrecoverable internal failures.
- If DB is essential, define a readiness policy with clear alerts and fallbacks rather than stuffing DB checks into every probe.
- Use circuit breakers and reasonable connection timeouts, monitoring DB recovery.
- Test failure injection in staging to prove zero restart storms occur.

### Scenario C — `tomcat.*` Missing While `jvm.*` Works

Usually embedded Tomcat's MBean registry is disabled, metrics are not bound, or the runtime is not Tomcat. Verify:

~~~properties
server.tomcat.mbeanregistry.enabled=true
management.endpoints.web.exposure.include=health,metrics,prometheus
~~~

After restarting in the lab, inspect `/actuator/metrics` and Tomcat MBeans; if still absent, check auto-configuration, dependency versions, meter filters, security, and app context. **Never enable unauthenticated remote JMX** just to recover missing metrics.

### Scenario D — Pod `OOMKilled` While Actuator Heap Used Looks Low

Actuator's `jvm.memory.used` does not cover total process RSS/cgroup memory. Beyond heap sit Metaspace, code cache, thread stacks, direct buffers, and native allocations. If the cgroup limit hits before `-Xmx`, kubelet kills the container with `OOMKilled` even with low heap utilization.

Investigate:

- Process RSS/cgroup limit, container memory usage, and node-level memory pressure.
- Thread counts/Tomcat Connector concurrency, direct/mapped buffers, Metaspace.
- JFR/GC logs, and NMT if enabled from JVM startup and authorized.
- Memory spike timestamps relative to sessions, uploads, and deploys.

Do not call this a "heap leak" without retained object graph evidence; raising `-Xmx` when native headroom is tight makes OOMs worse.

### Scenario E — New Canary Release Healthy Yet Logins Fail

R2 boots cleanly with `/readyz=200` and normal `jvm.*`, yet requests carrying `JSESSIONID` from R1 to R2 redirect to login or return CSRF 403. Likely causes include incompatible session store formats, security contexts, signing keys, cookie paths/`SameSite`, or route suffixes.

Therefore:

- Readiness never proves **data/session compatibility**.
- Canary synthetic tests should create a **session on R1** and send that same cookie to R2.
- Alert on forced re-logins, CSRF failures, deserialization exceptions, and cart/draft mismatches.
- Never roll back blindly if R2 wrote data R1 cannot deserialize; plan compatibility gates and roll-forward paths.

## 22. Staging Exercise: Watching Probes Drive Routing

This exercise clarifies `health`, `liveness`, `readiness`, and metrics—far beyond seeing a URL return `200`.

### Preparation

- A Spring Boot app using embedded Tomcat, Actuator, and Prometheus registry on a release-supported JDK.
- A staging environment allowing restarts, a dedicated Kubernetes namespace, or a lab LB.
- `/livez` and `/readyz` on the main port and `/actuator/metrics` on a private network.
- A `HealthIndicator` like `ShopReadyHealthIndicator` controlled by an **authenticated staging-only** lifecycle coordinator/feature flag.
- Per-Pod/JVM Prometheus scraping with Grafana/dashboards or equivalent charts.
- A dummy business endpoint capable of controlled latency/load without writing real data.

### Step A — Inspect Lifecycle

1. Start the app; record when port 8080 opens and `application.ready.time`.
2. During startup, readiness is not yet UP and routes do not serve; liveness may not answer before the server binds.
3. Wait for application ready; confirm `/livez` and `/readyz` return 200.
4. Use the lab coordinator to set `shopReady=false`; confirm readiness flips to 503 while liveness stays 200.
5. Restore `shopReady=true` and watch the LB/Kubernetes restore the node into endpoints per threshold.

**Never expose an unauthenticated public HTTP endpoint that flips `shopReady=false`.** For testing, drive it via managed deployment flags or an authorized, audited internal test hook.

### Step B — Observe Tomcat MBeans

1. With embedded Tomcat `mbeanregistry.enabled=false`, list currently exported `tomcat.*` meters.
2. Enable the property in the staging profile and restart.
3. Verify `/actuator/metrics` now exposes `tomcat.threads.*` and/or `tomcat.sessions.*`.
4. Generate controlled load and test sessions; compare gauges with JMX.
5. Stop load and confirm `busyThreads` drops while sessions persist until TTL.
6. Restart the app to observe cumulative counters reset; verify PromQL `rate()` handles counter resets accurately.

### Step C — Separate Probe Success from User Errors

1. Keep `shopReady=true` and confirm `/readyz=200`.
2. Use the dummy dependency to raise a business endpoint's latency to 1–3 seconds.
3. Observe `http.server.requests` p99 and `tomcat.threads.busy`.
4. Do not flip liveness from UP to DOWN just because an endpoint slowed down; identify the root cause.
5. Add latency/dependency alerts and test under rising load.

### Step D — Isolate Management Port

1. In an **embedded lab**, set `management.server.port=9090` and app `server.port=8080`.
2. Secure 9090 and keep it off the public LB.
3. Verify `/actuator/health` on the management port and `/readyz` on the main port.
4. Simulate failure or overload on the app port and see if the management port still reports UP.
5. Document why main-port readiness matters more than management-only checks in this deployment topology.

### Step E — Rolling and Graceful Shutdown

1. Deploy two replicas with identical JAR/WAR versions and test state.
2. Replace one replica via LB/Kubernetes; watch readiness/draining and in-flight traffic.
3. Verify `terminationGracePeriodSeconds` exceeds `timeout-per-shutdown-phase` plus propagation lag.
4. Test keep-alive, idempotent POSTs, session affinity, and WebSocket reconnects if applicable.
5. Record HTTP 5xx, p99, session loss, and actual RTO.
6. Never declare "zero downtime" just because readiness passed while business requests dropped.

## 23. Runbook When Actuator/Health or Tomcat Metrics Misbehave

### 23.1. Probe Returns 404 or Times Out

1. Confirm the app **has Actuator installed** and Context deployment finished.
2. Confirm exact route: `/actuator/health/readiness`, `/readyz`, or `/shop/actuator/health/readiness`.
3. Check `management.server.port`, `server.port`, management base path, WAR Context, and Ingress path rewrites.
4. Check `management.endpoint.health.probes.enabled`, additional paths, and `HealthIndicator` groups.
5. Distinguish **404** (missing route), **401/403** (blocked by security), **503** (not ready), **connection refused**, and **timeout**.
6. If using a separate management port, test both app port and management port; never infer one from the other.
7. Check Tomcat Connector/Executor, `threadsBusy`, GC pauses, CPU throttling, and SSL/TLS/`Host` headers.

If `/readyz` stalls for seconds because the Tomcat worker pool is blocked, kubelet failing readiness is a **real HTTP-layer symptom** to fix—not a reason to disable readiness so traffic keeps hitting an overloaded node.

### 23.2. Health `UP` Yet Request Latency Violates SLO

1. Inspect business route p95/p99, excluding probe traffic from user metrics.
2. Inspect `tomcat.threads.busy/current/config.max`, keep-alive connections, and request queues if exposed.
3. Compare `jvm.gc.pause`, Old Gen live set, CPU, RSS, and cgroup throttling.
4. Inspect Hikari/`jdbc.connections.active`, DB wait times, SQL slow logs, and outbound HTTP timers.
5. Use controlled tracing/JFR/thread dumps to spot blocking/deadlocks.
6. Apply backpressure, query optimization, timeout policies, or DB-aware scaling; never raise `maxThreads` blindly.

### 23.3. Health `DOWN` from Shared Dependency Drops All Replicas

1. Identify which indicator drives readiness/liveness.
2. If **liveness** depends on a shared DB/cache/broker, change policy immediately to stop restart storms.
3. If **readiness** marks every node not-ready, determine whether the app supports degraded mode or should return controlled errors.
4. Inspect the real DB service, DNS/network/TLS/auth, and connection pools rather than assuming every JVM broke.
5. During global outages, serve clean maintenance/503 responses at the edge and escalate rather than bypassing health checks recklessly.
6. Upon recovery, admit nodes gradually into the pool, watching for connection storms and load skew.

### 23.4. Metrics Vanish After Upgrading Spring Boot

1. Review **before/after release notes** and migration guides for endpoint access, metric naming, and dependencies.
2. Check Actuator starter, Micrometer registry, and management exposure.
3. Check embedded Tomcat MBean registry and live JMX MBeans.
4. Check `management.metrics.enable.*`/`MeterFilter` and security filter chains.
5. Compare `/actuator/metrics` (Micrometer names) vs. `/actuator/prometheus` (Prometheus convention).
6. Check exporters, service discovery, scrape path, TLS/mTLS, and Prometheus `up`.
7. Update dashboards/alerts when series names change; never mistake missing metrics for a healthy system.

### 23.5. Actuator Endpoints Accessed Without Authorization

1. Isolate immediately at ingress/network policy and rotate exposed secrets/credentials if leakage is evidenced.
2. Inventory exposed endpoints, HTTP methods, auth roles, and caller origins.
3. Inspect access logs for leaked bearer/session tokens.
4. Preserve forensic/retention evidence before purging logs.
5. Tighten exposure; enforce Spring Security/mTLS/network ACLs and audits rather than merely renaming the base path.
6. Retest from untrusted networks confirming `metrics`, `heapdump`, `env`, `threaddump`, and `shutdown` reject unauthorized callers.

## 24. Safe Rollout Process for Actuator

Rolling out Actuator/Tomcat metrics to production should separate three change types:

| Change Type | Goal | Pre-Rollout Verification |
|---|---|---|
| Adding Actuator/registry | Expose health and metrics | BOM/Boot/Micrometer compatibility, CPU/memory overhead |
| Adding health groups/probes | Drive routing/restarts | Failure injection, 200/503 policy, startup/drain |
| Enabling Tomcat MBean metrics | Track connectors/sessions | Confirm real Tomcat, MBean names, right scope/process |

### Phase A — Inventory

- Record Spring Boot, Spring Framework, Micrometer, Tomcat, and JDK versions.
- Confirm executable JAR vs. external WAR; record `server.port`/management port/Context path.
- Identify existing JMX exporters/Prometheus registries to prevent double counting.
- Document current load balancer/Ingress and readiness/liveness policies.
- Identify authorized users/roles for health/metrics and exposure boundaries.

### Phase B — Testing

- Enable Actuator only in staging/isolated namespaces using reviewed config/profiles.
- Verify `/actuator/health` alongside `/livez`/`/readyz` on the main port.
- Inject dummy dependency failures; prove neither readiness nor liveness misbehaves.
- Set `server.tomcat.mbeanregistry.enabled=true` on embedded Tomcat when `tomcat.*` is needed.
- Inspect series/time units/tags, counter resets, and HTTP response histograms.
- Benchmark scrape overhead at the target scrape interval under load, not solely at idle.

### Phase C — Canary

1. Deploy one node/Pod with the new Actuator config.
2. Verify readiness routing and confirm service SLOs do not degrade.
3. Verify Prometheus scrapes each node individually rather than through a randomizing LB.
4. Cross-check Tomcat busy/session metrics against JMX or thread dumps on the canary to confirm semantics.
5. Verify dashboards, alerts, and auth/ACLs from the monitoring plane.
6. Observe across at least one planned deploy/restart or traffic spike.

### Phase D — Production and Operations

- Roll out in batches preserving N-1 capacity and rollback readiness.
- Monitor startup/ready durations, unexpected restarts, session loss, p99, and Tomcat saturation.
- Enforce least-privilege security on Actuator, secure heap/JFR dumps, and rotate credentials.
- Maintain runbooks for 404/401/403/503, missing metrics, `OOMKilled`, and `busyThreads`.
- When upgrading Boot/Micrometer, run compatibility tests for the metrics/health contract just like HTTP API tests.

## 25. Self-Check Questions

**1. Does `/actuator/health=UP` mean Tomcat has enough threads to serve HTTP?**

No. `health` aggregates configured indicators and may measure neither connector saturation, request queues, p99 latency, nor DB waits. Use `tomcat.*`, `http.server.requests`, DB metrics, and SLO dashboards.

**2. When a database experiences a brief outage, should all Pods mark liveness `DOWN`?**

Usually no. Liveness detects unrecoverable internal process failures warranting a restart; a shared database outage is not fixed by restarting every JVM. Readiness may check essential dependencies while accounting for cascading failures.

**3. Why can `/actuator/health/readiness` on port 9090 mislead?**

If 9090 runs a separate management context, it can respond while the main 8080 Connector is saturated or broken. Usually probe `/readyz` on the main port while also monitoring business routes.

**4. With `jvm.memory.used` already collected, is `tomcat.threads.busy` still needed?**

Yes. JVM memory cannot reveal request workers stalled on SQL/network blocking. `tomcat.threads.busy` identifies container saturation; read it alongside DB pools and latency.

**5. Does setting `server.tomcat.mbeanregistry.enabled=true` expose public remote JMX?**

No. It enables embedded Tomcat MBean registration locally so the binder can read them. Remote JMX requires separate configuration and strict protection.

**6. Is summing `jvm.memory.used` from two WARs on the same Tomcat accurate?**

Usually no. Both WARs can export the same underlying JVM memory usage. Scrape/aggregate per process and avoid double counting.

**7. If a readiness group containing `db` returns 503 during a shared DB failure, should `failureThreshold` be raised hugely to "hide it"?**

Never merely mask it with timeouts. Define a clear degraded-operation policy, keep liveness isolated, configure circuit breakers and alerts, and handle total dependency loss cleanly at the edge.

**8. With only `http_server_requests_seconds_sum` and `_count` in Prometheus, can exact p99 be calculated?**

No. Those give cumulative duration and count for mean/rate calculations. Distribution quantiles require histogram buckets or appropriate tracing/event data; never pass averages off as p99.

**9. If Actuator `metrics` returns 404, does that mean Tomcat is stopped?**

No. The endpoint may be unexposed, blocked by security, on a different context path/management port, or missing the binder. Check HTTP/exposure/routing first.

**10. During a rolling deployment, does readiness `UP` prove `HttpSession` survives failover?**

Not yet. Session availability and schema compatibility depend on Manager/replication/external stores, cookie affinity, serialization, and live tests. Readiness only signals traffic acceptance per configured contract.

## 26. Production Checklist: Actuator, Readiness, and Tomcat Metrics

- [ ] Confirmed the app actually runs Tomcat, not merely Spring Boot Actuator.
- [ ] Identified embedded JAR vs. external WAR, Context paths, and management ports.
- [ ] Using BOM/JDK-compatible Spring Boot/Micrometer/Tomcat dependencies.
- [ ] Exposed only required Actuator endpoints; never `include=*` publicly.
- [ ] Protected `metrics`/`prometheus`/JMX via network ACLs and proper auth/mTLS/roles.
- [ ] Never exposed `heapdump`, `threaddump`, `env`, or `shutdown` over unguarded public ingress.
- [ ] `/actuator/health` hides sensitive details from unauthorized callers.
- [ ] Liveness checks only internal recoverability, avoiding shared-DB restart storms.
- [ ] Readiness includes `readinessState` and genuinely critical indicators with tight timeouts.
- [ ] Health probes never create sessions, run migrations, or hit expensive dependencies.
- [ ] Health checks properly distinguish 200/503/401/403/404/timeouts.
- [ ] When using a separate management port, `/livez`/`/readyz` or equivalents exist on the main port.
- [ ] Kubernetes startup/liveness/readiness `failureThreshold`/`period`/`timeout` are empirically tested.
- [ ] Drain/graceful shutdown, LB routing propagation, and in-flight handling are established.
- [ ] `server.tomcat.mbeanregistry.enabled=true` applied only on embedded Tomcat when MBeans are needed.
- [ ] `tomcat.*` metrics are present with verified names/tags/units on the running app.
- [ ] Not confusing `tomcat.threads.busy` with total JVM/virtual threads.
- [ ] Session/Tomcat MBean metrics are interpreted accurately per Context/Manager/shared Executor.
- [ ] Monitoring `jvm.*`, `process.*`, `http.server.requests`, DB pools, and business metrics together.
- [ ] Prometheus scrapes each instance/pod directly, not randomly behind a public LB.
- [ ] Not double-counting JVM/container metrics across multiple WARs sharing one process.
- [ ] HTTP p95/p99 uses histogram/event data rather than means.
- [ ] Filters/labels avoid stripping error routes or causing high cardinality from session/user IDs.
- [ ] Dashboards drill down per instance, release, Context/Connector, and deployment markers.
- [ ] Alerts align with SLOs, ready replica counts, Tomcat saturation, JVM memory/GC, and upstream bottlenecks.
- [ ] Missing metrics/scrape failures trigger alerts rather than defaulting to 0.
- [ ] Staging failure injection tests startup, DB outages, GC pauses, and thread/DB pool saturation.
- [ ] Session compatibility is tested across canary/rolling/rollback, beyond readiness checks.
- [ ] Runbooks exist for 404/401/403/503, probe timeouts, `OOMKilled`, missing Tomcat metrics, and Actuator exposure.
- [ ] Recorded versioned config, artifact hashes, authorized owners, rollback steps, and references.

## Conclusion

Spring Boot Actuator supports operating Tomcat across two levels: **application serving state** and **container health/performance telemetry**. Aggregate health is not liveness, readiness is not liveness, and an `UP` endpoint on a separate management port does not prove the user-facing Connector works. In Kubernetes or behind load balancers, use readiness to control routing, liveness to catch unrecoverable process faults, startup probes for slow-starting apps, and graceful drains to protect in-flight requests.

For monitoring, **Tomcat metrics must connect properly to the MBean registry**, especially on embedded Tomcat where `server.tomcat.mbeanregistry.enabled=true` lets Micrometer collect `tomcat.*`. Alongside this, track JVM/GC, HTTP latency/errors, database pools, sessions, and business metrics; account for metric scope when multiple WARs share one JVM; and lock down Actuator endpoints from unauthorized callers. Only when **probes, metrics, logs, traces, and failover/canary tests** jointly prove SLO compliance is admitting new traffic or promoting a new instance soundly justified.

## References

- [Spring Boot 4.x — Actuator Endpoints, Health Groups, and Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot 3.5 — Actuator Endpoints and Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)
- [Spring Boot — Metrics, JVM, Tomcat, HTTP, and Prometheus](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot — Observability and Common Tags](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Spring Boot — Embedded Web Servers and Tomcat MBean Registry](https://docs.spring.io/spring-boot/4.0/how-to/webserver.html)
- [Spring Boot — Monitoring and Management over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html)
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html)
- [Spring Boot — Traditional Deployment as a WAR](https://docs.spring.io/spring-boot/how-to/deployment/traditional-deployment.html)
- [Micrometer — Apache Tomcat Metrics Instrumentation](https://docs.micrometer.io/micrometer/reference/reference/tomcat.html)
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Manager Component, Session Metrics](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Pod Lifecycle and Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
