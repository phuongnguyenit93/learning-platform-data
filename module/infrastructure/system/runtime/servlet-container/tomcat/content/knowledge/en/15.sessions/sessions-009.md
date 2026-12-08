# Session Managers and State Storage Strategies

Applications running on Apache Tomcat often need to retain state across HTTP requests: a logged-in user, language preference, or a shopping cart across visits. The Servlet API provides `HttpSession`, while Tomcat's **Session Manager** is responsible for creating, looking up, expiring, and—when configured—persisting or replicating working sessions.

However, a `JSESSIONID` cookie still present in the browser **does not mean** session data survives a Tomcat restart, Context redeploy, or a load balancer routing requests to another node. Choosing a state storage strategy depends on uptime requirements, instance count, session size, security, and operational capability.

## 1. HttpSession: Identifier on the Client, State on the Server

HTTP does not remember users across requests automatically. When an application calls `request.getSession()`, the container returns the existing session or creates a new one. The application stores attributes with `setAttribute` and reads them back with `getAttribute`.

Example:

~~~java
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

public class CartServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        HttpSession session = request.getSession();
        String cartId = (String) session.getAttribute("cartId");

        if (cartId == null) {
            cartId = "CART-EXAMPLE";
            session.setAttribute("cartId", cartId);
        }

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println(cartId);
    }
}
~~~

Browsers typically store the `JSESSIONID` cookie. This cookie carries the **session identifier**, not the full set of Java session attributes. Tomcat looks up the session inside the **application Context's** Manager using that ID.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat Context
    participant M as Session Manager
    B->>T: First request
    T->>M: Create or retrieve HttpSession
    M-->>T: Session ID and attributes
    T-->>B: Set-Cookie JSESSIONID
    B->>T: Next request + JSESSIONID
    T->>M: Look up session
    M-->>T: Session data
    T-->>B: Application response
~~~

Each Context has its own Session Manager. Two different web applications do not automatically share an `HttpSession` merely because they run in the same JVM or share the same cookie name.

## 2. What Does a Session Manager Do?

In Catalina, every Web Application Context is paired with a Manager. Servlets interact via the standard `HttpSession` API without needing to know whether the Manager uses RAM, files, a database, or clustering.

Key responsibilities:

- Generating unpredictable session IDs and managing the ID → session mapping.
- Managing attributes, creation timestamps, and last-access timestamps.
- Expiring sessions per `maxInactiveInterval`.
- Invalidating sessions when the application calls `invalidate()`.
- Dispatching lifecycle notifications to registered listeners.
- Persisting/restoring sessions per Manager configuration.
- Transferring session state between nodes when clustering is configured.

Distinguish the **Session Manager** from the **application database**: the Manager stores HTTP session state; orders, payments, customer records, and transactions require durable business data sources.

## 3. Basic HttpSession Lifecycle and API

A session is created on demand, used across multiple requests, and eventually expires from inactivity or is invalidated explicitly.

### Checking a Session Without Creating a New One

~~~java
HttpSession session = request.getSession(false);
if (session == null) {
    response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
    return;
}
~~~

`getSession(false)` avoids creating a session when the client lacks a valid one. Use this when checking an existing session; avoid accidentally creating sessions for crawlers or anonymous hits.

### Destroying the Session on Logout

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
~~~

`invalidate()` renders the server-side session invalid and triggers lifecycle callbacks. Clearing only the browser cookie without invalidating server-side is insufficient to revoke a session.

### Listener for Observing Sessions

~~~java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionListener;

@WebListener
public class SessionAuditListener implements HttpSessionListener {
    @Override
    public void sessionCreated(HttpSessionEvent event) {
        // Increment metrics; never log raw session IDs.
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        // Decrement metrics or release matching auxiliary state.
    }
}
~~~

Listeners are useful for metrics and cleanup, yet must not hold critical business logic demanding exactly-once guarantees tied to session expiration; callbacks may not execute if the JVM terminates abruptly.

## 4. Strategy 1: StandardManager and In-RAM Sessions

`org.apache.catalina.session.StandardManager` is Tomcat's standard Manager. While the application runs, sessions reside in the instance's JVM memory.

~~~text
Browser A  --> Tomcat A
               └─ StandardManager
                    ├─ Session A
                    └─ Session B

