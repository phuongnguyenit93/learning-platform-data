# Storing Sessions Outside the Container and Trade-Offs

## 1. Goal and Context

Apache Tomcat is a servlet container that deploys Java applications as WARs. When code calls `HttpServletRequest.getSession()`, the container provides an `HttpSession` with an identifier and attributes holding user-related state. In a default setup, active sessions reside in the memory of the Tomcat instance that created them. If the load balancer routes a request to another node, or the original node dies, that state is not automatically available there.

Within the **Clustering and Availability** chapter, this lesson focuses on **placing shared session state in a storage system external to the container (an external session store)**—typically Redis or a datastore with similar properties—while examining trade-offs against local sessions, sticky sessions, session replication, and Tomcat's built-in persistence features.

This is more than configuring Redis. Moving sessions out of process alters trust boundaries, per-request cost, fault tolerance, concurrency consistency, data lifecycles, multi-WAR rolling deployments, and production operations. An architecture earns the label "highly available" only after verifying both **Tomcat failure** and **session store failure**.

After this lesson, you will be able to:

- Distinguish the `HttpSession` API, session cookies, authenticated sessions, session managers, and backing state stores.
- Compare local sessions, load-balancer affinity, Tomcat `DeltaManager`/`BackupManager`, `PersistentManager` with Stores, and external Redis/database solutions.
- Explain how switching from node A to node B works with off-node sessions, and what does **not** recover automatically.
- Identify differences among Tomcat-native Managers, third-party Managers, and Spring Session via Servlet Filters.
- Design key namespaces, session IDs, idle expiration, absolute lifetimes, and logout/revocation.
- Understand serialization, class evolution, classloaders, and risks during multi-WAR rolling deployments.
- Analyze lost updates, concurrent requests, read-after-write, cache coherence, failover data loss, and split brain.
- Evaluate latency, throughput, memory/network budgets, connection pools, cost, and SLOs once the session store sits on every request's path.
- Protect session IDs, cookies, Redis/database credentials, TLS, ACLs, and sensitive session data.
- Build migration, canary, fault-injection, failover testing, and recovery runbook plans.

Examples target **Tomcat 10.1, Jakarta Servlet 6.0, Java 17/21**. Several examples use Spring Session Data Redis per official documentation; this is an **add-on library/framework**, not a built-in Tomcat Redis session feature. All hosts, accounts, pool sizes, and TTLs are illustrative values to tune for real workloads.

## 2. Distinguish Cookies, `HttpSession`, and Login Sessions

Common architecture flow:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant L as Load balancer
    participant T as Tomcat A
    participant S as Session store
    B->>L: HTTP POST /login
    L->>T: Forward request
    T->>S: Create session record via external store
    S-->>T: Acknowledged by backend
    T-->>B: Set-Cookie: SESSION_ID=opaque-value
    B->>L: GET /orders + Cookie
    L->>T: Forward cookie
    T->>S: Read session by ID
    S-->>T: Attributes + expiry
    T-->>B: Response
~~~

### 2.1. The Session ID Is Not the Session Contents

Typically the browser holds **a cookie containing a server-generated session identifier**, while attributes and actual data live server-side. Do not confuse this with stateless token models where claims travel inside a client-held signed token.

Cookies like `JSESSIONID` in native Tomcat act as **bearer credentials**: anyone holding a valid value can impersonate the session under matching conditions. Whether sessions reside in RAM or Redis, protect cookies with HTTPS/WSS as appropriate, `Secure`, `HttpOnly`, `SameSite`, and CSRF/XSS defenses.

### 2.2. `HttpSession` Does Not Equal Authentication

An `HttpSession` can exist **before a user logs in** (e.g., storing a UI preference). Conversely, an authenticated session can expire or be revoked earlier than the HTTP session. Moreover, a webapp can use bearer tokens without ever calling `getSession()`.

Therefore:

- `HttpSession.setMaxInactiveInterval` governs session inactivity via the Servlet API.
- Authentication timeouts, disabled accounts, password resets, or token revocations require separate policies.
- Redis TTLs do not automatically prove cached app permissions or open WebSockets were revoked.
- Updating user records in a database does not automatically refresh a user-profile object cached inside a session.

### 2.3. Distinguish Sessions from Caches

Sessions hold client-bound state (auth state, CSRF tokens, temporary workflow selections). Caches hold data reconstructible from a source of truth, often shared by key and safely evictable without breaking correctness. Redis handles both, yet **flushing a cache** is usually tolerable whereas **dropping sessions** forces thousands of users to re-authenticate.

Never apply identical eviction policies, TTLs, namespaces, backups, or quotas to sessions and best-effort caches merely because both sit in Redis.

## 3. Why Do Local Sessions Struggle Across Multiple Nodes?

Consider two Tomcat nodes A and B behind a load balancer:

~~~mermaid
flowchart TB
    U["User + JSESSIONID"]
    L["Load balancer"]
    A["Tomcat A: session S in RAM"]
    B["Tomcat B: lacks S"]
    U --> L
    L --> A
    L --> B
~~~

When the first request hits A, A creates session S. If the next request hits B, B lacks S's attributes unless sharing, replication, persistence, or another strategy bridges them.

### 3.1. Sticky Sessions (Session Affinity)

Load balancers use affinity cookies or route suffixes to try sending a client's requests back to the same node. In Tomcat, `Engine.jvmRoute` tags session IDs for certain cluster routing modes. Stickiness also depends on the LB (`mod_jk`, `mod_proxy_balancer`, Ingress, cloud LB)—flipping one Tomcat flag isn't enough.

Pros: simple, low latency without network state reads. Cons:

- If node A dies, RAM sessions vanish without replication/persistence.
- Draining nodes for deployment forces users to start new sessions.
- Heavy sticky clients skew load across nodes.
- Affinity depends on cookies/routes/health checks and is never absolute.

**Sticky sessions are neither session replication nor an external session store.** They are strictly a routing policy.

### 3.2. When Are Local Sessions Still Reasonable?

A single-node internal tool, or an app where re-logging in after a restart is acceptable, may not need an external store. The operational cost of a Redis cluster, serialization, and network I/O can outweigh the benefit.

Never assume "Redis is always better." Define acceptable session loss, concurrent user counts, traffic patterns, network latency, security requirements, and operational budgets first.

## 4. Session Management Strategies: Do Not Lump Everything Under "External Session"

| Strategy | Where State Primarily Lives | Failover When Tomcat A Dies? | Notable Trade-Offs |
|---|---|---|---|
| Default `StandardManager` | Each Context's RAM | Not guaranteed; shutdown persistence won't save crashes | Simple, fast, node-bound |
| Sticky + local | Target node's RAM | Usually lost on node death | Minimal network I/O; affinity-dependent |
| Tomcat `DeltaManager` | Node RAM; replicated to all members | Recoverable if replicated in time | Network/serialization cost scales with nodes |
| Tomcat `BackupManager` | Primary RAM + one backup | Recoverable if backup received state | Less fan-out; membership/backup-dependent |
| `PersistentManager` + `FileStore` | RAM + file store for swap/persistence | Depends on store design, timing, config | Disk I/O, file lifecycles; not a cache-coherent cluster manager |
| `PersistentManager` + `DataSourceStore` | RAM + DB table via `DataSource` | Recoverable per persistence mechanics; not strong consistency by default | Serialization, DB load, swap model |
| External session via Redis/DB | Canonical state usually in shared store | Node B loads session if store and record survive | Every request depends on store latency/cost/consistency |
| Stateless signed tokens | Claims client-side; little/no server state | Easy node switching with synced verification keys | Logout/revocation, token exposure, freshness |

"Recoverable" **does not** mean `RPO=0`/`RTO=0`. Outcomes depend on backend ACKs, replication/flush timing, failure of the store node itself, TTLs, and auth/session APIs.

### 4.1. Tomcat `DeltaManager` and `BackupManager` Are Replication

Tomcat's Clustering/Session Replication How-To describes:

- `DeltaManager` replicates session deltas to all members; suits small clusters, while network traffic scales with node count.
- `BackupManager` replicates only to one backup node in a primary-secondary model.
- With `SimpleTcpCluster`, replication runs at request completion via `ReplicationValve`, depending on config and version.
- Replicated apps typically declare `<distributable/>` in `web.xml` and ensure session attributes are serializable.

Here, state still resides **inside peer Tomcat JVMs**, not an off-node Redis repository. Never mistake `SimpleTcpCluster` for apps using an external store.

### 4.2. `StandardManager` Restart Persistence Is Not HA

Tomcat `StandardManager` can serialize sessions during normal shutdowns or reloads per `Manager`/`pathname` settings. This **does not protect against `SIGKILL`**, power loss, or abrupt container eviction, nor does it turn separate nodes into a distributed session service.

If arbitrary node failover is required, never cite local save/reload as HA proof. Run real crash tests, not just clean shutdowns.

### 4.3. What Is `PersistentManager` with a `Store`?

Tomcat 10.1 includes `PersistentManager` to swap idle sessions out to a `Store` and persist sessions periodically/on lifecycle events. `FileStore` saves one file per session; `DataSourceStore` uses a database table via a `DataSource`. This is Tomcat's native **session persistence/swapping** feature—not Redis integration.

While Tomcat cluster docs list persistence alongside shared filesystems/databases, **never infer** that multiple nodes automatically get coherent concurrent session access: examine swap/save timing, concurrent access, session ownership, serialization, and exact Manager behavior.

