# Distinguishing Process State from Application Health

Apache Tomcat can show `active (running)` in systemd, the Java process can have a PID, and port 8080 can still be in the `LISTEN` state, while users cannot log in, the application returns 503, or the newly deployed WAR fails. These signals do not contradict each other: **a running process** is only one part of **application health**.

A production system needs to distinguish the state of the operating system, JVM, Connector, Catalina Engine/Host/Context, Servlet code, dependencies such as the database, and the actual outcome users receive. This is the foundation for designing **liveness**, **readiness**, **startup probes**, load balancer HTTP health checks, metrics, alerts, and recovery runbooks.

This lesson explains how to identify healthy/unhealthy layers, write health endpoints on Tomcat, avoid restarting for the wrong cause, and verify the service after deployment or when a node experiences an incident.

## 1. Process alive does not equal application healthy

| Layer | Question | Signal | What is not yet proven |
|---|---|---|---|
| Operating system | Is the Java process still running? | PID, exit status, service state | Servlets are still serving requests |
| JVM | Is the JVM still operating? | Uptime, heap, GC, threads | WAR has deployed successfully |
| Connector | Is the port accepting connections? | TCP LISTEN, TLS handshake, HTTP status | Correct Context and business functionality |
| Catalina Context | Has the application started? | Deployment logs, Context state | Dependencies and controllers have no errors |
| Application | Can it process requests? | Health response, request success, latency | Every feature is working properly |
| Dependency | Are DB, queue, auth service usable? | Connection pool, test query, broker metric | All workflows complete |
| End user | Do user actions succeed? | Synthetic test, error SLI, conversion | Every user journey works |

A PID check is very cheap and suitable for detecting a dead JVM; however, **do not use it as the sole proof** of application serving status.

## 2. Seemingly contradictory states

Suppose Tomcat runs `shop.war` at Context `/shop`:

~~~text
systemd:      tomcat.service = active
OS:           Java PID 2345 still exists
Network:      TCP :8080 LISTEN
GET /:        200 (default ROOT page)
GET /shop:    404 or 503
Deployment:   /shop failed to deploy
Users:        Cannot access the system
~~~

All of these can be true at the same time. Port 8080 is serving the ROOT application but does not guarantee `/shop` has been deployed.

Another case:

~~~text
Process:      RUNNING
Liveness:     HTTP 200
Readiness:    HTTP 503
Cause:        Primary DB is unavailable
Action:       Stop sending new traffic to the node according to policy
~~~

**Restarting Tomcat does not necessarily fix a shared database outage.** If all nodes are restarted due to a DB outage, the system may suffer a mass restart, lose caches, and create a connection storm after the DB recovers.

## 3. Layered monitoring model

~~~mermaid
flowchart TD
    A[OS process / service] --> B[JVM responsiveness]
    B --> C[Connector / TLS / HTTP]
    C --> D[Catalina Host and Context]
    D --> E[Application liveness / readiness]
    E --> F[Essential dependencies]
    F --> G[Synthetic user journey and SLI]

    L[Liveness decides restart] -.-> B
    R[Readiness decides traffic] -.-> E
    S[SLI confirms experience] -.-> G
~~~

The further down you go, the closer the check is to actual service quality, but it can also take more time, require credentials, or create side effects if poorly designed. Do not turn a liveness endpoint running every 5 seconds into an actual checkout transaction.

## 4. What is liveness?

**Liveness** answers: can the instance still make progress, or has it fallen into an unrecoverable state? If liveness fails consecutively beyond a threshold, the orchestrator may restart the process/container.

Example:

~~~http
GET /shop/internal/health/live HTTP/1.1
Host: shop.internal
~~~

Good response:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: text/plain;charset=UTF-8

UP
~~~

Good design for liveness:

- Responds quickly, allocates few objects, and does not write data.
- Does not access DB/Redis or external APIs on every probe.
- Does not create an `HttpSession` or require user login.
- Does not return credentials, stack traces, or sensitive system details.
- Has timeouts and failure thresholds appropriate for GC pauses/actual load.
- Does not assume “all business logic is healthy” just because the endpoint returns 200.

