# Liveness, Readiness, and Startup Time

An Apache Tomcat instance can be **running** with its HTTP port open while the Java web application inside is still **unready to handle real requests**. Conversely, when a database slows down for tens of seconds, the app may temporarily fail certain operations while the Tomcat process remains healthy and **should not be restarted**. Conflating those two scenarios turns minor glitches into restart storms or strips the service of every usable backend.

In **service and container** environments—Tomcat running under systemd, Docker, Kubernetes, or Embedded Tomcat in Spring Boot—three independent questions must be separated:

1. **Liveness:** can the process/app continue operating, or is it stuck in an unrecoverable state requiring a restart?
2. **Readiness:** should the load balancer route new business traffic to this instance **right now**?
3. **Startup:** has the instance completed its initialization phase so continuous monitoring probes can operate normally?

This lesson focuses on designing semantically accurate health endpoints, sizing timeouts and thresholds from measured startup times, writing Kubernetes probe configs for standalone Tomcat or Spring Boot, and troubleshooting production failures such as `CrashLoopBackOff`, readiness flapping, probe 404/401s, database outages, and cascading restarts.

> **Operational principle:** `Running` does not mean `Ready`. Readiness failure is **not** a default reason to restart. Liveness failure is a strong signal triggering restarts, so checks must be lightweight, stable, and decoupled from fragile shared services.

## Learning Objectives

After this lesson, you will be able to:

- Explain the three probe types and their consequences in Kubernetes.
- Distinguish liveness, readiness, startup, open TCP sockets, container Running, Pod Ready, and business availability.
- Trace the startup chain **JVM → Catalina → Connector → Host/Context → Servlet → data/caches → serving traffic**.
- Write `/health/live`, `/health/ready`, and `/health/startup` endpoints in Jakarta Servlet without creating an `HttpSession`.
- Calculate and tune `periodSeconds`, `timeoutSeconds`, `failureThreshold`, `successThreshold`, and `initialDelaySeconds`.
- Use `startupProbe` to prevent liveness from killing slow-starting Tomcat processes.
- Author Kubernetes manifests for applications deployed under specific context paths.
- Use Spring Boot Actuator `liveness`/`readiness` health groups with matching versions, ports, and paths.
- Avoid calling DBs, caches, DNS, or external systems from **liveness** in ways that trigger cascading failures.
- Design readiness aligned with business serving capability, graceful draining, and rollout windows.
- Understand differences between Docker `HEALTHCHECK`, systemd restart policies, and Kubernetes probes.
- Investigate `CrashLoopBackOff`, stalled rollouts, Service 503s, probe timeouts, and overload.
- Test cold starts, cache warm-ups, failure injection, readiness withdrawal, and graceful shutdown in labs.

## 1. Full Lifecycle View of a Tomcat Container

~~~text
Container runtime creates container
   |
   v
JVM main() / catalina.sh run
   |
   v
Catalina bootstrap: Server -> Service -> Engine -> Host
   |
   v
Deploy /orders web application (Context, listeners, filters, servlets)
   |
   v
HTTP Connector binds port; Context may still be initializing
   |
   v
Initialize DataSource, verify schema, warm caches, startup tasks
   |
   v
Application fit for business traffic -> READY
   |
   v
Traffic via Service / Load balancer
   |
   v
SIGTERM / Pod termination / drain -> NOT READY -> stop/destroy
~~~

Exact ordering of **Connector start** relative to Context deployment, listeners, and app tasks varies by Tomcat version/embedded bootstrap and async initialization logic. This flow shows **milestones to observe**, not a guarantee that Connectors always bind before or after a given layer. Never use "port open" alone as proof that data, security, and routes are ready.

### 1.1. Distinct Signals

| Signal | What it proves | What it does not prove |
|---|---|---|
| PID/JVM exists | Process has not exited | Servlets initialized, no deadlocks |
| Container `state.running=true` | Container is running | Pod is Ready, app meets SLOs |
| Socket `:8080 LISTEN` | Connector/OS is listening on port | Context `/orders` works, DB reachable |
| TCP probe succeeds | Listener accepts TCP connections | Correct HTTP route, auth unblocked, valid business responses |
| `GET /orders/health/live` returns 204 | Liveness endpoint succeeded | Checkout, database, payments work |
| `GET /orders/health/ready` returns 204 | **Application** readiness rules pass | Entire Internet path, LB/DNS are healthy |
| Pod condition `Ready=True` | Kubelet marks Pod eligible per probes/gates | All client calls succeed without ingress policy blocks |

A good health endpoint is **a strictly scoped contract**. Never promise "every feature is healthy" with a single HTTP 200.

## 2. Three Probe Types: Kubernetes Behavior

Kubelet periodically runs probes via HTTP, TCP, exec, or gRPC as configured. Each probe type serves a different purpose and triggers different actions.

| Probe | Question | When failing past threshold | When does it run? |
|---|---|---|---|
| **`startupProbe`** | Has startup succeeded yet? | Kubelet stops/restarts container per Pod policy | Only during startup until first success |
| **`livenessProbe`** | Is the container still alive/recoverable? | Kubelet restarts container per policy | Periodically **after `startupProbe` succeeds** (if defined) |
| **`readinessProbe`** | Should it receive new traffic right now? | Pod marked unready, normally removed from Service traffic | Periodically **after `startupProbe` succeeds** (if defined); runs throughout lifecycle |

**Key rule:** `startupProbe` **gates both liveness and readiness** until startup succeeds. Without `startupProbe`, readiness and liveness run independently: readiness failing **does not** stop liveness from checking or restarting the container.

~~~text
Pod starts
  |
  +--> startupProbe configured?
          |
          +-- YES --> run startupProbe until it passes
          |             | succeeds
          |             v
          |        periodic liveness + readiness
          |
          +-- NO --> independent liveness + readiness schedules

readiness FAIL --> stop/reduce Service routing, NEVER restart solely on readiness
liveness FAIL  --> restart container after threshold
startup FAIL   --> restart if incomplete within startup budget
~~~

### 2.1. When Complex livenessProbes Are Unnecessary

If the app reliably **exits with a non-zero status** on fatal errors, kubelet already restarts it per `restartPolicy` (`Always` in standard Deployments). Adding dependency-heavy liveness checks creates more risk than value. Add meaningful liveness checks only when they detect unrecoverable hangs where restarting actually restores service.

### 2.2. Readiness Does Not Heal Backends

When readiness fails, Kubernetes sets Pod `Ready=False` and Service EndpointSlice updates endpoint readiness to exclude the Pod from normal traffic. **Kubelet does not fix queries, restart the DB, or heal business logic.** If every Pod sees the DB down and flips NotReady simultaneously, the Service loses all endpoints—even though every JVM is perfectly healthy.

### 2.3. Default Behavior Without Probes

Kubernetes does not mandate all three probes. Without a `readinessProbe`, container started status normally makes the Pod eligible unless readiness gates intervene—which **does not guarantee** warm-up finished. Without a `livenessProbe`, kubelet performs no custom HTTP liveness checks yet still detects process exits and container failures.

## 3. Startup Time: What to Measure to Set Thresholds?

**Startup duration** needs clear start and end markers. Easily conflated milestones:

1. **Image pull/container creation:** depends on registry, disk/network; precedes app JVM.
2. **JVM process start:** begins when the Java PID executes.
3. **Tomcat initialized:** Catalina server/container components initialized.
4. **HTTP listener ready:** port bound, though Contexts/initializers may still run.
5. **Application live:** able to pass liveness checks.
6. **Application ready:** fit to handle business traffic.
7. **First useful request latency:** may be slower due to JIT, lazy beans, caches, and DB pool warm-up.

`startupProbe` typically checks whether **initialization progressed far enough** for ongoing probes to evaluate cleanly. Readiness may remain false afterward if warm-up is still underway. Simple apps may reuse the same endpoint for startup and liveness, yet **never** assume startup = readiness = liveness universally.

### 3.1. Why Cold Starts Are Slower Than Warm Starts

- JVM classloading, bytecode verification, JIT compilation, and CDS/lazy loading.
- Tomcat scanning `WEB-INF/lib`, `web.xml`/annotations/`ServletContainerInitializer`s per config.
- Spring application context, dependency injection, and auto-configuration.
- JDBC pool initialization, DNS lookups, and TLS handshakes to peers.
- Schema checks, validation, migrations, or config loading.
- Fetching initial caches/indexes/reference data from DB/object storage.
- CPU quota/throttling when multiple Pods start simultaneously.
- Secret/config mounts, networking, or sidecars not yet ready.
- Rolling deployments triggering DB connection and downstream request spikes.

