# Sticky Sessions and Failover Conditions

When a Java web application runs across multiple Apache Tomcat nodes behind a load balancer, requests from the same browser do not necessarily hit the same JVM. This matters if the application stores state in `HttpSession`: logged-in user identity, shopping carts, CSRF tokens, or in-progress workflow steps. One request might hit node A and create a session, while the next request hits B, which lacks that session.

**Sticky sessions** (session affinity) are a routing rule that prefers sending requests belonging to the same session back to the same backend. This keeps normal operation working for apps holding sessions in memory; however, **sticky sessions do not replicate session data and do not automatically ensure failover**. When A fails, the load balancer may route the client to B, but if B lacks the session data, the user is still logged out or loses state.

This lesson belongs to the **Clustering and Availability** chapter of the Apache Tomcat operations module. The focus is on designing affinity via `JSESSIONID`/`jvmRoute` or load balancer route cookies, distinguishing clustering from shared session stores, identifying conditions for stateful failover, checking readiness, measuring RTO/RPO, protecting authentication and transactions, and practicing node-kill/rolling drains on Tomcat 10.1.

> **Principle:** Sticky sessions answer **"which node does the request go to?"**. Replication or a shared session store answers **"does the new node already have the session data?"**. High availability also requires the new node to have enough capacity and in-flight requests/transactions to be handled properly.

## 1. Multi-Node Tomcat Architecture

~~~mermaid
flowchart TD
    U["Browser / Client"] --> L["TLS ingress / Load balancer"]
    L --> A["Tomcat A /shop"]
    L --> B["Tomcat B /shop"]
    L --> C["Tomcat C /shop"]
    A -. "Session replication/store" .-> S["Session state layer"]
    B -. "Session replication/store" .-> S
    C -. "Session replication/store" .-> S
    A --> D["Database / shared dependencies"]
    B --> D
    C --> D
~~~

Assume the same `shop.war` is deployed under Context `/shop` on A/B/C behind public origin `https://shop.example.test`.

A request may carry:

~~~http
GET /shop/cart HTTP/1.1
Host: shop.example.test
Cookie: JSESSIONID=REDACTED
~~~

The session cookie is meaningful only if the selected node can locate the corresponding `HttpSession` data. Routing the socket cleanly at the load balancer is not enough to validate the workflow.

### 1.1. Three Required Layers

| Layer | Goal | Mechanism |
|---|---|---|
| Affinity | Requests in the same session prefer the same node | Route cookie, `JSESSIONID.jvmRoute`, consistent hash |
| State continuity | New node restores the session after switching nodes | Session replication or external store |
| Service availability | Another node accepts traffic and processes it cleanly | Health checks, N-1 capacity, draining, retry policy |

These three layers may be managed by different teams or systems. During an incident, inspect each layer separately rather than vaguely blaming "the Tomcat cluster."

## 2. Stateless vs. Stateful Applications

**Stateless:** the server does not need to keep per-user state in one node's memory across requests. For example, each API request validates a token and reads state from a database. Requests can move between nodes more easily, provided downstream dependencies and keys/configs remain compatible.

**Stateful:** the application relies on `HttpSession` or local memory across requests:

~~~java
HttpSession session = request.getSession(true);
session.setAttribute("cart", cartSnapshot);
~~~

With sessions held solely in A's local memory, B will not have `cartSnapshot` unless it is replicated or shared.

A system can be "stateless at the HTTP layer" yet still depend on local caches, job queues, uploaded files, or rate limiters. Never assume removing `HttpSession` automatically gives the entire app high availability.

## 3. Concept and Forms of Sticky Sessions

| Routing Method | Key | Advantage | Limitation |
|---|---|---|---|
| Route suffix | `JSESSIONID=opaque.nodeA` | Integrates with `jvmRoute` | LB must parse the suffix accurately |
| Dedicated LB cookie | `SRV=nodeA` | Decouples routing from app session ID | Cookie path/scope must be right |
| Source-IP affinity | Verified client IP | Needs no cookies | Corporate NAT/mobile networks/proxies skew load |
| Consistent hash | Selected stable key | Can reduce remapping when adding nodes | Remapping can still occur |
| Custom application token | Gateway-issued route key | Flexible | Must never be treated as authentication |

### 3.1. Stickiness Is a Preference, Not a Lifetime Guarantee

Routes can change when:

- A node becomes unhealthy or is removed.
- The client clears cookies or the session ID rotates.
- The cookie is not sent due to `Path`, `Domain`, `Secure`, or `SameSite`.
- Scale-in/rollout removes the backend route.
- A request passes through an LB instance with different state/config.
- The new node lacks the session even though routing succeeded.

Define explicit fallback behavior rather than expecting affinity to "stick forever."

## 4. `HttpSession` and Session IDs

`HttpSession` holds attributes bound to a session identifier. Browsers typically receive a cookie:

~~~http
Set-Cookie: JSESSIONID=REDACTED; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

When the client sends the cookie back, Tomcat looks up the existing session in the Context's Session Manager.

### 4.1. Session ID Route Suffix

When `Engine` sets `jvmRoute`, Tomcat can generate IDs shaped like:

~~~text
opaqueSessionIdentifier.nodeA
                         ^^^^^
                         Tomcat A's route
~~~

