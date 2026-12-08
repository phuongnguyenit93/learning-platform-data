# The `distributable` Requirement and Serializable Data

In a Java web system running on **Apache Tomcat**, scaling from one node to two or more is not as simple as placing a load balancer in front of identical WARs. The application may still run fine on each individual node while users lose shopping carts, get forced to log in again, or see inconsistent results whenever a node holding an HTTP session fails. One of the root causes is **session state that was not designed to be distributable**, or **`HttpSession` attributes that cannot serialize** across JVM and application-version boundaries.

Jakarta Servlet provides the `<distributable/>` declaration in the deployment descriptor to indicate that a web application is designed for a distributed environment. However, **this declaration does not create a cluster, enable replication, or guarantee zero-loss failover by itself**. Tomcat still requires Manager/Cluster configuration or an external session store, routing rules, compatible application deployments across nodes, and testing under realistic failure conditions.

This lesson focuses on the relationship between `<distributable/>`, `HttpSession`, `java.io.Serializable`, **object graphs**, Tomcat `DeltaManager`/`BackupManager`, sticky sessions, passivation/activation, Java serialization compatibility, rolling deployments, and session data security. Examples use Tomcat 10.1 / Jakarta Servlet 6.0 and Java 17; for Tomcat 9, use `javax.servlet` instead of `jakarta.servlet`. Consult the documentation of your **exact deployed Tomcat/Manager version** for cluster config details, `Serializable` constraints, and lifecycle notifications.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the meaning and boundaries of `<distributable/>`.
2. Describe the relationship among HTTP sessions, session managers, load balancers, and Tomcat nodes.
3. Distinguish an object implementing `Serializable` from **an entire session attribute graph capable of serializing cleanly**.
4. Identify object types that must not go into sessions, such as JDBC `Connection`, `InputStream`, `Thread`, requests/responses, and beans holding services.
5. Design small, stable session DTOs independent of runtime resources.
6. Understand the role of `serialVersionUID`, schema compatibility, and class changes during rolling deployments.
7. Differentiate `DeltaManager`, `BackupManager`, sticky routing, and external session stores.
8. Explain cases where replication lags, sessions go stale, updates are lost, or failover misses expectations.
9. Apply appropriate session lifecycle listeners, invalidation, expiration, and security policies.
10. Plan tests for serialization, restarts, node failures, version skew, concurrent requests, monitoring, and production hardening.

## 2. Context: An Application Running Well on One Tomcat Node

Suppose an e-commerce app has `shop.war` and stores a shopping cart in the session:

```text
Browser
  Cookie: JSESSIONID=ABC...
        |
        v
     Tomcat A
     /shop.war
        |
        v
    HttpSession
      cartItems = [...]
```

With only one Tomcat, every valid request in the same session reaches that app's Manager. Unless session persistence across restarts is configured, stopping the process loses sessions, though while the node runs users rarely notice an issue.

When scaling out to two Tomcat nodes:

```mermaid
flowchart TB
    B["Browser<br/>JSESSIONID"]
    LB["Load balancer"]
    A["Tomcat A<br/>Session Manager A"]
    C["Tomcat B<br/>Session Manager B"]
    B --> LB
    LB --> A
    LB --> C
```

If sessions exist only in A's heap, requests hitting B may not find the matching state. Even if the load balancer always pins the client to A, **losing or draining A** can still drop user sessions. Therefore, separate **routing continuity** from **state availability**.

## 3. `distributable` Is a Web Application Contract

Jakarta Servlet defines a declaration indicating that an application can run in a distributed environment. In `WEB-INF/web.xml`, the element:

```xml
<distributable/>
```

signals that the application is designed so the container can distribute processing across multiple JVMs per the Servlet specification and container rules.

This imposes constraints on **session attributes** and state usage. Specifically, objects stored in sessions must follow the distribution model supported by the container/Manager; the app must never assume Java references in node A's heap automatically exist intact on node B.

However, `<distributable/>` is **not**:

- A switch that automatically starts a Tomcat cluster.
- A guarantee that every request in a session can hit any node without routing rules.
- A way to migrate threads, JDBC Connections, or open sockets between JVMs.
- A guarantee of linearizable consistency for every session attribute.
- Proof that the application lacks static/thread-local data or local caches.
- A substitute for backups, disaster recovery, or durable persistence.

Properly understood: it is a **deployment contract and prerequisite**, not the high-availability solution itself.

## 4. Declaring It Properly in the Deployment Descriptor

Example `WEB-INF/web.xml` for Tomcat 10.1 / Jakarta Servlet 6.0:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      https://jakarta.ee/xml/ns/jakartaee
      https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <display-name>Shop web application</display-name>

    <distributable/>

    <session-config>
        <session-timeout>20</session-timeout>
        <cookie-config>
            <http-only>true</http-only>
            <secure>true</secure>
        </cookie-config>
    </session-config>

</web-app>
```

This example targets a public HTTPS app where `Secure` cookies apply; internal backend HTTP connections require network protection and proper TLS termination handling at the reverse proxy. Setting `Secure` makes browsers transmit the cookie only over connections meeting browser security rules—it does not encrypt Tomcat ↔ cluster traffic.

For Tomcat 9, use the corresponding Servlet schema/namespace instead of copying the Jakarta 6.0 descriptor verbatim. Never edit descriptors without verifying WAR packaging, Servlet features, and target runtime.

## 5. Three Distinct Pieces: Declaration, Replication, Routing

| Piece | Question It Solves | Who Configures It? |
|---|---|---|
| `<distributable/>` | Does the app declare it can run in a distributed environment? | WAR / deployment descriptor |
| Session Manager/cluster | Where is session state stored, replicated, or read from? | Tomcat administrator / application platform |
| Load balancer routing | Which node receives the client's request? | Nginx / Apache httpd / ingress / LB |
| Application data model | Are attributes serializable, compatible, and compact? | Developer |
| Backend persistence | Does business state persist durably outside sessions? | Application / data architecture |

A proper path looks like:

```mermaid
flowchart LR
    USER["Browser"]
    LB["Load balancer<br/>sticky routing"]
    A["Tomcat A"]
    B["Tomcat B"]
    REPL["Session replication / shared store"]
    USER --> LB
    LB --> A
    LB --> B
    A <--> REPL
    B <--> REPL
