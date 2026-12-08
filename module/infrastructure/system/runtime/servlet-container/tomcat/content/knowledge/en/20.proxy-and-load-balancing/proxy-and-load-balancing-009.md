# Health Checks, Unhealthy Instance Ejection, and Traffic Recovery

When a Java application runs across multiple **Apache Tomcat instances** behind a reverse proxy or load balancer, the goal goes beyond distributing requests evenly. The system must also detect **instances that are no longer capable of serving**, stop sending new requests to them, and reintroduce them cleanly once recovered. Together, these behaviors are known as **health checking, outlier detection, traffic draining, and recovery**.

An open TCP port does not mean the application works. Tomcat can accept TCP connections while a Context fails startup, a connection pool runs dry, a thread pool saturates, or a required dependency becomes unreachable. Conversely, an instance may be serving existing requests fine yet **must stop accepting new requests** before scheduled maintenance. Therefore, health checks must answer precisely: *which target is healthy, by what criteria, and what happens when its state changes?*

This lesson belongs to the **Proxy and Load Balancing** chapter in the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module—covering Tomcat architecture and operations as a servlet container for Java web apps, from Connectors, Servlet lifecycles, WAR deployments, sessions, and JNDI to TLS, logging, monitoring, performance, and production troubleshooting.

Examples focus on standalone Tomcat deploying `orders.war` behind HAProxy; the same concepts apply to Apache HTTP Server, NGINX, ingress controllers, or service meshes, though **health-check syntax and behavior vary by product**. IP addresses, hostnames, and thresholds below are strictly for lab/practice setups.

## 1. The big picture

Suppose a system has three Tomcat instances behind a proxy:

~~~mermaid
flowchart LR
    C[Clients] --> LB[Load balancer / reverse proxy]
    LB -->|healthy| A[Tomcat A :8080]
    LB -->|healthy| B[Tomcat B :8080]
    LB -.->|unhealthy - removed| D[Tomcat C :8080]
    HC[Health checker] -->|GET /orders/internal/ready| A
    HC -->|GET /orders/internal/ready| B
    HC -->|GET /orders/internal/ready| D
~~~

In this model:

- **Tomcat** owns Connectors, Servlets, application Contexts, sessions, and request-serving resources.
- **The application** owns the business knowledge of readiness: migrations, cache warm-up, credentials, database, message broker...
- **The load balancer** chooses which backend receives each new request using health-check results and routing rules.
- **Monitoring/operations** tracks available instance counts, fault reasons, state transition timings, and recovery progress.

Tomcat does not form a load-balanced cluster automatically just by deploying the same WAR across multiple JVMs. Upstream selection, health checks, retries, and traffic recovery normally belong to **external** load-balancing components.

### 1.1. States to distinguish

| State | Meaning | Traffic handling |
|---|---|---|
| **STARTING** | Tomcat/process is up, application still initializing | Do not send business requests yet |
| **READY / HEALTHY** | Meets criteria to accept new requests | Eligible for the pool |
| **DEGRADED** | Partially serving; elevated latency or dependency fault | Shed load or eject conditionally per policy |
| **UNREADY / UNHEALTHY** | Fails readiness criteria for requests | Removed from new-request selection |
| **DRAINING** | Actively stopping new traffic while finishing active requests | Let existing requests finish; restrict/stop new routing |
| **MAINTENANCE / DISABLED** | Taken out of pool by operator action | Do not auto-reenter until re-enabled |
| **RECOVERING** | Backend passes probes again but still warming up | Ramp traffic gradually per policy |

These labels form a **general operational model**. HAProxy, Apache HTTP Server, Kubernetes, and cloud load balancers use their own state names and semantics. Do not mistake these labels for a standard Tomcat enum.

## 2. Health checking is not a single ping

When asking if an instance is "healthy," specify which layer is being tested:

| Check type | Example | What it proves | What it does NOT prove |
|---|---|---|---|
| Process check | JVM process alive | Process has not crashed | WAR deployed or requests work |
| TCP check | Open socket to `:8080` | Connector/listener accepts TCP | Servlets return valid responses |
| TLS check | Handshake with HTTPS Connector | TLS stack and certificate/handshake work | Application URL is ready |
| HTTP check | `GET /orders/internal/ready` returns `200` | Route and health logic return expected status | All business features work |
| Synthetic transaction | Read test record or run controlled mock transaction | One key business flow works | Every dependency/resource is healthy |
| Passive health | Count timeouts, 502/503/504 from live traffic | Real experience on user requests | Exact root fault without classification |

Health checks must be representative yet **lightweight, fast, and safe to repeat continuously**. Calling a side-effecting business endpoint that writes production data or triggers payments every few seconds is dangerous.

### 2.1. Active health checks

An **active check** means the proxy/controller periodically sends probes to every backend, even when no user traffic is arriving. Example:

~~~http
GET /orders/internal/ready HTTP/1.1
Host: orders.internal.test
Connection: close
~~~

Healthy response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=UTF-8
Cache-Control: no-store

READY
~~~

When unready:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store

NOT_READY
~~~

HTTP status **matters more** than body text for health checks configured to expect `200`. Be consistent: never return `200` with `{"status":"DOWN"}` unless the load balancer is configured **to parse the body** and understand that schema.

### 2.2. Passive health checks

A **passive check** observes live traffic: connection failures, upstream timeouts, resets, or configured error status codes. It catches faults simple active probes miss, yet produces signals only when traffic flows.

Behavior depends on product and version:

- HAProxy provides traffic-error analysis and configurable state transitions.
- NGINX Open Source commonly provides passive upstream failure tracking via `max_fails`/`fail_timeout`; active HTTP checks depend on edition or external modules.
- Apache HTTP Server offers `mod_proxy_balancer` and, in suitable builds, `mod_proxy_hcheck` for active checks.

Never copy HAProxy `fall`/`rise` parameters into NGINX expecting identical semantics. Read docs for your exact proxy and know which failures count as backend failures.

### 2.3. Should you combine active and passive checks?

Many systems combine both: active readiness quickly determines eligibility for traffic; passive error/latency tracking catches failures surfacing only on real requests. However, if a passive rule treats **every HTTP 500** as a dead JVM, a single route bug on bad input could eject multiple backends simultaneously.

Classify faults clearly:

- **Instance-wide** failures (connection refused, hung Connector, exhausted pool, unresponsive JVM).
- **Route-specific** failures (a Servlet bug or bad input payload).
- **Shared dependency** failures (shared database slowing down), affecting all instances together.

A coarse filter must never turn every application exception into an instance ejection.

## 3. Liveness, readiness, and startup: three distinct questions

In orchestrators like Kubernetes, **liveness**, **readiness**, and **startup** carry distinct semantics. With Tomcat behind a standalone load balancer, you can implement matching endpoints, though **the proxy does not understand endpoint names inherently**—it follows your config.

### 3.1. Liveness: can the process still serve or self-heal?

**Liveness** asks: "Is the instance stuck in a state where restarting the process is a reasonable recovery?"

A liveness endpoint should be lightweight and avoid querying external dependencies. If brief database blips fail liveness and trigger mass Tomcat restarts, you create a **restart storm** that worsens the outage.

~~~text
/orders/internal/live
  200  -> application process is responding
  503  -> health mechanism detected a critical fault
~~~

