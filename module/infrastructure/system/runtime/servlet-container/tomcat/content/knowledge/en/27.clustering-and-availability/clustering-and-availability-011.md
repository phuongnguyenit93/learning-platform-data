# Rolling Deployments and Session Data Compatibility

A rolling deployment replaces one Apache Tomcat instance at a time while remaining instances continue serving users. The goal is shipping new WARs, upgrading Java/Tomcat, or updating configurations without taking down the entire service. Yet for apps using `HttpSession`, swapping nodes involves more than shifting HTTP traffic: **sessions may contain objects created by the old WAR version that the new version must read or update, and the old version may later need to read them back during failover or rollback**.

For instance, release R1 stores a cart as `com.example.session.Cart` with field `List<String> skuIds`; R2 replaces that field with `List<CartLine> lines` under the same session attribute key. If both releases share a session store or replication cluster, request 1 may hit R1, request 2 hit R2, and request 3 return to R1. Depending on session storage, outcomes include `InvalidClassException`, `ClassNotFoundException`, cast errors, unintended default values, overwritten data, forced logouts, or corrupted carts. Sticky sessions alone cannot prevent failover, canary, restart, or rollback collisions.

This lesson belongs to the **Clustering and Availability** chapter of the **Apache Tomcat** architecture and operations module covering WAR deployment, sessions, connectors, monitoring, and production incident response. The focus is **session data compatibility across two application versions during the mixed-version window**, combining deployment strategies, session storage/replication, database schemas, authentication, readiness/draining, and regression testing. Examples target Tomcat 11, Java 17+, and Jakarta Servlet 6.1; differences across Tomcat generations are noted explicitly.

**Principle:** a deployment cannot be called "zero-downtime" merely because the LB always returns HTTP 200. Verify that users keep their sessions, carts, permissions, and transactions, and that the system survives failover, backward routing, and N-1 load without data loss beyond acceptable RPO.

## 1. Rolling Deployment vs. Full-Cluster Restart

Suppose a three-node Tomcat pool serves `/shop`:

~~~text
Before deploy:      A[R1]   B[R1]   C[R1]
Replace A:          A[R2]   B[R1]   C[R1]   <-- mixed-version
Replace B:          A[R2]   B[R2]   C[R1]   <-- mixed-version
Replace C:          A[R2]   B[R2]   C[R2]
~~~

During the mixed-version window, R1 and R2 can simultaneously:

- Receive requests from the same user whenever affinity shifts or a backend fails.
- Read/write matching keys in a Redis/JDBC session store or session replicas.
- Run listeners, scheduled jobs, and event consumers across both versions concurrently.
- Query a database whose schema just evolved.
- Issue or validate cookies, auth tickets, CSRF tokens, and URLs under two contracts.
- Receive payloads sent by differing client versions.

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant LB as Load balancer
    participant A as Tomcat A - R1
    participant B as Tomcat B - R2
    participant S as Shared/replicated session

    U->>LB: GET /shop/cart (JSESSIONID=S)
    LB->>A: Route R1
    A->>S: Write cart in v1 schema
    A-->>U: Response
    Note over A,B: Rolling deploy / backend drain
    U->>LB: POST /shop/cart/item (same session)
    LB->>B: Route R2
    B->>S: Read v1 schema, write v2 schema if permitted
    B-->>U: Response
    Note over A,B: Possible rollback / failover to R1
    U->>LB: GET /shop/cart
    LB->>A: Route R1
    A->>S: R1 must read state written by R2
~~~

This diagram illustrates a test scenario, not automatic behavior in every setup. When sessions live solely in one node's heap, R2 may **read no session at all** rather than v1 schema. With sticky LB cookies, requests stay on A until A drains—yet that never proves compatibility if failover occurs.

### Guarantees to Distinguish

| Requirement | What Must Happen | Common Misconception |
|---|---|---|
| **Traffic availability** | Healthy backends serve responses | HTTP 200 proves correct state |
| **Session continuity** | Users remain recognized and state holds per SLA | Affinity equals replication |
| **Data compatibility** | R1 and R2 understand each other's data during mixed window | Matching `serialVersionUID` is enough |
| **Business correctness** | No duplicate orders, dropped carts, or broken authz | Having a session means transactions are safe |
| **Rollback ability** | R1 reads data written by R2, or an explicit transition exists | Rolling back binaries automatically rolls back data |
| **Capacity during rollout** | N-1 nodes handle peak load within SLO | N healthy pre-rollout nodes guarantee N-1 |

## 2. Define Session Contracts and Data-Loss Limits

Before deploying, dev and ops teams must answer:

1. Does the app use server-side `HttpSession`, or is it largely stateless?
2. Which keys, Java types, and owning classloaders live inside sessions?
3. Are sessions kept in **local heap**, Tomcat clusters, external stores, cookies/tokens, or a hybrid?
4. Can sessions be lost on node restarts? If so, does UX accept re-login?
5. Is session state tied to **critical transactions** like orders or payments?
6. Will the mixed-version window last minutes, hours, or longer than the session TTL?
7. After a rollback, can the old release read data written by R2?
8. Do users hold long-lived WebSockets/SSE or in-flight POSTs needing completion?
9. Do auth/CSRF/cookie signing keys share, change, or rotate during deploys?
10. Which SLO/RTO/RPO apply to sessions, carts, and business workflows?

### Classifying State by Criticality

| State | Suggested Loss Tolerance | Appropriate Design |
|---|---|---|
| UI filters/sorts, theme preferences | Reconstructible | Valid cookies, snapshots, or short session TTL |
| Login state | Loss causes friction or security risk | Migrated session store/auth contract with permission checks |
| Temporary shopping cart | Product-dependent; often needs recovery | Durable cart store; session holds only `cartId` |
| Multi-step form progress | Painful to re-enter | Draft store / versioned DTOs, checkpoints |
| Payment/order submission | Zero tolerance for loss or duplication | DB transaction + idempotency key; never `HttpSession` alone |
| Session CSRF/security data | Validation must never be bypassed | Preserve security contracts across versions |
| WebSocket connections | Break when node dies | Reconnect + re-auth + resume/replay as needed |

For state that **cannot be lost**, place it in an authoritative database/broker with proper transactions/idempotency; keep **tiny identifier keys** in sessions rather than the entire source of truth. Session replication aids session-state availability—it **never turns sessions into a durable transactional store**.

## 3. Three Distinct Timelines to Measure

Rolling deployments affect three different durations:

- **Startup/readiness:** are JVM, Context, WAR, JNDI, and dependencies ready for traffic?
- **Drain/in-flight completion:** how long until the node stops new requests, finishes open requests, and closes connections per policy?
- **Session lifetime/compatibility:** for how long can an R1-created session hit R2, or R2-written state be read by R1?

~~~text
09:00  Begin R2 rollout
09:01  A[R1] starts draining
09:02  A[R2] ready
09:05  B[R2] ready, C[R1] still active
09:08  C[R2] ready, mixed window ends at LB
09:35  R1 sessions still live in shared store
10:00  App may roll back to R1 per incident policy
~~~

Timestamps are hypothetical. The **mixed-version request window** may last minutes, whereas **legacy session data lifetime** spans the entire TTL/persistence window—or longer under sliding renewal. Therefore, all nodes running R2 does not mean you can immediately delete v1 schema readers.

### Bidirectional Compatibility

- **New reads old (backward data compatibility):** R2 understands state created by R1 before deployment.
- **Old reads new (forward data compatibility):** R1 understands state written by R2 during the mixed window or after a rollback.

Any zero-session-loss rolling/rollback deploy must test **both directions**. When the second direction is infeasible, pick another controlled rollout model (retire old sessions, partition traffic, blue-green with isolated state, or communicate re-logins clearly) instead of claiming risk-free rollbacks.

## 4. Five Session Storage Models and Version-Switch Consequences

| Model | Can New Node Read Old Session? | Risks During R1 + R2 Rollout |
|---|---|---|
| **Local `StandardManager`** | Usually **no**, unless persistence/migration configured | Sessions lost on backend switches; stickiness only lowers probability |
| **Tomcat `DeltaManager`** | Yes if cluster and serialization stay compatible | All-to-all assumes homogeneous app/nodes; classloader schema mismatch |
| **Tomcat `BackupManager`** | Yes if node holds replica and deserializes cleanly | Backup choice depends on membership/deploys; mixed-schema risks remain |
| **`PersistentManager` + Store** | Depends on shared Store, lifecycle, and policy | Java serialization format, store read/write and DB/file contention |
| **External session store** (Redis/JDBC via framework) | Yes when sharing namespace and supported serializer | Two versions reading/writing shared keys/JSON/Java blobs; stale overwrites |

### Don't Pick from the Table by Gut Feel

If an app merely serves public pages, local sessions suffice. If a portal handles tens of thousands of logins requiring zero session drops across rollouts, build a session store/cluster with strict compatibility contracts. If business state must be durable, maintain a dedicated authoritative store regardless of Manager choice.

