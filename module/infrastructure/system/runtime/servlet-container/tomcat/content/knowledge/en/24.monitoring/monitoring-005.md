# Monitoring Sessions, Applications, and Deployment Outcomes

Apache Tomcat can keep running even when the application fails to serve business requests, return HTTP 200 on the default welcome page while the required WAR is not deployed, or maintain a healthy Connector while batches of users have just lost their login sessions. Therefore, a solid Tomcat monitoring system must observe **web application sessions**, **application serving quality**, and **actual outcomes after each deployment** simultaneously.

This lesson belongs to the **Monitoring** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module, focusing on Apache Tomcat architecture and operations for Java applications: Connectors, Servlets, WARs, sessions, JNDI, logging, and production troubleshooting.

After this lesson, you will be able to read metrics from the Session Manager/JMX; distinguish HTTP sessions from users; design per-Context/per-node session metrics; measure errors, latency, and saturation; verify WAR deployments via readiness, smoke tests, and release metadata; and build dashboards/alerts backed by clear runbooks.

## 1. Three layers to monitor

| Layer | Question | Primary data |
|---|---|---|
| Session | Is login/working state preserved? | Active sessions, created/expired, rejected, cookies, affinity |
| Application | Do users complete actions accurately and quickly? | RPS, 4xx/5xx, latency, business transactions, dependency failures |
| Deployment | Is the new WAR actually running properly? | Artifact/version, Context state, readiness, smoke tests, canary regressions |

~~~mermaid
flowchart TD
    User["Browser / API clients"]
    Proxy["Reverse proxy / Load balancer"]
    A["Tomcat A: Connector + Context"]
    B["Tomcat B: Connector + Context"]
    SM1["Session Manager A"]
    SM2["Session Manager B"]
    DB[("Database / JNDI pool")]
    Collector["Metrics + Logs + Traces"]
    Dashboard["Dashboard + Alerting"]

    User --> Proxy
    Proxy --> A
    Proxy --> B
    A --> SM1
    B --> SM2
    A --> DB
    B --> DB
    A --> Collector
    B --> Collector
    Proxy --> Collector
    DB --> Collector
    Collector --> Dashboard
~~~

**Tomcat process alive** does not equal **Context started**; Context started does not equal **application ready**; and passing readiness still does not prove **session continuity and business logic** work after deployment.

### 1.1. Every measurement has a scope

JVM/CPU metrics usually cover the entire Tomcat process; sessions usually belong to a Context; business metrics belong to an application; load balancer metrics belong to a backend pool.

Tag at minimum with:

~~~text
environment=production
service=orders
instance=tomcat-a
host=app.example.com
context=/orders
release=orders-2026.11.28.1
~~~

These are conceptual labels, not guaranteed built-in names in any exporter. Never use user IDs, raw session IDs, or request IDs as unbounded-cardinality time-series labels.

## 2. Distinguishing HttpSession, user, and connection

An **HttpSession** is HTTP session state managed by the Servlet container. Code can create or retrieve a session:

~~~java
HttpSession createdOrExisting = request.getSession();
HttpSession existingOnly = request.getSession(false);
~~~

Calling `getSession()` can create a session even when the user **has not logged in**. Hence, never treat `activeSessions` as logged-in users or currently online users.

| Concept | Description | Characteristics |
|---|---|---|
| `HttpSession` | Server-side HTTP session | Has timeout, can be invalidated |
| `JSESSIONID` | Session identifier typically in a cookie | Must be guarded like a credential |
| `Principal` | Identity established by authentication | Not session count |
| User account | A business user/account | Can open multiple browsers/devices |
| WebSocket Session | A WebSocket connection | Distinct from `HttpSession` |
| TCP connection | Transport connection | Can serve multiple HTTP requests |

One user opening multiple browsers can create multiple `HttpSession`s; multiple tabs in the same browser can share one session depending on cookies and origin. An open WebSocket does not automatically keep an `HttpSession` valid forever.

### 2.1. Sessions do not equal online users

If you need to measure online users, define it in business terms: interacted within N minutes, holds an open WebSocket connection, or authenticated within a time window? Each definition yields different numbers.

Never rename a chart from "active sessions" to "online users" without adding appropriate user-counting and deduplication logic.

## 3. Session lifecycle and counted events

~~~mermaid
stateDiagram-v2
    [*] --> Created: getSession() / authentication flow
    Created --> Active: Request uses session
    Active --> Active: Subsequent activity
    Active --> Expired: Idle timeout detected
    Active --> Invalidated: logout / invalidate()
    Active --> Persisted: App stop with supported persistence
    Persisted --> Active: Valid restoration
    Expired --> [*]
    Invalidated --> [*]
~~~

This diagram is conceptual; persistence/replication, cleanup timing, and actual event listeners depend on the Manager, Context, and Tomcat version.

| Event | Meaning |
|---|---|
| Created | New session created |
| Active | Session currently managed by the Manager |
| Accessed | Request used a valid session |
| Expired | Session expired per timeout policy |
| Invalidated | Application or auth flow explicitly terminated session |
| Rejected | New session rejected due to limit if Manager supports it |

Never assume `active = created - expired` at all times: invalidation, restarts, replication, persistence, and counters have their own lifecycles.

### 3.1. Session timeout is specified in minutes in web.xml

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
</session-config>
~~~