Never infer that a `200` from liveness proves the WAR initialized all dependencies and is ready for traffic.

### 3.2. Readiness: should it accept new requests?

**Readiness** asks: "Can this instance serve the traffic being load-balanced to it?"

Readiness signals typically check:

- Context and Servlet/filter chain initialized completely.
- Required configs/secrets loaded cleanly.
- Connection pools, initial caches, and essential reference data ready.
- Instance is not draining or in maintenance.
- Mandatory dependencies needed by this pool's functions are healthy.

~~~text
/orders/internal/ready
  200  -> eligible for routing
  503  -> do not route new business traffic
~~~

Do not check **every** downstream service in readiness if non-critical services can degrade gracefully while core routes keep working. For multi-purpose apps, consider separate backend pools or capability-scoped health checks.

### 3.3. Startup: when should liveness/readiness evaluation begin?

A WAR may run migrations, warm caches, or open initial connections slowly. Startup checks or initial delays prevent controllers from mistaking normal boot time for a dead JVM.

Distinguish:

- **Startup check:** reports when initialization has finished.
- **Readiness:** reports ongoing eligibility to serve traffic even after startup.
- **Liveness:** detects wedged states requiring a process restart.

In Kubernetes, a passing startup probe gates when liveness/readiness begin. HAProxy lacks a separate `startupProbe` primitive, so you combine the readiness endpoint with initial warm-up delays and `rise`/`fall` thresholds.

### 3.4. Response matrix to design

| Scenario | Liveness | Readiness | Suggested action |
|---|---|---|---|
| Tomcat process booting, app warming up | Pass once handler is up | Fail | Hold off routing requests |
| Application running normally | Pass | Pass | Serve traffic |
| Planned deploy/drain | Pass | Fail | Stop new requests, finish in-flight |
| Mandatory DB briefly unreachable | Usually pass | Fail or degrade by capability | Avoid mass restarts |
| Optional cache/CDN down | Pass | Usually pass if fallback exists | Report degraded; don't eject blindly |
| Deadlock or worker/event loop wedged | Fail/timeout if probe hits it | Fail/timeout | Investigate and potentially restart |
| JVM dead or Connector not listening | Connection fails | Connection fails | Eject from LB, restart process |

A probe handled by **the same Connector and worker pool** as real traffic catches thread starvation better than an isolated management port—provided rate limiting or auth filters do not accidentally trigger false negatives on the probe.

## 4. Designing a readiness endpoint for Tomcat apps

Endpoints need a clear contract, idempotency, low latency, and zero leakage of internals. For a WAR at Context `/orders`:

~~~text
GET /orders/internal/live
GET /orders/internal/ready
~~~

Do not probe `/internal/ready` against the Connector when the Context path is `/orders`, unless deployed at root. Probes must hit **the exact Context, Host, and port**.

### 4.1. Minimal Servlet pattern

This Jakarta Servlet example (for Jakarta-era Tomcat) uses zero external frameworks. Readiness state stays in-process; each redeploy creates a fresh classloader with the gate initialized to `false`.

~~~java
package com.example.orders.health;

import java.util.concurrent.atomic.AtomicBoolean;

public final class ReadinessGate {
    private static final AtomicBoolean READY = new AtomicBoolean(false);

    private ReadinessGate() {}

    public static boolean isReady() {
        return READY.get();
    }

    public static void markReady() {
        READY.set(true);
    }

    public static void markUnready() {
        READY.set(false);
    }
}
~~~

Servlet returning `200`/`503`:

~~~java
package com.example.orders.health;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet(urlPatterns = {"/internal/live", "/internal/ready"})
public class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp)
            throws IOException {
        boolean readinessCheck =
                "/internal/ready".equals(req.getServletPath());
        boolean ok = !readinessCheck || ReadinessGate.isReady();

        resp.setHeader("Cache-Control", "no-store");
        resp.setContentType("text/plain; charset=UTF-8");
        resp.setStatus(ok ? HttpServletResponse.SC_OK
                          : HttpServletResponse.SC_SERVICE_UNAVAILABLE);
        resp.getWriter().println(
                ok ? (readinessCheck ? "READY" : "LIVE") : "NOT_READY");
    }
}
~~~

**Mandatory integration:** application startup code must invoke `ReadinessGate.markReady()` **after** essential initialization completes; drain procedures must invoke `markUnready()` **before** stopping traffic. Without calling `markReady()`, readiness always returns `503`—deliberately fail-closed.

Do not treat this servlet as a complete production health framework: it only illustrates the protocol and state gate. Add lifecycle hooks, time-bounded dependency checks, metrics, and tests matching your architecture. Note also that the Servlet only responds once Tomcat successfully deploys the Context.

### 4.2. When should readiness check the database?

Two common patterns:

**Synchronous check per probe:** runs a lightweight query on every probe. Simple, yet every health checker/instance generates continuous DB load; if the DB slows down, probes stall and cascade.

**Asynchronous cached check:** a background monitor runs periodically with tight timeouts and caches state with an expiry; the readiness handler reads the latest cached state. This bounds DB load and probe latency, while marking unready if fresh health cannot be proved within the staleness window.

Example criteria:

~~~text
ready = applicationInitialized
        AND NOT draining
        AND criticalDatabaseUsable
        AND criticalConfigLoaded
~~~

Never place payments, order creation, or side-effecting messaging inside health probes. Dependency checks must be **read-only, bounded, timed out, and least-privilege**.

### 4.3. Avoiding false positives and false negatives

**False positive:** endpoint returns `200` while real requests fail—for example, checking only that the Servlet responds while the DB pool is exhausted.

**False negative:** endpoint returns `503` because a non-essential option failed or a security filter blocked the probe with `401`, even though the app serves fine.

A good endpoint accurately reflects **the pool's ability to serve**. If one Tomcat serves both `orders` and `reports` with different dependencies, a single shared check may mislead; consider separate traffic pools or capability-specific checks.

### 4.4. Securing health endpoints

Health URLs must be reachable by the load balancer without login redirects, yet need not be exposed to the Internet.

- Restrict access to proxy/health-checker subnets or trusted mTLS/mesh channels.
- Never print stack traces, JDBC URLs, secrets, usernames, or internal host lists.
- Keep responses small and deterministic; avoid huge JSON dependency trees.
- Prevent CDN/cache proxies from caching stale health states via `Cache-Control: no-store`.
- Do not expose detailed diagnostic endpoints like full actuators on the same unauthenticated path.

When backends rely on HTTP `Host` headers to select a Tomcat `Host`, the checker must send the exact `Host`. Over HTTPS backends, align SNI and certificate verification with the backend hostname.

## 5. Reasons an instance gets marked unhealthy

Not all faults occur in Java application code:

| Failure layer | Examples | Corresponding check |
|---|---|---|
| Process/JVM | JVM exit, OOM, service stopped | OS supervisor, container status |
| Connector | Port not listening, full accept queue, TLS handshake failure | TCP/TLS probe, Connector logs |
| Deployment | WAR failed deploy, `/orders` Context missing | HTTP check on exact Context, Catalina logs |
| Worker concurrency | `maxThreads`/Executor saturated, queued requests | Active threads, p95/p99 latency |
| Dependency | Connection pool exhausted, DB/broker unavailable | Bounded readiness dependency checks |
| Proxy config | Wrong path, `Host`, scheme, upstream address | Direct manual probe and proxy logs |
| Resource pressure | Heap, GC pauses, CPU, disk I/O | JVM metrics, system metrics |
| Draining | Instance intentionally returning `503` readiness | Deployment/orchestration state |
| Security mismatch | Health URL returns `401`/`403` or login redirect | Auth/filter/Valve/allowlist |
| Routing/network | DNS, firewall, NAT, packet loss | Network telemetry and L4 checks |

