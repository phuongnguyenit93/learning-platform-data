# Session Loss After Load Balancing or Redeployment

When a user logs in successfully yet gets logged out as soon as a request hits another node, or when sessions vanish after a Tomcat redeploy or restart, the cause typically involves **where session state is stored, how the load balancer selects nodes, replication or persistence configuration, and application deployment lifecycles**. The `JSESSIONID` cookie usually carries only a session identifier; actual session data may live strictly inside the heap of one Tomcat JVM. Therefore, seeing the browser retain the cookie does not prove the session still exists.

This lesson guides you through troubleshooting two common incident families: **session loss during load balancing or failover** and **session loss during Tomcat deploy, redeploy, or restart**. Topics include session affinity, `jvmRoute`, Tomcat Clustering with `DeltaManager`/`BackupManager`, external session stores, serialization compatibility, cookie scope, rolling deployments, logging/metrics, and staging reproduction drills.

The objective is to pinpoint exactly where the session is lost—whether via routing, expiration, invalidation, serialization, or lifecycle—and select a session strategy matching your system's availability targets. No single configuration guarantees every session survives every failure; requirements must be defined against **RTO, re-authentication tolerance, acceptable session data loss, and deployment topology**.

## 1. Symptoms and Incident Scope

Outwardly similar symptoms can stem from different root causes:

- Login succeeds on node A, then the next request to node B redirects back to the login page.
- Sessions vanish immediately when the load balancer shifts backends after a health check failure.
- Some users lose sessions sporadically while others remain logged in.
- Sessions disappear during replica scaling, rolling updates, or Pod replacements.
- Sessions persist on a single Tomcat instance yet break when running two Tomcat instances.
- After redeploying a WAR, the cookie remains present, yet the server reports no matching session.
- Sessions remain intact, yet specific attributes inside the session disappear.
- Users get logged out after changing hostname, enabling HTTPS, altering Context path, or changing cookie policies.
- Sessions lose updates only when concurrent requests arrive from multiple browser tabs.
- One node reports high active session counts while new nodes receive none of that state.

**First establish whether the failure is losing the entire session, losing specific attributes, or the browser not sending the cookie.** Each points to a different layer.

## 2. Where Does a Session Live?

In the Servlet API, `HttpSession` is the interface applications use to retain state across HTTP requests. In typical Tomcat setups, sessions are managed by a `Manager` scoped to each web application Context.

~~~text
Browser
  |
  | Cookie: JSESSIONID=abc...
  v
Load balancer
  |
  v
Tomcat node A
  |
  +-- Context /shop
        |
        +-- Manager
              |
              +-- Session ID: abc...
                    +-- userId
                    +-- cartId
                    +-- security context
                    +-- temporary workflow state
~~~

When the Manager stores sessions in memory, that state belongs to node A's process. A request routed to node B carries only the ID `abc...`, yet node B holds no corresponding state; the application usually creates a blank session or treats the request as unauthenticated.

Sessions can be stored via:

- **Local in-memory Manager:** simple and fast, though state is bound to one JVM.
- **Tomcat Cluster replication:** copies session deltas or backups between Tomcat nodes per cluster configuration.
- **Persistent Manager/store:** writes or swaps sessions to storage per config; distinguish local node persistence from cross-node sharing.
- **External session store:** e.g. Redis or a database via integrations like Spring Session or equivalent.
- **Stateless tokens:** the application avoids server-side `HttpSession` per request; tokens still carry expiration, revocation, and rotation concerns.

Never assume where sessions reside just by observing a `JSESSIONID` cookie.

## 3. The `JSESSIONID` Cookie Does Not Contain Session Data

Example response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=9A12BC34DEF567; Path=/shop; HttpOnly; Secure; SameSite=Lax
~~~

The browser stores the cookie and sends it back on matching requests:

~~~http
GET /shop/account HTTP/1.1
Host: shop.example.test
Cookie: JSESSIONID=9A12BC34DEF567
~~~

The cookie value is normally just a **session identifier**, not the serialized `HttpSession` object. The server uses that identifier to look up state in its Manager or session store.

This creates three superficially similar failures:

1. The browser withholds the cookie due to Domain, Path, `Secure`, `SameSite`, or expiry rules.
2. The browser sends the right cookie, yet the receiving node lacks that session state.
3. The node finds the session, yet the application cannot read an attribute or the session was invalidated/expired.

When debugging, collect redacted request and response headers; never put real session IDs into tickets, chat, screenshots, or public logs. A session ID acts like a bearer credential and must be protected.

## 4. Distinguishing Cookie Loss from Server-Side Session Loss

| Observation | Likely cause | Layer to investigate |
|---|---|---|
| Request lacks `Cookie: JSESSIONID` | Browser did not store or send cookie | Domain, Path, `Secure`, `SameSite`, expiry, proxy |
| Cookie changes on every response | App keeps creating new sessions or rotating IDs | Servlet/session lifecycle, cookie path, invalidation |
| Cookie stays identical; node A sees session, node B does not | Local session not shared | LB affinity, replication, external store |
| Cookie stays identical; neither A nor B sees session | Expired, invalidated, redeployed, or ID changed | Manager, timeout, app code, lifecycle |
| Session exists, one attribute disappears | Serialization/replication or app logic | Attribute type, mutation, class versions |
| ID changes right after login | Likely normal session fixation protection | Security flow, old vs. new session ID |
| Lost only across HTTP vs. HTTPS | `Secure` cookie or proxy scheme | TLS termination, forwarded headers |
| Lost only on one Context path | Cookie Path / context mismatch | Context deployment and `Set-Cookie` |

Never disable `HttpOnly`, `Secure`, or session fixation protection before knowing the root cause. Security attributes are rarely the underlying defect without an accompanying scheme or path mismatch.

## 5. Quick Diagnostic Decision Tree