One critical detail in Tomcat 10.1 Manager docs: `PersistentManager` requires a nested `Store` and session activity tracking enabled via `sessionActivityCheck` or its corresponding system property to function properly. Never copy old `PersistentManager` configs while ignoring that warning.

## 5. External Session Store Architecture

~~~mermaid
flowchart LR
    U["Browser"]
    L["LB / Ingress"]
    A["Tomcat A + WAR"]
    B["Tomcat B + WAR"]
    S[("Shared session store\nRedis or DB")]
    U --> L
    L --> A
    L --> B
    A <-->|"Read/write session"| S
    B <-->|"Read/write session"| S
~~~

Moving to a shared store lets A and B skip replicating session blobs via Tomcat Tribes. Both nodes resolve the browser's session ID provided they share:

1. A compatible repository/Manager integration.
2. Matching key namespaces and session schemas.
3. The ability to deserialize/read attributes written by another node/version.
4. Consistent cookie name/path/domain and signing/key rules.
5. Network reachability to the store with valid credentials/ACLs.
6. A live, un-expired, un-evicted, committed/replicated record in the store.

### 5.1. Simple Read/Write Flow

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant L as LB
    participant A as Tomcat A
    participant R as Shared Redis
    participant T as Tomcat B
    B->>L: Request 1 + session cookie
    L->>A: Route A
    A->>R: GET session S
    R-->>A: Attributes/version
    A->>A: Process request, update cart
    A->>R: Save S (when/as repository configures)
    A-->>B: Response
    Note over A,T: Node A dies after save succeeds
    B->>L: Request 2 + same cookie
    L->>T: Route B
    T->>R: GET session S
    R-->>T: Latest attributes held by store
    T-->>B: Continue session
~~~

If A dies **before saving** (or writes to a Redis primary that fails over before replicating), B reads stale state or finds no session. This improves failover survivability without guaranteeing zero update loss on every mutation.

### 5.2. "Outside the Container" Means Decoupled Lifecycle, Not Necessarily Separate Hardware

A Redis process co-located on Tomcat's host is technically outside the JVM, yet **fails to eliminate single-host failure domains**. For node fault tolerance, deploy the store across independent failure domains (clusters, replicated services, managed HA) and test its failover too.

Likewise, reusing an existing business SQL database as a session store saves infrastructure yet injects session read/write I/O into your primary business DB, risking connection and I/O contention.

### 5.3. Separate Session Storage from Business Storage

Keep session records compact with only the data needed to identify/resume interactions. Never serialize huge entities, file uploads, multi-thousand-item carts, or full ORM object graphs into `HttpSession`. Store durable business state in a dedicated database and keep minimal IDs/references in sessions.

## 6. Three Integration Layers for External Sessions in the Tomcat Ecosystem

Three technically distinct approaches exist:

**A. Context-level Tomcat `Manager`.** A class implementing `org.apache.catalina.Manager` controls how the container creates, stores, looks up, and expires sessions. Tomcat ships `StandardManager`, `PersistentManager`, and cluster managers. Third-party vendors offer Redis/DB Managers, though you must verify support for your exact Tomcat 10.1 / Jakarta Servlet 6 version, classloaders, and lifecycle.

**B. Servlet Filter replacing `HttpSession`.** For example, Spring Session registers `springSessionRepositoryFilter` wrapping requests/responses so `getSession`/`getAttribute`/`setAttribute` hit a `SessionRepository` backed by Spring Session Data Redis/JDBC. This is an **application-level** integration, not a native Tomcat Redis Manager.

**C. Application-managed state.** The app skips or minimizes `HttpSession`, manually reading/writing login/workflow state into a store under custom keys/tokens. Flexible, yet forces the app to build session ID lifecycles, expiration, CSRF, logout, concurrency, failure handling, and migrations itself.

### 6.1. Never Mix Competing Session Authorities

A WAR enabling Tomcat's clustering Manager alongside Spring Session Filter and a custom Redis Manager creates split ownership, cookie mismatches, inconsistent updates, and debugging nightmares.

Before deploying, assign **one source of truth for sessions** and map every responsibility:

| Responsibility | Who Executes It? |
|---|---|
| Generate/rotate session ID | Servlet container or chosen session framework |
| HTTP cookie resolution | Container or `SessionIdResolver`/Filter |
| Reading and saving attributes | Manager, `SessionRepository`, or application |
| Idle timeout/expiration | Session provider + store TTL |
| Login/logout/CSRF | Authentication framework / application |
| Session events and invalidation | Configured provider + event mechanisms |
| Failover between Tomcat nodes | Shared store / replication per architecture |
| Store durability/failover | Redis/DB HA topology, never handled by Tomcat itself |

The clearer the single source of truth, the easier concurrency control and incident triage become.

## 7. Example: Tomcat `PersistentManager` and `DataSourceStore`

The snippet below illustrates **Tomcat's persistence/swapping mechanism**, not a recommendation for a strongly consistent distributed session repository across all nodes.

Inside the WAR's Context descriptor:

~~~xml
<Context>
    <Manager className="org.apache.catalina.session.PersistentManager"
             sessionActivityCheck="true"
             maxIdleBackup="60"
             maxIdleSwap="300"
             saveOnRestart="true">
        <Store className="org.apache.catalina.session.DataSourceStore"
               dataSourceName="jdbc/SessionStore"
               localDataSource="true"
               sessionTable="tomcat_sessions"
               sessionIdCol="session_id"
               sessionAppCol="app_name"
               sessionDataCol="session_data"
               sessionValidCol="valid_session"
               sessionMaxInactiveCol="max_inactive"
               sessionLastAccessedCol="last_access" />
    </Manager>
    <Resource name="jdbc/SessionStore"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.example.internal:5432/sessiondb"
              username="svc_sessions"
              password="REPLACE_WITH_MANAGED_SECRET"
              maxTotal="20" />
</Context>
~~~

Notes:

1. This XML is a **structural example**. Pre-create the table with matching columns and database types. The data column holds binary large objects; PostgreSQL DDL differs from MySQL.
2. `localDataSource=true` instructs Tomcat to look up the `DataSource` inside this Context; `false` (default) uses a global `DataSource`. Misconfigured scope is a classic lookup/factory failure.
3. `maxIdleBackup` and `maxIdleSwap` are in seconds. Backing up after 60 seconds idle does not commit every mutation on every request.
4. `sessionActivityCheck=true` avoids swapping out active sessions mid-request per Tomcat semantics; official docs also require session activity tracking for `PersistentManager`.
5. Pool properties on `Resource` must match the active factory (Tomcat DBCP2 by default). Never hardcode real passwords in repositories.
6. Before production, verify attribute serialization/filtering, restore behavior, concurrency, table indexes, cleanup, DB permissions, crash tests, and rollbacks.

Tomcat 10.1 documentation also requires enabling one of these **JVM system properties** in startup options for `PersistentManager` to work properly:

~~~text
-Dorg.apache.catalina.session.StandardSession.ACTIVITY_CHECK=true
~~~

or `STRICT_SERVLET_COMPLIANCE=true` per docs. Setting `sessionActivityCheck=true` in XML **does not replace verifying the system property requirement** for your running Tomcat version. Add the property to process startup config and verify after boot.

### 7.1. Minimal Illustrative DDL

~~~sql
-- Illustrative PostgreSQL syntax; adapt to your actual database.
CREATE TABLE tomcat_sessions (
    session_id     VARCHAR(100) PRIMARY KEY,
    valid_session  CHAR(1) NOT NULL,
    max_inactive   INTEGER NOT NULL,
    last_access    BIGINT NOT NULL,
    app_name       VARCHAR(255),
    session_data   BYTEA
);
CREATE INDEX idx_tomcat_sessions_app ON tomcat_sessions(app_name);
~~~

Column names match the XML above, though you must verify DDL, indexes, permissions, and exact `DataSourceStore` version requirements. Never run unreviewed schema scripts straight onto production databases without load/restore testing.

### 7.2. `PersistentManager` Is Not Per-Request Redis Lookup

`PersistentManager` keeps active sessions in RAM, backing up when idle and swapping past thresholds. While a session sits only in node A's RAM, an abrupt kill can drop unbacked mutations.

That differs sharply from an external `SessionRepository` built to read and commit state on every HTTP request. Both use "off-RAM storage," yet differ in **write timing, caching semantics, and RPO**.

### 7.3. `FileStore` Also Has Trade-Offs

`FileStore` writes one file per session. At scale, filesystem metadata, I/O, shared-filesystem locks/latency, and cleanup hurt performance. Tomcat docs note `FileStore` fits testing better than large-scale defaults.

Never point `FileStore` at a shared filesystem across multiple nodes and assume all nodes gain synchronized active sessions. Understand exact Manager creation/swap/cache and ownership mechanics.

## 8. Spring Session Data Redis Example for a WAR App

For Spring Boot / Spring MVC apps packaged as WARs on standalone Tomcat, Spring Session Data Redis provides an **application-framework-layer** replacement for container-local `HttpSession`.

On Tomcat 10.1, pick compatible Spring Boot / Spring Framework / Spring Session versions targeting Jakarta Servlet 6—such as Spring Boot 3.x / Spring Session 3.x; **never mix** arbitrary newer dependencies across generations without checking the support matrix.

### 8.1. Dependencies and WAR Packaging

Maven snippet illustrating a project inheriting Spring Boot 3.x dependency management:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.session</groupId>
        <artifactId>spring-session-data-redis</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-tomcat</artifactId>
        <scope>provided</scope>
    </dependency>
</dependencies>
<packaging>war</packaging>
~~~