When a backend is ejected, distinguish whether **the app explicitly reported unready** or **the checker failed to connect**. Each requires different remediation.

## 6. HAProxy example: active HTTP readiness checks

HAProxy can poll an HTTP endpoint on each upstream and mark servers `UP` or `DOWN`. Example backend fragment (for HAProxy versions supporting `http-check send` and `http-check expect`):

~~~haproxy
backend orders_tomcat
    mode http
    balance roundrobin

    option httpchk
    http-check send meth GET uri /orders/internal/ready ver HTTP/1.1 hdr Host orders.internal.test
    http-check expect status 200

    default-server inter 3s fall 3 rise 2

    server tomcat-a 10.20.0.11:8080 check
    server tomcat-b 10.20.0.12:8080 check
    server tomcat-c 10.20.0.13:8080 check
~~~

IPs represent a lab network, not real production topology. This is only the **backend section**; frontend binds, TLS termination, logging, security, and timeouts belong in a full HAProxy config. `/orders/internal/ready` assumes the WAR deploys at `/orders`; adjust if deployed as `ROOT.war`.

Explanation:

| Setting | Meaning |
|---|---|
| `mode http` | HAProxy applies HTTP semantics to backend traffic |
| `balance roundrobin` | Rotates across eligible healthy servers |
| `option httpchk` | Enables active HTTP checks |
| `http-check send ...` | Sends `GET` with the specified URI and `Host` |
| `http-check expect status 200` | Treats only HTTP `200` as healthy |
| `inter 3s` | Normal interval between probes |
| `fall 3` | Consecutive failures required to mark `DOWN` |
| `rise 2` | Consecutive passes required to mark `UP` |
| `server ... check` | Registers backend server and enables health checks on it |

Do not assume these numbers are universally optimal defaults. Balance **detection speed** against false positives, especially with GC pauses, jittery networks, or variable DB latency. A check timeout shorter than normal endpoint latency causes flapping.

### 6.1. What happens when `tomcat-b` fails?

~~~mermaid
sequenceDiagram
    participant LB as HAProxy
    participant B as Tomcat B
    participant A as Tomcat A/C
    LB->>B: GET /orders/internal/ready
    B-->>LB: 503 NOT_READY
    LB->>B: Repeat health probes
    B-->>LB: Repeated failures
    LB->>LB: Mark B DOWN after configured threshold
    LB->>A: Route new requests to eligible nodes
    Note over LB,B: B remains configured; checks continue
    LB->>B: Periodic readiness probe
    B-->>LB: 200 READY
    LB->>B: Confirm enough successive passes
    LB->>LB: Mark B UP / eligible again
~~~

Once B is marked `DOWN`, the load balancer **stops picking B for new requests**, though that **does not necessarily sever every active connection immediately**. Connection closing, retries, and in-flight handling depend on proxy settings and how B went down (health check, manual maintenance, or process crash).

### 6.2. The health checker must reach the exact backend

Verify configuration with:

~~~bash
curl --fail-with-body --silent --show-error \
  -H "Host: orders.internal.test" \
  http://10.20.0.11:8080/orders/internal/ready
~~~

Depending on `curl` version, `--fail-with-body` may not exist; use `curl -i` or `--fail`. If Tomcat sits behind a backend HTTPS Connector, switch scheme, configure SNI/certificates, and align check transport. **Never point a plaintext HTTP check at a TLS port and assume Tomcat died when the handshake fails.**

### 6.3. Never run health checks through the load balancer itself

Design flaw:

~~~text
HAProxy health check for tomcat-b
  -> GET https://public.example.test/orders/internal/ready
  -> public LB
  -> healthy tomcat-a
  -> 200
~~~

The checker gets `200` from **A** and credits **B**, keeping a broken B in rotation. Active probes must connect **directly to the backend being evaluated** or via an authenticated path guaranteed to hit that exact node.

### 6.4. Health checks and proxy timeouts

Set timeouts for both **connect** and **response**. If the health endpoint stalls, the checker needs bounded wait times. Separate:

- Backend connect timeout.
- Max wait for check response.
- Interval between checks.
- Failure/success thresholds for state changes.

Raising probe timeouts alone to hide a DB-blocked endpoint is insufficient: inspect thread pools, dependencies, and what code the health handler executes.

## 7. Other proxies: behaviors are not identical

### 7.1. NGINX upstream and passive failures

In standard NGINX Open Source, upstreams use `max_fails` and `fail_timeout` for **passive** failures:

~~~nginx
upstream orders_backend {
    server 10.20.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=3 fail_timeout=10s;
    server 10.20.0.13:8080 max_fails=3 fail_timeout=10s;
}

server {
    listen 8088;
    server_name orders.internal.test;

    location /orders/ {
        proxy_pass http://orders_backend;
        proxy_set_header Host $host;
    }
}
~~~

This snippet demonstrates upstream behavior; port `8088` is for lab use and **does not replace** public HTTPS, firewalls, forwarded headers, or timeouts. `max_fails`/`fail_timeout` do not send periodic `GET /internal/ready` probes. Active checks in NGINX depend on edition, modules, or external controllers.

**Special caveat:** single-server upstreams behave differently for failed-server marking; never extrapolate multi-node cluster behavior to a one-node upstream.

### 7.2. Apache HTTP Server as reverse proxy

Apache HTTP Server combines `mod_proxy`, `mod_proxy_http`, `mod_proxy_balancer`, and balancing methods. Basic backend pool:

~~~apache
<Proxy "balancer://orders-cluster">
    BalancerMember "http://10.20.0.11:8080" route=tomcat-a
    BalancerMember "http://10.20.0.12:8080" route=tomcat-b
    BalancerMember "http://10.20.0.13:8080" route=tomcat-c
    ProxySet lbmethod=byrequests
</Proxy>

ProxyPass "/orders/" "balancer://orders-cluster/orders/"
ProxyPassReverse "/orders/" "balancer://orders-cluster/orders/"
~~~

The `route` labels identify workers; they **do not turn on sticky sessions automatically**. Stickiness requires configuring both the balancer and Tomcat's `jvmRoute` (or another policy)—merely naming routes will not keep a user on one node.

**Active health checks** in Apache HTTP Server require `mod_proxy_hcheck`, `hcmethod`/`hcuri`/`hcinterval`, and compatible versions; bare `BalancerMember` entries **do not** actively poll HTTP readiness. If using `mod_jk` instead of HTTP proxying, worker state, cping/cpong, recovery, and stickiness follow `mod_jk` semantics.

### 7.3. Cloud LB, ingress, and service mesh

In cloud or Kubernetes environments, targets get removed based on:

- External load-balancer health checks.
- Kubernetes `Endpoint`/`EndpointSlice` readiness.
- Ingress controller configuration.
- Service mesh outlier detection, retries, or active probes.

Identify **who actually makes the routing decision**. A failing Pod readiness probe does not instantaneously purge every cloud LB target—syncing takes time. Conversely, a cloud LB can mark a target unhealthy even while Pod readiness passes.