### Local `StandardManager` and Restart Persistence

Tomcat 11 uses `org.apache.catalina.session.StandardManager` for standard Contexts. Per Tomcat 11 docs, `pathname` defaults to **null**—meaning file persistence is disabled unless configured. Restart persistence can be enabled with an illustrative Context snippet:

~~~xml
<Context>
    <Manager className="org.apache.catalina.session.StandardManager"
             pathname="SESSIONS.ser" />
</Context>
~~~

With file persistence enabled, the Manager serializes active sessions during **normal shutdown/reload** and deserializes them on startup if unexpired. This is **not** HA replication: JVM crashes, ephemeral pod disks, file permissions, expired TTLs, or incompatible new class schemas still drop sessions. Never rely on `SESSIONS.ser` to safeguard transactional data.

Session attributes must implement `Serializable` for persistence; `persistAuthentication`, `Principal`, and Manager filters affect restoring authenticated sessions. Because this data is sensitive, secure file permissions, apply encryption at rest per policy, cap retention, and enforce cleanup.

## 5. Java Serialization and `serialVersionUID`: What It Solves and What It Does Not

Tomcat cluster replication and `StandardManager`/`PersistentManager` persistence serialize Java objects inside `HttpSession`. Java serialization binds data to **class name, field layout, and `serialVersionUID`**. Mismatched `serialVersionUID` values throw `java.io.InvalidClassException`. Yet keeping the same UID **never turns incompatible edits into compatible ones**.

### Two Versions of the Same Class Across Releases

~~~java
// R1: com.example.session.CartState
package com.example.session;

import java.io.Serializable;
import java.util.List;

public final class CartState implements Serializable {
    private static final long serialVersionUID = 1L;

    private List<String> skuIds;

    public CartState(List<String> skuIds) {
        this.skuIds = List.copyOf(skuIds);
    }

    public List<String> getSkuIds() {
        return skuIds;
    }
}
~~~

R2 plans to refactor the layout:

~~~java
// R2: same FQN com.example.session.CartState, breaking change.
package com.example.session;

import java.io.Serializable;
import java.util.List;

public final class CartState implements Serializable {
    private static final long serialVersionUID = 1L;

    private List<CartLine> lines; // Replaces R1's skuIds.

    public List<CartLine> getLines() {
        return lines;
    }
}
~~~

These two blocks are **separate source files from different releases**, not compiled together. `CartLine` is an illustrative domain type. Keeping `serialVersionUID=1L` passes UID validation, yet R2 reading R1's stream gets `lines=null` because the field didn't exist. Calling `lines.size()` throws `NullPointerException`. Meanwhile, R1 reading R2's stream cannot magically reconstruct the removed `skuIds`.

### Changes That Must Be Evaluated

| Change | What Happens on Deserialization? | How to Manage |
|---|---|---|
| Add optional field keeping class name and UID | Old reader ignores new field; new reader gets default when reading old stream | Null/default handling and bidirectional tests |
| Rename field | Peer reader misses expected field, gets `null`/`0` | Keep aliases or versioned conversion |
| Change field type, hierarchy, or serialization protocol | `InvalidClassException` / incompatibility / other faults | New schema with migration; never overwrite directly |
| Rename package/class | `ClassNotFoundException` on peer node | Keep serialized contract or migrate separately |
| Store framework dynamic proxies/classes | Class names/graphs depend on release internals | Never store proxies/entity managers in sessions |
| Delete important field | Old reader gets defaults or loses semantics | Dual-write / expand–contract |
| Change semantics without changing binary layout | Deserialization succeeds yet **business state is wrong** | Contract tests and schema versions |
| Put non-`Serializable` object in session | Persist/replicate fails or attribute dropped | Store pure IDs/DTOs; check filters/logs |

With Java Serialization, **object-graph compatibility** covers every class referenced by any field, not just the top-level class. Even a `Map<String, Object>` can conceal non-serializable values or classes unique to R2.

## 6. Designing Stable, Compact, Validated Session DTOs

One reliable way to cut risk is storing only **stable identifiers, primitive wrappers/`String`, or tiny DTOs** in sessions. Instead of storing an entire `Cart` packed with product entities, images, and Hibernate proxies, store `String cartId` and query the database using schema migrations:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

public final class CartSessionKeys {
    public static final String CART_ID = "cart.id";

    public static String readCartId(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return null;
        }
        Object raw = session.getAttribute(CART_ID);
        return raw instanceof String value ? value : null;
    }

    public static void writeCartId(HttpSession session, String cartId) {
        if (cartId == null || cartId.isBlank() || cartId.length() > 128) {
            throw new IllegalArgumentException("Invalid cart ID");
        }
        session.setAttribute(CART_ID, cartId);
    }
}
~~~

Both R1 and R2 easily honor a `String` `cart.id` contract. Still, **an ID is not proof the user owns the cart**: every DB lookup must verify ownership against the authenticated principal/tenant rather than trusting session attributes or client parameters alone.

### When a `Serializable` Java DTO Is Required

If you must store a Java snapshot object, design fields around long-term contracts, explicit UIDs, and missing-field fallbacks:

~~~java
package com.example.session;

import java.io.Serial;
import java.io.Serializable;
import java.util.ArrayList;
import java.util.List;

public final class CartSnapshot implements Serializable {
    @Serial
    private static final long serialVersionUID = 3L;

    // Never rename FQN, fields, or types during mixed-version windows.
    private String cartId;
    private List<String> skuIds;
    private int schemaVersion;

    public CartSnapshot(String cartId, List<String> skuIds) {
        this.cartId = cartId;
        this.skuIds = new ArrayList<>(skuIds);
        this.schemaVersion = 1;
    }

    public String getCartId() {
        return cartId;
    }

    public List<String> getSkuIds() {
        return skuIds == null ? List.of() : List.copyOf(skuIds);
    }

    public int getSchemaVersion() {
        return schemaVersion == 0 ? 1 : schemaVersion;
    }
}
~~~

This assumes a new reader may encounter `skuIds=null` or `schemaVersion=0` from legacy streams; getter fallbacks handle **only** those simple cases. Production code must validate `cartId`, SKU lengths, object graphs, session ownership, and other invariants—never treat successful deserialization as trustworthy data.

**Never place `HttpServletRequest`, `HttpSession`, database connections, network clients, threads, Spring Beans, or Hibernate `EntityManager` directly in serialized state.** They tie to local node runtimes/classloaders and fail or misbehave when restored elsewhere.

### Handling `transient` Caches

A `transient` field is skipped by standard Java serialization and restores as `null`. If a session attribute holds an internal cache/helper handle, lazily re-initialize it safely rather than retaining stale pointers to old JVMs. Never implement custom `readObject` hooks that open network sockets or hit databases unconditionally during deserialization; that introduces side effects on read paths and widens security risk.

## 7. Tomcat Clustering: Replication Does Not Guarantee Mixed-Version Compatibility

Tomcat 11 includes `SimpleTcpCluster` and two main cluster Managers:

- `org.apache.catalina.ha.session.DeltaManager` replicates session state to **every node** and is documented for small, **homogeneous clusters running identical exact-replica applications**.
- `org.apache.catalina.ha.session.BackupManager` stores copies on **one backup node**, supporting heterogeneous topologies by **deployed context location**; however, this **never** means R1 and R2 automatically decode differing serialized schemas.

Illustrative Tomcat cluster config:

~~~xml
<!-- Fragment under Engine or Host: DEMO on trusted staging network. -->
<Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster">
    <Manager className="org.apache.catalina.ha.session.BackupManager"
             expireSessionsOnShutdown="false" />
</Cluster>
~~~

This snippet is **not production-ready**: configure membership, sender/receiver, security/network encryption, `ReplicationValve`, node IDs, session attributes, health checks, and WAR versioning. Never enable default multicast on untrusted networks. Inspect existing Cluster settings carefully, since adding partial XML nodes can alter version-dependent defaults.

Distributed-session apps typically declare `<distributable/>` in `WEB-INF/web.xml`:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.1">
    <distributable/>
    <!-- All other real WAR config elements must remain intact. -->
</web-app>
~~~

This is a skeleton, not a full-file replacement. Attributes must meet container serialization rules and nodes must properly join the cluster.

### When Does Replication Occur?

Tomcat's `ReplicationValve` detects request completion to trigger replication per Manager/config. For `DeltaManager`, docs highlight mutations via `setAttribute`/`removeAttribute` and `useDirtyFlag`; **never assume arbitrary mutations inside nested session objects are always detected** across all Managers and flags.

Example:

~~~java
// Insufficient to guarantee dirty detection across all configs.
CartSnapshot cart =
        (CartSnapshot) session.getAttribute("cart");
// If code mutates a nested collection inside cart,
// the Manager may not flag the session as dirty as expected.
~~~