```

If you only add `<distributable/>` without configuring clustering or a shared store, state stays node-local. If you enable replication yet the session graph fails to serialize, failover still breaks.

## 6. Why `HttpSession` Differs from Ordinary JVM Objects

`HttpSession` is a container-managed session abstraction scoped to a web application. Apps interact via:

```java
HttpSession session = request.getSession(false);

if (session != null) {
    Object value = session.getAttribute("cart");
    session.setAttribute("lastPage", "/cart");
}
```

Behind this interface, the Tomcat Session Manager stores attributes in internal structures. For replication or persistence, the Manager must encode session data so the receiving side can reconstruct a matching object graph.

**Not every object used during a request must be `Serializable`.** Only state crossing the session replication/persistence boundary must conform to the serialization mechanism. Conversely, calling `setAttribute()` does not mean the object has already been copied to every node.

## 7. What `Serializable` Is—and Is Not

In Java, `java.io.Serializable` is a marker interface for Java Object Serialization:

```java
public final class CartState
        implements java.io.Serializable {
    private static final long serialVersionUID = 1L;

    private final String currency;
    private final int itemCount;

    public CartState(String currency, int itemCount) {
        this.currency = currency;
        this.itemCount = itemCount;
    }
}
```

Merely declaring `implements Serializable` **does not guarantee every reachable field serializes cleanly**. An object may hold a field referencing a non-serializable object, throwing `NotSerializableException` during deep graph traversal.

Moreover, `Serializable` does **not** guarantee:

- That data contains no secrets.
- That serialized byte size is small.
- That the format stays compatible across all versions in a rolling deploy.
- Thread safety or concurrent update safety.
- That the object is safe to retain in heap long term.
- That untrusted payloads can be deserialized safely.

Never treat Java serialization as safe by default for untrusted inputs or inter-service data exchange.

## 8. Object Graphs: One Non-`Serializable` Field Can Break the Entire Session

Suppose:

```mermaid
flowchart TD
    S["HttpSession"]
    C["CartState implements Serializable"]
    L["ArrayList<CartLine>"]
    LINE["CartLine implements Serializable"]
    FILE["UploadHandle / InputStream<br/>not Serializable"]
    S --> C --> L --> LINE --> FILE
```

If `CartLine` holds an `InputStream` or non-serializable resource handle in a serialized field, serialization can fail even though both `CartState` and `CartLine` implement `Serializable`.

The rule to verify is **transitive serializability** across the entire graph, including nested lists/maps, collection elements, custom comparators, callbacks, closures, and indirectly held references. Do not inspect only declared field types: a field typed `Object value` can hold a non-serializable runtime type.

While standard JDK collections often support `Serializable` when their elements do, never assume arbitrary custom collections, views, comparators, or framework proxies serialize cleanly.

## 9. Designing Compact, Runtime-Independent Session DTOs

Example DTO dedicated to cart state—holding no JPA entities, JDBC connections, or Spring services:

```java
package com.example.shop.session;

import java.io.Serializable;
import java.util.ArrayList;
import java.util.List;

public final class CartState implements Serializable {
    private static final long serialVersionUID = 2L;

    private final List<String> skus;
    private final long version;

    public CartState(List<String> skus, long version) {
        if (skus == null || skus.size() > 50) {
            throw new IllegalArgumentException("Invalid cart size");
        }
        this.skus = new ArrayList<>(skus);
        this.version = version;
    }

    public List<String> getSkus() {
        return new ArrayList<>(skus);
    }

    public long getVersion() {
        return version;
    }

    public CartState addSku(String sku) {
        if (sku == null ||
            !sku.matches("[A-Z0-9-]{1,32}") ||
            skus.size() >= 50) {
            throw new IllegalArgumentException("Invalid SKU/limit");
        }

        List<String> updated = new ArrayList<>(skus);
        updated.add(sku);
        return new CartState(updated, version + 1);
    }
}
```

Characteristics:

- Both the class and `ArrayList<String>` serialize via standard Java Object Serialization.
- Caps SKUs at 50 to bound memory and replication payload size.
- Tracks `version` to illustrate optimistic versioning; **a version field alone does not prevent cross-node races**.
- Excludes `EntityManager`, `HttpServletRequest`, `Connection`, `InputStream`, file contents, or injected services.
- Copies lists defensively to prevent callers from mutating internal state; the getter returns a copy.

Production apps must add authorization/CSRF checks, idempotency, and concurrency policies; a serializable session DTO alone does not make concurrent cart edits race-free.

## 10. Objects That Must Never Be Placed in `HttpSession`

| Object / Data Type | Risk |
|---|---|
| `java.sql.Connection` / `DataSource` | Cannot migrate as a live connection to another node |
| `HttpServletRequest` / `HttpServletResponse` | Bound to a single request/lifecycle |
| `Thread`, `ExecutorService`, `Future` | Local execution state; cannot migrate execution |
| `InputStream`, `OutputStream`, sockets, file handles | Bound to OS/connection resources on current node |
| JPA `EntityManager` / Hibernate `Session` | Stateful persistence context with lifecycle and proxies |
| Spring service/controller/repository beans | Huge dependency graphs, lazy proxies, runtime resources |
| File upload `Part` / `MultipartFile` | Large content/buffers, temporary resources |
| Large `byte[]` or full search result lists | Even if serializable, oversized and prone to data leaks |
| Raw security tokens/credentials | Expands leak surface when replicated/persisted; needs dedicated handling |

Put **identifiers, small validated data, and stable structures** into sessions. Store durable business data in databases or dedicated state systems, keeping only meaningful references in the session.

## 11. `transient`: Excluding Fields Does Not Restore Runtime State

Java provides the `transient` modifier to exclude a field from default serialization:

```java
import java.io.Serializable;

public final class SearchPreferences implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String language;
    private transient byte[] previewCache;

    public SearchPreferences(String language) {
        this.language = language;
    }

    public String language() {
        return language;
    }
}
```

After deserialization, `previewCache` is not restored by default serialization (usually `null`). This works fine for rebuildable caches, yet becomes dangerous if application logic expects the field to be populated.

Never slap `transient` on critical business dependencies just to "make a session `Serializable`." Instead, **separate DTOs from services and resource objects**. Specifically, a `transient DataSource` will not magically re-inject itself when deserialized on node B.

## 12. Test Actual Serialization Instead of Just Checking `implements Serializable`

In tests with synthetic data and size bounds, test object graphs with Java's `ObjectOutputStream`:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectOutputStream;

public final class SerializationProbe {

    public static byte[] serializeForTest(Object state)
            throws IOException {

        try (ByteArrayOutputStream bytes =
                new ByteArrayOutputStream();
             ObjectOutputStream out =
                new ObjectOutputStream(bytes)) {

            out.writeObject(state);
            out.flush();
            return bytes.toByteArray();
        }
    }
}
```

