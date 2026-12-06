# Health Checks, Readiness, and Distinguishing Them from Business APIs

A REST API can return `200 OK` on `/actuator/health` while customers are still unable to place orders. Conversely, `GET /v1/orders/non-existent` returning `404 Not Found` does not mean the instance needs to be restarted. In multi-instance systems, confusing **the application is alive**, **the application is ready to receive traffic**, and **a business operation succeeded** can cause downtime, restart loops, dropped requests, and false alerts.

This lesson belongs to the **Deployment and Operations** chapter of the `INTEGRATION_API_REST` module. We will design health checks for Java/Spring REST services; distinguish **liveness**, **readiness**, and **startup**; configure Spring Boot Actuator and Kubernetes; decide how to check dependencies; design graceful shutdown, protect endpoints, and test failure behavior. Examples connect directly to HTTP contracts, authentication, authorization, error handling, timeouts, and API testing.

After this lesson, learners can answer three independent questions:

1. **Does the process need to be restarted?** → liveness.
2. **Should this instance receive *new requests* from the load balancer?** → readiness.
3. **Can users complete specific business functions?** → business API testing/observability, SLOs, and synthetic monitoring.

## 1. A Health Check Is Not a Test of Every Feature

Suppose an Orders API cluster has three pods and a shared PostgreSQL database:

~~~mermaid
flowchart TD
    C[Client] --> LB[Gateway / Kubernetes Service]
    LB --> A[Orders pod A]
    LB --> B[Orders pod B]
    LB --> D[Orders pod C]
    A --> DB[(Shared PostgreSQL)]
    B --> DB
    D --> DB
    A --> P[(Payment service)]
    B --> P
    D --> P
    K[Kubelet probes] -. GET /livez, /readyz .-> A
    K -. GET /livez, /readyz .-> B
    K -. GET /livez, /readyz .-> D
~~~

Each health check needs a **specific operational purpose**. If a health endpoint places an order, it creates side effects while coupling pod survival to unrelated components. If every pod reports "unhealthy" because a regional Payment service outage occurred and Kubernetes continuously restarts all pods, recovery becomes even harder.

| Check type | Purpose | What failure typically triggers | What not to do |
| --- | --- | --- | --- |
| **Liveness** | Indicates whether the process can continue operating or is broken enough to require a restart | Kubelet restarts container once threshold is exceeded | Call DB, payment, DNS, or transient network dependencies |
| **Readiness** | Decides whether the pod is ready to receive traffic from the Service | Pod is temporarily removed from endpoints receiving new requests | Automatically restart pods merely because readiness failed |
| **Startup** | Gives slow-starting processes time before liveness/readiness apply | Restarts if startup threshold is never met | Extend indefinitely to mask broken startup errors |
| **Business API** | Returns the result for a valid request per the REST contract | 2xx/4xx/5xx per operation; monitoring records SLIs | Use as a probe that creates orders, deducts stock, or charges money |
| **Synthetic/functional check** | Proactively checks user journeys or dependencies | Alert/on-call, SLO evaluation, may block rollouts | Immediately equate a business error with restarting every pod |

### Three Distinct Scenarios

**Scenario A — Pod is running, essential data is not yet loaded.** The JVM and HTTP server are up, but the mandatory configuration snapshot is still loading. Liveness can be `UP`; readiness must be `OUT_OF_SERVICE`. Kubernetes keeps the pod running without sending traffic to it yet.

**Scenario B — Every business request returns 503 because Payment service has a system-wide outage.** Orders pods have not suddenly "died". If liveness also checks Payment and triggers restarts, the entire cluster can enter a restart storm. Report business errors cleanly, protect with timeouts/circuit breakers, and monitor SLOs; fail readiness only if operational policy determines the pod **truly cannot serve any essential requests**.

**Scenario C — JVM is stuck or the HTTP listener cannot answer probes.** Repeated liveness failures signal that the process may need a restart. However, a probe returning `UP` does not guarantee detection of all deadlocks or hung threads; combine with proper watchdogs, thread/heap metrics, and request-level observability.

## 2. HTTP Semantics of a Health Endpoint

An HTTP health probe should be simple, fast, side-effect-free, and return meaningful status codes. Spring Boot Actuator example:

~~~http
GET /actuator/health/liveness HTTP/1.1
Host: orders-api.internal:8080
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/vnd.spring-boot.actuator.v3+json

{"status":"UP"}
~~~

When the instance is not yet ready:

~~~http
GET /actuator/health/readiness HTTP/1.1
Host: orders-api.internal:8080
~~~

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/vnd.spring-boot.actuator.v3+json

{"status":"OUT_OF_SERVICE"}
~~~

The exact `Content-Type` may vary by content negotiation/Actuator version; what matters is the **HTTP status** and status semantics. Spring Boot maps `UP` to 200 and `DOWN` / `OUT_OF_SERVICE` to 503 by default. If you customize status mappings, retest the 200/503 HTTP behavior.

In Kubernetes, **HTTP probes succeed for status codes 200–399**. Therefore, never return a `302` redirect to a login screen as a health response: kubelet may treat it as healthy even though the health endpoint never ran. Return **200 when passing and 503 when failing**, avoiding redirects or HTML pages.

### Do Not Conflate Probe Statuses with Business HTTP Statuses

| Business API HTTP status | Example | Conclusion about liveness/readiness |
| --- | --- | --- |
| `200 OK` | GET order succeeds | One request worked; does not prove all routes are healthy |
| `201 Created` | POST order created | Resource creation finished, distinct from pod health |
| `202 Accepted` | Job accepted, running async | Does not prove workers finished or queues are empty |
| `400` / `422` | Bad JSON or validation error | Server is **enforcing the contract**, not dead |
| `401` / `403` | Caller lacks auth/permission | Security may be working properly; never treat as pod health |
| `404 Not Found` | Order ID does not exist | Unrelated to instance liveness |
| `409 Conflict` | Order state forbids update | Business conflict for current data |
| `429 Too Many Requests` | Tenant quota exceeded | Proactive protection, does not automatically mean unready |
| `503 Service Unavailable` | Downstream overloaded or service unavailable | Inspect error source, scope, and trend; not always a broken pod |

If a client calls `GET /v1/orders/123` and gets 404, **do not** mark the pod unhealthy. Conversely, a pod continuously returning 200 on `/livez` can still violate SLOs due to business 5xx errors or corrupt data. Separate metrics, tracing, logs, and synthetic tests are required.

## 3. Lifecycle: Liveness, Readiness, and Startup in Kubernetes

The three probes are not three names for the same check. They trigger **different actions**:

~~~mermaid
stateDiagram-v2
    [*] --> STARTING: container starts
    STARTING --> STARTING: startup probe fails
    STARTING --> RUNNING_NOT_READY: startup probe succeeds
    RUNNING_NOT_READY --> READY: readiness succeeds
    READY --> RUNNING_NOT_READY: readiness fails
    RUNNING_NOT_READY --> READY: readiness recovers
    READY --> RESTARTING: liveness fails past threshold
    RUNNING_NOT_READY --> RESTARTING: liveness fails past threshold
    STARTING --> RESTARTING: startup fails past threshold
    RESTARTING --> STARTING: container restarts
~~~

**Startup probe:** when configured, it protects startup: kubelet **does not run** liveness and readiness probes until the startup probe succeeds. Thus slow-initializing apps are not killed prematurely by liveness. If the startup probe fails `failureThreshold` times, the container restarts per pod policy.

**Liveness probe:** once consecutive failures reach the threshold, kubelet restarts the container. A single timeout is not enough if `failureThreshold > 1`. Liveness should check only unrecoverable failures of **the process itself**, never the broader network or business data.

**Readiness probe:** failure marks the pod **not ready**, removing it from Service traffic endpoints (propagation has delay). Readiness **never** restarts the container. Once readiness recovers, the pod returns to receiving requests.

Readiness can fail while liveness passes, and liveness can fail shortly after a prior HTTP probe passed. Probes are only **periodic snapshots**, not instantaneous consistent state across the entire system.

### 3.1. Timeline When Deploying a Pod

~~~text
t=0s     Pod starts, JVM initializes.
t=10s    HTTP listener ready; /livez returns 200.
t=10s    Startup probe passes, liveness/readiness checks begin.
t=10s    /readyz still returns 503 while config data warmup continues.
t=25s    Warmup completes, /readyz returns 200.
t=25s+   Kubelet observes readiness success and Service gradually routes to new pod.
t=...    Pod receives shutdown signal, stops taking new traffic, and drains requests.
~~~

This is an illustrative timeline; probe intervals, kubelet status updates, and load balancer propagation shift exact timings. Never use `sleep 15` to "guarantee the app is ready" instead of a real readiness signal based on actual state.

## 4. Spring Boot Actuator: Configuring Health Probes