Never set startup budgets solely from **warm-cache laptop runs**. Measure fresh cold starts in production-like environments with realistic CPU/memory caps and dependency latencies.

### 3.2. Milestones to Log/Trace

~~~text
T0  JVM main entered
T1  Catalina/Tomcat init start
T2  Context /orders deployed and Servlet init complete
T3  Connector listening, health endpoint callable
T4  Essential startup tasks finished
T5  readiness success
T6  First business request within latency SLO
~~~

Measure `T5 - T0` across p50/p95/p99 per Pod group/version/instance type. Also measure `T3 - T0`, since HTTP probes cannot answer before the Connector opens, and `T6 - T5` to catch "readiness green yet first user request stalls".

## 4. Probe Mechanisms: HTTP, TCP, exec, gRPC

| Mechanism | Checks | Best for | Risks / notes |
|---|---|---|---|
| HTTP GET | Status from endpoint on port | Tomcat/Boot health endpoints with clear semantics | Wrong path/context/auth/Host/scheme; HTTP server overload |
| TCP socket | Port accepts TCP connections | Non-HTTP TCP services, crude smoke checks | Open port doesn't prove Servlets work |
| `exec` | Command run **inside container** returns exit 0 | Internal checks or when network probes aren't feasible | Spawns processes/CPU overhead; requires shell/tools and permissions |
| gRPC | gRPC Health Checking Protocol on service/port | Native gRPC services | Not directly applicable to HTTP Servlet APIs |

For Kubernetes HTTP probes, status codes **200 up to 399** count as success per current docs; **4xx/5xx** fail. Thus a **302 redirect to a login page** can falsely register as healthy: health endpoints should return **204 No Content** or a brief 200 directly without redirects or browser login flows.

### 4.1. Using the Right Network Namespace

Kubelet sends HTTP GET to the **Pod IP** on the specified port (unless using specialized host setups). If Tomcat binds only `127.0.0.1` inside the Pod, node-to-Pod-IP probes fail even when `curl localhost` works inside the container. In Kubernetes, bind backend ports on the appropriate interface (e.g. `0.0.0.0`) and restrict access via Services, NetworkPolicies, firewalls, and auth; never use `0.0.0.0` as a client destination address.

### 4.2. Health Checks Must Be Lightweight

A probe request must never:

- Create new `JSESSIONID` sessions, run heavy login/CSRF filters, or emit large cookies.
- Scan hundreds of DB rows, run schema migrations, or collect full thread dumps.
- Fan out to external services with long retries.
- Return stack traces, secrets, or huge heap metrics in response bodies.
- Emit verbose INFO/DEBUG logs on every kubelet poll.

Kubelet cares about the status code, not large payloads. `204 No Content` fits Servlet health endpoints returning no body cleanly.

## 5. Liveness: What to Check and What Never to Check

Liveness should reflect **an internal instance failure that restarting can fix**: permanently deadlocked event loops/critical executors, fatal internal state corruption, stuck core background services, or self-watchdogs confirming zero forward progress.

**Never** fail liveness merely because:

- A shared DB is in maintenance or hit a network partition.
- Shared Redis/cache is briefly slow.
- Downstream payment API returns 503.
- Instance CPU spikes briefly while still recovering.
- Feature flag control plane is temporarily unreachable.
- An optional business feature is degraded.

Why? If 10 Tomcat Pods check the DB in liveness and the DB blips, **all 10 Pods restart at once**. On reboot, each Pod reopens JDBC pools, warms caches, and triggers classloading/GC—hammering the recovering DB in a **restart storm**.

### 5.1. Is a Very Lightweight Liveness Check Useful?

A health Servlet returning 204 confirms Tomcat's HTTP request path can still execute probes. It cannot catch every deadlock in business executors or DB layers. If requests share one saturated Executor, probes also queue and time out, causing restarts. Therefore:

- Tune `timeoutSeconds`/`failureThreshold` to survive brief latency spikes.
- Monitor thread pool saturation and queue waits separately.
- Keep liveness decoupled from external dependencies.
- For ultra-sensitive apps, evaluate lightweight independent watchdogs or dedicated management paths, remembering management-only ports can stay green when the main Connector stalls.

No liveness probe is both "zero false positives" and "catches every hang". Tailor it to **observed failure modes on your real system**.

## 6. Readiness: Criteria for Receiving Traffic

Readiness normally combines **application lifecycle state** with **current instance capacity**:

- Context started; essential routes and security filters ready.
- Mandatory startup initialization completed.
- Required configs/secrets loaded cleanly.
- Instance is not draining for shutdown.
- If a dependency **essential to every request** becomes completely unusable, consider flipping NotReady.
- If severe backlog/pool exhaustion prevents serving further requests, consider shedding traffic temporarily.

Be careful with external dependencies: if a shared DB breaks, marking **every Pod NotReady** leaves zero Service endpoints, breaking even cached or fallback routes. Readiness is not a clone of an "all dependencies UP" dashboard.

### 6.1. Fail-Closed vs. Graceful Degradation

| Scenario | Recommended readiness | Why? |
|---|---|---|
| Required config failed to load | Fail | Cannot process requests safely |
| Draining for rollout | Fail | Stop accepting new requests |
| Single instance corrupted/critical pool dead | Fail | Only this instance is broken |
| Shared DB completely down and all routes need DB | Decide per ingress/fallback/error contract | Dropping all Pods yields ingress 503s without fixing DB |
| Optional email service down | Pass if core works | Keep primary features available |
| Cache warming running with DB fallback | May pass after verification threshold | No need to wait for 100% cache if SLOs hold |
| Background batch task failed while HTTP routes work | Usually pass | Do not mix batch and HTTP availability |

### 6.2. Readiness Flapping

If readiness alternates 200 → 503 → 200 rapidly near a threshold, the Pod cycles in and out of Service endpoints, disrupting load balancing, session affinity, and connection reuse. Investigate root causes, measure p95 probe latency, add hysteresis/`successThreshold`, and never base readiness on millisecond-level metrics.

## 7. Standalone Tomcat: No Built-In Business Health API

Tomcat provides `Lifecycle`, JMX, and `Manager`/`Host Manager` (when deployed), yet **never expose administrative interfaces as public liveness/readiness APIs**. A servlet container can run fine while the `/orders` WAR failed to deploy or Servlet init crashed.

The right design adds **tiny health endpoints** inside the app Context itself or a managed component reflecting true app lifecycle:

~~~text
Tomcat connector :8080
   |
   +-- Context /orders
         +-- /health/startup
         +-- /health/live
         +-- /health/ready
         +-- /api/orders
~~~

Corresponding in-cluster URLs (example):

~~~text
http://<pod-ip>:8080/orders/health/startup
http://<pod-ip>:8080/orders/health/live
http://<pod-ip>:8080/orders/health/ready
~~~

If deployed at root Context `/` (empty context path), paths omit `/orders`. On Tomcat 9 with `javax.servlet.*`, adjust imports/API levels; Tomcat 10.1/11 uses `jakarta.servlet.*`.

### 7.1. Do Not Use Port 8005/Manager for Health

Standalone Tomcat may expose a configured shutdown listener, which **is not an HTTP health endpoint** and must not be exposed. `/manager/status` requires auth/roles and leaks internals; never make Manager public just for kubelet. Implement a properly scoped WAR/controller health endpoint and keep Tomcat JMX on private management channels.

## 8. Minimal Sessionless Servlet Health Example

For **Tomcat 10.1/11** with Jakarta Servlet API, create `HealthServlet.java` inside the WAR:

~~~java
package com.example.orders.health;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

@WebServlet(urlPatterns = "/health/*", loadOnStartup = 1)
public final class HealthServlet extends HttpServlet {

    // State is illustrative for a SINGLE JVM only.
    // Production should use an explicitly managed lifecycle bean/service.
    public static final class State {
        private static final AtomicBoolean STARTED = new AtomicBoolean(false);
        private static final AtomicBoolean READY = new AtomicBoolean(false);
        private static final AtomicBoolean FATAL = new AtomicBoolean(false);

        private State() {}

        public static void startupCompleted() {
            STARTED.set(true);
        }

        public static void acceptTraffic() {
            if (STARTED.get() && !FATAL.get()) {
                READY.set(true);
            }
        }

        public static void beginDrain() {
            READY.set(false);
        }

