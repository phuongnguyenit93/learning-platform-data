# Checking Status Instead of Exposing the Full Management Interface

## 1. Goal: Observe Enough to Operate Without Exposing Excess Admin Privileges

Apache Tomcat is a servlet container for Java web applications. Beyond user-facing HTTP Connectors, an instance may also include Tomcat Manager, Host Manager, JMX, monitoring agents, debug ports, and process-control mechanisms. These interfaces serve different purposes and **must not all be exposed publicly merely so a monitoring system can tell whether Tomcat is running**.

A load balancer usually only needs to know: "Is this backend ready to accept new requests?". Kubernetes additionally needs a signal for "Is this process still alive?" and possibly "Has the application finished starting up?". Operations teams may need metrics on threads, requests, GC, and sessions. Those needs do not mean giving a monitor permission to deploy WARs, undeploy Contexts, access remote JMX, or alter server configuration.

**Design principle:** provide a **minimal health/status endpoint with a clear contract**, placed behind appropriate network boundaries and permissions; keep it separate from administrative interfaces capable of mutating state. When real administrative operations are needed, use a dedicated channel with strong authentication, authorization, and auditing.

This lesson explains how to choose which status signals to check, implement a Servlet health endpoint, integrate reverse proxies/Kubernetes/load balancers, protect Tomcat Manager/JMX, and troubleshoot in production.

## 2. Why Not Use the Tomcat Manager Interface for Every Health Check?

The Tomcat Manager web application provides operational functions such as listing applications, viewing status, and deploying or managing Contexts depending on granted roles. Host Manager handles operations related to virtual hosts. They are **administrative interfaces**, not inherently public health APIs.

Common paths if administrative applications are deployed:

| Path or Component | Functional Group | Risk When Access Is Broadened |
|---|---|---|
| `/manager/html` | HTML Manager interface | If credentials/roles leak, can lead to unintended deployments |
| `/manager/text/*` | Text Manager API, role-dependent | Automated deploy/undeploy can be abused |
| `/manager/status` | Status information via Manager app | Can expose configuration, resources, and operational data beyond a health check |
| `/host-manager/html` | Virtual host management | Sensitive host-configuration modification privileges |
| JMX remote | Container/JVM MBeans and potential management actions | Exposes internal details or MBean manipulation rights |
| JDWP/debug | Debugger-level program inspection/control | Unsuitable for access from untrusted networks |

A URL containing the word "status" **is not automatically safe to make public**. For example, `/manager/status` is still part of the Manager application; it enforces role policies and can expose deeper operational details than an HTTP health endpoint returning only `UP` or `NOT_READY`.

If Manager/Host Manager are unused, the best option is **not to deploy** those web applications. If required, keep them on a management network, enable HTTPS and proper authentication, restrict roles, and monitor activity. Never weaken Manager policies just to make probe requests easier for a monitor.

## 3. Diagram Separating User Traffic, Health Checks, and Administration

A reference architecture:

~~~text
                           Internet
                              |
                              | HTTPS :443
                              v
                  [Reverse proxy / WAF]
                              |
                    public HTTP routes
                              |
                              v
                  [Tomcat /shop Context]
                              ^
                              |
                    private health path
                              |
                 +------------+-------------+
                 |                          |
       [Load balancer probe]      [Monitoring / collector]
                 |                          |
                 +--- read-only, minimal ---+

              [Admin / bastion / VPN]
                           |
             strong auth + RBAC + audit
                           |
                 [Management interface]
                  (only if truly needed)
~~~

Each path should be controlled independently:

- **End users:** access published applications via the reverse proxy, never reaching Manager or debug endpoints.
- **Health checkers:** only need an answer to one status question, usually via GET to a network-protected path.
- **Metrics collectors:** read metrics with least privilege, possibly at a separate endpoint or via a secured exporter.
- **Administrators:** act only after authentication, approval, and over the management network.

In many systems, health checks and metrics are queried from internal networks using distinct credentials. Never reuse credentials holding `manager-script` or `manager-gui` for a probe that only checks whether an application is READY.

## 4. Three Signals: Liveness, Readiness, and Startup

A single HTTP 200 cannot answer every operational question. Three common signals:

| Signal | Question | What to Do on Failure? | What Not to Check |
|---|---|---|---|
| **Liveness** | Can the process/application still keep running? | Consider restarting after consecutive failures reach threshold | Network dependencies that may fail transiently |
| **Readiness** | Is this instance ready to accept new user requests? | Remove instance from routing/load-balancer pool | Dependencies not essential to the served functionality |
| **Startup** | Has this instance completed required initialization? | Wait within the startup budget, then handle init failure | Requiring early responses while WAR/JSP/caches initialize |

Liveness should not query the database on every probe. If the database drops connectivity for five minutes, continuously restarting every Tomcat node usually just increases recovery load. Readiness can reflect loss of an essential dependency per policy; the instance is marked unready without restarting just because an external service is down.

Startup probes are helpful for applications with long initialization times, such as loading caches or running controlled warm-ups. They prevent liveness from declaring an application "dead" too early while it is still initializing.

These terms are popularized by Kubernetes, though the same concepts apply to service managers and load balancers outside Kubernetes.

## 5. "Tomcat Is Running" Differs from "Web Application Is Ready"

An instance can be in different states:

1. The JVM process exists.
2. The Connector socket has bound and accepts TCP.
3. The HTTP parser can return responses.
4. Context `/shop` is deployed, and Servlets/Filters/Listeners have initialized.
5. Required dependencies of `/shop` such as datasource, cache, or IAM respond.
6. An actual business flow can serve requests successfully within the latency budget.

`systemctl is-active tomcat` confirms the service manager sees the unit as active, **not** that the Context is ready. A TCP connect to 8080 only proves a listener exists. A 200 response on `/` may be served by the ROOT web application or `DefaultServlet`, while Context `/shop` failed startup.

Therefore, health checks for routing should check **the exact Context/path and readiness conditions**. If one Tomcat instance hosts multiple Contexts, decide between per-Context readiness and aggregated readiness. Never let application A's health endpoint return 200 on behalf of application B.

## 6. HTTP Contract for a Minimal Health Endpoint

One design can use:

~~~text
GET /shop/internal/health/live
GET /shop/internal/health/ready
~~~

Example contract:

| Endpoint | Condition | Response |
|---|---|---|
| `/internal/health/live` | Servlet/Context can serve minimal requests | `204 No Content` or `200 OK` |
| `/internal/health/ready` | App meets criteria to accept new requests | `200 OK` with short body `READY` |
| `/internal/health/ready` | Still initializing, draining, or essential dependency failed | `503 Service Unavailable` with short body `NOT_READY` |

Choose status codes matching your real probe's contract. `204` suits liveness because no body is needed; some monitors accept only `200`, so check tool settings before deploying. Never rely on `302 Redirect`, an HTML login page, or a default page as a "healthy" signal.

Health responses should:

- Have short execution times and bounded resources.
- Never create an `HttpSession` or mutate business data.
- Never leak Tomcat/Java versions, internal paths, secrets, stack traces, or account lists.
- Avoid stale caching on proxies or CDNs; consider `Cache-Control: no-store`.
- Express clear failure states properly interpreted by monitors.
- Be accessible only from sources authorized to probe.

HTTP 200 should not mean "everything in the entire ecosystem is perfect." The contract must describe **dependencies strictly required for the instance to accept requests**, avoiding making readiness overly brittle to auxiliary systems.

## 7. Liveness and Readiness Servlet Example

Example using the Jakarta Servlet namespace, suited for Tomcat branches supporting `jakarta.servlet`. Create a simple Servlet without needing Tomcat Manager:

~~~java
package com.example.ops;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

@WebServlet(urlPatterns = {
        "/internal/health/live",
        "/internal/health/ready"
})
public class HealthServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {

        response.setHeader("Cache-Control", "no-store");
        response.setHeader("X-Content-Type-Options", "nosniff");
        response.setContentType("text/plain; charset=UTF-8");

        if ("/internal/health/live".equals(request.getServletPath())) {
            response.setStatus(HttpServletResponse.SC_NO_CONTENT);
            return;
        }

        Object value = getServletContext().getAttribute("health.ready");
        boolean ready = value instanceof AtomicBoolean
                && ((AtomicBoolean) value).get();

        response.setStatus(ready
                ? HttpServletResponse.SC_OK
                : HttpServletResponse.SC_SERVICE_UNAVAILABLE);
        response.getWriter().write(ready ? "READY" : "NOT_READY");
    }
}
~~~

Characteristics:

- **Does not call** `request.getSession()`, so the endpoint never creates sessions.
- Liveness returns a minimal response only; it does not access the database.
- Readiness reads its state from an `AtomicBoolean` bound to the application.
- If state is absent, readiness defaults to **false**, preventing READY before initialization.
- Responses contain only status codes and fixed text, leaking no internals.