Browser C  --> Tomcat B
               └─ StandardManager
                    └─ Session C
~~~

**Benefits:** simple, fast in-RAM lookups, no dependency on an external session store during normal operation.

**Limitations:** sessions on Tomcat A do not automatically exist on Tomcat B; session count and attribute size increase heap/GC pressure; a JVM crash loses unsaved data.

This model suits small internal apps, dev environments, or services where users can accept re-logging in after a node failure. Never use local-only sessions while promising seamless failover across multiple instances.

## 5. StandardManager and Persistence on Graceful Shutdown

`StandardManager` has a mechanism to serialize sessions to a file when the Context stops **normally**, then restore them per Tomcat version rules and config. This is not continuous persistence after every session change.

Illustrative configuration in a Context descriptor:

~~~xml
<Context>
    <Manager
        className="org.apache.catalina.session.StandardManager"
        pathname="SESSIONS.ser" />
</Context>
~~~

A relative `pathname` typically resolves under the Context's work directory. Setting `pathname=""` disables corresponding persistence. Check defaults for your exact Tomcat version rather than assuming all environments match this example.

**Limitations to remember:**

- Does not guarantee recovery after forced JVM kills, power loss, or filesystem corruption.
- Does not automatically synchronize sessions across instances.
- Objects stored in sessions must be serializable and compatible with code after redeployment.
- Session files may contain sensitive data; protect read/write permissions, backups, and lifecycle.
- Expired sessions or sessions ineligible for restoration may not recover.

If the goal is "clean restarts do not drop user sessions," test empirically with real session data. If the goal is "arbitrary node death keeps sessions alive," `StandardManager` persistence alone is insufficient.

## 6. Strategy 2: PersistentManager and Store

Tomcat offers `org.apache.catalina.session.PersistentManager` paired with a `Store` to persist and optionally swap/passivate sessions per policy. Common Stores:

- `FileStore`: writes session data to the filesystem.
- `JDBCStore`: writes to a database using an appropriate schema/driver/config.

Illustrative example:

~~~xml
<Context>
    <Manager
        className="org.apache.catalina.session.PersistentManager"
        saveOnRestart="true"
        minIdleSwap="60"
        maxIdleSwap="600">

        <Store
            className="org.apache.catalina.session.FileStore"
            directory="/var/lib/tomcat/session-store/shop" />
    </Manager>
</Context>
~~~

This illustrates Manager–Store structure, not a copy-paste production config. Exact meanings of `minIdleSwap`, `maxIdleSwap`, backup behavior, timeouts, and defaults must be verified in documentation for your Tomcat version.

Operational notes:

- The Store is not necessarily updated after **every `setAttribute`**.
- Serialization/deserialization consumes CPU and I/O, especially with large sessions.
- Bound disk/store growth, restrict permissions, and monitor I/O errors.
- A local `FileStore` does not become a safe shared session store across multiple nodes.
- `JDBCStore` adds database, connection, schema, and latency dependencies.
- When Java classes change across deploys, previously saved sessions may become unreadable.

Use `PersistentManager` when a specific swap/persistence strategy is needed and power-loss, store-failure, failover, and class-compatibility scenarios are thoroughly understood.

## 7. Strategy 3: Tomcat Clusters and Session Replication

For multiple instances serving the same application, Tomcat supports clustered session replication when fully deployed and configured.

| Manager | Idea | Trade-offs |
|---|---|---|
| `DeltaManager` | Replicates session deltas across cluster members per cluster config | Network/serialization cost grows rapidly with node count or frequent updates |
| `BackupManager` | Organizes primary and backup session replicas across the cluster | Requires understanding backup nodes, membership, failover, and synchronization |

Merely changing the Manager `className` is not enough for HA. You must also configure `Cluster`, channel/transport, membership, replication valve, private networking, and version-supported components.

~~~mermaid
flowchart LR
    B[Client] --> LB[Load balancer]
    LB --> A[Tomcat A]
    LB --> C[Tomcat B]
    A <-->|Replicate session| C
    A --> DB[(Business database)]
    C --> DB
~~~

If A fails, B can continue using the replicated session provided data finished syncing, the session has not expired, and application classes are compatible. You cannot assume updates made moments before a crash were replicated successfully.