## 8. Preventing flapping with thresholds and hysteresis

If an instance oscillates rapidly between `UP` and `DOWN`, traffic surges unpredictably and can trigger cascading failures. That oscillation is **flapping**.

~~~mermaid
flowchart LR
    U[UP] -->|consecutive failures reach fall threshold| D[DOWN]
    D -->|consecutive successes reach rise threshold| U
    U -.->|one transient failure| U
    D -.->|one transient success| D
~~~

Two thresholds—**fall** and **rise**—create hysteresis so single transient glitches or brief blips do not flip state immediately.

### 8.1. Choosing realistic thresholds

Balance these factors:

- Health endpoint p95/p99 latency and GC pauses.
- Network jitter, DNS/LB hops, and TLS handshake overhead.
- Maximum tolerable window sending traffic to a failing instance.
- App/DB pool warm-up time after restart.
- Pool size and spare capacity headroom.
- Risk of re-admitting an unstable backend too early.

Overly sensitive thresholds eject healthy nodes on tiny blips. Overly sluggish thresholds keep sending user traffic to broken nodes. **Never apply one universal threshold** across services with different latency profiles without measuring.

### 8.2. Health thresholds do not replace alert thresholds

The LB makes routing decisions after a few failed probes, while monitoring alerts on unhealthy ratios over time. Design both:

| Policy | Question | Action |
|---|---|---|
| Health threshold | Should new requests go to this instance? | `UP`/`DOWN` |
| Alert threshold | Is the cluster at risk needing human attention? | Fire alert |
| Autoscaling threshold | Should capacity scale out or in? | Scale out/in |
| Incident threshold | Is the system breaching SLOs or availability? | Trigger runbook |

If all three nodes lose readiness because the shared database went down, autoscaling more Tomcat nodes **adds load** to the database instead of fixing the outage.

### 8.3. Slow start when rejoining the pool

A node that just passed `rise` may still have cold caches, cold JIT compilation, or partially filled connection pools. Sending full equal traffic immediately can overload it and knock it `DOWN` again.

When the proxy supports **slow start / weight ramp-up**, start with reduced traffic weight and ramp up as it stabilizes. HAProxy supports `slowstart` on supported versions and algorithms. This complements `rise`: *rise* confirms basic eligibility, while *slow start* cushions initial load on reentry.

With weighted routing, align weights with real Tomcat instance capacity; not all JVMs necessarily share identical heap/CPU or session load.

## 9. Graceful draining before maintenance or rolling deployments

**Ejecting a broken instance** and **draining for planned maintenance** are distinct events. When an instance fails hard, stop sending traffic fast. Before a deploy, let current requests finish cleanly:

~~~mermaid
sequenceDiagram
    participant OP as Operator / deploy controller
    participant LB as Load balancer
    participant T as Tomcat B
    OP->>T: Signal planned drain / readiness=false
    OP->>LB: Mark B draining or disabled for new traffic
    LB->>T: Health check sees NOT_READY
    T-->>LB: HTTP 503
    LB->>LB: Stop selecting B for new requests
    Note over T: Existing requests may still execute
    OP->>OP: Wait for active requests/connections to drain
    OP->>T: Graceful stop / deploy WAR / restart
    T-->>OP: Startup complete, dependencies initialized
    OP->>T: readiness=true after checks
    LB->>T: Consecutive successful health probes
    LB->>LB: Return B to pool, optionally slow start
~~~

Exact sequencing depends on proxy, automation, and shutdown mechanics. If you have HAProxy's Runtime API or an orchestrator controlling LB state directly, drain at the LB **before** or alongside flipping readiness to false. The non-negotiable rule: **never begin stopping a process while it still receives new requests without a handling plan**.

### 9.1. Draining does not always close existing connections

With HTTP/1.1 keep-alive, HTTP/2 multiplexing, long polling, streaming, or WebSockets, connections stay open for a long time. Even after a node leaves new-request selection, clients may continue using open sockets if proxy/backend policies permit.

Therefore, define a policy to:

- Stop opening new requests/streams to the draining backend per proxy capabilities.
- Wait for in-flight requests to finish within a bounded **drain timeout**.
- For long-lived WebSockets/streams, send reconnect/close notices cleanly.
- After the deadline, close or shift remaining sockets per policy instead of hanging indefinitely.

Never use `kill -9` or abrupt JVM kills as the default rolling-deploy path.

### 9.2. Tomcat graceful shutdown and application lifecycle

Tomcat manages lifecycles across Connectors, Contexts, Servlets, and managed resources. Applications must also stop accepting new work into custom queues/executors, let active tasks finish, and release resources. Embedded Tomcat/Spring Boot provides framework graceful-shutdown settings where supported.

Do not assume setting `server.shutdown=graceful` in Spring Boot controls an external standalone Tomcat's stop signals. For WARs on standalone Tomcat, shutdown/redeploy is driven by **the container and deployment controller**, requiring coordinated readiness and external draining.

### 9.3. Per-node maintenance procedure

1. Verify the cluster retains enough healthy nodes/capacity with one node removed.
2. Pick one node to drain and record the deployment identifier.
3. Remove the node from target selection or set readiness to `false`.
4. Watch active requests, open connections, and in-flight sessions drop.
5. Wait up to the drain deadline; handle lingering connections per runbook.
6. Stop, redeploy, and restart the node cleanly.
7. Verify startup, WAR version, readiness, and smoke tests.
8. Reintroduce the node via `rise` threshold and slow start if used.
9. Proceed to the next node only after stability is confirmed.

In a two-node cluster where one node is already failing, never drain the sole surviving node for a deploy without an explicit capacity or maintenance-window plan.

### 9.4. Separating temporary unready state from maintenance

A node self-reporting readiness `503` can rejoin `UP` once probes pass. A node placed in **maintenance** for a security investigation or broken config should never auto-rejoin just because an endpoint starts returning `200`.

Some LBs maintain administrative states like `MAINT`/`DRAIN` independently from health status. Track both manual and automated states so automation does not accidentally re-enable a node isolated by an operator during an incident.

## 10. Sticky sessions, `jvmRoute`, and failover

An often-overlooked consequence of ejecting an instance is **user session state**.

Suppose a user logs into Tomcat A and their session exists solely in A's RAM. When A is removed, the proxy sends the user's next request to B. Without session data on B, the app treats the user as logged out or loses session state.

~~~mermaid
sequenceDiagram
    participant U as User with JSESSIONID
    participant LB as Load balancer
    participant A as Tomcat A
    participant B as Tomcat B
    U->>LB: Request with session cookie
    LB->>A: Sticky route to A
    A-->>LB: Normal response
    Note over A: A becomes unavailable
    U->>LB: Next request with same cookie
    LB->>B: Fail over to B
    B->>B: Session not found if state is local only
    B-->>U: New/anonymous session or error
~~~

Health checking solves **routing eligibility** only. It does not magically move sessions from A onto B.

### 10.1. Sticky sessions

**Stickiness** (session affinity) tries to send all requests of a session to the same backend while it stays healthy. Common mechanisms:

- Load-balancer-issued affinity cookies.
- Route suffixes inside `JSESSIONID`.
- Client IP or header/cookie hashing (use caution with NAT, privacy, and load skew).