This is an **illustrative skeleton**, not a complete monitoring system. Who updates `health.ready` is the critical next design piece. Set the flag to true only after initialization succeeds, and flip it to false when the instance can no longer serve—never hardcode unconditional true.

## 8. Who Decides Readiness? Lifecycle States and Dependencies

A simple approach initializes a flag at application startup:

~~~java
package com.example.ops;

import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.atomic.AtomicBoolean;

@WebListener
public class HealthLifecycle implements ServletContextListener {

    private final AtomicBoolean ready = new AtomicBoolean(false);

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        context.setAttribute("health.ready", ready);

        // Real bootstrap sets ready=true once essential
        // components have initialized successfully.
        // Do not set true before that verification step.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ready.set(false);
    }
}
~~~

This example **intentionally keeps readiness false** until application bootstrap confirms readiness. Copying it verbatim without updating the flag will always return 503 for readiness. Production needs a component holding initialization state and updating it thread-safely.

Suggested states:

~~~text
STARTING -> READY -> DRAINING -> STOPPED
               |
               +-> NOT_READY (essential dependency failure)
               |
               +-> READY (dependency recovered)
~~~

An `AtomicBoolean` suits a two-state example, whereas real applications may want a state machine with reasons and timestamps for internal logs/metrics. Do not expose all those details to public endpoints or proxy health probes.

**Important:** `contextDestroyed()` typically runs as the Context is already stopping; it does not replace draining from the load balancer before shutdown. For rolling deployments, mark `DRAINING`/`NOT_READY` earlier and wait for in-flight requests.

## 9. Which Dependencies Should Readiness Check?

There is no single dependency list for every application. A static-content read API has different requirements from an order-processing system requiring database writes.

Decision matrix:

| Component | Potentially Readiness-Relevant? | Notes |
|---|---|---|
| Application bootstrap | Yes | Until essential config/classes/resources load, not READY |
| Database required for core business flows | Yes, if losing connectivity prevents serving | Do not run heavy queries on every probe |
| Redis/cache with safe fallback | Probably not | If the service still operates when cache fails, avoid pulling all nodes |
| Auxiliary email/notification | Usually not | Email failure should not mark the entire API unready |
| External analytics tools | Usually not | Do not let external outages take down readiness across all nodes |
| Required disk/files | Possibly | Use bounded checks; never scan huge filesystems |
| Sustained thread pool/resource saturation | Possibly | Use thresholds and hysteresis; avoid reacting to brief spikes |

One hazard: if a shared database fails and **every** Tomcat node marks itself `NOT_READY`, the load balancer may have zero backends left. That may accurately reflect inability to serve, but you must design graceful degradation, error responses, and recovery strategies rather than auto-restarting every node.

Readiness should reflect **ability to fulfill the application's core contract**, not every secondary metric. If only one API subset is down, it is often better to return controlled errors on that subset while keeping remaining functions available.

## 10. Probes Must Be Light, Fast, Bounded by Timeouts, and Non-Amplifying

Suppose a load balancer probes 30 nodes twice per second. If each readiness check runs a heavy database query, health checks alone generate dozens of queries per second even with zero users.

A good check:

- Reads cached state or a snapshot updated periodically in the background.
- Uses short timeouts with a clear total time budget.
- Never blocks indefinitely on JDBC pools or HTTP clients.
- Never holds locks shared with business requests for long durations.
- Never spawns new threads per probe request.
- Causes no side effects such as creating orders, clearing caches, or running migrations.
- Does not emit INFO logs for every probe if noisy; still logs state transitions and major errors.

Example strategy:

~~~text
Background readiness checker
  - Evaluates required conditions every 10 seconds
  - Each operation has a finite timeout
  - Writes result and timestamp to shared atomic state

GET /internal/health/ready
  - Reads cached state only
  - Responds in a few milliseconds unless JVM is stalled
~~~

If cached state becomes stale (e.g., the background task stopped), define an explicit policy: return `NOT_READY` or a safe degraded state. Never let a `READY` result persist indefinitely if the checker has died.

You can use **hysteresis**: require multiple consecutive failures before flipping to `NOT_READY`, and multiple consecutive successes before returning to `READY`. This reduces flapping on intermittent dependencies without delaying serious outage detection beyond SLOs.

## 11. Never Use Liveness to Check the Database