The value is **30 minutes**. Expiration may be detected on access or during Manager cleanup sweeps; `expiredSessions` does not necessarily increment at the exact second idle time crosses the threshold.

### 3.2. Sessions lost after deployment

When using local in-memory sessions, Context redeploys or JVM restarts can wipe sessions unless the Manager supports appropriate persistence/replication. Test this risk before rolling deployments.

When using a shared session store, verify serialization/schema compatibility of session-stored objects across WAR versions.

## 4. Key metrics from Session Manager/JMX

Tomcat can expose Manager MBean attributes for each web application Context, depending on Session Manager type and version.

| Common attribute | Analytical meaning |
|---|---|
| `activeSessions` | Sessions currently managed by the Manager |
| `sessionCounter` | Counter of sessions created over the Manager's lifecycle |
| `expiredSessions` | Recorded expired sessions |
| `rejectedSessions` | Session creation rejections when capped |
| `maxActive` | Maximum active sessions observed over the counter's lifetime |
| `maxActiveSessions` | Allowed session limit if supported by Manager |
| `sessionAverageAliveTime` | Average lifetime of terminated sessions if supported |
| `sessionMaxAliveTime` | Longest session lifetime recorded if supported |

**MBean names, attributes, and availability vary by Manager/version/exporter.** Never claim every Tomcat exposes all attributes above. Inspect live MBeans directly.

### 4.1. activeSessions is a gauge

Example:

~~~text
Tomcat A /orders: activeSessions=225
Tomcat B /orders: activeSessions=240
~~~

This represents 465 **session entries observed across two Managers**, not necessarily 465 unique users. With session replication keeping copies on multiple nodes, summing local gauges can **double-count logical sessions**.

### 4.2. Counters and resets

`sessionCounter` or `expiredSessions` climb over the Manager's lifetime and reset when the Context/JVM restarts. When plotting time series, handle resets and compute windowed rates; never interpret a dropping counter as negative sessions.

### 4.3. rejectedSessions is an alarming signal

If the application caps sessions and `rejectedSessions` rises, inspect active count, session creation rate, `maxActiveSessions`, and memory. Never just raise the cap to mask a bug creating excessive sessions.

### 4.4. Abnormal session creation rate

If HTTP traffic stays steady while `sessionCounter` spikes, possible causes include:

- Cookies lost after changing Domain/Path/Secure/SameSite.
- Requests landing on another node lacking local sessions.
- The application accidentally creating a new session on every request.
- Session store failure or a new WAR failing to restore sessions.
- Genuine surge of new visitors.

Compare against login events, HTTP request rates, and deployment markers before concluding.

## 5. Finding and verifying the JMX Manager MBean

An ObjectName may look similar to:

~~~text
Catalina:type=Manager,host=localhost,context=/orders
~~~

This is an **example**, not a guaranteed MBean address across every Tomcat build. Domain, host, context, and attributes can differ.

How to verify:

1. Identify the exact JVM, Tomcat instance, Host, and Context.
2. Access JMX on an authorized management network via an appropriate collector/JConsole.
3. Browse existing MBeans and locate the Manager for the right Context.
4. Inspect `activeSessions`/`sessionCounter`/`expiredSessions` if supported.
5. Create a test session and compare before/after.
6. Invalidate the test session; observe when metrics update.
7. Restart a staging instance and observe counter resets.
8. Document the actual exported metric names in dashboard documentation.

**Never expose JMX/RMI to the Internet** just for monitoring. JMX can expose sensitive administrative controls; use TLS/authentication/network restrictions or least-privilege agents/exporters.

### 5.1. Exporters cannot invent missing data

A JMX exporter maps MBean attributes to metrics. If the Session Manager does not expose a given attribute, adding exporter rules alone will not generate it. Additional instrumentation or a supported Manager/plugin may be required.

## 6. Instrumenting session events with HttpSessionListener

The Servlet API supports **HttpSessionListener**. Tomcat 10.1+ example:

~~~java
package com.example.orders.monitoring;

import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionListener;

import java.util.concurrent.atomic.AtomicLong;

@WebListener
public class SessionEventCounter implements HttpSessionListener {

    private static final AtomicLong CREATED =
            new AtomicLong();

    private static final AtomicLong DESTROYED =
            new AtomicLong();

    @Override
    public void sessionCreated(HttpSessionEvent event) {
        CREATED.incrementAndGet();
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        DESTROYED.incrementAndGet();
    }

    public static long created() {
        return CREATED.get();
    }

    public static long destroyed() {
        return DESTROYED.get();
    }
}
~~~

This example counts events inside **one JVM**, lacks an exporter, and is not an authoritative measurement of `activeSessions`.

### 6.1. Mandatory caveats to document

- Counters reset on JVM restart/redeployment.
- The listener must be discovered/registered by the container.
- Session restore/replication may emit different lifecycle events depending on Manager.
- Unauthenticated sessions still trigger `sessionCreated`.
- Never treat `created - destroyed` as exact active count without verification.
- Never put raw `JSESSIONID`, email, or user ID into logs or metric labels.

To measure login successes/failures, build **dedicated business auth metrics** rather than inferring from `sessionCreated`.

## 7. Sessions and JVM memory

An `HttpSession` can hold large object graphs; many sessions raise heap usage.

Rough estimate example:

~~~text
Active sessions: 5,000
Application data per session: 80 KiB
Data portion alone approx.: 400,000 KiB
~~~