Tomcat supports `jvmRoute` on `Engine` for load-balanced environments. Example **`Engine` snippet** on A:

~~~xml
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="tomcat-a">
    <!-- Existing Host/Realm/Valve configuration remains here. -->
</Engine>
~~~

On B, use a distinct `jvmRoute`, such as `tomcat-b`. When session IDs carry a route suffix, proxies can use that suffix to select the matching backend **if configured to support it**.

`jvmRoute` values must match the route names defined in the load balancer. **Setting `jvmRoute` alone does not configure HAProxy/Apache HTTP Server/NGINX to be sticky.**

### 10.2. Stickiness does not guarantee session survival

If A crashes or is drained, the proxy shifts traffic to B per failover policy. If sessions lived only inside A, B lacks that state. Evaluate alternatives:

| Session strategy | When A fails | Cost / risk |
|---|---|---|
| Local sessions + sticky | Users can lose sessions on failover | Simple, but no session HA |
| Tomcat session replication | Peers hold replicated sessions | Needs clustering config, serialization, network, and consistency |
| External session store | B reads sessions from shared backend | Latency and availability depend on session store |
| Stateless tokens / client state | Any backend serves without local session | Requires strong token security, revocation, and state design |

Tomcat provides clustering Managers such as `DeltaManager` and `BackupManager` in supported versions, yet **never enables session replication automatically behind a proxy**. Replicating session objects requires strict serialization/version compatibility, adds network/memory load, and complicates rollouts.

### 10.3. Rolling deployments and incompatible sessions

If a new app release changes the structure of objects stored in `HttpSession`, old sessions may fail deserialization or misbehave on updated nodes. Before rolling deploys, plan:

- Backward-compatible session schemas or migration logic.
- Clear session timeouts/expirations and logout policies.
- Whether to pin sessions to versioned node groups during transition.
- Drain windows for long-lived sessions and rollback compatibility.

"Zero downtime" means **both in-flight requests and session/business state** survive smoothly—not merely that the LB keeps returning HTTP `200`.

### 10.4. Cookies and path

`JSESSIONID` cookies typically carry a `Path` matching the Context. If the proxy rewrites `/orders` to another prefix, route and cookie `Path` must align. Wrong `Path` or `Domain` stops browsers from sending cookies, mimicking load-balancer session loss.

Always distinguish session loss due to backend failover from dropped cookies caused by reverse-proxy rewrites, `Secure`/`SameSite` policies, or auth bugs.

## 11. Retries and failover: avoiding duplicate side effects

When an upstream fails, proxies may retry on another backend. Yet **retrying is not unconditionally safe**.

Example:

~~~text
POST /orders
  -> Tomcat A receives request, commits order
  -> A drops connection before client receives response
  -> Proxy retries POST on B
  -> B creates a second order
~~~

The customer clicked once, yet two orders were recorded. The same hazard arises when a network timeout fires after the backend already committed the transaction.

### 11.1. Choosing retries by HTTP semantics and business rules

| Request type | Auto-retry | Conditions |
|---|---|---|
| Side-effect-free `GET`/`HEAD` | Usually feasible | Bounded retries, timeout budget, safe routing |
| Properly idempotent `PUT`/`DELETE` | Conditional | Concurrency control, version/conditional requests |
| `POST` creating resources or payments | Never retry blindly | Idempotency keys, deduplication, transactional guards |
| Streaming uploads | Hard to retry once partial body sent | Client/proxy buffering needed; verify safety |
| WebSocket/long-lived streams | Not like plain HTTP requests | Dedicated reconnect, resume cursor, and app protocol |

"`GET` is safe" assumes the app obeys HTTP semantics. If a `GET` mutates state, proxy retries expose the design bug. Partial request/response transmission also constrains body replayability; know your proxy's buffering and retry-trigger rules.

### 11.2. Idempotency keys

For order-creation APIs, clients can supply a unique key per business intent:

~~~http
POST /orders HTTP/1.1
Idempotency-Key: 7ddc8739-3e66-4de2-961d-f7a27b883bf1
Content-Type: application/json

{"sku":"A100","quantity":1}
~~~

The backend persists the result keyed by `(key, tenant/user/operation scope)` inside a race-safe transaction so duplicate requests return the saved outcome instead of creating a second order. Having the header without server-side deduplication **does not create idempotency**.

### 11.3. Retry storms

When 1 node dies in a 3-node cluster, remaining traffic piles onto 2 nodes. If every timed-out request triggers multiple retries, effective load multiplies, overwhelming and knocking out the remaining 2 nodes.

Defenses:

- Strict retry budgets limited to classified transient faults.
- Timeouts bounded by end-to-end request deadlines rather than resetting endlessly.
- Exponential backoff with jitter at clients and upstreams.
- Rate limiting/load shedding near backend saturation.
- Circuit breakers or avoiding backends already marked `DOWN`.
- Never retry non-idempotent writes without business guarantees.

**Never increase retries to cure an under-provisioned cluster.** Fix root causes, add real capacity, or shed load cleanly.

## 12. When a node dies: capacity and latency impact

A three-node cluster running hot on every node may collapse if one node drops. Health checks worked as designed—ejecting the failed node—yet the two survivors saturate.

### 12.1. N+1 and headroom

Capacity planning must verify surviving nodes can carry peak traffic:

~~~text
Required spare capacity depends on:
  peak requests/sec
  request CPU and DB work
  active sessions and affinity skew
  max worker threads / Executor
  connection and DB pool sizes
  proxy concurrency and queue limits
~~~

You cannot calculate capacity simply by counting Tomcat JVMs; two requests returning the same HTTP status can consume vastly different resources.

### 12.2. Detection, recovery, and sync delays

Stages impacting Recovery Time Objective (RTO):

1. Fault occurs.
2. Active probes begin failing or passive detectors record errors.
3. Threshold is reached to mark backend `DOWN`.
4. Pool/ingress/proxy caches synchronize state.
5. Node is repaired or restarted.
6. App/Context warms up and passes readiness.
7. `rise` threshold and optional slow start bring the node back into rotation.

Recovery time **is not just** JVM restart time. When readiness waits on database connections, migrations, or cache warming, warm-up often exceeds process startup.

### 12.3. When the entire pool is unhealthy

All nodes returning readiness `503` typically points to a **shared dependency** or a cluster-wide config error. The load balancer returns `503 No available server` or equivalent when no eligible backends remain.

Never configure "if all backends are unhealthy, route to any node anyway" as an unreviewed default. Fail-open fallbacks push requests into broken systems, risking data integrity or worsening dependency overload. Design degradation explicitly around business safety—for instance, serving read-only cached data during DB outages only where appropriate.

### 12.4. Health checkers themselves can fail

Health-check infrastructure can fail due to DNS, firewalls, client certificates, timeouts, or LB bugs. If every node drops `DOWN` simultaneously while app metrics look normal, inspect **the common probe path**:

- Config drift in `Host` header, path, or TLS/SNI.
- Expired backend certificates.
- Firewall rules blocking the health-checker subnet.
- Proxy deploys dropping required headers/cookies.
- Rate limiters or WAF blocking the health-check User-Agent.

Never restart all Tomcat nodes blindly just because the checker says "unhealthy" before confirming the root cause.

## 13. Health checks for Tomcat with multiple Contexts and Hosts

A single Tomcat instance may serve:

~~~text
http://tomcat-a:8080/orders/
http://tomcat-a:8080/reports/
http://tomcat-a:8080/admin-portal/
~~~

A **TCP check on port 8080** proves only that the Connector is up. **Readiness `/orders/internal/ready`** reflects only the `orders` app's health contract—not whether `reports` or `admin-portal` are healthy.

### 13.1. One upstream pool for multiple WARs

When a proxy routes `/orders` and `/reports` to the same Tomcat nodes while the WARs have independent lifecycles:

- Consider separate health checks and separate logical backend pools, even if backend IPs overlap.
- A node healthy for `orders` whose `reports` deploy failed need not be pulled from `orders` traffic.
- If all apps share core resources and the same failure domain, an aggregate health signal can work if explicitly defined.

Avoid designing instance-wide readiness as "every WAR on the node must be ready" if one minor app outage could needlessly take down the entire cluster.

### 13.2. `Host` headers and virtual hosting

Tomcat routes through an `Engine`/`Host`/`Context` hierarchy. A backend health check omitting the right `Host` can land in `defaultHost` and hit `404` or `200` from an unintended app:

~~~http
GET /orders/internal/ready HTTP/1.1
Host: orders.internal.test
~~~

When using multiple virtual Hosts, configure checkers/proxies to send the exact `Host`. Over HTTPS backends, check **SNI** and hostname verification separately; a matching HTTP `Host` header alone does not guarantee valid TLS certificates.

### 13.3. When a Context redeploys, the Connector stays open

Tomcat can restart or redeploy **a single Context** while the Connector and sibling WARs keep serving. Active HTTP probes hitting the exact Context catch failures invisible to TCP checks.

Subtle trap: a stopped Context returns an HTML `404` error page; checkers must fail on `404`, never treating "any HTTP response" as healthy.

## 14. Distinguishing health endpoints from actuator/management endpoints

Frameworks like Spring Boot expose actuator health endpoints, including readiness/liveness support on newer releases. Yet `/actuator/health` does not automatically equal LB readiness.

Common mismatches:

| Endpoint | What it may reflect | What to verify |
|---|---|---|
| `/actuator/health` | Aggregate of many health indicators | Is it too strict or too lenient for LB routing? |
| `/actuator/health/liveness` | Process/framework state | Does it depend too heavily on external DBs? |
| `/actuator/health/readiness` | Serving readiness per configured indicators | Does it include critical dependencies and draining? |
| Custom `/internal/ready` | App-defined policy | Does it have timeouts, caching, fail-closed design, and full tests? |

In embedded Spring Boot, readiness may be auto-wired; for WARs deployed on external Tomcat, verify actual Actuator integration and URL paths. **Never guess URLs** by blindly prepending `/actuator` to every Context.

Other management endpoints can expose environment variables, stack traces, metrics, or configs. Expose only minimal health signals to LBs, keeping detailed management endpoints behind authentication and network controls.

## 15. Observing health state and real-world impact

An effective dashboard pairs **the load balancer's view** with **the JVM/application's view**. One green box saying "Tomcat up" is never enough.

### 15.1. Metrics and logs to collect

| Group | Data | Used for |
|---|---|---|
| LB state | `UP`/`DOWN`/`DRAIN`/`MAINT`, eligible backend count | Tracking real serving capacity |
| Health checks | Pass/fail, latency, reason, consecutive fails | Separating timeouts, `503`s, and network errors |
| Traffic | RPS per node, active connections, active streams | Spotting skew and traffic drops |
| Errors | `502`/`503`/`504`, upstream resets, retry counts | Separating proxy vs. backend failures |
| Tomcat Executor | Busy/current threads, queue, active requests | Detecting saturation |
| Connector | Connections, error count, request time | Checking accept/processing health |
| JVM | Heap, GC pauses, CPU, thread count, OOM | Explaining transient unreadiness |
| Application | Readiness reason code, DB/pool health, warm-up progress | Pinpointing business-layer causes |
| Sessions | Active sessions, affinity skew, invalidations/failovers | Monitoring user session stability |
| Deployment | WAR version, `startedAt`, `readyAt`, drain duration | Tracing release timelines |

Exact metric/JMX MBean names depend on Tomcat, proxy, and monitoring stack versions. Never assume identical attributes for HTTP/2 streams or readiness across Tomcat releases. On multi-Context external Tomcats, label metrics by **node, Host, Context, backend pool, and build version**.

### 15.2. `502`, `503`, `504` status codes do not identify origin by themselves

| Client HTTP status | Possible source | How to distinguish |
|---|---|---|
| `502 Bad Gateway` | Proxy got invalid response or error from backend | Proxy error logs, upstream connect/reset |
| `503 Service Unavailable` | LB has no healthy backends, app reports unready/overload, or policy | Response origin, LB healthy count, app logs |
| `504 Gateway Timeout` | Proxy waited past timeout on backend | Per-hop timeouts, backend latency/GC/DB |
| `500 Internal Server Error` | App bug or internal server error | Stack trace, request ID, route-specific failures |

Never conclude "Tomcat crashed" from an HTTP status alone. `503` is the expected response of a readiness probe while draining, whereas `503` on user traffic because the entire pool is `DOWN` signals a system-wide outage.

### 15.3. Sample state-transition audit event

~~~text
time=2026-11-28T10:30:00Z
cluster=orders-prod
backend=tomcat-b
transition=UP_TO_DOWN
reason=HTTP_503_READINESS
checks_failed=3
in_flight_requests=12
deployment=orders-2026.11
~~~

This format is illustrative. Avoid writing `Authorization` headers, session IDs, cookies, JDBC URLs with credentials, or business payloads into health logs. If health checks flap frequently, investigate false positives rather than just extending log retention.

### 15.4. Alert on healthy node count, not just total outage

Alert when:

- Eligible backends drop below minimum N+1 redundancy.
- Percentage or duration of `DOWN` nodes crosses threshold.
- Traffic concentrates on remaining nodes and p95/p99 climbs.
- Multiple nodes drop `DOWN` simultaneously (suspect shared dependency).
- A node stays in `DRAIN`/`MAINT` past deadline.
- Nodes pass readiness while business error rates spike.

Alerting only when zero healthy nodes remain leaves operations blind throughout the risky window when the cluster has already lost N+1 fault tolerance.

## 16. Investigation runbook when the LB ejects an instance

When dashboards show `tomcat-b DOWN`, gather evidence systematically:

1. **Identify exact backend:** hostname/IP/port, Context path, `Host` header, deploy version, and node ID.
2. **Identify which check failed:** active HTTP, passive failure, TCP/TLS, or manual maintenance state.
3. **Read failure reason:** timeout, connection refused, TLS error, `401`/`403`, `404`, `500`, or `503`.
4. **Probe endpoint directly from an authorized network zone:** never test through the LB, which could route to a healthy sibling node.
5. **Inspect Tomcat:** process, Connector, Catalina logs, WAR deploy state, busy threads, JVM/GC.
6. **Inspect readiness logic:** state gate, dependency metrics, cache warm-up, drain flag.
7. **Check shared dependencies:** are peer nodes affected too?
8. **Check health config drift:** `Host` header, URL, proxy timeouts, certificates, and allowlists.
9. **Remediate root cause or roll back release** per approved procedure.
10. **Wait for full recovery gates:** `rise` threshold, warm-up, and observation window; verify business metrics post-recovery.