~~~mermaid
flowchart TD
    A[User reports session lost] --> B{Request has JSESSIONID?}
    B -->|No| C[Check Set-Cookie, Domain, Path, Secure, SameSite]
    B -->|Yes| D{Which node handled the request?}
    D --> E{Does that node have session state?}
    E -->|Yes| F[Check app invalidation, timeout, attributes]
    E -->|No| G{Does LB use sticky affinity?}
    G -->|Yes| H[Check route cookie/jvmRoute, node health, failover]
    G -->|No| I[Check replication or external session store]
    H --> J[Check deploy/restart and replication]
    I --> J
    F --> K[Collect logs, metrics, lifecycle events]
    J --> K
~~~

This order prevents editing cluster settings before confirming whether cookies even reach the server. Verify every branch with real requests, node identifiers, session lifecycle logs, and metrics.

## 6. Pinpointing Exactly When the Session Disappears

Build a timeline for a test session:

1. Browser sends initial request.
2. Which response first sets `JSESSIONID`?
3. Which cookie does the login request send?
4. Does the login response rotate the session ID?
5. Which node receives the first post-login request?
6. When does the first request lose the session?
7. Did a deployment, restart, scaling event, or health-check failure occur around that time?
8. Do nodes A and B show session create/destroy/expire/replication logs?
9. Did the browser receive a newer cookie with a different Domain or Path?
10. Did application code trigger a timeout or invalidation event?

Without a timeline, “user logged out at 10:00” cannot prove session replication failed.

Use test accounts and synthetic session data in staging. Never use production session IDs or cookies to reproduce issues.

## 7. Load Balancers Do Not Share `HttpSession` Automatically

A load balancer picks a backend per request. Without affinity:

~~~text
Request 1: Browser -- LB --> Tomcat A (session created)
Request 2: Browser -- LB --> Tomcat B (session not found)
Request 3: Browser -- LB --> Tomcat A (session found)
~~~

Users may appear logged in on one click and logged out on the next depending on which node receives each request.

**Load balancing and session sharing are separate mechanisms.** The LB routes traffic and can maintain affinity; it never copies Java objects between Tomcat instances.

Three common strategies exist:

- Sticky/session affinity to keep a client's requests hitting the node that created the session.
- Session replication so peer nodes can restore session state.
- A shared external session store read and written by all nodes.

Choose based on failover requirements, latency, consistency, replica count, and tolerance for losing sessions when a node fails.

## 8. Sticky Sessions: Simple Solution with Clear Limits

With sticky sessions, the LB pins a client to one backend while affinity remains valid:

~~~text
Browser A --> Load balancer --> Tomcat A
                 |
                 +-- affinity: client A -> node A

Browser B --> Load balancer --> Tomcat B
                 |
                 +-- affinity: client B -> node B
~~~

Benefits:

- Avoids replicating state on ordinary requests.
- Avoids external store lookups per request.
- Reduces network chatter and serialization overhead.
- Easy to adopt for legacy apps relying on local heap state.

Limitations:

- If node A dies, local sessions in A's heap are lost.
- During scale-down or redeploys, affinity may point to a vanished node.
- An overloaded node can retain disproportionate user sessions compared to peers.
- Sessions do not migrate automatically just because the LB retries a request elsewhere.
- Affinity cookies/routes must align with proxies, domains, and paths.

**Sticky sessions are not high availability for sessions.** They simply minimize accidental node switching under normal operation.

## 9. Cookie-Based vs. Source-IP Session Affinity

Load balancers can enforce affinity using:

- A dedicated LB-issued affinity cookie.
- The `JSESSIONID` cookie or its route suffix.
- Client source IP affinity.
- Consistent hashing on a header or cookie.

Cookie affinity generally works better than source IP when users sit behind shared NATs or corporate proxies, where thousands of users share one public IP. However, affinity cookies require proper domain, path, and expiration management, and browsers must send them back.

Source IP affinity skews load behind office/mobile NATs and breaks when a user's IP changes mid-session. Never rely on source IP as user identity or a security boundary.

Consult your LB documentation for affinity timeouts, failover behavior, cookie rewriting, draining, and unhealthy-backend behavior. Do not assume every LB preserves affinity once a backend fails health checks.

## 10. Tomcat `jvmRoute` and Route Suffixes

Tomcat supports `jvmRoute` to append a node route identifier to session IDs so load balancers can pin traffic to the owning node. Example `Engine` config:

~~~xml
<Engine name="Catalina" defaultHost="localhost" jvmRoute="shop-a">
    ...
</Engine>
~~~

In a clustered setup:

~~~text
JSESSIONID=ABC123.shop-a
JSESSIONID=XYZ789.shop-b
~~~

This illustrates route suffixes; exact formatting and LB parsing depend on Tomcat and LB settings.

- Every node must use a **unique** route identifier.
- The LB must be configured to parse the route suffix and map it to the matching backend.
- Restarting a node with a changed route can cause existing cookies to route to the wrong node.
- Route suffixes carry no session payload and do not enable replication.
- If the LB issues its own affinity cookie, verify precedence against `JSESSIONID` routing.

If two nodes share `jvmRoute=shop-a`, the LB cannot tell them apart. If Tomcat's `jvmRoute` diverges from LB backend names, sticky routing becomes unreliable.

## 11. Cookie Path and Context Path Across Deploy/Redeploy

Cookies can be scoped by Path. For example:

~~~http
Set-Cookie: JSESSIONID=abc; Path=/shop; HttpOnly
~~~

If the app changes its Context path from `/shop` to `/store`, browsers withhold the old cookie on requests to the new URL. The application creates a fresh session, making users think deployments wiped their sessions.

Items to verify:

- Changes to WAR filename or Context path.
- `sessionCookiePath` or Context cookie configuration.
- Reverse proxy path rewriting.
- Mismatches between public URLs and backend Context paths.
- Manually overridden cookie Paths that no longer match.
- Multiple apps on the same host sharing the `JSESSIONID` cookie name with overlapping paths/domains.

Do not set `Path=/` solely so multiple Contexts share one cookie; doing so lets apps overwrite each other's cookies and broadens session ID exposure. Share cookies across apps only under a reviewed authentication/session architecture.

## 12. Domain, `Secure`, `SameSite`, and TLS Termination

Cookies can be dropped or withheld by browsers even while server-side sessions remain alive.

Example:

~~~http
Set-Cookie: JSESSIONID=abc; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

- `Secure`: browsers send the cookie only over appropriate HTTPS connections.
- `HttpOnly`: blocks JavaScript access to the cookie—normally desirable for security.
- `SameSite`: controls cookie transmission across cross-site navigation/requests.
- `Domain`: defines which hosts receive the cookie.
- `Path`: restricts matching URL paths.
- `Max-Age`/`Expires`: client-side cookie lifetime; session cookies without expiry behave per browser session closure rules.

When TLS terminates at an ingress while the backend speaks plain HTTP, the app must know the original scheme to issue `Secure` cookies and HTTPS redirects properly. Trust forwarded headers only from authorized proxies; never trust arbitrary client-supplied headers.

Never strip `Secure` or `SameSite` as a blanket fix. Inspect response `Set-Cookie` and request `Cookie` headers in browser DevTools using redacted data.

## 13. Session ID Rotation After Authentication

Security frameworks commonly rotate session IDs upon login to defend against session fixation. Example:

~~~text
Before login:
  JSESSIONID=old-id

Successful authentication:
  session id rotated

After login:
  JSESSIONID=new-id
~~~

An ID change **does not necessarily mean the session was lost**. Security frameworks can migrate attributes to the new session or apply configured policies. Verify:

- Does the login response emit a fresh `Set-Cookie`?
- Does the browser accept and store the new cookie?
- Does the next request send the new ID?
- Does LB affinity/routing update to match the new ID?
- Did application code invalidate the old session prematurely?
- Did a custom login handler drop session attributes?

If the LB embeds routing in `JSESSIONID`, ID rotation may issue a new route suffix; the LB must honor the updated cookie. Never disable session fixation protection just to keep the ID static.

## 14. Distinguishing Session Timeout from Node Failover

Session timeout is typically configured per web application, e.g.:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

`session-timeout` in `web.xml` is measured in minutes per the Servlet specification. Tomcat Contexts can also configure timeouts, and application/framework code can call `setMaxInactiveInterval` on individual sessions. Verify precedence and the effective runtime timeout.

If a user sits idle longer than the timeout, the server expires the session even though the browser still holds the cookie. On the next request, the server finds no matching session and creates a new one.

**Timeout differs from failover:** timeouts occur after inactivity; failovers happen when requests hit another node or a node dies. Log session last-access and expiry events (without raw IDs) to tell them apart.

## 15. Sessions Invalidated by Application Code

Not every lost session comes from the load balancer. Application code or security frameworks can explicitly invalidate sessions:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
~~~

Common triggers include:

- Logout handlers calling `invalidate()` by design.
- Login flows rotating IDs or recreating sessions per security policy.
- Invalidation upon password/role changes or account revocation.
- Background cleanup jobs purging sessions by business rule.
- Custom `HttpSessionListener` logic mishandling lifecycle events.
- Code creating a new session on every request because cookies fail to arrive or parse.
- Context reload or undeploy destroying Manager state.

Audit calls to `invalidate()`, `changeSessionId()`, `getSession()`, and `setMaxInactiveInterval()` across auth/logout flows. Log **events and reason codes** instead of raw session IDs or sensitive attributes.

## 16. `PersistentManager` and `StandardManager` Are Not Replication

Tomcat offers multiple Manager and persistence mechanisms. Distinguish them clearly:

- **`StandardManager`:** keeps sessions in memory and can persist/restore sessions across clean shutdown/startup via unload/load, depending on configuration.
- **`PersistentManager`:** can swap/passivate idle sessions to a configured Store.
- **Cluster Manager:** replicates session state across cluster members.
- **External store:** stores state in a shared backend accessed by all application instances.

**Saving sessions to disk on node A does not let node B read them.** Local persistence helps in controlled single-node restarts, not cross-node HA. Local disk stores also vanish when ephemeral Pods or instances are replaced.

When using persistence, verify serialization, file paths, permissions, disk capacity, encryption/retention, and non-graceful shutdown behavior. Never assume sessions survive `SIGKILL` or `OOMKilled`.

## 17. Prerequisites for Tomcat Replication to Work

Tomcat clustering uses `Tribes` for membership/transport and a cluster Manager to propagate session changes. Verify these prerequisites:

1. Nodes belong to the same configured cluster/membership.
2. Cluster receiver/sender ports are reachable across firewalls and network policies.
3. Node identifiers/routes are unique.
4. The application is marked `distributable` when required by Tomcat clustering config.
5. Session attributes are serializable and version-compatible across nodes.
6. Manager, ClusterListener, and ReplicationValve match the running Tomcat version.
7. Replication timing and failure semantics are clearly understood.
8. The LB routes traffic to surviving nodes on failover.
9. Cluster traffic is not blocked by network segmentation.
10. Logs and JMX confirm membership and replication events.

**Adding `<distributable/>` alone does not create a cluster.** It only declares that the web application supports distributed execution; you still need cluster/manager config, networking, and compatible attributes.

## 18. Marking an Application Distributable

In `WEB-INF/web.xml`, declare:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      https://jakarta.ee/xml/ns/jakartaee
      https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <distributable/>

</web-app>
~~~

This targets **Jakarta Servlet 6.0**; match the Servlet API supported by your Tomcat version. If the app already has a `web.xml`, add `<distributable/>` to the existing descriptor rather than creating a second file or overwriting existing config.

Marking an app distributable commits the app to distributed-session rules. Audit all session attributes, listeners, and libraries beforehand. Some frameworks/containers provide alternative declarations, so never assume a random annotation or Spring property replaces this descriptor element without checking your version's docs.

## 19. Session Attributes Must Be Serializable

With Tomcat replication or persistence, session attributes normally must implement `java.io.Serializable` and maintain class version compatibility.

Better pattern:

~~~java
import java.io.Serializable;

public final class CartSummary implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String cartId;
    private final int itemCount;

    public CartSummary(String cartId, int itemCount) {
        this.cartId = cartId;
        this.itemCount = itemCount;
    }

    public String getCartId() {
        return cartId;
    }

    public int getItemCount() {
        return itemCount;
    }
}
~~~