A common mistake:

~~~text
Liveness probe -> SELECT 1 FROM database
Database downtime -> liveness 503
Orchestrator -> restarts Tomcat
Tomcat startup -> rebuilds pools, hammers DB continuously
All nodes restart simultaneously -> load escalates further
~~~

If the database experiences a transient outage, the JVM and Servlets may still be operating normally. Restarting rarely fixes an external database failure. Readiness or incident alerting—alongside application retries/circuit breakers—is where service dependency health belongs.

Liveness should fail only when the application is in an **unrecoverable state** or there is strong evidence that restarting is the right remedy. A liveness request timing out due to thread-pool saturation can signal investigation, though brief transient overloads and recovery behavior must also be weighed.

Do not make liveness identical to readiness merely to reduce endpoint count. That pattern can trigger restart loops when failures originate outside Tomcat.

## 12. Startup Probes for Slow-Starting Applications

Tomcat may report its Connector listening while a Context is still unpacking a WAR, building datasources, compiling JSPs, or bootstrapping. For slow-starting apps, avoid declaring the JVM broken simply because readiness is not yet green.

A startup probe is designed to succeed only once initialization completes. In Kubernetes, a `startupProbe` delays applying liveness/readiness checks until it passes, per Pod configuration. Exceeding the startup budget restarts the container.

A startup probe is not a way to mask hung startups forever. Measure p95/p99 startup duration, set appropriate thresholds, and fail fast if startup genuinely hangs. You can share the readiness endpoint for startup if the two-state contract fits, noting that readiness may later drop during temporary dependency outages.

If startup runs long migrations or synchronous external service calls, re-evaluate the bootstrap design rather than merely cranking up probe timeouts.

## 13. Kubernetes Liveness, Readiness, and Startup Example

Suppose `shop.war` is deployed at Context `/shop`, with Connector listening on port 8080 inside the Pod:

~~~yaml
containers:
  - name: shop-tomcat
    image: registry.example.com/shop-tomcat:approved-version
    ports:
      - containerPort: 8080

    startupProbe:
      httpGet:
        path: /shop/internal/health/ready
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 30

    livenessProbe:
      httpGet:
        path: /shop/internal/health/live
        port: 8080
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3

    readinessProbe:
      httpGet:
        path: /shop/internal/health/ready
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
      successThreshold: 1
~~~

This is a Pod spec fragment, not a complete Deployment. `registry.example.com` and the image tag are illustrative placeholders.

With the `startupProbe` above, the theoretical budget by check count is roughly 30 × 5 seconds, though actual request timing depends on kubelet scheduling, timeouts, and container state. Do not treat this as a strict 150-second guarantee.

If the Context is deployed at `/` instead of `/shop`, probe paths must change accordingly. Verify the path directly on the Pod backend before rollout.

**Security note:** Kubernetes probes reach the Pod directly, whereas whether the endpoint leaks externally via Service, Ingress, NodePort, or load balancer depends on network configuration. Never expose `/internal/health/*` through Ingress just because kubelet needs to call it.

## 14. Readiness with Non-Kubernetes Load Balancers

In VM or bare-metal environments, a load balancer can periodically call a dedicated endpoint, for example:

~~~text
Backend target: 10.20.10.5:8080
Request: GET /shop/internal/health/ready
Expected status: 200
Source: monitoring/load-balancer subnet
Timeout: bounded
Failure threshold: 3 consecutive failures
Recovery threshold: 2 consecutive successes
~~~

Numbers are illustrative and should match SLOs and deployment durations. If a load balancer checks only the TCP port, it cannot tell whether Context `/shop` actually deployed. Use HTTP health checks on the exact application path when making routing decisions.

Specify the right HTTP Host header if the server uses virtual hosts. Probing by IP with the wrong Host header may hit the ROOT app or default Host instead of checking the target application.

When a backend becomes `NOT_READY`, the load balancer should stop sending **new** requests per pool rules, while in-flight requests must be drained per infrastructure capabilities. Do not assume marking unhealthy automatically finishes all open requests.

## 15. Protecting Health Paths at the Reverse Proxy

If `/shop/internal/health/ready` is meant only for the load balancer calling backends directly, public reverse proxies can **block** this path instead of forwarding it like user APIs.

Conceptual Nginx snippet:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    # Certificate/TLS settings configured separately.

    location ^~ /shop/internal/health/ {
        return 404;
    }

    location /shop/ {
        proxy_pass http://shop_tomcat_backend;
        # Add forwarded headers per trusted proxy policy.
    }
}
~~~