`jvmRoute` is routing metadata, not an access privilege. The full session ID is a **sensitive credential**: never log it, paste it into tickets, or put it in URLs. When rotating the Session ID after login to prevent session fixation, the LB must handle the updated value.

### 4.2. Cookie `Path` Must Match the Public URL

Deploying `/shop` on Tomcat while the proxy exposes `/store` publicly can cause `Path=/shop` cookies not to be sent for `/store` URLs. Sessions are then lost even if backend replication works. Align the Context/public prefix, or use cookie rewriting/base URL configuration if paths must differ.

## 5. Configuring `Engine` `jvmRoute`

In each node's `server.xml`, set a unique `jvmRoute` on `Engine`:

Node A:

~~~xml
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="nodeA">
    <!-- Existing Host and container configuration -->
</Engine>
~~~

Node B uses `jvmRoute="nodeB"`; node C uses `jvmRoute="nodeC"`.

Requirements:

1. Routes remain stable and unique across nodes.
2. Route names match the backend routes known to the balancer.
3. Context paths/application versions can serve the same public route.
4. Do not confuse the route suffix with WAR versions or hostnames.
5. Plan how stale cookies are handled if node route names change.

This is an illustrative fragment only; do not replace your entire `server.xml` with it.

## 6. Apache httpd `mod_proxy_balancer` with `JSESSIONID`

Lab configuration example:

~~~apache
<Proxy "balancer://shopcluster">
    BalancerMember "http://10.20.0.11:8080" route=nodeA
    BalancerMember "http://10.20.0.12:8080" route=nodeB
    BalancerMember "http://10.20.0.13:8080" route=nodeC

    ProxySet lbmethod=byrequests stickysession=JSESSIONID
</Proxy>

ProxyPass        "/shop/" "balancer://shopcluster/shop/"
ProxyPassReverse "/shop/" "balancer://shopcluster/shop/"
~~~

`mod_proxy`, `mod_proxy_http`, `mod_proxy_balancer`, and an appropriate LB method module must be enabled; production also needs TLS, Host validation, upstream timeouts, health checks, and network protection.

When the cookie is `JSESSIONID=opaque.nodeB`, the balancer can locate worker `route=nodeB`. If B is healthy, B is preferred; otherwise, the LB applies fallback.

### 6.1. Common Configuration Mistakes

- Tomcat A sets `jvmRoute=nodeA` while Apache worker has `route=backend1`.
- No Session ID exists on the first request, so the LB picks a node by load balancing; this is not a bug.
- Cookie is valid, yet `Path` does not match the public URL.
- The load balancer switches nodes because health checks fail/flap.
- Route A disappears during a rolling deploy; fallback and session continuity are required.
- All nodes share the same `jvmRoute` due to copied configs.

### 6.2. Note on URL Session Tracking

Some legacy configurations embed `;jsessionid=...` in URLs. This easily leaks session IDs in logs, browser history, and `Referer` headers. Prefer cookie session tracking, e.g., this `web.xml` fragment:

~~~xml
<session-config>
    <tracking-mode>COOKIE</tracking-mode>
</session-config>
~~~

Never enable URL rewriting just because sticky cookies are misconfigured.

## 7. HAProxy: Independent Affinity Cookies

HAProxy can attach its own routing cookie, decoupled from `JSESSIONID`.

Example fragment (public origin uses HTTPS):

~~~haproxy
backend shop_tomcat
    mode http
    balance roundrobin

    option httpchk GET /shop/health/ready
    http-check expect status 200

    cookie SRV insert indirect nocache httponly secure

    server tc_a 10.20.0.11:8080 check cookie a
    server tc_b 10.20.0.12:8080 check cookie b
    server tc_c 10.20.0.13:8080 check cookie c
~~~

HAProxy uses the `SRV` cookie to identify the chosen backend. As long as that route stays healthy, subsequent requests tend to return to that node.

**Distinctions:**

- `SRV=a` designates the route; it does not authenticate the user.
- `JSESSIONID` is the application session credential.
- When `tc_a` dies, the LB can pick `tc_b`, yet sessions can still be lost unless shared.
- Verify cookie flags, scope, health probes, and exact behavior for your running HAProxy version.
- When using a dedicated HAProxy cookie, Tomcat `jvmRoute` is not strictly required for that routing rule.

## 8. Why IP-Based Affinity Is Often Unstable

Hashing by source IP looks simple, yet:

- Many users behind corporate NAT share one IP, overloading a single node.
- Mobile users switching networks/IPs break routing affinity.
- Proxies/CDNs can mask real client IPs unless trust boundaries are properly set.
- Changing the node count triggers remapping.
- IPv6 privacy addresses can rotate.
- `X-Forwarded-For` can be spoofed if accepted directly from Internet clients.

If you use IP hashing, measure distribution under heavy NAT and know precisely where source IPs are normalized. Never trust an IP merely because a header starts with "forwarded."

## 9. Sticky-Only: What Happens When a Node Dies?

Suppose two nodes A/B hold local in-memory sessions and sticky routing works.

| Situation | Node Receiving Request | State Available? | Outcome |
|---|---|---|---|
| A healthy, requests keep hitting A | A | Yes | Session continues |
| A dies, LB routes to B | B | **No** | New session / re-login |
| A restarts without restoring local state | Fresh A | Uncertain | Session likely lost |
| A dies, B holds replicated session | B | Yes, if replication succeeded | Can continue |
| A dies, B uses healthy shared store | B | Yes, if saved successfully | Can continue |