Risky pattern:

~~~java
session.setAttribute("dbConnection", connection);
session.setAttribute("request", request);
session.setAttribute("executor", executorService);
session.setAttribute("socket", socket);
~~~

Objects like JDBC Connections, Servlet requests/responses, thread pools, and sockets do not belong in replicated sessions.

Better design practices:

- Store compact IDs, keys, and minimal required state.
- Persist carts, orders, and business records in a proper database or service.
- Avoid large, mutable object graphs tightly bound to classloaders.
- Never store lazy ORM entity proxies or session-bound resources in `HttpSession`.
- Use versioned serializable DTOs when replication is needed.

**Implementing `Serializable` does not guarantee compatibility across deployments.** Schema changes, nested types, or classloader differences can still break deserialization.

## 20. Session Mutations Must Be Visible to the Container

A subtle bug occurs when mutating an attribute already stored in the session without calling `setAttribute` again:

~~~java
CartState cart = (CartState) session.getAttribute("cart");
cart.addItem(item); // Mutates stored object in place
~~~

Some replication mechanisms rely on attribute-change hooks or delta tracking; mutating deep object graphs in place can go undetected or fail to replicate as intended.

More predictable approach:

~~~java
CartState cart = (CartState) session.getAttribute("cart");
cart.addItem(item);
session.setAttribute("cart", cart);
~~~

Even when calling `setAttribute` again, exact behavior depends on Manager/replication settings and serialization. For critical business state, use a store with explicit transaction/update contracts rather than treating session replication as a database.

Also avoid concurrent read-modify-write races against mutable attributes: lost updates can still happen even when replication works properly. Design concurrency/idempotency controls or minimize mutable state inside sessions.

## 21. `DeltaManager` vs. `BackupManager`

Tomcat provides two widely referenced cluster session managers:

| Manager | General mechanism | Trade-off |
|---|---|---|
| `DeltaManager` | Broadcasts session deltas to all cluster members | Simple for small clusters; replication traffic scales with node count |
| `BackupManager` | Maintains a designated backup copy on one backup node | Reduces replication fan-out; depends on membership and backup selection |

Neither Manager turns session memory into a durable database. Always check docs for your exact Tomcat version because options and behavior evolve.

With `DeltaManager`, adding nodes increases fan-out and network/serialization overhead. With `BackupManager`, verify how backup nodes are chosen, how membership changes behave, and what happens if both primary and backup nodes fail simultaneously.

Validate with failure tests: kill node A, let the LB shift traffic to node B, and verify which attributes survived, which requests retried, and how current the replicated state was.

## 22. Cluster Configuration: Structural Example

A Tomcat Cluster is typically declared inside `Engine` or `Host` depending on sharing scope. Abbreviated fragment:

~~~xml
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="shop-a">

    <Cluster
        className="org.apache.catalina.ha.tcp.SimpleTcpCluster">

        <Manager
            className="org.apache.catalina.ha.session.DeltaManager"
            expireSessionsOnShutdown="false"
            notifyListenersOnReplication="true" />

    </Cluster>
</Engine>
~~~

This shows only placement and core classes. `SimpleTcpCluster` also requires membership, channel, receiver/sender, interceptors, and replication valves/listeners tailored to your topology and Tomcat version. **Never copy this fragment as a complete production config** and assume clustering is active.

Each node requires a unique route, e.g. `jvmRoute="shop-a"` and `jvmRoute="shop-b"`. Duplicate routes prevent load balancers from distinguishing nodes by suffix.

Consult clustering docs for your exact Tomcat release and verify effective config/JMX post-startup.

## 23. Membership: Multicast vs. Static Membership

Tomcat Tribes needs to know which nodes belong to the cluster. Some networks allow multicast membership; cloud and container networks frequently block multicast or fail to route it across subnets.

Options include:

- **Multicast membership:** nodes exchange membership heartbeats via multicast groups. Confirm the network permits multicast and IGMP.
- **Static membership:** explicitly configure member addresses/ports or use another supported discovery mechanism.
- **Platform/service discovery integration:** use only tested, compatible integrations; never assume a Kubernetes Service automatically creates Tribes membership.

When Pods scale or replace, IP addresses change. Stale static member lists break cluster membership unless managed dynamically. Clarify how nodes join/leave and how dead members are detected.

**Never open multicast or receiver ports network-wide** to “make it work.” Allow traffic strictly between cluster members via explicit network policies.

## 24. Firewalls and Receiver Ports

Cluster replication uses separate network channels outside the HTTP Connector. Map them explicitly when debugging:

~~~text
LB / ingress
   | HTTP/HTTPS
   v
Tomcat A :8080
   | Tribes receiver/sender traffic
   +------------------------> Tomcat B :4100
   |                           ^
   +---------------------------+
   
Tomcat B :8080 <--- HTTP/HTTPS --- LB
~~~

Document:

- HTTP/HTTPS Connector ports.
- Tribes receiver listening address and port.
- Multicast membership address/port or static member addresses.
- Allowed source/destination CIDR ranges.
- Network policies, host firewalls, and cloud security groups.
- Pod/container network namespaces and NAT rules.
- Whether the receiver bind address is genuinely reachable by peers.

Never use `curl /health` to conclude the replication network works: HTTP health paths and Tribes channels are completely separate flows. Run authorized connectivity tests, metrics checks, and log inspections on the cluster ports themselves.

## 25. Route Suffixes Must Match Load Balancer Config

If Tomcat appends `jvmRoute` to session IDs, the LB must know how to parse it. Conceptual flow:

~~~text
JSESSIONID=6A91F...shop-a
             |
             +--> LB routes to Tomcat A

JSESSIONID=4F20C...shop-b
             |
             +--> LB routes to Tomcat B
~~~

Compare:

1. The route declared on Tomcat's `Engine`.
2. The suffix appearing in issued cookies/session IDs.
3. Backend names/route tokens configured in the LB.
4. LB behavior when a node goes unhealthy, drains, or is replaced.
5. Whether a separate LB affinity cookie overrides or conflicts with `JSESSIONID` routing.