Example usage in a unit/integration test:

```java
CartState cart = new CartState(
    java.util.List.of("SKU-001", "SKU-002"), 1L);

byte[] encoded = SerializationProbe.serializeForTest(cart);

if (encoded.length > 16 * 1024) {
    throw new AssertionError("Cart state is unexpectedly large");
}
```

This test catches `NotSerializableException` or oversized payloads. Still, **serializing one instance successfully does not prove every runtime state works**, such as polymorphic fields or lazily populated caches.

This is **not a recommendation to use Java serialization on untrusted payloads**: never deserialize client-supplied bytes without strict security design and deserialization filters. And never serialize the entire session on every production HTTP request just to check it; CPU, allocation, and security costs are prohibitive.

## 13. `serialVersionUID`: Class Compatibility Checking

Java Object Serialization uses `serialVersionUID` to match sender and receiver class versions. On normal `Serializable` classes, declare it explicitly:

```java
private static final long serialVersionUID = 2L;
```

If node A and node B have mismatched `serialVersionUID` values, deserialization throws `InvalidClassException`. If omitted, the JVM computes a UID from class structure, so innocuous source/build edits can inadvertently change the UID.

**Keeping the same UID does not guarantee business compatibility.** Adding/removing fields, renaming classes/packages, changing types, or altering semantics can let deserialization succeed while violating the new version's invariants.

Design versioned contracts, defaults for new fields, migrations for long-lived data, and rolling deploy plans. Never tweak UIDs arbitrarily to "force" incompatible classes to read legacy state.

## 14. Rolling Deployments and Version Skew

In a Tomcat cluster, a rolling deployment creates a window where node A runs WAR `v1` while node B runs `v2`:

```mermaid
flowchart LR
    CLIENT["Browser session"]
    LB["Load balancer"]
    A["Node A<br/>shop.war v1"]
    B["Node B<br/>shop.war v2"]
    STATE["Serialized CartState"]
    CLIENT --> LB
    LB --> A
    LB --> B
    A --> STATE
    STATE --> B
```

If `v2` moves `com.example.CartState` to `com.example.checkout.CartState`, changes field types, or removes migration logic, node B may fail to deserialize A's state.

Your rollout plan should answer:

1. Which versions can coexist in the cluster?
2. Is the session schema backward/forward compatible during that window?
3. Is "session draining" needed before swapping the WAR?
4. Can state be represented stably as IDs + enums/primitives?
5. Can clients stay pinned to old nodes until sessions end?
6. Does critical data live solely in sessions and risk loss on deploy?
7. Do automated failover tests cover `v1` ↔ `v2`?

Never ship a breaking schema change simultaneously with replication changes without a rollback path.

## 15. Classloaders and Class Visibility During Deserialization

Tomcat normally assigns a dedicated **Webapp ClassLoader** per application. `CartState` may come from:

```text
shop.war
  WEB-INF/classes/com/example/shop/session/CartState.class

or

shop.war
  WEB-INF/lib/shop-session-model.jar
```

When node B deserializes, it needs the **exact compatible class version** inside `/shop`'s Webapp ClassLoader on B. Java serialization does not ship class bytecode or install JARs on the peer.

Failure modes:

- Node B lacks the WAR or runs a different Context.
- Package/class names changed across versions.
- Model JAR is missing or mismatched.
- Incompatible `serialVersionUID`.
- Nested classes/enums absent on the receiving node.
- Custom deserialization code relies on missing runtime resources.
- Classes loaded inconsistently between Common loader and WAR loader.

**Never "fix" missing classes by dumping all app JARs into `CATALINA_HOME/lib`**, as that breaks webapp isolation and causes class identity conflicts and leaks. Fix packaging and versioning properly.

## 16. Serializable Sessions Can Still Be Huge

A session holding a small `ArrayList<String>` serializes easily. A session holding an `ArrayList<OrderLine>` of 10,000 objects—even if all are `Serializable`—can produce megabyte-scale payloads.

Estimate:

```text
Serialized session size (assumed): 64 KiB
Active sessions per node:          20,000

20,000 × 64 KiB = 1,280,000 KiB
                ≈ 1,250 MiB payload
```

This counts serialized payload bytes only; **retained heap size differs from serialized size** due to object headers, alignment, references, compression, and buffer copies. Replication also allocates temporary byte arrays and network buffers while original objects stay live.

Never confuse "serializable" with "suitable for replication." Enforce a **bytes/session budget**, cap session counts, and measure actual traffic.

## 17. In-Place Mutations Are Not Always Detected for Replication

A common mistake:

```java
@SuppressWarnings("unchecked")
java.util.List<String> cart =
    (java.util.List<String>) session.getAttribute("cart");

cart.add("SKU-123"); // Mutates object in place.
```

Some replication Managers trigger on `setAttribute()` events or session dirty tracking; mutating an object in place **may go undetected** as a change needing replication. Result: node A sees the new SKU, while node B sees the old version after failover.

A more controllable pattern replaces state explicitly:

```java
CartState previous =
    (CartState) session.getAttribute("cart");

CartState next = previous == null
    ? new CartState(java.util.List.of("SKU-123"), 1L)
    : previous.addSku("SKU-123");

session.setAttribute("cart", next);
```

Even when calling `setAttribute()`, replication **is not necessarily synchronous** or guaranteed to commit across all nodes before the response returns. Understand your exact `DeltaManager`/`BackupManager` or external store: version behavior, replication triggers, delays, failure handling, and consistency.

## 18. Multiple Requests on the Same Session and Lost Updates

A user opens two tabs and adds two SKUs concurrently:

```mermaid
sequenceDiagram
    participant A as Request A
    participant S as HttpSession
    participant B as Request B
    A->>S: Read CartState version=5
    B->>S: Read CartState version=5
    A->>S: Write version=6 with SKU-A
    B->>S: Write version=6 with SKU-B
    Note over S: SKU-A may be overwritten
```