This is illustrative, not an actual heap measurement: object overhead, shared references, session metadata, and serialization also apply.

Objects that should not be stored in `HttpSession`:

- JDBC `Connection`, `Statement`, or `ResultSet`.
- `Thread`, `ExecutorService`, sockets, locks.
- Open ORM `Session`/`EntityManager`.
- Large files or blobs unnecessary to keep in RAM.
- Long-lived secrets that could leak in heap dumps.
- Objects retaining classloaders or long-lived resources.

### 7.1. Distinguishing session leaks from normal heap behavior

Heap can grow between GC cycles and drop afterward. If **post-GC heap** keeps rising while load and `activeSessions` stay flat, references may be retaining objects even after sessions expire.

Use heap dumps/profilers only under authorized procedures because dumps can contain cookies, user data, and credentials. Never move such data outside approved security boundaries.

## 8. Session cookies and reverse proxies

An `HttpSession` still present in the Manager while the browser omits the corresponding cookie looks like a "dropped login".

Cookie attributes to check:

- `Secure`: browser sends only over HTTPS.
- `HttpOnly`: restricts JavaScript cookie access.
- `SameSite`: governs cross-site sending per browser policy.
- `Path`: typically tied to Context path.
- `Domain`: domain scope.
- `Expires`/`Max-Age` when used.

Example:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

Tomcat behind a TLS terminator may receive plain HTTP internally, so configure **`RemoteIpValve` or appropriate Connector/proxy attributes** so the app recognizes the public request's scheme/secure state. However, trust forwarded headers only from trusted proxies and block direct Internet access to the backend.

### 8.1. Cookie debugging checklist

1. Inspect `Set-Cookie` on login via the public URL.
2. Verify `Secure`/`HttpOnly`/`SameSite`/`Path`/`Domain`.
3. Check whether the browser sends the cookie back on subsequent requests.
4. Check whether redirects change host/scheme/path unexpectedly.
5. Verify which Tomcat node receives the subsequent request.
6. Check whether that node's Session Manager holds the session.
7. Never paste real `JSESSIONID` values into tickets or dashboards.

## 9. Sessions and load balancing

Example:

~~~text
Browser --request A--> LB --> Tomcat A: session S
Browser --request B--> LB --> Tomcat B: cannot find S if stored locally only
~~~

Strategies:

| Approach | Characteristics | Trade-offs |
|---|---|---|
| Sticky session | Keeps same session's requests on one node | Node failure can lose local state |
| Replication | State exists across multiple nodes | Network, serialization, sync cost |
| Shared session store | Shares state across nodes by design | Depends on store/consistency/latency |
| Minimize server-side state | Less reliance on local sessions | Still requires handling login/revocation and business logic |

Tomcat supports Engine **`jvmRoute`** to help compatible load balancers read the `JSESSIONID` route suffix:

~~~xml
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="node-a">
    <Host name="localhost" appBase="webapps" />
</Engine>
~~~

Adding `jvmRoute` alone **does not make an arbitrary load balancer sticky**. Configure a compatible LB rule.

### 9.1. Cluster dashboards must avoid double counting

With session replication, each Manager holds replicas; summing local `activeSessions` may not equal logical unique sessions. Label charts explicitly as **local active sessions by node**, and compute cluster unique sessions only with verified deduplication.

### 9.2. Draining, restarts, and session continuity

When a node drains, local session counts may drop or vanish from dashboards when the JVM stops. That alone does not prove users were logged out; verify:

- Shared/replicated session store.
- Cookie routing.
- User reauthentication rate.
- Synthetic login continuity tests.
- Rollout timing and strategy.

## 10. Session signals to include on dashboards

| Chart | Data source | Operational value |
|---|---|---|
| Active session gauge | Manager MBean | Spot sudden spikes/drops in session count |
| Session creation rate | Manager counter/listener | Detect continuous session creation |
| Session expiration/invalidation | Manager/application | Understand termination reasons |
| Rejected sessions | Manager when supported | Alert on hitting limits |
| Auth login success/failure | Application/auth layer | Observe login failures |
| Unexpected reauthentication | Application metric | Detect session continuity regressions |
| JVM heap/GC | JVM metrics | Assess memory impact |
| Release/Context restart markers | Deployment events | Correlate session swings with deploys |

**Existing sessions**, **online users**, and **successful logins** each require separate metrics/definitions if the product needs all three.

## 11. Application metrics: traffic, errors, latency, and saturation

A service with stable sessions can still fail business logic or run too slowly. Four core signal groups:

| Group | Metrics | Operational question |
|---|---|---|
| Traffic | Requests per second, throughput by route | How much load is the system receiving? |
| Errors | HTTP 5xx, unusual 401/403/404, business errors | Which step are users failing at? |
| Latency | Request duration p50/p95/p99 | Is the tail of the request distribution slow? |
| Saturation | Busy threads, JDBC waiters, heap/GC, queues | Which resource is exhausting? |

### 11.1. 4xx needs business interpretation

Not every 4xx is a service outage. 400 may be bad input; 404 may be a missing resource.

After a release, however:

- Rising 401 may signal broken session cookies or auth mapping.
- Rising 403 may signal a role/permission regression.
- Rising 404 may signal broken Context path, Servlet mapping, or proxy rewrites.
- Rising 429 may signal rate limiting impacting valid clients.

Therefore, split 4xx by route and error class on dashboards rather than watching only total 5xx.