Sticky-only meets requirements when the business **accepts logouts after a node failure**, but must never be presented as uninterrupted session failover.

## 10. Ten Prerequisites for Stateful Failover

1. The LB detects unhealthy nodes fast enough and removes them from the pool.
2. A healthy target node exists with enough CPU, threads, memory, and DB capacity.
3. Context path, application version, and auth/config on the target node are compatible.
4. Sessions were replicated/stored off the old node and can be read back.
5. Session attributes can serialize and deserialize cleanly.
6. Security context, CSRF, and SSO flow metadata do not live only in local memory.
7. Routing/session cookies are sent and updated properly by the browser.
8. Database, caches, file storage, and required dependencies are reachable from the new node.
9. In-flight requests/unsafe writes have timeouts, transactions, and idempotency semantics.
10. Metrics/logs/tests verify RTO, RPO, errors, and session continuity.

All ten conditions must be **tested together**. Node B returning HTTP 200 does not prove an existing user's checkout continues safely.

## 11. Tomcat Session Storage Models

| Model | Data Location | Cross-Node Mobility |
|---|---|---|
| Local `StandardManager` in-memory | Single JVM/Context | Not shared automatically |
| Local session persistence on shutdown | Current node per config | Does not provide cross-node failover |
| Tomcat `DeltaManager` | Cluster members | Other nodes can hold replicated copies |
| Tomcat `BackupManager` | Primary and backup | Can recover from the appropriate backup |
| Shared session store | Database/Redis via dedicated integration | Other nodes load state if store is available |

**Note:** Redis does not become a Tomcat session backend from a single standard Tomcat config line. You need a specific provider/framework integration—such as Spring Session Redis for Spring apps—and you must operate Redis with HA.

### 11.1. Local Persistence Is Not Replication

Writing sessions to local disk on graceful stop and reloading them when the same node starts helps planned restarts. However, if VM A dies and B lacks that file/state, sessions cannot shift to B.

## 12. `DeltaManager` and `BackupManager`

Tomcat clustering supports multiple Session Managers with different trade-offs.

### 12.1. `DeltaManager`

`DeltaManager` transmits session deltas to cluster members via the configured replication channel.

Pros: multiple members hold state to handle failover. Cons: higher message volume, serialization CPU/network traffic, and heap usage with more nodes, larger sessions, or frequent writes.

### 12.2. `BackupManager`

`BackupManager` maintains state on a chosen primary/backup pair rather than broadcasting all updates to every node.

Pros: can reduce fan-out. Cons: requires understanding placement, correlated primary/backup loss, member discovery, and whether backups keep up with updates.

### 12.3. Comparison

| Criterion | `DeltaManager` | `BackupManager` | External Store |
|---|---|---|---|
| Session copies | Multiple cluster members | Primary + backup | Per store policy |
| Replication network | Can scale up with cluster size | Less fan-out in many cases | Reads/writes to store |
| Failure domain | Cluster nodes/network | Primary/backup | Store cluster/network |
| Serialization | Required | Required | Provider-dependent |
| Guarantees zero RPO | **Not by default** | **Not by default** | Depends on durability/consistency |
| Operations | Cluster membership | Backup placement | Store HA, TTL, client |

Never pick `BackupManager` simply because "backup" sounds safer. Test node, network, and backup failures under realistic conditions.

## 13. `<distributable/>` and Tomcat Cluster Configuration

For apps supporting distributed sessions, `<distributable/>` is declared in the deployment descriptor.

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <distributable />
</web-app>
~~~

However, declaring `<distributable/>` alone **does not enable session replication**. Tomcat also needs `SimpleTcpCluster`/Manager configuration, a replication channel, cluster membership/receiver/sender, and network connectivity allowing members to communicate.

~~~mermaid
flowchart TD
    H["Tomcat Host / Engine"] --> C["SimpleTcpCluster"]
    C --> M["DeltaManager / BackupManager"]
    C --> V["ReplicationValve / lifecycle"]
    C --> CH["Cluster Channel"]
    CH --> MS["Membership"]
    CH --> R["Replication Receiver"]
    CH --> T["Replication Sender"]
~~~

Do not use a fragment missing Channel/Membership config in production. Consult the docs for your exact Tomcat version, configure bind addresses/ports, network isolation, discovery, and the appropriate Manager.

### 13.1. Cluster Membership Is Not LB Health

Node A may remain in cluster membership while removed by the LB due to readiness failure. Conversely, A may return health 200 even though its replication link to B is broken. Monitor both layers.

## 14. Serializable Session Attributes

Data placed in sessions for replication must satisfy the serialization/deserialization requirements of the active mechanism. Never store `Connection`, `DataSource`, `Executor`, `ServletRequest`, streams, or objects holding classloader-specific handles.

Small DTO example:

~~~java
package com.example.shop;

import java.io.Serializable;
import java.util.ArrayList;
import java.util.List;

public final class CartSnapshot implements Serializable {
    private static final long serialVersionUID = 1L;

    private final List<String> productIds;

    public CartSnapshot(List<String> ids) {
        this.productIds = new ArrayList<>(ids);
    }

    public List<String> productIds() {
        return List.copyOf(productIds);
    }
}
~~~

### 14.1. Serialization Risks

