# Sessions in Parallel Deployment and Application Upgrades

When upgrading a Java web application on Apache Tomcat, operations teams often want to bring new code online without forcing every logged-in user to lose their active session. Tomcat provides **parallel deployment**: multiple versions of the same web application can coexist under a **single context path**, while active sessions continue routing to the version that created or manages them. Requests lacking a valid matching session typically route to the newest version.

This mechanism assists version transitions within **a single Tomcat Host**—it is not a complete zero-downtime, session-migration, or high-availability solution. With multiple Tomcat nodes behind a load balancer, each node still has its own Session Manager, JVM memory, deployment state, and routing rules. This lesson focuses on the relationship between `HttpSession`, `JSESSIONID`, versioned WAR filenames, `WebappClassLoader`, retiring old versions, and safe production upgrade workflows.

## 1. The Problem: Upgrading Without Disrupting User Sessions

Suppose `/shop` is currently serving v1. User A is logged in with a cart stored in `HttpSession`. Developers release v2 to fix the checkout flow. Replacing the WAR and immediately restarting the Context can cause User A's session to be lost, fail deserialization, or require special persistence handling.

With parallel deployment, Tomcat can keep both running simultaneously:

```text
Tomcat Host: shop.example.com
└── context path /shop
    ├── /shop##20261128-01  -> app v1, manages existing sessions
    └── /shop##20261128-02  -> app v2, accepts new sessions
```

Both versions are accessed via URLs such as `https://shop.example.com/shop/cart`; users **never** add `##version` to the URL. Tomcat selects the Context version based on request metadata and existing sessions. Once old sessions expire or users move to new sessions, operations can retire the old version.

The practical goal is **reducing upgrade disruption**. If v1 stays alive indefinitely due to non-expiring sessions or continuously active users, you cannot assume it can be deleted minutes after deployment without impacting anyone.

## 2. `HttpSession` and Session Managers Belong to a Context

The Servlet API defines `HttpSession` along with operations like `getAttribute()`, `setAttribute()`, `invalidate()`, `getId()`, and `getMaxInactiveInterval()`. Tomcat stores session data via a **Manager** attached to a web application Context. Under parallel deployment, each version deploys as a separate Context with its own lifecycle, `WebappClassLoader`, and Session Manager.

| Component | Version v1 | Version v2 |
|---|---|---|
| Browser-facing URL context path | `/shop` | `/shop` |
| Tomcat Context version | `20261128-01` | `20261128-02` |
| `WebappClassLoader` | Loader v1 | Loader v2 |
| Servlets, Filters, Listeners | Instances of v1 | Instances of v2 |
| Session Manager | Manager v1 | Manager v2 |
| Session attributes in RAM | Belong to v1 sessions | Belong to v2 sessions |

**Important:** sharing a context path does not mean two versions share one `HttpSession` object or directly share in-RAM attributes. Routing keeps users pinned to the matching Context; it **never automatically copies shopping carts or Java objects from Manager v1 to v2**.

If critical business data lives in a database or external session store, those resources have independent lifecycles and still require authorization, schema, and versioning rules so both versions access them safely.

## 3. WAR Names with `##version`: How Parallel Deployment Works

Tomcat detects versions from artifact naming conventions, such as:

```text
CATALINA_BASE/webapps/
├── shop##20261128-01.war
└── shop##20261128-02.war
```

Tomcat deploys them as two versions of the application at context path `/shop`. The version string after `##` is the **deployment version**, not a URL path segment. For root-context applications, names look like `ROOT##20261128-01.war` and `ROOT##20261128-02.war`.

Use a consistent, cleanly ordered version naming convention—such as standardized timestamps or padded build sequences—because Tomcat compares version strings to determine the latest version. Avoid switching from zero-padded naming to unpadded naming without checking how your running Tomcat version orders version strings.

**Avoid** mixing unversioned `shop.war` alongside `shop##20261128-02.war` without verifying default versioning rules and deployment sources. Context descriptors or `docBase` locations outside `appBase` can also affect how Tomcat resolves artifacts. Inspect the live Context list after deploying.

## 4. How Does Tomcat Choose Which Version Handles a Request?

With parallel deployment inside one Host, Tomcat checks for a version holding an **active valid session matching the incoming ID**. If no version holds a matching session, the request routes to the newest eligible version.