**Cluster checklist:** small and serializable sessions; consistent app/context configs; replication channels restricted to trusted nodes; adequate network bandwidth/GC headroom; monitored replication logs; tested node kills mid-mutation.

## 8. Session Affinity: Sticky Sessions Are Not Replication

Load balancers can be configured with **session affinity** so consecutive requests from one user return to the same Tomcat instance.

~~~text
Browser A --> LB --> Tomcat A (holds session A)
Browser A --> LB --> Tomcat A (next request)
Browser B --> LB --> Tomcat B (holds session B)
~~~

Tomcat lets you configure a route in `Engine`:

~~~xml
<Engine
    name="Catalina"
    defaultHost="localhost"
    jvmRoute="tomcat-a">
    <!-- Hosts and applications -->
</Engine>
~~~

Each instance uses a distinct route ID. Load balancers may use a session ID suffix or a dedicated affinity cookie to select nodes; verify your exact balancer config rather than assuming proxies automatically parse `jvmRoute`.

**Sticky routing only directs traffic back to the node holding the session.** If that node dies, standby nodes lack old session data unless replication or a shared store is deployed. During rolling deployments, draining a node out of the pool drops sessions for users pinned to it.

## 9. Strategy 4: Shared External Session Store Outside the JVM

Some frameworks or integration libraries store session state in Redis or a database, such as Spring Session in compatible apps. This is **not** built automatically into Tomcat's default `StandardManager`.

~~~text
                    Load balancer
                     /          \
                  Tomcat A    Tomcat B
                     \          /
                      \        /
                    Shared Session Store
                     Redis / Database
~~~

Potential benefits:

- Any node can access sessions written to the shared store.
- Reduces dependence on local JVM state; friendlier to autoscaling.
- Centralizes TTL management and session observability.
- More flexible instance rollouts/replacements if data formats remain compatible.

Trade-offs and risks:

- Adds network round-trips and latency; the store can become a bottleneck.
- Requires HA, backups, secured network access, and store monitoring.
- Session data needs compatible schemas/serializers across application versions.
- Must understand when TTL refreshes and how failed store connections behave.
- Concurrent requests updating a session can conflict or cause lost updates.
- A shared store does not by itself solve order/payment idempotency.

When using framework-based external stores, check Jakarta Servlet/Tomcat compatibility along with Filter ordering or session wrappers in the request pipeline.

## 10. Comparison Table of Session Storage Options

| Option | Survives Crash | Multi-Instance | Complexity | Best Fit |
|---|---|---|---|---|
| `StandardManager` RAM-only | Not guaranteed | Not shared automatically | Low | Dev, internal tools, re-login acceptable |
| `StandardManager` persistence on clean stop | Depends on clean stop & serialization; not crash-safe | Not shared automatically | Low–Medium | Controlled restarts |
| `PersistentManager` + Store | Depends on write policy & Store durability | No automatic HA | Medium | Tested passivation/swap & persistence |
| `DeltaManager` / `BackupManager` | Possible if replica already synced | Yes, in properly configured cluster | High | HA Tomcat clusters |
| External session store | Depends on store durability & HA | Shareable across nodes | Medium–High | Multi-instance scaling, container orchestration |
| API independent of server-side sessions | No `HttpSession` recovery needed | Friendly to stateless requests | Custom auth & data design | Token-based APIs |

Choose based on SLA, tolerance for user re-logins, RTO/RPO targets, session volume, update frequency, node count, latency, and operational maturity. No single option is optimal for every system.

## 11. Sessions vs. JWT / Token-Based Authentication

Server-side `HttpSession` and JWT represent two different designs for authentication state.

- Sessions can be revoked server-side via `invalidate` or Manager policies, yet require matching store/routing across multiple nodes.
- Access tokens/JWTs can be verified without reading `HttpSession` on every request, yet early revocation and refresh token security need separate mechanisms.
- Signed JWTs **do not automatically encrypt payloads**; never put secrets inside client-readable tokens.
- Stateless APIs still require databases for business data and often need token revocation lists, quotas, or security state.

An application can use session cookies for web UIs and tokens for APIs. Do not overhaul an entire session architecture simply because one component uses JWT.

## 12. Timeouts and Session Expiration Conditions