        public static void fatalFailure() {
            READY.set(false);
            FATAL.set(true);
        }
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        final String path = request.getPathInfo();
        final boolean ok;

        if ("/startup".equals(path)) {
            ok = State.STARTED.get();
        } else if ("/live".equals(path)) {
            ok = !State.FATAL.get();
        } else if ("/ready".equals(path)) {
            ok = State.READY.get() && !State.FATAL.get();
        } else {
            response.sendError(HttpServletResponse.SC_NOT_FOUND);
            return;
        }

        response.setHeader("Cache-Control", "no-store");
        response.setStatus(ok
                ? HttpServletResponse.SC_NO_CONTENT
                : HttpServletResponse.SC_SERVICE_UNAVAILABLE);
    }
}
~~~

This illustrates **API/lifecycle mechanics**, not a full production health subsystem. `startupCompleted()` and `acceptTraffic()` must be invoked from **real bootstrap logic** once mandatory tasks complete; `beginDrain()` when preparing to refuse traffic; and `fatalFailure()` strictly on well-defined unrecoverable internal errors.

**Warning:** `@WebServlet` is scanned only when the WAR/Context enables annotation scanning. With programmatic Embedded Tomcat via `Tomcat.addContext()` without scanning, register and map the Servlet explicitly via `Tomcat.addServlet()` and `Context`. Never assume annotations work across every mode.

### 8.1. Why Avoid Creating an HttpSession?

`/health/*` never calls `request.getSession()`, reads user cookies, or allocates sessions. Still, **external Filters/frameworks** might create one anyway. Verify with `curl -i` that no `Set-Cookie: JSESSIONID` or login redirect appears. Across hundreds of replicas, probe traffic is high; creating a session per probe wastes heap and drives GC.

### 8.2. Should This Code Query the Database?

Never in **liveness**. In readiness, bounded dependency state with short deadlines and caching may be appropriate, but avoid firing `SELECT 1` plus three HTTP calls on every kubelet `GET /health/ready` if that loads a struggling DB. Run dependency checks in a background monitor and have the health endpoint **read the cached state** with designed TTL/hysteresis.

### 8.3. Real Process Liveness Is More Than a Boolean

In the snippet, `State.FATAL` defaults to false so `/health/live` returns 204 whenever Servlet threads run. That **does not** catch all deadlocks or memory leaks. Define failure modes, thresholds, status codes, and cleanup before production. If Tomcat exhausts worker threads, liveness also times out—which may signal temporary overload rather than a fatal deadlock.

## 9. Probe Timing: Period, Timeout, Thresholds, and Startup Budget

Common Kubernetes Probe fields:

| Field | Role | Key points |
|---|---|---|
| `initialDelaySeconds` | Wait before first probe | Does not guarantee the webapp is ready afterward |
| `periodSeconds` | Interval between kubelet polls | Default 10s; readiness may poll faster while NotReady |
| `timeoutSeconds` | Per-probe timeout | Default 1s; too short on CPU-throttled nodes causes false negatives |
| `failureThreshold` | Consecutive failures to mark failed | Default 3; liveness/startup failures trigger restart |
| `successThreshold` | Consecutive successes to mark healthy | Default 1; **must be 1 for liveness and startup** |
| probe `terminationGracePeriodSeconds` | Override grace when liveness/startup kills container (if supported) | Invalid on readiness; do not confuse with Pod-level grace |

Check exact fields and constraints against your **actual Kubernetes API server version**. Never adopt unsupported YAML probe fields just because Helm templated without errors.

### 9.1. Approximating startupProbe Duration

Suppose cold-start measurements in testing show:

~~~text
From JVM start until startup endpoint passes:
  p50 = 34 seconds
  p95 = 91 seconds
  p99 = 126 seconds
  valid worst-case observed = 152 seconds
~~~

Choose:

~~~yaml
startupProbe:
  httpGet:
    path: /orders/health/startup
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36
~~~

**Approximate** budget:

\[
36 \times 5\ \text{s} = 180\ \text{s}.
\]

This is a **rough budget**, not a promise kubelet kills precisely at 180s: probe scheduling, first attempt, timeouts, startup time, and node delays all apply. Budget margin for image/container startup, CPU throttling, and valid release changes; if startup regularly takes 12 minutes, optimize initialization instead of extending `startupProbe` indefinitely.

### 9.2. Why Should Liveness Be Shorter Than the Startup Budget?

When valid cold starts take 150 seconds, raising liveness failure budget to 150 seconds **for the entire lifetime** delays detecting real hangs. With `startupProbe`, once the app starts, liveness uses a tighter window to detect real deadlocks:

~~~yaml
livenessProbe:
  httpGet:
    path: /orders/health/live
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

Three consecutive checks prevent restarting over **one** transient spike. Tune thresholds from p99 probe latency history and failure modes rather than treating `3` as universal law.

### 9.3. Setting Readiness successThreshold to Dampen Flaps

~~~yaml
readinessProbe:
  httpGet:
    path: /orders/health/ready
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 2
~~~

Here, two consecutive passes are required to turn ready again **after failing**. That dampens rapid oscillation near thresholds while slightly lengthening traffic recovery; measure before/after in canary.

## 10. Reference Kubernetes Manifest for Tomcat WAR /orders

Assuming a valid image, Tomcat listening on `0.0.0.0:8080`, the WAR deployed at Context `/orders`, and **all three health endpoints implemented**. This is a **lab manifest**, not deploy-ready production config:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: tomcat-orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: tomcat-orders
  template:
    metadata:
      labels:
        app: tomcat-orders
    spec:
      terminationGracePeriodSeconds: 50
      containers:
        - name: tomcat
          image: registry.example.invalid/tomcat-orders:REPLACE_WITH_APPROVED_TAG
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 384Mi
            limits:
              cpu: "1"
              memory: 768Mi
          startupProbe:
            httpGet:
              path: /orders/health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          livenessProbe:
            httpGet:
              path: /orders/health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /orders/health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
---
apiVersion: v1
kind: Service
metadata:
  name: tomcat-orders
spec:
  selector:
    app: tomcat-orders
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

**Must replace** image, CPU/memory budgets, paths/ports, and thresholds with verified values. `registry.example.invalid` is a placeholder, not a pullable registry. If deploying `ROOT.war` or `Context path=""`, strip `/orders` from probe paths. `containerPort: 8080` **does not** alter Tomcat's internal Connector port.

### 10.1. Expected Progression of the Manifest

~~~text
Pod container started
  |
  +--> startupProbe /orders/health/startup -> 503 / connection refused
  |        (liveness and readiness do not run yet)
  |
  +--> startup complete -> startupProbe 204
  |
  +--> liveness /orders/health/live -> 204
  |
  +--> readiness /orders/health/ready -> 503 if still warming/draining
  |        Pod Ready=False, Service excludes from normal routing
  |
  +--> readiness -> 204, reaches successThreshold
           Pod Ready=True per other Pod conditions
           Service can route requests
~~~

Transitions are not instantaneous: controllers/EndpointSlices/LBs have propagation delays, clients keep persistent connections, and readiness gates/sidecars affect Pod Ready. **Never** assume failing readiness immediately stops **every** incoming request.

### 10.2. Note That Readiness May Poll Faster Than Period

Kubernetes may poll readiness probes more frequently than `periodSeconds` while a container is unready to speed recovery. Never treat `replicas / periodSeconds` as a **strict upper bound** on health traffic. If the endpoint touches a DB, add rate limiting/caching and measure real kubelet/ingress/monitoring call rates.

### 10.3. Resource Values Here Are Not Default Recommendations

`cpu: 1` and `memory: 768Mi` illustrate container quotas; WAR apps carry their own heap, metaspace, direct buffers, thread stacks, and startup memory peaks. If the memory limit is too tight, the JVM gets OOMKilled before `startupProbe` passes. Raising `failureThreshold` never cures insufficient memory; profile peak RSS/heap/GC and CPU throttling during warm-up.

## 11. Probe Paths Must Match the Real Context, Host, and Port

An HTTP request to Tomcat traverses three layers:

~~~text
PodIP:8080              -> Connector
/orders                 -> Servlet Context path
/health/ready           -> Servlet mapping inside Context
~~~

If a reverse proxy rewrites `/api` to `/orders` for users, **kubelet normally connects straight to the Pod IP**, bypassing the public proxy. Health probe paths must match the **backend URL**, not necessarily the public URL. Account for `spring.mvc.servlet.path`, Manager apps, virtual hosts, and dedicated ports across all layers.

### 11.1. Common Path Mistakes