### 11.2. Why are p95/p99 necessary?

Average latency can look fine while a subset of requests stall for seconds on DB locks or JDBC pool borrows. p95/p99 expose the affected tail.

Compare the same route, same traffic profile, and sufficient sample counts. After a deploy, shifting traffic weights across routes can move overall percentiles even if individual routes did not regress.

### 11.3. HTTP 200 does not prove business success

An API may return 200 while rejecting an operation or leaving an event unfinished. Track business-outcome metrics, for example:

~~~text
orders.created.success
orders.created.failure
auth.login.success
auth.login.failure
payments.authorized.success
payments.authorized.failure
~~~

These are **illustrative logical names**, not metrics automatically emitted by Tomcat.

## 12. Monitoring the Tomcat HTTP Connector

Key MBeans typically relate to Connector **ThreadPool** and **GlobalRequestProcessor**.

| Group | Common attributes | Meaning |
|---|---|---|
| Thread pool | `currentThreadCount`, `currentThreadsBusy`, `maxThreads` | Thread counts and utilization |
| Requests | `requestCount`, `errorCount`, `processingTime`, `maxTime` | Volume and processing duration |
| Network | `bytesReceived`, `bytesSent` | Request/response volume |
| Connections | `connectionCount` or equivalent measure | Connection count per protocol/implementation |

Attribute availability depends on Connector version, NIO/NIO2, and shared Executor usage. Verify live MBeans before designing alerts.

### 12.1. High busy threads yet low CPU

If many request threads are occupied while CPU remains low, requests may be waiting on:

- JDBC pool `getConnection()`.
- Queries/DB locks.
- Downstream HTTP calls.
- I/O or `synchronized` locks.

Thread dumps, tracing, and dependency metrics distinguish these. Raising `maxThreads` arbitrarily can worsen DB overload.

### 12.2. Proxy and Tomcat observe different intervals

Proxies measure from the frontend perspective; Tomcat measures once requests reach the container. TLS handshakes, uploads, buffering, upstream connect waits, network hops, and client response reads can create differences. Never compare numbers directly if measurement definitions differ.

## 13. JVM metrics

Minimum metrics:

- Heap used/committed/max.
- Post-GC heap usage.
- GC pause duration and GC count.
- Thread count, blocked/waiting threads.
- Process CPU and container/host CPU.
- Resident memory and container memory limit.
- Open file descriptors if supported by OS.
- Classloader count and unloading status after redeployments.

### 13.1. High heap is not always a memory leak

The JVM can fill heap and reclaim it on the next GC. To suspect a leak, look for a **post-GC heap baseline** climbing steadily across multiple load cycles.

If `activeSessions` climbs alongside heap, inspect large session attributes; if sessions drop while heap keeps rising, inspect static caches, `ThreadLocal`, and old classloaders. Production heap dumps must follow sensitive-data policies.

## 14. JNDI DataSource and database metrics

Tomcat can be running normally while every DB-backed request times out because the JNDI connection pool is exhausted.

Track:

- Active/borrowed connections.
- Idle connections.
- Pool maximum.
- Waiting borrowers and borrow latency.
- Borrow timeouts.
- SQL/transaction latency.
- DB locks and `max_connections`.

Typical correlation:

~~~text
HTTP p95 rises
+ JDBC active near maximum
+ JDBC waiters rise
+ database lock wait rises
=> suspect bottleneck at DB/query/transaction
~~~

Never assume high active connections automatically means a connection leak. Long transactions, slow queries, and traffic spikes can all saturate active slots even when code closes connections properly.

### 14.1. Differences across pool factories

Tomcat DBCP 2 and Tomcat JDBC Pool have attributes like **`maxTotal`/`maxActive`** and distinct MBean ObjectNames. Copy metric mappings only after verifying the exact pool factory and version.

## 15. Types and labels in metric systems

| Type | Meaning | Examples |
|---|---|---|
| Counter | Cumulative event total | HTTP requests, sessions created |
| Gauge | Instantaneous value | Active sessions, busy threads |
| Histogram | Value distribution | Request duration, DB borrow latency |

Counters reset on JVM restarts. Gauges go up and down naturally. Never sum a gauge over time as though it were an event count.

Useful labels:

~~~text
service=orders
environment=production
instance=tomcat-a
context=/orders
route=/api/orders/{id}
status_class=5xx
release=2026.11.28
~~~

Never put raw `JSESSIONID`, user emails, tokens, `requestId`, or arbitrary-ID URLs into metric labels. They are sensitive and cause unbounded cardinality.

### 15.1. Metric names depend on tooling

Prometheus, JMX exporter, or Micrometer may name the same concept differently. Before writing PromQL or alerts, verify real metric names, units, counter/gauge types, and reset behavior.

## 16. Architecture for collecting metrics, logs, and traces

~~~mermaid
flowchart LR
    JVM["Tomcat/JVM JMX"]
    App["Application instrumentation"]
    Proxy["Proxy access logs/metrics"]
    DB["Database monitoring"]
    Collect["Exporter / Collector"]
    Store["Metrics + Logs + Traces"]
    Dash["Dashboards + Alerts"]

    JVM --> Collect
    App --> Collect
    Proxy --> Collect
    DB --> Collect
    Collect --> Store
    Store --> Dash
~~~

Options depending on stack:

- Organization-approved JMX exporter/Java agent.
- Framework instrumentation like Micrometer if used by the app.
- `AccessLogValve` and JULI logs.
- OpenTelemetry instrumentation/tracing if deployed.
- Database exporters and proxy metrics.

**Plain Tomcat does not expose `/actuator/prometheus` or `/metrics` by default.** Those require an appropriate framework or exporter.

### 16.1. Never expose monitoring endpoints publicly

Only authorized observability systems should read JMX, metrics, traces, and diagnostic endpoints. Enforce network restrictions, authentication/TLS, read-only permissions, retention, and masking.

## 17. Access logs and application logs

Tomcat produces multiple log streams:

| Source | Purpose |
|---|---|
| `AccessLogValve` | Request path/status/time |
| JULI/container logs | Startup, Context/Connector/deployment errors |
| Application logs | Business logic, exceptions, auth events |
| Reverse proxy logs | Public requests, upstream status/time |
| DB logs | Slow queries, locks, connection failures |

Example `AccessLogValve`:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="orders_access"
       suffix=".log"
       pattern="%h %l %u %t &quot;%r&quot; %s %b %D" />
~~~

Across various Tomcat versions, **`%D`** represents elapsed time in milliseconds or microseconds depending on the branch (e.g., microseconds in Tomcat 10+/11). Always check the pattern documentation for your specific version.

A sample log line:

~~~text
198.51.100.20 - - [28/Nov/2026:09:10:00 +0700] "GET /orders/api/items HTTP/1.1" 200 1400 18
~~~

The address is illustrative only. Behind a proxy, remote IP may show the proxy's IP without proper `RemoteIpValve`/`AccessLogValve` configuration.

### 17.1. Correlation IDs

Attaching a request/trace ID across hops helps link:

~~~text
Proxy -> Tomcat Connector -> Servlet -> JNDI/DataSource -> Database
~~~

Client-supplied IDs must be validated and length-bounded; never treat them as security identities.

### 17.2. What must never be logged

Never log `JSESSIONID` cookies, `Authorization` bearer tokens, passwords, sensitive full HTTP bodies, or raw SQL containing PII. Use route templates, masked metadata, and correlation IDs.

### 17.3. Record deployment markers

Alongside request logs, record event timestamps:

- JVM started/restarted.
- Context start/stop/redeploy.
- WAR release ID and checksum.
- Load balancer drain/restore.
- Database migrations and configuration changes.

A session count drop right after a restart means something very different from a sudden session count drop with unchanged infrastructure.

## 18. When is a deployment considered complete?

A WAR deployment must never be marked successful merely because it was copied into `webapps`.

Verification workflow:

1. **Artifact accepted**: WAR with verified checksum/version delivered to target.
2. **Context started**: Tomcat loads the WAR; Servlets/Filters/Listeners initialize cleanly.
3. **Readiness pass**: essential dependencies and app are ready.
4. **Routing correct**: public hostname/Context path/proxy route properly.
5. **Functional smoke pass**: representative workflows succeed.
6. **Session continuity acceptable**: no unexpected session loss beyond policy.
7. **Error/latency acceptable**: no regression beyond thresholds.
8. **All nodes consistent**: each node runs the expected rollout version.
9. **Post-rollout stable**: stays healthy throughout the observation window.

~~~mermaid
flowchart LR
    WAR["WAR + checksum"]
    Started["Context started"]
    Ready["Readiness"]
    Smoke["Functional smoke"]
    Canary["Canary metrics"]
    Session["Session continuity"]
    Stable["Stable release"]

    WAR --> Started
    Started --> Ready
    Ready --> Smoke
    Smoke --> Canary
    Canary --> Session
    Session --> Stable
~~~

A Context can be started while the application still fails due to bad JNDI credentials, unmigrated DB schemas, lazy Servlet exceptions, or broken authentication mappings.

## 19. Observing deployments with Tomcat Manager and JMX

If Tomcat Manager is installed and authorized, the text API lists running/stopped Contexts. Example on a management network:

~~~bash
curl --fail-with-body \
  --netrc-file /secure/path/tomcat-manager.netrc \
  https://tomcat-admin.example.com/manager/text/list
~~~

Protect the netrc file and never commit it to a repository; the URL is an example. Text Manager typically requires a role such as **`manager-script`**. Manager shows Context status and basic session counts, yet **does not replace functional tests**.

### 19.1. Securing Manager

If Manager is not needed, do not deploy it. If needed, restrict network access, permissions, HTTPS, and auditing. Never reuse high-privilege deploy credentials for public dashboards.

### 19.2. Context JMX

Tomcat exposes MBeans for Host/Context/WebModule. ObjectNames and attributes depend on version/runtime; inspect live MBeans and verify the exact Context.

### 19.3. Tracking releases per node

Each release record should track at least:

~~~text
service=orders
node=tomcat-a
context=/orders
artifact=orders.war
sha256=<pipeline-recorded checksum>
build=<release id>
deployedAt=<timestamp>
readiness=PASS
~~~

These fields are an inventory example, not data Tomcat provides automatically on its own. The same `orders.war` filename can hold different builds.

## 20. Health checks: liveness, readiness, startup, and synthetic

| Check | Question | Caveat |
|---|---|---|
| Liveness | Is the basic process/app still alive? | Do not tie temporary DB failures to JVM restarts |
| Readiness | Is the node ready to accept new business requests? | Do not use overly heavy probes |
| Startup | Has initial application startup finished? | Do not stretch a broken startup indefinitely |
| Synthetic | Does a representative workflow actually succeed? | Do not trigger unintended real transactions |