- Object fails to implement `Serializable` or contains a non-serializable field.
- `serialVersionUID`/class schema differs between WAR v1/v2.
- Class is absent on the receiving node.
- Object retains a reference to a Context-local resource.
- Graph is too large or deeply nested, making serialization slow.
- Secrets/PII unnecessarily copied into replicated sessions.

### 14.2. In-Place Mutations Are Not Automatically Detected

~~~java
// Error-prone under delta replication:
CartSnapshot cart = (CartSnapshot) session.getAttribute("cart");
// If cart were mutable and code only edited a deep internal field,
// Session Manager might fail to detect that replication is needed.
~~~

A more controllable pattern:

~~~java
CartSnapshot next = new CartSnapshot(updatedIds);
session.setAttribute("cart", next);
~~~

Test with your actual Session Manager; do not assume arbitrary internal object changes are tracked like ORM dirty checking.

## 15. Session Concurrency and Lost Updates

Sticky routing does not turn two HTTP requests in the same session into sequential transactions.

~~~text
T1 reads cart = [A]
T2 reads cart = [A]
T1 adds B, writes [A,B]
T2 adds C, writes [A,C]
=> B may be lost.
~~~

This can happen **on a single node**. Session replication/distributed stores can complicate conflicts further.

For critical data:

- Use optimistic versioning/locking in the database or a store with suitable contracts.
- Define transaction/idempotency boundaries.
- Minimize in-place mutable session state.
- Never use `HttpSession` as the sole source of truth for payments/orders.

## 16. Authentication, CSRF, and SSO on Failover

Sessions often hold authentication principals, framework security contexts, CSRF state, OIDC/OAuth `state`, or workflow data. Surviving a node switch with a cart marker while losing auth still triggers login loops or rejected POSTs.

Checklist:

- Security framework/config and class versions are compatible.
- Serialization of security objects works cleanly.
- Signing/encryption keys, token validation policies, and clock skew align.
- `JSESSIONID` rotation after login routes properly.
- Cookie flags, `Path`, and `SameSite` suit callbacks/redirects.
- CSRF/session state does not reside only in local caches.
- OAuth redirect URIs match the public origin.
- Authorization is always enforced by the app; route cookies grant no permissions.

Test real login/logout/SSO flows in staging, not just a `/session-test` endpoint returning 200.

## 17. Shared Session Store Outside the JVM

An external session store lets nodes load state through a common dependency.

~~~mermaid
flowchart LR
    U["Browser"] --> LB["Load balancer"]
    LB --> A["Tomcat A"]
    LB --> B["Tomcat B"]
    A --> S["Shared session store"]
    B --> S
~~~

Benefits can include reduced node coupling and less direct node-to-node replication traffic. Yet the store introduces new bottlenecks:

- Network hop/serialization on every read/write.
- TTLs and eviction dropping sessions even while app nodes are healthy.
- Latency spikes when the store saturates.
- The store cluster has its own availability/RPO characteristics.
- Hot keys and concurrent updates require control.
- Incompatible providers during rolling WAR versions can trigger deserialization errors.

Never treat Redis as a substitute for idempotency/durable business transactions, and never assume it automatically guarantees zero data loss.

## 18. RTO and RPO for Session Failover

- **RTO:** time from when a service/node stops serving until requests are successfully served again per target.
- **RPO:** amount of session updates permitted to be lost, measured by time or acknowledged events.

Illustrative requirement example:

~~~text
When node A stops unexpectedly:
  95% of active sessions resume functioning within 20 seconds.
  Losing one unacknowledged cart edit is acceptable.
  Losing a payment already committed in the DB is NOT acceptable.
~~~

These numbers are illustrative, **not built-in Tomcat guarantees**.

### 18.1. Why Never Assume RPO = 0?

Session updates may replicate at request end, as deltas, or over transports/stores with distinct timing/acks. If A dies before the update arrives, B may read stale data. Returning HTTP 200 to a client does not necessarily share the same transaction boundary as replication acknowledgment.

### 18.2. RTO Combines Multiple Delays

~~~text
Failure -> LB detection -> remove route -> choose backup
        -> load/deserialize session -> client retry
        -> successful response
~~~

Never treat `health interval` alone as RTO. Measure end-to-end via failover tests.

## 19. Liveness, Readiness, and Replication Health

| Signal | Question | Why It Is Insufficient Alone |
|---|---|---|
| TCP port accept | Is Tomcat listening on the port? | Servlet may still be broken |
| Liveness | Should the process be restarted? | Says nothing about sessions on other nodes |
| Readiness | Can the node accept new requests? | Cluster link/store may still be broken |
| Cluster membership | Do members see each other? | LB may have already dropped the node |
| Replication/store health | Can state be written/read? | Does not prove full auth flow |
| Synthetic session failover test | Do markers/auth survive a node switch? | Covers only the tested flows |

Protect health endpoints from abuse while allowing LB probes without login, avoiding heavy DB queries, and using timeouts/thresholds to prevent flapping.

### 19.1. LB Health and Membership Can Diverge

Tomcat A might return HTTP 200 while failing to send replication updates to B. While A stays healthy, stickiness masks the issue; when A suddenly dies, B lacks recent updates. Monitor replication lag/failures separately.

## 20. Planned Drain Before Deployment/Restart

**Planned drain** differs from sudden node death. Operators can:

1. Mark node A as not accepting new sessions/requests.
2. Let in-flight requests finish within a deadline.
3. Decide whether existing sticky sessions keep routing to A during drain.
4. Ensure session replication/store state is consistent before stopping.
5. Watch in-flight requests, tasks, and active sessions.
6. Stop/deploy or restart A.
7. Verify readiness, cluster membership, and the session subsystem.
8. Return A to the pool after passing checks.
9. Monitor session continuity, p99, and login errors.

### 20.1. Waiting for All Sessions to Expire Is Not Always Practical

Session TTLs can span tens of minutes or hours while deployment windows are tight. If users must shift without re-login, design replication/stores or session migration. Otherwise, document the user impact.

### 20.2. Autoscaling / Scale-In

An autoscaler may terminate a node holding many sticky sessions. With local-only storage, scale-in triggers mass logouts. Configure termination/drain hooks, affinity migration strategies, and session-loss metrics.

## 21. Unplanned Failover: What Happens?

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Load balancer
    participant A as Tomcat A
    participant S as Session backup/store
    participant B as Tomcat B
    C->>L: Request + route A cookie
    L->>A: Route to A
    A->>S: Replicate/update session
    Note over A: Crash or network failure
    C->>L: New request + old cookie
    L->>B: Route to healthy backend
    B->>S: Retrieve session
    alt Compatible session available
        B-->>C: Response preserving state
    else Missing or stale state
        B-->>C: New session / login or error
    end
~~~

Exact behavior depends on when the LB marks A unhealthy, whether retries happen, and whether session replication arrived in time.

### 21.1. In-Flight Requests Do Not "Teleport" to Another Node

If A dies mid-order POST, JVM B does not resume A's stack frames. The client/LB may issue a **new request**, causing duplicate side effects without idempotency.

Required safeguards:

- Idempotency keys for orders/payments.
- Database transactions and commit verification.
- Timeouts, retry classification, and backoff.
- Never auto-retry unsafe POST/PUT requests once the body may have been processed.
- Inspect outcomes before replaying.

`HttpSession` replication is not database transaction replication.

## 22. Route Rebinding After Node Switch

If a cookie still reads `JSESSIONID=opaque.nodeA` after A died and B took over, subsequent requests may keep targeting route A unless the route suffix updates.

Tomcat provides `org.apache.catalina.ha.session.JvmRouteBinderValve` to help rewrite the route in certain Tomcat Cluster setups when a session is served by a new node.

Model:

~~~text
Before: session=opaque.nodeA; node A active
Failover: B receives state from replication/store
After:  session route may change to nodeB
        so future requests remain sticky to B
~~~

**Never assume the Valve is present automatically** or works with every Session Manager/LB. Configure its scope properly and test real cookie/route updates. With HAProxy's own route cookie, route updates are handled by HAProxy rather than `JvmRouteBinderValve`.

## 23. Consistency and Races During Failover

Scenarios to test:

| Scenario | Risk |
|---|---|
| A updates cart then dies immediately | Final update not yet replicated |
| Two requests in same session hit A/B | Lost update/conflict |
| A and B run differing class versions | Incompatible deserialization |
| Replication link partitioned | B holds stale session while A remains healthy |
| Backup also dies | No surviving session copy |
| External store eviction | Session lost while JVMs stay healthy |
| CSRF/auth metadata in local cache | Session ID present yet login flow breaks |

Never treat Tomcat in-memory replication as a strong consensus/quorum system. Where strict consistency/durability is required, put transactions/business state in a durable store with fitting semantics.

## 24. Session and Affinity Cookie Security

~~~http
Set-Cookie: JSESSIONID=REDACTED; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

Verify:

- Public URL/Context path matches cookie `Path`.
- Minimum Domain scope.
- `Secure` on HTTPS public origins.
- `HttpOnly` on session cookies not read by JS.
- `SameSite` fits auth/SSO cross-site flows.
- Session ID rotation against fixation.
- Route suffixes/cookies never used as authentication.
- Never log raw session IDs, Cookies, or bearer tokens.
- Trusted proxy forwarded host/scheme; never trust raw headers from Internet clients.

An attacker can forge `SRV=nodeB` to pick a backend; authorization must always be enforced by the application, never inferred from routes.

## 25. N-1 Capacity and Post-Failover Headroom

Suppose a 4-node Tomcat cluster has each node **measured** at 250 goodput RPS within SLO, and peak traffic is 600 RPS:

~~~text
Normal:
  600 / 4 = 150 RPS/node

One node down:
  600 / 3 = 200 RPS/node

Measured per-node capacity: 250 RPS
After failover utilization vs measured limit: 200/250 = 80%
Approximate remaining headroom: 20%
~~~

This is an illustrative calculation; in practice, sticky session skew, cold caches, GC/replication overhead, DB pools, and shared dependencies can reduce total capacity below simple linear addition.

### 25.1. DB Connection Budget

Four nodes, each with a JDBC pool `maxTotal=20`: 80-connection configured ceiling. If a rollout spins up two parallel instances, the ceiling can reach 120. The database must also reserve connections for admin, workers, other apps, and lingering sockets after network failures.

Never size capacity solely on Servlet thread pools.

## 26. Session Storage and Replication Costs

Larger sessions increase CPU, heap, and network replication costs.

Example:

~~~text
10,000 active sessions
200 KiB serialized payload per session
=> 2,000,000 KiB ~ 1.91 GiB payload / full copy

Three copies:
  ~5.72 GiB raw serialized payload
  excluding object overhead, transport, GC allocations.
~~~

Numbers are illustrative only. With `DeltaManager`, multiple nodes holding replicas raises overhead noticeably. With `BackupManager`, watch placement. With shared stores, costs shift to read/write bandwidth, networking, and durability.

### 26.1. Optimizing Session Size

- Store IDs, flags, and small DTOs rather than full reports/binaries.
- Never store JDBC Connections, streams, requests, or executors.
- Configure proper TTLs and max sizes.
- Track average/max serialized bytes and write frequency.
- Move critical cart/order state to durable storage.
- Test realistic traffic with session creation/updates/expiry, not just read-only GETs.

## 27. Network Partitions and Failure Domains

A node may still return readiness 200 while cut off from its cluster replication partner.

Distinguish:

- Client ↔ ingress failure.
- Ingress ↔ Tomcat failure.
- Tomcat A ↔ Tomcat B replication link failure.
- Tomcat ↔ external store failure.
- Tomcat ↔ database failure.
- Simultaneous loss of an AZ/node group.

If primary and backup sit on the same host/AZ, one shared failure domain can wipe out both copies. Multi-AZ setups must evaluate network latency, security rules, bandwidth, and consistency.

Never assume `SimpleTcpCluster` automatically includes quorum, split-brain protection, or zero RPO.

## 28. Rolling Version Compatibility

When deploying WAR v2 while v1 still serves:

- Sticky users may still reside on v1.
- Newer nodes may run v2.
- If a v1 node dies, v2 must understand v1's serialized sessions.
- DTO/class schemas, signing keys, and framework security state must stay compatible.
- Shared DB schemas must support both versions during the rollout.

Tomcat parallel deployment with `shop##v1.war` and `shop##v2.war` operates at a different layer from multi-JVM routing. Do not confuse WAR version suffixes with `Engine.jvmRoute`.

### 28.1. Avoiding Incompatibility on Failover

- Version session data/DTOs thoughtfully.
- Avoid storing old library objects that are brittle to deserialize.
- Test login, CSRF, carts, and callbacks across v1→v2.
- Have a rollback plan if the new version fails to read old state.
- Do not drop old schema elements until every old version has finished draining.

## 29. WebSocket and Long-Lived Connections

An upgraded WebSocket connection normally stays pinned to one backend until closed.

When that node dies:

1. The old TCP/WebSocket connection drops.
2. The client reconnects with a backoff policy.
3. The new connection may land on a different node.
4. Session/auth and subscription state must be restored if required by the app.
5. No session replication can move an **open socket** to another JVM.

Similarly, long-polling, async Servlet requests, and background jobs need separate retry/idempotency/job-state mechanisms. Stickiness only affects routing for new connections.

## 30. Metrics to Verify Real HA

| Source | Metric / Event | Meaning |
|---|---|---|
| LB | Requests per backend, route changes | Is affinity distributing evenly? |
| LB | Healthy/unhealthy transitions | Detection time and flapping |
| Session Manager | Active sessions, creations, invalidations | Session churn |
| Cluster | Membership, replication failures/lag | Did state reach other nodes? |
| Shared store | Latency, errors, evictions/TTL | Store health and session continuity |
| Security | Login/CSRF failures | Is auth state preserved? |
| Tomcat | CPU, busy workers, p95/p99, GC | N-1 performance |
| JDBC | Active/idle/waiters | DB pool saturation |
| Client | Timeouts/retries/reconnects | User impact |
| Deploy | Context/version, readiness, drain | Rollout consistency |

Never assume Tomcat automatically exposes a metric named `replication_healthy` in every setup; build dashboards from real metrics provided by the Session Manager/JMX/exporters.

Logs should include node IDs, request IDs, a `session_present` flag, and failover event categories—**never real `JSESSIONID` values**.

## 31. Lab Servlet to Verify Session Continuity

Use this endpoint only in lab/staging. It prints a random marker **that is not a session credential**, along with the node ID, without printing session IDs or cookies.

~~~java
package com.example.shop.lab;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;
import java.util.UUID;

@WebServlet("/lab/affinity")
public final class AffinityProbeServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {

        HttpSession session = request.getSession(true);

        String marker =
            (String) session.getAttribute("lab.marker");

        if (marker == null) {
            marker = UUID.randomUUID().toString();
            session.setAttribute("lab.marker", marker);
        }

        String node = System.getenv()
            .getOrDefault("NODE_ID", "unknown");

        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain;charset=UTF-8");

        response.getWriter().println("node=" + node);
        response.getWriter().println("marker=" + marker);
        response.getWriter().println(
            "context=" + request.getContextPath());
    }
}
~~~

If testing replication, confirm `lab.marker` replicates and the new node holds the matching class. Restrict network/ACL access to this endpoint and never deploy it to public production.

## 32. Lab Exercise: Stickiness and Hard Failover

**Goal:** compare sticky-only vs. sticky + session continuity; measure not only HTTP 200 but also marker/auth state preservation.

### Step 1 — Preparation