| Declared probe path | Actual backend | Possible outcome |
|---|---|---|
| `/health/ready` | WAR sits at `/orders` | 404; Pod NotReady |
| `/orders/health/ready` | WAR is `ROOT.war` | 404; extra prefix |
| `/actuator/health/readiness` on main port | Actuator runs on separate management port | 404/connection refused |
| `/orders/health/live` | Security enforces login | 302/401/403; broken probe semantics |
| `/orders/health/live` over HTTP | Connector is HTTPS | TLS/protocol failure |
| `:8080` | Container binds `127.0.0.1` | Kubelet cannot connect via Pod IP |
| `Host` header mismatches Tomcat virtual Host | App lives on different Host | Context mismatch/404 |

### 11.2. HTTP 302 Can Be a False Positive

If Spring Security/a Filter redirects `/health/live` to `/login` with 302, kubelet treats 3xx as success or follows redirects under certain conditions. **That is not healthy.** Configure security so health endpoints respond 200/204 directly to **authorized probe networks**, never disabling auth across `/manager` or `/actuator/**` just to fix 401s.

## 12. Spring Boot Actuator on Embedded Tomcat

With Spring Boot and Embedded Tomcat, you usually **do not write all three health Servlets manually**. Spring Boot Actuator provides `ApplicationAvailability`, `LivenessState`, and `ReadinessState`, exposing health groups:

~~~text
/actuator/health/liveness
/actuator/health/readiness
~~~

In Kubernetes, probes may auto-enable by environment detection or explicitly via:

~~~yaml
# Example Spring Boot Servlet app (requires actuator dependency).
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

Actuator requires **`spring-boot-starter-actuator`** matching Boot's BOM plus proper exposure/security. Adding YAML without the Actuator dependency **does not** generate health endpoints.

### 12.1. Spring Boot States Across Lifecycle

| Phase | `LivenessState` | `ReadinessState` | Meaning |
|---|---|---|---|
| Initializing | `BROKEN` | `REFUSING_TRAFFIC` | Refuse business traffic; HTTP health may not listen yet |
| App context initialized, startup tasks running | `CORRECT` | `REFUSING_TRAFFIC` | Process alive, not yet ready |
| Ready | `CORRECT` | `ACCEPTING_TRAFFIC` | Safe to route traffic |
| Graceful shutdown | Usually `CORRECT` | `REFUSING_TRAFFIC` | Reject new requests, finish active ones |

This follows Boot docs; exact timing when the HTTP Connector accepts requests varies across bootstrap/shutdown. Early on, HTTP probes see `connection refused` rather than `503`—valid behavior for `startupProbe` to wait through.

### 12.2. Health Groups on the Main Server Port

With Actuator on the main port and `server.servlet.context-path=/orders`, probe URLs are normally:

~~~text
http://<pod-ip>:8080/orders/actuator/health/liveness
http://<pod-ip>:8080/orders/actuator/health/readiness
~~~

However, `management.endpoints.web.base-path` or a dedicated `management.server.port` changes the URL. Verify via requests **from the same network path as kubelet** instead of copying URLs blindly from docs.

### 12.3. Actuator on a Separate Port Can Give False Greens

Suppose main traffic uses `8080` and Actuator management uses `9001`. Port 9001 may answer probes cleanly while the main HTTP Connector/thread pool on 8080 stalls. Boot recommends considering exposing health groups on the **main server port**:

~~~yaml
management:
  server:
    port: 9001
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
~~~

Per Spring Boot docs, these groups gain default additional paths:

~~~text
/livez
/readyz
~~~

In a servlet app with Context path `/orders`, URLs on the **main app port** usually include the Context prefix:

~~~text
http://<pod-ip>:8080/orders/livez
http://<pod-ip>:8080/orders/readyz
~~~

They do not turn into `/orders/actuator/health/...` on port 8080 when using additional paths; verify the exact path before rollout if proxies/Servlet mappings add prefixes.

### 12.4. Keep Shared Dependencies Out of Liveness

Spring Boot excludes general `HealthIndicator`s like DB/cache from `liveness`/`readiness` groups by default. **Never** add all indicators to liveness to "be thorough". If a shared DB drops, every Tomcat Pod fails liveness and restarts simultaneously, amplifying an external outage.

Readiness may include a `customCheck` when mandatory for serving, provided you understand fleet-wide NotReady risk. Prefer deriving readiness from app state and monitoring DB/downstreams via dedicated alerting endpoints rather than pulling every Pod out of the Service on shared glitches.

## 13. Sample Boot Config: Startup, Readiness, and Graceful Shutdown

Illustrative `application.yml` for Spring Boot/Embedded Tomcat:

~~~yaml
server:
  port: 8080
  address: 0.0.0.0
  servlet:
    context-path: /orders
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

Matching Kubernetes probe config:

~~~yaml
startupProbe:
  httpGet:
    path: /orders/livez
    port: http
  periodSeconds: 5
  failureThreshold: 36
  timeoutSeconds: 2
livenessProbe:
  httpGet:
    path: /orders/livez
    port: http
  periodSeconds: 10
  failureThreshold: 3
  timeoutSeconds: 2
readinessProbe:
  httpGet:
    path: /orders/readyz
    port: http
  periodSeconds: 5
  failureThreshold: 2
  timeoutSeconds: 2
~~~

Using `/livez` for startup follows Spring Boot doc recommendations: HTTP probes fail until the Connector opens; once `LivenessState` reaches `CORRECT` and the endpoint responds, `startupProbe` passes. Readiness can still fail until availability transitions to `ACCEPTING_TRAFFIC`.

**Important:** Spring Boot 3.x/4.x may differ in dependency names, packages, or auto-configuration details; always verify your **specific Boot branch docs**. `spring.lifecycle.timeout-per-shutdown-phase` caps one Boot shutdown phase; it does not set Kubernetes Pod grace or guarantee ultra-long requests finish.

## 14. Standalone Tomcat on systemd: Process Restart Differs from Readiness

Standalone Tomcat on Linux may be supervised by **systemd** instead of Kubernetes. Example unit fragment:

~~~ini
[Unit]
Description=Apache Tomcat Servlet Container
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=tomcat
Group=tomcat
WorkingDirectory=/opt/tomcat
Environment=JAVA_HOME=/usr/lib/jvm/java-21
Environment=CATALINA_BASE=/var/lib/tomcat
ExecStart=/opt/tomcat/bin/catalina.sh run
Restart=on-failure
RestartSec=5
TimeoutStopSec=60

[Install]
WantedBy=multi-user.target
~~~

This is an **example for understanding ownership lifecycles**, not a copy-paste production unit: verify paths, JDK version, `CATALINA_BASE`, file/log/JDK permissions, JVM opts, systemd sandboxing, and stop behavior in your real environment. `Type=simple` tells systemd to track the process; **it does not ensure Context/DB readiness** when the unit reports active.

### 14.1. systemd Restart Policy Is Not an HTTP Liveness Check

`Restart=on-failure` restarts if the process exits with a failure; it cannot detect `/orders/health/ready` returning 503 or a Servlet deadlock while the JVM stays alive. For systemd watchdog/`Type=notify`, the app must implement `sd_notify` sending `READY=1`/heartbeats per protocol; setting `Type=notify` without a notifier stalls startup or fails health.

### 14.2. Services Behind Nginx/HAProxy

Outside Kubernetes, load balancers should still run **HTTP readiness checks** against a business-neutral URL like `GET /orders/health/ready` and pull failing backends from rotation. Understand LB check intervals, failure thresholds, keep-alive/WebSocket draining, and upstream update lag. Liveness/restarts belong to a separate supervisor; never equate LB probes with systemd restarts.

## 15. Docker HEALTHCHECK vs. Kubernetes Probes

A Dockerfile can declare a health check:

~~~dockerfile
# Fragment added to a lab Dockerfile that already includes Java/Tomcat and curl.
# Only works if the image contains /bin/sh and curl.
HEALTHCHECK --interval=15s --timeout=3s --start-period=120s --retries=3 \
  CMD curl --fail --silent --show-error \
      http://127.0.0.1:8080/orders/health/ready || exit 1
~~~

Docker `HEALTHCHECK` reports `healthy`/`unhealthy` status per Docker semantics, yet **Docker Engine does not automatically restart containers merely for turning unhealthy** in standard standalone modes. Restart policies react to process exits. Docker Compose, Swarm, Kubernetes, or cloud platforms enforce their own rules.