Avoid renaming `jvmRoute` mid-rolling deployment without accounting for existing browser cookies. Old route suffixes persist in client cookies until sessions rotate or expire.

## 26. Replication Timing and Request Boundaries

Do not assume session replication flushes every byte synchronously before any HTTP response leaves the server.

Actual timing depends on the Manager, replication valve/triggers, sync vs. async modes, serialization, and network latency. In several configurations, changes ship at specific lifecycle points; a network glitch or crash can strike before state reaches peers.

During testing, track:

- When the app calls `setAttribute`/`removeAttribute`.
- When the HTTP request finishes.
- When the replication message is sent and received.
- Whether node B sees the updated attribute before failover.
- Whether serialization or network errors appear in logs.
- Which requests get retried after node A dies.

**Never treat session replication as an exactly-once guarantee for business operations.** Payments and orders require database transactions, idempotency keys, and durable persistence.

## 27. Session Replication Does Not Eliminate Last-Write Loss

Suppose a user updates their cart on node A:

~~~text
T0: Cart update request hits A
T1: A updates HttpSession
T2: A sends HTTP 200 response
T3: Node A is killed before replication finishes
T4: LB routes next request to B
T5: B may only hold the prior session state
~~~

Exact behavior varies with replication mode and timing, yet **you cannot promise zero data loss simply by enabling clustering**.

When session-linked data must survive node loss:

- Persist business state to a database or durable store before returning success.
- Use transactions or write-through semantics matching consistency needs.
- Enforce idempotency so retries never duplicate operations.
- Inject crashes at various points across request processing and replication during testing.
- Define clearly which state is disposable UI context and which must be durable.

Keep `HttpSession` for lightweight navigation/UI state; keep critical orders, payments, and carts in a durable source of truth.

## 28. Class Version Mismatches During Rolling Deployments

An older node can serialize an attribute under class version A while a newer node tries to deserialize it under version B:

~~~text
Node A: CartSummary v1
    |
    | replicated serialized state
    v
Node B: CartSummary v2
    |
    +--> deserialization may fail
~~~

Causes include:

- Changed or missing explicit `serialVersionUID`.
- Changed field types or class hierarchy.
- Deleted or moved nested attribute classes.
- Different classloaders across WAR versions.
- Mixed old and new artifacts running simultaneously.
- Session attributes holding framework proxies or implementation classes.

Remediation:

1. Keep session DTOs minimal, explicitly structured, and versioned.
2. Run cross-version serialization compatibility tests when using replication.
3. Maintain bidirectional compatibility during rolling overlap windows.
4. Keep framework proxies and ORM entities out of `HttpSession`.
5. Define a clear policy for stale sessions: migrate, intentionally invalidate, or force re-login.
6. Never treat `serialVersionUID = 1L` as a guarantee that breaking schema changes remain compatible.

When deserialization fails, record the exception, class name, node, and version; never dump serialized session payloads containing PII or secrets into general logs.

## 29. External Session Stores: Sharing State Across Tomcat Nodes

A common pattern offloads session state to an external store:

~~~text
             Load balancer
              /        \
             v          v
        Tomcat A      Tomcat B
             \          /
              \        /
               v      v
             Session store
             (e.g. Redis)
~~~

Requests carry a session ID; the application or framework integrates with the store to read and write session state. This removes dependence on LB affinity while introducing a critical runtime dependency on every request path.

Spring Session integrates Servlet applications with Redis or JDBC via compatible modules/versions. In Spring Boot, ensure the proper starter, config, serializer, namespace, and TTL are active. **Merely deploying Redis does not move `HttpSession` into Redis**; the integration must actually be wired and active.

Verify:

- Store key namespaces to prevent collisions across apps or environments.
- TTL aligned with session inactivity and absolute lifetime limits.
- Secure random session ID generation and hardened cookie policies.
- Serialization format and cross-release compatibility.
- Redis/database availability, latency, connection pooling, and failover.
- Access controls, TLS, authentication, and secret rotation.
- Expiration/cleanup, eviction policy, and memory budget.
- Monitoring for store operations, latency, and error rates.

External stores are not free wins: they trade node-local memory coupling for external network/dependency risk.

## 30. External Store Outages: Lost Sessions or Failed Requests

If every request reads session state from Redis or JDBC, store unavailability can trigger:

- Authentication failures.
- Session lookup timeouts or 5xx responses.
- Unintended new sessions if lookup errors are misread as “not found.”
- Broken login state across OAuth/SSO redirects.
- Exhausted connection pools due to slow store reads.
- Mass user logouts following failover or memory eviction.

Define explicitly whether to **fail-open or fail-closed**. For authenticated sessions, silently treating a store outage as an empty anonymous session can be hazardous; failing closed with a controlled temporary error is often safer.

Never silently fall back to local in-memory sessions when Redis errors out: a user authenticated on node A will look unauthenticated on node B, creating erratic behavior and masking the outage.

Configure bounded timeouts/retries, circuit breakers if appropriate, accurate readiness semantics, and store alerts. Prevent retry storms from crushing an already struggling session store.

## 31. Comparing Session Persistence Options

| Mechanism | Across LB to another node | Across restart/deploy | Key caveats |
|---|---|---|---|
| Local memory + no affinity | Usually lost | Lost | Suitable only for stateless apps or single-node setups |
| Sticky sessions + local memory | Works while affinity holds | Node restart can lose sessions | No protection against node crashes |
| Local `StandardManager` persistence | Not shared across nodes | Can survive graceful restart per config | Local disk, serialization; not cluster HA |
| Tomcat Delta/Backup replication | Can survive failover if replicated | Depends on cluster/rolling lifecycle | Serialization, network, version compatibility |
| External session store | All nodes share state | Survives deploy if TTL/schema compatible | Store becomes a critical dependency |
| Stateless tokens | No local `HttpSession` needed for auth | Valid until expiry per policy | Revocation, rotation, token leakage concerns |

No single option fits every workload. Choose based on whether logins must survive node loss, whether re-login on deploy is acceptable, what data lives in sessions, node count, and operational maturity with stores or clusters.

## 32. Context Reload vs. JVM Restart