```mermaid
flowchart TD
    R[Request to /shop] --> I{Session ID supplied?}
    I -->|No| N[Select newest version: v2]
    I -->|Yes| S{Which version's Manager holds an active session?}
    S -->|v1| V1[Route to Context v1]
    S -->|v2| V2[Route to Context v2]
    S -->|No match| N
    V1 --> A[v1 Servlet processes]
    V2 --> B[v2 Servlet processes]
    N --> B
```

Examples:

| Scenario | Selected Version (Typical) | Reason |
|---|---|---|
| New user without `JSESSIONID` | v2 | No existing session tying request to v1 |
| User A with valid session in Manager v1 | v1 | Preserves existing session |
| User B creating a session after v2 deploys | v2 | New session belongs to new Context |
| Browser sends old ID, yet session expired or absent on node | v2 | No valid session found to pin to v1 |
| User logs out and starts a new session | Usually v2 | Old session invalidated; new session created in latest version |

This is the runtime model for one Host and its Tomcat-managed versions. In multi-node setups, **requests must hit the right node or nodes must share session state** for Tomcat on that node to locate the ID. Never extrapolate single-node parallel deployment behavior to clusters without configuring sticky sessions or replication.

## 5. Upgrade Timeline from v1 to v2

```mermaid
sequenceDiagram
    participant A as Browser A (v1 session)
    participant B as Browser B (no session)
    participant T as Tomcat Host /shop
    participant V1 as Context v1
    participant V2 as Context v2

    A->>T: Request with v1 JSESSIONID
    T->>V1: Select v1 by session
    V1-->>A: Response from v1
    Note over T: Deploy shop##v2.war alongside v1
    B->>T: New request, no session
    T->>V2: Select newest version v2
    V2-->>B: Response from v2, creates v2 session if needed
    A->>T: Next request, v1 ID still valid
    T->>V1: Continue handling in v1
    V1-->>A: Response from v1
    Note over T: Once v1 sessions expire/close, v1 can be retired
```

A helpful mental model is **existing users stay on v1 while new users enter v2**. This is not fixed percentage canary splitting like 5%/95%. If 80% of users hold active v1 sessions, most session-bearing traffic stays on v1 even after v2 is deployed.

Traffic shift speed depends on active session survival, timeouts, user activity, login/logout habits, and session-less requests. Observe real metrics before scheduling v1 retirement.

## 6. Role of the `JSESSIONID` Cookie

The browser normally sees only one session cookie named `JSESSIONID` with `Path` bound to `/shop`. The cookie carries the **ID**, not the Context version or session objects.

Abbreviated HTTP example:

```http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=<opaque-id>; Path=/shop; Secure; HttpOnly; SameSite=Lax
```

Subsequent request:

```http
GET /shop/cart HTTP/1.1
Host: shop.example.com
Cookie: JSESSIONID=<opaque-id>
```

Tomcat uses that ID to determine which version holds a matching session. There is **no need** to issue separate `JSESSIONID_v1` and `JSESSIONID_v2` cookies, force browsers to request `/shop##v2`, or infer versions by parsing the ID string.

Behind a reverse proxy, inspect `Path`, `Domain`, `Secure`, and `SameSite` in real `Set-Cookie` headers. A misconfigured cookie rewrite at the proxy can stop the browser from returning the ID; Tomcat then treats requests as session-less and routes to the newest version, abruptly switching users mid-flow.

## 7. A Valid Session Does Not Mean Valid Login State

An `HttpSession` can exist before a user logs in. The application or security framework governs authentication and permissions. Tomcat uses the session ID to locate the session, never as a substitute for authentication/authorization.

Scenarios to distinguish:

- Anonymous v1 session still exists: requests continue hitting v1 even though unauthenticated.
- User logs in on v1: subsequent requests normally stay on v1 while the ID remains valid.
- `changeSessionId()` called on login: ID rotates within the active session; the same Context continues managing it per container rules.
- `invalidate()` on logout: v1 session ends; subsequent requests without a valid ID can move to v2.
- Browser sends stale cookie after timeout: ID no longer maps to Manager v1, so routing to v1 is not guaranteed.

Never try to force users onto v2 by editing `JSESSIONID` in the browser. It is a sensitive bearer token, and altering the cookie does not create matching state in Manager v2. Migrating users requires a controlled upgrade flow or accepting re-login/session recreation.

## 8. `getSession(false)` and Unintended Session Creation