### 15.1. Why Doesn't Docker HEALTHCHECK Replace Kubernetes startupProbe?

Kubelet drives Pod actions from `startupProbe`/`livenessProbe`/`readinessProbe` in the Pod spec, ignoring Dockerfile `HEALTHCHECK`. Docker `--start-period` follows different semantics and **does not map 1:1** to Kubernetes `failureThreshold`/`periodSeconds`. Translate health logic to explicit failure modes when moving from Compose to Kubernetes.

### 15.2. Avoid Installing curl Just for Health Checks

Minimal production images, especially distroless ones, omit shells and `curl`. In Kubernetes, kubelet HTTP GET probes **do not need `curl` inside the image**. Avoid expanding attack surface with admin tools just to run a health command; prefer external HTTP probes when appropriate.

## 16. Graceful Shutdown: Readiness, EndpointSlice, and SIGTERM

During rolling updates or scale-downs, a Pod enters **Terminating**. Kubernetes updates the EndpointSlice with `ready=false` on terminating endpoints so load balancers stop sending normal traffic. Simultaneously, kubelet invokes `preStop` (if present) then sends TERM; **the grace period clock starts before `preStop` executes**.

~~~text
kubectl rollout / Pod deletion / scale down
       |
       v
Pod termination started
       |--> EndpointSlice terminating / ready=false (asynchronous propagation)
       |--> kubelet runs preStop if declared
       |
       v
SIGTERM to JVM (PID 1 in container)
       |
       v
Tomcat/Boot graceful shutdown
       |--> stop accepting new business traffic
       |--> complete/close in-flight work within time budget
       |--> clean up JDBC pool, threads, sessions, logs
       |
       v
JVM exits
       |
       +--> if grace exceeded: runtime may send SIGKILL
~~~

`readinessProbe` failing due to app drain can also remove an instance from traffic when proactively stopping intake. During Pod deletion, EndpointSlice termination conditions **already take effect** without waiting for a readiness probe cycle. Still, endpoint removal never guarantees all ingresses/keep-alive clients immediately stop sending requests.

### 16.1. Bounded preStop Without Abusing Sleep

Illustrative example if the platform needs a small propagation buffer:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: tomcat
      image: registry.example.invalid/tomcat-orders:REPLACE
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
~~~

To use this, the image **must contain** `/bin/sh` and `sleep`. `sleep 5` merely buys time for routing updates; **it does not tell the app to flip NotReady or stop intake**. You can substitute a secured hook that initiates drain and waits. Never use unmeasured long sleeps: they **eat into `terminationGracePeriodSeconds`**.

### 16.2. Calculating Total Shutdown Time

Hypothetical budget:

~~~text
preStop/drain propagation:          5 seconds
Tomcat graceful wait requests:     30 seconds
Cleanup/log flush/DB pools:        10 seconds
Safety margin:                     10 seconds
-------------------------------------------
terminationGracePeriodSeconds >=   55 seconds (estimated)
~~~

Stages are not purely sequential; this provides a practical budgeting guide. If a request runs 120 seconds under a 60-second Pod grace, it risks truncation. Align timeouts, retry/idempotency contracts, and session stores rather than raising Pod grace endlessly.

### 16.3. PreStop Does Not Replace Handling SIGTERM

PreStop can fail or be skipped in some incidents, or the process can get `SIGKILL` from OOM or node failure. Applications must:

- Avoid non-idempotent work in shutdown hooks.
- Never keep committed transaction data only in session RAM.
- Return pooled DB connections, close executors, and drain streams/WebSockets properly.
- Log shutdown milestones for postmortems.
- Size supervisor/termination budgets to complete reasonable work.

## 17. Startup Time: Optimize Before Increasing failureThreshold

If p99 startup jumps from 50s to 150s after a release, bumping `startupProbe` from 180s to 360s avoids immediate restarts without **fixing the slowdown**. Pinpoint the slow stage:

| Slow stage | Observations | Mitigation |
|---|---|---|
| Container image pull | Long Pod `Pending`/`ContainerCreating` | Registry speed, image size, layer caching, pull policy |
| JVM/Tomcat bootstrap | High CPU, classloading/JIT, thread dumps | Profile startup, trim dependencies, CPU requests/limits |
| WAR/Context deployment | Annotation/JAR scanning, SCI/Servlet init | Control libs/scanning, trim unneeded initializers |
| Spring context init | Bean graph, auto-configuration, eager tasks | Startup tracing, bound network calls |
| DB pool creation | Slow connection opens, DB connection caps | Fleet connection budget, staggered warm-up |
| Schema migration | Long locks/migrations, concurrent replica runs | Dedicated migration job, locking/coordination and rollout |
| Cache warm-up | Heavy DB/Redis/object storage reads | Batching, preload policies, progressive readiness |
| Insufficient CPU/RAM | CPU throttling, GC/heap, `OOMKilled` | Right-size resources and JVM heap/native budgets |
| External dependency | DNS timeouts, prolonged TLS/retries | Finite timeouts, backoff, offline/degraded startup support |

### 17.1. Annotation/JAR Scanning: Optimize Under Control

Tomcat scans libraries for Servlet annotations/SCIs when deploying WARs; `JarScanner`/`JarScanFilter` can trim this. **Never disable scanning wholesale** just to boot faster: you can break `ServletContainerInitializer`, WebSockets, or framework discovery, leaving an app "started" with broken routes. Profile slow libraries, filter verified allow/skip lists, and test WAR startup plus routes.

### 17.2. Lazy Init and False Readiness

Spring lazy bean initialization or lazy load-on-first-request Servlets speed up reaching HTTP 200 by shifting initialization costs onto the **first user request**. If readiness passes before mandatory handlers are warm, canary p95/p99 suffers. Use lazy init only alongside reliable warm-ups, timeouts, and first-request latency tests; measure `time-to-first-useful-response`, not just JVM uptime.

### 17.3. Startup Tasks and DB Migrations

Running database migrations on **every Pod startup** during concurrent rollouts triggers lock contention and DDL conflicts. Across multiple Tomcat replicas, run a coordinated pre-rollout migration Job or backward-compatible locked migration strategy. `startupProbe` does not coordinate migrations; raising `failureThreshold` never makes concurrent DDL safe.

## 18. Do Not Cram All Dependency Health Checks Into Liveness

Wrong pattern:

~~~text
liveness = Tomcat alive
           AND database SELECT 1
           AND Redis PING
           AND payment API HTTP 200
           AND object storage reachable
~~~

Suppose the shared DB drops for 40 seconds. Liveness fails everywhere, kubelet restarts all instances simultaneously, and startup connection storms prevent the DB from recovering:

~~~text
Shared DB outage
     |
     +--> all Tomcat liveness FAIL
             |
             +--> all Pods restarted
                     |
                     +--> connection storm / cache warm-up
                             |
                             +--> DB recovers even slower
                                     |
                                     +--> repeat...
~~~

Better approach:

- **Liveness:** process/app makes internal progress; independent of shared DBs.
- **Readiness:** reflects ability to serve current traffic per contract, considering truly essential dependencies.
- **Dedicated dependency health/metrics:** alert on DB/cache/payment issues outside orchestrator restarts.
- **Bulkheads/timeouts/circuit breakers:** keep a hanging downstream from exhausting Servlet threads.
- **Business fallback:** if degraded features still return valid responses, keep serving instead of pulling the app from the Service over an optional dependency.

### 18.1. Be Careful with "DB-Dependent Readiness"

If every route requires the DB and the DB is down, flipping all Pods NotReady fits certain fail-closed SLOs. Understand the consequence: the Service has zero healthy endpoints and ingress returns 503 instead of app-specific fallback responses. If cached routes like catalog browsing still work, a blanket DB readiness check kills healthy features too. Base the choice on traffic mix, SLOs, failover models, and degradation capabilities—not knee-jerk `SELECT 1`.

## 19. Health Checks and Performance: Self-Inflicted Overload

Imagine 200 Pods probed every 2 seconds where readiness runs a DB query. **Readiness alone** generates ~100 queries/s continuously—before adding liveness, startup, ingress/LB/monitoring, and retry bursts.

Actual probe traffic rises when Pods turn NotReady, kubelet polls faster, and test harnesses/monitors hit the endpoint. Heavy DB probes create a feedback loop:

1. DB slows → health endpoints slow.
2. Health timeouts → NotReady/Restarts if liveness hits the DB.
3. Pods restart and reopen JDBC pools.
4. DB slows further; probes add load right when the system needs relief.

Design guidelines:

- Cache readiness results briefly with hysteresis and an explicit max stale window.
- Run external checks on a background monitor with strict deadlines and concurrency caps.
- Have probe endpoints return a minimal status from precomputed state without heavy queries.
- Avoid `INFO` logging on every health hit; use counters/histograms and sampling.
- Keep synthetic business transaction checks infrequent and separate from liveness.

### 19.1. What If the Main Connector Overloads?

HTTP probes sharing the main Connector queue behind busy worker threads and time out even while the JVM is alive. That **can** indicate inability to serve users, yet restarting Pods is rarely better than load shedding/bulkheads/backpressure. Inspect `currentThreadsBusy`, executor queues, JDBC waiters, DB locks, and CPU throttling. If liveness fails during temporary spikes, fix capacity/traffic control instead of blindly bumping probe thresholds.

## 20. Memory, GC, and OOMKilled at Startup

A `startupProbe` cannot rescue a process killed by OOM before health endpoints open. Tomcat startup memory demands include:

- Java heap for classloading, object graphs, and caches.
- Metaspace for WAR/library classes.
- Thread stacks/native allocations.
- Direct buffers and TLS/native memory.
- JSP compilation/temp files if using JSPs.
- Serialized sessions or session restore.
- JDBC/HTTP client pools and startup work queues.

If `kubectl describe pod` shows `OOMKilled` or `ExitCode 137`, separate container memory limits from probe-triggered kills. `CrashLoopBackOff` is the backoff state after repeated restarts, **not the root cause**. Check `lastState.terminated.reason`, events, `kubectl logs --previous`, GC/JVM logs, and memory peaks.

### 20.1. CPU Throttling Can Turn Valid Startups into Timeouts

JVM classloading/JIT and Spring bean initialization spike CPU. Under tight CPU quotas, p99 startup duration stretches far past unrestricted dev laptops. Choose `resources.requests`/`limits` based on data; track CPU throttling, node contention, and bootstrap traces. Never raise `startupProbe.failureThreshold` into the thousands to hide CPU starvation.

## 21. Rolling Deployments, Availability, and Startup Budgets

In a Deployment, normal rollouts create new-version Pods and wait for them to become Ready before scaling down old replicas per strategy. Long startup times directly lengthen **rollout duration** and impact capacity during upgrades.

~~~text
Version A pods (serving)
      |
      +---- rollout version B
                 |
                 +-- New Pod B1 STARTING / NOT READY
                 +-- New Pod B2 STARTING / NOT READY
                 |
                 +-- Once B1 READY, controller may reduce A per strategy
                 |
                 +-- Once B2 READY, rollout continues
~~~

### 21.1. startupProbe Does Not Replace readinessProbe

`startupProbe` protects startup against premature liveness restarts; it **does not** prove the Pod is ready for business traffic. Example:

~~~text
JVM start:              0 seconds
HTTP live endpoint:    25 seconds
Required cache warm:   65 seconds
readiness success:     70 seconds
~~~

Here `startupProbe` passes at 25s while readiness stays false until 70s. Using `startupProbe` without `readinessProbe` marks the Pod Ready prematurely, sending user traffic before caches/routes finish warming.

### 21.2. When a Rollout Stalls

Do not assume "Kubernetes broke" when `kubectl rollout status` hangs. Check:

- Failed image pulls or registry/auth errors.
- Process crashes after startup due to bad configs/secrets.
- Wrong `startupProbe` path/port causing endless failures.
- Startup exceeding budget and getting killed cyclically.
- Readiness failing due to app state, dependencies, or incomplete init callbacks.
- Another sidecar/readiness gate remaining NotReady.
- `maxUnavailable`/`maxSurge`/resource quotas blocking Pod scheduling.
- PVC/storage/network policies blocking webapp readiness.

Diagnose via **Pod events, last termination reason, and endpoint status**, not just the tail of app logs. Raising `progressDeadlineSeconds` helps legitimate slow startups, but should never hide deployment bugs.

### 21.3. N-1 Capacity and Probe-Triggered Removal

Even when one Pod turns NotReady, surviving Pods must absorb incoming load. If every Tomcat already runs near thread/JDBC pool limits, pulling one Pod overloads survivors → cascading readiness failures → zero backends left. Maintain **capacity headroom**, admission control, bounded retries, and readiness hysteresis; probes only signal routing, never create capacity.

## 22. Observing Liveness/Readiness/Startup with Data

Monitor at least three layers: **probe state**, **request-serving capacity**, and **internal causes**:

| Layer | Metrics / logs / events | Helps answer |
|---|---|---|
| Kubernetes | Pod Ready, `restartCount`, `lastState` reason, probe failures, events | Is the Pod pulled from traffic or restarting? |
| EndpointSlice/Service | Endpoint conditions, ready/serving/terminating | Are healthy backends selectable? |
| Tomcat Connector | `currentThreadsBusy`, `connectionCount`, request/error counts | Are probe requests queuing behind busy threads? |
| Tomcat Context | Lifecycle state, failed Context deploys, Servlet init errors | Did the WAR actually deploy? |
| JVM | Startup duration, CPU throttling, heap/RSS, GC, thread dumps/JFR | Slow due to classloading, GC, or CPU? |
| Application | Startup milestones, readiness transitions, required task outcomes | Why is the app still `REFUSING_TRAFFIC`? |
| JDBC/DB | Pool active/wait, query p95, connection creation errors | Is a dependency slowing init or business traffic? |
| Proxy/LB | 502/503/504, upstream connect/read latency, backend selection | Is the error at the proxy or Tomcat? |
| Release | Image digest, WAR version, config hash, probe versions | Did errors begin right after rollout? |

### 22.1. Do Not Treat restartCount as Root Cause

`restartCount=12` tells you the container restarted repeatedly, not **why**. Break down by:

- `Liveness probe failed` in Events.
- `Startup probe failed` vs. startup threshold.
- `OOMKilled`, exit code 137.
- Non-zero process exit from exceptions/configs.
- SIGTERM from normal rollouts/scale-downs.
- Node disruptions/preemptions.

A Pod with `RestartCount=0` stuck at `Ready=False` is still an incident—never overlook it just because `restartCount` is green.

### 22.2. User-Facing SLOs Remain the Goal

Proper readiness shields LBs from unready backends, yet you must still track:

- Client/ingress goodput and success rate.
- HTTP p95/p99 and 502/503/504 rates.
- Ready replica count and available capacity.
- Time-to-ready p50/p95/p99 per release.
- Readiness flip counts, probe failures, and error windows.
- Rollout duration and interrupted sessions/requests during drains.

`/health/ready` returning 204 does not guarantee checkout SLOs hold; probes skip auth, endpoint-specific DB contention, and large payloads. Run separate low-frequency **synthetic business transactions** when user-journey checks are needed—never inside liveness.

## 23. Symptom and Likely-Cause Table

| Symptom | Primary hypothesis | Evidence / commands to inspect |
|---|---|---|
| Pod `Running` yet `Ready=False` | Readiness 503/timeout/404 or readiness gate failed | `kubectl describe pod`, probe events, endpoint check |
| `CrashLoopBackOff` every ~2 minutes | Insufficient `startupProbe` budget or app crash | Events, `lastState`, `logs --previous`, startup timeline |
| `StartupProbe` 404 | Wrong Context path/Servlet mapping | WAR name, request URL, Tomcat deploy logs |
| Liveness 302/401 | Wrong security redirect/auth filter | `curl -i`, filter chain, headers |
| Health 200 on localhost, fails on Pod IP | `server.address=127.0.0.1` or loopback Connector bind | `ss -ltnp` in Pod namespace |
| Probe TLS handshake fails | Kubelet sends HTTP to HTTPS port or vice versa | Probe `scheme`, Connector SSL config |
| Readiness 503 across cluster when DB drops | Overly broad dependency check | DB status, health group policy, Ready Pod count |
| Liveness fails during DB timeout | Liveness depends on DB | Endpoint code/Actuator health group members |
| Liveness fails after CPU spike | Worker thread queues/CPU throttle/GC pauses | JFR/GC logs, thread dumps, CPU metrics |
| Pod `OOMKilled` before startup health passes | Tight memory limit, startup peak/leak, image/JDK opts | `lastState`, peak memory/heap, image/JDK opts |
| Rollout `ProgressDeadlineExceeded` | New Pods unready or resource/strategy bottleneck | Deployment events, `kubectl rollout status` |
| Pod Ready yet ingress returns 502 | Service `targetPort`, Pod bind address, network policy, no upstream | Ingress logs, Pod IP reachability, EndpointSlice |
| 5xx during graceful shutdown | LB propagation lag, active requests, early SIGKILL | Endpoint condition timeline, termination grace, access logs |
| `/actuator/health/readiness` 404 | Missing Actuator, wrong path/port/context | Dependencies, management port, probe config |
| Management health green yet main app hung | Dedicated management Connector/port still responsive | Main-port additional paths, main thread pool |
| Readiness flaps continuously | Metric near threshold, flaky dependency/short timeout | Time series, frequency, hysteresis |
| Heavy probe load on database | Probe runs expensive SQL/frequency too high | DB query logs, health call rate, caching |

