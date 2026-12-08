# Session Data Size and Memory Pressure

A Java web application can serve a few hundred users smoothly yet gradually slow down, experience rising Garbage Collection (GC) pauses, or hit `OutOfMemoryError: Java heap space` as concurrency grows. Sometimes the bottleneck is neither request-processing algorithms nor connection pools: each HTTP session retains tens or hundreds of kilobytes—or even megabytes—inside the JVM heap. Multiplied across thousands of sessions, that cost can exceed the heap budget reserved for business logic.

Apache Tomcat manages sessions through a `Manager` bound to a web application `Context`. With the default `StandardManager`, active sessions reside in memory; each session can retain an entire object graph placed into `HttpSession` by the application. While a session stays alive, the JVM keeps those objects reachable even after individual requests finish. Consequently, optimizing session memory involves **session count**, **object graph size**, **lifetime**, **distribution/restoration strategy**, and **actual access patterns**.

This lesson covers estimating footprint, measuring and bounding memory pressure, avoiding anti-patterns in session storage, selecting Tomcat persistence/replication options, and handling production incidents. Configurations follow Apache Tomcat 11 and Jakarta Servlet 6.1; when operating Tomcat 9 or 10.1, cross-check documentation for your exact branch.

## 1. Where Are Sessions Actually Stored?

Clients usually hold only a **session identifier** in a cookie such as `JSESSIONID`. The cookie does not carry the full Map, shopping cart, user profile, or Java objects inside `HttpSession`. For server-side sessions, Tomcat uses the session ID to locate corresponding state in the Context's `Manager`.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat Connector
    participant M as Session Manager
    participant S as Servlet

    B->>T: GET /shop/cart + JSESSIONID
    T->>M: Look up session by ID
    M-->>T: Session and attributes
    T->>S: Process request
    S->>S: Read/write session attributes
    S-->>T: HTTP response
    T-->>B: Response (may update cookie)
~~~

When a request needs to create a session, code typically calls:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cart", cart);
~~~

When only **reading an existing session** without creating a new one, use:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    Object cart = session.getAttribute("cart");
    // Process only when the client actually has a session.
}
~~~

Carelessly calling `getSession()` inside a Filter, JSP, or high-traffic endpoint spawns floods of unnecessary sessions. Not every request needs server-side state.

### What Does a Session Contain?

Tomcat stores more than just an attribute Map:

- Session ID and metadata: creation time, last accessed time, expiration interval.
- Container session management structures and internal references.
- Attribute names and the object references stored by the application.
- Objects indirectly referenced by attributes: Lists, Maps, Strings, images, DTOs, and caches.
- Under specialized setups: data supporting authentication, serialization, replication, or persistence.

Even an empty session incurs overhead; a session holding a few attributes can retain an object graph hundreds of times larger than that baseline overhead. To optimize, never rely solely on counting keys returned by `getAttributeNames()`.

## 2. Object Size vs. Retained Heap

Java manages memory by object graphs. A session value's footprint is not merely the length of a displayed string or its serialized JSON size.

Example:

~~~text
HttpSession
  └── "checkout" -> CheckoutState
                     ├── user -> UserProfile
                     │          ├── preferences -> Map
                     │          └── avatarBytes -> byte[262144]
                     ├── cart -> ArrayList<CartItem>
                     │          └── 150 CartItem objects
                     └── recommendations -> List<Product>
                                                  └── 500 Product objects
~~~

Holding a single `CheckoutState` reference can pin this entire tree in memory. A single 256 KiB `byte[]` dwarfs a few identifier strings; Lists and Maps also carry object headers, backing-array capacity, and reference overhead.

### Shallow Size, Graph Size, and Retained Size

| Concept | Description | What Is It Used For? |
|---|---|---|
| Shallow size | Direct memory of a single object, excluding objects it references | Checking per-class/per-object overhead |
| Reachable graph size | Total objects reachable from a root reference; may include shared objects | Seeing everything a session points to |
| Retained size | Heap freed if an object/root were removed, per dominator relationships in a heap dump | Assessing memory retention impact of sessions or Manager |
| Serialized size | Byte count after serialization in a specific format | Estimating replication network payload or store size |