This is a fragment, not a standalone Nginx config. `return 404` keeps the endpoint off the public hostname; load balancers/monitors needing health checks must use a **dedicated internal path** permitted by firewall/ACL.

If the reverse proxy itself runs upstream health checks, configure a separate policy: allow only monitor IPs on a restricted path, or use the proxy's native upstream health-check feature. Do not copy a health-blocking snippet verbatim and then wonder why probes routed through the proxy also receive 404.

Do not place health endpoints behind application login redirects without checking probe requirements. Many probes treat redirects or login pages as unhealthy/unready. Design network/identity protections specifically for monitors instead of issuing admin sessions just to get HTTP 200.

## 16. Do Health Endpoints Need Authentication?

There is no single rule for every infrastructure:

- **Inside a strictly source-restricted backend/Pod network:** endpoints may return minimal status without user login, if security policy allows.
- **Over shared networks or across trust zones:** consider TLS/mTLS, dedicated health-checker credentials, API gateway policies, or proxy auth.
- **Sensitive detailed status:** isolate into a separate metrics/diagnostics endpoint with authorization rather than sharing the readiness URL.
- **Zero-trust environments:** apply service-to-service probe identities and ensure probing infrastructure supports them.

Even without login, health endpoints **should not be reachable from the Internet unless necessary**. Network ACLs remain a mandatory backend boundary.

Specifically, never grant `manager-gui`, `manager-script`, or personal admin accounts to monitors. If a tool only needs GET status, granting administrative roles introduces disproportionate risk.

If authentication is used on probes, test credential rotation, timeouts, certificate errors, and expired-credential behavior. A monitor losing auth can cause load balancers to pull healthy backends; dashboards must distinguish probe auth failure from genuine application unhealthiness.

## 17. Minimizing Returned Information

Compare two responses:

**Should not be returned publicly:**

~~~json
{
  "status": "DOWN",
  "tomcatVersion": "11.x",
  "javaVersion": "some-build",
  "databaseHost": "db-prod.internal",
  "jdbcUrl": "jdbc:postgresql://db-prod.internal/orders",
  "activeUsers": 712,
  "stackTrace": "..."
}
~~~

**Sufficient for a simple readiness probe:**

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: text/plain; charset=UTF-8

NOT_READY
~~~

Probe responses must not disclose:

- File paths, Context structure, or internal packages/classes.
- Database IPs/hostnames and private resources.
- Secrets, tokens, credentials, cookies, or session IDs.
- Session lists, usernames, emails, or role details.
- Stack traces and exception messages that may contain sensitive data.
- Detailed CPU, heap, thread dumps, or system specs when callers only need status.

For investigations, details belong in logs/metrics **on a separate protected channel**, tied to correlation IDs and auditing. Never dump failure reasons into HTTP health bodies hoping firewalls will always catch them.

## 18. Distinguishing Health Endpoints, Metrics Endpoints, and Diagnostics

| Endpoint Type | Content | Who Needs Access? | Principle |
|---|---|---|---|
| Health/liveness | Minimal liveness state | Orchestrator | Fast, simple, reveals no internal info |
| Readiness | Whether new requests can be accepted | Load balancer/orchestrator | Essential conditions only, bounded timeout |
| Metrics | Request rate, latency, threads, pools, GC, session count | Monitoring collector | Private network, read auth, no PII |
| Diagnostics | Thread dumps, heap, config, internal logs | Approved operator | High privilege, controlled invocation |
| Management | Deploy, undeploy, reload, modify resources | Administrator | RBAC and audit; never used as health |

`/metrics` or exporters usually reveal far more than status. Never publish all metrics just because one metric is named `up`. Collecting from MBeans, JMX exporters, OpenTelemetry, or framework actuators must align with security boundaries.

A diagnostics endpoint capable of triggering thread dumps or heap dumps must not be polled continuously as a health check: such operations are heavy, expose sensitive data, and degrade performance.

## 19. JMX Is for Deep Observation, Not a Public Status Channel

Tomcat exposes MBeans for container components and the JVM, queryable via JMX when configured. JMX helps track thread pools, Connectors, request processing, sessions, and other resources. However, enabling remote JMX on untrusted networks is a major security decision.

Controls to apply if JMX is needed:

1. Prefer local collection via an agent/exporter or controlled channel.
2. If remote JMX is unavoidable, restrict bind address and sources via firewall, VPN/bastion, or private management network.
3. Enable TLS and authentication where supported, managing credentials/certificates independently.
4. Control **all associated RMI ports**; do not open only one port while overlooking secondary ports.
5. Audit which MBeans expose state-changing operations; never assume JMX is read-only by default.
6. Log and monitor access to the administrative channel.

`jcmd`, `jstack`, or equivalent JVM tools assist local investigation in authorized environments, though outputs can contain sensitive data or impact performance. Never wrap debug tools or JMX admin into web endpoints just for convenient monitoring.

## 20. When Can Tomcat Manager Status Be Used?

If an organization already operates the Manager application under secure policy, it includes status views and distinct roles; for instance, `manager-status` is designed for viewing status within Manager on supported versions. Even so:

- Manager remains an **administrative web application** deployed on the instance.
- Status visibility may be broader than a 200/503 health check.
- Manager credentials must be protected, rotated, monitored, and never over-privileged.
- If the sole goal is checking `/shop` readiness, Tomcat Manager's status may not reflect `/shop`'s business dependencies.

Therefore, it is often better **not to deploy Manager** on instances serving only production traffic if unnecessary. To verify the Tomcat framework/ports, use process/Connector checks; to verify business readiness, use a health endpoint inside the Context. The two layers complement each other.

Never build a script using `manager-script` to call deploy/list commands as a routine health check. Least privilege demands monitors see only the exact data required.

## 21. Checking Tomcat Process and Connector Without Manager

On Linux, basic local checks can use the service manager and sockets:

~~~bash
systemctl is-active tomcat
ss -ltnp
curl -i --connect-timeout 2 \
    http://127.0.0.1:8080/shop/internal/health/ready
~~~

Service name `tomcat`, port 8080, and Context `/shop` are examples. Many setups use `tomcat10`, `tomcat11`, container runtimes, or custom service names. `ss` may require privileges to display process owners.

These three checks answer three distinct questions:

- `systemctl is-active`: whether the service manager sees the unit as active.
- `ss -ltnp`: which sockets are listening on which IPs/ports.
- `curl`: whether a specific Context responds according to its health contract.

If the goal is solely deciding whether the load balancer should route new requests to a node, `curl` against the readiness endpoint may suffice. If investigating an outage, combine process, listener, Catalina logs, JMX/metrics, and application logs via separate admin tools.

Never expose local admin commands over HTTP endpoints for remote callers.

## 22. Correctness When Placing Health Checks in a Multi-App Context

One Tomcat instance may host:

~~~text
Tomcat Host
├── /shop
├── /billing
├── /reports
└── /
~~~

Suppose `/shop` is ready while `/billing` has a broken datasource. `/shop`'s health endpoint cannot attest that `/billing` is ready.

Two models exist:

**Per-application:** each Context exposes `/internal/health/ready` and the load balancer routes based on the specific service's result. This is usually clearest when apps have independent lifecycles and dependencies.

**Instance-aggregated:** a component monitors multiple Contexts and outputs an aggregate state. If used, define whether "all must be READY" or "only mandatory apps," and prevent an optional Context failure from pulling the entire instance out of the pool.

A 200 probe from default ROOT only proves ROOT is responding. Never infer all other WARs deployed cleanly. Check HostConfig logs and per-Context endpoints during startup investigations.

## 23. Protecting Health Checks from Becoming a DoS Target

An unauthenticated endpoint can still receive high request rates. When multiple scrapers/monitors poll rapidly, or external clients send bursts, the endpoint can contend with business requests for resources.

Principles:

- Isolate allowed monitor sources using network ACLs or proxy policies.
- Keep bodies tiny, skip heavy checks, and avoid large allocations.
- Use cached snapshots so requests do not open TCP/JDBC connections each time.
- Tune probe interval, timeout, and `failureThreshold` appropriately for replica count.
- With multi-layer monitors, avoid hammering the same dependency excessively.
- Consider connection/rate limits at the edge for health paths where suitable.
- Do not log every probe indefinitely into detailed access logs if it creates noise/storage bloat; keep metrics and state-change logs.

A "super-accurate" health endpoint taking 10 seconds to run 20 dependency checks is often less useful than a background-updated readiness flag. Probes must reflect system health without causing a new health incident.

## 24. Drain, Shutdown, and Rolling Deployment

During a rolling deployment, a Tomcat node should stop receiving new requests **before** shutdown begins:

~~~text
READY
  |
  | Operator / orchestrator requests drain
  v
DRAINING -> readiness = 503
  |
  | Load balancer stops sending new requests
  | Wait for in-flight requests within grace period
  v
Stopping Context / Tomcat
  |
  v
STOPPED
~~~

Do not rely on `contextDestroyed()` flipping the flag to false to orchestrate the entire drain, as that callback may fire after shutdown is already underway. A deployment controller, signal handler, or lifecycle hook should mark `DRAINING` earlier.

In Kubernetes, `preStop` and `terminationGracePeriodSeconds` participate in this flow, though exact behavior must be tested alongside readiness updates, endpoint propagation delays, load balancers, and application versions. `preStop` does not automatically guarantee all requests have drained.

For in-memory sessions and long-lived requests, also consider sticky sessions, WebSockets/streaming, timeouts, and session persistence. Health/status endpoints do not by themselves solve session loss during redeploy.

## 25. Positive and Negative Testing

A test plan must prove both **accurate reporting** and **enforced access boundaries**.

### Internal Checks

~~~bash
curl -i --connect-timeout 2 \
  http://127.0.0.1:8080/shop/internal/health/live

curl -i --connect-timeout 2 \
  http://127.0.0.1:8080/shop/internal/health/ready
~~~

Example expectations: liveness returns 204; readiness returns 200 when ready and 503 when unready. If the health path sits under a global authentication Filter, adjust the Filter policy specifically rather than disabling auth across the entire application.

### External Checks

~~~bash
curl -i --max-time 3 \
  https://shop.example.com/shop/internal/health/ready

curl -i --max-time 3 \
  https://shop.example.com/manager/html
~~~

Run commands only against endpoints you own or are authorized to test. Example policy expectations: private health is not exposed via the user-facing hostname; Manager is neither deployed nor reachable from the Internet.

A 404 response from a public proxy may represent intentional blocking. If the backend is down, a public 404 does not prove readiness; test the private internal access path separately.

### State-Transition Checks

1. Application initializing: readiness `NOT_READY`.
2. Bootstrap complete: readiness `READY`.
3. Non-essential dependency fails: readiness still reflects the serving contract without failing blindly.
4. Essential dependency fails: readiness `NOT_READY` per policy; liveness is not unreasonably dragged down.
5. Dependency recovers: readiness `READY` after appropriate recovery threshold.
6. Drain: readiness flips false before stop.
7. Another Context on the same instance fails: individual app health is not conflated.
8. Monitor credentials expire: alerts reflect probe auth failure rather than falsely diagnosing app death.

## 26. Common Errors

| Symptom | Possible Cause | Check Steps |
|---|---|---|
| `/` returns 200 yet users get 503 | ROOT app or Connector alive; business Context unready | Probe the exact Context, deploy logs, and dependencies |
| Probe gets 302 to login | Health path hits mandatory auth Filter | Separate network policy and monitor auth |
| Probe returns 404 | Wrong context path, URL mapping, or proxy blocking | Compare direct backend vs. public route |
| Probe returns 401/403 | Monitor lacks credentials or blocked by ACL | Check probe identity and policy |
| Probe returns 200 while app is badly broken | Endpoint hardcodes UP without updating readiness | Build a readiness contract and state updates |
| Every node restarts when DB fails | Liveness checks the dependency | Separate liveness from readiness |
| Readiness flaps continuously | Timeout too short, dependency spikes, missing hysteresis | Measure latency, cached checks, fail/recover thresholds |
| Health requests overload the DB | Every probe runs heavy queries | Use snapshots or lightweight timeout-bounded checks |
| Kubernetes Pod running yet gets no traffic | Readiness 503, Service selector, or network policy error | Check probes and Endpoints/EndpointSlice |
| Monitor succeeds yet public endpoint leaks info | Health/metrics paths pass through Ingress/Proxy | Check ACL, routing, and response body |
| Manager still reachable from Internet | Manager webapp still deployed; incomplete ACL/auth | Restrict sources, roles, or remove Manager |
| Tomcat healthy yet proxy–backend mTLS fails | Trust/certificate mismatch between hops | Check TLS and proxy/Tomcat logs |
| JMX reachable despite removing Manager | JMX is a separate admin listener | Check JVM flags, ports, and firewalls |
| Liveness times out on GC pause | Brief JVM pause or overload | GC logs, CPU, timeout, and consecutive threshold |