Under parallel deployment, an app that creates sessions for every anonymous request pins users onto the old version longer than intended. When public pages, health endpoints, or static assets trigger `getSession(true)` needlessly, session counts inflate without business value.

Example checking an existing session without creating a new one:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

public boolean hasActiveCart(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    return session != null && session.getAttribute("cartId") != null;
}
```

Call `getSession(true)` only when a feature genuinely needs to store state. With JSPs or frameworks, audit default session-creation behavior rather than grepping only for `getSession()` in custom Servlets.

Still, **never disable sessions recklessly** if your authentication framework relies on them. The goal is eliminating pointless sessions, not breaking security flows.

## 9. Why Do Sessions Not Automatically Migrate from v1 to v2?

Manager v1 holds session objects and attributes inside v1's application space. Manager v2 uses a separate `WebappClassLoader` and potentially evolved class models. Tomcat parallel deployment never pulls objects out of Manager v1 and injects them into Manager v2 mid-flight.

For instance, v1 stores:

```java
HttpSession session = request.getSession(true);
session.setAttribute("cart", new CartV1(items));
```

v2 may define `CartV2` with new fields or invariants. Moving `CartV1` directly across classloader boundaries breaks class identity, serialization, or business assumptions. Even if two classes share identical names and nearly identical bytecode, two distinct classloaders treat them as distinct types.

Therefore, preserving state across versions requires one of:

1. Keeping old-session requests on v1 until those sessions end.
2. Storing durable business state in a database/object store and keeping only reference IDs in sessions.
3. Designing session persistence/replication or an external session store with compatible formats, versions, and migration logic.
4. Accepting logout or re-initialization under a communicated upgrade policy when changes are incompatible.

Do not assume all options are equivalent. External stores still demand compatible serializers, key namespaces, TTLs, idempotency, and safe concurrent read/write rules across both versions.

## 10. Each Version Has a Separate Webapp ClassLoader

With `shop##v1.war` and `shop##v2.war`, Tomcat normally creates an isolated `WebappClassLoader` per Context version. Even for identical class names:

```text
shop v1: (com.example.shop.Cart, WebappClassLoader v1)
shop v2: (com.example.shop.Cart, WebappClassLoader v2)
```

These are two distinct runtime types despite matching names and source. Consequences:

- `static` fields in WAR v1 are not shared with WAR v2.
- Spring singleton beans in v1 are separate from singletons in v2.
- In-heap caches per Context do not sync automatically.
- Threads/Executors spawned by v1 must shut down cleanly when v1 is undeployed.
- Session objects serialized by v1 may fail deserialization in v2 if models changed.

Conversely, both versions can still share Common ClassLoader libraries, `System` properties, container datasources, or the filesystem. If a Common-level singleton retains a reference to an old-version object, it causes leaks or unintended cross-version state sharing. Parallel deployment does not isolate versions into separate JVMs.

## 11. Data Compatibility While v1 and v2 Run Together

During the overlap window, both versions access the same database and downstream services concurrently. Thus, **data contract** compatibility often matters more than whether the new WAR boots cleanly.

Suppose v2 introduces a `discount_policy` column on orders. If a migration drops a column v1 still reads, users pinned to v1 sessions hit errors even while v2 serves new users smoothly.

A standard safe pattern is **expand–migrate–contract**:

1. **Expand:** add new columns, tables, or APIs in a way that keeps v1 working.
2. **Deploy v2:** v1 and v2 both read/write using backward-compatible contracts.
3. **Migrate:** backfill legacy records to the new format safely via controlled jobs.
4. **Retire v1:** wait for old sessions to finish and remove v1 from traffic.
5. **Contract:** only afterward drop legacy fields, APIs, or schema elements v1 depended on.

You cannot promise safe rollback to v1 once v2 writes data in a format v1 cannot parse. Valid rollback plans must address schemas, queue messages, cache keys, session serialization, and handling records created by the newer version.

## 12. Which Attributes Belong in Sessions?

Keeping sessions tiny and decoupled from implementation classes makes upgrades smooth:

| Data Type | In `HttpSession`? | Notes |
|---|---|---|
| User ID, cart ID, locale | Often appropriate | Small, explicit values re-queryable from source systems |
| Login state managed by security framework | Follow framework | Never tamper with internal formats without knowing the contract |
| Full carts containing JPA/Hibernate objects | Usually avoid | Large graphs, lazy proxies, and class-version coupling |
| `HttpServletRequest`, `HttpServletResponse` | No | Valid only within a single request lifecycle |
| JDBC Connections, transactions, `EntityManager` | No | Unsuitable across requests and difficult to serialize |
| Executors, threads, callbacks, classloaders | No | Cause memory leaks and shutdown failures when retiring versions |
| Unprotected long-lived secrets/tokens | Avoid | Magnifies impact of session hijacking or unsafe logging/serialization |

Storing `cartId` instead of a full `Cart` object lets v1 and v2 query the database through a stable interface. With replicated or persisted Session Managers, attributes must also obey serialization and Manager constraints.

## 13. Parallel Deployment vs. Rolling Deployment

These two concepts are often confused:

| Criterion | Tomcat parallel deployment | Multi-node rolling deployment |
|---|---|---|
| Primary unit | Multiple Context versions under one Host | Multiple Tomcat instances/pods/nodes |
| Session routing | Tomcat matches session ID across local Context Managers | Load balancer, sticky affinity, and shared state select the node |
| Isolation | Same JVM, separate Webapp ClassLoaders/Contexts | Separate JVMs/processes/containers |
| Old sessions | Stay on old Context version while valid | Require policies to retain or migrate sessions when nodes cycle |
| Resource risk | Two versions compete for heap, CPU, and threads in one JVM | Nodes shift capacity dynamically during rollout |
| Rollback | Old version remains in Host, though session routing needs care | Shift traffic back to old pool/instances per policy |

They can be combined, yet **do not replace each other**. A Kubernetes rolling update running one WAR version per pod is a rolling deployment, not Tomcat parallel deployment inside each pod.

## 14. Two Routing Layers Behind a Load Balancer

Suppose two Tomcat nodes A and B each run v1 and v2:

```mermaid
flowchart TD
    C[Browser + JSESSIONID] --> LB[Load Balancer]
    LB --> A[Tomcat Node A]
    LB --> B[Tomcat Node B]
    A --> A1[Context /shop v1 + Manager A1]
    A --> A2[Context /shop v2 + Manager A2]
    B --> B1[Context /shop v1 + Manager B1]
    B --> B2[Context /shop v2 + Manager B2]
```

There are **two separate routing decisions**:

1. **Load balancer selects the node:** via sticky cookie, route, or balancing policy.
2. **Tomcat on that node selects the Context version:** based on session ID and sessions known to that node's Managers.

If a v1 session lives solely in Node A's RAM, a request failing over to Node B will not find the ID in Manager B1. Tomcat B then selects the newest version and spawns a fresh session, causing users to lose carts or logins even though WAR v1 is deployed on Node B.

Fix this at the architecture level: sticky sessions, Tomcat clustering/replication, external session stores, or stateless design. Sticky routing reduces node hopping yet never protects sessions if Node A dies. Test failover, timeouts, and mid-upgrade routing.

## 15. `jvmRoute` Is Not the Application Version

Tomcat supports an Engine `jvmRoute` attribute for session affinity in certain architectures. Session IDs may carry a route suffix like:

```text
JSESSIONID=<opaque-id>.nodeA
```

The `nodeA` suffix (when enabled) helps load balancers identify nodes—it never means requests target `shop##nodeA`. **Node route** and **Context version** are completely separate concepts. Never parse `JSESSIONID` strings in application code to infer server, app version, or user permissions.

During failover in some setups, the route suffix can change when a session recovers on another node; behavior depends on Tomcat, load balancer, and Session Manager configuration. Verify actual behavior rather than treating ID syntax as a stable API.

## 16. Parallel Deployment Does Not Guarantee Zero Downtime

Even with v1 and v2 running side by side, disruptions can occur:

- Deploying v2 triggers classloading, framework initialization, bean creation, pool warm-up, and potential migrations.
- Two versions sharing one JVM spike heap, GC, or thread contention, degrading v1 performance.
- Breaking backend changes cause v1 sessions to fail even without undeploying v1.
- Restarting a node wipes in-RAM sessions.
- Undeploying v1 prematurely strands clients holding v1 IDs without a matching Manager.
- Long-lived Async, WebSocket, or SSE connections have lifecycles distinct from short HTTP requests.

To minimize downtime in production, combine readiness checks, capacity planning, health checks, separate deployment slots/instances, timeouts for long requests, and rollback plans. Parallel deployment is **a session transition mechanism**, not an uninterrupted-availability SLA.