To stay safe, store immutable DTOs/IDs and update explicitly via `session.setAttribute(...)` per your Manager's contract; test on your exact Tomcat version rather than guessing from other containers.

### Sync vs. Async Settings Affect RPO

| Mode | General Behavior | Rolling / Failover Impact |
|---|---|---|
| **Async replication** | Sends without waiting for completion before returning response per mode | Lowers latency, yet final session edit may miss backup on crash |
| **Sync/ack replication** | Waits for peer receipt/ACK per flags and contract | Higher tail latency; still requires testing consistency and partial faults |

Never claim `synchronized_ack` turns sessions into durable transactions; it governs channel delivery per config rather than guaranteeing exactly-once business transactions.

### Specific Risks of a Mixed-Version Cluster

1. Node R2 writes a new class missing on R1 → `ClassNotFoundException` or lost attribute.
2. Same class name, mismatched UID → `InvalidClassException`.
3. Same UID, altered fields/semantics → silent logic bugs without exceptions.
4. Node R1 overwrites replicas updated by R2 due to concurrent requests.
5. Under `DeltaManager`, a cluster node missing the deployed WAR still receives replication chatter, affecting state transfers and logs.
6. Auth `Principal` classes or session listeners change across releases.
7. Mixing Tomcat major versions can alter internal Manager/protocol/serialization assumptions even if WAR schemas stay stable.

Because `DeltaManager` documentation assumes homogeneous/exact replicas, **never treat rolling WAR R1/R2 upgrades under `DeltaManager` as automatically safe just because classes implement `Serializable`**. Run real compatibility tests or use external stores, cohort isolation, or maintenance windows per SLA.

## 8. External Session Stores: Schema and Concurrency Belong to the App

An external store like Redis or JDBC integrated via a framework lets Tomcat A and B read shared records without holding full heap replicas. Yet moving state off-node shifts compatibility directly onto **serialization formats and read/write behavior of both versions**.

Never assume "using Redis" means sessions are stored as JSON. Frameworks may use Java serialization, JSON, binary codecs, or hybrids. Verify your exact serializer, namespace/key prefix, TTL, auth metadata, and read/write compatibility across R1 and R2.

### Explicitly Versioned Schemas

Example of an app-designed JSON representation (not a Tomcat built-in format):

~~~json
{
  "schema_version": 1,
  "session_id_hash": "redacted",
  "cart_id": "cart-1835",
  "locale": "vi-VN",
  "revision": 42,
  "updated_at": "2026-11-28T09:00:00Z"
}
~~~

`session_id_hash` illustrates pseudonymous metadata only, **not a real session ID**. In production, avoid storing ID hashes inside payloads when keys already identify records—and never log raw bearer/session IDs. Never store passwords or private keys in payloads.

### Versioned Reader/Writer Contracts

R2 needs:

- Readers supporting both schema v1 and v2.
- v1-compatible writer or dual-writes while R1 can still read the shared store.
- **Deterministic**, idempotent migration functions tested on nulls/legacy payloads.
- Rules for unknown fields and missing/default values.
- Size caps, TTLs, validation, tenant ownership checks, and no arbitrary class instantiation.
- Clear behavior for schemas newer than supported: never overwrite with blank defaults; error cleanly or skip per contract.

R1 must also be able to **read state written by R2 during mixed windows/rollbacks**. If R1 cannot read schema v2, never let R2 overwrite a single shared key with schema v2 while R1 remains live.

### Concurrency and Lost Updates

Scenario:

~~~text
R1 reads revision 42     -> prepares to add item A
R2 reads revision 42     -> prepares to add item B
R2 writes revision 43    -> cart contains B
R1 writes revision 43    -> cart contains A, losing B
~~~

That is a **lost update**, even when both versions deserialize cleanly. Enforce optimistic locking with compare-and-set/ETags/version checks, store atomic transactions/scripts, business idempotency, or event logs depending on workload.

Never code naive `GET → deserialize → SET` expecting distributed atomicity. When writes conflict, retry/merge using **business semantics**, not blind "last writer wins."

## 9. Expand → Migrate → Contract for Session Schemas

When a change cannot roll out in one step supporting both R1 and R2, execute a **release sequence**:

~~~mermaid
flowchart LR
    R1["R1: schema v1 only"] --> R1a["R1.1: read v1/v2, still write v1"]
    R1a --> R2["R2: read v1/v2, compatible writes / dual-write"]
    R2 --> R3["R3: migrate and stop creating new v1 state"]
    R3 --> R4["R4: drop v1 readers/fields after TTL + rollback window"]
~~~

### Phase A — Expand

- Add readers supporting both old and new formats.
- Add optional fields/schemas without breaking existing class names/UIDs where direct serialization applies.
- Add backward-compatible DB columns/indexes if sessions reference the DB.
- Deploy **readers first** to every node; start writing the new format only once every node understands it.

### Phase B — Compatible Writes and Migration

- R2 may write both `cart.v1` and `cart.v2` if kept strictly synced with clear revisions/authority.
- If R1 reads only `cart.v1`, R2 **must keep updating v1** throughout the mixed window so R1 never sees stale data.
- If R1 also **writes** `cart.v1` after R2 wrote `cart.v2`, R2 must detect the newer v1 edit (via revision/timestamp/atomic state) rather than trusting an older v2 snapshot.
- Alternatively, route R1/R2 cohorts separately to avoid dual-writes, ensuring crash/scale-in/rollback paths are covered.
- Emit metrics tracking migrated sessions, active legacy readers, and migration errors.

### Phase C — Contract

Drop legacy keys/serializers/fields only once **every condition holds**:

1. Zero R1 nodes or rollback paths still use schema v1.
2. Maximum old-session lifetime has elapsed—including sliding renewals and backups—or verified migration reached 100%.
3. Zero lazy readers remain in batches, consumers, or secondary regions.
4. Authoritative stores/replicas hold verified v2 data.
5. Canaries and rollbacks passed on anonymized production-like data.

If active users continuously refresh sessions, **sliding TTLs keep renewing**, meaning "waiting 30 minutes clears all old sessions" fails. You may need migration-on-read, hard policy expirations, or controlled format sweeps.

## 10. Dual-Read Example with Stable Session Keys

Suppose R1 stores `cart.id` as a `String`. R2 introduces a "shared cart" mode while keeping only IDs/flags in `HttpSession`:

~~~java
import jakarta.servlet.http.HttpSession;

public final class CartSessionAdapter {
    // Compatible with R1.
    private static final String LEGACY_ID = "cart.id";
    // Optional new R2 field; R1 does not need to know about it.
    private static final String SHARING_ENABLED = "cart.sharingEnabled";

    public static String cartId(HttpSession session) {
        Object raw = session.getAttribute(LEGACY_ID);
        return raw instanceof String id && !id.isBlank() ? id : null;
    }

    public static boolean sharingEnabled(HttpSession session) {
        return Boolean.TRUE.equals(session.getAttribute(SHARING_ENABLED));
    }

    public static void update(HttpSession session,
                              String cartId,
                              boolean sharingEnabled) {
        if (cartId == null || cartId.isBlank()) {
            throw new IllegalArgumentException("cartId required");
        }

        // Old contract remains readable by R1.
        session.setAttribute(LEGACY_ID, cartId);
        // R1 normally ignores unknown keys when reading only ID.
        session.setAttribute(SHARING_ENABLED, sharingEnabled);
    }
}
~~~

This pattern is **safe only once verified that R1 ignores unknown keys**, the shared session Manager accepts `Boolean`, and R1 never wipes/replaces the whole attribute map. R1 ignoring a field also doesn't prevent R1 from invalidating the session or editing `cartId`. If R2 enables multi-user shared carts, enforce **authorization and ownership in the database**—never trust a session Boolean alone. This demonstrates *adding optional metadata*, not migrating complex transactional state.

## 11. Authentication, `Principal`, Cookies, and CSRF in Rolling Deployments

Being able to **deserialize a session** does not mean login state stays valid. Auth flows depend on:

- `JSESSIONID` or security framework session cookies.
- `Principal`/auth objects stored in the session or Manager/Realm.
- CSRF tokens tied to the session or token repository.
- SSO/OIDC state, PKCE verifiers, callback URLs, and nonces.
- Role names, authorization rules, and release security attributes.
- Encryption/signing keys, cookie domain/path/`SameSite`, and rotation policies.
- Session fixation defenses or `request.changeSessionId()` post-login.

### Two Different Incidents That Look Alike

| Symptom | Possible Cause | Signals to Check |
|---|---|---|
| Users logged out after node switch | Local session missing on peer node | Which Manager per node? LB affinity? |
| Session ID exists yet user treated as anonymous | `Principal` not persisted or auth format changed | Realm, `persistAuthentication`, security context |
| POST returns 403 after deploy | Changed CSRF token/session repo, cookie/path/`SameSite` | CSRF repo, invalidations, server versions |
| Login redirect loop | Proxy scheme/Host, `Secure`/path cookie, or callback mismatch | `X-Forwarded-*` trust, `Location` headers |
| User A reads User B's data | Authorization bug post-migration/tenant mapping | Never treat session re-creation alone as the fix |
| Session key changes without login | Framework rotating IDs / fixation defense | Cookie sequence, ID changes, audits |