In the application's deployment descriptor:

~~~xml
<session-config>
    <!-- Unit: minutes -->
    <session-timeout>30</session-timeout>
</session-config>
~~~

In Java:

~~~java
HttpSession session = request.getSession();
session.setMaxInactiveInterval(15 * 60); // Unit: seconds
~~~

**Different units:** `session-timeout` in `web.xml` uses minutes, whereas `setMaxInactiveInterval(int)` uses seconds. Negative values in the API disable inactivity expiration, which is generally unsafe for production authenticated sessions.

| Timeout Type | What Expires? |
|---|---|
| `HttpSession` idle timeout | Session unused beyond the permitted inactivity window |
| Absolute login lifetime | Maximum login duration even while session stays active; typically managed by app/IdP |
| Load balancer idle timeout | Idle HTTP/TCP connection, not `HttpSession` |
| External store TTL | Session record in Redis/DB; policy must align with application |
| Remember-me token lifetime | Persistent login token with its own lifecycle and revocation |

Actual session cleanup timing depends on request accesses or background expiry scans. Never assume millisecond-exact eviction schedules from idle timeout configs.

## 13. What Should and Should Not Be Stored in HttpSession?

**Store small, reconstructible data or references:**

- Controlled user ID or authenticated session metadata.
- Locale, timezone, UI preferences.
- Cart ID, draft ID, or durable workflow ID.
- Short-lived interaction state with explicit TTL.

**Avoid storing:**

- JDBC `Connection`, `EntityManager`, threads, sockets, file handles.
- Large object graphs or per-user business caches.
- Passwords, private keys, or unprotected sensitive credentials.
- Critical data residing solely in in-RAM sessions.
- Non-serializable objects when persistence/replication is required.
- Transactional state clients may submit repeatedly.

For example, if each session holds 200 KB across 20,000 active sessions, raw payload alone reaches roughly **4 GB** before object, Manager, JDK, and GC overhead. Keeping sessions small usually matters far more than simply bumping JVM heap.

## 14. Serializable and Compatibility Across Redeploys

Persistence and replication typically serialize session attributes. Example of a simple DTO:

~~~java
package com.example.web;

import java.io.Serializable;

public final class CartPreferences implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String currency;
    private final String locale;

    public CartPreferences(String currency, String locale) {
        this.currency = currency;
        this.locale = locale;
    }

    public String getCurrency() { return currency; }
    public String getLocale() { return locale; }
}
~~~

Merely adding `implements Serializable` does not guarantee deserialization succeeds across releases. Risks include package/class renames, changing `serialVersionUID`, altered field types, missing nested dependencies, or two versions defining identical classes with diverging semantics.

**Safer pattern:** store identifiers, simple fields, and explicit schema versions, fetching current business data from the database. Avoid serializing entity graphs or JPA proxies.

Serialized Java data must be protected from tampering: deserializing untrusted objects creates severe security vulnerabilities. Restrict write access to stores, secure transport, and control permitted classes/formats.

## 15. Concurrency Between Requests Sharing a Session

One user can open two tabs and trigger concurrent requests:

~~~text
Tab A: reads cartQuantity = 2
Tab B: reads cartQuantity = 2
Tab A: increments and writes = 3
Tab B: increments and writes = 3
Result: one update lost
~~~

The container protects internal attribute management structures, yet does not make read–modify–write sequences atomic or mutable Java objects thread-safe.

Appropriate countermeasures:

- Database transactions/optimistic locking for business data.
- Atomic update commands where suitable.
- Never hold session locks across slow database or network calls.
- For external stores, check last-write-wins, compare-and-set, or conflict policies.
- Never treat `synchronized(session)` as a cross-node lock: it synchronizes only threads touching that exact object inside one JVM.

## 16. Session Cookie Security and Session Fixation

Session IDs can be used to impersonate users if stolen. Apply:

- **Secure:** transmit session cookies exclusively over HTTPS.
- **HttpOnly:** block normal JavaScript from reading the cookie directly.
- **SameSite:** pick `Lax`/`Strict`/`None` matching cross-site flows; `None` requires `Secure` in modern browsers.
- **Path/Domain:** constrain cookies to minimal required scope.
- Never log raw `JSESSIONID` or embed IDs in URLs when avoidable.
- Enforce CSRF protection on state-changing operations; `SameSite` does not replace all CSRF controls.
- Rotate IDs on login and invalidate sessions on logout.