In Spring Boot 3.x, `spring-boot-starter-actuator` is typically used alongside an HTTP server and (when needed) Spring Security to control access. Under Kubernetes or cloud platforms, Boot can auto-detect environments; for deterministic behavior in lessons and tests, enable probe endpoints explicitly:

~~~yaml
spring:
  application:
    name: orders-api
  lifecycle:
    timeout-per-shutdown-phase: 30s

server:
  port: 8080
  shutdown: graceful

management:
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
      group:
        readiness:
          include: readinessState,localBootstrap
  endpoints:
    web:
      exposure:
        include: health,info
~~~

**Meaning of each setting:**

- `management.endpoint.health.probes.enabled=true`: enables liveness/readiness groups in environments without auto-detection or during tests.
- `management.endpoint.health.probes.add-additional-paths=true`: also exposes `/livez` and `/readyz` on the **main application port** when supported by the Boot version. This matters if the management server runs on a separate port: probes on the management port could return 200 even when the real traffic port is broken.
- `management.endpoint.health.group.readiness.include=readinessState,localBootstrap`: readiness group combines Spring's state and the illustrative application indicator defined in Section 5. **If you have not created the `localBootstrap` bean, remove it from the list** to avoid configuring a health group with a missing contributor.
- `show-details: never`: prevents exposing DB paths, hostnames, or internal details in responses.
- `server.shutdown=graceful` and lifecycle timeout: gives in-flight requests a chance to finish within the allotted time, without guaranteeing every long task completes.

**Common endpoints:**

| URL | Meaning | Intended consumer |
| --- | --- | --- |
| `/actuator/health` | Aggregate status across configured health contributors | Internal monitoring; not liveness by default |
| `/actuator/health/liveness` | `livenessState` group | Kubelet/liveness probe |
| `/actuator/health/readiness` | `readinessState` group and selected indicators | Kubelet/readiness probe |
| `/livez` | Liveness on main application port when additional paths are enabled | Kubelet/startup/liveness |
| `/readyz` | Readiness on main application port when additional paths are enabled | Kubelet/readiness |

Do not treat `/actuator/health` and `/actuator/health/readiness` as equivalent: the aggregate endpoint can include Redis, DB, disk space, and other contributors, whereas readiness tracks **application readiness state**. Spring Boot by default **does not add all external health indicators into readiness**, which is usually wise to avoid cascading outages.

If using a separate management port (`management.server.port`), decide explicitly whether probes **actually verify the HTTP port handling business traffic**. Never place both liveness and readiness on a separate port and assume port 8080 is healthy. With `/livez` and `/readyz` on the main port, test them via real HTTP in the target deployment environment.

## 5. Creating a Readiness Indicator for Local Initialization

An open HTTP listener does not always mean the app can serve requests. For example, Orders API must load a **mandatory pricing rules table** into memory before accepting any order requests. A `HealthIndicator` can observe purely internal initialization state:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("localBootstrap")
public final class LocalBootstrapHealthIndicator implements HealthIndicator {
    private final AtomicBoolean initialized = new AtomicBoolean(false);

    public void markReady() {
        initialized.set(true);
    }

    public void markNotReady() {
        initialized.set(false);
    }

    @Override
    public Health health() {
        return initialized.get()
            ? Health.up().build()
            : Health.outOfService()
                .withDetail("phase", "initializing")
                .build();
    }
}
~~~

**Core rule:** a dedicated initializer service calls `markReady()` **only after** required data loads and validates cleanly. If warmup fails, stay unready, log warnings, and apply a retry/timeout strategy. The code does not magically know when initialization completes; **never** add `@PostConstruct` calling `markReady()` immediately while doing nothing.

A loader runner can look like:

~~~java
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@Component
public final class LocalBootstrapRunner {
    private static final Logger log =
        LoggerFactory.getLogger(LocalBootstrapRunner.class);
    private final LocalBootstrapHealthIndicator health;
    private final LocalRulesLoader loader;