One note: liveness that **shares HTTP worker threads** with the application can still time out when all threads are occupied. Combine it with thread pool metrics and do not rush to treat every liveness timeout as a dead JVM.

## 5. What is readiness?

**Readiness** answers: is the node eligible to **receive new requests**? If readiness fails, the load balancer or orchestrator typically removes the node from the ready backend list, while the process can continue running to self-recover.

Success example:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: text/plain;charset=UTF-8

READY
~~~

Failure example:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: text/plain;charset=UTF-8

NOT_READY
~~~

Readiness can reflect:

1. The application has finished bootstrapping.
2. Essential configuration and resources are valid.
3. The node is not in the middle of draining/shutdown.
4. Dependencies needed to process most traffic are still usable.
5. The node has not entered an unservable state according to policy.

**Do not include all secondary dependencies in readiness**. For example, an email service might temporarily fail while the app can still accept and process orders via a queue; marking the entire app `NOT_READY` would unnecessarily reduce availability.

## 6. Startup probe and Tomcat startup time

A Tomcat instance can start slowly because of:

- JVM warm-up and classloading.
- Scanning annotations, JARs, TLDs, or JSPs.
- Unpacking the WAR and deploying the Context.
- Initializing frameworks, DataSource, and caches.
- Waiting for migrations/schema or designed bootstrap steps.

If liveness checks too early, the container may be restarted before the app has a chance to finish starting.

**Startup probes** on platforms that support them, such as Kubernetes, provide a check window during the startup phase. Only after startup meets its condition do the remaining probes begin evaluating according to platform rules.

Do not fix a broken startup by raising all timeouts to infinity. Measure normal startup duration and log the cause if this time increases abnormally.

## 7. Comparing the three probe types and process check

| Signal | Question | Reasonable action | Should not check |
|---|---|---|---|
| Process state | Does the JVM still exist? | Service manager restarts if crashed and policy allows | DB readiness, payments |
| Liveness | Should the instance be restarted due to lack of progress? | Restart after failures exceed threshold | Temporary shared dependency failure |
| Readiness | Should the node receive new traffic? | Remove or return node to load balancer | Dependencies not affecting main routes |
| Startup | Has initial startup completed sufficiently? | Delay early liveness/readiness | Entire business journey |
| Synthetic monitoring | Do user tasks succeed? | Alert/triage by impact | Immediate restart on every test failure |

When a single endpoint is used for both liveness and readiness, a shared DB failure can trigger unnecessary restarts. In orchestrated production systems, separate their semantics clearly.

## 8. False positives and false negatives

**False positive:** the system reports healthy while real users experience errors.

- Service manager is active, yet Context `/shop` failed.
- TCP port 8080 is in `LISTEN`, yet requests hang because worker threads are busy.
- Health endpoint returns 200, yet the database schema is wrong.
- Proxy returns a cached page instead of calling the real backend.
- ROOT health returns 200 while the business WAR returns 404.

**False negative:** the system reports broken even though it can still serve valid traffic.

- Liveness calls a non-essential SMTP service and times out.
- Probe timeout is too short when the JVM experiences a brief GC pause.
- Health check calls the wrong Host or Context path.
- A single transient network failure causes the orchestrator to mark the node dead.
- A product recommendation service fails while all purchase operations still work.

Designing probes is designing **operational decisions**, not just creating a URL that returns 200.

## 9. Checking Tomcat status via systemd

On Linux, if Tomcat is managed by systemd:

~~~bash
systemctl status tomcat
systemctl is-active tomcat
systemctl show tomcat -p ActiveState -p SubState -p MainPID
~~~

The service name `tomcat` is just an example; in practice it may be `tomcat10`, `tomcat@prod`, or another internal name.

If the unit uses `Type=simple`, systemd usually considers the service active as soon as the process is launched, **without waiting for WAR deployment or readiness to return 200**.

You can inspect the JVM from an authorized terminal:

~~~bash
ps -eo pid,ppid,etime,stat,args
jcmd <JAVA_PID> VM.uptime
~~~