This is a **dependency excerpt**, not a full `pom.xml`: parent/BOM and WAR build plugins must be configured properly. Without Spring Boot, registering the Spring Session Filter differs; never expect Tomcat itself to read Spring Boot properties.

### 8.2. Spring Session Filter Replaces `HttpSession`

Spring Session creates a Servlet Filter named `springSessionRepositoryFilter`, wrapping servlet requests so `getSession`/`getAttribute`/`setAttribute` delegate to the configured `SessionRepository` (backed by Spring Session Data Redis/JDBC). Spring Boot auto-configures the filter when dependencies are present, or apps can configure it explicitly via annotations.

**Pick one configuration approach** rather than mixing auto-configuration with a duplicate manual filter. When configuring via annotation for Redis:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    redisNamespace = "orders:session"
)
public class SessionStorageConfiguration {
}
~~~

With Spring Boot, activating the annotation backs off `SessionRepository` auto-configuration per framework rules; ensure `RedisConnectionFactory` and dependencies are wired. With pure Boot auto-config, omit the annotation and set properties instead. Check exact property namespaces per version: Spring Session 3.5 docs use `spring.session.redis.namespace`, whereas newer 4.x guides may use `spring.session.data.redis.namespace`.

### 8.3. Illustrative Redis Endpoint Config

For Spring Boot 3.x using a Boot-managed `RedisConnectionFactory`:

~~~properties
spring.data.redis.host=redis.internal.example
spring.data.redis.port=6379

# Example application timeout; max idle governed by provider.
server.servlet.session.timeout=30m
~~~

This staging example uses an internal host only. Production needs TLS, ACLs/service identities, secret management, Redis topology (standalone/Sentinel/Cluster/managed), connect/read timeouts, and proper client pool/command timeouts. Never put real passwords or tokens here, and never assume port 6379 speaks TLS by default.

### 8.4. Servlet Code Still Uses the `HttpSession` API

~~~java
package com.example.orders;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

public final class CartServlet extends HttpServlet {
    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response) throws IOException {
        // Store minimal ID; never place entities or JDBC Connections in sessions.
        String cartId = request.getParameter("cartId");
        if (cartId == null || !cartId.matches("[A-Za-z0-9-]{1,64}")) {
            response.sendError(400);
            return;
        }

        // Verify user ownership of cartId; regex alone is insufficient.
        // Create session only after basic input validation passes.
        HttpSession session = request.getSession(true);
        session.setAttribute("cartId", cartId);
        response.setStatus(204);
    }
}
~~~

This snippet illustrates how `HttpSession` calls stay unchanged once the filter is wired. It is **not a complete auth/authz example**: verify the user actually owns `cartId` before storing or mutating the cart.

With Tomcat's native Manager, `setAttribute` mutates container sessions; once Spring Session Filter runs, the same call goes to the repository. Verify filter ordering, dispatcher types, and absence of competing session managers.

### 8.5. Cookie Recognition During Migration

Native Tomcat typically issues `JSESSIONID`; Spring Session defaults to `SESSION` unless customized. When migrating:

- Changing cookie name/path/domain can leave browsers holding two separate cookies.
- Users logged in under local sessions will be prompted to re-login until records exist in the external store.
- Merely copying the old cookie name does not magically populate external store records.
- Plan session rotation, session fixation protection, CSRF token semantics, and cookie cleanup.

Never log raw cookie values during migration testing. Log cookie names, flags, domains/paths, and auth outcomes safely.

## 9. `RedisSessionRepository`, Indexed Repositories, and Session Lifecycles

Per Spring Session Data Redis docs:

| Option | Purpose | Considerations |
|---|---|---|
| `RedisSessionRepository` | Stores and looks up sessions by ID without rich indexing | Simpler; suits standard session workflows |
| `RedisIndexedSessionRepository` | Adds indexes and event handling to query sessions by attribute/principal | Extra memory/index overhead; relies on keyspace notifications and topology |

For example, "log out all devices" needs to locate every session for a principal; an indexed repository helps, yet **never** treat indexes as the sole source of truth for authorization status.

Current docs note that `RedisIndexedSessionRepository` in certain Redis Cluster setups subscribes to events from only one node, risking missed index cleanups. Check your exact repository version, Redis topology, keyspace notification settings, and expiration behavior before relying on events for logout/revocation.

### 9.1. Events Are Not Real-Time TTL Guarantees

Redis expires keys, yet expired keyspace events do not necessarily fire at the exact millisecond an idle key lapses. Spring Session adds mechanisms to track expiration events. Even so, cleanup/notification events **must never serve as an authoritative authorization clock**.

Every session lookup must verify validity per repository policy; a delayed webhook or event must never resurrect an expired session.

### 9.2. `FlushMode`, `SaveMode`, and Mutability

Key Spring Session Redis concepts:

- `FlushMode.ON_SAVE`: writes changes when the repository saves the session, typically near response commit in web flows.
- `FlushMode.IMMEDIATE`: attempts early writes on `create`/`setAttribute`, trading more round trips and concurrency nuances.
- `SaveMode.ON_SET_ATTRIBUTE`: tracks attributes passed to `setAttribute`, rather than auto-detecting deep internal object-graph mutations.

Never assume mutating a field on an object fetched via `getAttribute` triggers persistence:

~~~java
// Risky pattern with mutable objects:
Cart cart = (Cart) session.getAttribute("cart");
cart.addItem(item);              // Repository may miss the mutation.
// Missing session.setAttribute("cart", cart).
~~~

Across repositories, either call `setAttribute` again or store immutable values so writes stay explicit. Storing `cartId` and managing carts in a separate database avoids this pitfall altogether.

### 9.3. Default Serializers and Compatibility

Spring Session Redis defaults to Java serialization for attributes; custom `RedisSerializer` beans can switch formats such as JSON. Never assume JSON eliminates security or versioning risks: JSON introduces type metadata depending on serializer, class registration quirks, and schema incompatibilities.

Redis session attributes get read by multiple Tomcat WAR versions during rolling deployments, so test class package/field/type changes **bidirectionally** across old and new WARs.

## 10. Designing Session Lifecycles: Idle Timeout, TTL, and Hard Expiry

External stores distribute expiration across multiple clocks: the browser holds cookies, Tomcat tracks `HttpSession` semantics, the repository updates `lastAccessedTime`, and Redis/DB runs TTL/cleanup sweeps.

### 10.1. Different Clocks

| Lifetime | Meaning | Where Usually Handled |
|---|---|---|
| Idle timeout | Session expires after inactivity window | Servlet `SessionRepository`/Manager |
| Storage TTL | Key/row deleted by store policy | Redis `EXPIRE` or DB cleanup |
| Cookie `Max-Age`/`Expires` | Browser stops sending or deletes cookie | Browser |
| Absolute session lifetime | Forces re-login past hard limit even if active | Authentication/application policy |
| Auth credential lifetime | Token/Principal/SSO assertion expires | Identity provider / security framework |
| CSRF token lifetime | Bound to session or separate policy | Security framework |

A live cookie with an expired store record yields no valid session. A live Redis record with revoked auth must never keep granting access just because the lookup returned data.

### 10.2. 30-Minute Idle TTL Example

~~~text
T0 = 09:00:00    Session S created, idle timeout=30 min
T1 = 09:10:00    Valid request accesses session
T2 = 09:39:00    Next request: session likely still valid
T3 = 10:20:00    No requests for > 30 min:
                 S must be treated as expired per repository policy
~~~

Timestamps are illustrative. Exactly when `lastAccessedTime` updates varies by provider and config; never treat a hypothetical timeline as a second-accurate expiration SLA.

### 10.3. Sliding Idle Timeouts Generate Write Traffic

Keeping active sessions alive requires recording access and refreshing expiration. Depending on the library, even read-only requests emit a Redis command or command batch.

During capacity planning, count **actual Redis operations per HTTP request**, bytes transferred, write amplification, and command latency—not just `setAttribute` calls.

### 10.4. Absolute Lifetimes and Long-Lived Logins

To force re-authentication after 8 hours maximum, a 30-minute idle timeout isn't enough if user clicks keep extending it. Store creation/authentication timestamps and enforce a hard expiration check in the auth layer; Tomcat `HttpSession` natively tracks only idle inactivity.

### 10.5. Expiration Races

Two concurrent requests:

~~~mermaid
sequenceDiagram
    participant A as Request A / Tomcat A
    participant R as Session repository
    participant B as Request B / Tomcat B
    A->>R: Read session S at t0
    B->>R: Session S expires / invalidated
    A->>R: Save stale S at t1
    Note over A,R: Repository must define save behavior after expiry/invalidate
~~~

An unchecked implementation can accidentally resurrect a deleted session by writing stale state back after invalidation. Use a repository with verified semantics, version/tombstone checks, or atomic updates matching your threat model—never expect Redis `EXPIRE` alone to prevent races.

## 11. Lost Updates and Concurrent Requests: The Consistency Bottleneck

In a browser, parallel HTTP requests are normal (AJAX, `fetch`, multiple tabs, HTTP/2 multiplexing). Never assume "one user session" means **only one request modifies the session at a time**.

### 11.1. Two Nodes Overwriting Each Other

Initial session:

~~~json
{"cartCount":1,"locale":"vi"}
~~~

Sequence:

~~~mermaid
sequenceDiagram
    participant A as Tomcat A
    participant R as Shared session store
    participant B as Tomcat B
    A->>R: READ S => cartCount=1, locale=vi
    B->>R: READ S => cartCount=1, locale=vi
    A->>A: cartCount = 2
    B->>B: locale = en
    A->>R: SAVE S => cartCount=2, locale=vi
    B->>R: SAVE S => cartCount=1, locale=en
    Note over R: cartCount=2 may be lost if overwriting full record