Tomcat `StandardManager` exposes `persistAuthentication` to include auth info in restart persistence; Tomcat 11 docs state it defaults to `false`. Even when enabled, `Principal` and its object graph must serialize and pass class-name filters—and still never replaces validating security framework/Realm compatibility post-restore.

**Never recommend "disable CSRF or skip session ID rotation to keep sessions alive."** If rollbacks break auth compatibility, prompting users to re-login safely beats weakening security—or design versioned auth/session contracts ahead of rollout.

### Cookies and Route Suffixes

LBs may issue separate affinity cookies like `ROUTE=nodeA`, or parse `JSESSIONID` suffixes when Tomcat `Engine.jvmRoute` is configured. When A drains or fails over, routing to B must preserve **actual session data** and update routes per your LB/`JvmRouteBinderValve` setup.

Never log raw `JSESSIONID` in access logs, metric labels, or deploy events. Use separate correlation IDs generated/validated at trust boundaries for tracing. Session cookies are bearer credentials—protect logs, replicas/stores, and debug endpoints like secrets.

### Key Rotation Need Not Coincide with Code Deployment

When cookies or tokens are signed/encrypted by a framework, R1 and R2 need a **verify-old/sign-new** overlap phase using key IDs and retention windows spanning token/session lifetimes. Never delete old keys at the moment R2 rolls out if R1 still verifies/decrypts prior tokens. Rely on vetted security libraries; never roll custom crypto or store private keys in sessions.

## 12. `HttpSessionActivationListener` and State Recovery Lifecycles

Jakarta Servlet defines `jakarta.servlet.http.HttpSessionActivationListener`. Session attributes implementing it receive container notifications prior to **passivation** and after **activation**, such as during persistence/restore or JVM migration per container mechanics.

~~~java
import jakarta.servlet.http.HttpSessionActivationListener;
import jakarta.servlet.http.HttpSessionEvent;
import java.io.Serial;
import java.io.Serializable;

public final class SessionDiagnostic implements
        Serializable, HttpSessionActivationListener {

    @Serial
    private static final long serialVersionUID = 1L;

    // Not serialized; tracks activity inside the current JVM only.
    private transient long lastActivatedEpochMillis;

    @Override
    public void sessionWillPassivate(HttpSessionEvent event) {
        // May increment internal counters/logs; never log session IDs.
        // Avoid blocking network calls or mutating large graphs here.
    }

    @Override
    public void sessionDidActivate(HttpSessionEvent event) {
        lastActivatedEpochMillis = System.currentTimeMillis();
    }

    public long getLastActivatedEpochMillis() {
        return lastActivatedEpochMillis;
    }
}
~~~

### Understanding Its Boundaries

- Listeners are not automatic schema migrations and cannot fix mixed-version incompatibilities.
- Never assume external stores/frameworks invoke this listener if they bypass container persistence/migration.
- If Java deserialization fails before constructing the object, activation callbacks never run.
- Never open DB connections, swap `Principal`s, or execute business transactions inside listener callbacks.
- Listeners never resolve concurrent field updates across parallel requests on two nodes.

Apps can also use `HttpSessionBindingListener`/`HttpSessionAttributeListener` for bind/attribute events with distinct semantics. Pick the right lifecycle hook and emit metrics rather than abusing listeners as distributed locks.

## 13. Rolling Tomcat/JDK Upgrades Carry Higher Risk Than WAR Deploys

Swapping WARs within one Tomcat major version already carries risk. Rolling across **Tomcat 9, 10.1, and 11** also changes Servlet/Jakarta APIs and sometimes internal serialization/classloading/runtime behavior:

| Tomcat | Servlet API | Web API Namespace | Minimum Java |
|---|---|---|---|
| 9.x | Servlet 4.0 | `javax.servlet.*` | Java 8 |
| 10.1.x | Jakarta Servlet 6.0 | `jakarta.servlet.*` | Java 11 |
| 11.0.x | Jakarta Servlet 6.1 | `jakarta.servlet.*` | Java 17 |

Tomcat 11 also introduces Jakarta Pages 4.0 / WebSocket 2.2 and internal API shifts relative to 10.1. This table summarizes major branches—never skip reading the official Migration Guide for your exact release.

### Never Treat Serialized Sessions as "Portable Binaries" Across Majors

Sessions can contain:

- App classes compiled against different namespaces/versions.
- Container/framework-bound auth `Principal`/Realm classes.
- Serialized proxies or library caches whose binary layout changed.
- Tomcat-internal session/cluster Manager protocol structures.

Therefore, **never share one Tomcat Tribes replication cluster across two major versions** or copy persisted session files across major upgrades expecting compatibility. For major Tomcat upgrades, prefer separate pools/clusters, container-independent schemas/JVM-compatible codecs in shared stores, or managed session resets—testing every path in staging before promising zero logouts.

### Major Tomcat Upgrade Procedure

1. Read the official Migration Guide from old to new version.
2. Build and test the WAR against the matching `jakarta.*`/Servlet API.
3. Start from the new Tomcat's default configuration baseline and port verified changes—never copy old `server.xml` verbatim.
4. Validate Realms, JNDI, Connectors, JSP/taglibs, WebSocket endpoints, listeners, and security.
5. Verify session serializers/stores are **independent of container internals** if preserving sessions.
6. Test backward/forward compatibility across mixed windows, rollbacks, and DB schemas.
7. Run canary deployments, watch auth/session errors, and verify fallback paths.

### Classloaders Cause Failures Within the Same Version Too

`com.example.session.CartSnapshot` loaded by R2's `WebappClassLoader` is a distinct runtime class from R1's on another JVM. On deserialization, the **exact compatible class name/serialization contract** must exist on the target JVM. Never store live Spring Beans, Hibernate proxies, captured lambdas, or runtime-generated classes expecting Tomcat to bridge them across classloaders.

## 14. Database Expand-Contract Paired with Session Expand-Contract

During rolling deployments, R1 and R2 usually share **one database schema**. Keeping only `cartId` in sessions looks lightweight, yet if R2 alters the `cart` table or status enums in ways R1 misunderstands, requests hitting R1 still break.

### Column Rename Example

R1 reads `customer_name`; R2 wants `display_name`. **Never** run directly:

~~~sql
-- DO NOT run as the first step inside a mixed-version window:
ALTER TABLE customer RENAME COLUMN customer_name TO display_name;
~~~

Instead, run a rollback-safe sequence:

1. **Expand DB:** add nullable `display_name`, keep `customer_name`; run approved migration within lock/I/O budgets.
2. **Expand app readers:** deploy a version reading both columns with clear fallback priority while keeping writes R1-compatible.
3. **Backfill:** migrate rows in checkpointed batches with consistency checks.
4. **Dual-write or clear-ownership sync:** keep both columns aligned without silent drift; detect conflicts.
5. **Deploy R2:** read the new field while keeping R1 safe throughout mixed and rollback windows.
6. **Contract:** drop `customer_name` only once zero legacy consumers exist, migration passed, and rollback no longer needs it.

No single dual-write trick fits all workloads—choose DB triggers, transactional app writes/outboxes, and optimistic locking appropriately. Two concurrent writers skipping one field silently drop data.

### Schema/App Compatibility Matrix

| DB State | R1 | R2 |
|---|---|---|
| v1 column only | Runs | Runs only if R2 still supports v1 |
| Expanded v1+v2 | Runs | Runs if readers/writers designed cleanly |
| Backfilled v1+v2 | Runs | Runs |
| Dropped v1 | **Breaks** | Runs |

Rolling back solely by redeploying R1 after dropping v1 cannot restore old schemas/data. That is why **database contract phases must wait until after** the app rollback window closes—never automate schema drops immediately upon all Tomcat pods turning healthy.

## 15. Choosing Rolling, Blue-Green, or Canary by Compatibility

| Method | Execution | Pros | Session Pitfalls |
|---|---|---|---|
| **Rolling** | Replaces nodes one by one in the same pool | Minimal extra infra | R1/R2 share live traffic and often shared session state |
| **Blue-green** | Stands up separate R2 pool, shifts traffic from R1 | Fast routing rollback; clean node configs | Shared session stores still mandate data compatibility |
| **Canary** | Shifts a small traffic slice/cohort to R2 | Early bug detection, bounded blast radius | Users hop versions if routing isn't cohort-sticky |
| **All-at-once / maintenance** | Stops traffic, replaces all nodes | Avoids mixed-version requests | Downtime / forced re-logins or dedicated session migration |
| **Parallel versions with cohort affinity** | Pins users/cohorts steadily to R1 or R2 | Cuts cross-release reads/writes | Must handle crashes, scale-in, expiry, failover, and store ownership |