Replace `<JAVA_PID>` with the actual PID and use JDK tools when available. `jcmd` is not an HTTP health check; the JVM may respond to diagnostic tools while business requests still fail.

A PID file remaining after a crash can be stale; do not use the mere existence of `catalina.pid` as sole proof.

## 10. Tomcat status under Windows Service

In Windows PowerShell:

~~~powershell
Get-Service -Name Tomcat* |
    Select-Object Name, Status, DisplayName

Get-CimInstance Win32_Service |
    Where-Object { $_.Name -like 'Tomcat*' } |
    Select-Object Name, State, ProcessId
~~~

The service name and startup method depend on the installation. A `Running` status from Service Control Manager does not prove business endpoints are ready.

You can check sockets:

~~~powershell
Get-NetTCPConnection -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Match the PID to the exact Tomcat instance. A host may run multiple JVMs and multiple Connectors; do not attribute every Java port to the same application.

## 11. An open HTTP/TLS port is not enough

On Linux:

~~~bash
ss -ltnp
~~~

Port 8080 or 8443 being in `LISTEN` only proves the socket is ready to accept connections at the transport layer. Incidents can still happen:

- Connector accepts HTTP, yet all Servlet requests return 503.
- Wrong SNI/certificate causes clients not to trust the HTTPS connection.
- Tomcat deploys `/docs` fine, yet the `/api` application failed.
- Many worker threads are waiting for a JDBC connection.
- Proxy points to a different port/Host than the one just checked.
- App returns 200 for health yet 500 for all payment routes.

A **TCP-only probe** is useful for network checks, while **HTTP readiness on the right Context** is usually better for deciding traffic routing.

## 12. Probes must call the right Host and Context path

For an application at `https://shop.example.com/shop`, the health paths should belong to the application itself:

~~~text
/shop/internal/health/live
/shop/internal/health/ready
~~~

Do not use `GET /` as a substitute if ROOT is just the Tomcat welcome page.

Manual check:

~~~bash
curl --silent --show-error \
  --dump-header - \
  --output /dev/null \
  "https://shop.example.com/shop/internal/health/ready"
~~~

You must read the **HTTP status**, not just curl's exit code; by default curl can still exit successfully when receiving an HTTP 503 response.

Testing a specific node in staging while preserving the right hostname/SNI:

~~~bash
curl --silent --show-error \
  --resolve shop.example.com:443:192.0.2.10 \
  --dump-header - \
  --output /dev/null \
  "https://shop.example.com/shop/internal/health/ready"
~~~

`192.0.2.10` is a sample documentation IP. Replace it with the test node's address and verify real certificates; do not treat `--insecure` as a valid production TLS check.

## 13. Health endpoints should have a simple contract

A good health endpoint:

- Uses GET/HEAD with no side effects.
- Does not create sessions, write to DB, or send emails.
- Responds quickly, with a reasonable timeout.
- Returns 2xx on success and 503 when `NOT_READY`.
- Adds `Cache-Control: no-store` so proxies do not return stale results.
- Does not require JSON if the probe only evaluates status.
- Does not return secrets, SQL exception stack traces, or infrastructure details.
- Is accessible only from appropriate monitoring/proxy networks when exposing operational data.
- Has a stable path/version across deployments.
- Is not redirected to a login page and mistakenly treated as healthy by the LB.

Example of unready readiness response:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: text/plain;charset=UTF-8
Cache-Control: no-store

NOT_READY
~~~

**Do not return HTTP 200 with a DOWN body** if the load balancer only inspects the status code; it may continue sending traffic to an unready node.

## 14. Example Servlet implementing both endpoints

The sample on Tomcat 10.1 uses the Jakarta Servlet API. For Tomcat 9, use the corresponding `javax.servlet` packages.