~~~

If the repository writes back the entire snapshot via last-write-wins, A's edit vanishes. If it writes only dirty attributes, modifying **two distinct attributes** avoids that collision—yet still fails if both edit the same attribute or mutate shared objects.

### 11.2. Consistency Models to Choose From

| Approach | Pros | Cons |
|---|---|---|
| Last-write-wins | Simple, fast | Lost updates under races |
| Per-attribute delta writes | Cuts conflicts across unrelated attributes | Still races on the same attribute |
| Optimistic locking / version / CAS | Detects conflicts | Requires retries/merges and HTTP handling |
| Atomic increment/set ops | Exact for counters/sets in store | Requires type-specific design |
| Per-session distributed lock | Serializes writers | Lock contention, TTL leases, orphan locks, latency |
| Move mutable business state to DB | Proper transactions/indexes/consistency | Adds queries, schema, and business logic |

Not every session attribute needs serializable transactions; however, checkout, balances, permissions, bookings, and payments **must never** rely on a session `HashMap` as the primary transactional store.

### 11.3. Deep Session Attribute Mutations

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.incrementQuantity(sku);
// A repository watching setAttribute may miss that cart changed.
~~~

Use immutable cart snapshots with explicit `setAttribute`, or store carts in the database and keep only `cartId` in the session. Under high concurrency, the second approach gives far cleaner business transactions and idempotency.

### 11.4. In-Flight Requests vs. Logout

Request A reads session/auth at `t0`. Request B logs out/invalidates at `t1`. If A executes a privileged action at `t2` relying solely on the pre-logout snapshot, deleting the Redis key does not abort A's running thread.

For sensitive actions, re-check authorization at execution time using an authoritative revocation/policy source rather than treating a stale session snapshot as permanent proof.

### 11.5. Session Stores Do Not Form Distributed Transactions with Business DBs

Order placement example:

~~~text
1. Application sets session.cartStatus = "paid"
2. Application writes payment to database
3. One commits, the other fails
~~~

Saving a session in Redis and writing an order in SQL do not form an atomic two-system transaction. Use DB transactions/outboxes/idempotency and authoritative business state rather than tracking payment correctness in session attributes.

## 12. Failover Benefits and Data-Loss Windows

Losing a Tomcat node no longer wipes sessions when a shared repository exists. Still, real session availability depends on **app nodes, networking, store primary, replicas, and write acknowledgments**.

### 12.1. Distinguishing RTO and RPO

- **RTO (Recovery Time Objective):** how long until service resumes after an outage.
- **RPO (Recovery Point Objective):** maximum tolerable loss of recent data/updates.

Example: Tomcat A dies, the LB routes to B within seconds (short RTO). If the Redis primary ACKed a write before dying and the promoted replica missed that write, the last cart/session edit vanishes (non-zero RPO).

### 12.2. Redis Replication Is Asynchronous by Default

Standard Redis replication is asynchronous. Per Redis documentation, even `WAIT` only narrows the window of losing acknowledged writes—it does not turn Redis into a strictly strongly consistent system across all failovers.

Therefore:

- Never promise "Redis Cluster guarantees zero session updates can ever be lost."
- Run real failover tests and bound acceptable lost-update windows.
- For zero-loss state (payments, bookings), keep truth in database transactions/event logs.
- If sessions hold only ephemeral auth context and UI preferences, small RPOs may fit policy.

### 12.3. External Stores Can Become a Single Point of Failure

If both Tomcat A and B hit Redis on every request, a non-HA Redis outage breaks **both nodes**. Two Tomcats in front of one standalone Redis is not end-to-end HA.

~~~mermaid
flowchart TB
    A["Tomcat A"]
    B["Tomcat B"]
    S["Single Redis instance"]
    A --> S
    B --> S
    S --> F["Failure: every session-dependent request breaks"]
~~~

Even HA Redis experiences failover delays, network partitions, DNS/endpoint updates, and client retry storms. Measure real RTO/RPO via chaos/fault injection rather than trusting topology diagrams.

### 12.4. Multi-Region Latency and Consistency

Placing a session store in a distant region adds network RTT to every request path. Multi-region active-active writes to the same session also demand ordering, conflict resolution, and session-ID ownership.

Never replicate a Redis primary across two regions and allow concurrent active-active writes without a consistency model. With per-region repositories, define sticky routing, replication lag tolerances, conflict handling, or re-authentication on region failover.

## 13. When the Session Store Fails: Fail Closed or Degrade?

This is one of the most consequential security and availability choices.

### 13.1. Three Request Categories

| Request | Needs Session? | When Redis/DB Session Store Fails |
|---|---|---|
| Simple `/health/live` | No | Can keep returning OK while process is healthy |
| Public catalog reading public data | Possibly not | Can keep serving if decoupled from sessions |
| `/account`, `/checkout`, `/admin` | Usually needs auth/session | Never admit requests using unverified state |

Good designs isolate liveness, readiness, and sessionless public endpoints. Never blindly call `request.getSession(true)` on every request, which floods the external store and creates junk sessions.

### 13.2. Never Silently Fall Back to Local Sessions When the Store Drops

Anti-pattern:

~~~text
try:
  session = RedisSessionRepository.find(id)
catch RedisTimeout:
  session = localMap.get(id)      # Dangerous if auth was revoked on another node
~~~

Local fallback creates stale auth state, split sessions, missed logouts, and lost updates upon reconnect. Any degraded/circuit-breaker mode must be explicitly designed with strict security policies, tightly scoped non-privileged features, and short lifetimes—**never** a blanket catch-all for privileged routes.

### 13.3. HTTP Status Codes Should Reflect Failure Type

An unreachable store is an **infrastructure outage**, not proof a user's cookie/session expired. When session verification fails due to store errors, return 503 (or your API error contract) rather than falsely claiming bad passwords or wiping all cookies.

When the repository cleanly confirms the session is gone/expired, 401 or a login redirect fits UI and security contracts. Distinguish **not found** from **store unavailable**.

### 13.4. Timeout Budgets and Circuit Breakers

Example request budget:

~~~text
Proxy end-to-end timeout: 3.0 s
App expected business processing: 2.0 s
Session store connect timeout: 0.2 s (illustrative)
Session store command timeout: 0.3 s (illustrative)
Retries: bounded; never retry past the request deadline
~~~

Values are examples only. Tune timeouts from p99 latency, network RTT, Redis failover timings, and request SLOs. Letting every request hang 10 seconds when Redis drops exhausts Tomcat worker threads despite low CPU.

Never retry infinitely or stampede a recovering Redis. Use exponential backoff + jitter on reconnects, cap concurrent store calls, and add circuit breakers/bulkheads where appropriate.

## 14. Performance Cost: Trading Memory for Network I/O

### 14.1. One Session Interaction Can Trigger Multiple Network Round Trips

Local `HttpSession` reads/writes attributes in JVM RAM. Off-node storage adds:

~~~text
Incoming request
  -> Session ID resolved
  -> Query session store (network)
  -> Deserialize attributes
  -> Business logic
  -> Serialize changed data
  -> Save/update/refresh TTL (network)
  -> Response
~~~

Not every framework fires two full round trips per request; some cache within the request, batch writes, or send deltas. Measure **actual protocol commands** rather than guessing from diagrams.

### 14.2. Rough Estimation Formula

Suppose:

- `R` = session-using HTTP requests per second.
- `q` = session store operations per request.
- `s` = average bytes read/written per operation including metadata.

Then:

~~~text
Store operations/s ~ R × q
Network payload bytes/s ~ R × q × s
~~~

For example, `R=2,000` requests/s and `q=2` operations/request → ~4,000 operations/s, **before counting** logins/logouts, TTL housekeeping, replication, reconnects, and pipelined Redis commands.

Each store call also burns serialization CPU and adds tail latency. If Redis p99 spikes, Tomcat HTTP p99 spikes even with idle Tomcat CPU.

### 14.3. Sizing Session Storage Capacity

With `N=500,000` active sessions averaging 4 KiB serialized payload:

~~~text
Logical serialized payload = 500000 × 4096 bytes
                           = 2,048,000,000 bytes
                           ≈ 1.91 GiB
~~~

This is **not total Redis RAM**. Add key/hash/index overhead, allocator fragmentation, replication buffers, persistence overhead, expiry tracking, peak bursts, and client connection pool overhead. Peak-day session counts can far exceed averages.

### 14.4. Balancing Trade-Offs

| Optimization Target | Adjustment | Risk |
|---|---|---|
| Low latency | Shrink payloads, co-locate Redis, pipeline cleanly | Stale local caches, hard invalidation |
| Low storage cost | Tighter TTLs, fewer attributes, expire aggressively | Premature logouts if miscalculated |
| Fewer writes | Delta saves, on-save flush | Lose unflushed edits on crash |
| Fast read-heavy traffic | Request-scoped app caching | Cache coherence and freshness |
| High availability | Redis HA/replication/multi-zone | Failover loss windows, operational complexity |
| Stronger consistency | Versioning/CAS/transactions for critical state | Higher latency and retry contention |

Never hardcode one `maxConnections`/Redis pool size for all apps. Capacity-test session creations, read-only requests, mutation rates, login spikes, expiry storms, and failovers.

## 15. Serialization and Class Compatibility Across WAR Versions