### When Forward Compatibility Cannot Be Guaranteed

If R1 cannot deserialize R2 state, standard rolling deploys are hazardous. Consider **blue-green with isolated store namespaces**, cohort-pinned R2 routing with user-flow migrations, or announced re-logins on cohort shifts. Note that splitting stores raises sync challenges for carts/drafts, logout revocation, CSRF, and auth across pools—adopt only with a full data plan.

### Canaries Must Be Sticky by Version, Not Just by Node

If the LB sends 1% random requests **per request** to canary R2, a single user ping-pongs between R1 and R2, scrambling compatibility tests and corrupting state. For stateful apps, pin canary cohorts stably (protected cookies/identity rules) with explicit lifetimes and failover policies.

Never trust client-sent `X-Canary: true` headers to grant access to sensitive features or data. Canary/feature flags never substitute for authentication/authorization.

## 16. Readiness, Liveness, and Draining: Three Distinct Signals

When replacing node A, the LB must know when to **stop sending new traffic** and when A can safely take traffic again. Probing open port 8080 ignores WAR bootstrapping, unready session stores, pending schema checks, and active draining.

| Signal | Purpose | Expected Behavior |
|---|---|---|
| **Liveness** | Is JVM/process alive enough not to restart repeatedly? | Never fail on brief DB slowness if it causes a restart storm |
| **Startup** | Have WAR/context initialization completed? | Gives cold starts/JSPs/frameworks reasonable time |
| **Readiness** | Should **new requests** route to this node? | Return 503 while draining, initializing, or failing contracts |
| **In-flight count** | How many requests are currently running? | Drops toward zero during grace period; don't check readiness alone |
| **Session compatibility gate** | Can node/version read live store schemas? | Stay unready until session contracts pass |

### Readiness Servlet with an Explicitly Owned Flag

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

@WebServlet("/internal/ready")
public final class ReadinessServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest req,
                         HttpServletResponse resp) throws IOException {
        Object value = getServletContext().getAttribute("trafficReady");
        boolean ready = value instanceof AtomicBoolean gate && gate.get();

        resp.setStatus(ready ? 200 : 503);
        resp.setContentType("text/plain; charset=UTF-8");
        resp.getWriter().write(ready ? "ready" : "draining-or-not-ready");
    }
}
~~~

This is **one piece** of a readiness design. An app startup/lifecycle coordinator must bind `AtomicBoolean(false)` under `trafficReady`, flip it to `true` **after** dependencies and session readers initialize, and flip it back to `false` **before** draining. Never expose public endpoints allowing arbitrary callers to toggle this flag. On Spring Boot Actuator/Kubernetes stacks, prefer framework-managed readiness probes.

Never run heavy synchronous DB checks on every readiness poll; cache health state with bounded deadlines, distinguish critical vs. degraded dependencies, and alert separately.

### Readiness Does Not Wait for Old Sessions to Expire

Flipping readiness false tells the LB to stop routing new requests **once propagated per policy**, yet:

- In-flight connections/requests may keep running.
- Sticky LBs may continue sending existing sessions depending on drain semantics.
- Sessions in shared stores remain intact for other versions to read.
- WebSockets/streams may outlive the grace period.
- Once R2 becomes ready, clients carrying old sessions can route to R2.

Therefore, rollout plans require **both a drain contract and a session schema contract**.

## 17. Verified Safe Rolling Deployment Sequence

A verifiable sequence:

~~~mermaid
sequenceDiagram
    participant Ops as Release controller
    participant LB as Load balancer
    participant A as Tomcat A - R1
    participant B as Tomcat B - R2
    participant S as Session store / DB
    participant U as Clients

    Ops->>S: Verify expanded schema, session version support
    Ops->>B: Deploy R2 without live traffic
    B->>S: Check store, v1/v2 readers, auth keys
    B-->>Ops: Readiness PASS
    Ops->>LB: Send canary traffic to R2
    U->>LB: Request with session from R1
    LB->>B: Canary/cohort route
    B->>S: Read v1, write compatible state
    B-->>U: Response
    Ops->>LB: Drain A/R1 cleanly
    LB->>A: Finish in-flight per policy
    Ops->>A: Stop after grace period
    Ops->>LB: Ramp up R2 traffic
    Ops->>Ops: Watch errors, session loss, rollback gates
~~~

This diagram shows the overall flow; organizations may deploy multiple R2 nodes or split canary/rolling phases differently.

### Step A — Preflight

1. Record Tomcat/JDK/WAR versions, artifact hashes, configs, DB schemas, and session serializers.
2. Verify whether R1 reads R2 state and R2 reads R1 state via automated tests on real artifacts.
3. Capture active sessions, max TTLs, session sizes, serialization errors, and replication lag.
4. Calculate surviving node counts during drain; verify **N-1 capacity** for peak RPS, DB pools, and memory.
5. Verify auth keys, CSRF, cookie domain/path, and SSO callback compatibility.
6. Confirm expand migrations ran without dropping fields R1 still needs.
7. Identify the exact rollback target and when **irreversible writes** begin (if any).

### Step B — Deploy R2 Out of Rotation

1. Provision a new backend or drain one R1 node out of the pool.
2. Deploy R2 from an immutable artifact—never copy partial WAR files while Tomcat serves traffic.
3. Check Context readiness, JNDI/DB dependencies, session store connectivity, classpaths, and logs.
4. Run synthetic probes carrying **anonymized/synthetic v1 sessions** created on R1.
5. Verify auth/CSRF and server-generated redirects/cookies under the real public hostname/TLS.
6. Flip readiness true only after all mandatory checks pass.

### Step C — Canary and Mixed-Version Window

1. Route a small slice/cohort to R2; monitor session drops, login redirects, 4xx/5xx, and rollback readiness.
2. Confirm traffic hitting R1 still reads state updated by R2 if rollback/failover requires it.
3. Watch session deserialization exceptions and unknown schema/version counters.
4. Verify R2 emits no side effects/DB writes that break R1.
5. Halt/freeze rollout immediately on unexpected session loss, CSRF failures, corrupted state, or abnormal migration spikes.

### Step D — Drain the Next R1 Node

1. Put the backend into drain / `weight=0` or set readiness false per LB mechanics.
2. Wait for LB routing/`EndpointSlice` updates to propagate—watch metrics rather than relying solely on blind sleeps.
3. Let in-flight requests finish and close streams/WebSockets within deadlines.
4. Hand over or stop background consumers, scheduled jobs, and leader leases safely.
5. With sticky + local-only sessions, run tested migration or accept SLA-documented session loss/re-login.
6. Stop Tomcat cleanly via signals/lifecycle—avoid `kill -9` unless deadlines breach or incidents require it.

### Step E — Complete Rollout

1. Proceed node by node without dropping too many backends simultaneously.
2. Once all nodes run R2, keep legacy session readers/writers **across the full session lifetime and rollback window**.
3. Do not drop old DB columns or signing keys immediately.
4. Verify RTO/RPO, performance, and live session health before closing the change.
5. Schedule a separate **contract release** to retire legacy readers/fields once evidence proves zero old consumers remain.

### When to Halt or Roll Back

Define concrete rollback triggers beyond "errors happened":

- Session deserialization failure rate exceeds threshold.
- Canary login success or 403 CSRF rates breach SLOs.
- Cart/draft validation mismatches, revision conflicts, or data loss.
- HTTP p99, 5xx, queue depths, or GC/Metaspace regress past baseline over a window.
- DB migration breaks backward compatibility.
- A node outage leaves survivors below N-1 capacity.

**Never automatically roll back to R1** if R2 already persisted state R1 cannot read: a binary rollback spreads failures wider. Instead, route traffic to healthy R2/roll forward, stop incompatible writes, or execute an approved data migration/backfill.

## 18. Rolling in Kubernetes: Probes, `EndpointSlices`, and Termination

In Kubernetes, `Deployment` uses `maxSurge` and `maxUnavailable` to bound concurrent new and old Pods. Illustrative snippet:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-tomcat
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: shop-tomcat
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: shop
          image: registry.example.test/shop/tomcat:r2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /shop/internal/live
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /shop/internal/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /shop/internal/live
              port: http
            periodSeconds: 15
            timeoutSeconds: 2
~~~

**Incomplete Deployment:** omits `resources`, `serviceAccount`, `securityContext`, env/Secrets, volumes, `imagePullPolicy`, Service/Ingress, `PodDisruptionBudget`, and graceful shutdown config. `registry.example.test` is a sample registry; the app must provide `/shop/internal/live`. Always define `resources.requests/limits` and security hardening before real use.

Kubernetes marks terminating Pod endpoints `ready=false` in `EndpointSlice` per current semantics. However, route updates are not instantaneous across all Ingresses, gateways, connection pools, or clients; existing sockets stay open. `terminationGracePeriodSeconds` caps total shutdown hook time—it does not guarantee every request or WebSocket finishes.