Example session cookie configuration:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

When TLS terminates at a reverse proxy, handle forwarded scheme safely and block uncontrolled client HTTP access to backends.

After successful authentication, call:

~~~java
request.changeSessionId();
~~~

This is the Servlet API defense against session fixation. If a security framework already rotates IDs, avoid duplicating or disrupting its lifecycle. Logout must invalidate the server-side session and revoke other credentials/tokens per application policy.

Tomcat supports `CookieProcessor` settings like `sameSiteCookies` in supported versions. Verify against your exact Tomcat branch and cross-site callback/SSO requirements before choosing values.

## 17. Failover, Rolling Deployments, and Sessions

Suppose two instances serve traffic:

~~~text
Browser --> Load balancer --> Tomcat A (v1)
                          --> Tomcat B (v1)
~~~

If A leaves the pool:

| Active Strategy | Likely Outcome |
|---|---|
| RAM-only on A | Users routed to B normally lose their sessions |
| Sticky to A, A down | Stickiness no longer helps |
| Replication A → B | B can continue if session arrived and classes match |
| Shared session store | B can continue if store and TTL remain valid |
| Parallel deployment v1/v2 | Old sessions may remain routed to old Context version per Tomcat rules |

Proper rolling deployments maintain overall service availability, **not automatic session preservation for every user**.

When planning releases, verify old/new session formats, database schema compatibility, traffic draining, session affinity, active session counts, and rollback safety. When two versions read/write a shared store, enforce schema/session compatibility instead of assuming Java-serialized objects always remain compatible.

## 18. Parallel Deployment and Versioned Context Sessions

Tomcat supports naming WARs with `##`:

~~~text
webapps/
├── shop##v1.war
└── shop##v2.war
~~~

Both artifacts serve context path `/shop` as distinct versions. Tomcat continues routing requests carrying valid old-version sessions to the old version, while requests without valid matching sessions route to the latest version per version-selection rules.

Notes:

- v1 and v2 may still share the same database, cache, and message broker.
- Sessions in v1 do not automatically become v2 sessions.
- Undeploying v1 disrupts any remaining active v1 sessions.
- Monitor active sessions per version to decide when to retire v1.

Parallel deployment eases session-class changes during releases, yet offers no protection if **the JVM hosting both Context versions** fails.

## 19. Session Metrics and Diagnostics

Tomcat usually exposes Manager metrics via JMX, though ObjectNames and attributes vary by version and Context. Monitor:

| Signal | Meaning |
|---|---|
| Active sessions | Number of currently existing sessions |
| Session creation / expiration | Creation, expiration, or session churn rates |
| Rejected sessions | Whether configured session limits are being hit |
| Serialized attribute/session size | Heap, store, and replication pressure |
| Store read/write latency | Risk of delays or recovery failures |
| Replication failures | Lost or lagging synchronization between nodes |
| Heap/GC pauses | Impact of high session counts or oversized objects |
| Login rate post-rollout | Rate of unexpected user logouts |
| Load balancer routing | Whether affinity routes to expected nodes |

Common issues:

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Forced re-login after restart | RAM-only or persistence inactive | Manager, `pathname`/Store, shutdown/restore logs |
| Session lost when switching nodes | Missing replication/shared store or broken stickiness | LB route, `jvmRoute`, cluster/store |
| `InvalidClassException` on restore | Incompatible serialized class | Package, `serialVersionUID`, WAR version |
| Cookie present yet session missing | Session expired, wrong Context/cookie path, or wrong node | `JSESSIONID`, Manager, TTL, Context |
| Rapid session growth and heap exhaustion | Accidental session creation, long timeouts, large attributes | `getSession()`, heap, active counts |
| Cart updates lost | Concurrent requests mutating state | Transactions, locking, service code |
| Logout fails to revoke access | Only cookie cleared, other tokens remain valid | `invalidate`, auth framework, revocation |
| External store overloaded | Huge sessions, high write frequency, store bottleneck | Store QPS/latency, serializer, cache |
| Replication lagged behind failure | Node crashed right after attribute mutation | Cluster health, lag, failover tests |