Storing Java objects outside the container requires converting them to bytes and back, tying into Java class identity, `serialVersionUID`, library versions, custom serializers, and deserialization security.

### 15.1. Objects That Must Never Go into Sessions

- JDBC `Connection`, `DataSource`, or ORM `EntityManager`/`Session`.
- `Thread`, `ExecutorService`, `Socket`, `InputStream`, `ServletRequest`/`ServletResponse`.
- API client objects holding credentials or references to Spring `ApplicationContext`.
- Uninitialized Hibernate lazy proxies and huge entity graphs.
- Rapidly evolving model classes lacking schema compatibility.
- User principal objects holding stale secrets/privilege snapshots without re-checking.

Implementing `Serializable` does not make an object safe to store. It may still be oversized, leak secrets, or break after WAR redeploys.

### 15.2. Java Serialization and Version Risks

Suppose WAR v1 defines:

~~~java
public final class CheckoutState implements java.io.Serializable {
    private static final long serialVersionUID = 1L;
    private String currency;
    private long totalCents;
}
~~~

WAR v2 changes types, renames packages, alters `serialVersionUID`, or drops fields. Node B on v2 reading sessions written by node A on v1 can hit `InvalidClassException`, `ClassNotFoundException`, or binary-valid yet semantically broken objects.

Rolling deployment testing must cover all four paths:

~~~text
v1 WRITE -> v1 READ
v1 WRITE -> v2 READ
v2 WRITE -> v1 READ  (since v1 still serves during rollout)
v2 WRITE -> v2 READ
~~~

Never test only v1→v2. During rollback, v1 must handle state written by v2—or you need a clean session reset/migration plan.

### 15.3. Small, Versioned Schemas Beat Object Graphs

Instead of serializing an entire `Cart` entity:

~~~json
{
  "schemaVersion": 2,
  "cartId": "c-001",
  "locale": "vi",
  "authTime": 1790000000
}
~~~

Keep primitives/IDs with explicit schema versions and migration rules. This structure is illustrative—never treat `authTime` alone as authorization proof. Keep real carts in transactional databases and verify user ownership on every action.

### 15.4. JSON Does Not Eliminate Risks

Custom JSON serializers still need type allowlists/known DTOs, size caps, unknown-field handling, backward compatibility, and security reviews. Depending on the library, polymorphic type metadata for arbitrary classes opens dangerous deserialization gadgets. Never enable broad default typing just to "parse any Java object."

With Java serialization, enforce trusted byte sources, class filters, and strict library control. A Redis key writable by another compromised service is not inherently trusted just because it sits server-side.

### 15.5. Classloaders After Redeploy

Tomcat assigns each WAR Context its own classloader. Sessions serialized from WAR v1 must deserialize via compatible v2 classes after redeploy. If an external shared library holds references to an old webapp classloader, memory leaks occur.

Never put a `static` global `Map` inside a JAR in `$CATALINA_BASE/lib` to "cache sessions" across deploys: it breaks isolation and pins stale objects permanently.

## 16. Cookies, Session Fixation, and Security Governance

### 16.1. Session Cookies Are Credentials

Protect cookies carrying session IDs:

| Attribute | Purpose |
|---|---|
| `Secure` | Browser transmits cookie only over HTTPS |
| `HttpOnly` | Blocks direct JavaScript access via `document.cookie` |
| `SameSite` | Restricts cross-site cookie transmission; does not replace CSRF tokens |
| `Path` | Limits URL paths receiving the cookie |
| `Domain` | Hostname scope; keep as narrow as possible |
| `Max-Age`/`Expires` | Browser retention policy; does not replace server TTL |

Conceptual example:

~~~http
Set-Cookie: SESSION=opaque-random-value; Path=/orders; Secure; HttpOnly; SameSite=Lax
~~~

This illustrates flags only, contains **no real session ID**, and is not universal for every login flow. Cross-site SSO or iframes may require adjusting `SameSite` alongside careful CSRF and HTTPS evaluation.

### 16.2. Session Fixation After Login

When transitioning from anonymous to authenticated, rotate the session ID via your security framework or Servlet API (`HttpServletRequest.changeSessionId()` where supported). With external repositories, confirm ID rotation, old-ID deletion, and event propagation work cleanly.

Never accept client-supplied session IDs blindly; let the server/framework generate cryptographically random, unpredictable identifiers.

### 16.3. Logout and Revocation

Logout should:

1. Invalidate the session and delete/reject the record per repository semantics.
2. Clear the browser cookie matching exact name/path/domain.
3. Revoke related tokens/credentials per security architecture.
4. Disconnect or revoke privileges on active WebSockets and background tasks.
5. Handle in-flight requests holding stale session snapshots.

Never treat a 30-minute Redis key expiration as instant logout.

### 16.4. Never Leak Session IDs in Logs and Metrics

Keep session IDs out of query strings, URL paths, metric labels, trace span names, and public access logs. If incident correlation across nodes is mandatory, log an independent correlation ID or a salted one-way fingerprint per internal policy with short retention and tight ACLs.

### 16.5. Isolate Session Stores from Caches and Other Tenants

Use distinct namespaces/key prefixes per app and environment. In production, enforce separate ACLs/credentials, quotas/eviction policies, and isolated topologies; key prefixes alone **provide zero Redis-level tenant isolation** if every app shares global read/write permissions.

If one Redis hosts multiple apps, an app holding wildcard delete or `FLUSHDB` privileges can wipe another app's sessions. Never grant apps keyspace-wide wipe commands; enforce ACLs and review automation.

## 17. Securing Transport and Data in External Stores

External stores hold sensitive permissions, user profiles, workflow states, and CSRF secrets—never treat Redis as a harmless cache.

### 17.1. Networking and Authentication

- Restrict Redis/DB access to private networks, ACLs, security groups, or service meshes.
- Enforce TLS over untrusted networks; verify CAs, hostnames/certs, and credentials.
- Issue per-application service identities/ACLs; never share one admin account across WARs.
- Inject secrets via approved secret managers with rotation.
- Never expose unauthenticated Redis listeners to the Internet or open port-forwards.
- In Kubernetes, enforce `NetworkPolicy` and encrypt persistent volumes and backups per policy.

### 17.2. At-Rest Security, Backups, and Retention

Persistence snapshots/AOFs and database backups contain session attributes and credentials. Enable encryption at rest where required, enforce RBAC on backups/restores, and bound retention. An expired key in live Redis **does not erase that session from older backups immediately**.

### 17.3. Never Run Raw Redis `DEL` Carelessly in Production

Admin commands:

~~~text
FLUSHALL
FLUSHDB
KEYS *
DEL <session-key>
~~~

carry high blast radius on shared production Redis. `FLUSHALL`/`FLUSHDB` wipe unrelated data, `KEYS *` stalls large keyspaces, and deleting the wrong key logs out innocent users.

During incidents, prefer restricted tooling/`SessionRepository` APIs. When inspecting keys, use controlled `SCAN`/metrics/queries without printing session payloads or live cookies.

### 17.4. Deserialization Trust Boundaries

Redis is not inherently safe if credentials leak or another service can write to the same keys. Deserializing untrusted Java object graphs creates severe security exposure. Track CVEs, configure serializer allowlists for your library version, and never run unrestricted default deserialization on untrusted data.

## 18. Redis HA, Sentinel/Cluster, and Trade-Offs

### 18.1. Redis Deployment Topologies

| Topology | Pros | Risks / Considerations |
|---|---|---|
| Single Redis instance | Simple, easy to test | Single point of failure; outage/data loss without backups |
| Redis primary + replicas, managed failover | Recovers on primary failure | Async replication lag, promotion delay |
| Redis Sentinel | Automated failover detection/management for supported setups | Clients must be Sentinel-aware; no zero-loss guarantee |
| Redis Cluster | Sharding + failover across nodes | Hash-slot routing, client support, partition behavior, multi-key limits |
| Managed Redis service | Offloads infra operations | Cost, service limits, region quotas, provider quirks |

Do not pick Redis Cluster just for the word "cluster" if your workload doesn't need sharding and your client/repository fights hash-slot constraints. Primary+replica setups handle moderate scale well once tested against HA/RPO needs.

### 18.2. Async Replication and RPO

Redis replicates asynchronously by default. Scenario:

~~~text
09:00:00.000  Tomcat A SAVEs session S to Redis primary
09:00:00.003  Primary returns success ACK
09:00:00.005  Primary dies before replica receives write
09:00:00.xxx  Replica promotes with older version of S
~~~

Timestamps illustrate the update-loss window; not every failover loses data. `WAIT` or replica-ACK options reduce risk without creating global linearizability across all partitions/failovers.

### 18.3. Eviction Policies and Session Durability

If Redis runs as a best-effort cache evicting keys at memory limits, live sessions vanish before TTL expiry. Pick a compatible policy—such as `noeviction` to prevent silent deletion—knowing that once full, `noeviction` **rejects writes** and causes outages. No policy is free.

Set memory alarms, capacity headroom, key TTLs, and payload caps. Never just raise `maxmemory` when leaks or bloated attributes appear.

### 18.4. Keyspace Expiration Events May Not Cover Every Topology

If you rely on Redis keyspace notifications to close WebSockets or clean indexes, test event subscriptions under Sentinel/Cluster and your Spring Session version. Partitions, failovers, or consumer restarts drop events. Security enforcement needs independent verification rather than trusting event delivery alone.

### 18.5. Read Replicas and Stale Data

Never offload session reads to Redis replicas just to lighten primary load if the app needs read-after-write consistency. Replica lag can make users see pre-login or pre-logout state. Choose read consistency based on security requirements, not raw throughput.