### What Is Needed Beyond Probes?

- App/Tomcat handles `SIGTERM`, finishes in-flight work, and cleans up resources within the deadline.
- For **draining before kill**, combine `preStop` hooks or coordinated rollout steps; `sleep 10` alone never guarantees session migration.
- `PodDisruptionBudget` limits voluntary evictions, yet **never** creates capacity on an overloaded cluster.
- `maxUnavailable=0` governs Deployment rolling availability—it never checks DB/session store headroom or guarantees zero 5xxs.
- Autoscalers can scale in pods holding live sessions/WebSockets; apply identical drain/reconnect lifecycles as rolling deploys.
- If sessions reside in pod-local heap/filesystems, Pod replacement drops sessions even while the Kubernetes Service stays green.

### Never Use Readiness to Check Every DB Migration Per Request

Readiness probes fire continuously; running schema migrations or heavy SQL scans per probe overloads the DB and can mark all Pods not-ready simultaneously. Run migrations as dedicated release-pipeline steps; keep readiness focused on minimal startup/dependency gates.

## 19. HAProxy: Shifting a Server to Drain and Back

HAProxy's Runtime API supports `ready`, `drain`, and `maint` states. Per docs:

| State | Receives Normal Traffic? | Health Checks? | Purpose |
|---|---|---|---|
| `ready` | Yes | Yes | Normal serving |
| `drain` | Removed from normal new traffic distribution | Yes | Allows draining/persistent traffic per policy |
| `maint` | No | No | Node maintenance |

**Lab-only example using a secured HAProxy Runtime API socket:**

~~~bash
# Assumes HAProxy is configured with a private admin UNIX socket.
# Never run in production without an approved change/runbook.
echo "set server shop_backend/tomcat_a state drain" |
  sudo socat stdio /run/haproxy/admin.sock

# Once node is redeployed and passes readiness checks:
echo "set server shop_backend/tomcat_a state ready" |
  sudo socat stdio /run/haproxy/admin.sock
~~~

`shop_backend/tomcat_a` and socket path are **examples**—match real backend/server names. `drain` does not immediately sever persistent sessions or WebSockets; sticky/connection behavior depends on version/cookie rules. Watch connections and in-flight requests before stopping Tomcat.

Important: Runtime API updates live **in HAProxy's memory**, not persisted to config files. Reloading/restarting HAProxy resets states per config/ops policy. Release controllers must keep runtime states aligned with config management and true readiness—never treat one drain command as durable across restarts.

### Avoiding Duplicate Requests on Proxy Retries

A POST to R1 can commit to the DB right before the LB connection breaks during R1's drain/kill. If the LB retries that POST to R2 without idempotency, users get duplicate orders.

Design safeguards:

- Graceful drains that do not abruptly sever running requests.
- Aligned timeout/deadline propagation across LB/Servlet/DB.
- `Idempotency-Key` on side-effecting operations with deduplication **in the authoritative store** via unique constraints/transactions.
- Never auto-retry non-idempotent requests without explicit business contracts.
- Request/correlation IDs tracing both R1 and R2 without logging session tokens.

## 20. WebSockets/SSE and Background Jobs Across Version Transitions

WebSocket connections bind to **one socket on one node**. The LB cannot transfer an open WebSocket from R1 to R2 preserving TCP/WebSocket state. During draining, clients should:

1. Receive a meaningful close frame while the link remains open; on crashes, detect disconnect/timeout.
2. Reconnect using exponential backoff and jitter.
3. Re-authenticate, resubscribe, and re-verify permissions.
4. Resume missed events via sequence/ACK/replay or fetch a fresh snapshot.
5. Handle message schema changes between R1 and R2 during the mixed window.

SSE is similarly a long-lived HTTP stream requiring deadlines, draining, and `Last-Event-ID` resumption when events matter. Rolling session state never preserves open sockets, in-flight streams, or local subscription registries.

### Scheduled Jobs and Consumers

While R1 and R2 coexist, scheduled jobs can run **twice** if both WARs start schedulers. Jobs reading/writing old and new DB schemas can collide. Enforce clear ownership:

- Leader election/leases with fencing tokens or cluster-coordinated job schedulers.
- Message broker consumer groups / partition ownership.
- Transactional outboxes and idempotent handlers for critical events.
- Safe job draining/handover before stopping a node—never let R1 keep running an old job after R2 took over.
- Test retry/failover when a job commits before sending its ACK.

Never coordinate leadership across JVMs with `static boolean isLeader` in a WAR—static fields exist strictly per process/classloader.

## 21. Observability Dedicated to Mixed-Version Session Rollouts

CPU/GC and HTTP 5xx alone **miss** session compatibility bugs. R2 might drop carts while returning HTTP 200 or spawning blank sessions silently. Instrument the **session reader/writer and business layers**.

| Group | Metric or Event to Track | Meaning |
|---|---|---|
| Node/release | Live backends by `release`, readiness transitions, drain state | Real R1/R2 coexistence window |
| Session lifecycle | Active/created/expired/rejected sessions, invalidations | Session churn/loss on node switches? |
| Serialization | Serialization/deserialization errors by exception class | Class/UID/format mismatches |
| Session schema | Reads/writes by `schema_version`, unknown version counts | Which formats R1/R2 actually use |
| Migration | Legacy-to-current migration successes/failures, migration lag | When is it safe to contract? |
| Concurrency | Revision conflicts, CAS retries, stale-write rejections | Lost-update risks across versions? |
| Authentication | Login successes, forced re-logins, CSRF 403s, token failures | Session drops or security regressions? |
| Business continuity | Cart mismatches, draft recoveries, duplicate order counts | Real user data loss/corruption? |
| Replication/store | Replication errors, pending bytes, store latency, expirations | Are backups updated before failover? |
| LB/Kubernetes | Healthy backend counts, traffic per release, terminating endpoints | Routing/draining following plan? |
| JVM/Tomcat | Heap, GC pauses, `threadsBusy`, request p95/p99 | Did the new release shrink capacity? |

### Illustrative Metric Naming

~~~text
# Illustrative names/tags requiring custom instrumentation, not Tomcat built-ins.
session_schema_reads_total{release="R2",schema="v1"} 1500
session_schema_reads_total{release="R2",schema="v2"}  400
session_deserialization_failures_total{release="R2",reason="InvalidClassException"} 3
session_revision_conflicts_total{release="R2"} 9
session_forced_relogins_total{release="R2"} 12
rolling_backend_ready{release="R1",node="tomcat-a"} 1
rolling_backend_ready{release="R2",node="tomcat-b"} 1
~~~

Never put `JSESSIONID`, usernames, emails, cart IDs, or request IDs in metric labels—that leaks PII and explodes series cardinality. Use bounded labels like release, node, schema version, normalized exception class, feature category, or outcome.

### Secret-Free Diagnostic Logs

~~~json
{
  "timestamp_utc": "2026-11-28T09:07:10Z",
  "event": "session_schema_incompatible",
  "release": "R2",
  "node": "tomcat-b",
  "schema_seen": "v3",
  "schema_supported": ["v1", "v2"],
  "failure_class": "UnsupportedSessionSchema",
  "request_correlation_id": "req-example-0042"
}
~~~

Always redact production events: never log raw serialized bytes, `JSESSIONID`, auth tokens, `Principal` objects, or full user attributes. Correlation IDs are trustworthy for log stitching only when generated/validated at a trust boundary—never accept arbitrary oversized client strings.

### Add Correctness Guardrails

A rollout can fail even while all JVMs look green if:

- R2 succeeds reading session schema v1 yet produces wrong cart data.
- R2 begins writing schema v3 while R1 only understands up to v2.
- Session invalidations or forced re-logins spike.
- CSRF failures jump on one release while staying flat on the other.
- Two committed transactions share one business idempotency key.

Monitor **business invariants**, not merely HTTP status codes.

## 22. Two-Version Compatibility Test Matrix

Before touching production, run integration tests on **real R1 and R2 artifacts**, not just isolated unit tests inside R2.

### Basic Read/Write Matrix

| Writer | Reader | Test Data | Expectation |
|---|---|---|---|
| R1 | R1 | Session schema v1 | Baseline intact |
| R1 | R2 | Legacy logged-in / cart session | Reads, processes, zero data loss |
| R2 | R2 | New session/schema | Reads/writes accurately |
| R2 | R1 | State written by R2 in mixed window | Readable if forward compatibility promised |
| Concurrent R1 and R2 | R1/R2 | Two requests edit same cart | Zero lost updates; revision conflicts handled |
| R1 → R2 → R1 | R1 | Canary then rollback | Auth/cart/CSRF remain valid |
| R2 → R1 → R2 | R2 | Back-and-forth failover | Zero state corruption |
| R1 serializes | R2 deserializes | Invalid/missing/extra fields | Safe fallback or controlled rejection |

### Lifecycle Scenarios