## 17. Capacity Planning: Two Versions Sharing Resources

While v1 remains active alongside v2, Tomcat may hold two copies of:

- Webapp ClassLoaders, class metadata, and per-WAR libraries.
- Servlet/Filter/Listener instances and framework application contexts.
- In-heap caches, background threads, and app-created schedulers.
- Context-scoped connection pools and backend connections.
- Session Managers and their corresponding session data.

For instance, if each version opens a 40-connection datasource pool, parallel deployment can double open connections to roughly 80 **per JVM**, excluding other versions or shared pools. Never simply sum numbers if pools are shared via container-level JNDI; identify the true owner of each pool.

Monitor heap, Metaspace, GC pauses, `currentThreadsBusy`, background thread counts, connection pools, session counts, and CPU while both versions run together. Benchmarking one version alone never proves headroom during overlap.

## 18. Release Workflow for v2 Using Parallel Deployment

Reference procedure for one Host:

1. **Prepare:** build `shop##20261128-02.war` and record checksum/build ID; confirm v1 is running from `shop##20261128-01.war`.
2. **Verify compatibility:** ensure v1 and v2 safely share database schemas, downstream APIs, and queue messages.
3. **Check capacity:** confirm JVM headroom supports both Contexts and session sets concurrently.
4. **Stage artifact:** upload the new WAR to staging and verify checksum, file permissions, and security config.
5. **Deploy new version:** deploy the complete WAR with an incremented version name; do not overwrite the v1 WAR.
6. **Verify startup:** check v2 Context logs, JNDI/resources/secrets, health endpoints, and build ID.
7. **Test sessions:** verify new clients land on v2 while valid v1 sessions stay on v1.
8. **Observe:** track requests, errors, latency, session counts, and backend calls per version.
9. **Drain/transition old sessions:** let v1 sessions expire/log out or execute planned transitions.
10. **Retire v1:** only once safety criteria pass, undeploy the exact old version and watch error metrics afterward.

In clusters, repeat cleanly across nodes per rollout plan. Never leave some nodes missing v2 while expecting all new users to reach v2. Every serving node must maintain consistent versions and capacity.

## 19. Managing Versions and Contexts via Tomcat Manager

Tomcat Manager's text API assists inspecting or managing Contexts. Example listing apps on an instance:

```bash
curl --fail --silent --show-error \
  --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  "https://tomcat-admin.example.internal/manager/text/list"
```

With parallel deployment, multiple Context versions appear under the same context path per your Manager version's output format. Versioned Manager commands generally accept both `path` and `version`; verify exact syntax on your Tomcat version and confirm commands target only the intended version.

Illustrative **version-specific undeploy**, run only after verifying sessions and rollback readiness:

```bash
curl --fail --silent --show-error \
  --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  "https://tomcat-admin.example.internal/manager/text/undeploy?path=/shop&version=20261128-01"
```

Manager is a privileged API, typically requiring the `manager-script` role for the text interface. Protect it with HTTPS, network allowlists, secret stores, and audit logging; never expose it publicly for routine use, and never commit hardcoded passwords in commands or reports.

`undeploy` can delete Manager-managed artifacts inside `appBase` depending on deployment mode. Never run it before knowing where `docBase`, backups, and business data reside. Never treat a few seconds of zero requests as proof an app version is safe to delete.

## 20. When Is It Safe to Retire the Old Version?

Retire an old version only once operational conditions are met:

- Zero active sessions remain to preserve on that version, or an approved cutover/invalidation policy applies.
- No long-running requests or async connections/tasks remain open.
- Background workers/consumers on that version hold no unfinished jobs or can hand off safely.
- v2 has passed functional, security, performance, and dependency checks.
- Data/schemas are compatible with clear rollback or forward-fix plans.
- Monitoring separates v1/v2 errors and defines clear go/no-go thresholds.

Some Tomcat versions offer Host auto-undeploy for idle old versions, such as `undeployOldVersions` when paired with `autoDeploy`. Exact behavior, defaults, and prerequisites must be verified against your Tomcat version. **Never enable auto-cleanup merely because a version is "old"** if you still rely on keeping it for rollback or long-lived connections.

Zero active sessions is an important signal, yet misses background jobs, WebSockets, SSE streams, and unflushed data. Pair Manager metrics with application/proxy telemetry rather than relying on one number.

## 21. Why Can Old Sessions Linger for a Long Time?