## 19. Databases as Session Stores: Pros and Cons

Applications can store sessions in relational databases via Spring Session JDBC or compatible Managers/Stores—leveraging familiar transactions, backups, monitoring, and HA tooling.

### 19.1. When a Database Fits Reasonably

- Low-to-moderate session load needing durable, auditable state.
- Existing strong DB HA, backups, and monitoring.
- Need clearer transaction/locking semantics than a basic cache.
- Want to avoid operating a separate Redis service.

### 19.2. Significant Risks

- Per-request `SELECT`/`UPDATE` competes with core business queries.
- Row locks, index churn, expired-row cleanup, and vacuum/storage overhead.
- App DB connection pools exhausted by session traffic.
- Primary DB outages break both business data and auth sessions together.
- Fast-growing tables needing partitioning/retention/maintenance.
- Write amplification if refreshing `lastAccessedTime` on every request.

### 19.3. Tomcat `DataSourceStore` Differs from Spring Session JDBC

Tomcat `DataSourceStore` backs `PersistentManager` using serialized blobs in its own schema. Spring Session JDBC is an independent `SessionRepository` with its own tables/indexes/SQL semantics. They **cannot read each other's tables by default** and must never share a table name.

Choose your owner framework, schema, transaction guarantees, TTL cleanup, and migration plan up front. Never think pointing the same JDBC URL "switches" sessions from Tomcat Manager to Spring Session.

## 20. Do Stateless Tokens Eliminate the Need for a Session Store?

Signed JWT/PASETO or self-contained access tokens let Tomcat nodes verify claims using shared signing keys without per-request session lookups. Still, **stateless does not mean zero state anywhere**.

### 20.1. Trade-Offs vs. Server-Side Sessions

| Aspect | External Server-Side Session | Stateless Access Token |
|---|---|---|
| Verifying session state | Queries session store | Verifies signature/claims locally |
| Instant logout | Deletes/revokes record + clears caches | Needs denylist/revocation, short TTL, or server check |
| Permission changes | Updates repository and revalidates | Stale claims persist until token expires unless checked |
| Stolen token risk | Session ID abused until expiry/revocation | Token abused until expiry/revocation |
| Storing extra business state | Easy in session at a cost | Typically kept in separate DB/cache |
| Per-request network calls | Usually queries store | Not required for basic validation |
| Key management | Session ID entropy + store auth | Cryptographic signing/verifying keys and rotation |

Never switch sessions to JWTs just to "ditch Redis" if requirements demand instant revocation, all-device logout, or fresh authorization. Those still need a revocation store or short-lived tokens with stateful refresh flows.

### 20.2. Hybrid Approaches

A common architecture pairs short-lived access tokens with server-side refresh/session state, or keeps only minimal principal/session IDs in `HttpSession` while storing workflows in the database. Evaluate against your threat model and business requirements.

Never leak JWTs or session IDs in URLs, unprotected browser `localStorage`, logs, or analytics. Client-side credential storage carries distinct XSS/CSRF considerations.

## 21. Migrating from Local Sessions to an External Store

Switching backends is more than swapping a datasource; in-RAM sessions do not turn into Redis records by magic. Migrations must address **currently logged-in users**, session cookies, and rollback safety.

### 21.1. Pre-Migration Inventory

1. Where does the app use `HttpSession`? (auth, cart, locale, CSRF, wizards...)
2. Which endpoints accidentally create sessions via `getSession(true)`?
3. Which attributes store large or non-`Serializable` objects?
4. Are there custom `HttpSessionListener`/`HttpSessionAttributeListener` classes?
5. Does anything inspect Tomcat Manager directly via JMX or internal APIs?
6. Are Tomcat Cluster replication or sticky `jvmRoute` currently enabled?
7. Do all WAR versions share compatible serialization schemas and cookie contracts?
8. What is the acceptable user impact if re-login is required during cutover?

### 21.2. Choosing Between Two Cutover Approaches

**Hard cutover requiring re-login.** Simple, minimal risk of corrupting state, yet disrupts active users. Communicate ahead, schedule a maintenance window, and protect in-flight business operations.

**Conditional migration/bridge.** An adapter reads legacy sessions from the local Manager or transitional store and writes records into the shared repository. Far more complex: must guard auth, ownership, versioning, one-time migration, node sync, and session fixation.

Never hack together a script dumping raw Java serialized `HttpSession` blobs directly into Redis without mastering classloaders, security contexts, and new serializers. Design, test, and audit migrations carefully.

### 21.3. Safe Rollout Strategy

~~~mermaid
flowchart TD
    A["Inventory current cookies/attrs/Manager"]
    B["Design schema + SessionRepository contract"]
    C["Staging: 2 Tomcat nodes + HA store"]
    D["Canary app subset / compatible version"]
    E["Measure login rate, errors, latency, Redis latency"]
    F{"Criteria passed?"}
    G["Gradual rollout + drain old nodes"]
    R["Rollback or fix config before expanding"]
    A --> B --> C --> D --> E --> F
    F -->|Yes| G
    F -->|No| R
~~~

When canarying by cookie/route, trace session ownership if a client hops between old and new nodes. An old local-session node cannot read the new stack's `SESSION` cookie; a new node cannot read old `JSESSIONID`s. Never mix traffic for the same client across incompatible session schemes without an adapter or strict cohort routing.

### 21.4. Rolling WAR Deployments and Backward Compatibility

During rollout:

~~~text
Tomcat A: orders.war v1
Tomcat B: orders.war v2
Shared store: sessions read/written by both v1 and v2
~~~

Safe only while schemas/serialized classes, security contexts, and attribute names stay compatible. A one-way schema change breaks `v2→v1` rollbacks. Keep session data small, stable, and versioned. For breaking changes, use versioned namespaces and planned migration/re-auth instead of mixing incompatible blobs.

### 21.5. Can Sticky Sessions Be Removed?

For **session lookup**, a shared repository lets B read A's session, removing stickiness as a hard prerequisite for finding state. Yet workloads may keep affinity for WebSockets, local caches, heavy per-node state, or performance tuning.

Never turn off affinity without testing:

- Consecutive requests hopping nodes.
- Concurrent requests hitting both nodes.
- CSRF/authentication flows.
- Session expiration and ID regeneration.
- Node drains/restarts.
- Session mutation lost-updates.

### 21.6. Rollbacks Must Not Assume Data Stayed Untouched

When rolling back a WAR or `SessionRepository`:

- Can the old version read newly written state?
- Do cookie names and namespaces still align?
- Will users logged in on the new stack get logged out or preserved?
- Are roles and CSRF tokens safely regenerated?
- Does store schema need downgrading, or code only?

Test rollbacks in staging first. Never treat "flip DNS back to A" as a rollback plan if A cannot deserialize new sessions.

## 22. Monitoring External Sessions Across Two Tiers

Watching Tomcat `currentThreadsBusy` alone isn't enough. Collect telemetry from both **the HTTP application** and **the session repository/backend**.

### 22.1. Suggested Application Metrics

| Metric | Type | Meaning |
|---|---|---|
| `session_lookup_total{result}` | Counter | Session lookups: hit/miss/error |
| `session_lookup_duration_seconds` | Histogram | Session read latency |
| `session_save_duration_seconds` | Histogram | Session save/refresh latency |
| `session_create_total` | Counter | New sessions created |
| `session_invalidate_total{reason}` | Counter | Logout/revocation/timeout counts |
| `session_deserialization_errors_total` | Counter | Class/schema/payload errors |
| `session_store_errors_total{operation}` | Counter | Read/write/timeout/connection errors |
| `session_payload_bytes` | Histogram | Payload size distribution |
| `http_request_duration_seconds` | Histogram | End-to-end SLO including session I/O |
| `http_auth_failure_total{category}` | Counter | Separates invalid sessions from store outages |

Names are **suggestions**, not default Tomcat metrics—instrument via your framework, session library, or app code. Never put raw session IDs, user IDs, emails, cookies, Redis keys, or auth tokens in metric labels.

### 22.2. Store/Redis Metrics

- Command throughput and p50/p95/p99 latency.
- Connected clients and connection pool active/wait/reject counts.
- Memory used, `maxmemory`, fragmentation, eviction counts.
- Key counts, expired/evicted keys, keyspace size, TTL distribution.
- Replication lag, replica state, failover counts/durations.
- Timeout/error rates and network throughput.
- Persistence/AOF/RDB performance and disk utilization per topology.

If Redis shares caches alongside sessions, isolate session traffic/namespace telemetry so unrelated cache evictions or CPU spikes aren't misattributed.

### 22.3. Tomcat Metrics Still Matter

During a store outage, HTTP workers block (`WAITING`/`BLOCKED`) on Redis client futures or socket I/O. `currentThreadsBusy` and HTTP 5xx spike while Tomcat CPU stays low.

Correlate together:

~~~text
Tomcat workers busy           -> Symptom
Redis client timeout          -> Direct dependency failure
Redis primary failover event  -> Infrastructure trigger
Session lookups failed        -> Affected functionality
HTTP p99 / 503 rate           -> User impact
~~~

Never blindly bump `maxThreads` on worker saturation: if hundreds of threads stall waiting on Redis, more threads amplify pressure on the recovering store.

### 22.4. Logging and Tracing

An instrumented request trace might show:

~~~text
SERVER GET /orders
  INTERNAL authenticate-session
    CLIENT read session repository    40 ms
  INTERNAL load-cart
    CLIENT business DB query          30 ms
  INTERNAL update-session
    CLIENT write session repository   25 ms