1. Session created on R1 pre-deploy remains valid when R2 turns ready.
2. Sliding session renewals extend TTL until late in rollout.
3. Session lives only on A's heap; A drains and B lacks replicas.
4. `DeltaManager` async replication still pending when A crashes.
5. `BackupManager` backup node lacks the matching Context version.
6. Session persisted on shutdown/reload, then restored under R2.
7. Session carries a non-`Serializable` object.
8. Same Java class name with changed UID/fields.
9. R2 writes unknown future schema, R1 reads back—verify R1 does not overwrite with empty defaults.
10. Auth `Principal` fails restore even while cart survives.
11. Login rotates session ID per policy and invalidates old cookie.
12. CSRF token/repo from R1 accepted or safely transitioned by R2.
13. Rollback after DB expanded but before contract.
14. Rollback after R2 wrote new enum/status values.
15. Replica partitioned; test split-brain/lost updates per store contract.
16. Multiple browser tabs sending requests in the same session.
17. Both versions running schedulers/consumers simultaneously.
18. Long-lived WebSocket/SSE disconnected and reconnected to the other release.
19. Pod receives `SIGTERM` after POST commits yet before response sends.
20. LB and session store degrade simultaneously; measure real RTO/RPO.

### Tests Must Assert Business State

Scripts asserting only `HTTP 200` miss silent bugs. Assert:

- Session user ID and tenant match verified auth context.
- Cart ID stays valid with zero lost or duplicated lines/quantities.
- CSRF/roles are never silently reset to bypass protections.
- Session expiration/invalidation propagates consistently.
- Revisions increment properly; optimistic conflicts never overwrite silently.
- Retried requests with an idempotency key create zero duplicate transactions.
- Responses and logs leak zero session secrets.

## 23. Testing Sessions over HTTP Across Two Lab Backends

Test apps should expose **staging/private-network-only** endpoints such as:

| Lab Endpoint | Behavior |
|---|---|
| `POST /shop/test-session/cart` | Creates/updates synthetic cart in session |
| `GET /shop/test-session/cart` | Returns cart ID, revision, filtered test data |
| `GET /shop/internal/release` | Returns release ID and node ID, zero secrets |
| `GET /shop/internal/ready` | Returns 200/503 per readiness |

Never deploy test endpoints to public production. Run tests against a staging clone of the WAR with auth and synthetic data.

### Testing with a Cookie Jar

~~~bash
# Use only in staging with valid DNS/TLS.
BASE="https://app-staging.example.test/shop"
COOKIE_FILE="/tmp/tomcat-rolling-cookies.txt"

# Hit R1 node via prepared LB rule/canary cohort.
curl --fail-with-body --show-error --silent \
  --cookie-jar "$COOKIE_FILE" \
  "$BASE/test-session/cart"

# Reuse the same cookie after switching traffic rules to hit R2.
curl --fail-with-body --show-error --silent \
  --cookie "$COOKIE_FILE" \
  "$BASE/test-session/cart"
~~~

This assumes `GET` reads state; `POST` examples are omitted because staging bodies, CSRF, and auth differ per app. Use controlled cohort routing/LB rules to target R1 vs. R2—arbitrary `Host` overrides don't guarantee backend selection.

Cookie jars hold real session tokens even in staging. Never commit cookies into repos or public CI artifacts; restrict file permissions, delete on cleanup, and never print contents to console logs.

### Forcing a `ClassNotFoundException` in Lab

In the lab, have R2 write an optional session attribute of a class **existing only in R2**, then route the session to R1. Observe how your Manager/store handles deserialization—expect the test to catch the fault rather than assuming production is safe. Replace it with a versioned/stable DTO representation and verify the error disappears while business state survives.

**Never feed untrusted Java serialized bytes into a session store to "test" arbitrary deserialization.** Use objects produced by your lab WAR fixture inside a secured store.

### Testing Rollback

1. Run R1, create a v1 session, and write cart revision 10.
2. Deploy R2 canary and read cart revision 10.
3. Have R2 write cart revision 11 in the compatible format.
4. Roll routing back to R1 and read cart revision 11.
5. If R1 errors or drops back to revision 10, the contract **FAILS**.
6. On failure, fix schemas, dual-writes, or cohort isolation rather than relaxing assertions.

Automate this check in CI/staging whenever DTOs, security contexts, serializers, or DB mappings change—never wait for a production failover to discover incompatibility.

## 24. Troubleshooting by Error and Symptom

| Symptom / Log | Possible Cause | What to Check |
|---|---|---|
| `InvalidClassException` | Mismatched `serialVersionUID`/class serialization | R1/R2 JAR hashes, UID/field diffs, classloaders |
| `ClassNotFoundException` on restore | Session contains class unique to other release | Session attributes, WAR/dependency runtime, package names |
| `StreamCorruptedException` or deserialization failure | Differing codecs/bytes or corrupted store data | Serializer versions, storage integrity, safe tracing |
| `ClassCastException` after restore | Attribute type changed; app casts directly | Key → type contract and reader fallbacks |
| `Null`/0 after deserialization with HTTP 200 | New field reading defaults from legacy session | Validation/defaults, business invariants |
| Cart loses items across two nodes | Lost update in shared store/replication | Revisions/CAS, parallel requests, dirty tracking |
| Login loop post-rollout | Auth/principal serialization, token keys, cookie path/scheme | Realm, `persistAuth`, security framework, proxy headers |
| POST 403 post-rollout | Version mismatch in CSRF repo/tokens | CSRF session data, filter edits, `SameSite` |
| Users logged out when A dies | Sticky local sessions without replicas | Manager, affinity, failover, and RPO policies |
| Session survives yet roles are wrong | Auth schema semantic mismatch | Service authorization, migration/security audits |
| R2 healthy yet `/cart` returns 500 | R2 reader fails on stored session schema | Schema version metrics, stack traces |
| Rollback to R1 triggers more errors | R2 already wrote new format/DB schema | Halt writes, check compatibility gate, consider roll-forward |
| Tomcat membership healthy, data not replicating | Missing `distributable`/non-`Serializable`/dirty tracking | `<distributable/>`, Manager logs, `ReplicationValve` |
| Mixed nodes with same app fail state transfers | `DeltaManager` homogeneous requirement violated | Versions/deploy topology and store choice |
| 502/503/504 during drains | LB route propagation, timeouts, premature stop | In-flight work, drain state, readiness/`EndpointSlice` |
| p99 spikes on remaining nodes | Missing N-1 capacity, DB pool bottleneck | Busy connectors, CPU/GC, DB connections |
| WebSocket reconnect storm | Too-fast drain/kill, missing jitter | Client retry backoff, LB tunnel timeouts |
| Deploy finished yet legacy schemas linger | Sliding TTLs, inactive stored sessions | Session ages, migration-on-read, retention |
| Auth/cookies stay valid post-logout | Unsynchronized token/session revocation | Shared revocation state and expiry policies |
| Zero error logs yet data is wrong | Reader fallback returns silent defaults | Contract tests, mismatch metrics, state validation |

### Rules for Handling Serialized State Errors

If the app encounters an unsupported format/schema:

1. **Never overwrite** the legacy key with an empty object just to return HTTP 200.
2. Log a redacted event, increment metrics, and tag release/schema IDs.
3. Separate auto-migratable cases from those requiring re-login/recovery.
4. Never run unsafe deserialization on payloads outside trust boundaries.
5. For critical business state, preserve protected originals and restore from authoritative stores.
6. Halt the rollout if errors breach compatibility/SLO thresholds.

Silently dropping carts or altering permissions is far more dangerous than a controlled, alerted error. On auth/security mismatches, failing closed with safe re-authentication beats fabricating an authenticated session from incomplete data.

## 25. Securing Session Data and Deserialization

Serialized sessions can hold user/tenant IDs, auth context, CSRF material, draft forms, and cart metadata. Whether stored in a Tomcat cluster, Redis/JDBC, or files, treat them as **sensitive data**.

### Operational Principles

- Grant session read/write access strictly to authorized cluster members and store clients.
- Protect replication channels/private networks with TLS/VPN/IPsec per threat model; never expose Tribes listeners, JMX, Managers, or session stores publicly.
- Use dedicated least-privilege credentials for exporters and automation—never grant deploy/admin rights just to read metrics.
- Never log raw access tokens, passwords, private keys, or full session objects in structured logs.
- Never return full schema/deserialization stack traces in HTTP responses to external clients.
- Never let clients specify Java class names or submit Java serialized bytes for arbitrary server deserialization.
- Enforce payload size caps, validation, TTLs, memory budgets, and per-tenant quotas on session state.
- Apply framework-standard session fixation defense, CSRF, authorization, and cookie flags.
- Maintain bidirectional compatibility during signing-key and cookie TTL/rotation windows in rollouts.
- Protect `SESSIONS.ser`, `.hprof`, JFR, and debug dumps that may hold PII or secrets.