~~~java
package com.example.monitoring;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet(urlPatterns = {
    "/internal/health/live",
    "/internal/health/ready"
})
public final class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");

        if ("/internal/health/live".equals(request.getServletPath())) {
            response.setStatus(HttpServletResponse.SC_OK);
            response.getWriter().println("UP");
            return;
        }

        if ("/internal/health/ready".equals(request.getServletPath())) {
            boolean ready = Boolean.TRUE.equals(
                getServletContext().getAttribute("app.ready"));

            response.setStatus(ready
                ? HttpServletResponse.SC_OK
                : HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            response.getWriter().println(ready ? "READY" : "NOT_READY");
            return;
        }

        response.sendError(HttpServletResponse.SC_NOT_FOUND);
    }
}
~~~

This is an example of **the mechanism**, not a complete readiness system. The `app.ready` flag must be set by an application startup/lifecycle component based on actual conditions, rather than always assigning `true` on every health call.

The Servlet does not call `request.getSession()`, so it does not create thousands of sessions simply because the load balancer checks periodically.

## 15. Managing readiness in the application lifecycle

A listener illustrating how to set the flag:

~~~java
package com.example.monitoring;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public final class ReadinessLifecycle
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        // Only mark ready here if all essential
        // bootstrap steps completed before this point.
        event.getServletContext()
             .setAttribute("app.ready", Boolean.TRUE);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext()
             .setAttribute("app.ready", Boolean.FALSE);
    }
}
~~~

In a real application, other components may still initialize after the listener. **Do not assume `contextInitialized` is always the moment all business functionality is ready.**

A production model should have a lifecycle controller:

1. Default `ready=false`.
2. Run necessary bootstrap/migration/warm-up.
3. Only set `ready=true` after all mandatory conditions are met.
4. Before drain/rolling shutdown, **proactively** set `ready=false`.
5. Allow enough time for the load balancer to drain the node and in-flight requests to finish.
6. When an essential dependency fails persistently, change readiness according to a tested policy.

`contextDestroyed` is usually too late to help with early draining, because it only runs when the Context is already being stopped.

## 16. Dependency health: how deep is appropriate?

Suppose an application uses:

| Dependency | Function | Should failure trigger NOT_READY? |
|---|---|---|
| Primary database | Most CRUD/checkout | Possibly yes, if every request needs DB |
| Redis cache | Has fallback to database | Not necessarily |
| Email service | Sends notifications via queue | Usually should not remove node readiness |
| Payment provider | Payments | Can fail only the checkout feature |
| Recommendation API | Product recommendations | Usually degraded but still ready |

A readiness check running `SELECT 1` on every node every few seconds can put load on the DB, especially when the Pod count is large. If the DB is slow or the connection pool is exhausted, **the health checks themselves** can compete for resources with real traffic.

Practices:

- Classify **essential** and **optional** dependencies.
- Use reasonable timeouts and frequencies; cache/throttle results very briefly if needed.
- Check the pool/DB in a read-only, low-cost way.
- Measure error rates of real requests to detect deeper errors.
- Do not call external APIs in liveness.
- Do not restart every Tomcat just because a shared DB is down.

A `ready=false` state does not mean the JVM is broken or must be restarted.

## 17. Container state and Context state are different

Catalina has Engine, Host, and Context components. A Context may have started while controllers inside still fail because:

- Lazy dependency injection fails on the first request.
- DataSource exists, yet JDBC login/TLS is wrong.
- Database schema does not match the WAR version.
- Filter/security mapping unexpectedly returns 403.
- JSP compilation fails when the page is first requested.
- The framework still returns 5xx even though deployment logs report success.

Therefore, after deployment you must check the **exact Context path**, readiness, and a few smoke tests. Reading only “Deployment of web application ... has finished” is not enough.

If using Tomcat Manager/JMX to inspect Contexts, restrict network access and permissions. Do not expose Manager publicly just to verify health.

## 18. JMX and metrics extend health signals

Tomcat has MBeans related to ThreadPool/Executor, RequestProcessor, Manager, Connector, and other components. The JVM has metrics for memory, garbage collection, threads, and runtime uptime.