Diagnose in order: **probe path and caller source → firewall/proxy → Connector → Host/Context → health Servlet → readiness state → dependency → logs/metrics**. If the TLS handshake fails, the HTTP health servlet never receives a request; tweaking Servlet logic will not fix a TLS-layer failure.

## 27. Logging and Metrics to Support Minimal Status

Returning minimal output from the endpoint does not mean operations lack visibility. Move details into controlled metrics/logs:

- `health_ready`: current READY state (0/1), optionally labeled by app/node.
- `health_transitions_total`: state transition count.
- `health_check_age_seconds`: age of the latest dependency snapshot.
- `http_requests_total` and latency: actual workload traffic.
- Tomcat busy/current threads, connection counts, and error counts per exporter capabilities.
- JVM heap, GC pauses, threads, and process restarts.
- Failed Context deploy counts or startup time.
- JDBC pool errors and essential dependency timeouts.

Keep metric label cardinality bounded. Never put session IDs, request IDs, or usernames in metric labels, which can explode time-series counts and leak data. For health logs, prefer logging **state transitions and normalized reasons** rather than logging every probe.

Deeper diagnostics such as thread dumps, SQL exceptions, and stack traces belong on authorized channels, never inside `/ready`'s body.

## 28. Access and Network Policy for Remote Administration

To protect a production Tomcat instance:

| Component | Who May Access | Recommended Controls |
|---|---|---|
| App HTTP/HTTPS | Business-authorized users | Reverse proxy/WAF, TLS, app authentication and authorization |
| Liveness/readiness | Orchestrator/load balancer | Network ACL, minimal response, timeouts |
| Metrics | Monitoring collector | Private network, read authentication/authorization |
| Manager/Host Manager | Operators with specific duties | Do not deploy if unused; VPN/bastion, RBAC, audit |
| Remote JMX | Approved admin/monitoring tools | Restrict bind/ports, TLS/auth, and MBean controls |
| JDWP/debug | Operators in controlled maintenance | Never open publicly; time-bounded use |
| AJP | Corresponding proxy if needed | Private backend network, proper secret/attribute config |

A good policy lists **authorized subjects, purpose, privileges, ports, expiration, and owners**. Review administrative permissions periodically; never retain default Manager accounts or script roles under the excuse "monitoring needs it" when a simple status endpoint suffices.

When using Tomcat Manager for deployments, never allow admin credentials to appear in pipeline logs, URL queries, shell history, or dashboards. Maintain rotation and auditing for deploy/undeploy actions.

## 29. Production Deployment Checklist

**Design**

- Distinguish process liveness, application readiness, and startup.
- Target the right Context endpoint rather than substituting ROOT or Manager status.
- Explicitly define essential dependencies and `READY`/`NOT_READY` transition rules.
- Avoid heavy network/database calls on every probe.
- Keep responses brief, free of secrets, stack traces, or system details.
- Default to `NOT_READY` prior to bootstrap completion.

**Security**

- Never expose Manager, Host Manager, JMX, or JDWP merely to check health.
- Remove management webapps when operationally unnecessary.
- Protect health/metrics by network and data sensitivity.
- Never grant admin roles to read-only monitors.
- Verify public proxies/Ingress do not accidentally expose private health paths.
- Trust forwarded headers only from properly configured trusted proxies.

**Operations**

- Tune timeout, period, `failureThreshold`, and `recoveryThreshold` sensibly.
- Use a startup probe for controlled slow-starting apps.
- Test 200/204 when healthy and 503 when unready.
- Run negative access tests from unauthorized sources.
- Transition to `DRAINING` before stopping nodes; verify rolling deployments.
- Monitor state transitions, snapshot age, request latency, and dependency errors.
- Maintain runbooks for investigating probe failures due to auth, network, or TLS.

## 30. Conclusion

To determine whether Tomcat can serve requests, most systems only need **a clear health/readiness contract**, without exposing Tomcat Manager or JMX admin rights. A Connector returning HTTP 200, a running JVM, or Manager reporting status each reflect only one slice of truth; application readiness must be tied to the specific Context and its essential serving conditions.

Secure design means **observing with least privilege and administering over isolated channels**: lightweight health endpoints reporting accurate status within allowed networks; metrics/diagnostics over secured monitoring channels; and deploy/debug interfaces restricted to authorized operators. This lets operations teams monitor and recover Java applications on Tomcat without inadvertently widening the production attack surface.