Example:

~~~text
GET /orders/internal/health/live
GET /orders/internal/health/ready
~~~

Readiness can verify init completion, usable pools, and draining state. Liveness should not query every dependency on every check, to avoid cascading restarts during DB outages.

### 20.1. Multiple WARs on one Tomcat

~~~text
Context /orders
Context /billing
Context /reports
~~~

The process stays alive even when `/orders` fails. Readiness must target the exact Context rather than letting the default page at `/` represent every WAR.

### 20.2. Synthetic workflows

Test logging in with a test account, calling a side-effect-free read API, checking the business result, and logging out/cleaning up. Never use real customer accounts or log cookies/credentials.

## 21. Tracking WAR versions during rolling deployments

With two Tomcat nodes, rollout state evolves step by step:

~~~text
T0: A(v1), B(v1) -> baseline stable
T1: Drain A from load balancer
T2: Deploy A(v2), verify Context started
T3: Readiness and smoke tests on A(v2)
T4: Canary traffic to A(v2)
T5: Compare HTTP errors, latency, session continuity
T6: If healthy, return A to pool and deploy B
T7: Verify A(v2), B(v2), keep monitoring
~~~

Maintain **per-node release versions**, not only a cluster-level version label. If one v1 node remains in the pool, failures can appear intermittently depending on routing.

### 21.1. What should release inventory track?

| Attribute | Example |
|---|---|
| Environment | production |
| Context | /orders |
| Node | tomcat-a |
| Release ID | orders-2026.11.28.1 |
| WAR checksum | SHA-256 recorded by pipeline |
| Deploy start/end | Timestamp with timezone |
| Context state | Started/failed/stopped from real status |
| Readiness | PASS/FAIL |
| Smoke | PASS/FAIL |
| Session continuity | PASS/FAIL per policy |
| Canary outcome | Continue/halt/rollback |
| Rollback target | Previous release |

Never declare "rollout complete" when only half the nodes run the new build, unless that is an intentional, clearly labeled canary state.

### 21.2. Draining does not guarantee session continuity

Sticky sessions can pin users to an old node. When that node drains/shuts down, local sessions are lost; you need a replication/shared-store strategy or a clearly communicated re-login policy.

WebSockets and long-running requests also need dedicated drain/close/reconnect handling.

## 22. Evaluating new releases with before/after metrics

When comparing canary v2 against v1, compare:

- HTTP 5xx rate on the same routes.
- Latency p95/p99 under similar workloads.
- Unexpected 401/403 auth responses.
- Session creation/expiration anomalies.
- Unexpected reauthentication.
- JDBC pool waits/errors.
- JVM GC pauses/heap.
- Business success/failure.
- Synthetic health/workflows.
- Actual request or user counts served by the canary.

### 22.1. Why global error rate alone is insufficient

Suppose v2 receives 1% of traffic with a 20% error rate, while the remaining 99% on v1 works fine. Cluster-wide error rate may stay below standard alert thresholds.

Split metrics by **version/node/route** to compare canary vs. baseline, while remembering small sample sizes fluctuate widely.

### 22.2. Thresholds grounded in SLOs and baselines

No single 5xx or p95 threshold fits every application. A service targeting 99.95% successful reads has a very different error budget from an internal dashboard.

Rollout rules should be explicit:

~~~text
IF readiness FAIL:
    do not increase traffic

IF canary 5xx or p95 regression exceeds approved threshold:
    halt + investigate + rollback if needed

IF synthetic session continuity FAIL:
    halt even if HTTP 200 rate looks good

IF all gates PASS and sufficient time/samples elapsed:
    proceed rolling node by node
~~~

This is a **pseudo-policy**, not a complete deployment script.

### 22.3. Post-rollout observation

Some bugs surface only after a traffic cycle, session expiration wave, batch job, or cache refresh. Keep observing for the policy-defined soak window after all nodes reach v2 before closing the release.

## 23. Testing session continuity across deployments

A practical test checks:

1. Log in with a test account on v1.
2. Verify cookies are set securely without logging raw values.
3. Perform a read and a small state mutation if appropriate.
4. Execute v2 rollout following the real topology.
5. Send subsequent requests with the same browser/session cookie via the public hostname.
6. Verify identity, roles, and expected state per policy.
7. Test across both old and new nodes when canary/mixed versions coexist.
8. Test logout and session expiration.
9. Inspect created/expired/401 metrics across the rollout window.
10. Clean up test accounts/sessions.

### 23.1. A surviving cookie does not mean the server still holds the session

The browser can retain an old cookie while the server finds no matching `HttpSession` object. Depending on the authentication framework, the result may be a new session, login redirect, or 401.

Never check only whether the cookie is still present; verify the **business behavior and identity** of post-deploy requests.

### 23.2. Session serialization and class versions

If `HttpSession` is persisted or replicated and the application stores Java objects in the session, v2 may alter classes/`serialVersionUID`/schemas and break restoration.

Test using sessions created on v1, rather than only creating fresh sessions post-deploy and declaring success.

### 23.3. Authentication keys and external identity providers

If JWT/session signing keys, IdP callback URIs, or secrets change in a release, 401s/login redirects can occur even while Tomcat Manager holds sessions fine. Separate session storage, cookie, and authentication policy failures.