    public LocalBootstrapRunner(
            LocalBootstrapHealthIndicator health, LocalRulesLoader loader) {
        this.health = health;
        this.loader = loader;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void warmUp() {
        health.markNotReady();
        try {
            loader.loadAndValidate(); // Bounded by deadline in production.
            health.markReady();
        } catch (RuntimeException ex) {
            // Do not mark ready when required data fails validation.
            // Needs logging/alerts and an independent retry mechanism.
            log.warn("Required local rules are not ready");
        }
    }
}

interface LocalRulesLoader {
    void loadAndValidate();
}
~~~

This is an **illustrative pattern**: when `loadAndValidate()` fails, the handler catches the exception so the app stays up while `localBootstrap` continues reporting `OUT_OF_SERVICE`; add bounded logs/metrics, alerts, and an independent retry mechanism or configuration fix workflow. Never swallow errors and declare warmup complete. With `ApplicationReadyEvent`, the handler runs synchronously on Spring's event thread; if warmup takes long, move to a managed initialization stage with deadlines, cancellation, and explicit readiness state. Avoid letting HTTP endpoints process business data before local rules are valid; readiness guides normal load balancers, not internal service invariants. Never wait indefinitely on an external dependency inside an event handler.

When shutdown begins, Spring Boot updates `ReadinessState` via lifecycle events. If running a proactive drain **before** shutdown, you can publish `ReadinessState.REFUSING_TRAFFIC` via `AvailabilityChangeEvent`, ensuring the state change pairs with actually stopping new request intake. Never repurpose the indicator's `initialized` boolean as a business circuit breaker.

### 5.1. Liveness Should Reflect Only Process Health

Spring Boot's liveness group normally relies on `livenessState`. Never add checks like:

~~~text
/livez:
  - connect to PostgreSQL over the network
  - call Payment API
  - ping rate-limiter Redis
  - count queue backlog
  - query 10 business tables
~~~

If the shared DB blips, **every pod** returns 503 on liveness and restarts simultaneously; after restarting, they all hammer the struggling DB again, causing a **crash loop** and amplifying load during recovery. External failures belong in business responses, circuit breakers, and metrics/alerts; add readiness checks only when they genuinely serve traffic-routing decisions.

Do not assume Spring liveness automatically catches every thread-pool deadlock: a trivial health handler can still return 200 while a worker subsystem stops making progress. To detect hung critical workers, build watchdogs tied to real progress, avoiding never-reset timestamps or external dependencies that make liveness flap.

## 6. Deciding Whether DB, Cache, or Downstreams Belong in Readiness

There is no rule that "putting every dependency in health makes things safer". Answer instead: **If this dependency fails, should this individual pod stop taking requests, and will removing pods actually help the system?**

| Dependency/scenario | Liveness | Readiness | Other observability/controls |
| --- | --- | --- | --- |
| Mandatory local rules not yet loaded | No need to affect | Can be `OUT_OF_SERVICE` | Warmup retries, startup metrics |
| Shared DB regional outage | **Never** call DB | Usually **do not automatically** unready every pod; decide per policy | Business 503, circuit breaker, DB alerts/SLOs |
| Pod-local DB/state corrupted unrecoverably | Liveness only if restart recovers | Can remove pod | Alert/repair, data protection |
| Optional Redis cache unavailable | No | Usually stay ready if valid fallback exists | Cache hit ratio, DB load, timeouts |
| Payment service overloaded | No | Do not automatically unready all of Orders | Contract 503/4xx, timeout/retry budgets |
| Worker queue backed up | No | Depends on **which request types** the pod can still handle | Queue age, concurrency, 429/503/admission control |
| Pod actively draining/shutting down | No restart needed | **Not ready** | Graceful shutdown, drain in-flight |
| Pod-specific mandatory secret unusable | Do not ping external services | Can be unready if unable to serve | Clear config alert; never leak secret |

If **all pods** go unready at once due to a shared DB outage, the Service loses every endpoint—cutting off even cache-backed read routes. That may be intentional for an app whose sole function requires the DB, yet it must be a **deliberate policy**, not an accidental side effect of enabling every health indicator.

**Bound probe latency:** A health check making network calls that take 30 seconds can exhaust threads/pools when multiple kubelets probe concurrently. Health/readiness checks should read cached/observed state, execute side-effect-free checks, use short timeouts, and run at sensible frequencies. If external dependencies need periodic probing, run a dedicated watcher with retry/backoff and resource caps; HTTP probes merely read the **computed state snapshot**.

**Avoid flapping:** If readiness drops whenever a queue fills for 100 ms and recovers immediately, pods bounce in and out of endpoints, slamming remaining pods. Use hysteresis/thresholds, stabilization windows, and proper overload/admission controls. For services with starkly different read and write paths, a single pod-wide readiness bit may be too coarse; consider splitting deployments or routing policies.

## 7. Kubernetes Deployment: Three Probes and Rolling Updates

With the additional paths from Section 4, pods expose probes on **business HTTP port 8080**. Simplified Deployment example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 40
      containers:
        - name: orders-api
          image: registry.example.com/orders-api:1.0.0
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
            successThreshold: 1
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              memory: 1Gi
~~~

This is an illustrative config, **not safe defaults for every system**:

- `startupProbe` gives an illustrative failure budget of `5 s × 30 = 150 s` before restarting, aside from exact scheduling/timeout overhead. Size based on p99 startup time and failure tolerance.
- `livenessProbe` checks every 10 seconds and restarts after consecutive failures; never shrink timeouts to a few milliseconds where GC pauses or CPU contention cause false positives.
- `readinessProbe` checks every 5 seconds and removes the pod after 2 consecutive failures; on recovery, `successThreshold: 1` restores readiness after one success.
- `maxUnavailable: 0` and `maxSurge: 1` aim to preserve ready replica counts during rolling updates, though they cannot guarantee **zero downtime** if a regional DB fails, replicas lack capacity, or failures happen outside readiness.
- `terminationGracePeriodSeconds: 40` leaves headroom around Spring's `30s` graceful shutdown plus container stop overhead; size from real request/connection durations. It will not let a 10-minute async job finish within 40 seconds.

If you set `management.server.port=9090` and expose `/actuator/health/...` only on port 9090, Kubernetes probes an isolated management server while port 8080 could be hung or unbound. Probing `/livez`/`/readyz` on the application port exercises the real HTTP listener, yet still does not test every business route. When servlet context paths, reverse-proxy rewrites, or Spring Security apply, **verify the final URL** rather than guessing.

### 7.1. Readiness Must Participate in Rollouts

A sound rollout:

~~~text
Create new-version pod
  → startup probe passes
  → warmup/cache/schema compatibility completes
  → readiness passes
  → new pod enters traffic-serving endpoints
  → old-version pods scale down per rolling strategy
  → drain and stop old pods
~~~

Never mark a pod ready and only afterward load mandatory config that the first request needs. Conversely, never wait for a side-effecting synthetic order over HTTP just to report ready. When schema migrations require deployment ordering, verify version compatibility deliberately and run separate migration jobs/rollout plans; probes do not replace migration workflows.

## 8. Graceful Shutdown and In-Flight Traffic

Deleting or scaling down a pod does not stop all clients from sending requests instantaneously. Kubernetes updates EndpointSlices/Services asynchronously, and ingress/load balancers or persistent connections can keep sending requests briefly. Order shutdown properly:

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant S as Spring app
    participant LB as Service/Gateway
    participant C as Client
    O->>S: Pod termination / SIGTERM
    S->>S: Transition readiness to REFUSING_TRAFFIC
    O->>LB: Endpoint terminating, pull from routing
    C->>LB: Request during transition window
    LB-->>S: May still route via existing connections
    S->>S: Stop accepting new work, drain in-flight
    S-->>C: Return result or controlled error
    S-->>O: Process exits within grace period
~~~

**Essential considerations:**

1. **Readiness is a routing signal, not an instant firewall.** Some requests still arrive while endpoint updates propagate. The application must handle new arrivals intentionally during draining; clients still need safe retries and deadlines.
2. **Graceful HTTP shutdown** gives in-flight requests a chance to finish. Measure p99 request duration, WebSocket/streaming behavior, and drain time; Spring's shutdown timeout cannot exceed the orchestrator's grace budget if you expect it to finish cleanly.
3. **Background consumers** must stop pulling new messages, commit/ack finished work, and leave unfinished jobs safely retryable/idempotent on restart. Never rely on a pod staying alive forever to finish a queue.
4. If using a **`preStop` hook** to give load balancers time to remove endpoints, remember the hook **consumes `terminationGracePeriodSeconds`**. Never copy `sleep 30` without measuring propagation, drain times, and total budget.
5. Client retries on resource-creating POSTs need `Idempotency-Key`/idempotency contracts; a request severed during shutdown may already have caused server side effects.

Under real traffic, measure reset requests during rollouts, `503/504` during draining, open connection counts, retried jobs, elapsed time from readiness-false until zero new requests arrive, and post-retry success rates. Never declare zero-downtime merely because `kubectl rollout status` reported success.

## 9. Security, Networking, and Cost of Health Endpoints

Health checks normally do not require a bearer token on every kubelet call, yet that does **not** mean exposing them to the Internet. Recommended policies:

- Allow only **internal** kubelet/monitoring access to probe paths via network policies, service bindings, ingress rules, or a dedicated management port where appropriate.
- Expose only coarse status (`UP`, `OUT_OF_SERVICE`); never leak DB hostnames, usernames, internal URLs, credentials, exception stack traces, memory dumps, or environment configs.
- Sensitive Actuator endpoints like `env`, `heapdump`, `beans`, `configprops`, and `loggers` must never be publicly exposed just to enable health checks. Enforce exposure allowlists and proper security.
- If Spring Security rejects `/readyz` with 401/403, Kubernetes treats readiness as failed. Configure explicit rules for internal health paths; **never disable authentication for the whole API** to fix probes.
- If the API uses CORS, remember kubelets are not browsers bound by Same-Origin Policy/CORS. Never enable wildcard CORS or credentials just so kubelet can call health endpoints.
- Never let health probes expose personal data, mutate state, or call metered APIs. GET probes must have zero business side effects.
- Avoid health checks requiring fresh JWTs, token refreshes, or calling an identity provider on every probe; an IdP outage must not restart every pod.

Kubelet probes run periodically on **every pod**. A probe calling 5 dependencies with heavy queries every 5 seconds across thousands of pods becomes significant load. Use short deadlines, minimal payloads, and never hold locks shared with business requests.

### Common Misconfigurations

| Anti-pattern | Why it is dangerous | Replacement |
| --- | --- | --- |
| Using `GET /v1/orders/1` for liveness | Order 1 might not exist; requires auth/DB | Dedicated `/livez`, no business resources |
| Using `POST /v1/orders` for readiness | Causes side effects, pollutes data, risks duplicates | Side-effect-free local readiness indicator |
| Readiness returns 200 as soon as socket opens | Early requests hit uninitialized config/cache | Track real bootstrap, return 503 until ready |
| Liveness pings shared DB | Cluster-wide restarts when DB blips | Check local process only; track DB via metrics/alerts or deliberate readiness |
| Readiness calls 10 downstreams sequentially | Timeouts, false negatives, cascading load | Local snapshot or tightly budgeted narrow check |
| Probing management port while app port is broken | False healthy | Enable additional paths on main app port |
| 302 redirect to login treated as healthy | Kubelet accepts 3xx | Return 200/503 directly, restrict internal access |
| Returning 200 with JSON `{"status":"DOWN"}` | Kubelet checks HTTP status only | Map `DOWN/OUT_OF_SERVICE` to 503 |
| Marking all pods unready for optional Redis outage | Drops pods that could still serve | Fallback/circuit breaker, monitor cache separately |
| Health leaks stack traces/DB hostnames | Infrastructure disclosure | Hide details, log internally with RBAC |
| Treating readiness = order completion | Confuses availability with business outcomes | Use business APIs + status resources/SLOs |

## 10. Testing Probes Across Lifecycle States

Testing only that `GET /actuator/health` returns 200 in normal operation is insufficient. Test **startup, failures, recovery, shutdown, and Kubernetes routing**:

| Test case | How to trigger | Expectation |
| --- | --- | --- |
| Initial boot | Listener up, warmup still running | `/livez` may be 200; `/readyz` 503 until warmup finishes |
| Warmup finishes | `localBootstrap.markReady()` after valid data | `/readyz` flips to 200 |
| Warmup fails | Loader throws / stays unready | Pod receives no traffic; alerts fire with recovery path |
| Shared DB flaps | Block DB connections | `/livez` stays up; readiness follows chosen policy |
| Optional Redis cache lost | Shut down Redis | Valid business fallback; pods stay up if still servable |
| Request overload | Heavy GET/POST traffic and near-full pool | Probes stay bounded; SLO/error metrics reflect strain |
| Custom indicator unready | Flip local gate false | `/readyz` 503; `/livez` remains 200 |
| Missing bean/health group config | Omit required indicator | Startup or probe fails visibly; never silently green |
| Probe URL blocked by Security | Enable default security filter | Catch 401/403, fix internal matcher |
| Pod scale-down | SIGTERM while requests are in flight | Zero data loss, graceful drain; safe client retries |
| Multi-pod rolling update | Deploy new version with slow warmup | Old pods remain ready while new pods are unready |
| Separate management port healthy, main port down | Block/disable business port | Main-port probe fails, no false healthy |
| Business API returns 404/422 | Send invalid client input | Health stays unchanged when client input is rejected |

### 10.1. Quick Checks with curl

When running the sample app locally with additional paths:

~~~bash
curl -i http://localhost:8080/livez
curl -i http://localhost:8080/readyz
curl -i http://localhost:8080/actuator/health/liveness
curl -i http://localhost:8080/actuator/health/readiness
~~~

Before the pod is ready, `/readyz` should return 503, not an HTML login page. If 404, verify Spring properties, Actuator version, context path, and port. If 401/403, check `SecurityFilterChain` or reverse proxy rules. If 200 even before warmup completes, check that the indicator is included in the readiness group and `markReady()` was not called prematurely.

### 10.2. Spring Boot Integration Test for the Readiness Group

Example using Spring Boot 3.x, Actuator, Spring Test, and the indicator from Section 5; run in a context allowing health endpoint access. This is a **scoped integration test**, not a Kubernetes test:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
    "management.endpoint.health.probes.enabled=true",
    "management.endpoint.health.group.readiness.include="
        + "readinessState,localBootstrap"
})
@AutoConfigureMockMvc
class ReadinessProbeTest {