**Serialized size is not heap size.** A 150 KiB object graph in Java may serialize substantially smaller or larger due to encoding format, object headers, pointer compression, string representation, and shared references.

Moreover, an object can be referenced simultaneously by a session, a shared cache, or a static field. Deleting the session alone will not free that object while another root retains it. To measure **true retained memory**, use heap analysis tools and understand dominator paths.

## 3. Modeling Session Memory Pressure

For capacity planning, start with a first-order approximation:

\[
M_{\text{sessions}} \approx N_{\text{active}} \times S_{\text{average}}
\]

Where:

- `N_active` is the number of active sessions held by the Manager on a node.
- `S_average` is the average heap retained per session, covering metadata and session-owned object graphs.
- `M_sessions` is the estimated total heap consumed by sessions.

This is a **capacity planning model**, not an exact measurement of total heap. Shared objects and multiple GC roots cause simple multiplication to diverge from actual behavior. In clusters, also account for replicas across peer nodes.

### Example 1: Small Sessions

A node holds 9,000 active sessions retaining 60 KiB each on average:

\[
9{,}000 \times 60\ \text{KiB} = 540{,}000\ \text{KiB}
\approx 527\ \text{MiB}
\]

Nearly 527 MiB dedicated solely to sessions is substantial on a 2 GiB heap JVM, especially alongside request allocations, framework caches, application caches, buffers, and GC headroom.

### Example 2: Data Growth Without More Sessions

Keep 9,000 sessions, but extra stored data raises the average to 240 KiB per session:

\[
9{,}000 \times 240\ \text{KiB} = 2{,}160{,}000\ \text{KiB}
\approx 2.06\ \text{GiB}
\]

Estimated session data alone now exceeds a 2 GiB heap. Raising `-Xmx` delays the crash yet leaves the root cause untouched: oversized per-session object graphs.

### Distribution Matters More Than Averages

Do not collect averages alone. Typical sessions might retain 10 KiB while the top 1% of power-user sessions retain several MiB each. Track:

- Median (p50) session size.
- p90, p95, and p99 sizes.
- Largest sessions and the attribute groups driving most memory usage.
- New sessions per second and expired sessions per second.
- Session counts per web application and per node.

Long-tail distributions trigger sudden memory spikes when specific requests stash uploaded files, reports, or large product lists in sessions.

## 4. Active Session Count Depends on Lifetime and Traffic

A session outlives an individual HTTP request by orders of magnitude. A request may finish in 50 ms while its session has a 30-minute idle timeout. Throughout that interval, Java objects inside the session can stay in memory even after the user closes the tab.

In steady state, you can approximate:

\[
N_{\text{active}} \approx \lambda_{\text{new sessions}} \times T_{\text{lifetime}}
\]

Where `lambda` is the average session creation rate and `T_lifetime` is average session lifetime. This applies Little's Law approximately; it **does not mean** every session's lifetime equals the idle timeout, since subsequent requests refresh last-access timestamps.

For example, creating 5 new sessions/second on average, each living 30 minutes:

~~~text
5 sessions/sec × 30 minutes × 60 sec/minute = 9,000 sessions
~~~

Raising timeout from 30 to 120 minutes can multiply active session counts dramatically even at constant traffic. Actual counts also depend on user return rates, login/logout habits, and which requests participate in sessions.

### Common Sources of Abnormal Session Growth

- Bot or health-check requests accidentally calling `getSession()`.
- Public endpoints creating sessions before knowing whether clients need login.
- Clients failing to send cookies back, creating a brand-new session on every hit.
- Wrong cookie path/domain after reverse proxy or context path changes.
- Excessive timeouts or non-positive timeout settings.
- Application failing to invalidate sessions on logout or workflow completion.
- Unstable sticky sessions in proxies skewing session distribution across nodes.
- Uneven load balancing overloading one node with sessions/requests.

In clusters, "concurrent users" differs from "retained sessions." One user can spawn multiple sessions across browsers, devices, profiles, or cookie-handling bugs.

## 5. Managing Session Lifetime