Several distinct operations get lumped together as “restarting Tomcat,” yet each impacts sessions differently:

- **Application Context reload/redeploy:** one webapp stops and restarts; Manager/session survival depends on persistence settings and lifecycle.
- **Tomcat process restart:** the entire JVM and all Contexts stop; in-memory sessions vanish unless persisted, replicated, or stored externally.
- **Pod/container replacement:** ephemeral filesystems and local heaps vanish; volumes and external stores follow separate lifecycles.
- **Rolling deployment:** old and new nodes overlap briefly; the LB must drain/route cleanly and session formats must be compatible.
- **Scale down:** nodes leave the pool; affinity pointing at removed nodes must be handled cleanly.

When users report “sessions lost after deploy,” establish whether the event was a WAR hot redeploy, Context reload, service restart, image replacement, Pod eviction, or rolling update.

## 33. Session Persistence Across Tomcat Restarts

Tomcat Managers can persist and reload sessions across normal shutdown/restart cycles depending on the Manager, `pathname`, Store, and version.

For example, disabling `StandardManager` persistence uses an empty pathname:

~~~xml
<Manager pathname="" />
~~~

This illustrates just one configuration option; **never apply it blindly to “fix session bugs.”** If you need sessions to survive restarts, audit the active Manager, path, file permissions, serialization, shutdown lifecycle, and logs.

Limitations:

- `SIGKILL`, `OOMKilled`, or crashes bypass graceful unload/save hooks.
- Local session files are not automatically shared with peer nodes.
- Class version changes can break deserialization on startup.
- Saved session files can contain PII/credentials and must be access-controlled.
- `SESSIONS.ser` may live elsewhere if `CATALINA_BASE` or Context names differ.
- Rolling deploys may fail if different app versions read/write incompatible session files.

**Graceful-restart persistence does not provide HA failover** and never replaces a database or object store.

## 34. WAR Redeploys and Context Path Changes Can Break Sessions

Common deployment changes that break sessions:

- Renaming the WAR changes the Context path.
- Editing the `Context` descriptor or `sessionCookiePath`.
- Changing cookie name, domain, `SameSite`, `Secure`, or expiry.
- Modifying classes stored in session attributes.
- Switching session Managers or serialization strategies.
- Redeploys causing the Manager to invalidate or skip state restoration.
- Parallel WAR versions using mismatched session namespaces or cookie paths.

Verify before and after every deployment:

1. Context path and cookie path.
2. Cookie name, domain, `Secure`, `SameSite`, and expiry.
3. Manager class and persistence/cluster config.
4. Session timeout and code invalidation paths.
5. Artifact version and class compatibility.
6. Session store namespace/TTL if using an external store.
7. LB affinity routing and node drain policies.

Never alter cookie paths or domains mid-rollout without a transition plan. Browsers can retain both old and new cookies simultaneously if names or paths differ.

## 35. Rolling Deployments: Drain Before Removing Nodes

~~~mermaid
sequenceDiagram
    participant LB as Load balancer
    participant A as Old Tomcat A
    participant B as New Tomcat B
    participant U as User browser

    U->>LB: Request with existing session cookie
    LB->>A: Route by existing affinity
    A-->>U: Response
    Note over LB,A: Begin draining A
    LB->>LB: Stop assigning new sessions to A
    LB->>A: Allow in-flight requests within deadline
    LB->>B: New users route to B
    Note over A,B: Existing session migration/store policy applies
    LB->>A: Remove A after drain window
~~~

This diagram shows the general principle. The LB cannot magically “move” local sessions when draining; it may keep routing existing affinity to A until A is removed, after which users rely on replication, an external store, or re-authentication.

A safe rollout:

- Place the draining node into drain/no-new-sessions mode if supported by the LB.
- Wait for in-flight requests to finish within a deadline.
- Avoid killing nodes mid-write for sessions or critical business state.
- Confirm replicas or the external store received required state.
- Remove the node per readiness/affinity policy.
- Keep a rollback path compatible with cookies and session schemas.
- Monitor login failures, session misses, and errors throughout the rollout.

## 36. Blue-Green Deployments and Session Compatibility

Blue-green runs two parallel environments/clusters:

~~~text
             Load balancer
              /        \
             v          v
        Blue cluster   Green cluster
        app version N  app version N+1
        session schema ? session schema ?
~~~

If both clusters share a single session store, **both versions must read and write compatible schemas during overlap**. If each cluster owns an isolated store, cutting over traffic can force every user to log in again.

Policy choices include:

- **Session continuity:** compatible schemas and shared store, backed by migration/backward compatibility.
- **Controlled re-authentication:** accept re-login on cutover, notify users, and measure impact.
- **Versioned session namespaces:** isolate state with an explicit transition/expiry plan.
- **Stateless authentication:** tokens survive cutovers, while still requiring revocation/rotation support.

Never cut 100% of traffic to Green before testing cookies, auth principals, logout, CSRF tokens, and pre-existing attributes.

## 37. Spring Session with Redis: Integration Model

An external session store architecture:

~~~text
Tomcat A / Spring application ----+
                                  |
Tomcat B / Spring application ----+---- Redis session store
                                  |
Tomcat C / Spring application ----+
~~~

Spring Session integrates Servlet apps with Redis or JDBC via compatible modules. Example Maven dependency:

~~~xml
<dependency>
    <groupId>org.springframework.session</groupId>
    <artifactId>spring-session-data-redis</artifactId>
</dependency>
~~~

Match versions and configuration to your Spring Boot release. Externalized properties must configure the Redis endpoint, TLS/auth, and namespace; never commit secrets to source control.

Verify:

- Spring Session auto-configuration is genuinely enabled and active.
- Session filter and repository beans are registered.
- Cookie name, path, domain, and `Secure` attributes are set properly.
- Redis namespaces do not collide across apps or environments.
- TTL matches max inactive interval.
- Serializer compatibility holds across app versions.
- Redis ACLs, TLS, and secret rotation are enforced.
- Metrics track latency, errors, memory, evictions, and failover.
- Store backup/recovery and availability meet requirements.