**Lost updates** happen even on one node and grow trickier with replication or shared stores. `Serializable` grants zero transaction isolation.

Options:

- Session-level synchronization within a single JVM, recognizing its limits across nodes.
- Optimistic versioning/CAS on storage supporting atomic updates.
- Storing carts in a database using transactions and version columns.
- Designing idempotent operations allowing business-rule merges of events.
- Throttling or serializing per-user state mutations where mechanisms exist.

Never use Java `synchronized(session)` to promise safety across nodes A and B: each JVM holds a separate object and lock.

## 19. Sticky Sessions: Routing Is Not Replication

**Sticky sessions / session affinity** is a load balancer strategy that tries to route a client's subsequent requests back to the same backend node.

```mermaid
flowchart LR
    B["Browser"]
    LB["LB with sticky policy"]
    A["Tomcat A<br/>primary session"]
    C["Tomcat B<br/>backup session if any"]
    B --> LB --> A
    A -. "Replication if enabled" .-> C
```

Benefits:

- Reduces frequent cross-node access to the same session.
- Can lower remote lookup costs or concurrency conflicts.
- Improves session cache locality.

Limitations:

- When node A dies, routing must fail over elsewhere.
- Without replicas/shared stores, other nodes lack the session.
- Rolling deployments/drains require traffic-shifting plans.
- Affinity can skew load when heavy users concentrate on one node.
- Proxy stickiness mechanisms vary (cookies, route suffixes, LB tokens).

**Sticky sessions + local-only sessions do not give session state high availability.** They merely stabilize routing while nodes remain healthy.

## 20. `jvmRoute` and Route Suffixes in `JSESSIONID`

Tomcat provides `jvmRoute` on `Engine` to identify nodes for session routing:

```xml
<Engine name="Catalina" defaultHost="localhost"
        jvmRoute="tomcat-a">
    <!-- Host and other instance-managed configs. -->
</Engine>
```

In certain sticky routing setups, session IDs take the form:

```text
JSESSIONID=ABCD...tomcat-a
```

The `tomcat-a` portion is the route suffix enabling supporting load balancers to identify the node. **Never assume setting `jvmRoute` automatically makes the load balancer parse the cookie**: the proxy needs a matching affinity algorithm, route ↔ backend mapping, and health checks.

Security note: session IDs are **secret credentials**. Never log raw `JSESSIONID` in access logs, URLs, traces, or debug docs; always use synthetic tokens in examples.

## 21. Session Failover: A Realistic Flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant L as Load balancer
    participant A as Tomcat A
    participant C as Tomcat B
    B->>L: GET /shop/cart + JSESSIONID
    L->>A: Route per affinity
    A->>A: Update session state
    A-->>C: Replicate state (per Manager)
    A-->>L: HTTP 200
    L-->>B: Cart updated
    Note over A: Node A fails
    B->>L: GET /shop/cart
    L->>C: Shift to surviving backend
    C->>C: Locate/restore available session state
    C-->>B: Cart restored up to received snapshot
```

**The critical phrase is "up to received snapshot."** If node A returns 200 before the final state replicates, node B may hold an older copy. If session ID/route rewriting is misconfigured, the client may get a blank new session even when the replica exists.

Define your guarantees explicitly: whether failover preserves identity, up to what point state survives, acceptable update loss, and behavior if the owning node dies mid-write.

## 22. `DeltaManager`: Replicating Changes to Cluster Members

Tomcat includes `org.apache.catalina.ha.session.DeltaManager` for clustered session replication. Under the typical pattern, the Manager broadcasts session data/deltas to cluster member nodes.

Pros:

- Can restore sessions on another node upon primary failure within configured bounds.
- Suits small clusters or use cases wanting multiple replicas.
- Does not force applications to manually copy object graphs between nodes.

Trade-offs:

- Replication traffic and serialization overhead scale with nodes and mutations.
- Sessions with large graphs tax CPU, heap, and network.
- `NotSerializableException` or `InvalidClassException` breaks state replication.
- Cluster membership, channels, network partitions, and version skew require management.
- Not equivalent to a strongly transactional distributed database.

Exact replication triggers, delta batching, listener notifications, session handling when nodes leave, and supported attributes **depend on the Tomcat/Manager version and config**.

## 23. `BackupManager`: Fewer Replicas Model

Tomcat also offers `org.apache.catalina.ha.session.BackupManager`, keeping data on the owning node and one designated backup instead of copying every session across the entire cluster.

Overview:

| Criterion | `DeltaManager` | `BackupManager` |
|---|---|---|
| Logical replica count | Distributed across relevant cluster members | Typically one primary and one backup per strategy |
| Network overhead | Grows noticeably with larger clusters | Can be lower depending on topology |
| Failover | Relies on replicated state | Relies on selected/updated backup |
| Rebalancing | More members raise overhead | Requires managing owner/backup placement |
| Serialization | Requires compatible attributes | Requires compatible attributes |
| Consistency | Not linearizable DB transactions | Not linearizable DB transactions |

Never view `BackupManager` as durable business data backup: sessions remain ephemeral state, and backups can still be lost on multi-node failures or unstable networks.

## 24. Cluster Config Does Not Live in `web.xml`

`<distributable/>` belongs in the application descriptor. Tomcat clustering config lives in **container configuration**, using `<Cluster>`, `<Manager>`, replication channels, and membership components.

Conceptual snippet, **not a complete cluster config**:

```xml
<Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster">

    <Manager
        className="org.apache.catalina.ha.session.DeltaManager"
        expireSessionsOnShutdown="false"
        notifyListenersOnReplication="true"/>

    <!-- Production also requires Channel/Membership,
         Sender/Receiver, Interceptors, Listeners,
         addresses, ports, security, and network topology. -->
