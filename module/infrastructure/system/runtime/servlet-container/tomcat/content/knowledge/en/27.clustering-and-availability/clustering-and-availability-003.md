# Stateless vs. Stateful (Session-Backed) Applications

When moving a Java web application from a single Apache Tomcat instance to **multiple Tomcats behind a load balancer**, a question even more important than the node count is: **does the next request depend on state stored inside the JVM that handled the previous request?** If not, load balancing, upgrades, and node replacement are usually much simpler. If it does, operators must also design **session affinity, session replication, or an external state store**; otherwise, failover can cause lost logins, empty carts, or interrupted workflows.

In this lesson, a "**stateless (sessionless) application**" means an application that does not rely on `HttpSession` or user state tied to a specific Tomcat instance to process the next request. A "**session-backed (stateful) application**" uses some form of **server-side session state**, typically `jakarta.servlet.http.HttpSession`. These are two **state design styles**, not two Connector types or automatic labels assigned by Tomcat to a WAR.

A "stateless" API may still use databases, caches, queues, authentication tokens, or transactions within the scope of **a single request**. Conversely, an application using `HttpSession` can still run across multiple nodes if state is managed properly. The goal of HA is not simply adding Tomcats, but keeping behavior predictable when a node slows down, restarts, crashes unexpectedly, or releases a new version.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between **stateless request handling**, server-side sessions, and durable business state.
- Detect whether an application/framework inadvertently creates `HttpSession` even when Servlet code never explicitly calls `getSession()`.
- Use `getSession(false)`, `getSession(true)`, `JSESSIONID`, and timeouts with accurate semantics.
- Understand why a stateless WAR can distribute requests across multiple Tomcats without sticky sessions.
- Describe `Engine.jvmRoute`, cookie suffixes, and sticky routing configuration on a reverse proxy.
- Differentiate **sticky sessions**, **session replication**, and **external/shared session stores**.
- Understand `StandardManager`, `DeltaManager`, `BackupManager`, `PersistentManager`, and their recovery boundaries.
- Design serializable session attributes, handle concurrency, and maintain compatibility during rolling deployments.
- Assess risks around session fixation, cookies, CSRF, tokens, and cluster channels.
- Plan health checks, draining, failover, load testing, and session/replication monitoring.
- Select appropriate strategies for stateless APIs, web logins, shopping carts, and services requiring high availability.

## 1. Distinguish Types of "State" Before Deciding Architecture

The word `state` covers many different concepts. When discussing clustering, specify **where state lives, how long it persists, and who is responsible for recovery**.

| State Type | Example | Scope | Risk When Tomcat Dies |
|---|---|---|---|
| **Request-local state** | Local variables in `doGet`, JSON processing objects | Single request | In-flight request may fail; new requests need no old state |
| **Server-side HTTP session** | User ID, temporary cart, CSRF token in `HttpSession` | Per web application session | Lost if stored only in dead node's RAM with no recovery mechanism |
| **Application in-memory state** | `static Map`, local cache, singleton service | Per JVM/classloader | Lost/reset on JVM/redeploy; can diverge across nodes |
| **State stored outside the JVM** | Database, Redis, distributed cache | External system | Can survive node crash, but that store must also be HA |
| **Client-side state** | JWT, signed cookie, UI local storage | Client/Browser | Not lost on Tomcat restart, but needs validation, TTL, revocation, and security |
| **Business transaction state** | Orders, payments, accounts | Database/event store | Needs dedicated commit/idempotency/consistency mechanisms |

**Not holding `HttpSession` does not mean the system has no state.** An API might store no sessions yet still have PostgreSQL as a shared single point of failure. Likewise, long-lived business data (orders, payments) should not live solely in a session: sessions can expire or be invalidated.

### 1.1. Design Check Question

Suppose request A updates a shopping cart and request B reads it back. If B lands on **a different Tomcat** or A ends with the JVM being killed, does B still read the right data? If not, the system has a **node-local state dependency** that must be accounted for in the HA architecture.

~~~text
Client -> Load balancer -> Tomcat A -> state in A's RAM
                      |
                      +-> Tomcat B -> cannot see state in A's RAM
~~~

The design can address this via affinity, replication, or an external store; each option carries different costs and limitations.

## 2. Stateless Application: Exact Meaning in Tomcat

A stateless endpoint processes requests solely from **request inputs and shared data sources**, without requiring the prior request to have run on the same Tomcat.

For example, `GET /catalog/products/42`:

1. Client sends a request carrying appropriate authentication credentials.
2. Tomcat A or B runs compatible versions of code and config.
3. The Servlet/service looks up product `42` from a database/cache with managed coherence.
4. The response is returned without creating a new `HttpSession`.
5. The next request can go to another node and still remain business-correct.

~~~text
            +-- Tomcat A --+
Browser ----|              |---- Database / external services
            +-- Tomcat B --+
             any healthy node
~~~

**Stateless at the HTTP session level** does not mean every method is safe/idempotent. `POST /orders` still has side effects and needs an idempotency key/deduplication if a client or proxy retries after a timeout. Having no session does not prevent duplicate orders caused by retries.

### 2.1. A Minimal Stateless Servlet

Tomcat 10.1/11 (Jakarta Servlet) example:

~~~java
package com.example.catalog.web;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/health/ready")
public final class ReadyServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        // Do not call getSession(): avoid creating a session for a health check.
        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write("ready");
    }
}
~~~

This is a minimal example; real readiness checks must evaluate **essential** dependencies and draining state while avoiding heavy DB queries or session creation on each probe. `ReadyServlet` never calls `getSession()`, yet **other Filters/frameworks on the request path might still create a session**: therefore, observe runtime behavior rather than reading the Servlet code alone.

### 2.2. Testing Without Creating a Session

In a request where you only want to check whether a session already exists:

~~~java
jakarta.servlet.http.HttpSession existing = request.getSession(false);
if (existing == null) {
    // No current session; do not create a new one.
}
~~~

`getSession(false)` returns `null` if no valid session exists; `getSession()` with no arguments equals `getSession(true)` and can **create a new session**. If authentication Filters, template engines, JSPs, or frameworks create sessions, an endpoint may still return `Set-Cookie: JSESSIONID=...` even when the handler itself does not touch sessions.

### 2.3. How to Spot an Accidentally Stateful Application

- Check whether responses emit `Set-Cookie: JSESSIONID=...` and subsequent requests send the cookie back.
- Search for `request.getSession()` or `request.getSession(true)` in Servlets/Filters/Listeners or framework configuration.
- Determine whether authentication, CSRF tokens, flash messages, shopping carts, locales, or form wizards are stored in `HttpSession`.
- Look for `static Map<userId,...>`, local caches requiring consistency, or Java singletons holding per-user data.
- Send the same request sequence across **two different nodes** (in a lab) and inspect session and business outcomes.
- Inspect Tomcat `Manager.activeSessions`/session counters per Context when monitoring access is available.