`HttpSession` usually expires by **inactivity duration**. As long as users keep sending requests, last-access timestamps refresh and sessions can survive for hours or days depending on policy.

Consequences for parallel deployment:

1. v1 keeps active frequent users, so it will not drain simply by waiting a few minutes.
2. Auto-refresh pages or background polling keep updating access timestamps, extending v1's lifespan indefinitely.
3. Keeping v1 alive forever raises security exposure and operational cost.

Mitigations include enforcing absolute session lifetimes in authentication, scheduling re-login windows for upgrades, capping version-support windows, or building state migration. Communicate clearly and weigh UX impacts; abruptly slashing timeouts can drop shopping carts or unsaved work.

## 22. Urgent Security Upgrades: You Cannot Wait Forever

A critical security patch can make leaving users on v1 unacceptable. Parallel deployment by default **keeps existing v1 sessions running v1 code**. Deploying v2 alone does not neutralize vulnerable endpoints still exposed in v1.

In such incidents, operations must decide:

- Can v1 be shielded temporarily via proxy blocks, rate limits, or feature flags?
- Can critical business state be flushed to durable storage before forcing users onto v2?
- Must v1 sessions be invalidated immediately, forcing users to log in again?
- Should v1 be retired right after a brief request drain instead of waiting for natural expiration?

**Security can require cutting the transition window short**, accepting controlled disruption. Never keep an actively exploitable version running indefinitely just to preserve uninterrupted sessions.

## 23. Is Rollback Truly Effortless Just Because v1 Still Exists?

Parallel deployment keeps v1 deployed while v2 rolls out, yet rolling back involves more than deleting v2:

- New users hold sessions in Manager v2; undeploying v2 drops those sessions.
- Data or schema updates written by v2 may break v1.
- Queue messages or events published by v2 may fail in v1 consumers.
- Long-running requests, background jobs, and WebSockets on v2 need graceful shutdown.
- v1 sessions remain intact, yet v2 users will not cleanly revert to v1 without routing/session decisions.

Safe rollbacks require database checkpoints, intact old artifacts, backward-compatible migrations, and state-recovery or re-login handling. When rapid traffic rollback with preserved sessions is mandatory, instance-level blue-green deployments with an external session store may fit better—while still demanding strict data contract testing.

## 24. Observing Session Counts per Version

To decide when to retire v1, operations must see **remaining sessions per Context version**, not just Tomcat-wide totals.

Useful telemetry sources:

| Source | Data to Collect | Notes |
|---|---|---|
| Per-Context Manager JMX MBeans | `activeSessions`, expired/session counters, or equivalents | MBean/attribute names vary by version and Manager implementation |
| Tomcat Manager | Context list and per-version status; session info per version support | Never expose admin APIs publicly |
| Application metrics | Request counts, auth/session events, and build ID per Context version | Never use real session IDs as metric labels |
| Proxy/load balancer logs | Requests per node, path, status, and routing | Proxies usually lack visibility into internal Context versions without telemetry headers |
| Logging/Tracing | Correlation ID, build/version, session init errors | Mask tokens, cookies, and user data |

Applications can publish build IDs in startup logs or low-cardinality metrics:

```java
@Override
public void contextInitialized(ServletContextEvent event) {
    String buildId = event.getServletContext().getInitParameter("buildId");
    event.getServletContext().log("Application build=" + buildId);
}
```

Illustrative only; `buildId` should be injected by CI/CD or packaging config. `ServletContext.getContextPath()` returns `/shop` for both versions, so **never rely solely on context path** to distinguish v1 from v2 on dashboards. Never put raw `JSESSIONID` in logs or metrics.

## 25. Session Timeouts and Retirement Criteria

In `WEB-INF/web.xml`, an application sets session inactivity timeout:

```xml
<session-config>
    <session-timeout>30</session-timeout>
</session-config>
```

`session-timeout` is in **minutes**, while `HttpSession.setMaxInactiveInterval(int)` is in **seconds**. While v1 users remain active, 30 minutes does not guarantee v1 sessions reach zero; each valid request updates last accessed time.

Conversely, when users close their browsers, server-side sessions remain active until inactivity timeout fires. Never estimate live sessions solely from open tabs or one-minute request counts.

Slashing timeouts solely to flush v1 drops user state unexpectedly. Use explicit policies: transition deadlines, user prompts to finish tasks, database-backed carts, controlled session invalidation, and clear communication.