    @Autowired MockMvc mockMvc;
    @Autowired LocalBootstrapHealthIndicator bootstrap;

    @Test
    void readinessTracksLocalBootstrapWhileLivenessStaysUp()
            throws Exception {
        try {
            bootstrap.markNotReady();
            mockMvc.perform(get("/actuator/health/readiness"))
                .andExpect(status().isServiceUnavailable());
            mockMvc.perform(get("/actuator/health/liveness"))
                .andExpect(status().isOk());

            bootstrap.markReady();
            mockMvc.perform(get("/actuator/health/readiness"))
                .andExpect(status().isOk());
        } finally {
            bootstrap.markNotReady();
        }
    }
}
~~~

This test assumes Spring `ApplicationAvailability` has liveness `CORRECT` and readiness `ACCEPTING_TRAFFIC` once the context starts. If the test context enforces Security/CSRF or Actuator routes are excluded from MockMvc, configure appropriate test principals/settings rather than disabling production security. Avoid running multiple parallel tests mutating the same singleton indicator in one context; isolate test state, use separate contexts, or reset carefully.

This test proves **readiness indicator → HTTP 503/200 mapping**, not that Service/EndpointSlices removed the pod. Real deployment tests in staging or a Kubernetes-like environment are required to verify routing, rolling updates, and termination behavior.