</Cluster>
```

This only illustrates where Manager selection sits inside `<Cluster>` on supported Tomcat branches; **never copy this as a runnable `server.xml` template**. Clustering also requires proper Engine/Host placement, networking, discovery, membership, session ID routing, failure handling, deployment parity, and security.

In Kubernetes, traditional multicast membership often fails on overlay networks; use platform-supported discovery/topology. Never run cluster replication across public networks.

## 25. `<distributable/>` Must Accompany an Application State Policy

Before marking a WAR `distributable`, audit:

1. Which Servlets/filters/controllers create sessions unnecessarily?
2. Which keys live inside `HttpSession`?
3. What are the runtime types of every attribute, and are they transitively serializable?
4. Do any objects hold `JDBC Connection`, request scopes, Spring beans, or `InputStream`?
5. Are there in-place mutations undetected by the Manager?
6. Do static/global caches hold per-user state?
7. Are uploaded file bytes or large PII stored across requests?
8. Does code assume in-memory state lives in the same JVM across requests?
9. Do handlers attach listeners or `ThreadLocal` references to session objects?
10. Are session IDs/routes and TLS/cookie policies consistent across nodes?
11. Are libraries and class definitions compatible across all nodes during rollouts?
12. Have you actually tested node kills and rolling deployments, not just `implements Serializable`?

**The goal is not adding one XML line to turn cluster checks green**, but designing session data free of node-local resource dependencies.

## 26. Session Lifecycle and `HttpSessionActivationListener`

When a session is **passivated** (moved out of memory or transitioned per implementation) and **activated** (restored into active use), the Servlet API provides `HttpSessionActivationListener` so session objects receive container callbacks.

Example:

```java
import jakarta.servlet.http.HttpSessionActivationListener;
import jakarta.servlet.http.HttpSessionEvent;
import java.io.Serializable;

public final class SessionPreferences
        implements Serializable, HttpSessionActivationListener {

    private static final long serialVersionUID = 1L;
    private final String localeTag;

    public SessionPreferences(String localeTag) {
        this.localeTag = localeTag;
    }

    @Override
    public void sessionWillPassivate(HttpSessionEvent event) {
        // Record brief metrics/logs only; never open JDBC resources here.
    }

    @Override
    public void sessionDidActivate(HttpSessionEvent event) {
        // If needed: rebuild non-serialized derived state.
    }
}
```

**Never assume every replication/delta update invokes these two callbacks.** Passivation/activation have distinct semantics, and invocation timing depends on the container/Manager, session movement, and listener flags. Test on your actual staging environment.

If a session object holds local resources, rather than relying on activation callbacks to "fix" it, **stop serializing those resources** and obtain services/resources separately from DTOs.

## 27. `HttpSessionBindingListener` and `HttpSessionAttributeListener`

Other session listeners serve distinct roles:

| Listener | Primary Event |
|---|---|
| `HttpSessionListener` | Session created/destroyed per container lifecycle |
| `HttpSessionAttributeListener` | Session attribute added/removed/replaced |
| `HttpSessionBindingListener` | An object is bound/unbound into/from a session |
| `HttpSessionActivationListener` | Session passivation/activation events |

Listeners help with lightweight auditing and cleanup, not consistency protocols. For instance, `session.setAttribute("cart", next)` fires attribute events on the primary node, whereas backup notifications depend on the Manager and flags like `notifyListenersOnReplication` where supported.

Never use listeners to trigger payment transactions or send emails **without idempotency**: in clusters, events may fire on multiple nodes or differently from single-node tests. Critical business tasks need durable pipelines with deduplication.

## 28. Expiry, Inactivity, and Invalidation in a Cluster

`HttpSession.setMaxInactiveInterval(int)` configures inactivity timeout in **seconds**. In `web.xml`, `<session-timeout>` is in **minutes**.

Example:

```xml
<session-config>
    <session-timeout>20</session-timeout>
</session-config>
```

And explicit logout:

```java
HttpSession existing = request.getSession(false);
if (existing != null) {
    existing.invalidate();
}
```

In a cluster, evaluate:

- Who owns deciding a session is idle/expired?
- Are expiry and last-accessed metadata synchronized across nodes?
- If another node holds stale state, could it resurrect a logged-out session?
- Does session invalidation propagate with the required reliability?
- Under a network partition, does the system favor availability or logout consistency?
- Do cookie lifetimes and server session expirations align?
- Is an external identity/session revocation source needed for high-security apps?

**Never rely solely on asynchronous session replication for immediate cluster-wide privilege revocation.** Sensitive actions must verify auth/authz at the authoritative layer.

## 29. Replication Does Not "Migrate" a JDBC `Connection` or Transaction

A session may hold a cart DTO while a live request is executing:

```text
Tomcat A
  - HTTP request in-flight
  - Open JDBC Connection
  - SQL transaction waiting on lock
  - Payment HTTP call in progress
```

If A is killed, only session state replicated/persisted up to that point can help B process a **new request**. Node B does not inherit A's stack frames, live Java threads, open file descriptors, or uncommitted transactions.

`Connection` being non-`Serializable` makes complete sense: connections bind to DB sessions/sockets and transactions on node A. Keep JDBC connections strictly within request/transaction scopes, storing only IDs in sessions for re-querying.

For committed business actions whose responses were lost, use **idempotency and reconciliation**. `HttpSession` failover does not replace duplicate-payment prevention or distributed transactions.

## 30. Durable Business Data Must Not Live Only in Sessions

A shopping cart might tolerate losing a few UI clicks depending on UX; a confirmed payment or reservation must never exist solely inside `HttpSession`.

Design direction:

```mermaid
flowchart LR
    C["Client"]
    T["Tomcat"]
    S["Session<br/>userId / cartId"]
    DB["Database<br/>durable cart/order records"]
    C --> T --> S
    T --> DB