Never put raw session IDs or sensitive attributes in access logs. Use dedicated correlation IDs to trace requests across layers.

## 20. Hands-On Exercise: Testing Restarts and Failover

Create a Servlet counting requests per session, e.g. at `/session-counter`. The snippet uses Jakarta APIs for Tomcat 10.1; Tomcat 9 requires `javax.servlet`.

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/session-counter")
public class SessionCounterServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        HttpSession session = request.getSession();
        Integer prior = (Integer) session.getAttribute("counter");
        int next = prior == null ? 1 : prior + 1;
        session.setAttribute("counter", next);
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("count=" + next);
    }
}
~~~

Preserve cookies with `curl`:

~~~bash
curl -i -c cookies.txt -b cookies.txt \
  http://127.0.0.1:8080/shop/session-counter

curl -i -c cookies.txt -b cookies.txt \
  http://127.0.0.1:8080/shop/session-counter
~~~

Consecutive calls normally return `count=1` and `count=2`. Next, on **staging**, test:

1. Gracefully restart Tomcat and resend a request with the saved cookie.
2. Where permitted in test environments, abruptly stop the instance to observe session-loss conditions.
3. Across multiple nodes, send requests through node A then B, comparing sticky vs. non-sticky routing.
4. Enable your chosen persistence, replication, or shared store mechanism and inspect corresponding logs/metrics.
5. Redeploy a new WAR modifying attribute structure and observe compatibility.
6. Verify both the `JSESSIONID` cookie and **actual attribute values**: having a cookie does not prove the session survived.

Never kill production instances or tamper with real sensitive user data merely to observe session loss.

## 21. Strategy Selection Scenarios

**Single Tomcat instance, internal app:** in-RAM `StandardManager` is usually sufficient when re-login after failures is acceptable. Keep sessions small, timeouts sensible, and back up business data separately.

**Single instance needing sessions preserved across clean restarts:** `StandardManager` persistence or `PersistentManager` can work, provided serialization and restoration are tested with matching artifacts and zero guarantees are promised for JVM crashes.

**Multi-node requiring HA:** evaluate Tomcat cluster replication versus a shared session store based on bandwidth, node count, session churn, and operational complexity.

**Containerized, autoscaling systems:** minimize local JVM state; consider a shared session store via compatible frameworks or stateless APIs with separate authentication and database persistence.

**Rolling deployments altering models:** keep session data tiny and versioned, test v1/v2 compatibility, and consider parallel deployment to preserve old sessions during transitions.

## 22. Production Checklist

- [ ] Identified exactly which attributes the application needs in `HttpSession`.
- [ ] Explicitly selected `StandardManager`, `PersistentManager`, cluster manager, or external session layer.
- [ ] Tested restarts, crashes, and failovers against target SLAs.
- [ ] Aligned idle timeouts, absolute session lifetimes, and external store TTLs.
- [ ] Session cookies enforce `Secure`, `HttpOnly`, `SameSite`, and proper path/domain scope.
- [ ] Rotates IDs post-login, fully invalidates on logout, and protects against CSRF.
- [ ] Sessions kept small; no JDBC Connections, Threads, secrets, or sole-source business data stored.
- [ ] Attributes requiring persistence/replication are serializable and compatible across redeploys.
- [ ] Concurrent requests sharing a session use a strategy preventing lost updates.
- [ ] Sticky sessions, `jvmRoute`, and replication/stores align with load balancer config.
- [ ] Clusters/stores are secured, monitored, and failover-tested.
- [ ] Session persistence never replaces business transactions or backups.
- [ ] Metrics cover active sessions, session churn, store I/O, replication errors, and heap/GC.
- [ ] Tested rolling deployments and rollbacks with mixed old/new sessions on staging.
- [ ] Runbooks exist for mass logouts or store unavailability.

**Conclusion:** `HttpSession` is the API applications use to access session state, whereas the **Session Manager and storage architecture** determine whether session data stays in RAM, persists to a Store, or replicates across nodes. Shutdown persistence is not failover; sticky sessions are not replication; external stores ease sharing at the cost of network overhead and consistency requirements. Keeping sessions small, securing cookies, and decoupling durable business data from Tomcat lifecycles form the foundation for stable production deployments.