Do not use the presence or absence of `JSESSIONID` as **absolute proof**: an app might hold state in another cookie or Redis, and a proxy may inject its own affinity cookie unrelated to Tomcat sessions.

## 3. Session-Backed Applications: The `HttpSession` Lifecycle

`HttpSession` stores attributes scoped to **a single session of a single web application**. Sessions are managed by Tomcat via a Context `Manager`, which is completely separate from the `/manager` web application.

~~~text
Browser
  |
  | POST /catalog/cart/add
  | Cookie: JSESSIONID=ABC.nodeA (if already present)
  v
Tomcat A -> Context /catalog -> Session Manager
                                  |
                                  +-- Session ABC
                                        userId = 17
                                        cartCount = 2
                                        csrfKey = ...
~~~

One browser can hold **multiple sessions** (across Contexts, browser profiles, private windows), and an HTTP session does not necessarily represent an authenticated user. A session is simply a container binding state to a sequence of requests; authentication/authorization must be handled separately.

### 3.1. Important APIs

| API | Purpose | What to Avoid |
|---|---|---|
| `request.getSession(false)` | Retrieve existing session without creating a new one | Do not dereference without checking for `null` |
| `request.getSession(true)` or `getSession()` | Get or create session | Never call casually in health/stateless APIs |
| `session.getAttribute(name)` | Read an attribute | Retrieved objects may be mutable / not thread-safe |
| `session.setAttribute(name, value)` | Write/replace a value | Clusters require proper serialization/replication |
| `session.removeAttribute(name)` | Remove an attribute | May trigger binding/listener logic |
| `session.invalidate()` | Destroy current session | Use on logout properly; do not assume all external tokens are revoked |
| `request.changeSessionId()` | Rotate the ID of an existing session | Should be called upon privilege elevation/authentication to prevent fixation |
| `session.setMaxInactiveInterval(seconds)` | Set inactivity timeout (seconds) | Not an absolute maximum lifetime |

The Servlet spec uses inactivity to expire sessions. A session can stay alive indefinitely if valid requests keep arriving; if your system needs an **absolute login expiration**, enforce that policy at the application/identity layer.

### 3.2. Example POST Writing to Session and GET Reading Back

The following Servlet is an **illustrative lab**, lacking production authentication/CSRF/validation. It stores a serializable `Integer` instead of keeping an uncontrolled large object:

~~~java
package com.example.catalog.web;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/cart/count")
public final class CartCountServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(false);
        Integer count = session == null ? null
                : (Integer) session.getAttribute("cartCount");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write(Integer.toString(count == null ? 0 : count));
    }

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response) throws IOException {
        // Lab: production needs authentication, CSRF protection, and business rules.
        HttpSession session = request.getSession(true);
        synchronized (session) {
            Integer old = (Integer) session.getAttribute("cartCount");
            session.setAttribute("cartCount", old == null ? 1 : old + 1);
        }
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }
}
~~~

Key takeaways: use `POST` to mutate state and `GET` to read; a simple `Integer` is serializable and calling `setAttribute` ensures the container detects the change. `synchronized(session)` only illustrates **concurrency synchronization within a single JVM** if requests lock on the exact same object instance; it is **not a distributed lock** and does not stop two nodes from concurrently mutating separate session copies. Production code needs mechanisms suited to data semantics (atomic updates/idempotency/DB) rather than locking on `HttpSession`.

## 4. Session ID, Cookies, and Context Scope

Tomcat typically identifies sessions using the `JSESSIONID` cookie. If `Engine.jvmRoute` is configured, generated session IDs can carry a route suffix:

~~~http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=9A6C8E...nodeA; Path=/catalog; Secure; HttpOnly
~~~

Subsequent request:

~~~http
GET /catalog/cart/count HTTP/1.1
Host: app.example.test
Cookie: JSESSIONID=9A6C8E...nodeA
~~~

The value above is **synthetic**. Real session IDs contain secret randomness and must never be logged in full. The route suffix assists load balancing—it **does not** encrypt or protect session contents. The cookie carries only the **session identifier key**, not Tomcat's entire session object.

### 4.1. Session Scope

- Each web application Context has its own `Manager`; e.g., `/catalog` and `/reports` do not automatically share session attributes.
- A `Path=/catalog` cookie tells the browser to send the cookie only to matching paths, though cookie path **is not an absolute security isolation boundary** between apps.
- If multiple Contexts share the `JSESSIONID` cookie name, domain/path and session ID routing must be tested to avoid collisions.
- When a reverse proxy rewrites public paths, ensure cookie `Path`/`Domain`/`Secure` match the URL visible to users.
- Tomcat supports URL-based session tracking (`;jsessionid=...`) when enabled; this leaks session IDs much more easily via logs, browser history, or `Referer` headers than cookies.

For apps that can rely on cookies, typically configure `<tracking-mode>COOKIE</tracking-mode>` in `web.xml` to avoid unnecessary URL rewriting. If the app/framework must support clients with cookies disabled, assess the risks separately.

## 5. Load Balancing a Stateless Application

When all requests are independent of node-local sessions, the LB can pick any healthy backend using an appropriate algorithm:

~~~text
Client request 1 -> LB -> Tomcat A -> DB
Client request 2 -> LB -> Tomcat B -> DB
Client request 3 -> LB -> Tomcat A -> DB

No need to recover an HttpSession from the previous node.
~~~

Advantages of this design:

- Easy to use round-robin/least-connections/weighted routing without parsing route cookies.
- When Tomcat A stops, **new** requests can shift to Tomcat B as long as B has capacity.
- Rolling deployments, autoscaling, and instance replacement are much smoother.
- Zero memory/network spent replicating `HttpSession` per client.
- No need to manage session serialization or class mismatches just to distribute requests.

However, **being sessionless does not mean zero downtime**. In-flight requests on a dying node can still fail. Other nodes need sufficient worker capacity, the proxy must eject unhealthy nodes, shared DB/services must stay available, and side-effecting operations require idempotency.

### 5.1. When Stateless Apps Still Break Across Nodes

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Request A succeeds, request B sees stale data | Unsynchronized local cache, DB replica lag | Cache coherence and read-after-write contract |
| JWT accepted on A but rejected on B | Differing signing keys, clocks, audience/issuer, or config | Key synchronization/rotation and NTP |
| File uploaded on A returns 404 when downloaded from B | File written to A's local disk | Object storage/shared durable storage |
| Stateless API returns 500 when one node gets traffic | Inconsistent WAR/config/secrets/JNDI | Image digest, environment, per-node readiness |
| Retried POST creates two transactions | Missing idempotency key and deduplication | Business transaction design |

**Statelessness only removes one category of node-local dependency**; it does not replace distributed data design or DB/cache HA.