Tomcat Managers offer filters like `sessionAttributeNameFilter` and `sessionAttributeValueClassNameFilter` to constrain serialized/restored attributes and class names. Configure and test them carefully, yet **never treat them as a substitute for deserializing strictly from trusted sources, restricting object graphs, and patching frameworks/JDKs**. A class-name regex is not a sandbox against all Java deserialization vulnerabilities.

### Never Let Schema Migration Become an Authorization Bypass

Suppose R1 stores `role="VIEWER"` while R2 adds `isAdmin=true`. If R2 treats missing fields as `true` for "compatibility," legacy sessions gain unintended admin rights. Always default security fields to **fail closed / least privilege**, pulling authoritative permissions from the identity/authz store rather than inferring privilege from a new session Boolean.

Never switch tenants or grant permissions merely because a serialized object parsed cleanly. Post-migration validation matters as much as clean byte decoding.

## 26. Deciding Between Rollback and Roll-Forward When New-Version Data Exists

Every release plan needs a **data rollback boundary**: the point where R2 begins writing state R1 can no longer read. Without checking that boundary, automation cannot act safely based on 5xx counts alone.

| Situation | Preferred Option to Evaluate | Notes |
|---|---|---|
| R2 newly deployed, hasn't written new format | Roll back routing/binary to R1 | Still check auth/cookies and DB edits |
| R2 wrote new state, yet R1 reads it cleanly | Rollback likely feasible | Test both sessions and DB schemas under load |
| R2 wrote new state R1 cannot read | Stop incompatible writes, roll forward hotfix or controlled migration | Blind rollback expands failures |
| Sessions local-only and old node gone | Re-login / restore from authoritative store | Never promise recovery of unbacked state |
| Session store corrupted or compromised | Isolate store/credentials, run forensics, restore clean | Never rehydrate suspicious blobs |
| DB schema already dropped R1 fields | Forward-fix/migrate or restore per DB runbook | Reverting R1 binary won't recreate dropped columns |
| Only R2 canary errors; R1 cohort healthy | Freeze canary, keep R1 pool healthy | Audit whether R2 touched shared state |

### Incident Runbook

1. **Halt rollout expansion.** Keep enough healthy nodes for N-1 capacity; never restart the whole cluster.
2. Pinpoint affected nodes, WAR releases, session schemas, and serializers/stores.
3. Use redacted metrics/logs to estimate impacted sessions and when R2 began writing.
4. Verify whether R1 can still read R2 state via a canary probe **on anonymized/fixture data**—never guess.
5. If incompatible, stop bad writes or isolate the canary cohort per runbook while preserving store snapshots with proper access controls.
6. Rely on authoritative databases for critical business state rather than reconstructing orders from broken session objects.
7. Decide rollback vs. roll-forward vs. migration using your compatibility matrix and data-loss policy with sign-off.
8. Retain/revoke signing keys per plan; never invalidate all live sessions unless security requires it.
9. Deploy the fix to one canary node, test login/CSRF/cart/concurrency/failover, then widen traffic.
10. Monitor forced re-logins, schema errors, cart revisions, business errors, and p99 until stable.
11. Hold a postmortem covering data compatibility gates, migration tests, metrics, and rollback safety.

**Never run ad-hoc migration/deserialization scripts straight on the production session store to "patch a record"** without backups, validation, and change control. Bulk scripts can emit millions of writes, trigger cache evictions, spike networking, or wipe expiration TTLs.

## 27. Pre-Release Checklist for Rolling Deployments

- [ ] Confirmed whether the app uses server-side `HttpSession`, stateless cookies, or a framework store.
- [ ] Inventoried all session attributes and associated Java classes/serializers.
- [ ] Verified actual active Manager: `StandardManager`, `DeltaManager`, `BackupManager`, `PersistentManager`, or external store.
- [ ] Verified default `StandardManager.pathname` in your Tomcat version; never assumed restart persistence.
- [ ] Established contracts for R2 reading R1 state and (if rolling back) R1 reading R2 state.
- [ ] Tested `serialVersionUID`/class names/field types without skipping semantic compatibility tests.
- [ ] Kept `Connection`, `EntityManager`, proxies, and bloated graphs out of sessions.
- [ ] Backed critical session state with an authoritative store, keeping only small IDs/DTOs in `HttpSession`.
- [ ] Implemented schema versions, validation, fallbacks, unknown-schema rules, and revision/CAS on external stores.
- [ ] Handled lost updates when multiple tabs or versions write concurrently.
- [ ] Applied expand → migrate → contract to schema changes with migration-progress metrics.
- [ ] Kept DB schemas compatible across R1/R2, deferring column/enum drops past the rollback window.
- [ ] Accounted for TTLs/sliding renewals and backup retention before retiring legacy readers.
- [ ] Tested auth `Principal`s, SSO, CSRF, and cookie attributes across mixed-version nodes.
- [ ] Supported controlled rollover of signing/encryption keys and token validation.
- [ ] Preserved fail-closed security semantics without weakening defaults or disabling CSRF checks.
- [ ] Reviewed version-specific migration guides for Tomcat 9→10.1→11 and tested `javax`/`jakarta` compatibility.
- [ ] For Tomcat clusters, verified `DeltaManager` homogeneous assumptions and topology fit.
- [ ] For `BackupManager`, verified backup nodes deploy compatible WARs and deserialize state cleanly.
- [ ] Secured cluster channels/membership and session stores off the public Internet.
- [ ] Instrumented session serialization/replication failure metrics and redacted logs.
- [ ] Tested LB sticky/cohort routing failover without unintended version mixing.
- [ ] Verified N-1 capacity across Servlet threads, JVM heap, DB pools, and session store throughput.
- [ ] Gated readiness on R2 understanding live session schemas and critical dependencies being healthy.
- [ ] Coordinated draining so processes never terminate before in-flight requests finish within deadlines.
- [ ] Added WebSocket/SSE client reconnect/resume and safe background consumer/job handover.
- [ ] Protected critical POSTs with idempotency so proxies never blindly retry committed writes.
- [ ] Aligned Kubernetes `maxSurge`/`maxUnavailable`, probes, termination hooks, and PDBs with topology.
- [ ] Audited HAProxy Runtime API / LB edits with proper access controls and config persistence.
- [ ] Split canary dashboards by R1/R2 tracking session schemas and business correctness.
- [ ] Passed R1→R2, R2→R1, concurrent-edit, crash, restart, redeploy, and rollback tests.
- [ ] Documented rollback vs. roll-forward rules if R2 writes state unreadable by R1.
- [ ] Prepared rollback artifacts, migration rollback gates, owners, and on-call runbooks.
- [ ] Scheduled legacy support removal only after real session/rollback lifetimes expire.

## Conclusion

A rolling deployment on Tomcat is far more than swapping WARs or Pods one by one and waiting for LB health checks to return `200`. When an app relies on `HttpSession`, version transitions happen on **live data**: the new release must read old sessions, the old release may have to read new state during failover or rollback, and both may write concurrently to shared stores. Java Serialization, `serialVersionUID`, Tomcat clustering, and sticky sessions **do not automatically guarantee semantic compatibility or consistency**.

Reliable rollouts start with compact, stable session contracts, critical state in authoritative stores, versioned schema evolution, bidirectional testing, and expand → migrate → contract discipline. Operationally, they require readiness/draining, N-1 capacity, canary/cohort affinity, graceful shutdowns, session-schema/error metrics, and rollback boundaries rooted in **data compatibility** rather than binaries alone. Only with verified mixed-version, failover, and rollback test evidence can an organization safely cut downtime while preserving user sessions, access controls, and transactions.

## References

- [Apache Tomcat 11 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — ClusterManager Component](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster-manager.html)
- [Apache Tomcat 11 — Manager Component, persistence and session filters](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html)
- [Apache Tomcat 11 — Cluster Component](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster.html)
- [Apache Tomcat 11 — Engine jvmRoute](https://tomcat.apache.org/tomcat-11.0-doc/config/engine.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat — Migration Guide to Tomcat 11.0](https://tomcat.apache.org/migration-11.0.html)
- [Apache Tomcat — Migration Guide to Tomcat 10.1](https://tomcat.apache.org/migration-10.1.html)
- [Jakarta Servlet 6.1 Specification — Distributed Environments and Sessions](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html)
- [Jakarta Servlet 6.1 — HttpSessionActivationListener](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSessionActivationListener.html)
- [Java SE 17 — Object Serialization Specification, Versioning of Serializable Objects](https://docs.oracle.com/en/java/javase/17/docs/specs/serialization/version.html)
- [HAProxy Runtime API — set server state ready/drain/maint](https://www.haproxy.com/documentation/haproxy-runtime-api/reference/set-server/)
- [HAProxy Runtime API — In-memory changes](https://www.haproxy.com/documentation/haproxy-runtime-api/)
- [Kubernetes — Pod Termination Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)
- [Kubernetes — Deployment Rolling Updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Configure Startup, Readiness, and Liveness Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