## 24. Recommended production dashboard for Tomcat

A useful dashboard can be divided into four areas.

### 24.1. Area A — Application experience

- Synthetic availability.
- RPS by route.
- HTTP 5xx by node/version.
- Unusual auth 401/403/404.
- Latency p50/p95/p99.
- Business success/failure.

### 24.2. Area B — Sessions

- `activeSessions` per Context/node.
- Created/expired/rejected trends.
- Login success/failure, unexpected reauth.
- Synthetic cookie/session continuity result.
- Session metrics aligned with deploy/restart markers.

### 24.3. Area C — Container/dependencies

- Connector busy/max threads.
- JVM heap/GC.
- JDBC active/idle/waiters.
- DB query locks.
- Proxy upstream 502/503/504 and latency.

### 24.4. Area D — Deployment

- WAR version/checksum per node.
- Context state and readiness.
- Canary comparison vs. baseline.
- Smoke test status.
- Session continuity status.
- Rollout progress, halt/rollback markers.

Place **deployment event annotations** directly onto charts—especially session created, 401, 5xx, p95, heap, and GC.

## 25. Designing actionable alerts

| Alert | Signal | First check |
|---|---|---|
| Readiness loss | A Context/node becomes unready | Context logs, dependencies, LB status |
| High 5xx | Sustained elevated 5xx rate | Route/version and exceptions |
| High latency | p95/p99 spikes | Connector busy, DB waits, GC, downstream |
| Session creation spike | Abnormal jump in sessions created | Cookies, traffic, deployment |
| Session active collapse | Sudden drop in active sessions | Node restarts, replication, cookies |
| Rejected sessions | Rejections climb | Session limit, heap, creation rate |
| JDBC exhaustion | Active near max + waiters | SQL, transactions, pool factory |
| Canary regression | v2 worse than baseline | Halt, logs, rollback |
| Deployment mismatch | Node runs wrong version post-rollout | Release inventory |
| Auth failures | Logins/401s spike | Session continuity, IdP, roles |

### 25.1. Combining time windows and multiple signals

`activeSessions` naturally drops overnight. Good alerts evaluate alongside request rate, time-of-day baselines, restart events, and login failures.

Example pseudo-alert:

~~~text
IF:
    activeSessions drops sharply
AND:
    auth.login.failure or unexpectedReauth rises
AND:
    a deploy/restart occurred in the recent window
THEN:
    investigate release session continuity
~~~

Do not copy this expression directly into PromQL without knowing your exporter's real metric names and counter/gauge calculations.

### 25.2. Avoid excessive cardinality from release labels

Version/build IDs are useful for canaries, yet accumulate time series over time. Enforce retention, label, and release-metadata storage policies so obsolete series are not retained indefinitely.

## 26. Runbook: post-deployment session incident

Symptoms:

~~~text
Context started
Readiness PASS
HTTP 200 still high
Yet users are forced to log in again
Sessions created and 401s spike after deploy
~~~

Procedure:

1. Identify which nodes/versions started causing the issue.
2. Check deployment events and LB routing.
3. Check Session Manager active/created/expired counts.
4. Verify sticky/replication/shared-store strategy.
5. Inspect cookie Path/Domain/Secure/SameSite after redirects.
6. Correlate authentication/IdP logs and role mappings.
7. Run the synthetic session continuity test.
8. If caused by a v2 regression, halt or rollback per runbook.
9. If session formats are incompatible, do not assume a rollback restores already-lost sessions.
10. Add pre-deploy session tests to the release suite.

Note: **`activeSessions` dropping on a draining node does not necessarily mean cluster-wide session loss**. Understand topology and client-visible impact.

## 27. Runbook: Context running yet HTTP 404 or 500

### 27.1. 404 after deployment

Common causes:

- WAR deployed under a different Context path.
- Reverse proxy accidentally strips `/orders` prefix.
- HTTP `Host` routes to the wrong virtual Host.
- Servlet mapping changed.
- A node missing the WAR remains in the upstream pool.

Checks:

1. Call the public URL with the right hostname.
2. Call readiness on the exact Context.
3. Check Context state on every individual node.
4. Verify WAR checksum/version.
5. Check `proxy_pass` URI/`Host` header and routing.
6. Compare request logs between proxy and Tomcat.

Never increase `maxThreads` to fix a 404 caused by a path mismatch.

### 27.2. 500 rises while Context stays Started

Check:

- Deployment/startup logs and lazy Servlet initialization.
- JNDI credentials/pool metrics.
- DB migration compatibility.
- Per-route exceptions.
- Config/secrets and release flags.
- Differences between v1/v2 or node A/B.

### 27.3. 504 or latency rises

If the proxy returns 504 while Tomcat passes liveness, check proxy read timeouts, Connector busy threads, JDBC borrow waits, downstream services, and async processing. Never raise all timeouts simultaneously before finding which layer is waiting.

## 28. Lab A — building a session dashboard

Context:

~~~text
Tomcat A: 10.0.1.21:8080
Tomcat B: 10.0.1.22:8080
WAR: orders.war
Context: /orders
Public URL: https://shop.example.com/orders
~~~

Steps:

1. Locate the Manager MBean for `/orders` on each Tomcat instance.
2. Collect `activeSessions` and creation/expiration counters if available.
3. Attach node, Context, and environment labels.
4. Create a test session in an authorized environment.
5. Observe the session being recorded.
6. Invalidate the test session; observe lifecycle updates.
7. Verify that expired sessions are not necessarily reaped at the exact timeout second.
8. Restart one staging node and observe counters resetting.
9. If replication is enabled, check whether summing local metrics double-counts sessions.
10. Add deployment markers onto the charts.