## 26. Async, WebSockets, SSE, and Background Workers

Not all web interactions end when a Servlet returns a short HTTP response:

- Async Servlets keep requests open via `AsyncContext`.
- Server-Sent Events (SSE) hold long-lived streaming connections.
- WebSockets maintain persistent connections with state independent of `HttpSession`.
- Background jobs or message consumers keep executing with no active HTTP requests.

Tomcat parallel deployment uses **HTTP sessions** to route HTTP requests by version, yet provides no automatic transfer of WebSockets or background jobs from v1 to v2. Before retiring v1, stop accepting new work, signal graceful protocol closes, let in-flight tasks finish, or persist checkpoints for handoff.

If a user holds an open v1 WebSocket while new HTTP requests land on v2 after old session expiration, two versions temporarily handle different streams for the same user. Design client reconnect protocols and version compatibility for that overlap.

## 27. Cookie, Proxy, and Hostname Pitfalls During Parallel Deployment

Several issues get misdiagnosed as session version-routing bugs:

1. **Wrong cookie Path:** proxy exposes `/store/shop` while Tomcat emits `Path=/shop`; browser omits cookie on public URLs.
2. **Wrong Secure/TLS detection:** browser hits proxy over HTTPS while Tomcat sees internal HTTP, breaking `Secure` cookies/redirects.
3. **Colliding cookie names:** two different Contexts sharing `Path=/` and `JSESSIONID` overwrite each other unpredictably.
4. **Hostname shifts:** moving from `shop.example.com` to `app.example.com` does not carry host-only cookies across.
5. **SameSite:** identity provider login callbacks may omit cookies contrary to app expectations.

Inspect `Cookie` request headers and `Set-Cookie` response headers in browser DevTools Network/Storage tabs; read browser warnings about Domain, Path, Secure, and SameSite. Avoid screenshotting or logging real session IDs.

Never fix a session issue by disabling `Secure`, over-broadening `Domain`, or turning off CSRF. Verify the full client → reverse proxy → Tomcat path and configure trusted proxies cleanly.

## 28. Troubleshooting Parallel Upgrades

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Existing users still see v1 UI | v1 session remains valid; Tomcat keeps routing to v1 | Check v1 session count and transition policy |
| New users land on v1 | v2 failed to deploy, version ordering wrong, or node lacks v2 | Inspect Context list, WAR names, build IDs, and target nodes |
| Users suddenly logged out after deploying v2 | Cookie omitted, old session expired, or request hit node lacking session | Check `Set-Cookie`, stickiness, and Manager on serving node |
| Database errors while v1 and v2 coexist | Incompatible migration/schema or API contract | Inspect queries, events, and expand–contract steps |
| v1 sessions never hit zero after hours | Active users/polling keeping sessions alive, long timeout | Inspect active sessions, timeouts, polling, and absolute lifetime |
| Undeploying v1 breaks users | Un-drained v1 sessions or long-lived connections | Check session counts, WebSocket/SSE connections, and logs pre-undeploy |
| Rollback drops new users' sessions | v2 sessions do not exist in Manager v1 | Plan session preservation and state recovery |
| CPU/Metaspace spikes on v2 deploy | Two Contexts/frameworks loading libraries and spawning threads/pools | Inspect heap, classloaders, GC, threads, connection pools |
| Login succeeds on one node, fails on peer | Misconfigured sticky sessions or replication/external store | Check LB routing, `JSESSIONID` `jvmRoute`, and Session Manager |
| Manager undeploys wrong version | Omitted version parameter or wrong path/Host | Run `list`, verify exact command, and back up before acting |
| HTTP hits v2 while WebSocket runs v1 logic | Long-lived sockets persist outside new HTTP routing | Design close/reconnect handling and protocol compatibility |

Never judge which version handled a request solely by UI colors. APIs, CDN caches, or static frontends can originate elsewhere than the backend Context. Emit build IDs in backend telemetry and keep node and Context versions clear in test environments.

## 29. Lab: Observing v1 and v2 Sessions on One Tomcat

Goal: prove requests with existing sessions stay on the old Context version while fresh requests route to the newest version.

**Preparation:** build two WARs sharing context path `shop`, with distinct `buildId`s and a `/whoami` Servlet reporting session state without leaking cookie IDs. Example:

```java
@WebServlet("/whoami")
public class WhoAmIServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(true);
        String build = getServletContext().getInitParameter("buildId");

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("build=" + build);
        response.getWriter().println("sessionPresent=" + (session != null));
        // Never return or log session.getId() to clients in production.
    }
}
```

**Steps:**

1. Deploy `shop##20261128-01.war` with `buildId=v1` and cookie session tracking enabled.
2. Send a request from HTTP client A, save `JSESSIONID` in a dedicated cookie jar, and confirm `build=v1`.
3. Deploy `shop##20261128-02.war` with `buildId=v2`, keeping the v1 artifact intact.
4. Resend a request with client A's cookie jar; confirm the server still returns `build=v1` while session A remains valid.
5. Send a request from client B **without cookies**; confirm `build=v2` and v2 session creation.
6. Let session A expire or invalidate it via a controlled test endpoint; access again and confirm a fresh session routes to v2.
7. Inspect JMX/Manager to compare active sessions across both Contexts.
8. Undeploy v1 in the lab only once no sessions remain to preserve; retest clients A and B afterward.

This lab covers one instance. To test clusters, repeat across two nodes with and without sticky routing while evaluating replication. Cookie jars are sensitive data; never commit or share files holding session IDs.

## 30. Pre-Upgrade Production Checklist

- Confirm exact Tomcat Host, context path, `##version` naming convention, and WAR filenames.
- Ensure `buildId`/artifact checksums distinguish versions in logs and monitoring.
- Establish per-version baselines for session counts, timeouts, active requests, WebSockets/SSE, and threads.
- Verify v1 and v2 safely coexist against shared databases, caches, and downstream APIs.
- Provision sufficient heap, Metaspace, CPU, threads, and connection pools for two Contexts.
- Never store irreplaceable business state solely in `HttpSession` or `static` fields.
- Configure `Secure`, `HttpOnly`, Path/Domain, and `SameSite` cookies matching topology.
- In multi-node setups, verify sticky routing, replication/external stores, and version rollout per node.
- Never treat parallel deployment as automatic session migration.
- Set a maximum retention window for v1 and a plan for long-lived sessions.
- For security patches, evaluate whether old sessions must be terminated immediately.
- Prepare rollback plans covering schemas, queues/events, and v2 sessions.
- Protect Manager/admin APIs with authentication, TLS, and network ACLs; verify exact version before undeploying.
- Test new clients, existing-session clients, logouts, timeouts, failovers, and long-lived connections.
- Post-retirement, inspect threads, classloaders, JDBC resources, and leak warnings for the old Context.

## 31. Self-Check Questions

1. Why can `shop##v1.war` and `shop##v2.war` both serve `/shop` simultaneously?
2. How does Tomcat choose between v1 and v2 when a request carries a valid v1 session ID?
3. When a client sends no valid session ID, which version typically receives the request?
4. Why doesn't `JSESSIONID` need to embed `##version` for Tomcat to select the right Context version?
5. Do two Context versions share a Session Manager or `HttpSession` objects?
6. What happens if a browser sends a v1 ID yet the load balancer routes it to a node lacking that session?
7. How does parallel deployment differ from rolling deployment across multiple Tomcat pods?
8. Why do `static` fields and Java objects inside v1 sessions not migrate automatically to classloader v2?
9. Why can a breaking database schema migration cause v1 users to fail right after deploying v2?
10. Should a v1 deployment with 100 active sessions be undeployed immediately? What else must be checked?
11. Why might a security patch require retiring v1 before all sessions expire naturally?
12. Why can rolling back from v2 to v1 drop sessions for new users?
13. Which metrics would you inspect before deciding when to undeploy the old version?
14. How do you verify session routing accuracy without logging raw `JSESSIONID` values?

## 32. Conclusion

Parallel deployment in Tomcat allows **multiple versions of the same context path** to coexist using `##version` WAR naming. Requests carrying valid active sessions continue routing to the Context version managing those sessions, while new or session-less requests route to the latest version. This protects existing users' experiences during upgrades, yet **does not automatically migrate sessions across Webapp ClassLoaders or across nodes**. Deploying safely requires coordinating cookies, Session Managers, stickiness/replication, schema compatibility, JVM capacity, long-lived connections, and disciplined old-version retirement. Measuring sessions per version, executing controlled rollouts, and planning data-aware rollbacks unlock parallel deployment safely without mistaking it for complete zero-downtime or high availability.