### 16.1. Direct probe passes, yet LB still reports `DOWN`

Possible causes:

- LB probes a **different URL/Host/port**.
- LB uses a shorter timeout than your manual test.
- Checker's IP is blocked by firewall/WAF/Valve while your jump box is allowed.
- Backend speaks HTTPS while checker sends HTTP or wrong SNI.
- LB retains an administrative `MAINT` override.
- Network paths from individual LB nodes to the backend differ.
- Node has not yet accumulated enough passes to reach `rise`.

Inspect **the LB checker's own logs**, not just application logs.

### 16.2. LB reports `UP`, yet users see errors

This is a readiness false positive. Check:

- Does the health endpoint return static `200` without verifying essential conditions?
- Is failure isolated to one route/tenant or only under load?
- Passive error rates per backend.
- Session affinity: are users bouncing to another node and losing sessions?
- Database pools, queues, and thread saturation.
- Too-tight/too-loose timeouts between LB and backend.

Improve readiness accuracy, synthetic probes, and observability rather than blindly raising `fall`.

### 16.3. All nodes get ejected after a deploy

Likely causes:

- Broken WAR deployed everywhere so the health endpoint fails to register.
- Every node stays stuck with `draining=true` after startup.
- Health check path renamed without updating the proxy.
- New auth/security filter accidentally intercepts the health URL with `401`/`302`.
- Incompatible DB migration breaks readiness across every node.
- Shared TLS certificate or `Host` misconfiguration.

Preserve evidence and execute a controlled rollback. Never loop automatic restarts across all nodes when the fault is a shared config or dependency outage.

## 17. Practice labs: per-node testing and recovery

Run these exercises strictly in **authorized lab or staging**, never disrupting live production traffic. Use the `orders` WAR and HAProxy backend from section 6.

### 17.1. Lab 1: Comparing three probe types

Setup:

~~~text
Tomcat A: 10.20.0.11:8080, /orders/health
Tomcat B: 10.20.0.12:8080, /orders/health
Tomcat C: 10.20.0.13:8080, /orders/health
~~~

Test:

1. TCP connect check on the port.
2. HTTP check against root `/`.
3. HTTP readiness check against `/orders/internal/ready`.

Simulate `orders` not yet READY while the Connector still listens. Record which check catches the difference and explain why **TCP passing** does not prove Context readiness.

### 17.2. Lab 2: Thresholds and flapping

In test, make B's readiness alternate `200,503,200,503`. Observe whether the backend drops `DOWN` with `fall=3`, and when `rise=2` brings it back `UP`. Then test consecutive `503` responses.

The goal is understanding **consecutive checks** and hysteresis, not building nondeterministic health endpoints in production.

### 17.3. Lab 3: Draining before deploy

Simulate:

1. Start with all three nodes `READY`.
2. Mark B draining via readiness flag or LB admin state.
3. Verify new requests route only to A/C once the state propagates.
4. Let active requests on B finish within the drain timeout.
5. Redeploy B, wait for Context initialization and readiness `200`.
6. Observe the `rise` threshold and traffic ramp-up.

Record state-transition timings, error counts, in-flight counts, and which steps require operator approval.

### 17.4. Lab 4: Sticky session failover

Establish a session on A and keep `JSESSIONID` in the client. Make A unready and observe the session when the proxy routes to B:

- With local-only sessions, what happens?
- With an external session store or properly configured Tomcat clustering, how does behavior change?
- Do cookie `Path`/`Domain` and `jvmRoute` match proxy stickiness?

Never paste real session IDs or cookie values into public logs or reports.

### 17.5. Lab 5: Business HTTP status is not instance failure

Have the backend return:

~~~text
GET /orders/internal/ready -> HTTP 200
GET /orders/999999        -> HTTP 404
POST /orders              -> HTTP 500 for a simulated bad input
~~~

Verify the LB keeps the backend healthy when active readiness returns `200` and passive rules do not mark `DOWN` on isolated business/input errors. Then configure separate alerts for application errors.

### 17.6. Lab 6: Retry idempotency

In staging, simulate a `POST` that commits on the backend while the client loses the response. Demonstrate duplicate-write risk on proxy retry; then implement an idempotency key with atomic server-side storage and prove repeated requests do not create two records.

### 17.7. Lab 7: Shared dependency outage

Simulate making a critical dependency unavailable so all three instances turn unready. Explain why health checks worked accurately even though the cluster returns `503`. Propose degraded mode, fail-closed behavior, caching, dependency recovery, and alert rules aligned with business risk.

## 18. Manual backend control: `DRAIN`, `MAINT`, and `READY`

During certain maintenance windows or incidents, waiting for probes to flip `DOWN` is not enough; operators need direct control over backend state. Most load balancers expose a management API, socket, or UI for this.

### 18.1. HAProxy Runtime API lab example

Assuming HAProxy **is configured** with a Unix-domain stats/admin socket at `/run/haproxy/admin.sock` and the operator account has appropriate permissions, from an admin terminal **in lab**:

~~~bash
# Put backend B into drain state.
printf '%s\n' 'set server orders_tomcat/tomcat-b state drain' \
  | socat stdio /run/haproxy/admin.sock

# Isolate backend B in maintenance state.
printf '%s\n' 'set server orders_tomcat/tomcat-b state maint' \
  | socat stdio /run/haproxy/admin.sock

# After maintenance and health verification, re-enable.
printf '%s\n' 'set server orders_tomcat/tomcat-b state ready' \
  | socat stdio /run/haproxy/admin.sock
~~~

This syntax belongs to the HAProxy Runtime API supported in modern releases. Before running, confirm support, socket path, exact backend/server names, and privilege level for **your running version**. These commands alter live routing, so never run them in production outside an approved change process.

**Do not confuse `DRAIN` with `MAINT`:**

- `DRAIN` typically stops selecting the server for **new load-balanced sessions**, while allowing existing sticky/pinned sessions to continue depending on mode and config.
- `MAINT` administratively pulls the server out of service for stricter maintenance/isolation; impact on existing connections varies by config.
- `READY` clears administrative drain/maintenance flags; it **does not override** active health checks if the server is genuinely unhealthy.

Thus `state ready` does not magically heal a broken node—it simply allows health/routing policies to evaluate the node normally again.

### 18.2. Protecting the admin socket

The admin socket alters live config and backend states; never bind it on a public TCP listener. Restrict it via file permissions, dedicated service accounts, and audit logging. In container setups, never mount the admin socket into untrusted application containers.

Some Runtime API changes apply only to **in-memory** runtime state and vanish after a restart/reload unless persisted or replayed. Track desired state in your deployment controller/IaC and verify after HAProxy reloads.

### 18.3. When to use health checks vs. admin actions

| Situation | Preferred action |
|---|---|
| Instance encounters organic faults | Active/passive health marks unhealthy, fire alert |
| Sequential WAR rollout | Proactively drain, wait for in-flight, deploy, verify readiness, restore |
| Suspected security compromise | Isolate via maintenance/network controls; never auto-re-enable on probe pass |
| Misconfigured health endpoint | Fix probe and verify; never force-up blindly |
| Planned capacity scale-down | Drain and verify headroom / autoscaling policy |
| Shared dependency outage | Fix dependency / degraded mode; avoid restart storms |

## 19. Common misconceptions