- Two Tomcat 10.1 nodes A/B running the same WAR under `/shop`.
- `NODE_ID=nodeA` / `NODE_ID=nodeB` in their respective environments.
- Apache httpd or HAProxy load balancer.
- `/shop/health/ready` returning 200 when ready to serve.
- `/shop/lab/affinity` as in Section 31.
- Per-node test metrics/logs, synthetic data, permission to kill/restart.

### Step 2 — Verify Stickiness While Healthy

~~~bash
# Cookie jar holds the lab session credential.
umask 077
JAR="$(mktemp)"

curl --silent --show-error -c "$JAR" -b "$JAR" \
  https://shop-staging.example.test/shop/lab/affinity

curl --silent --show-error -c "$JAR" -b "$JAR" \
  https://shop-staging.example.test/shop/lab/affinity
~~~

Expect the same node and same marker. If they differ, check `Set-Cookie`, `Path`, `jvmRoute`/LB cookie, route config, and readiness.

**Never print, upload, or paste the cookie jar into tickets.**

### Step 3 — Failover Without Replication

In the lab with session sharing off, generate a marker on A, then stop A cleanly to simulate an unplanned failure. The next request may reach B, but the marker changes or the app demands login. This is the expected behavior of sticky-only setups.

### Step 4 — Enable a Continuity Strategy

Configure **one** documented mechanism:

- Tomcat Cluster with `DeltaManager` or `BackupManager`, `<distributable/>` app, and serializable attributes; or
- External session store with a supported provider/framework.

Verify state genuinely flows through replication/store rather than checking only the health endpoint.

### Step 5 — Repeat Failover

1. Client creates a marker on A.
2. Call an endpoint writing/updating a session attribute in the lab.
3. Confirm replication/write according to semantics.
4. Kill A in the authorized environment.
5. Re-call through the LB using the **same cookie jar**.
6. Verify B handles the request and preserves the marker/state.
7. Verify routing metadata rebinds if required.
8. Call multiple times to ensure requests do not return to the dead route.
9. Test login, logout, CSRF, SSO, and cart state.
10. Measure actual RTO/RPO and p99/errors.

### Step 6 — Test the Lost-Update Window

Try killing A immediately after a session update response in the lab. If the last update did not reach B, the marker/field may be stale. Record the observed RPO rather than claiming zero loss.

### Step 7 — Planned Drain and N-1

Compare graceful draining against hard kills. Under approved load, verify B has adequate CPU, Servlet threads, JDBC connections, and no unbounded queue growth.

### Step 8 — Lab Cleanup

~~~bash
rm -f "$JAR"
~~~

Remove diagnostic endpoints, test accounts, and temporary artifacts per policy. Never retain real session credentials.

## 33. Failover Acceptance Matrix

| Scenario | PASS Criterion |
|---|---|
| Healthy nodes, sticky | Same session routes to one node per policy |
| Client without cookie | Picks node normally and creates valid session |
| Cookie points to dead node | LB picks healthy node within detection window |
| No replication | Session loss matches expected behavior |
| With replication/store | New node reads valid marker/auth attributes |
| Route cookie needs rebind | Subsequent requests do not return to dead node |
| Update right before crash | RPO measured, not guessed |
| Authentication/CSRF | No unexpected state/deserialization errors |
| WAR v1 to v2 | Session schema/config compatible or clear fallback |
| Lost cluster replication link | Detection/degraded behavior observed |
| Lost shared store | Service behaves per availability policy |
| Interrupted POST request | Idempotency and transactions prevent duplicates |
| N-1 peak | Goodput/p99/errors within target |
| WebSocket disconnect | Client reconnects and restores subscription state |
| Planned drain | In-flight requests and state handled cleanly |
| Node recovery | No route loops or health flapping |

## 34. Common Troubleshooting

| Symptom | Hypothesis | Investigation Path |
|---|---|---|
| Users logged out randomly | Not sticky or cookie not sent | LB route, browser cookie Path/Domain |
| Killing node causes logout | Local-only sessions | Cluster manager/store config |
| Some users lose state | Replication lag/serialization/TTL | Logs, state update timeline |
| `JSESSIONID` has `.nodeA` yet hits B while A is healthy | Route mismatch/health fallback | `BalancerMember` route, `Engine` `jvmRoute` |
| Login loop after proxy change | Wrong scheme/Host/cookie scope | `RemoteIpValve`, `Set-Cookie`, and `Location` |
| Health 200, failover loses sessions | Replication channel/store failure | Membership, replication metrics |
| `NotSerializableException` | Faulty session attribute graph | Serialization tests |
| `ClassNotFoundException` | Incompatible WAR versions | Class/library deployments |
| p99 spikes after A fails | N-1 capacity, DB pool waits | CPU, GC, JDBC waiters |
| POST fails after node failure | In-flight request lost or duplicate retry | Transaction/idempotency logs |
| Severe sticky load skew | Source-IP NAT or hot sessions | Per-node route distribution |
| Requests keep hitting draining node | LB session affinity rules | Drain policy, route cookie updates |
| Node A returning causes route flapping | Cookie rebind or health thresholds | LB health/retries and cookies |

Never log raw cookies or serialized sessions onto dashboards. Use request IDs, node IDs, and sanitized event categories.

## 35. Production Runbook

### Before an Incident

1. Map out LB, nodes, session replication/store, and failure domains.
2. Document SLOs, session RTO/RPO, and acceptable logout tolerance.
3. Verify affinity route labels and cookie policies.
4. Check cluster membership/store health.
5. Test N-1 under production-equivalent workloads.
6. Prepare draining, canary/rollback, and alerts.
7. Verify idempotency on critical writes.