## 6. Load Balancing a Session-Backed Application: Sticky Sessions

With `HttpSession` living only in Tomcat A's RAM, subsequent requests must return to A to read `cartCount` and login state. **Session affinity/stickiness** is the proxy's ability to prefer the same node for the same session.

~~~text
Client Cookie: JSESSIONID=abc.nodeA
                   |
                   v
                 Proxy
               /       \
              v         v
          Tomcat A    Tomcat B
          session abc   (no abc)
              ^
              | prefer route nodeA
~~~

Tomcat supports `jvmRoute` at the `Engine` level. When `jvmRoute=nodeA`, IDs generated by Tomcat carry the `.nodeA` suffix, suitable for proxies that understand this routing convention.

### 6.1. Route Configuration in Tomcat

Excerpt of node A's **existing `Engine`**:

~~~xml
<Engine name="Catalina" defaultHost="localhost" jvmRoute="nodeA">
    <!-- Existing Host/Realm/Context elements preserved. -->
</Engine>
~~~

Node B uses `jvmRoute="nodeB"`. Do not add a second `Engine` inside the same `Service`; each `Service` has only one `Engine`. `jvmRoute` values must be **unique** among Tomcats sharing a session pool and must match the route declared on the LB.

### 6.2. Apache HTTP Server `mod_proxy_balancer` Example

An httpd 2.4 fragment, omitting full TLS/front-end/network hardening:

~~~apache
ProxyRequests Off
ProxyPreserveHost On

<Proxy "balancer://catalog-pool">
    BalancerMember "http://10.50.0.11:8080" route=nodeA
    BalancerMember "http://10.50.0.12:8080" route=nodeB
    ProxySet lbmethod=byrequests stickysession=JSESSIONID
</Proxy>

ProxyPass        "/catalog/" "balancer://catalog-pool/catalog/" connectiontimeout=3 timeout=30
ProxyPassReverse "/catalog/" "balancer://catalog-pool/catalog/"
~~~

The `10.50.0.x` IPs illustrate a private network only; configure TLS, firewalls, health/readiness, forwarding headers, and anti-spoofing at the edge proxy. `mod_proxy_balancer` can inspect the session ID route suffix, though proper policy also depends on the session cookie, context path, and backend behavior. Never expose HTTP/AJP Connectors directly to the Internet.

### 6.3. Sticky Sessions Do **Not** Replicate Data

If A dies:

1. The LB detects `nodeA` is unhealthy.
2. Requests carrying `.nodeA` may fail over to `nodeB` per failover policy.
3. `nodeB` **does not automatically have** A's `HttpSession` without replication or a shared store.
4. Users may see an empty cart, HTTP 401, or a forced re-login.

Sticky sessions alone are insufficient to guarantee user session availability. Conversely, session replication does not make LB health checks or draining work automatically either.

## 7. Strategies for Preserving State When a Node Dies

| Design | Normal Requests | Sudden Node Death | Cost / Considerations |
|---|---|---|---|
| **Stateless app + durable external data** | Runs on any node | New requests shift to another node | Requires HA for DB/cache/token verification |
| **RAM session + sticky** | Returns to owning node | Sessions on A may be lost | Simple; accepts re-login/temporary state loss |
| **RAM session + Tomcat replication** | Usually sticky to reduce overhead | Backup node holds replicated session | Serialization, replication/network cost, races/staleness |
| **External session store** | Reads state from storage via suitable Manager/framework | New node queries shared store | Store HA/latency/locking/TTL and integration library |
| **Signed client-side token/cookie** | Verified per request | Independent of session RAM | Revocation, key management, token size, replay |
| **Business state in DB** | Reads/writes durable data | Committed transactions preserved | Schema migrations, transactions/idempotency, DB HA |

A system can **combine approaches**: login via signed tokens, shopping carts in the DB, rate limiters in Redis, and Tomcat holding only request-local state. Or a traditional app can use `HttpSession` + sticky + replication to avoid heavy refactoring. No single strategy wins every scenario.

## 8. `StandardManager` and the Limits of Local Persistence

By default, Tomcat provides a `Manager` per Context, typically `org.apache.catalina.session.StandardManager` unless configured otherwise. `StandardManager` can **save sessions to disk on a normal Context shutdown/reload and restore them on startup**, depending on `pathname` and serialization conditions. This is a **lifecycle persistence** mechanism, not continuous replication to another Tomcat.

Crucial distinctions:

- **Graceful restart on the same node:** some sessions may be written to disk and reloaded if properly configured, the file survives, classes remain compatible, and data is serializable.
- **JVM crash / `SIGKILL` / `OOMKilled`:** no guarantee sessions get serialized on exit.
- **New Kubernetes pod or different node:** local files may not exist or be shared.
- **Multiple Tomcat instances:** local `StandardManager` does not let B read A's sessions.

~~~xml
<!-- Context fragment: example disabling StandardManager's simple persistence
     when intentionally opting out of local session recovery. -->
<Manager pathname="" />
~~~

Use the snippet above only after understanding your session policy and testing—not as a blanket rule. **Never assume sessions across restarts are always lost or always preserved**; behavior depends on the Manager, persistence config, lifecycle, and actual filesystem.

### 8.1. Why Local `SESSIONS.ser` Is Not an HA Strategy

File persistence serves planned stop/start windows, not immediate failover of requests landing on another node. If HA across node crashes is required, add replication or a shared store and test real failures. Local session files can still contain sensitive attributes, so restrict permissions and keep them out of public/web roots.

## 9. Tomcat Cluster: When `HttpSession` Replication Is Needed

Tomcat includes a clustering module based on Apache Tribes and `SimpleTcpCluster`. A minimal setup from Tomcat docs can enable session replication:

~~~xml
<!-- Fragment placed inside existing Engine or Host, LAB ONLY -->
<Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster" />
~~~

**Never copy this single line into production.** Default clustering makes assumptions about network membership/ports, multicast, replication, security, and topology. Production requires configured discovery/static membership, protected cluster TCP traffic, trust filtering, bandwidth sizing, and timeouts; Tomcat clusters are **not** designed to run directly over untrusted networks.

### 9.1. Basic Prerequisites for Replication

- The WAR must declare itself distributable, usually via `<distributable/>` in `WEB-INF/web.xml`.
- Session attributes **must implement `java.io.Serializable`** with compatible classes across nodes.
- Participating Tomcats must run compatible WARs/APIs/configs/`serialVersionUID`.
- `ReplicationValve` must be present when defining custom cluster valves; it triggers replication at request end per cluster design.
- Each node must have non-conflicting cluster receiver addresses/ports.
- Node clocks must be synchronized; session expiry/timestamps/log correlation depend on time.
- The load balancer should provide sticky routing to reduce network/replication traffic.
- Cluster membership/replication logs, network ACLs, and session metrics must be monitored.

In the WAR's `web.xml`:

~~~xml
<!-- Fragment inside a valid <web-app>, matching the Servlet schema -->
<distributable />
~~~

Do not just drop `<distributable/>` into a WAR and assume all state is safe: audit **every** attribute, listener, serialization path, and any thread/connection/file handle attached to sessions.

## 10. `DeltaManager` and `BackupManager`: Two Replication Mechanisms

Per Tomcat 11 ClusterManager documentation:

| Attribute | `DeltaManager` | `BackupManager` |
|---|---|---|
| Model | Replicates session deltas to **every cluster member** | Replicates to **one selected backup node** |
| Topology | Suits small groups of homogeneous nodes | Better supports larger groups / heterogeneous app deployments |
| Memory/network | Scales with node count and replicated sessions | Fewer copies; adds backup placement/failover overhead |
| When a node dies | Surviving members likely hold copies | One backup owns the recovery copy |
| Risk | Slow/network- and heap-heavy in large clusters | Requires understanding backup placement, membership, and state sync |

Tomcat documentation notes `DeltaManager` works well in small clusters and discourages all-to-all replication for large clusters (e.g., more than roughly four nodes). It can also replicate sessions to nodes **that do not deploy the same application** if the cluster is broadly scoped; `BackupManager` addresses some of those limits.

**Never infer that `BackupManager` guarantees zero loss of the final session update.** If replication fails to finish, a network partition occurs, the process dies before sending, or session versions are incompatible, state can still be lost. Understand `channelSendOptions` semantics, replication timing, and test thoroughly.

### 10.1. Qualitative Selection Example

~~~text
Two nodes, identical WAR versions, modest session state:
    DeltaManager may be simple enough if network/heap and failover are tested.

Twelve nodes, heterogeneous WAR deployments:
    Avoid default all-to-all DeltaManager; evaluate BackupManager
    or an external session store based on HA needs and cost.
~~~

These numbers illustrate the decision framework, not rigid rules for every service. Measure session counts, attribute sizes, write rates, bandwidth, node churn, and session-loss tolerance.

## 11. Session Replication: Sync Timing and Consistency

Session replication typically occurs **after request processing finishes** via `ReplicationValve`, transmitting changes identified by the `Manager`. This introduces a window between calling `setAttribute` in code and the standby node receiving the state. Never treat Tomcat clustering as a transactional database or distributed consensus system.

### 11.1. Async vs. Sync Replication

| Mode | Characteristics | Trade-Offs |
|---|---|---|
| **Asynchronous** | Request can return before replication completes | Lower latency, but the most recent update risks missing the backup on sudden node death |
| **Synchronous / acknowledged** | Waits for acknowledgment per cluster transport semantics before finishing request | Higher latency / potential stalls if the network or a member slows down |

`SimpleTcpCluster` uses `channelSendOptions` to control sending behavior; Tomcat 11 documentation describes asynchronous mode as the default for `SimpleTcpCluster`/`DeltaManager`. These settings are not **distributed transaction guarantees**: even with acknowledgments, failover and application data consistency must be tested.

### 11.2. Do Not Mutate Session Objects In-Place Without Considering Replication

Error-prone example:

~~~java
// Illustrates an anti-pattern only; avoid for unverified replication.
@SuppressWarnings("unchecked")
java.util.List<String> cart = (java.util.List<String>)
        session.getAttribute("cart");
cart.add("product-42"); // Only mutates the held object internally.
~~~

The container cannot automatically track every internal mutation of arbitrary mutable objects. A clearer approach uses replaceable serializable DTOs/values updated via `setAttribute` and tested with your `Manager`:

~~~java
@SuppressWarnings("unchecked")
java.util.List<String> previous = (java.util.List<String>)
        session.getAttribute("cart");

java.util.List<String> next = previous == null
        ? new java.util.ArrayList<>()
        : new java.util.ArrayList<>(previous);
next.add("product-42");
session.setAttribute("cart", (java.io.Serializable) next);
~~~

This is still **not an atomic update across two JVMs**. If two concurrent requests read the old cart from two replicas and write different results, one can overwrite the other. For shopping carts or critical transactions, store state in a DB using optimistic locking/transactions rather than relying on replication order.

### 11.3. Conditions That Break Expected Replication

- A session attribute or nested object is not serializable.
- WARs have incompatible class versions or `serialVersionUID` across nodes.
- Cluster membership or receiver TCP ports lack bidirectional connectivity.
- Replicas have not caught up when the primary node dies.
- A network partition leaves both sides processing updates.
- Code mutates objects without triggering delta tracking expected by the `Manager`.
- Requests abort abnormally (timeouts/cancellations) so state-saving logic never runs.
- A listener/constructor triggers side effects or references resources valid only on the old node.

Monitor `org.apache.catalina.ha`/`org.apache.catalina.tribes` logs, but avoid leaving `DEBUG` enabled cluster-wide in production long term if it generates excessive overhead or sensitive output.

## 12. `Serializable` Does Not Mean "Cluster-Safe"

For session replication, attributes generally must implement `java.io.Serializable`, yet you must still scrutinize object contents and lifecycles.

**Better approach:**

~~~java
package com.example.catalog.session;

import java.io.Serial;
import java.io.Serializable;

public final class CartSummary implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    private final String cartId;
    private final int itemCount;

    public CartSummary(String cartId, int itemCount) {
        this.cartId = cartId;
        this.itemCount = itemCount;
    }

    public String cartId() { return cartId; }
    public int itemCount() { return itemCount; }
}
~~~

If cart data already lives in the database, the session may only need `cartId` or minimal user identity; avoid serializing huge entity/ORM lists. `CartSummary` is an example small DTO, **not** a substitute for DB transactions.

**Never store in sessions:** `java.sql.Connection`, Hibernate `Session`/`EntityManager`, input streams, threads, sockets, Executors, Servlet requests/responses, non-serializable classloader-bound objects, or unnecessary passwords/secrets.

### 12.1. When Classes Change Between WAR Versions

One WAR version has `CartSummary` v1 while another node has an incompatible v2 class. Deserializing a session can fail with `InvalidClassException`, `ClassNotFoundException`, or cast/business logic bugs.

Mitigations:

1. Define a small, stable session schema and version it when needed.
2. Do not change `serialVersionUID` arbitrarily, and do not expect keeping the same UID to magically handle structural/semantic changes.
3. Test serialization/deserialization across **the two versions that will run concurrently**, not just isolated unit tests per version.
4. Use backward-compatible database schemas/DTO migrations or shrink session state.
5. For breaking rollouts, plan explicitly to **drain/expire old sessions** or prompt users to re-login with clear messaging.

### 12.2. Concurrent `HttpSession` Access

Two requests from the same browser can run concurrently, even with sticky sessions. Tomcat may synchronize its internal attribute map, yet **application objects placed in the session do not automatically become thread-safe**. With replication or external stores, in-JVM synchronization is even less sufficient. Design immutable session data, use external store transactions/compare-and-set if atomicity is required, and never task `HttpSession` with enforcing business consistency.