Servlet provides timeout and invalidation controls:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.setMaxInactiveInterval(900); // 900 seconds = 15 minutes.
}
~~~

`HttpSession.setMaxInactiveInterval(int)` takes **seconds**, whereas `<session-timeout>` in `web.xml` and `ServletContext.setSessionTimeout(int)` take **minutes**.

~~~xml
<session-config>
    <session-timeout>15</session-timeout>
</session-config>
~~~

To terminate a session on logout:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
~~~

Per Jakarta Servlet, `setMaxInactiveInterval(0)` or negative values mean the session never expires from inactivity. That is dangerous unless another cleanup mechanism exists, because sessions accumulate indefinitely.

### Expiration Does Not Always Free Memory to the Exact Second

Tomcat detects invalid sessions on access or during the Manager's background processing. Passing the idle timeout does not instantaneously reclaim all objects at that exact wall-clock second.

Tomcat's `StandardManager` has `processExpiresFrequency`, defining after how many background-process ticks the Manager sweeps for expirations; in Tomcat 11 the default is `6`. Background tick frequency also depends on the Container. Never infer an exact fixed sweep interval from this parameter alone.

Once the Manager and any other roots release a session, GC reclaims the objects on subsequent collection cycles; calling `invalidate()` does not immediately reduce used heap measured at that instant either.

### Cleaning Up Unneeded Attributes

Once a cart checks out or a wizard completes, remove just that attribute:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.removeAttribute("checkoutDraft");
}
~~~

Choosing between removing an attribute and invalidating the whole session depends on business rules. Wiping the entire session after one workflow step can accidentally log the user out; keeping every completed draft indefinitely wastes memory.

## 6. What Data Should and Should Not Live in Sessions?

An ideal session holds only **short-lived, small, essential state** between requests.

| Data | How to Store? | Reason |
|---|---|---|
| User ID or login session identifier | Small, essential, controlled value | Avoids duplicating entire user profile |
| CSRF token or short-lived auth state | Small value with clear lifecycle | Supports security controls |
| Current step of a multi-step form | Step code and key to external data | Avoids duplicating large forms |
| Cart ID or small product ID list | Acceptable short-term; prefer DB/cache as size grows | Bounds object graph |
| Full list of thousands of products | Avoid | High memory and replication cost |
| Uploaded images/files as `byte[]` | Avoid | Large, unpredictable binary payloads |
| JPA Entity / Hibernate session | Avoid | Can pull in lazy relation graphs and resources |
| JDBC Connection, ResultSet, streams | Avoid | Non-serializable, bound to request/connection |
| `HttpServletRequest` / `HttpServletResponse` | Avoid | Valid only for a single request lifecycle |
| Secrets / passwords / long-lived tokens | Minimize/avoid | Risk of leakage in heap dumps/replication |
| Multi-MB query results or reports | Place in cache/store with TTL and authorization | Avoids per-user duplication |

### Anti-Pattern: Storing Entire Business Datasets

~~~java
// DO NOT DO THIS: every session retains a copy of large catalog data.
List<Product> products = productRepository.findAll();
request.getSession().setAttribute("allProducts", products);
~~~

Across 10,000 sessions, the same catalog can be pinned across separate object graphs. If all users read shared data, use a bounded shared cache with TTL/eviction or paginated queries.

### Anti-Pattern: Storing File Uploads in Sessions

~~~java
// DO NOT DO THIS: payload can reach several MB or more.
request.getSession().setAttribute("uploadedFile", uploadedBytes);
~~~

Instead, write uploads to object storage or secure storage external to Tomcat, keeping only a key or short-lived upload token in the session. Enforce access controls, TTLs, file size limits, and cleanup for failed uploads.

### Anti-Pattern: Treating Sessions as a Database

If long-lived business data lives solely in sessions, deployments risk losing data on timeout, invalidation, shutdown, or failover. `HttpSession` is not a durable transactional database with business backups.

## 7. Designing Small Sessions: Identifiers and Minimal DTOs

Instead of retaining a full `UserProfile` graph with purchase history, recommendations, avatars, and permissions, store an identifier and minimal state:

~~~java
import java.io.Serializable;

public record SessionPrincipal(
        String userId,
        String selectedLocale
) implements Serializable {
    private static final long serialVersionUID = 1L;
}
~~~

When the user logs in successfully:

~~~java
HttpSession session = request.getSession(true);
session.setAttribute(
        "principal",
        new SessionPrincipal(user.id(), "vi-VN")
);
~~~

When a request needs fresh data:

~~~java
HttpSession session = request.getSession(false);
if (session == null) {
    response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
    return;
}

SessionPrincipal principal =
        (SessionPrincipal) session.getAttribute("principal");
if (principal == null) {
    response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
    return;
}

UserProfile profile = userService.loadProfile(principal.userId());
// Use profile solely within this request; never stash it back into the session.
~~~

The example assumes `userService` and `UserProfile` are provided by the application. Implementing `Serializable` on the DTO illustrates compatibility with session serialization; using a small record does not by itself guarantee authentication or security.

### Trade-Offs to Weigh

Storing only identifiers can increase database/cache reads per request. Even so, do not dump everything back into the session. Instead:

- Use a shared cache with bounded size, TTL, and eviction policies.
- Batch queries or load on demand.
- Retain only fixed-size data genuinely required across requests.
- Use keys to reference external data.
- Measure query cost, cache hit rates, and heap usage before optimizing prematurely.

The goal is shifting from **state duplicated per session** to **bounded managed data**, preserving both performance and business correctness.

## 8. Another Pitfall: Concurrency and Attribute Mutation

Requests sharing a session can run concurrently—for instance, across two browser tabs or parallel AJAX calls. The container manages the session structure, yet **does not make application objects stored in sessions thread-safe**.

Example:

~~~java
// Race condition if concurrent requests mutate the same ArrayList.
List<String> items =
        (List<String>) session.getAttribute("cartItems");
items.add(productId);
~~~

Beyond race conditions, mutable Lists/Maps grow unboundedly when code only appends without item caps. In-place mutations may also go undetected by attribute-change replication mechanisms, depending on Manager and configuration.

Best practices:

- Enforce caps on item counts and total cart/history size.
- Use immutable objects or controlled updates.
- When using cluster replication, understand dirty-attribute tracking, `setAttribute()`, and manager sync rules.
- For high-contention data, move it to a store with explicit concurrency semantics.

Never synchronize an entire Servlet just to guard a session; doing so stalls requests across all users.

## 9. Tomcat's Default Manager and Session Limits

Each `Context` has one `Manager` governing its web application's sessions. Without custom settings, Tomcat defaults to `org.apache.catalina.session.StandardManager`. Tomcat 11 documentation highlights two key behaviors:

- Active sessions are held in memory by `StandardManager`.
- `maxActiveSessions` defaults to `-1` (unlimited session creation).

Example declaration in an administrator-managed Context descriptor:

~~~xml
<Context>
    <Manager className="org.apache.catalina.session.StandardManager"
             maxActiveSessions="10000"
             processExpiresFrequency="6" />
</Context>
~~~

**10,000 is an example only**, not a universal threshold. Before setting a cap, measure peak session counts, sizes, load balancing, request overhead, and real heap headroom.

Once the limit is reached, Tomcat rejects **new session creations**; calls such as `request.getSession()` may throw `IllegalStateException`. Existing sessions are not evicted simply upon hitting the ceiling. This limit neither stops an individual session from retaining a massive graph nor prevents OOM errors, because heap serves many other components too.

### Never Rely on maxActiveSessions Alone

A stronger strategy combines:

1. Avoiding unnecessary new sessions.
2. Shrinking memory retained per session.
3. Setting balanced timeouts and logout policies.
4. Routing and balancing load evenly.
5. Alerting before capacity thresholds are hit.
6. Rate-limiting at the proxy or application layer during traffic spikes.
7. Handling session-creation rejection cleanly with proper responses, logging, and service protection.

`maxActiveSessions` is a guardrail, not a substitute for good session architecture.

## 10. Does Session Persistence Eliminate Memory Pressure?

Tomcat offers two mechanisms to distinguish:

### StandardManager and Persistence Across Restarts

`StandardManager` has a `pathname` attribute to save session state across restarts when explicitly configured. In Tomcat 11, `pathname` defaults to `null`, so sessions are not automatically persisted to disk across restarts by default.

Example:

~~~xml
<Context>
    <Manager className="org.apache.catalina.session.StandardManager"
             pathname="sessions.ser" />
</Context>
~~~

Continuing `sessions-008.md`:

Relative paths resolve against the Context work directory. This setting supports save/restore across application lifecycle transitions, **not continuous eviction of idle sessions out of heap** during normal runtime. Do not treat it as an instant fix for heap pressure.

### PersistentManager and Store

`org.apache.catalina.session.PersistentManager` can swap eligible sessions out to a persistent `Store`, such as `FileStore` or `DataSourceStore` in Tomcat 11. When an evicted session is subsequently accessed, the manager reloads it from the store.

Attributes to understand:

| Attribute | General Meaning |
|---|---|
| `maxIdleSwap` | Idle seconds before a session may be swapped out of memory |
| `minIdleSwap` | Minimum idle time considered when swapping under session count pressure |
| `maxIdleBackup` | Idle seconds before a session is eligible for backup to the store |
| `maxActiveSessions` | Active session limit per Manager |
| `saveOnRestart` | Controls saving sessions when the manager stops |
| `Store` | Physical storage backend, e.g., file or database |

In Tomcat 11, Manager docs require enabling appropriate session activity checking for `PersistentManager` to behave properly. Read the full documentation and test behavior under concurrent requests before adopting it in production.

**Swapping does not make data vanish**: heap usage may drop, yet costs shift to disk/database I/O, serialization, latency, and store unavailability failures. Never adopt `PersistentManager` merely by setting a few attributes while ignoring Store capacity and monitoring.

## 11. Session Replication Can Multiply Memory Pressure

In multi-node deployments, Tomcat can use cluster managers:

- `DeltaManager`: replicates session data to **every** cluster member.
- `BackupManager`: replicates session data to **one** designated backup node.

Per Tomcat documentation, `DeltaManager` suits small clusters; as node counts rise, memory and replication traffic overhead grow significantly.

For instance, if one primary node holds 9,000 sessions at 60 KiB each, session data is roughly 527 MiB. Under all-to-all replication, every participating node can hold state copies for many sessions, making **cluster-wide** memory consumption far higher than a single primary copy. Serialization/network overhead also rises whenever sessions change.

~~~mermaid
flowchart LR
    A["Request mutates session"] --> B["Primary Tomcat"]
    B -->|"DeltaManager"| C["Replica Node 2"]
    B -->|"DeltaManager"| D["Replica Node 3"]
    B -->|"DeltaManager"| E["Replica Node N"]
    B -.->|"BackupManager: single backup"| F["Backup Node"]
~~~

The diagram contrasts two distinct options; never enable both managers simultaneously.

### Serializable Does Not Mean Lightweight

When replication or persistence is required, session attributes must satisfy the active mechanism's serialization rules; Tomcat clustering docs require attributes to implement `java.io.Serializable`. Yet a `Serializable` object can still carry megabytes of data.

Beyond heap, replication incurs:

- Bytes serialized and transmitted over the network.
- CPU spent serializing/deserializing.
- Temporary send/receive buffers and queues.
- Heap retained on backup nodes.
- Failover latency and consistency coordination.

Do not simply slap `Serializable` onto every session class and assume clustering will scale effortlessly. Benchmark with realistic object sizes and attribute update rates.

### Sticky Sessions Do Not Eliminate State Design

Load balancers can use sticky sessions so a user's requests generally hit one node. This reduces cross-node lookups yet does not preserve session data if that node crashes. If failover is required, you still need replication, persistence, or an external session store.

External stores reduce Tomcat heap retention while shifting load onto the network, cache/database, latency, and TTL policies. Model capacity for the store itself, not just the JVM.

## 12. Measuring via JMX and the JVM

Tomcat exposes session Manager MBeans with object names shaped like:

~~~text
Catalina:type=Manager,host=localhost,context=/shop
~~~