| Group | Metrics worth tracking | Diagnosis |
|---|---|---|
| Connector/Executor | Busy threads, total/current threads, request count | Worker saturation |
| JVM GC | Pause duration/count, heap usage | Tail latency, memory pressure |
| HTTP errors | 4xx/5xx, request throughput and processing time | Failed requests |
| Session Manager | Active/expired/created sessions | Churn, leaks, or abnormal logouts |
| JDBC pool | Active/idle connections, borrow wait, pool timeouts | DB pool saturation |
| OS | CPU, memory RSS, file descriptors, disk, network | Resource exhaustion |
| Proxy/LB | Upstream 502/503/504, pending requests | Backend/network issue |

ObjectNames and fields can vary across Tomcat versions, Connectors, and pool implementations. Do not hardcode MBean names from an example that does not match your runtime.

**Good JMX metrics do not equal the application serving properly:** a Host routing or schema error can still make user journeys fail while JVM metrics look normal.

## 19. Monitoring with access logs and HTTP request metrics

A health endpoint only represents one URL; you must also monitor real traffic:

- Throughput/RPS by route and instance.
- 5xx error rate and critical business errors.
- Latency p50/p95/p99.
- Busy threads and pending requests.
- DB pool borrow time, SQL duration, timeouts.
- Proxy 502/504 and client disconnects.
- Authentication failures or login success rate.
- Message queue lag, if it is a critical function.

Tomcat `AccessLogValve` and reverse proxy logs can support analysis. **A 502 error at the proxy can occur before the request reaches Tomcat**, so looking only at Tomcat access logs can miss incidents.

Do not log Authorization headers, JSESSIONID, passwords, or PII. Avoid attaching raw URLs/query strings containing tokens as metric labels due to cardinality and data leakage.

## 20. SLI/SLO define health from the user's perspective

Service Level Indicators (SLIs) typically include:

| SLI | Interpretation | Example |
|---|---|---|
| Availability | Fraction of eligible requests meeting success criteria | GET product, POST order |
| Error rate | Fraction of server/business errors in relevant traffic | 5xx, unable to process checkout |
| Latency | Response time distribution | p95/p99 |
| Saturation | Utilization of finite resources | Busy threads, pool active/max |
| Freshness | Data currency | Queue lag, replication lag |
| Synthetic success | Testing real user journeys | Search product, read-only/sandbox checkout verification |

For example, an SLO of “99.9% of valid product-view requests succeed over a 30-day window” must clearly define the success criteria and which requests belong in the denominator.

Some applications have health 200 while p99 spikes to 10 seconds, leaving users unable to use the service. Therefore, **readiness does not replace monitoring real experience**.

## 21. Combining signals to make decisions

| Process | Liveness | Readiness | Real traffic | Assessment |
|---|---|---|---|---|
| Does not exist | Unreachable | Unreachable | Errors | Process crashed/stopped |
| Running | Timeout | Timeout | Errors | JVM/Connector/worker hung or wrong probe path |
| Running | 200 | 503 | Errors per node | App not ready, dependency, or draining |
| Running | 200 | 200 | High 5xx | Health too shallow or a feature is broken |
| Running | 200 | 200 | Normal | Node shows good signals |
| Running | 200 | 503 | Partially usable | Check whether readiness policy is too strict |
| Running | Unreachable from LB | Localhost 200 | Errors | LB, Host header, DNS, firewall, or TLS |

“Timeout” alone is not enough to conclude the JVM is dead; you need to know **which network the probe comes from, which hops it traverses, and whether the URL is right**.

## 22. The load balancer must check the right application

Suppose there are 3 instances:

~~~text
                    Load balancer
                   /      |       \
             tomcat-a  tomcat-b  tomcat-c
             READY     READY     NOT_READY
                  \      |       /
                    Database
~~~

A health request through the public LB may only be routed to a or b, thus returning 200 and **hiding the failing node c**.

You must combine:

1. Readiness of each individual backend instance.
2. End-to-end health through the public domain.
3. LB backend membership and drain state.
4. Metrics by instance, Context, and release version.
5. Remaining capacity if multiple nodes are drained.
6. Session affinity and impact when a node is removed.

Do not just count ready nodes; 1/3 ready nodes under full traffic can overload, even if the remaining nodes' liveness endpoints still return 200.