## 13. External Session Stores Outside the JVM: When They Fit

Another strategy moves session data to a service readable by multiple Tomcats rather than keeping it in each node's heap:

~~~text
                    +---------+
Browser -> LB ------| Tomcat A |----+
               \    +---------+    |
                \                  v
                 +--+---------+  Shared session store
                    | Tomcat B |--> Redis/DB/other service
                    +---------+
~~~

**Tomcat does not include a built-in Redis Session Manager simply because Redis exists.** Using Redis or a specific store requires integrating a library/framework (such as a framework's session management solution or a vetted third-party Manager) matching your version, while evaluating security, serialization, expiration, and concurrency.

Tomcat includes `PersistentManager` with Store implementations such as `FileStore`/`JDBCStore` in its docs, yet that does not equate to "an always-on distributed transactional session store for every request" or automatic HA. Read the exact load/swap/persistence mechanics, multi-node concurrency behavior, and consistency guarantees of your chosen implementation.

### 13.1. Benefits and Costs

| Benefit | Cost / Items to Address |
|---|---|
| Sessions can be looked up from a new node if the store retains data | Every request/session access adds latency, serialization, and network I/O |
| No need to hold full copies in every Tomcat's heap | Store requires high availability, capacity, backups, and eviction policies |
| Easier rolling deployments if session schemas stay compatible | Migrating session data versions and handling concurrent updates remain hard |
| More flexible autoscaling without relying on node-local RAM | TTL, expiry, session locking/optimistic concurrency must be defined |
| Decouples part of state from JVM lifecycle | Requires proper credentials, network encryption/ACLs; avoid exposing store publicly |

Choosing an external store does not make the overall system "completely stateless": **state has simply moved** from Tomcat to another component. It can scale well, but introduces a new dependency to operate.

### 13.2. Redis/Session Stores Do Not Replace the Business Database

Data requiring strict correctness—balances, orders, inventory reservations—must be managed with proper business transactions/schemas. A session store holds **ephemeral user state**, not the sole record of financial transactions. Define TTLs, reconnection handling, and invalidation on logout or account lock.

## 14. Stateless Authentication Has Its Own Trade-Offs

An API using client-sent access tokens per request can avoid Tomcat `HttpSession`:

~~~http
GET /catalog/me HTTP/1.1
Host: api.example.test
Authorization: Bearer eyJ...redacted...
~~~

Each node validates the token for **issuer, audience, signature, algorithm allowlist, expiration, clock skew, and authorization policy** before handling the request. Tomcat itself does not become a JWT resource server merely by receiving an `Authorization` header; properly configured libraries/frameworks, key rotation, and testing are required.

**Stateless auth does not mean easier security or instant logout:**

- Stolen access tokens can be replayed until they expire.
- Self-contained tokens are hard to revoke immediately without a denylist, introspection, or server-side session/identity state.
- Refresh token rotation typically requires a database or session store at the identity provider.
- Permission claims can grow stale when user roles change.
- JWT signing keys and clocks must stay synchronized across all nodes.
- Cookie-based auth, even with client-side tokens, remains subject to CSRF/SameSite rules.

A web app using tokens while holding a `static Map` of per-user state inside each Tomcat **is not a reliable stateless design**.

## 15. Cookie and Session Security on Tomcat

Applications using `HttpSession` must protect the **session ID**, because anyone holding a valid ID can impersonate the session unless other protections block them.

### 15.1. Key Cookie Attributes

| Attribute | Meaning | Notes |
|---|---|---|
| `Secure` | Browser sends cookie only over HTTPS | Requires verified public TLS path/forwarded scheme |
| `HttpOnly` | Regular JavaScript cannot read cookie via `document.cookie` | Does not prevent all XSS/CSRF classes |
| `SameSite=Lax/Strict/None` | Restricts cookie on cross-site requests per policy | Cross-site login/SSO needs evaluation; `None` requires `Secure` in modern browsers |
| `Path` | Browser sends cookie for matching paths | Not an absolute application isolation boundary |
| `Domain` | Hostname scope | Avoid widening unless strictly needed |
| `Max-Age`/session cookie | Browser storage lifetime | Distinct from server-side session timeout/invalidation |

In `WEB-INF/web.xml` (fragment inside a valid `<web-app>`):

~~~xml
<session-config>
    <!-- web.xml timeout is in MINUTES, not seconds. -->
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
    <tracking-mode>COOKIE</tracking-mode>
</session-config>
~~~

In the Context descriptor, `SameSite` for cookies can be configured via `CookieProcessor` depending on version, e.g., Tomcat 10.1/11:

~~~xml
<!-- Fragment inside the application's Context; do not duplicate Context. -->
<CookieProcessor className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
                 sameSiteCookies="lax" />
~~~

Choose `lax`, `strict`, or `none` based on **actual authentication flows and cross-site needs**, rather than forcing one setting everywhere. With HTTPS termination at a proxy, verify Tomcat emits `Secure` cookies and browsers send them on the public hostname/path.

### 15.2. Session Fixation and Logout

After a user authenticates or elevates privileges, rotate the session ID appropriately, e.g., via `request.changeSessionId()` in the proper lifecycle. On logout, typically call `session.invalidate()`, clear associated cookies matching path/domain, and revoke tokens/credentials at the identity system if needed.

With replication/shared stores, **logout/invalidation must propagate across nodes** per semantics; test cases where a node is disconnected during logout. If a session is invalidated on A yet B's replica remains valid due to replication lag, that is a security issue, not merely a UX glitch.

### 15.3. CSRF and XSS

Browsers attach session cookies automatically according to cookie rules. When using cookie auth alongside side-effecting POST/PUT/DELETE endpoints, implement proper **CSRF protection**, alongside SameSite/Origin/Referer checks where applicable. `HttpOnly` blocks certain JS cookie reads but does not cure XSS: malicious script inside the origin can still perform actions using the user's session.

**Never log** raw `JSESSIONID`, `Cookie`, `Set-Cookie`, or bearer tokens in Tomcat access logs, reverse proxy logs, or support tickets. To debug sticky sessions, log only `nodeA/nodeB` route labels extracted from trusted metadata or under strict access control.

## 16. Session Memory and Network Footprint

Session replication itself can become the cluster's bottleneck. Illustrative example:

~~~text
Active sessions across the app:             50,000
Serialized data per session (estimated):    4 KiB
Raw data volume:                            ~195 MiB
DeltaManager all-to-all, 4 nodes:           each node may hold replicas,
                                            plus object/metadata/GC overhead
BackupManager:                              one primary + one backup per session
~~~

This is **not** an exact JVM heap calculation: serialized bytes, Java object graphs in heap, indexes/maps, replication buffers, and session manager overhead differ in size. If all 50,000 sessions mutate frequently, bandwidth and serialization CPU can be substantial; if most sit idle, replication churn is lower. Measure **session count, average/p99 attribute size, mutations/sec, and heap after GC**.

### 16.1. What Should Not Go into `HttpSession`?

- Lists of thousands of Hibernate entities or deep nested object graphs.
- Uploaded file bytes, images, ZIPs, full reports/result sets.
- Config containing passwords, private keys, or API credentials.
- A JDBC Connection, Thread, or service reference holding native resources.
- Application-wide shared cached datasets: those belong in a cache layer, not per-user sessions.

Keep sessions lean, reference large data via DB IDs, set appropriate timeouts, and watch for burst session creation if bots or health checkers trigger `getSession()`.

## 17. Rolling Deployment of a Stateless Application

If the application is stateless:

1. Build an immutable artifact and keep DB schemas backward-compatible.
2. Enable health/readiness on the new node; withhold traffic until the Context is truly ready.
3. Remove one node from the LB pool (drain), waiting for in-flight requests to finish per policy.
4. Deploy the WAR or restart the instance and run smoke tests.
5. Reintroduce the node to the pool via canary/weighted routing.
6. Proceed node by node while monitoring p95/p99, 5xx, and downstream health.

The simplification of statelessness is that **new requests need no `HttpSession` recovery from old nodes**. Long jobs, WebSockets, SSE, file uploads, uncommitted transactions, or local caches can still be impacted during draining/restarts. Stateless does not mean cutting sockets loses no work.

### 17.1. Database Migrations Remain Sensitive

Old and new WARs may run side by side. If the new release applies an incompatible DB schema change and deploys to one node, older nodes can immediately fail. Use **expand–migrate–contract** migrations or an equivalent pattern allowing both versions to coexist. This is an HA requirement for **state external to Tomcat**, even when APIs use no sessions.

## 18. Rolling Deployment of a Session-Backed Application

With sticky + local sessions, draining must account for **users pinned to the node**:

- Once new sessions stop going to node A, existing sessions may still be routed to A by the proxy.
- Stopping A immediately kills those sessions; users get logged out or lose carts.
- Waiting for every session to expire can take too long or be unbounded if users stay active continuously.
- With replication/stores, requests can shift to B provided state compatibility and session ID routing are verified.

### 18.1. Parallel Deployment in Tomcat Does Not Replace Session Migration

Tomcat can deploy `catalog##v1.war` and `catalog##v2.war` at the same Context path. Requests **carrying an older version's session** generally continue hitting the old version per parallel deployment rules, while new sessions route to the newer version. This smooths rollouts in some setups, yet does not mean:

- All v1 sessions automatically migrate to v2.
- v1 and v2 session data can safely cross-deserialize.
- Old and new software automatically share compatible DB schemas/feature flags.
- Undeploying v1 preserves user sessions across all nodes.

Set bounded drain windows, monitor `activeSessions` per version, and protect user transitions. If breaking changes exist, plan ahead for re-login/form-closing notices or an explicit app-level state migration flow.

### 18.2. Cluster Rollout Strategy

When modifying replication Managers/networking, never restart the entire cluster at once. Remaining nodes must retain sufficient state/capacity; with `DeltaManager`, WAR/class versions must stay compatible. If one backup node holds a session's replica, restarting primary and backup simultaneously will lose that session, so plan backup redistribution/rebuilding.

## 19. Health Checks, Readiness, and Sessions on the Load Balancer

Liveness, readiness, and session continuity are **three distinct conditions**:

| Check | Answers | Does Not Prove |
|---|---|---|
| **Liveness** | Should the process still be considered alive? | App serves all dependencies properly |
| **Readiness** | Can the node accept new business requests? | Sessions from other nodes exist here |
| **Session continuity test** | Does the client retain state across node shifts? | DB/external services have long-term HA |

The readiness endpoint should **never create sessions**, save new sessions, or run heavy queries. With sticky sessions, define how the proxy behaves when a node enters drain: stop new sessions, handle existing sessions, and enforce a connection-close deadline. If the LB checks only an open TCP port, the Context may still be starting or the DB pool may not be ready.

### 19.1. New and Existing Sessions Must Be Routed Intentionally

An HA policy might route cookieless clients to `nodeB` while `nodeA` drains, letting `.nodeA` clients temporarily continue to `nodeA` during the drain window. If `nodeA` actually dies, requests must fail over to another healthy node per policy, backed by suitable session/replication/store support or a clean error experience. No proxy algorithm can preserve state that lived solely in A's RAM.

## 20. Observing and Measuring Failover Quality

A cluster can boast TCP uptime while **logging users out en masse** during node transitions. Monitoring must therefore track both infrastructure and user-session continuity.

| Group | Metrics / Events | Warning Signs |
|---|---|---|
| Proxy/LB | Backend health, chosen route, sticky route mismatches, failover attempts | Many `nodeA` requests landing on B |
| Tomcat Context | Active/created/expired/rejected sessions, session timeout | Unexplained session spikes or premature expirations |
| Cluster | Membership changes, replication queue/errors/latency, send retries | Lost copies or replication lag |
| JVM | Heap, old gen, GC pauses, serialization CPU | Session size/replication inflating GC |
| App UX | Re-login rate, cart resets, CSRF errors post-failover | Users losing state despite 200/green health |
| External store | Lookup latency, timeouts, evictions, failover, memory usage | Session store turning into single point of failure |
| Releases | WAR version, `serialVersionUID` changes, deploy timestamps | Failures occurring only while two versions coexist |
| Security | Unexpected session IDs, fixation patterns, logout invalidation | Sessions from failed nodes staying valid unexpectedly |

Tomcat `Manager.activeSessions` on a single node does not equal **unique cluster-wide users**; under all-to-all replication, nodes hold replicas of the same session. Never sum `activeSessions` across nodes and claim N times as many active users. User count and active sessions are also distinct concepts.

### 20.1. How Much Logging Is Enough?

Log UTC timestamps, non-secret request/correlation IDs, Context/WAR version, HTTP status, latency, backend route, and relevant replication/failover events. Never log full `JSESSIONID`, `Authorization` headers, or session attribute objects. When investigating suspected session loss, log safe **event IDs/routes** and correlate with restricted-access cluster logs.

## 21. Common Failures and Troubleshooting

| Symptom | Hypothesis | Check First |
|---|---|---|
| Users logged out on every request hitting a new backend | RAM `HttpSession` + no stickiness | `JSESSIONID` route, LB sticky policy |
| Users logged out only on node crash | Stickiness present without replication/store | Cluster Manager, backups, failover tests |
| `ClassNotFoundException` on failover | Inconsistent WAR classes | Artifact digest, `serialVersionUID`, classloader |
| `NotSerializableException` in cluster logs | Attribute holds non-serializable object | Session data audit, DTO design |
| Cart updated on A, B sees stale version | Replication lag or in-place mutation | `setAttribute` calls, async channel, app concurrency |
| Session count spikes during readiness probes | Filter/JSP/framework calling `getSession()` | Probe chain, `Set-Cookie`, Manager metrics |
| One node overloaded while other is idle | Sticky hotspots, heavy sessions, DB locks | Route distribution, CPU/DB/session footprint |
| One Context has session, another cannot read it | Sessions are Context-scoped | Cookie Path/Context, SSO/shared identity design |
| New version deploy logs everyone out | Serialization incompatibility, persistence failure | WAR versions, logs, migration plan |
| Cluster misses new node | Membership discovery/firewall/receiver port | Cluster logs, network ACLs, clock sync |
| Sessions fill heap across all nodes | `DeltaManager` all-to-all + oversized state | Session count/size/GC, `BackupManager`/store |
| External store outage times out all nodes | Shared store lacks HA | Store latency/failover, client timeouts/breakers |
| Cookie dropped after public host/path change | Wrong `Secure/Domain/Path/SameSite` or proxy rewrite | Browser DevTools and public URL |
| Logout on A still works on B | Invalidation delayed; cached/token still valid | Replication/store semantics, auth revocation |
| Sessions persist or vanish unexpectedly across restarts | `StandardManager` `pathname`/persistence differs | Manager config, filesystem, graceful vs. crash |

### 21.1. Evidence-Driven Investigation Flow

1. Record exact Host/Context, UTC timestamp, Tomcat/JDK version, and route/proxy.
2. Distinguish 401/403 authorization rejections from missing session attributes.
3. Verify the browser sends the right `JSESSIONID` cookie for the public path; never paste raw cookies into tickets.
4. Trace which node actually handled the request in route/proxy logs.
5. Identify whether the node uses `StandardManager`, `DeltaManager`, `BackupManager`, or an external session manager.
6. With replication, verify `<distributable/>`, serializable attrs, cluster members, receiver ACLs, and replication errors.
7. Compare WAR versions, serialization compatibility, and deploy/restart timelines.
8. Inspect session creation/expiry/failover counters, GC/heap, and store latency.
9. Reproduce in a lab using a cookie jar and controlled node shutdown.
10. Document the **proven root cause**, evidence limits, and rollback plan.

## 22. Securing Cluster Networks and Session Data

Tomcat Cluster operates on the assumption of a **trusted, protected cluster network**. Cluster messages can carry serialized session data and sensitive metadata; exposing a cluster endpoint to an untrusted network can be far worse than an ordinary HTTP error.

- Connect only authorized nodes; use private LANs, VPNs, or IPsec, plus firewall/network policies on membership and replication ports.
- Never expose multicast/receiver/Tribes ports or JMX/Manager to the Internet.
- Enforce proper node identity/membership so untrusted apps cannot join the clustering trust domain.
- Choose TLS and encryption/authentication mechanisms **actively supported on your actual Tomcat version**, rather than copying outdated guides. Tomcat 11 documentation marks `EncryptInterceptor` as deprecated; do not rely on it as the default solution for untrusted cluster networks.
- Avoid putting long-lived secrets/API tokens in session attributes unless necessary; encrypt at rest when needed.
- Restrict `Serializer`/custom session objects/factories from untrusted code; WAR and cluster config deployments are privileged actions.
- Protect backups/session stores, logs, and JFR/heap dumps; they can expose IDs, user data, and auth state.
- Synchronize clocks, keep Tomcat/JDK/cluster libraries patched, and monitor for anomalous traffic.

**Session replication does not replace authentication/authorization.** Session replicas simply carry state; if the app or Realm has a privilege bug, every node will uphold that same bug.

## 23. Lab A — Application Without `HttpSession`

**Setup:** two independent lab Tomcats running the same stateless `catalog.war`, an internal load-balancing reverse proxy, and the `/catalog/health/ready` endpoint from Section 2. Use synthetic data and never load-test production.

1. Configure Tomcat A/B on private IPs with identical artifacts and test database configs.
2. Have the LB distribute requests via round-robin/weighted routing **without cookie stickiness**.
3. Send multiple GETs and inspect backend node IDs via a non-sensitive **lab response header**.
4. Verify no `Set-Cookie: JSESSIONID` is inadvertently generated by the app/framework.
5. Send two consecutive requests hitting different nodes; business results must be consistent.
6. Stop one node **in the lab**, observe the LB drop it and shift new requests to the survivor.
7. Test a POST carrying an idempotency key against the test DB; controlled retries must not duplicate data.
8. Restart the node and verify readiness/canary behavior, not just an open TCP port.
9. Record RPS, latency, errors, and recovery time, noting remaining failure points (DB, proxy).

### 23.1. Stateless Test Commands

~~~bash
# Use only against valid lab hostnames/certificates.
curl -i https://app.example.test/catalog/health/ready

# Send multiple requests to observe proxy routing; no session Cookie.
for n in 1 2 3 4 5; do
  curl --silent --show-error --include \
    https://app.example.test/catalog/health/ready
done
~~~

When testing via the LB, preserve the public `Host` and scheme to match browser conditions. If using a lab header to identify nodes, strip internal headers before exposing public production endpoints.

## 24. Lab B — Sticky Sessions and Failover

**Setup:** two lab Tomcats running the `cartCount` Servlet, an LB with `nodeA`/`nodeB` routes, a test cookie jar, and authorized lab accounts.

### Phase 1 — Sticky Only, No Replication

1. Set `jvmRoute=nodeA` and `jvmRoute=nodeB` on each respective Engine.
2. Configure LB stickiness on `JSESSIONID` and verify proxy routing.
3. Create a session via POST and store the cookie in a protected local file.
4. Send follow-up GETs and confirm the counter does not reset through the LB.
5. Stop the session-owning node **in the lab** and verify the LB fails over to the other node.
6. Record whether `cartCount` is lost; with local RAM only, loss is the expected outcome.

~~~bash
# -c saves cookies, -b sends cookies on later requests.
# Use LAB HTTPS host; example CartCountServlet endpoint from this lesson.
curl --cookie-jar ./lab-cookies.txt \
  --request POST \
  https://app.example.test/catalog/cart/count

curl --cookie ./lab-cookies.txt \
  https://app.example.test/catalog/cart/count
~~~

The cookie jar holds a session ID; keep it only in the lab with proper file permissions, never commit it, and delete it after the experiment.

### Phase 2 — Controlled Replication Enabled

1. Configure a lab Cluster **on a trusted network**, with `<distributable/>` and serializable session attributes.
2. Verify both nodes join the cluster and WARs share identical session classes/schemas.
3. Create a new session, add several items, and wait per replication test semantics.
4. Ungracefully stop the primary node to simulate a crash **only in a lab with a backup**.
5. Verify the surviving node reads the right `cartCount` and updates the session ID route if using `JvmRouteBinderValve`.
6. Send two concurrent POSTs for the same session and observe lost updates if logic relies solely on a single-JVM lock.
7. Deploy an incompatible-session WAR **in the lab**, inspect error logs, then roll back.
8. Measure replication latency/bandwidth/GC and compare against sticky-only operation.

### Phase 3 — Externalizing State

Where available, integrate an external session store **supported by your chosen framework/Manager**, configuring TTL and concurrency. Repeat failover tests with a new node, and also stop the store in the lab to observe how dependency shifts from Tomcat to the store. Document how a store outage affects login/cart flows and how the app fails fast or recovers.

## 25. Choosing a Strategy by Application Type

| Application Type | Initial Direction | What to Verify |
|---|---|---|
| Health/metrics endpoints | **Do not create `HttpSession`** | Frameworks/Filters do not silently emit cookies |
| Public read-only API | Stateless, external cache/DB | Cache coherence, rate limits, failover |
| JWT-protected REST API | No Tomcat `HttpSession` needed if auth middleware is truly stateless | Signing keys, revocation, idempotency |
| Traditional web login | Session-backed can fit | Cookies/CSRF, stickiness, logout, session recovery |
| Shopping cart | DB-backed cart if durability needed; session holds minimal ID | Concurrent updates and zero-loss failover |
| Multi-step form wizard | Session can be simple; external draft if long-lived | TTL, loss tolerance, serialization |
| Payment/order workflow | Durable state in DB/event store | Exactly-once business effects via idempotency/transaction design |
| Hard-to-modify legacy WAR | Sticky + replication as a transition step | Serializable, class versions, network/heap cost |
| Autoscaling multiple Tomcats | Stateless API or external session store when needed | Store HA, capacity, config consistency |

### 25.1. Decision-Making Questions

1. If a node dies for one second, is it acceptable to ask users to log in again or lose their cart?
2. Which state **truly must be durable**, and who owns its transactions?
3. What are the session count, attribute sizes, and update frequencies?
4. How many nodes, WAR versions, and network zones will participate?
5. Can backward-compatible session schemas be maintained across rolling deployments?
6. Do operators have tooling/skills to run an HA Redis/DB/session store well?
7. How quickly must logout/revocation take effect?
8. Is the primary goal HTTP endpoint availability or user session continuity?

The simplest design that satisfies **measured, tested requirements** usually beats a complex replication cluster built merely for the sake of "having HA."

## 26. Production Checklist

- [ ] Clearly separated request-local state, `HttpSession`, local caches, durable business state, and client tokens.
- [ ] Stateless endpoints neither explicitly nor accidentally call `getSession(true)`.
- [ ] All Tomcat nodes run compatible WARs/configs/secrets/APIs with per-node health/readiness checks.
- [ ] If per-user RAM state exists, explicitly chose sticky-only, replication, or a shared store.
- [ ] Engine `jvmRoute` matches proxy routes; session cookie path/domain/scheme and routing tested end-to-end.
- [ ] Sticky sessions not treated as a guarantee of surviving JVM crashes.
- [ ] If using Tomcat clustering, `<distributable/>` is set and all session attributes are tested serializable.
- [ ] Compared `DeltaManager` all-to-all vs. `BackupManager` against size/topology/network.
- [ ] Replication network and session store protected with appropriate ACLs/firewalls/encryption/trust.
- [ ] Async replication not treated as zero-loss; crash tests run right after session updates.
- [ ] No large mutable objects, JDBC Connections, or long-lived secrets stored in `HttpSession`.
- [ ] Concurrent requests, session invalidation/logout, and CSRF/security tested across failover.
- [ ] Session ID rotation, `Secure`/`HttpOnly`/`SameSite`, timeouts, and cookie path verified from public hostnames.
- [ ] Session metrics do not double-count replicas as unique active users.
- [ ] Heap/GC/bandwidth budgeted for session copies, or latency/HA budgeted for external stores.
- [ ] Rolling deployments include draining and session schema compatibility; old/new WARs tested together.
- [ ] Critical business state resides outside sessions with proper transactions/idempotency.
- [ ] Organization has tested single-node loss, backup loss, and session-store loss in lab/staging.
- [ ] Manager/JMX/cluster ports not exposed and session IDs never logged publicly.
- [ ] Runbooks ready for session loss, cluster disconnect, or serializer errors after release.

## 27. Key Takeaways

- **Stateless applications** can serve new requests on any healthy Tomcat, yet still depend on DBs/caches/tokens and do not prevent in-flight request failures.
- **Session-backed applications** use a Context's `HttpSession`; the `JSESSIONID` cookie identifies the session rather than carrying full server-side state.
- `Engine.jvmRoute` and sticky routing steer requests back to the same node; they **do not replicate sessions**.
- `StandardManager` can persist across normal shutdowns/reloads, but does not replace cross-JVM failover.
- `DeltaManager` replicates to all members and `BackupManager` to one backup node; weigh node count, bandwidth, heap, and consistency.
- Session replication needs `<distributable/>`, `Serializable`, compatible WARs/schemas, and a trusted cluster network; replication lag risk remains.
- Shared session stores move the dependency outside Tomcat; they help only when the store itself, TTLs, concurrency, and security are well operated.
- Stateless auth can use tokens, yet token revocation, keys, replay, and authorization still require dedicated design.
- Rolling deployments, logout, CSRF, and business data must be tested **when a node actually dies**, not just when everything is healthy.
- Choose a strategy based on **required session continuity and failure budget**, not merely Tomcat node count.

## References

- [Apache Tomcat 11 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — ClusterManager: DeltaManager and BackupManager](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster-manager.html)
- [Apache Tomcat 11 — The Cluster object](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster.html)
- [Apache Tomcat 11 — The Engine Container: jvmRoute](https://tomcat.apache.org/tomcat-11.0-doc/config/engine.html)
- [Apache Tomcat 11 — Manager Component: StandardManager, PersistentManager](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html)
- [Apache Tomcat 11 — The Cookie Processor Component](https://tomcat.apache.org/tomcat-11.0-doc/config/cookie-processor.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — Deployer How-To: Parallel Deployment](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html)
- [Apache HTTP Server 2.4 — mod_proxy_balancer](https://httpd.apache.org/docs/2.4/mod/mod_proxy_balancer.html)
- [Jakarta Servlet 6.1 — HttpSession API](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/httpsession)

Designing a highly available Tomcat cluster does not stop at adding nodes or enabling `<Cluster>`. You must identify **which state must survive a JVM failure**, place it in the right tier, protect channels and credentials, test concurrent updates, and measure user session continuity. Once the differences between **stateless**, **sticky**, and **session replication/stores** are clearly understood, systems can recover cleanly instead of merely "switching nodes while dropping state."