```

Sessions hold:

- `userId` or minimal security context per framework auth policy.
- `cartId` or benign UI selections.
- Small short-lived state with clear TTLs and policies.

Databases/external stores hold:

- Versioned/transactional carts and orders.
- Payments, inventory, and business events.
- Audit histories or reliable reconciliation logs.
- Data governed by explicit TTL and deletion policies.

Avoid creating sessions on stateless read APIs: `request.getSession(false)` prevents needless session allocation, cutting memory and replication overhead.

## 31. Security Context, Cookies, and Session Fixation

In clusters, browsers send session IDs via cookies (typically `JSESSIONID`, depending on config). Protecting the session ID stays critical even when state replicates:

- Enforce HTTPS/WSS at the public edge, with `Secure`, `HttpOnly`, and `SameSite` matched to your threat model.
- Rotate session IDs post-login to mitigate session fixation, e.g., via Servlet API `request.changeSessionId()` where appropriate.
- Never put session IDs in query strings, access logs, or tracing tags.
- Enforce `Origin`/CSRF policies on state-changing operations.
- Never let clients pick `jvmRoute` as proof of identity.
- Behind reverse proxies, trust forwarded headers only from trusted proxies.
- Implement revocation/logout logic aligned with security requirements and replication semantics.
- Authorize per resource/tenant on every sensitive request rather than trusting a stale `role=ADMIN` attribute in session.

**Replication networks must also be secured** because serialized session payloads can hold PII and auth state. Never assume running inside a VPC justifies skipping network isolation, required TLS/encryption, and access controls.

## 32. Java Deserialization and Trust Boundaries

Java Object Serialization carries security risks if attacker-controlled bytes are deserialized with dangerous classpath gadgets present. In Tomcat clusters, serialized session state moves across nodes or persistence stores per Manager mechanics.

Rules:

1. Allow only authenticated cluster members on controlled networks to transmit state.
2. Never allow external clients to feed raw Java serialized bytes into session managers.
3. Restrict filesystem permissions on persisted session stores.
4. Cap state sizes and restrict access to snapshots.
5. Keep JDK/Tomcat/libraries patched per security policy.
6. Apply serialization filters/allowlists where supported by the JDK and container, after testing.
7. Never log raw serialized payloads or credentials.
8. Never write generic deserialization endpoints to "test the cluster."

A session attribute implementing `Serializable` is a technical requirement, **not a safety certificate for deserializing arbitrary data**.

## 33. Bounding Serialized Payloads and Network Cost

Rough estimate:

```text
Sessions updated per second:        2,000
Average serialized delta:           8 KiB
Pre-overhead network data:          16,000 KiB/s
                                    ≈ 15.6 MiB/s
```

This assumes **one 8 KiB payload and one copy per update**. With fan-out to `N-1` nodes, traffic scales with receivers; serialization also adds CPU/heap allocations and replication ACKs depending on the Manager.

Account for:

- Session updates/second, not just active session counts.
- Serialized bytes/update and full-state vs. delta strategies.
- Replica counts and network hops.
- Peak bursts from mass logins or cache/session refreshes.
- Replication queues when nodes slow down or networks congest.
- Spare RAM for snapshots and buffers.
- Latency to backup nodes and failover recovery time.
- Cost when large batches of sessions expire together.

A serializable 5,000-item graph is **still unfit for high-throughput replication**. Trimming state down to IDs and small choices outperforms throwing more network bandwidth at bloated payloads.

## 34. Sticky Sessions Reduce Cost, Not Broken Object Graphs

Clusters can enable sticky sessions to cut cross-node session reads. Still, whenever session state mutates, the Manager may serialize/replicate per policy; **affinity never makes a non-`Serializable` object valid**.

Notes:

- Even when stickiness works well, test failover to peer nodes.
- If the LB loses route awareness due to broken cookies/paths/proxy rewrites, users get fresh sessions.
- If an unhealthy node stays in rotation, stickiness keeps pinning users to the broken node.
- During rolling deploys, pinning all users to the old version can stretch draining windows.
- If one server hosts multiple WARs, align sticky policies with context paths and cookie strategies.
- Some LBs issue their own cookies rather than reading `JSESSIONID` suffixes.

**High availability** never means "sessions work fine while all nodes stay up." Verify behavior **when a node vanishes unexpectedly**, including final un-replicated updates.

## 35. External Session Stores: An Alternative to Java Session Replication

Another architecture uses an off-JVM session store, such as Redis with a compatible framework/session manager:

```mermaid
flowchart LR
    CLIENT["Browser"]
    LB["Load balancer"]
    A["Tomcat A"]
    B["Tomcat B"]
    REDIS["External session store<br/>Redis / managed service"]
    CLIENT --> LB
    LB --> A --> REDIS
    LB --> B --> REDIS