**"TCP port 8080 open means Tomcat is ready."** False. The Connector can listen while Context startup failed; check the application itself.

**"Liveness and readiness must be identical."** False. Liveness asks whether to restart the process; readiness asks whether to route traffic. Readiness should turn `false` during drains while liveness stays `true`.

**"One `503` health check is enough to remove a node."** Not usually. `fall`/`rise` thresholds prevent flapping; tune to detection goals and real systems.

**"Checking the public URL proves every backend node is healthy."** False, because the public LB may route probes to a healthy sibling node. Probes must target each node directly.

**"The proxy moves sessions to another node when one fails."** No. Routing failover does not equate to session replication.

**"Sticky sessions guarantee high availability."** No. Stickiness keeps state in normal operation, yet if a node dies with local-only state, sessions are still lost.

**"Retrying all requests improves reliability."** It can cause duplicate `POST`s, retry storms, and overload surviving nodes.

**"If readiness fails because of the database, restart Tomcat."** Usually counterproductive. A shared dependency outage leaves all restarted nodes still failing.

**"Bring a node right back `UP` on its first `200` probe."** Often risky. Use a `rise` threshold, warm-up verification, and slow start where helpful.

**"`DRAIN` closes all existing connections."** Not across all LBs and modes. Verify sticky/persistent connection handling, in-flight requests, and timeouts.

**"`503` at the client definitely means the app returned `503`."** No. Proxies also emit `503` when no backends remain eligible.

**"Three Tomcat nodes equals triple capacity with no spare margin needed."** No. Capacity also depends on DB limits, session affinity skew, payload mix, and N+1 headroom.

**"No need to pass HTTP `Host` since we already connected to the IP."** Wrong with Tomcat virtual hosting: `Host`/Context mapping can route the probe to a completely different webapp.

**"Passing active `200` checks means no need to monitor business errors."** False. A lightweight health endpoint can pass while business routes fail or break under load.

## 20. Production checklist

- [ ] Know which Context/Host each backend pool serves; health path matches Context path.
- [ ] Never rely solely on TCP checks to infer WAR readiness.
- [ ] Clear definitions exist for liveness, readiness, startup/warm-up, and draining.
- [ ] Readiness reflects genuinely required dependencies with no side-effecting transactions.
- [ ] Probes are bounded by timeouts, lightweight, uncached, and secret-free.
- [ ] Checkers connect directly to the right backend with matching `Host`/SNI/TLS scheme.
- [ ] Health endpoints accessible only from authorized checker networks/identities.
- [ ] Active/passive policies distinguish instance failures from route-level business errors.
- [ ] `fall`/`rise` or equivalent thresholds tested against jitter and GC pauses.
- [ ] Protections exist against flapping, restart storms, and cold reentry (slow start).
- [ ] Surviving capacity handles peak load with one node out, or degraded mode is planned.
- [ ] LB and Tomcat share consistent timeouts and end-to-end request deadlines.
- [ ] Retries bounded; never blindly retry non-idempotent operations.
- [ ] Idempotency keys/deduplication implemented if business flows need safe retries.
- [ ] Sticky sessions, `jvmRoute`, and session replication/external stores intentionally designed.
- [ ] Rolling deploys start with drain, wait for in-flight requests, then stop/redeploy.
- [ ] HTTP/2, WebSockets, and long-lived connections have explicit drain/reconnect plans.
- [ ] Admin `MAINT` overrides cannot be cleared automatically by health probes.
- [ ] Alerts fire when eligible nodes fall below redundancy headroom, before total pool loss.
- [ ] Observability tracks proxy health reasons, error rates, Tomcat busy threads, GC, and downstream latency.
- [ ] Dashboards separate `502`/`503`/`504` generated by proxy vs. application.
- [ ] Runbooks exist for single-node failure, full-pool outage, and shared dependency outages.
- [ ] Direct backend, proxied, failover, session, and rollback flows smoke-tested in staging.
- [ ] Release versions and health transitions recorded in audit logs without cookies, tokens, or secrets.

## 21. Summary of choices by objective

| Objective | Primary mechanism | Key caveat |
|---|---|---|
| Detect crashed Tomcat process | TCP/connectivity check + process supervisor | Does not replace app readiness |
| Route only to request-ready instances | Active HTTP readiness check | Must match Context/Host and status |
| Catch real-world faults under load | Passive error/latency monitoring | Never mark instance down for every HTTP `500` |
| Reduce `UP`/`DOWN` oscillation | `fall`/`rise` hysteresis | Balance detection delay vs. false positives |
| Avoid dropping requests during deploys | Drain + graceful shutdown + readiness | Long-lived connections need timeouts/reconnects |
| Stabilize recovery after restart | `rise` threshold + warm-up + slow start | Watch live business latency |
| Prevent session loss on node failure | Session replication/store or stateless design | Sticky sessions alone are insufficient |
| Prevent duplicate writes on failover | Idempotency + bounded retries | Never retry `POST` blindly |
| Investigate ejected backend | Proxy logs + direct probe + Tomcat/JVM metrics | Never probe through the LB and hit the wrong node |
| Entire pool unready | Shared dependency diagnosis / degraded mode | Avoid fail-open routing or restart storms |

## 22. Key reminders

**A health check is a routing-decision signal, not an all-purpose ping.** For Tomcat, separate live process/Connector, `READY` Context/app, `DEGRADED` partial service, and `DRAINING` before maintenance. An HTTP readiness endpoint returns `200` when eligible for traffic and `503` when not; load balancers must target **the exact backend, Host, Context, and TLS hop**.

Load balancers use **active HTTP checks**, **passive failure detection**, **`fall`/`rise` thresholds**, **maintenance/drain** states, and **slow start** to eject and re-admit instances. Yet removing a node does not solve **session failover, side-effecting request retries, or missing spare capacity**.

During rolling deployments, drain new traffic, let in-flight requests finish, stop/deploy cleanly, wait for full initialization, verify readiness, and bring nodes back step by step. When incidents hit, examine both **proxy** and **Tomcat/Servlet/JVM** perspectives instead of immediately restarting every node or disabling health checks.

## References

- [Apache Tomcat – HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): Connectors, threads, connections, and timeouts.
- [Apache Tomcat – Cluster Configuration](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html): clustering, session replication, and operational limits.
- [Apache Tomcat – Engine Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/engine.html): `jvmRoute` and Host routing.
- [HAProxy Configuration Manual](https://docs.haproxy.org/): active health checks, `http-check`, `rise`/`fall`, `slowstart`, and version-specific backend states.
- [HAProxy Runtime API](https://www.haproxy.com/documentation/haproxy-runtime-api/): `set server ... state`, stats, and admin state control.
- [NGINX – HTTP Health Checks](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-health-check/): active vs. passive checks and edition differences.
- [Apache HTTP Server – mod_proxy_balancer](https://httpd.apache.org/docs/2.4/mod/mod_proxy_balancer.html) and [mod_proxy_hcheck](https://httpd.apache.org/docs/2.4/mod/mod_proxy_hcheck.html): balancing and active checks.
- [Kubernetes – Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): probe semantics in orchestrators.

Configurations and numbers in this lesson are educational examples. Always consult docs for **your exact Tomcat, reverse proxy, JDK, framework, and orchestrator versions** before applying them. Focus on sound instance ejection/recovery policies and application stability—not just turning dashboard lights green.