### 10.3. System Testing During Rollouts

In staging, send continuous simulated traffic through the Service, logging timestamps, request IDs, and statuses:

1. Start a new pod with slow warmup: verify business requests only route to it once ready.
2. Fault a specific pod: readiness-false removes only that pod while others keep serving.
3. Fault the **shared DB**: confirm whether readiness policy avoids emptying all endpoints unintentionally.
4. Scale down during long requests: inspect in-flight completion, connection resets, and idempotency retries.
5. Block `/livez` or hang a test container: verify restarts wait for full liveness failure thresholds, avoiding restart loops.
6. Close/alter port 8080 while keeping the management port open: confirm pod probes fail rather than reporting false healthy.

**Distinguish tests:** calling MockMvc directly bypasses Kubernetes; testing routes through ingress exercises the load balancer. Never claim zero downtime based solely on unit tests or seeing `READY 3/3` once in `kubectl get pods`.

## 11. Observing Probe Failures and Diagnosing Incidents

When a new deployment stops receiving traffic, narrow down in order:

~~~text
Is the Pod running?
  ├── No: image pull, crash, OOM, container config
  └── Yes:
       Does the startup probe pass?
         ├── No: port/path, startup duration, startup exception
         └── Yes:
              Does liveness pass?
                ├── No: process failure / overly sensitive probe / timeout
                └── Yes:
                     Does readiness pass?
                       ├── No: warmup, availability, indicator, security
                       └── Yes:
                            Do Service/Ingress route correctly?
                              ├── No: selector, EndpointSlice, LB/network
                              └── Yes: inspect metrics/traces/business API