## 23. TCP check, HTTP check, and synthetic check

| Type | What it checks | What it does not check |
|---|---|---|
| TCP connect | Whether IP:port can complete handshake | Context/Servlet executing business logic |
| TLS handshake | Whether certificate/protocol can be negotiated | API paths and database |
| HTTP /health/live | HTTP stack responds on chosen URL | Most dependencies/business operations |
| HTTP /health/ready | Readiness conditions by design | All workflows not included in policy |
| Synthetic transaction | One specific user journey | Every feature and edge case |

Active HTTP health checks are usually more valuable than TCP-only checks for deciding whether to route traffic to a Java web application. However, you must verify the Host header, SNI, Context path, port, response status, and timeout of the exact topology.

Do not let the LB follow a redirect to login and treat the final 200 result as node ready if the initial endpoint is not yet serving.

## 24. Kubernetes: startup, liveness, and readiness example

Here is an illustrative manifest snippet inside a Pod/container configuration:

~~~yaml
containers:
  - name: shop-tomcat
    image: registry.example.test/shop:1.0
    ports:
      - containerPort: 8080

    startupProbe:
      httpGet:
        path: /shop/internal/health/live
        port: 8080
      periodSeconds: 5
      failureThreshold: 24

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

The numbers are examples only. The startup probe above uses the live endpoint to confirm the web stack can answer; complex apps may need a dedicated startup endpoint to report “bootstrap has completed”.

Important semantics:

- Readiness fails: the Pod can be removed from Service endpoints, **not automatically restarted** solely because of readiness.
- Liveness fails per policy: the container can be restarted.
- Startup probe provides startup time before other probes take effect per the platform.
- Kubelet typically calls the Pod IP/port per probe config, not through Ingress by default.
- If the Connector only binds `127.0.0.1` inside the container, probes to the Pod IP may fail to connect.
- If Host mapping relies on hostname, configure an appropriate HTTP Host header in the probe.
- Graceful termination also needs drain/preStop/grace period; readiness alone does not guarantee in-flight requests finish.

**Do not use a database dependency check as liveness**, because a shared DB outage can cause the entire cluster to mass-restart.

## 25. systemd: active does not mean ready

An illustrative unit (not a complete production template):

~~~ini
[Unit]
Description=Apache Tomcat
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
ExecStart=/srv/tomcat/bin/catalina.sh run
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
~~~

With `Type=simple`, systemd can report the service active as soon as the process starts, before `shop.war` is deployed. Do not infer from this unit file that Tomcat emits `sd_notify READY=1`.

Separate:

- Process restart policy when the JVM exits.
- Application HTTP readiness for the load balancer.
- Graceful shutdown/drain during version changes.
- Metrics and alerts for business errors even when the process is active.

Service names, `CATALINA_BASE`/`JAVA_HOME`, stop policies, OS permissions, and installation paths vary by deployment; do not overwrite production units solely from an example.

## 26. Graceful shutdown must drain traffic first

A safe drain workflow:

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant T as Tomcat application
    participant LB as Load balancer
    participant U as Users

    O->>T: Start drain process
    T->>T: Set ready=false
    LB->>T: Readiness health check
    T-->>LB: HTTP 503
    LB->>LB: Stop sending new requests
    Note over LB,U: Wait for in-flight requests within grace period
    O->>T: Stop Tomcat gracefully
    T->>T: Close pools and background jobs
    T-->>O: Terminated
~~~

You must mark `NOT_READY` **before** the Context is destroyed if the LB needs a chance to update routes. Factors to account for:

- Health-check interval and propagation delay.
- Keep-alive, WebSockets, long-polling, and long-running requests.
- Remaining node capacity after draining.
- Sticky sessions/replication or re-login policy.
- Termination grace period and proxy timeouts.
- Ensuring cleanup of JDBC pools/background executors.

`contextDestroyed` is usually called while the application is already stopping, too late to serve as the sole drain signal.

## 27. Tomcat is alive but not serving well