## 24. Runbook: Investigating Probe Failures

**Do not start with `kubectl delete pod`** outside emergencies with clear recovery plans. Deleting Pods wipes thread state/log buffers and usually spawns a replacement with the identical bug.

### 24.1. Read-Only Commands in Authorized Environments

~~~bash
# Replace <namespace>, <pod-name>, <deployment-name> with actual values.
kubectl -n <namespace> get pods -o wide
kubectl -n <namespace> describe pod <pod-name>
kubectl -n <namespace> logs <pod-name> -c tomcat --timestamps

# Prior container instance logs if restarted and still retained.
kubectl -n <namespace> logs <pod-name> -c tomcat --previous --timestamps

# Inspect rollout/versions; commands below are read-only.
kubectl -n <namespace> rollout status deployment/<deployment-name>
kubectl -n <namespace> get deployment <deployment-name> -o wide
kubectl -n <namespace> get endpointslice -l kubernetes.io/service-name=tomcat-orders
~~~

`<...>` placeholders are examples, **not** shell redirection: substitute real names before running. Kubernetes RBAC may restrict `logs`/`describe` or logs may have rotated; never escalate to cluster-admin to bypass assigned boundaries.

### 24.2. Identify Which Probe Failed and What Action Triggered

1. Record UTC timestamp, Pod UID, node, container ID, image digest, and release version.
2. Read `Events` for `Startup probe failed`, `Liveness probe failed`, or `Readiness probe failed`.
3. If the container restarted: inspect `lastState`, exit code, `OOMKilled`, and `logs --previous`.
4. If not restarting yet NotReady: check readiness HTTP status and Pod readiness gates.
5. Verify whether `startupProbe` exists and actually gates liveness/readiness.
6. Match port/scheme/path/Host against Tomcat Context and app routes.
7. On probe timeouts, check main Connector threads, CPU/GC, NodePressure, and networking.
8. If 503 is intentional, inspect app draining/warm-up/dependency signals.
9. Adjust probe thresholds, app logic, DB capacity, or readiness policy only after gathering evidence.

### 24.3. Testing Endpoints from the Right Network Path

~~~bash
# Lab/authorized environment only, inside container namespace,
# assuming the image includes curl:
curl --silent --show-error --include \
  http://127.0.0.1:8080/orders/health/ready
~~~

Localhost checks are insufficient when kubelet targets the Pod IP. On minimal/distroless containers lacking `curl`, use organization-approved debug tooling on the pod/service network or `kubectl port-forward` for smoke checks—noting **`port-forward` uses a different network path** than kubelet/Ingress and cannot verify production Pod-to-Pod NetworkPolicies. Never leak credentials in commands, history, or logs.

### 24.4. Reading Timelines Instead of Single Metrics

~~~text
11:00:00   Pod container started
11:00:06   JVM/Tomcat bootstrap log
11:00:33   Context /orders started
11:00:35   startupProbe passes
11:00:35   readiness 503 (cache still warming)
11:01:12   readiness 204
11:01:20   Pod Ready=True
11:01:23   First user request routed
~~~

Timestamps are **simulated**. If 80 seconds elapse between readiness passing and traffic arriving, inspect EndpointSlice/LB propagation/capacity; if readiness returns 204 before cache warming finishes, fix app readiness logic. Align JVM, kubelet, controller, and gateway logs in the same timezone.

## 25. Lab Exercise A — `startupProbe` Protecting Slow-Starting Tomcat

**Environment:** dedicated lab Kubernetes cluster authorized for test deployments, at least two replicas for failover tests, WAR/Boot service implementing health endpoints as in section 8 or 13. Never use production namespaces, real data, or unauthorized shared services.

### Phase A — Cold-Start Baseline

1. Deploy the lab app and verify `/orders/health/live`, `/orders/health/ready`, and `/orders/health/startup` in the right Context.
2. Record timestamps from `ContainerStarted` to startup pass and readiness pass.
3. Inspect `kubectl describe pod` and events for probe timings.
4. Send a test business request through the Service once Pod Ready turns true.
5. Measure p95 startup across **multiple intentional runs**, not one warm-cache boot.

### Phase B — Simulating Slow Startup

1. In the **lab application**, add a simulated `sleep 70s` startup task or warm-up delay, ensuring **startup completion is not signaled** before the task finishes.
2. Observe early liveness failure **without `startupProbe`**, noting why the Pod restarts before initialization finishes.
3. Enable `startupProbe` with `failureThreshold * periodSeconds` covering 70s plus margin.
4. Watch during pending startup: liveness/readiness stay paused and the Pod receives no traffic.
5. Once startup passes, verify readiness continues blocking traffic if warm-up remains incomplete.
6. Intentionally shrink the lab startup budget below 70s to confirm timeout restarts, then **restore the proper config**.

### Phase C — Record Results Table

| Scenario | Actual startup time | Startup budget | Restart count | First readiness | Conclusion |
|---|---:|---:|---:|---|---|
| Baseline | ... | ... | ... | ... | ... |
| Slow init, no `startupProbe` | ... | N/A | ... | ... | ... |
| Slow init, with `startupProbe` | ... | ... | ... | ... | ... |
| Startup budget intentionally too short | ... | ... | ... | ... | ... |

Never treat restart timing as exact `period * threshold`: scheduling, timeouts, and runtime delays shift actual intervals.

## 26. Lab Exercise B — DB Outage, Readiness, and Graceful Drain

**Objective:** observe readiness decoupled from liveness and prove the app avoids fleet-wide restart storms during shared downstream outages.

1. Use a **mock** dependency database or isolated lab DB instance—never shared/prod.
2. Ensure `/health/live` never touches the DB; readiness applies a clear rule when DB is unavailable.
3. In the lab, make the mock DB unavailable for 20–30 seconds.
4. Record `Ready` Pods, liveness state, `restartCount`, Service endpoints, and HTTP errors/goodput.
5. Confirm zero restart storms from DB-coupled liveness checks.
6. Restore the DB; observe readiness recovery/hysteresis and EndpointSlice update lag.
7. Initiate graceful termination on **one lab Pod** per rollout procedure, observing `ready=false`, in-flight completion, and SIGTERM/Pod grace.
8. Compare `terminationGracePeriodSeconds` against the longest permitted lab request; never generate real financial/order actions.
9. Record when the proxy/Service stops choosing the Terminating Pod vs. requests continuing on reused connections.
10. Summarize what truly protects SLOs: sufficient replicas, bounded retries, idempotency, DB recovery, and readiness policies.

### 26.1. Comprehension Check Questions

- Should DB down always fail readiness? **Depends on business contract and degradation policy.**
- Should DB down fail liveness? **Usually no**, because restarting Tomcat will not fix the DB.
- Does `startupProbe` passing mean the Pod takes user traffic? **Not necessarily**; readiness can still be false.
- Does `Pod Ready=True` guarantee user p99 is good? **No**; it only indicates probe-based routing eligibility.
- Does readiness failing restart the container? **Not by itself**, unless another process/probe condition triggers restart.
- Does kubelet strip a Pod from Endpoints instantaneously when the app calls `beginDrain()`? **No**; it depends on probe cycles, Pod termination, and controller propagation.

## 27. Production Incident Response Runbooks

### 27.1. When All Pods Turn NotReady Simultaneously

1. Identify recent changes: images, configs, DB, DNS, ingress, Context path, Secrets.
2. Check whether Pod processes are alive and whether failures come from **readiness** or **startup/liveness**.
3. Check which shared dependency is failing; if the DB is down, evaluate fallbacks and avoid restarting every Tomcat blindly.
4. Confirm health endpoints need no user auth/session and avoid heavy DB calls.
5. Protect surviving capacity; apply admission control/load shedding per approved runbooks.
6. Preserve evidence and timelines; restore the dependency or roll back offending configs.

### 27.2. When Pods Loop in CrashLoopBackOff