~~~

**When seeing 503, identify who returned it:** kubelet/readiness endpoint, gateway with no upstream endpoints, circuit breaker, app business handler, or downstream. Each 503 has a distinct cause and remediation; cross-reference logs, distributed traces, per-hop status codes, and pod metadata.

### Metrics to Monitor

- `Ready/NotReady` pod counts per deployment, time from start to readiness, rollout duration, and restart counts.
- Probe failures/timeouts and reasons (404, 401, 503, connection refused, timeout); readiness state transitions (flapping).
- HTTP request rates, p95/p99 latencies, 5xx and 429 rates by **route template**, deploy version, and pod; keep label cardinality low.
- Connection pool saturation, thread pool queues, CPU, heap/GC, DB/network errors, downstream timeouts/circuit breakers, cache hit rates, and queue backlogs.
- Reset or retried request counts during rollouts, interrupted jobs, and actual drain durations.

Never put trace IDs, tenant IDs, bearer tokens, or business resource IDs into **dynamic metric labels**. Use governed traces/logs to debug individual requests. Probes are operational signals—they do not replace user-facing SLOs like "99.9% of valid order requests complete within 500 ms".

## 12. Pre-Production Design Checklist

| Decision | Question to answer |
| --- | --- |
| Liveness scope | Does it accidentally check shared DB/Redis/payment? Will a restart actually fix it? |
| Readiness scope | Exactly when is it safe for this pod to take new requests? Which components are mandatory *for this pod*? |
| Startup budget | How long does p99 startup/warmup take? Will the threshold hide broken configs indefinitely? |
| HTTP endpoint | Returns 200/503 directly without redirects or 401? Checks the real business HTTP port? |
| Dependency policy | Will a regional DB/cache/downstream outage make every pod unready? Is that intended? |
| Resource budget | Are checks lightweight, short-timeout, side-effect-free, and free of resonance load? |
| Security | Is internal health properly scoped? Are details hidden and sensitive Actuator endpoints off? |
| Shutdown | Tested readiness false, endpoint draining, graceful timeouts, consumer acks, and idempotency? |
| Deploy strategy | Are rolling updates, capacity, replicas, and routing propagation adequate for SLOs? |
| Tests | Tested unready boot, dependency failures, 401/404 misconfigs, scale-down, and business 4xx? |