Actual names depend on your Engine/Host/Context; query the MBean list rather than hardcoding everything. You can use JConsole/JMC, monitoring exporters, or other JMX tooling.

Useful Manager attributes typically include:

| Metric | Meaning |
|---|---|
| `activeSessions` | Number of sessions currently managed by the Manager |
| `maxActive` | Peak active session count ever observed |
| `maxActiveSessions` | Configured session creation limit |
| `sessionCounter` | Total sessions created since stats began |
| `expiredSessions` | Number of expired sessions |
| `rejectedSessions` | Number of session creations rejected due to limits |
| `sessionAverageAliveTime` | Average lifetime of expired sessions if exposed by manager |
| `sessionMaxAliveTime` | Longest lifetime of expired sessions if exposed by manager |

Not all Manager implementations or versions expose the exact same set of attributes. In clusters, `activeSessions` and accounting may include replicated sessions. Know which manager is running before equating its metrics to "user counts."

### Combining Manager Metrics with JVM Metrics

| Category | Metrics to Monitor | Signal |
|---|---|---|
| Session | `activeSessions`, session creation/expiration | Rising session count or stalled cleanup |
| Heap | used/committed/max heap, old-generation usage | Long-lived heap retention |
| GC | pause time, frequency, allocation rate, promotion | Rising GC pressure |
| Threads/requests | busy threads, request latency, error rate | Impact on client responsiveness |
| Container | restart/OOM counts, CPU, RSS | Risk of process or pod termination |
| Persistence/cluster | Store latency, replication bytes, queues, failover | Cost shifted from heap to I/O/network |

One key correlation to watch is **`activeSessions` rising alongside post-GC old-generation heap**, without heap dropping proportionally as sessions expire. That is a strong investigation trigger, though not standalone proof of root cause; inspect object graphs and retained paths.

### Securing JMX

JMX can expose session management operations and sensitive data. Never expose unauthenticated remote JMX to the Internet. For remote access, enforce TLS, authentication, network ACLs, least privilege, and dedicated monitoring accounts. Locally, use local tools under appropriate OS permissions.

## 13. Inspecting Heap Dumps and Measuring Real Sessions

A definitive way to understand session memory is analyzing a heap dump with Eclipse Memory Analyzer (MAT), JDK tooling, or Java Mission Control.

Example using JDK tooling with appropriate permissions:

~~~bash
jcmd <PID> GC.class_histogram
~~~

A class histogram lists instance counts and shallow bytes by class—useful for spotting `byte[]`, `char[]`, `HashMap`, DTOs, session classes, or anomalies. It does **not** directly tell you "how much heap each session retains," because it lacks dominator graphs and reference chains.

When a heap dump is warranted:

~~~bash
jcmd <PID> GC.heap_dump /secure-diagnostics/tomcat-heap.hprof
~~~

**Caution:** this command can trigger a noticeable pause, run a full GC, and produce a massive file. Run it only when authorized, with ample disk space, an impact plan for production, and tightly restricted output directory permissions.

### Analysis Steps in MAT

1. Open the heap dump in a secure environment.
2. Inspect the histogram for large classes such as `byte[]`, `String`, Lists/Maps, and DTOs.
3. Open the Dominator Tree to find roots holding the largest retained heap.
4. Trace to the `Manager` and sessions stored in its Map.
5. Expand session attributes to identify keys and classes driving footprint.
6. Check whether objects are shared by caches or static fields instead of attributing everything to sessions.
7. Compare against a heap dump taken during lower session counts or post-expiration.
8. Record session counts, p95/p99 sizes, and top classes/roots to build an optimization backlog.

Heap dumps can contain session IDs, user profiles, tokens, passwords, or personal data in RAM. Encrypt them at rest and in transit, restrict access, delete them once investigation ends, and never send dumps through public chat or tickets.

### Measuring via Serialization Is Only a Secondary Metric

You can serialize a session DTO in tests to estimate cluster/store payload cost. However, serialized bytes cannot substitute for heap footprint. Serialization can also fail on unsupported objects, class version mismatches, or untrusted-deserialization constraints.