### 28.1. Questions to answer

- Does `activeSessions` equal logged-in users? Why or why not?
- Can `sessionCounter` reset?
- Why might a session not exist on node B if the first request hit node A?
- Which events can a `SessionListener` measure, and what can it not measure?
- Why should 401/login metrics be paired with session created/expired metrics?

## 29. Lab B — tracking a v1 → v2 rollout

Requires at least two nodes and a test account in staging.

1. Record v1 WAR checksum/version on A and B.
2. Record baseline 5xx/p95, readiness, and session counts.
3. Create a test session before deployment.
4. Drain A following your designed LB/session strategy.
5. Deploy WAR v2 onto A.
6. Confirm Context started, then call readiness.
7. Run functional smoke tests against the exact Context.
8. Send canary traffic to A and compare metrics against B(v1).
9. Use the test session to verify continuity.
10. If passing, proceed to B; if failing, keep v1 and roll back A.
11. Verify all nodes run v2 and the cluster is stable.
12. Observe for a post-rollout soak window and record the release outcome.

### 29.1. Sample results table

| Check | A(v2) | B(v1/v2) | Gate condition |
|---|---|---|---|
| WAR checksum | Valid | Per phase | Consistent inventory |
| Context | Started | Started | Insufficient alone; check readiness |
| Readiness | PASS | PASS | Allow new traffic |
| Functional smoke | PASS | PASS | Core workflows work |
| 5xx | No regression | Baseline | Continue canary |
| p95 | Within budget | Same traffic profile | No regression |
| Session continuity | PASS per policy | PASS | No unintended state loss |
| Release state | Canary/Stable | Old/New | Complete when all match plan |

### 29.2. What does a failed test mean?

If A(v2) fails while B(v1) stays healthy, halt rollout, gather logs/metrics, and roll back A if necessary. If both v1 and v2 fail due to the database, do not blame v2 solely based on deploy timing.

## 30. Production monitoring checklist

- [ ] Clear scope on whether each metric comes from JVM, Connector, Host, Context, or application.
- [ ] Dashboards sliced by Tomcat node, Context, release, and environment.
- [ ] Distinguished `HttpSession`, logged-in users, and WebSocket connections.
- [ ] Collected `activeSessions`, created/expired/rejected where supported by Manager.
- [ ] Handled counter resets on JVM/Context restarts.
- [ ] Avoided summing replicated sessions into unique users without deduplication.
- [ ] Monitored session timeouts, cookie behavior, and unexpected re-logins.
- [ ] Never logged `JSESSIONID`/passwords/tokens or used user IDs as metric labels.
- [ ] Monitored heap/GC and object retention when sessions are numerous.
- [ ] Tracked HTTP RPS, unusual 4xx, 5xx, p95/p99, and business outcomes.
- [ ] Tracked Connector busy threads, JVM, and JNDI pool metrics.
- [ ] Per-node dashboards/alerts exist to catch single-node failures.
- [ ] Proxy, application, and Tomcat logs share aligned timestamps.
- [ ] Correlation IDs/traces exist for investigating individual requests.
- [ ] JMX/Manager/metrics endpoints are restricted to controlled admin networks.
- [ ] Separated liveness, startup, readiness, and synthetic workflows.
- [ ] Readiness/functional tests target exact Context paths.
- [ ] Release inventory records WAR checksum, version, and deploy time per node.
- [ ] Never mark deployments complete merely upon WAR copy or Context Started.
- [ ] Canary/rolling decision gates exist based on errors/latency and user impact.
- [ ] Session continuity tested using sessions created on the prior version.
- [ ] Deployment markers appear on session, auth, latency, and error charts.
- [ ] Runbooks exist for session loss, 404 routing, 5xx/JNDI, and timeouts.
- [ ] Post-deploy soak window and practical rollback plan exist.
- [ ] No unauthorized tests causing production side effects.

## 31. Summary

**Monitoring sessions, applications, and deployment outcomes** must form one connected verification chain:

~~~text
Tomcat/JVM and Context can run
    -> Session Manager preserves state properly
    -> HTTP/APIs complete required operations
    -> New WAR deployed to the right nodes
    -> Readiness and synthetic tests pass
    -> Errors/latency/session continuity prove the release is stable
~~~

Six key principles:

1. **`HttpSession` metrics do not equal user metrics.** `active`/`created`/`expired`/`rejected` must be read within Manager, Context, node, and cluster topology scope.
2. **Context running does not equal application ready.** Liveness, readiness, and functional smoke checks solve different problems.
3. **Pair container metrics with business outcomes.** Connector, JVM, JNDI, and sessions pinpoint technical causes; products need business-outcome tracking.
4. **Measure changes on the right version and right node.** Compare canaries against baselines on the same routes/traffic with halt/rollback capability.
5. **Alerts should point to runbooks.** A single high metric is far less useful than correlated signals with deployment, session, and dependency context.
6. **Never trade security for monitoring.** Protect JMX/Manager, logs, traces, and session credentials.

A well-monitored Tomcat system does more than report **the server is running**—it proves **users keep their expected sessions, business operations meet requirements, and every deployment sustains production service quality**.