A strong design keeps **liveness simple**, **readiness concise and semantically accurate**, and **functional monitoring deep and separate**. Packing more dependencies into liveness does not make a system safer.

## 13. Hands-On Exercises

**Exercise 1 — Classify States.** In a three-pod cluster: (a) pod A opened its HTTP listener, but mandatory local cache warmup is still running; (b) pod B runs normally, yet the shared Payment API returns 503; (c) pod C has a hung HTTP handler failing `/livez`; (d) a client requests a non-existent order ID. For each case, determine liveness, readiness, business HTTP status, and Kubernetes action, with reasoning.

**Exercise 2 — Fix a Broken Config.** A deployment's `livenessProbe` calls `GET /v1/orders/1`, requiring JWT and querying the DB, every 2 seconds with a 1-second timeout. When the DB disconnects, every pod restarts continuously. Redesign all three probes, Actuator paths, intervals/thresholds, network security, and regional DB failure monitoring.

**Exercise 3 — Write a Spring HealthIndicator.** Build a service loading mandatory pricing rules from a config file into memory with states `NOT_INITIALIZED`, `LOADING`, `READY`, and `FAILED`. Wire the indicator into readiness without affecting liveness; return 503 on initialization failure and transition to 200 on successful retry. Add tests for pre- and post-warmup states.

**Exercise 4 — Safe Rolling Update.** Each pod needs 45 seconds to warm up; the longest acceptable request takes 20 seconds; the load balancer takes a window to add/remove pods from routing. Choose `startupProbe`, `readinessProbe`, `livenessProbe`, `terminationGracePeriodSeconds`, and a rolling strategy. Design a staging test proving unready pods get no new requests and in-flight requests are not cut prematurely.

**Exercise 5 — Diagnose 503 Errors.** `/livez` returns 200, `/readyz` returns 503 while cached GETs still return 200 and order POSTs return 503 due to a shared DB disconnect. Explain when readiness should stay 503, when to split routes/pods or use fallbacks, and how to tell apart 503s from kubelet/probes, gateway, application, and downstream using metrics/traces/logs.

**Self-check hints:** (1) Incomplete local warmup → liveness can stay UP, readiness false; shared Payment outage does not justify restarts; 404 resource is a business outcome. (2) Never use business APIs or shared DB calls for liveness; use dedicated, internal, side-effect-free probes. (3) Return readiness OUT_OF_SERVICE until loading completes; readiness group includes the indicator while liveness tracks only the local process. (4) Startup budget must exceed p99 warmup, graceful period must exceed real drain duration; rolling strategies protect ready counts yet still need routing tests. (5) Probes do not replace business monitoring; readiness should reflect pod serving ability under deliberate policy to prevent cascading outages.