~~~

Instrumentation depends on app/framework/agent versions. Spring Session/Redis spans do not always appear automatically; instrument repository boundaries safely without duplicate spans or leaking session IDs/payloads in span attributes.

### 22.5. Worthwhile Alerts

- Redis/session store p99 continuously exceeding latency budgets.
- Store error/read-timeout rates crossing thresholds.
- Any eviction inside namespaces/instances holding non-expendable sessions.
- Sudden session miss-rate jumps after rolling deploys/failovers.
- De/serialization exceptions spiking post-WAR update.
- Prolonged replication lag or failovers.
- Login failures spiking **concurrently** with session lookup errors.
- High busy Tomcat workers alongside rising pending Redis client requests.

Never alert merely on session creation spikes during peak hours without normalizing against request rates and expected login traffic.

## 23. Six Incident Scenarios and Trade-Offs

### 23.1. Case A: Tomcat A Dies Suddenly Yet Users Stay Logged In

**Setup:** two Tomcat WARs sharing Spring Session Redis, non-sticky LB, HA Redis.

**Flow:** user sends request to A; A saves session in Redis; A is killed; next request hits B; B fetches surviving record and resumes session.

**Verify:** were recent attributes committed; did Redis failover/TTL preserve the record; do auth keys match; do interrupted in-flight requests retry idempotently?

Takeaway: an external store solves part of **app-node failover**, yet cannot finish or return an interrupted in-flight request on A.

### 23.2. Case B: Redis Primary Drops Before Replicating

**Flow:** A saves a new `cartId`, Redis primary ACKs then dies; replica promotes without the write. B reads stale session state.

**Lesson:** store HA does not guarantee zero lost updates. Never keep payment/order confirmation truth solely in sessions; use DB transactions, idempotency, and business event logs.

### 23.3. Case C: Logout Succeeds Yet Concurrent Request Finishes Privileged Work

**Flow:** request A fetches session/auth snapshot, request B logs out and deletes the Redis key, request A keeps executing a sensitive action.

**Lesson:** invalidation does not cancel running in-flight work. Sensitive actions need execution-time authorization, idempotency, and/or revocation checks per policy.

### 23.4. Case D: Rolling Deploy Floods Logs with `InvalidClassException`

**Flow:** Tomcat v1 serialized an old class object; v2 renamed its package or broke `serialVersionUID`. Traffic hitting v2 fails deserialization.

**Lesson:** test forward/backward schemas and classloaders, use compact primitives/DTOs, version schemas, or migrate—and trim session payloads rather than serializing domain entities.

### 23.5. Case E: Redis Stays Alive Yet Tomcat p99 Spikes

**Flow:** Redis p99 climbs from single-digit ms to tens/hundreds of ms during login bursts, cross-AZ hops, or persistence stalls. Every HTTP request hitting the session store slows down.

**Lesson:** the external store sits on the critical path; run capacity/latency tests, align AZ/region co-location, trim payloads/commands, and tune connection pools. Never measure Redis health merely by `PING -> PONG`.

### 23.6. Case F: Backend Outage Mistaken for Invalid Sessions

**Flow:** Redis times out, the app catches the exception as a missing session, deletes cookies, and bounces everyone to login. When Redis recovers, a login storm crashes the system again.

**Lesson:** distinguish missing/expired records from unreachable repositories. For session-dependent endpoints, return proper infrastructure errors per contract rather than wiping auth state unproven.

## 24. Failover and Consistency Testing in Staging

### 24.1. Test Matrix

| Test | Action | Expectation to Verify |
|---|---|---|
| Node failover | Kill Tomcat A post-commit, route to B | B reads exact committed record |
| Node drain | Stop accepting new requests, finish in-flight | Zero lost logins/business state |
| Redis outage | Block Redis for a test app cohort | Auth endpoints fail closed; zero local fallback |
| Redis failover | Trigger failover in test environment | Measured RTO/RPO; clean client reconnects |
| Concurrent sessions | Two requests edit distinct attributes simultaneously | No unintended lost updates |
| Same-attribute race | Two requests edit cart count simultaneously | Conflict detection or atomic business updates |
| Idle timeout | Sit idle past TTL | Session expires; old cookie cannot re-authenticate |
| Logout/invalidation | Delete session while parallel request runs | No unchecked stale privileges |
| Rolling WAR | v1 and v2 nodes read/write together | Compatible schemas or explicit isolation |
| Store memory pressure | Shrink headroom in staging | Alerts fire; zero silent eviction if durability required |
| Client retry storm | Inject brief Redis slowness/timeouts | Rate limits / circuit breakers hold |
| WebSocket + logout | Revoke session owning active WS | WS or auth state revoked cleanly |

### 24.2. Running Non-Sticky Across Two Nodes

Illustrative test flow:

~~~text
1. Log in via Tomcat A, store cartId=C1 in HttpSession.
2. GET /cart via A: receives C1.
3. Shift routing to Tomcat B keeping the same cookie.
4. GET /cart via B: receives C1.
5. PUT /cart via B: updates to C2.
6. GET /cart via A: receives C2 after update commits.
7. Stop A, continue via B.
8. Confirm no unintended blank sessions created.
~~~

Never treat this smoke test alone as proof of consistency under concurrent requests or Redis failovers.

### 24.3. Pre-Deploy Serialization Tests

- Write session attributes from WAR v1 via the repository.
- Read with WAR v2 and verify fields and behavior.
- Write from WAR v2 and read back with WAR v1 if rollback is supported.
- Test expired records and controlled corrupted payloads.
- Never place real personal data inside serialized test fixtures.

### 24.4. Load Testing and Cost Measurement

Generate a production-like traffic mix:

~~~text
40% public requests needing no session
30% authenticated read-only requests
20% session attribute updates
10% login/logout/session creation
~~~

Adjust percentages to real traffic. Measure Tomcat p99, Redis ops/request, bytes/request, connection pool occupancy, CPU/RAM on both tiers, login failures, and miss rates. Test bursts, expirations, and failovers—not just steady state.

### 24.5. Rollback Testing

Before rolling out, actually test rolling back v2→v1 on staging while Redis holds v2-created records. Verify cookie/session schemas, CSRF, auth state, and API behavior. If a breaking change forces re-login, document and get approval ahead of time rather than treating it as an accident.

## 25. Troubleshooting by Symptom

| Symptom | Causes to Check | Priority Action |
|---|---|---|
| Login works on A, prompts login on B | B lacks same repo, mismatched cookie, unflushed state | Check Filter/Manager, namespace, save timing, cookies |
| B sees session yet misses recent attribute | Lost update, serializer, save mode, replica lag | Check timing/versions and write semantics |
| All auth requests return 503 when Redis drops | Shared session store dependency | Check Redis HA, timeouts, fail-closed app logic |
| App silently spawns blank sessions on Redis error | Catching store errors as misses; overly broad `getSession(true)` | Separate lookup errors from not-found; halt silent fallback |
| Redis key count balloons | Creating sessions unnecessarily, wrong TTL, broken cleanup | Audit `getSession(true)`, key TTLs, expiry metrics |
| User logs out yet another tab stays authorized | In-flight requests, stale local cache, unrevoked WS | Revalidate auth, invalidation propagation, test races |
| `ClassNotFound`/`InvalidClass` post-deploy | Incompatible serializer class evolution | Diff v1/v2 DTO schemas and versions |
| `v2→v1` rollback logs users out | Session format or cookie changed | Add schema compatibility or plan re-auth |
| High Redis p99, low Tomcat CPU | Network/store bottleneck | Measure Redis latency, pending ops, busy threads |
| Redis OOM / evictions | Oversized payloads, low quota, shared cache/session | Size memory, separate namespaces/ACLs, check eviction policy |
| DB session table bloats | Missing TTL cleanup, unoptimized queries/indexes | Fix expired-row cleanup, indexes, retention |
| One node fails to load sessions | Wrong Redis credentials/network/TLS or version drift | Diff per-node config, certs, deployment versions |
| Missing session events on Redis Cluster | Keyspace notification / pub-sub topology | Check indexed repository version and event handling |
| Sticky sessions work, failover loses logins | Affinity only, zero shared state | Review persistence/replication architecture |
| Tomcat `PersistentManager` skips saving | Wrong Store, idle thresholds, activity flags, serialization | Match Manager config to docs; watch save/swap logs |
| Excessive Redis commands on `GET` | Sliding TTL refresh, flush mode, session filter on every route | Measure command rate, bypass public endpoints, tune |
| Both `JSESSIONID` and `SESSION` cookies appear | Native Tomcat → Spring Session migration | Check resolver, Path/Domain/Max-Age, test logout |
| Tomcat cluster replication still runs unexpectedly | `Cluster`/`DeltaManager` still enabled beside repository | Audit Manager/Filter source of truth |

### 25.1. Pinpoint Errors at the Right Layer

~~~mermaid
flowchart TD
    A["User loses session or hits HTTP error"]
    B{"Valid session cookie present?"}
    C["Check Cookie name/path/domain/Secure"]
    D{"Repository reachable?"}
    E["Store outage/network/TLS/credentials"]
    F{"Session record still valid?"}
    G["TTL/eviction/invalidation/migration"]
    H{"Attributes deserialize cleanly?"}
    I["Serializer/schema/rolling WAR version"]
    J["Check concurrency and business authorization"]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|No| E
    D -->|Yes| F
    F -->|No| G
    F -->|Yes| H
    H -->|No| I
    H -->|Yes| J