### When a Node Goes Unhealthy

1. Record timestamp, node, Context, and release.
2. Verify the LB has removed the unhealthy backend from routing.
3. Check remaining nodes and DB/store capacity.
4. Monitor session continuity, login/CSRF errors, retries, and p99.
5. Identify replication/store lag or state loss.
6. Apply degraded UX / re-login per contract if sessions cannot be preserved.
7. Never blindly retry unsafe payments/orders.
8. Update the incident timeline with metrics without exposing session IDs.

### Recovery

1. Fix the failure at the node/network/store layer.
2. Verify readiness, replication membership, and session availability.
3. Reintroduce the node via rollout/canary controls.
4. Observe route changes, p99, errors, and session churn.
5. Run synthetic continuity tests and verify actual RTO/RPO.
6. Document root cause, strengthen regression tests, and close the incident.

## 36. Production Checklist

### Affinity

- [ ] Clear justification for whether stickiness is needed.
- [ ] Single primary routing strategy with no conflicting configs.
- [ ] Tomcat `jvmRoute` matches balancer routes if suffix routing is used.
- [ ] Each node's route ID is unique and stable across deployments.
- [ ] Cookie `Path/Domain/Secure/HttpOnly/SameSite` configured properly.
- [ ] Session ID rotation after login does not break affinity.
- [ ] Raw `JSESSIONID` never logged and route cookies never treated as access grants.
- [ ] Policies defined for missing cookies and vanished backend routes.

### State Continuity

- [ ] Explicit knowledge of whether sessions live locally, replicated, or in an external store.
- [ ] `<distributable/>` declared only when the app supports it.
- [ ] Cluster Manager/Channel/membership configured and monitored.
- [ ] Session DTOs/attributes `Serializable` and version-compatible.
- [ ] No reliance on deep mutations unmonitored by replication.
- [ ] Authentication, CSRF, logout, and SSO tested across node switches.
- [ ] Strategy ready for route rebinding or LB cookie updates.
- [ ] Critical business transactions backed by durable state/idempotency.
- [ ] Critical session state never kept in node-local caches/files.

### Availability and Operations

- [ ] Liveness, readiness, and replication health clearly distinguished.
- [ ] LB detection/timeouts/health thresholds aligned with RTO.
- [ ] Shared store monitored for HA/TTL/eviction.
- [ ] Primary and backup never co-located in an unacceptable shared failure domain.
- [ ] Planned drain and scale-in session migration policies in place.
- [ ] N-1 workload tests include DB, CPU, Servlet workers, p99, and replication cost.
- [ ] Failover tests include hard kills and network partitions.
- [ ] RTO/RPO **measured**, never assumed to be 0.
- [ ] Metrics track session continuity and login errors post-failover.
- [ ] Runbooks, canary, rollback, and owner escalation documented.

## 37. Expected Learning Outcomes

Learners will be able to:

1. Explain why sticky sessions, replication, shared stores, and availability are distinct layers.
2. Trial-configure `Engine.jvmRoute` and Apache `mod_proxy_balancer` route suffixes.
3. Use HAProxy route cookies and explain source-IP affinity limitations.
4. Demonstrate that sticky-only setups still lose sessions when a backend dies.
5. Compare `DeltaManager`, `BackupManager`, and external session stores by cost/consistency.
6. Understand `<distributable/>`, `Serializable` attributes, and session version compatibility.
7. Identify auth/CSRF/cookie requirements for failover.
8. Distinguish LB health from replication subsystem health.
9. Design planned drains, unplanned failovers, and route rebinding.
10. Define and measure RTO/RPO, including last-update loss scenarios.
11. Calculate N-1 capacity and session replication costs.
12. Run a lab preserving cookies, killing a node, and verifying marker/auth state.
13. Write production runbooks and checklists for stateful Tomcat clusters.

**Conclusion:** Successful failover is more than shifting an HTTP request from Tomcat A to B. It requires the new node to hold the needed state, maintain authentication and application-version compatibility, carry enough serving capacity, protect critical transactions, and meet RTO/RPO targets proven through testing.

## References

- [Apache Tomcat 10.1 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html): implementing clusters and session replication.
- [Apache Tomcat 10.1 — Cluster Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster.html): `SimpleTcpCluster`, `Channel`, and components.
- [Apache Tomcat 10.1 — Cluster Manager Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-manager.html): `DeltaManager`, `BackupManager`.
- [Apache Tomcat 10.1 — Engine Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/engine.html): `jvmRoute`.
- [Apache Tomcat 10.1 — Manager Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html): local session managers/persistence.
- [Apache Tomcat 10.1 — Valve Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): container Valves and proxy awareness.
- [Apache HTTP Server 2.4 — mod_proxy_balancer](https://httpd.apache.org/docs/2.4/mod/mod_proxy_balancer.html): sticky routing and route labels.
- [Apache HTTP Server 2.4 — mod_proxy](https://httpd.apache.org/docs/2.4/mod/mod_proxy.html): balancer members, `ProxyPass`.
- [HAProxy Configuration Manual](https://www.haproxy.org/download/2.8/doc/configuration.txt): cookie persistence and health checks.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): `HttpSession`, `distributable`, and lifecycle.