1. Check last termination reason: `OOMKilled`, exit code, probe failure, or process exception.
2. If `startupProbe` failed: check path, address, port, SSL, WAR deployment, startup timing, and CPU quota.
3. If `livenessProbe` failed post-startup: collect low-overhead thread dumps/JFR/GC/CPU/JMX before restarting if possible.
4. If OOM: investigate native memory/heap/threads and limits; raising probe budgets will not cure OOM.
5. If crashing at init: verify secrets/JDBC/schema/configs instead of masking with restarts.
6. After fixing, canary-rollout and watch startup p95/p99, Ready replicas, errors, and restarts.

### 27.3. When Pods Are Ready Yet Users See 502/504

1. Verify whether the proxy sees backend endpoints; `Ready=True` does not prove ingress routing matches.
2. Check Service `targetPort`, Pod listen address, and network policies.
3. Inspect Connector busy threads, request queues, JDBC waits, DB locks, and downstream timeouts.
4. If health runs on a separate management port, test health **via the main Connector**.
5. Check retry amplification and timeout mismatches between proxy and app; do not fix by blindly raising all threads/probe timeouts.
6. Keep semantics clear: proxy 502/504 responses may never appear in Tomcat access logs.

## 28. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Better alternative |
|---|---|---|
| Using one `/health` hitting the DB for both liveness and readiness | DB outage sparks restart storm | Lightweight internal liveness; contract-based readiness |
| TCP port check alone for readiness | Port open while Context/Servlet broken | App HTTP endpoint reflecting real state |
| Using `startupProbe` with no `readinessProbe` | Startup passes before caches/tasks finish, taking traffic early | Readiness running throughout lifecycle |
| Setting huge liveness `initialDelay` to mask cold starts | Post-startup deadlocks go undetected too long | Dedicated `startupProbe` budget |
| `timeoutSeconds=1` on CPU-throttled Pods unmeasured | False negatives and unnecessary restarts | Measure probe latency and size timeouts |
| `failureThreshold=1` on all liveness probes | Restarts on single transient spikes | Threshold aligned with failure budget |
| Tying readiness directly to 1-second CPU spikes | Flapping bounces load across Pods | Hysteresis + admission control |
| Exposing `/manager`/JMX publicly for health checks | Widens admin/security attack surface | Dedicated health endpoint + network policy |
| Health endpoint creates sessions/login cookies | Heap/session churn, probe redirects | Sessionless endpoint returning crisp 204/200 |
| Health URL missing Context path | Pod stuck NotReady/CrashLoop | Test real backend URL before rollout |
| Health only on separate Actuator port while main port hung | False healthy | Main-port additional paths when appropriate |
| Deleting Pods immediately on `CrashLoopBackOff` | Repeats failure and destroys evidence | Read events/`lastState`/previous logs first |
| Raising startup budgets repeatedly to fix OOM | Fails to solve memory exhaustion | Investigate heap/native/GC/resources |
| `preStop` sleep longer than grace period | Leaves zero time for drain/Tomcat shutdown | Budget `preStop` + graceful + cleanup |
| Marking all Pods NotReady when an optional service fails | Drops healthy core features | Classify required dependencies; degrade gracefully |
| Probe runs heavy SQL/HTTP calls every request | Amplifies load when downstreams struggle | Cache health state with deadlines and cheap checks |
| Returning 200 on `/health/ready` just because PID is alive | Routes traffic into unwarmed app | Drive ready flag from real lifecycle |
| Every replica runs DB migrations at startup | Lock contention, rollout blocks | Separate coordinated migration/leader strategy |
| Testing localhost instead of Pod IP | Misses bind address/network policy bugs | Test along kubelet's network path |
| Watching HTTP 204 probes while ignoring client SLOs | Probes green while users hit 504 | Monitor proxy, Tomcat, DB, and synthetic traffic |

## 29. Pre-Production Health Probe Checklist

- [ ] Clearly documented **liveness/readiness/startup semantics** and expected actions for each state.
- [ ] Shared databases/caches/downstreams excluded from liveness so outages never restart the fleet.
- [ ] `startupProbe` budget derived from measured **cold-start p95/p99** with margin.
- [ ] Liveness `timeout`/`failureThreshold` tolerate brief spikes while catching true hangs.
- [ ] Readiness tracks application lifecycle state, not just open TCP ports.
- [ ] Health endpoints run cheaply, create no `HttpSession`, never redirect to login, and leak no secrets.
- [ ] Healthy responses return 200/204 directly; unhealthy return 503—not 200 with JSON `"DOWN"`.
- [ ] Probe paths include the exact Tomcat Context path and Spring MVC/Actuator prefixes if present.
- [ ] Ports and schemes match the Connector; app binds a Pod-IP-reachable address for kubelet HTTP probes.
- [ ] With Host-based virtual hosting, probe `Host` headers are explicitly configured.
- [ ] Ingress TLS/forwarded headers verified; management-port health is never mistaken for main-port health.
- [ ] In Spring Boot, Actuator health groups/liveness/readiness configured with proper dependencies, security, and ports.
- [ ] In standalone Tomcat, shutdown ports and public Manager webapps are never used as health APIs.
- [ ] Clearly distinguished Docker `HEALTHCHECK`, systemd process restarts, and Kubernetes probes.
- [ ] Calculated valid `successThreshold`/`failureThreshold` accepted by the API server.
- [ ] Avoided unsupported probe-level termination grace on readiness.
- [ ] Pod grace suffices for `preStop`, graceful shutdown, in-flight work, and cleanup with margin.
- [ ] Accounted for asynchronous EndpointSlice `ready=false` and LB propagation delays on Pod termination.
- [ ] System preserves N-1 replica capacity, connection/session draining, and bounded retries.
- [ ] Readiness avoids unnecessary fleet-wide withdrawal over optional services.
- [ ] Metrics track time-to-ready, probe latency/failures, restarts, `OOMKilled`, Pod Ready, and client SLOs.
- [ ] Tested cold image pulls, CPU throttling, DB timeouts, Pod kills, and graceful rollouts in staging/labs.
- [ ] Runbooks cover 404/401/302 health responses, NotReady Pods, and `CrashLoopBackOff`.
- [ ] Canary and rollback criteria cover rising restarts, readiness flaps, or client error spikes.
- [ ] Probe diagnostics never require cluster-admin privileges or log session tokens.

## 30. Summary

- **Liveness** answers "does this instance need restarting?", **readiness** answers "should it take new traffic right now?", and **`startupProbe`** protects valid initialization before periodic liveness/readiness begin.
- A running Tomcat process or open Connector port **does not prove** Contexts, Servlets, Spring beans, caches, and business logic are ready.
- Failing `startupProbe` past threshold triggers restarts; failing `livenessProbe` past threshold triggers restarts; failing `readinessProbe` pulls the instance from Service traffic **without restarting** the container.
- Base startup budgets on **measured** startup times with margin rather than inflating timeouts to hide CPU/memory limits, classloading, schema migrations, or init bugs.
- Liveness must stay lightweight and **never couple directly to shared dependency outages**. Readiness may weigh critical dependencies while accounting for fleet-wide Service exhaustion.
- Spring Boot Actuator exposes liveness/readiness health groups; when using a separate management port, also check paths on the **main Connector** to prevent false greens.
- HTTP health paths must match the exact **IP/port, scheme, Context path, and servlet mapping** called by kubelet—never trust localhost shell checks alone.
- On Pod termination, coordinate EndpointSlice, `preStop`, SIGTERM, and `terminationGracePeriodSeconds`; readiness never replaces graceful shutdown.
- Monitor **client SLOs, surviving replica capacity, Pod events, restart reasons, Tomcat Executor, DB, and CPU/GC** to confirm probes help rather than amplify incidents.

## References

- [Kubernetes — Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)
- [Kubernetes — Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Spring Boot — Actuator Endpoints, Kubernetes Probes and Application Availability](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html)
- [Spring Boot — Application Events and Listeners](https://docs.spring.io/spring-boot/reference/features/spring-application.html)
- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — The Context Container](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Jakarta Servlet 6.1 — HttpServlet API](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/httpservlet)
- [Dockerfile Reference — HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck)
- [systemd.service Reference](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)

Proper probe configuration does more than turn dashboards green. It ensures the system **never accepts traffic too early, never restarts needlessly, and has time to exit safely** when a Tomcat instance fails or gets replaced. Separating all three signals and testing along real network paths, cold-start latencies, and failure modes is how you build measurable availability in production.