~~~

A clean Redis TCP connection does not prove session schemas match; a present cookie does not prove the record survived in the store; HTTP 200 on node A does not prove node B reads identical state. Diagnose layer by layer and preserve clear error categories.

## 26. Runbook: Redis/Session Store Impacting Logins

### Step 1. Determine Whether Impact Is Cluster-Wide

Check nodes/instances, routes, 401/403/503 ratios, login failures, session miss rates, recent deploy timestamps, and Redis availability. Single-node errors point to per-node config/credentials/TLS; cluster-wide errors point to shared dependencies.

### Step 2. Separate Misses from Store Errors

Missing/expired sessions differ from timeouts, network errors, or deserialization failures. Inspect exception classes and metrics; never wipe user cookies without proof sessions actually expired.

### Step 3. Inspect Redis/Backend Health

Check primary/replica roles, failover timelines, replication lag, memory/evictions, command p99, connected clients, and permission denials. For databases, inspect pool saturation, slow queries, locks, and disk I/O.

### Step 4. Read Application Traces

Where instrumented, check session lookup/save durations, pending Redis commands, and `currentThreadsBusy`. Never pull session payloads or secrets to debug. Compare app p99 against store p99.

### Step 5. Verify Cookie and Repository Config

Inspect cookie names (never raw values), `Path`/`Domain`/`SameSite`, session namespaces, framework versions, Redis TLS endpoints, and filter registrations per node. Check whether canary/rolling deploys introduced competing session schemes.

### Step 6. Verify Fail-Closed Behavior

Ensure privileged endpoints never serve from stale local state. Public sessionless endpoints can stay up per design. Keep infrastructure 503s distinct from expired-session 401s.

### Step 7. Limit Impact During Recovery

During Redis failover or recovery:

- Cap retries and concurrent reconnects to the store.
- Apply backoff/jitter on client or worker retries.
- Never kick off massive batch session migrations on the recovering datastore.
- Watch for login surges and bot/crawler traffic.
- Prioritize SLO recovery rather than deleting session keys indiscriminately.

### Step 8. Decide on Rollback or Node Draining

If incompatible WAR serializers caused the failure, roll back the canary per tested plan. If the HA store itself broke, rolling back the WAR won't help when both old and new depend on that store. Map failure domains to avoid futile actions.

### Step 9. Verify End-to-End

Log in with a test account, bounce requests A→B, verify safe session attributes, log out/revoke, log back in, and confirm zero mass session resets. Exercise representative user flows—not just Redis `PING`.

### Step 10. Close Incident

Record root cause, timeline, actual RTO/RPO, affected session counts, schema/serializer bugs, applied fixes, and new alerts. Never paste live cookies, serialized session blobs, or user-identifying keys into unrestricted tickets.

## 27. Choosing an Architecture by Requirements

No single choice fits all applications. Decision guide:

| Requirement | Option to Evaluate |
|---|---|
| Single-node app, post-restart logout acceptable | Local `StandardManager` |
| Multi-node, sticky users, re-login on crash acceptable | Sticky local sessions |
| Small Tomcat cluster, serializable sessions, replication needed | `DeltaManager` / `BackupManager` |
| Need persistence across reloads/shutdowns and idle swapping | `PersistentManager` + suitable `Store` |
| Many app nodes needing node-independent shared sessions | External `SessionRepository` (Redis or JDBC) |
| Eliminate server-side session lookups on most requests | Stateless access tokens, accepting revocation trade-offs |
| Multi-region active-active | Region-owned sessions / consistent store strategy + explicit conflict model |
| High security requiring instant revocation | Server-side revocation checks / session repository, not long-lived JWTs alone |
| Massive session counts, small attrs, low latency | HA/managed Redis with capacity and failover testing |
| Light load, existing DB HA, no desire for separate Redis | JDBC session store, measuring business DB impact |

### 27.1. Architectural Questions to Answer Before Committing

1. Are post-crash session losses acceptable, and for what percentage of users?
2. What are target RTO/RPO when an app node vs. a store node dies?
3. What are real peak traffic, mutation frequency, and session payload sizes?
4. Do workflows trigger concurrent requests in the same session across tabs/devices?
5. Must password changes or account locks log out all devices immediately?
6. Will two WAR versions read the same store concurrently during every rollout?
7. Can business data move to the DB while sessions retain only IDs?
8. Who monitors, backs up, and operates HA for the Redis/DB session store?
9. What are data-exposure risks across serialization, backups, and admin access?
10. When the store fails, which endpoints can keep serving safely?

Only after answering these should you adjust session architecture—never start by asking "what port should Redis run on?"

## 28. Production Checklist

1. Defined single session source of truth: Manager, `SessionRepository`, or app service.
2. No unintended duplicate session persistence/replication layers running concurrently.
3. All Tomcat nodes share matching namespaces/schemas and cookie contracts.
4. Tested A→B routing with identical cookies while non-sticky.
5. Tested abrupt kill of app node right before and right after session commits.
6. Tested Redis/DB failover and recorded real RTO/RPO.
7. Backing session store is not an unmonitored single point of failure.
8. Redis client matches topology with bounded timeouts, retries, and bulkheads.
9. When the store fails, authenticated endpoints fail closed per policy without silent local fallback.
10. Sessionless public endpoints avoid accidental `getSession(true)` calls.
11. Session attributes stay compact and free of `Connection`, `Socket`, `InputStream`, ORM graphs, or secrets.
12. Serialization uses versioned schemas and security policies, avoiding arbitrary untrusted deserialization.
13. Bidirectional read/write compatibility tested between old and new WARs for rolling deploys.
14. Rollback plan covers session schema or cookie-name changes.
15. Cookie `Secure`/`HttpOnly`/`SameSite`/`Path`/`Domain` and CSRF/XSS controls verified.
16. Post-login rotation / fixation defense and logout/invalidation verified.
17. Authorization never trusts stale session privilege snapshots permanently.
18. Idle TTL, absolute lifetime, storage TTL, and cookie expiration align with policy.
19. Keyspace expired events not treated as exact-time security triggers.
20. Concurrent updates in the same session tested with conflict strategies for critical data.
21. Durable business state stored outside sessions using DB transactions/idempotency.
22. Redis/cache evictions prevented from dropping sessions; `noeviction` paired with overflow handling.
23. Replication lag, failover counts, p99 latency, evictions, and memory monitored.
24. Session lookup/save errors, hit/miss ratios, payload sizes, and creation rates measured.
25. Metrics and logs exclude raw session IDs/cookies, PII-bearing Redis keys, and serialized payloads.
26. Store ACLs/TLS/private networking, secret rotation, and backup encryption verified.
27. Network ops/request, peak capacity, and session traffic costs budgeted.
28. Connection/buffer/queue limits prevent Tomcat worker exhaustion during Redis slowdowns.
29. Invalidation/revocation tested across multiple tabs and WebSockets.
30. Spring Session / Manager lifecycles verified against exact Tomcat and framework versions.
31. If using `PersistentManager`, verified `Store` schema, activity tracking, swap thresholds, and restore.
32. If using `RedisIndexedSessionRepository`, tested indexes/keyspace notifications on real topology.
33. Admin credentials and `FLUSHDB`/`FLUSHALL` privileges withheld from session apps.
34. SLO/incident runbooks distinguish store outages from session-not-found.
35. Load, failover, migration, rollback, and cleanup tested under representative traffic.

## 29. Conclusion

Storing sessions outside Tomcat decouples session lifecycles from individual app nodes, making load-balancer routing and multi-WAR scaling far more flexible. Yet it is not a free transformation: every request can incur extra network I/O, serialization, and store latency. The store becomes a critical new dependency capable of taking down the whole cluster without proper HA, timeouts, and error handling.

Tomcat's mechanisms are not interchangeable either. `StandardManager` keeps sessions local; `DeltaManager`/`BackupManager` replicate across Tomcat nodes; `PersistentManager` uses a `Store` for swapping/persistence; Spring Session Redis/JDBC replaces `HttpSession` at the app tier via an external repository. Each carries distinct flush, failover, concurrency, serialization, and lifecycle semantics.

**Design principle:** keep sessions lean, version data compatibly, lock down cookies and auth, keep critical transactional data out of sessions, fail closed when permissions cannot be verified, and measure RTO/RPO across both app nodes and store nodes. Claim high availability only after real fault tests prove session flows survive across nodes intact.

## 30. References

- Apache Tomcat 10.1 — The Manager Component (`StandardManager`/`PersistentManager`/Stores): https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html
- Apache Tomcat 10.1 — Clustering/Session Replication How-To: https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html
- Apache Tomcat 10.1 — ClusterManager (`DeltaManager`/`BackupManager`): https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-manager.html
- Apache Tomcat 10.1 — Cluster Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/cluster.html
- Apache Tomcat 10.1 — The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 — JDBC DataSource Examples: https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
- Spring Session — Spring Boot with Redis: https://docs.spring.io/spring-session/reference/guides/boot-redis.html
- Spring Session 3.5 — Redis Configurations: https://docs.spring.io/spring-session/reference/3.5/configuration/redis.html
- Spring Session — Redis Repository, Serialization, Indexed Events: https://docs.spring.io/spring-session/reference/configuration/redis.html
- Spring Boot 3.5 — Redis client and configuration: https://docs.spring.io/spring-boot/3.5/reference/data/nosql.html
- Redis — Replication and acknowledged-write limitations: https://redis.io/docs/latest/manual/replication/
- Redis — Cluster Specification and write safety: https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/
- OWASP — Session Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