When using session replication/persistence, track both **serialized bytes per session** and **heap retained bytes per session** to optimize network and memory together.

## 14. Load Testing Plan for Sessions

Evaluating session memory requires more than blasting stateless requests. Load tests must mimic how real users create, update, and finish sessions.

### Recommended Scenario

1. Start Tomcat with the exact version and JVM flags used in staging/production.
2. Have virtual users log in, establish sessions, and maintain cookies consistently.
3. Simulate browsing products, adding/removing cart items, and walking multi-step forms.
4. Model small, medium, and heavy session cohorts matching real distributions.
5. Inject login spikes or cookie-less client traffic to observe session creation spikes.
6. Have some users log out while others abandon sessions to trigger idle timeouts.
7. Record `activeSessions`, post-GC used heap, GC pauses, and response latency.
8. In clustered topologies, enable replication/sticky sessions and measure bandwidth and backup heap.
9. Compare results against heap headroom targets and SLOs.

### Questions the Test Must Answer

- When `activeSessions` doubles, does post-GC heap grow roughly linearly or hit a cliff?
- After users log out and sessions expire, does heap drop accordingly or do other roots retain objects?
- Are any sessions holding megabytes due to uploads, caches, or ORM entities?
- Do new sessions/second spike when cookies or proxy mappings break?
- How do GC pauses, CPU, and p99 latency scale?
- Does one cluster node accumulate disproportionately more sessions than peers?
- When `maxActiveSessions` is hit, what responses do users receive and do alerts fire?

Run extended cycles to verify **long-term stability**. A test lasting only a few minutes misses slow memory leaks, unreached idle timeouts, and gradual session accumulation.

## 15. Troubleshooting When Sessions Consume Heap

Common symptoms:

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Heap grows alongside `activeSessions` | Each session retains substantial data | Compute N × S; inspect heap dump in MAT |
| Heap high while `activeSessions` is low | Static caches, ThreadLocals, escaped objects, or classloader leaks | Dominator Tree and GC roots |
| Sessions never drop after users leave | Long timeout, non-expiring sessions, bots spawning sessions | `web.xml`, API timeouts, Manager metrics |
| OOM during login spikes | Large profile/permission graphs stored, session creation burst | Inspect attributes, login code, and cookie flow |
| OOM during file uploads | Placing `byte[]` or files in sessions | Remove binary payloads from sessions |
| GC pauses spike after enabling cluster | Replicated sessions, serialization buffers, object churn | `DeltaManager`/`BackupManager`, replicated bytes, and heap |
| Database slows down after enabling external session store | Store overloaded, per-request round-trips, serialization cost | Store metrics, latency, caching, and network |
| `IllegalStateException` creating sessions | `maxActiveSessions` reached | `rejectedSessions` and Manager caps |
| Hard to tell which sessions are bloated | Lacking attribute-size telemetry or heap analysis | Add safe per-attribute-class sizing diagnostics |
| Heap dump full of `Principal`/`UserProfile` | Object graphs retained by sessions or security framework | Review principal scope and state storage |
| Heap fails to drop after redeploy | Old classloader pinned by listeners/threads/statics | Check thread leaks, JNDI/driver cleanup, and GC root paths |

### Production Incident Response Order

1. **Protect availability:** shed traffic, rate-limit, rebalance load, or add capacity if appropriate.
2. **Capture evidence:** snapshot current metrics, `activeSessions`, heap/GC stats, error rates, and recent changes.
3. **Separate leaks from legitimate load:** correlate session counts with retained heap over time.
4. **Identify oversized session/attribute groups:** inspect heap dumps or controlled instrumentation.
5. **Mitigate severity:** adjust timeouts carefully, stop unnecessary session creation, throttle heavy flows; weigh impact on logged-in users.
6. **Fix the root cause:** replace large object graphs with IDs/DTOs, move payloads to quota/TTL-bounded stores, clear attributes after workflows complete.
7. **Regression test:** verify post-GC memory, latency, and session preservation/failover.

Never blindly invalidate all active sessions just to drop heap usage: users get logged out and lose in-progress work. Never simply raise `-Xmx` while ignoring what data is being retained.