**Adding the Redis dependency alone does not migrate `HttpSession` to Redis** if auto-configuration is disabled, the filter is unregistered, or repository config is wrong.

## 38. Session Store TTL vs. Application Timeout

Multiple independent timeouts may coexist:

- Servlet `session-timeout` or `HttpSession.setMaxInactiveInterval`.
- Spring Session max inactive interval.
- Redis key TTL.
- LB affinity cookie timeout.
- Browser cookie expiry/`Max-Age`.
- Auth token expiry/idle timeout.
- Absolute session lifetime per security policy.

For example, a browser cookie may remain valid for 8 hours while Redis keys expire after 30 minutes of inactivity. A request at minute 40 sends a valid cookie, yet the store has already evicted the session.

Conversely, an overly long store TTL retains sensitive sessions longer than security policy permits. Distinguish idle timeout from absolute lifetime, with explicit cleanup and revocation.

When debugging, record **last access time, expiry reason, store TTL, and redacted cookie expiry** rather than stopping at “the cookie is still there.”

## 39. Concurrent Requests Can Overwrite Session State

A user can fire concurrent requests from multiple tabs or AJAX calls. If two requests modify the same session attribute simultaneously:

~~~text
Request A reads cart version 5
Request B reads cart version 5
Request A adds item X and writes version 6
Request B adds item Y and writes version 6
Final state may miss X or Y
~~~

Replication can work flawlessly while the application still loses updates due to a read-modify-write race on mutable objects. External stores also suffer from this if code performs non-atomic read-modify-write cycles.

Remediation:

- Minimize mutable data stored in sessions.
- Use immutable DTOs or explicit update semantics.
- Persist carts and business state in a database with transactions/versioning.
- Apply optimistic locking or atomic operations where needed.
- Ensure retries/idempotency do not duplicate side effects.
- Never assume the Servlet container serializes all concurrent requests for one session into a single queue.

This is **attribute/update loss**, distinct from a failed session ID lookup.

## 40. Session ID Security and Fixation Protection

A session ID is a temporary authentication secret. Anyone obtaining it can attempt to hijack the session until it expires or is revoked.

Protections:

- Set `HttpOnly` and `Secure` cookies over HTTPS.
- Align `SameSite` with login, SSO, and CSRF flows.
- Rotate session IDs after authentication or privilege elevation per framework policy.
- Never log or expose `JSESSIONID` in metrics labels, traces, or support tickets.
- Cap session lifetimes and revoke sessions on logout or password compromise.
- Never accept arbitrary client-chosen session IDs without validation.
- Protect store and replication channels via network segmentation and auth/TLS where supported.
- Restrict access to heap dumps, Redis keys, and persistent session files.

Never disable session fixation protection because a route suffix changes on login. Configure the LB to read the updated cookie or adopt an external store/strategy instead.

## 41. Logging and Metrics for Session Troubleshooting

Key events to monitor:

| Event/metric | What you want to know |
|---|---|
| Session created/destroyed/expired counts | Are new sessions or expirations spiking abnormally? |
| Active sessions per Context/node | Is session distribution skewed? |
| Login success/failure/logout | Do session drops align with auth events? |
| Cookie present/missing (boolean) | Is the browser sending the session cookie? |
| Node identity/route | Which backend handled the request? |
| Manager replication/member events | Are cluster members exchanging state? |
| Serialization exceptions | Can attributes serialize/deserialize cleanly? |
| External store lookup latency/errors | Is the store slow or failing? |
| Session TTL/expiry reason | Inactivity timeout or store eviction? |
| Deployment/restart events | Do session losses coincide with rollouts? |

Logs should include request correlation ID, app version, node ID, and event name. **Never log raw session IDs, Cookie headers, Redis payloads, or sensitive principals.** If you need to correlate a session in a lab, use a short HMAC/hash with a test-only secret, short retention, and restricted access.

Never place session IDs in metric labels due to extreme cardinality and session exposure.

## 42. Symptom-Based Troubleshooting Matrix

| Symptom | Likely cause | Evidence to collect |
|---|---|---|
| Cookie missing on incoming requests | Domain/Path/Secure/SameSite/expiry | Redacted request/response headers |
| Cookie present, another node sees a fresh session | Local Manager and LB lacks stickiness | Backend node ID, session presence per node |
| Sticky works, yet node crash loses login | Sessions live only in node memory | Failover test, replication/store state |
| Route suffix points to old node | `jvmRoute` and LB backend mapping mismatch | Cookie route, LB route table, node inventory |
| Lost only right after login | Session ID rotation; new cookie rejected | Post-auth `Set-Cookie`, security logs |
| Lost only when switching to HTTPS | `Secure` cookie or forwarded scheme | TLS termination, request scheme, cookie flags |
| Lost only after Context path change | Cookie Path vs. Context mapping | WAR name, Context descriptor, cookie Path |
| Specific attributes vanish on another node | Serialization, in-place mutation, or replication | Serialization warnings, attribute types/versions |
| Sessions lost after redeploy | Context reload, Manager persistence, app invalidation | Deployment logs, Manager lifecycle events |
| Sessions lost after Pod replacement | Local heap / ephemeral storage | Pod lifecycle, session store/volume design |
| Session store times out | Redis/DB/network/pool saturation | Store latency, pool wait, error counters |
| Logins lost after Redis eviction | TTL, memory eviction policy, namespace collision | Key TTL, eviction metrics, namespace |
| Deserialization errors after rolling update | Class version incompatibility | App versions, class names, serialization errors |
| Session intact, cart updates disappear | Concurrent read-modify-write race | Request traces, versioning/locking behavior |
| Sessions expire too early | Mismatched inactive interval, cookie, and store TTL | Effective timeout and last access |
| Mass user logouts | Shared store/cluster outage or key namespace change | Store health, deployment/config timeline |

Never conclude “replication is broken” solely because a session was lost. First prove the browser sent the cookie, which node handled the request, whether the Manager/store found the ID, and when the session was invalidated or expired.

## 43. Runbook for Investigating Single-User Session Loss

**Scope:** a test account in staging; never use production session IDs.