**Worker threads exhausted:** the HTTP Connector listens on the port, yet requests wait for DB connections; check busy threads, thread dumps, and pool borrow wait.

**Long GC pauses:** the JVM process still exists yet stops responding briefly; overly tight probe thresholds can cause a restart loop.

**JDBC pool exhausted:** liveness can return 200 while readiness/checkout fail; distinguish leaks, slow SQL, long transactions, and DB outages.

**Wrong WAR deployed:** Tomcat and ROOT still return 200 while the real Context returns 404; check deployment logs, artifacts, and Host mapping.

**Proxy TLS expired:** internal backend health is green yet clients cannot connect over public HTTPS; synthetic TLS checks at the edge are needed.

**Wrong build or schema:** readiness health returns 200 while business routes return 500; check version digest, DB migrations, and smoke tests.

**Monitoring agent failure:** JMX metrics cannot be collected while the application is still normal; distinguish loss of visibility from loss of availability.

## 28. Combining metrics, logs, and traces

A typical incident:

~~~text
ALERT: /shop/checkout p99 > 3s for 10 minutes
Process              = active
JVM heap             = stable
Tomcat busy threads  = high
JDBC pool active     = near max
JDBC borrow wait     = rising
Database lock waits  = rising
Assessment           = DB/transaction bottleneck
Do not conclude      = JVM is dead
~~~

The approach is to check SQL execution, long-running transactions, lock contention, request admission, and retry policy; restarting the JVM will not necessarily help.

| Source | Question |
|---|---|
| Metrics | Is the phenomenon widespread, increasing, or decreasing? |
| Logs | What exception did a specific request/deploy/driver encounter? |
| Traces | Was the request slow in the servlet, connection borrow, SQL, or downstream call? |
| Synthetic check | Do real user journeys still succeed? |

Do not include SQL containing sensitive data or long stack traces in health responses. Health only needs a short result; investigation details belong in access-controlled log/trace systems.

## 29. Designing alerts to avoid restart storms

A single transient error should not immediately become a P1 incident. Distinguish:

- **Process exit:** let the service manager restart under a bounded policy.
- **Repeated liveness failures:** evaluate whether restarting helps, while recording the cause.
- **Single-node readiness failure:** drain the node if capacity is sufficient, alert if prolonged.
- **All-node readiness failure:** investigate shared dependencies or rollouts; avoid auto-restarting everything.
- **SLI degradation despite green health:** prioritize addressing user impact.
- **Metrics/exporter down:** alert on loss of observability, do not assume the app is dead by default.

Set thresholds based on latency distributions, startup time, GC pauses, and real SLOs. Actionable alerts need an owner, severity level, and action runbook.

## 30. Staging practice: healthy process, broken application

**Goal:** directly prove that a Tomcat process can be running while the Context or business functionality is unavailable.

### Step A — baseline state

1. Start staging Tomcat and check PID/service state.
2. Verify the Connector is listening on the right port.
3. Call `/shop/internal/health/live` and `/shop/internal/health/ready`.
4. Call a read-only business endpoint; record status and latency.
5. Record baseline busy threads, heap, JDBC pool, and HTTP error rate.

### Step B — Context deployment failure

In an authorized lab environment, test a WAR with broken startup configuration:

1. Observe that the Tomcat process remains active.
2. Check that ROOT or another Context still responds.
3. Check that `/shop` may return 404/503 because it failed to deploy.
4. Read deployment logs and distinguish application errors from Connector errors.
5. Restore a valid artifact and verify readiness returns to 200.

Do not intentionally break deployments in production serving users.

### Step C — DB unavailable

Use a test database or test double that can be toggled unavailable:

1. Liveness still responds if the HTTP stack is working.
2. Readiness becomes 503 if the primary DB is an essential dependency per policy.
3. Actual DB-backed requests fail gracefully in a controlled manner.
4. Read pool/DB metrics and demonstrate that restarting the JVM is not the default solution.
5. Restore the DB; verify readiness and business operations recover.

### Step D — health probe on the wrong path

Test configuring the LB to call `/` while the app is at `/shop`. Compare results and fix it to the correct `/shop/internal/health/ready`. Check each individual node, not just through the public LB.