## 16. Capacity Calculation Example for an Ordering System

Suppose an online store deploys Tomcat 11 with Context `/shop`. Operations records:

| Input | Illustrative Value |
|---|---:|
| Max JVM heap | 4 GiB |
| Peak active sessions per node | 12,000 |
| Average heap retained per session | 45 KiB |
| p99 session footprint | 400 KiB |
| Session mode | StandardManager, non-clustered |
| Idle timeout | 20 minutes |

Using the average model:

\[
12{,}000 \times 45\ \text{KiB}
= 540{,}000\ \text{KiB}
\approx 527\ \text{MiB}
\]

This estimate excludes other application objects and overhead; p99 indicates large outlier sessions worth inspecting. Now suppose a reporting feature accidentally stores 300 KiB in **every** session; additional heap required:

\[
12{,}000 \times 300\ \text{KiB}
= 3{,}600{,}000\ \text{KiB}
\approx 3.43\ \text{GiB}
\]

A 4 GiB heap enters severe danger because request objects, off-heap thread stacks, class metadata, caches, and GC headroom all compete for memory.

An improved design stores only `reportId` and short-lived metadata in the session; the report payload resides in object storage or a TTL- and size-bounded cache. After redesigning, re-measure retained heap per session, report retrieval latency, and store cost to verify overall system improvement.

## 17. Session Memory Optimization Checklist

- [ ] Clearly distinguish the `JSESSIONID` cookie from server-side object data.
- [ ] Track `activeSessions`, `sessionCounter`, `expiredSessions`, and `rejectedSessions` per Context.
- [ ] Establish post-GC heap and GC pause baselines under normal and peak loads.
- [ ] Measure or estimate average as well as p95/p99 session sizes.
- [ ] Never store uploads, images, binary payloads, or large lists in `HttpSession`.
- [ ] Never store `HttpServletRequest`, JDBC connections, ORM sessions, or request-scoped resources.
- [ ] Avoid accidental session creation on public endpoints, health checks, or stateless Filters.
- [ ] Use `getSession(false)` in read-only flows.
- [ ] Choose idle timeouts balancing business needs, memory, and security.
- [ ] Never use `0` or negative timeouts without an explicit requirement and alternate cleanup.
- [ ] Remove attributes when workflows complete; invalidate sessions cleanly on logout.
- [ ] Understand session concurrency and change tracking under replication.
- [ ] Configure `maxActiveSessions` deliberately with monitoring and explicit rejection handling.
- [ ] Do not confuse `StandardManager` shutdown persistence with `PersistentManager` swapping.
- [ ] When using `DeltaManager`/`BackupManager`, budget replica memory and network overhead.
- [ ] Ensure attributes needing replication/persistence support safe serialization and versioning.
- [ ] Protect heap dumps and JMX since they can contain sensitive user data.
- [ ] Load tests cover login/logout, timeouts, cookie-less traffic, and heavy-session cohorts.
- [ ] Maintain runbooks for memory spikes, GC pauses, and OOM incidents.
- [ ] Never use sessions as a long-term database or unbounded data cache.

## Conclusion

Session memory pressure is not driven solely by online user counts. It is the product of **how many sessions stay open**, **which objects each session retains**, **how long those objects live**, and **how many state copies exist across nodes or stores**. In Tomcat, `StandardManager` holds active sessions in RAM, whereas persistence and clustering carry distinct trade-offs in serialization, I/O, network bandwidth, and response times.

The sustainable way to optimize is creating sessions only when needed, keeping attributes tiny with explicit lifecycles, moving large payloads to bounded storage, measuring both Manager metrics and JVM retained heap, and testing under realistic workloads. Capping `maxActiveSessions`, shortening timeouts, or raising `-Xmx` are supporting tools; sound session design is what enables stable scaling.

## References

- [Apache Tomcat 11 — The Manager Component](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — ClusterManager Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster-manager.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Jakarta Servlet 6.1 — Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html)
- [Jakarta Servlet — HttpSession API](https://jakarta.ee/specifications/webprofile/11/apidocs/jakarta/servlet/http/HttpSession.html)