```

Potential benefits:

- Sessions avoid Tomcat cluster fan-out replication.
- Webapp instances read from a shared location.
- Rolling deployments/routing can gain flexibility depending on store and serializer.
- Dedicated TTLs, quotas, monitoring, and persistence options.

Not "free," however:

- Network/store outages slow down or break every session-backed request.
- Serialization formats, class versions, and schema migrations remain challenges.
- Redis memory/eviction policies can silently drop state.
- Concurrent updates still require transactions/CAS to prevent lost updates.
- Credentials, encryption, TTLs, partitioning, and cost demand operational management.
- Depending on the framework, `<distributable/>` may not activate the store, and encodings may differ from Java Object Serialization.

Never pick Redis just to dodge `Serializable`: a session holding a JDBC Connection still has no place in a distributed store in any format.

## 36. Boundaries Among Consistent, Available, and Durable

Distinct goals:

| Goal | Example | How Far Cluster Sessions Go |
|---|---|---|
| **Availability** | Users still reach a serving node after A dies | Achievable if LB/cluster retain healthy nodes |
| **Session continuity** | Cart survives shift to B | Depends on replicated/stored state |
| **Consistency** | Concurrent SKU additions aren't lost | Not guaranteed without a concurrency protocol |
| **Durability** | Confirmed order survives full cluster restart | Requires proper durable persistence |
| **Security revocation** | Logout blocks old session on every node | Requires tested invalidation/revocation propagation |

Tomcat session replication aids continuity; it is **not a distributed transaction system offering linearizability and durability**. Put critical state in databases or stores matching those guarantees.

During network partitions, two nodes can serve requests with diverging membership or session views. Define fail-open/fail-closed policies for auth, authz, and business logic; never grant elevated permissions from uncertain distributed state.

## 37. Restart Persistence Differs from Cross-Node Replication

Tomcat supports different Manager/persistence mechanisms depending on config—for example, saving sessions on stop/restart under certain conditions. **Writing sessions to local disk** differs fundamentally from **replicating to node B**:

| Mechanism | When Effective | Risks |
|---|---|---|
| Local in-memory session | While node stays alive | Lost if node dies |
| Persist sessions on local disk | Clean restart on compatible storage/env | Lost disk, format mismatch, restore errors |
| Cluster session replication | Surviving nodes hold state copies | Lag, network partitions, multi-node loss |
| External session store | Nodes read from shared service | Store downtime, TTLs, conflicts, credentials |

Never assume `StandardManager` preserves sessions across restarts in every Tomcat setup. Verify your exact Context `Manager`, `pathname`/persistence settings, and stop/start policies; many cloud setups run on ephemeral disks where old state vanishes.

Upgrading WAR versions can also trigger `ClassNotFoundException` or `InvalidClassException` when restoring old persisted sessions.

## 38. When Is `HttpSessionActivationListener` Useful?

`HttpSessionActivationListener` helps when a session object needs **passivation/activation** hooks to update **derived** data or emit lightweight diagnostics.

Never use it to:

- Re-establish long-lived DB transactions.
- Recreate old servlet requests.
- Trigger emails or payment charges when sessions shift nodes.
- Build custom HTTP-based session replication inside callbacks.
- Populate user permissions from stale caches instead of current auth checks.
- Rely on callbacks firing before every replicated delta.

Critical data needs an independent source of truth. If service references are needed after activation, keep session objects as pure DTOs and look up container-managed services in the Servlet/service layer on each new request.

## 39. Monitoring Session Replication on Tomcat

A system can return healthy HTTP 200s while session replication fails silently. Monitor multiple layers:

| Layer | Signals Worth Tracking |
|---|---|
| Application | Active session count, login/logout/session-created rates, attribute sizes |
| Cluster Manager | Replication successes/failures, serialization errors, active replicas |
| Cluster channel | Membership changes, send/receive failures, queues/backlogs if exposed |
| JVM | Heap used/after-GC, GC pauses, CPU, buffer allocations |
| Network | Bytes transmitted, latency, packet loss, firewall connections |
| Load balancer | Affinity hit rate, failover routing, backend health, 502/503 |
| Security | Invalidation propagation delay, invalid session reuse attempts |
| Business | Cart continuity, post-failover errors, lost updates via canary probes |

Exact metric/JMX MBean names vary by Tomcat version, Manager, and exporter; never assume all metrics exist out of the box. Instrument the app, query JMX, or collect cluster logs per policy.

**Never place session IDs or serialized payloads into Prometheus labels**; cardinality explodes and credentials leak. Use counters/histograms labeled by application, manager, node, and replication outcome.

## 40. Troubleshooting Common Failures

| Symptom | Possible Cause | How to Diagnose |
|---|---|---|
| `<distributable/>` set, failover still loses sessions | Manager/Cluster/shared store not enabled | Inspect effective Manager and cluster members |
| `NotSerializableException` | Attribute or nested field not serializable | Stack traces and object graph |
| `InvalidClassException` | Mismatched UID/class schema across versions | Compare WARs/JARs and `serialVersionUID` |
| `ClassNotFoundException` on receive | Node B lacks class/version | Deployment parity, classloaders |
| Update visible on A, missing on B | In-place mutation, delta untracked/unreplicated | `setAttribute`, timing, Manager semantics |
| Re-login required after failover | Session unreplicated or cookie/routing wrong | LB route, Manager state, `Set-Cookie` |
| Session revives after logout | Invalidation lag, stale replica, weak policy | Propagation and revocation layer |
| Session count excessively high | Missing expiry, abuse, long timeouts | Manager metrics and session tracking |
| Heap climbs after enabling replication | Bloated state graph, multiple replicas/buffers | Heap/JFR, payload sizes, fan-out |
| CPU/network spike when adding nodes | `DeltaManager` fan-out/serialization overhead | Cluster metrics, receiver count |
| Errors appear only during rolling deploy | Version skew, renamed classes/packages | Compatibility matrix, rollout schedule |
| `BackupManager` fails to fail over | Missing/stale backup, network issue | Cluster membership/backup status |
| LB stickiness works, cart still lost | Primary died without replica | Failover tests, stored snapshots |
| Two tabs edit cart, one item vanishes | Concurrent lost update | Versioning/CAS/transaction tests |
| Session restore fails after restart | Local persistence, schema, or file storage error | Manager logs, file permissions |
| `JSESSIONID` sent yet old session missed | Cookie domain/path/SameSite/route mismatch | Browser network tab, LB headers |
| Inter-node replication works intermittently | Network ACLs/membership/discovery/partitions | Port/firewall/cluster channel logs |
| Zero cluster metrics visible | Exporter/Manager unconfigured, wrong context | JMX setup, Tomcat version docs |

Always trace **routing → Manager/cluster → serialized data → class compatibility → consistency** layer by layer. A post-failover 401 may stem from dropped cookies/tokens rather than `Serializable`.

## 41. Lab A: Building a `distributable` WAR and Inspecting Graphs

**Goal:** verify technical prerequisites before running a cluster.

1. Create a staging test WAR with a simple session Servlet.
2. Declare `<distributable/>` matching the Servlet schema.
3. Use `CartState implements Serializable` via `session.setAttribute("cart", ...)`.
4. Write unit tests serializing realistic graphs with `ObjectOutputStream`.
5. Deliberately add a non-`Serializable` nested object in **test-only code** and verify `NotSerializableException`.
6. Test a `transient` field and confirm derived data is absent after deserialization.
7. Compare serialized byte sizes for carts of 1, 10, and 50 SKUs.
8. Modify the class version to observe `serialVersionUID` behavior.
9. Verify the WAR ships all model classes/JARs without missing dependencies on peer nodes.
10. Clean up test payloads and record results.

Never feed untrusted bytes or real user data into serialization tests.

## 42. Lab B: Two-Node Tomcat Failover

**Goal:** verify session continuity and consistency limits.

### Preparation

- Two staging Tomcat nodes A/B with compatible JDK, WAR versions, and cluster configs.
- Load balancer with verified health checks and route mappings.
- Manager/cluster or external store supporting session failover.
- Logs/metrics for Session Manager, cluster traffic, and HTTP statuses.
- Operator permissions to modify/drain/stop **staging** without touching production.

### Procedure

1. Deploy identical WARs, ensuring `<distributable/>` is present and recognized by the container.
2. Verify A/B see each other as cluster members or connect to the same external session store.
3. Create a session via A storing a small cart; record node ID, session presence, and cart version (never raw tokens).
4. Send a second sticky request and confirm state on A.
5. Wait for or verify replication completion per your chosen Manager.
6. Gracefully drain/stop A, shifting new requests to B.
7. Verify B restores the cart from its snapshot/backup without creating an unintended blank session.
8. Repeat with an **abrupt kill of A right after `setAttribute()`** in staging to observe the replication window.
9. Compare mutating a list in place vs. creating a new DTO with `setAttribute()`.
10. Open two parallel tabs/requests editing the same cart to observe lost updates and the need for CAS.
11. Test session timeout, logout, and invalidation propagation.
12. Restart A and check cluster membership and split-brain/failback behavior.
13. Record RTO, session loss window, latency overhead, and observed errors.
14. Restore baseline config and clean up synthetic sessions.

**The goal is not expecting "zero-loss failover always"**—it is measuring the real guarantees of your exact configuration.

## 43. Lab C: Rolling Deployment and Serialized Schemas

**Goal:** prevent class compatibility failures during upgrades.

1. Build WAR v1 containing `CartState` with field `skus` and an explicit UID.
2. Create test sessions on node A running v1.
3. Build WAR v2 adding an optional field with explicit default handling.
4. Deploy v2 on B while A stays on v1 per rolling plan.
5. Verify v2 deserializes v1 state and vice versa where required.
6. Test a **breaking** build in staging (e.g., changing package/type or UID) and observe the errors and logs.
7. Test the backup/rollback path: can v1 read state written by v2?
8. Evaluate ways to avoid breaking session schemas: stable DTOs, external stores, draining, announced session resets, or versioned schemas.
9. Measure bytes/session, heap/CPU/replication lag during the rolling window.
10. Document a compatibility matrix covering Java, Tomcat, WAR, and session model versions.
11. Restore all nodes to a tested release.

Never intentionally break serialized schemas in production "to see if it errors." Practice migrations/drains in rollback-ready staging.

## 44. Runbook When Session Failover Fails in Production

When users lose login/cart state after a node failure:

1. **Isolate scope:** affected nodes, Context path, timestamps, release versions, percentage of impacted users.
2. **Read load balancer events:** which backend went down and when routes/affinity shifted.
3. **Check cookies:** domain/path/Secure/SameSite, valid route values—never expose raw session IDs.
4. **Identify effective Manager:** local-only, `DeltaManager`, `BackupManager`, or external store, plus active config.
5. **Check cluster membership:** did B actually receive state from A, or did network ACLs block it?
6. **Search for errors:** `NotSerializableException`, `InvalidClassException`, `ClassNotFoundException`, send/receive failures.
7. **Compare WAR/JDK versions:** uniform release or mid-rollout; did session classes change schemas?
8. **Audit mutation tracking:** was state updated via `setAttribute()` or mutated inside a nested collection?
9. **Evaluate consistency:** could the last update reach the replica before A died? Never promise zero loss blindly.
10. **Check security:** could logout/invalidation replay from a stale replica? Fail closed on sensitive operations.
11. **Mitigate impact:** drain failing nodes, halt rollouts/roll back on evidence, avoid needlessly resetting all users.
12. **Verify business data:** reconcile orders/payments against the DB rather than trusting session carts.
13. **Verify recovery:** create a canary session, route across nodes, watch replication errors.
14. **Postmortem:** review session continuity SLOs, schema versioning, monitoring, and regression tests.

Never print session IDs, cookies, serialized bytes, or tokens in broadly accessible incident reports. Use salted hashes or pseudonymized IDs per policy when correlation is required.

## 45. Production Checklist: `distributable` and `Serializable`

- [ ] WAR declares `<distributable/>` only when distributed support is genuinely implemented.
- [ ] Active Manager/Cluster or external store configured; XML declaration not mistaken for replication.
- [ ] All session attributes have object graphs serializable under the active Manager.
- [ ] No `Connection`, `Thread`, `InputStream`, requests/responses, or framework services stored in sessions.
- [ ] Session state kept compact, bounded, and minimal.
- [ ] Automated serialization tests cover nested collections and real runtime types.
- [ ] Budgets defined for serialized bytes/session and session count/memory.
- [ ] Explicit `serialVersionUID` set on Java `Serializable` DTOs where appropriate.
- [ ] Session schemas/versions enforce backward/forward compatibility for rolling deploys.
- [ ] WARs and shared model class versions managed consistently across nodes.
- [ ] Classloader boundaries respected; app JARs not dumped into Common lib.
- [ ] State updates follow the Manager's contract; no reliance on untracked in-place mutations.
- [ ] Concurrency/lost-update strategy covers parallel requests in the same session.
- [ ] Load balancer affinity / `jvmRoute` mapping verified end-to-end.
- [ ] Sticky routing paired with node-failure handling; affinity never mistaken for session backup.
- [ ] `DeltaManager`/`BackupManager` selected based on topology, node count, and traffic.
- [ ] Cluster membership, network ACLs, replication channels, and failure handling secured.
- [ ] Metrics/logs capture replication success/failure/lag where supported.
- [ ] Serialized state and cookies never traverse untrusted networks unprotected.
- [ ] Untrusted session bytes never deserialized arbitrarily; security policies enforced.
- [ ] Session timeouts and logout/invalidation propagation tested across multiple nodes.
- [ ] Session replication never used to guarantee payment/order durability.
- [ ] Restart persistence and cross-node cluster replication clearly distinguished.
- [ ] Passivation/binding listeners contain no non-idempotent business side effects.
- [ ] Monitoring tracks active sessions, replication errors, heap/GC, and LB failovers.
- [ ] Raw `JSESSIONID` never logged or used as metric labels.
- [ ] Tested graceful drains, hard node failures, partitions, and cluster recovery.
- [ ] Tested rolling WAR v1/v2 with differing session classes/schemas.
- [ ] Tested concurrent requests, stale replicas, lost updates, and logout safety.
- [ ] Canary/rollback plans do not depend on older versions deserializing newer session formats.
- [ ] Realistic RTO/RPO or session continuity SLOs set without promising "zero bytes lost" unproven.
- [ ] Runbook traces route → Manager → replication → object graph → version compatibility.
- [ ] Ownership clearly split among app, Tomcat admin, load balancer, and external store teams.
- [ ] Replication CPU/heap/network costs measured under production-like load.

**`<distributable/>` declares that an application is built for distribution; `Serializable` and clean object graphs are key prerequisites for Tomcat to copy and restore session state via Java serialization.** Yet those alone do not create high availability. For a Tomcat app to truly survive node failures, you must coordinate **Manager/Cluster or shared session stores, routing, class compatibility, replication semantics, concurrency control, security, and failover testing**. Keep session state small and stable; workflows needing durability or strict consistency belong in a dedicated source of truth rather than inside `HttpSession`.