1. Record the timestamp and request correlation ID at login.
2. Check whether the login response sets `Set-Cookie`; record cookie attributes without logging the value.
3. Verify the next request sends the cookie with matching name, path, and domain.
4. Record the backend/node ID for the login request and the first failing request.
5. Compare session counts and lookup outcomes on node A and node B.
6. Inspect LB affinity cookies, route suffixes, and health/drain events.
7. If using Tomcat Clustering, inspect member views, replication events, receiver ports, and serialization warnings.
8. If using an external store, inspect lookup latency, TTL, evictions, auth errors, and namespaces.
9. Check app code, logout flows, and listeners for `invalidate()` or ID rotation.
10. Correlate session timeouts, last access times, and deployment/restart events.
11. Classify the root cause: cookie, routing, missing replica, store, expiry, invalidation, serialization, or concurrent update.
12. Propose the smallest targeted fix and create a reproduction test before rolling out.

Never log raw cookies or session IDs for correlation. Use request IDs and node IDs; if lab correlation requires tracking a session, use a protected, short-lived fingerprint.

## 44. Staging Drill: Reproducing Sticky Routing and Failover

**Goal:** distinguish affinity from session replication using two Tomcat nodes and a test app with dummy data.

### A. Single-Node Baseline

1. Deploy an app with endpoints to create and read a session.
2. On session creation, store a test attribute such as `cartVersion=1`.
3. Include node ID in response headers/logs.
4. Send consecutive reads and confirm they hit the same node and preserve state.
5. Record cookie attributes without saving real session IDs in reports.

### B. Two Nodes Without Affinity or Replication

1. Deploy the identical app to nodes A and B.
2. Configure the LB so test traffic reaches both nodes.
3. Create a session on A.
4. Direct the next request to B via an approved test route or LB rule.
5. Observe whether B sees the session state.
6. Document the result to prove local heap memory is not shared automatically.

### C. Sticky Sessions

1. Enable LB affinity per your staging setup.
2. Repeat login/requests and confirm normal traffic stays on the same node.
3. Drain node A and observe LB behavior.
4. Verify whether the session survives or disappears once A leaves service.
5. Confirm sticky sessions alone do not survive node loss without replication or an external store.

### D. Replication or External Store

1. Configure Tomcat Cluster/Manager or an external session store in staging.
2. Verify cluster membership or store health before creating sessions.
3. Create and update a session attribute.
4. Confirm node B reads the state per replication/store semantics.
5. Kill/restart node A per the test plan and measure failover.
6. Check whether the latest update can be lost inside the replication window.
7. Record serialization, network, and store metrics.

## 45. Staging Drill: Redeploy and Compatibility Testing

1. Deploy version N and create a test session with representative attributes.
2. Record cookie path/domain/flags, Context path, Manager/store, and app version.
3. Deploy version N+1 using your target rollout strategy.
4. Send requests carrying the old cookie to an N+1 node.
5. Verify session reads, auth principals, CSRF state, and cart version.
6. Test logout, re-login, and session ID rotation.
7. Test rolling back to version N if rollback is supported.
8. Measure session misses, serialization exceptions, and auth failures.
9. Test changing Context path or cookie path separately to observe the impact.
10. Accept controlled re-authentication if that is the documented, measured policy; do not mislabel it a replication bug.

**Never run redeploy/failover drills in production without approval and a rollback plan.** Never use real accounts, real cookies, or sensitive data in tests.

## 46. Checklist for Resolving and Preventing Session Loss

- [ ] Distinguished browser cookies from server-side `HttpSession` state.
- [ ] Verified requests include the cookie and checked name/Domain/Path/Secure/SameSite/expiry.
- [ ] Recorded backend node IDs for both login and failing requests.
- [ ] Confirmed whether the LB enforces sticky affinity and how it handles failover.
- [ ] If using `jvmRoute`, verified uniqueness and alignment with LB backend mappings.
- [ ] Avoided treating sticky sessions as replication or HA session storage.
- [ ] Identified each Context's actual Manager: Standard, Persistent, Cluster, or external.
- [ ] Distinguished local graceful-restart persistence from cross-node state sharing.
- [ ] If using Tomcat Clustering, verified membership, receiver/sender networking, Manager, listeners/valves, and version alignment.
- [ ] Marked the app `distributable` where required and verified serializable attribute compatibility.
- [ ] Kept JDBC connections, requests, thread pools, sockets, and classloader-bound objects out of sessions.
- [ ] Made attribute mutations visible to the container/replication and prevented concurrent lost updates.
- [ ] Understood replication timing and potential loss window on node failure.
- [ ] If using an external store, confirmed active integration, namespace, TTL, serializer, auth/TLS, and availability.
- [ ] Implemented timeouts/retries/circuit behavior when the session store is unavailable, without silent local fallback.
- [ ] Kept session cookie/path/Context path stable across deploys or planned migrations.
- [ ] Preserved login/session fixation protection while ensuring the LB handles rotated IDs/routes.
- [ ] Drained old nodes during rolling deployments and tested bidirectional old/new session schema compatibility.
- [ ] Established clear policy: preserve, migrate, or require re-login on deploy.
- [ ] Added logs/metrics for create/expire/invalidate/replication/store failures without logging raw session IDs.
- [ ] Added staging tests for cross-node routing, node loss, redeploy, rollback, and cookie changes.
- [ ] Kept critical business data in a durable database/store rather than solely inside `HttpSession`.
- [ ] Aligned session TTL, absolute lifetime, revocation, and cleanup with security policy.

**Conclusion:** Session loss after load balancing typically occurs when **a cookie carries a session ID to a node lacking the matching state**; session loss after deployment typically stems from Context/Manager lifecycles, persistence, cookie scoping, or class compatibility. Sticky sessions keep normal traffic on one node yet offer no protection if that node dies. Tomcat Cluster replication supports failover when membership, Managers, networking, and serializable attributes are configured cleanly; external session stores share state across nodes while becoming an operational dependency. Accurate troubleshooting traces **cookie → LB route → Tomcat node → Manager/store → session lifecycle**, validates failover and redeploy in staging, and stores durable business state outside `HttpSession`.