### Step E — evaluation

The lab report should include:

- Timestamp, node ID, build version.
- Process check results.
- Liveness/readiness status.
- HTTP status/latency of business endpoints.
- DB/thread metrics during the failure.
- Time to detect, recover, and alert.
- Lessons learned on the role of each probe type.

## 31. Quick troubleshooting table

| Symptom | Check further | Remediation direction |
|---|---|---|
| Service active yet connection refused | Socket, bind IP, process PID, firewall | Connector has not started or network route is wrong |
| Port open yet HTTP timeout | Thread dump, busy threads, GC | Worker/GC/blocking dependency |
| ROOT 200 yet app 404 | Context path, WAR deploy logs | Wrong deployment or URL |
| Live 200, ready 503 | Readiness reasons, DB pool/connection | App not ready or essential dependency failed |
| Live/ready 200, users get 500 | Error SLI by route, traces, schema | Health check too shallow or business logic error |
| LB 503, localhost returns 200 | LB membership, Host/SNI, routing | LB/proxy/network |
| Pod restarts continuously | K8s events, startup duration, thresholds | Probe too early, crash, or wrong path |
| DB outage restarts all nodes | Liveness depends on DB | Separate probes and recover DB |
| Drained node still receives traffic | LB propagation, connection reuse | Improper orchestration/drain |
| TLS expired while Tomcat is UP | Public TLS certificate and edge metrics | Renew certificate at the right termination point |
| Metrics missing while HTTP still 200 | Exporter/JMX auth/network | Fix observability, do not auto-restart app |
| Users logged out after rolling deployment | Session Manager, sticky/replication | Evaluate state continuity and drain |

Follow **process → socket → Host/Context → readiness → dependency → user journey** to avoid wrong conclusions.

## 32. Production monitoring checklist

- [ ] Distinguished process, JVM, Connector, Context, and application health.
- [ ] Do not rely solely on systemd/Windows Service status as WAR health.
- [ ] HTTP probes target the exact Context path and virtual Host, not just ROOT.
- [ ] Lightweight liveness, condition-based readiness, and reasonable startup grace period are configured.
- [ ] Probes do not create `HttpSession` or side-effecting transactions.
- [ ] Health endpoints use clear 2xx/503 statuses and are not cached by proxies.
- [ ] Timeouts/thresholds prevent flapping and restart loops.
- [ ] Liveness does not fail solely due to a temporary shared dependency outage.
- [ ] Readiness failure removes the node from traffic per policy without senseless restarts.
- [ ] Drain/graceful shutdown precedes rollouts or restarts.
- [ ] Metrics cover busy threads, JDBC pool, GC, heap, and OS resources.
- [ ] Metrics cover HTTP request rate, error rate, p95/p99, and synthetic journeys.
- [ ] Separate checks exist for individual backend nodes and the public endpoint via LB.
- [ ] Health requests use the proper Host/SNI; backends cannot be bypassed around the proxy.
- [ ] JMX/Manager/status interfaces are protected and do not use overly broad admin roles.
- [ ] Logs do not contain tokens, passwords, session cookies, or sensitive personal data.
- [ ] Separate alerts exist for process crashes, readiness failures, SLI degradation, and missing metrics.
- [ ] Capacity is calculated from ready nodes and real load.
- [ ] Runbooks exist for DB outages, thread pool saturation, failed deployments, and proxy errors.
- [ ] Staging has tested the case where PID is alive yet Context/DB fails.
- [ ] After recovery, real business functionality is verified, not just process `RUNNING`.

**Conclusion:** “Tomcat is running” is a necessary but insufficient signal. A service is healthy when the right WAR is deployed, the Connector and Context process requests, essential dependencies respond, and users complete their tasks within SLO. **Liveness** helps decide whether to restart an instance, **readiness** helps decide whether to accept traffic, **startup probes** protect the startup phase, and **metrics and synthetic tests** measure real serving health. Separating signals and actions speeds up recovery without causing self-inflicted incidents from bad restarts or misrouting.
