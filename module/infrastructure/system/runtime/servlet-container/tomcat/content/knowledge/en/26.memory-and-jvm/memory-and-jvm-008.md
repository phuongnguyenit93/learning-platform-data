# How Sessions, Caches, and Uploads Retain Memory

A Java application running on **Apache Tomcat** can experience steadily rising memory usage, constant GC, slow responses, or termination by the OS/container even when HTTP request volume hasn't risen. Three very common culprits are **HTTP sessions retaining oversized object graphs**, **unbounded cache growth**, and **uploads buffered in RAM or temporary files without lifecycle cleanup**. These issues connect directly to Servlet architecture, the session manager, the webapp classloader, the JVM heap, native memory, and Tomcat's multipart request handling.

Not every byte associated with sessions, caches, and uploads sits in the **Java heap**. A `byte[]` held by `HttpSession` lives on the heap; `ByteBuffer.allocateDirect()` uses direct/native memory; temporary multipart files can reside on disk or `tmpfs` under separate limits; deleted files that remain open still consume space. Simply raising `-Xmx` without locating the retaining source usually causes the failure to recur or shifts it into **container `OOMKilled`**, disk exhaustion, file descriptor exhaustion, or long GC pauses.

This lesson explains how to trace object-retention graphs, size memory by session counts and cache entries, configure sessions and uploads safely, bound caches with TTL/weight, prevent cache stampedes, investigate retained heap/native memory, stop leaks across WAR redeployments, and design production runbooks. Examples use Jakarta Servlet for Tomcat 10.1; Tomcat 9 uses the `javax.servlet` namespace. Exact Manager, multipart parser, cache library, JVM, and container runtime behavior depends on actual versions and settings.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish heap used, committed, max, retained objects, direct/native memory, and temporary storage.
2. Explain why `HttpSession`, `static Map`s, caches, and upload buffers keep objects alive long-term.
3. Identify **GC roots** and reference chains preventing objects from being collected.
4. Budget memory by active session count, session size, cache capacity, and upload concurrency.
5. Configure session timeouts, invalidation, attribute hygiene, and controlled replication/persistence.
6. Design bounded caches with TTL/TTI, weights, eviction, and stampede protection.
7. Use `@MultipartConfig` and streaming file uploads instead of reading everything into `byte[]`.
8. Understand the boundaries between Connector, Servlet multipart, and reverse proxy request limits.
9. Distinguish Java `OutOfMemoryError`, native memory pressure, container OOMs, and disk exhaustion.
10. Use metrics, JFR, `jcmd`, heap dumps, and load tests to pinpoint causes with evidence.
11. Prevent webapp classloader leaks and leftover resources after undeploy/redeploy.
12. Complete a production checklist and runbook for Tomcat memory pressure.

## 2. Diagram: Where Sessions, Caches, and Uploads Consume Resources

```mermaid
flowchart TB
    CLIENT["HTTP clients"]
    TOMCAT["Tomcat JVM / Servlet container"]
    SESSION["Session Manager<br/>HttpSession → attributes"]
    CACHE["Application Cache<br/>Caffeine / Map / framework"]
    MULTI["Multipart upload parser"]
    HEAP["Java heap<br/>objects, byte[], maps, buffers"]
    NATIVE["Native / direct memory<br/>NIO, TLS, thread stacks"]
    DISK["Temp disk or tmpfs<br/>multipart files"]
    EXTERNAL["External state<br/>Redis, object storage"]
    CLIENT --> TOMCAT
    TOMCAT --> SESSION --> HEAP
    TOMCAT --> CACHE --> HEAP
    TOMCAT --> MULTI
    MULTI --> HEAP
    MULTI --> DISK
    TOMCAT --> NATIVE
    SESSION -. "If configured external" .-> EXTERNAL
    CACHE -. "If configured distributed" .-> EXTERNAL
    DISK -. "After validation/scan/commit" .-> EXTERNAL
```

Using a **disk-backed upload** configuration does not mean uploads use `0 bytes heap`: the parser and application code still allocate metadata, stream buffers, and temporary objects. Conversely, storing a 200 MiB file on disk does not mean heap rises by 200 MiB—that happens only if code or a framework reads and holds that data in RAM.

## 3. How Do Heap, Native, Direct Buffers, and Disk Differ?

| Resource area | Examples | Common limits/observability |
|---|---|---|
| **Java heap** | Session attributes, cache entries, `byte[]`, DTOs, `String`s | `-Xmx`, JVM memory metrics, heap dumps |
| **Metaspace/non-heap** | Class metadata, classloaders, dynamic proxies | Metaspace metrics, class unloading, JVM flags |
| **Direct/native memory** | NIO direct buffers, TLS/native libraries, off-heap allocations | Process RSS, `BufferPoolMXBean`, Native Memory Tracking if enabled |
| **Thread stacks** | Request threads, executor threads, background workers | Thread count, OS/JVM native memory, `-Xss` |
| **Filesystem disk** | Multipart temp files, log files, persisted sessions | Disk usage, inodes, disk quotas |
| **`tmpfs`/ephemeral memory-backed storage** | `/tmp` or `emptyDir.medium=Memory` volumes | `tmpfs` usage; can count toward container memory cgroup |
| **External storage** | Redis sessions, cache clusters, S3/object storage | Corresponding external system limits and metrics |

**`-Xmx` caps only the Java heap**, not total process footprint. A Tomcat process whose heap stays below the container limit can still be `OOMKilled` due to direct memory, Metaspace, stacks, buffers, or `tmpfs`.

In practice, monitor at least **post-GC JVM heap**, process RSS, container working set/limit, and filesystem usage. These measure distinct things and must not be casually added/subtracted where they overlap.

## 4. GC Roots and Retained Memory: Why Are Objects Still Alive?

The Garbage Collector reclaims objects **no longer reachable from GC roots**. GC roots include live thread stacks, static references from active classes, JNI handles, and other JVM-managed sources.

Example:

```mermaid
flowchart LR
    ROOT["GC root / container"]
    MANAGER["Tomcat Session Manager"]
    SESSION["HttpSession"]
    CART["CartState"]
    LIST["List<OrderLine>"]
    IMAGES["byte[] images / attachments"]
    ROOT --> MANAGER --> SESSION --> CART --> LIST --> IMAGES
```

While the session stays valid and attribute `cart` holds `CartState`, the entire object graph stays alive long after the HTTP request creating it finished. Key terms:

- **Shallow size:** memory occupied by the object itself.
- **Retained size:** heap freed if that object and all objects kept alive solely through it become unreachable.
- **Allocation rate:** rate of new object creation.
- **Live set:** volume of objects surviving across GCs.
- **Memory leak:** unneeded resources still referenced; distinct from a large intentional cache.

A shallow `HttpSession` object looks tiny, yet its attributes can pull in `List`s, `Map`s, entity graphs, and huge arrays. Thus **counting sessions isn't enough**; know what object graph each session holds.

## 5. How Sessions, Caches, and Uploads Differ in Lifecycle

| Mechanism | Typical retainer | Expected lifecycle | Primary risk |
|---|---|---|---|
| `HttpSession` | Tomcat Session Manager | Creation until invalidate/expire/stop | Retaining objects long post-request, multiplied by users |
| Local cache | Application bean/static field | Until TTL/eviction/invalidate/shutdown | Unbounded growth or retaining stale keys/values |
| Request upload buffer | Multipart parser / request | During request parsing and handling | High memory peaks scaling with concurrent uploads |
| Upload temp file | Container/parser or app | Until cleanup/move/expiry | Exhausting disk/`tmpfs`, orphan files |
| App-managed executor/`ThreadLocal` | Thread, shared executor, static singleton | Until task finishes/stops | Retaining requests, sessions, `byte[]` post-request |
| Distributed session/cache | Redis or external store | Per remote TTL/eviction | Memory pressure externally, still has local buffers |

Danger often comes from **lifecycle overlap**: an upload finishes yet its `byte[]` is stuffed into the session; a cache has a TTL yet an executor queue keeps references; a WAR undeploys yet an app thread still references the old classloader.

## 6. How `HttpSession` Is Created and Retained in Tomcat

Clients pass a session cookie (commonly `JSESSIONID`, depending on config) so Tomcat locates the HTTP session. The container manages `HttpSession` and its attributes inside a Manager bound to the web application.

```mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat
    participant M as Session Manager
    participant S as HttpSession
    B->>T: GET /cart + session cookie
    T->>M: Find matching session
    M-->>T: Session still valid
    T->>S: getAttribute("cart")
    S-->>T: CartState / object graph
    T-->>B: HTTP response
    Note over M,S: Attributes remain retained after response
```

**Sessions are not deleted when a single request ends.** They live across the session lifetime spanning multiple tabs or visits. Budget memory by **active sessions in the Manager**, not merely active concurrent requests.

If a request should not create a session, call `request.getSession(false)` instead of `getSession()` or `getSession(true)`, as the latter create a new session if none exists.

## 7. Example: Keeping Session Data Small

Illustrative Servlet storing at most 20 product SKUs, **not file objects or whole entity graphs**:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

@WebServlet("/cart/add")
public class CartServlet extends HttpServlet {
    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        String sku = request.getParameter("sku");
        if (sku == null || !sku.matches("[A-Z0-9-]{1,32}")) {
            response.sendError(400, "Invalid SKU");
            return;
        }

        HttpSession session = request.getSession(true);
        @SuppressWarnings("unchecked")
        List<String> previous =
            (List<String>) session.getAttribute("cartSkus");

        List<String> next = previous == null
            ? new ArrayList<>()
            : new ArrayList<>(previous);

        if (next.size() >= 20) {
            response.sendError(409, "Cart item limit reached");
            return;
        }

        next.add(sku);
        session.setAttribute("cartSkus", next);
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }
}
```

This illustrates bounded sizing, **not complete production code**: concurrent requests on the same session can race when reading/updating the cart; synchronize or persist state in a datastore with versioning/transactions. The API also requires CSRF protection and authorization.

Store **IDs or minimal primitives**, rather than Hibernate/JPA `Entity` graphs with lazy collections, JDBC `Connection`s, request/response objects, `InputStream`s, or uploaded image `byte[]`s.

## 8. Why Even Few Users Can Consume Lots of Heap

A session containing:

```text
HttpSession
  └─ userProfile
      ├─ customer object
      ├─ List<Order> (2,000 elements)
      ├─ Map<ProductId, ProductDetail>
      └─ byte[] attachment (8 MiB)
```

uses vastly more heap than one holding a user ID and a few SKU strings. Thousands of such sessions build a large **live set**, forcing GC to scan huge graphs and leaving scant room for request allocations.

Avoid patterns like:

- Storing entire search results/lists per session instead of page tokens.
- Caching images/Excel/PDF exports in sessions "so users can re-download."
- Storing `HttpServletRequest` or wrappers holding request buffers.
- Putting transaction state or JPA `EntityManager`s in sessions.
- Storing multiple DTO versions across attributes without deleting old ones.
- Linking sessions to large singleton caches and vice versa with tangled lifecycles.

When a session expires, objects owned solely by it become unreachable. Yet if a static cache or background task **still holds references to them**, GC still cannot reclaim them.

## 9. Estimating Session Memory by Active Session Count

Rough estimation model:

```text
Session retained heap ≈
    active sessions × retained bytes/session
  + Manager/internal structures
  + serialization/replication overhead (if enabled)
```

Suppose **hypothetically** 30,000 sessions each retain 16 KiB attributable to the session:

```text
30,000 × 16 KiB = 480,000 KiB
                 ≈ 468.75 MiB
```

If each session grows to 64 KiB, session data jumps to roughly 1.83 GiB **before overhead**. Actual numbers vary higher/lower due to object sharing, object headers, alignment, hash tables, retained graphs, and serializer buffers.

Do not blindly sum full object graphs across sessions if many sessions share singletons or common objects. Heap profilers compute retained sizes/dominator trees more accurately.

## 10. Configuring Session Timeouts and Max Active Sessions

Servlet descriptors can set session inactivity timeouts:

```xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">

    <session-config>
        <session-timeout>20</session-timeout>
    </session-config>
</web-app>
```

In `web.xml`, `session-timeout` is in **minutes**. Via API:

```java
HttpSession session = request.getSession(false);
if (session != null) {
    session.setMaxInactiveInterval(20 * 60); // seconds
}
```

`setMaxInactiveInterval(int)` takes **seconds**, not minutes. Actual cleanup timing depends on the container's expiration background checks; never assume objects vanish at the exact millisecond of expiry.

Some Tomcat Session Managers expose attributes like `maxActiveSessions` to cap active sessions; check your implementation/version. Capping session counts is only one guardrail: **10,000 sessions × 1 MiB/session is still huge heap pressure**.

## 11. Invalidation, Logout, and Session Lifecycle

A session can end before its inactivity timeout, such as on user logout or account changes:

```java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
```

`invalidate()` marks the session invalid and unbinds attributes per Servlet container rules. It **does not guarantee instant heap reclamation**: GC frees objects only when no other live references remain.

Distinguish:

- **Logout:** security action, typically invalidates the session and cleans login state.
- **Timeout:** idle session expired and removed by the container per policy.
- **Session ID rotation:** mitigates session fixation; changing the ID does not shrink object graphs inside the session.
- **Redeploy:** Context stops and Manager/session state is handled per persistence/cluster settings.
- **Cache invalidation:** does not automatically run alongside session invalidation.

Never log raw session IDs or put session tokens in metric tags. Exposed session tokens allow session hijacking, not just memory issues.

## 12. What Do `HttpSessionListener` and `HttpSessionBindingListener` Help With?

The Servlet API provides lifecycle hooks such as `HttpSessionListener` (`sessionCreated`/`sessionDestroyed`) and `HttpSessionBindingListener` (notifying objects bound/unbound to a session).

Session lifecycle counter example:

```java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionListener;
import java.util.concurrent.atomic.AtomicInteger;

@WebListener
public class SessionCountListener implements HttpSessionListener {
    private static final AtomicInteger ACTIVE =
        new AtomicInteger();

    @Override
    public void sessionCreated(HttpSessionEvent event) {
        ACTIVE.incrementAndGet();
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        ACTIVE.decrementAndGet();
    }

    public static int activeInThisWebapp() {
        return ACTIVE.get();
    }
}
```

This is an **illustrative per-webapp/classloader counter**, not an authoritative distributed session count. Redeploys, restarts, replication, and listener registration make it differ from cluster totals.

Never run heavy cleanup or long blocking network calls inside session destruction callbacks. Listeners must also **not be used as the sole mechanism guaranteeing cleanup in distributed stores**; configure TTL/expiry at the store itself.

## 13. `StandardManager`, Persistence, and Replication Change Memory Costs

Session management options vary by Tomcat topology:

| Model | Where does session state live? | Risks |
|---|---|---|
| Local in-memory Manager | Webapp/container heap | State lost on node death (unless persistence supported and enabled) |
| Session persistence across restarts | In memory when running; serialized to storage per config | I/O, serializability, and startup/stop time |
| Cluster replication | Nodes sync state per config | Duplicate state copies, serialization, network, consistency |
| Distributed session store | Redis or external store; heap holds local objects/buffers | Network latency, caches, TTLs, external memory, availability |

Do not assume every `StandardManager` persists sessions identically across all Tomcat releases and runtime profiles. To know whether sessions persist across restarts, inspect the **actual Context Manager configuration**, not merely whether classes implement `Serializable`.

Session replication multiplies total cluster memory footprint and adds serialization overhead whenever attributes change. For multi-node session continuity, weigh minimal state design, sticky routing, replication strategy, or external session stores against SLO, security, and failover goals.

## 14. `Serializable` Does Not Mean Compact or Safe

If sessions can be passivated, persisted, or replicated, attributes generally must support serialization. Yet `implements Serializable` **neither shrinks objects nor makes deserializing stored state safe**.

Risks:

- Large entity graphs can serialize far more data than expected.
- Objects holding `Connection`, `Thread`, or streams cannot be serialized safely.
- Class definition changes between WAR versions can break restoration.
- Serialized state may contain tokens/PII requiring storage encryption.
- Untrusted deserialization is a security surface requiring strict controls.
- Small cart updates can trigger significant serialize/replicate traffic depending on Manager settings.

Store **compact, schema-stable values** such as IDs, enums, flags, and bounded lists. Long-lived data usually belongs in a database/dedicated state store with only minimal references in the session.

## 15. Caches in a WAR Have Their Own Lifecycles and Owners

A local cache takes many forms:

- `static Map` in a webapp class.
- Singleton bean in a Spring Context.
- Caffeine/Guava/Cache2k/ehcache depending on the project.
- Caches created by ORMs or HTTP frameworks.
- In-memory lookup tables, decoded templates, compiled regexes.
- Local near-copies of distributed caches.

```mermaid
flowchart TB
    WEBAPP["Webapp ClassLoader / Spring Context"]
    BEAN["Singleton CacheService"]
    MAP["Cache entries"]
    KEYS["Keys"]
    VALUES["Values / DTO / byte[]"]
    WEBAPP --> BEAN --> MAP
    MAP --> KEYS
    MAP --> VALUES
```

Caches held by beans/static fields live **until the application context stops**, not just until an HTTP request completes. Unbounded caches accumulate objects with every new key so GC cannot reclaim them.

Cache growth is **expected behavior** up to configured bounds; it becomes a leak only when obsolete data isn't evicted or growth exceeds budgets.

## 16. Pitfall: Unbounded Cache with `ConcurrentHashMap`

Deceptively simple example:

```java
import java.util.concurrent.ConcurrentHashMap;

public class ProductCache {
    private static final ConcurrentHashMap<String, byte[]> DATA =
        new ConcurrentHashMap<>();

    public static void put(String sku, byte[] image) {
        DATA.put(sku, image);
    }
}
```

If SKU count and total image bytes are unbounded, `DATA` can grow to OOM. Beyond byte arrays, every `String` key, `Map` entry node, and object header eats heap.

Other risks:

- User-controlled keys carrying arbitrary query/locale variants trigger cache key explosions.
- Per-user cached data retains PII long after logout.
- Every WAR instance maintains its own copy, scaling memory with node count.
- Without expiry, stale data lingers indefinitely.
- Arrays retained by both cache and session complicate heap analysis.

Capping **entry count** alone is insufficient if one entry is thousands of times larger than another. For variable-size payloads, a **weight/byte budget** matters more than entry count.

## 17. Caffeine Example: Bounding Weight and TTL

Bounded local cache using Caffeine:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class ProductImageCache {
    private final Cache<String, byte[]> images =
        Caffeine.newBuilder()
            .maximumWeight(64L * 1024 * 1024)
            .weigher((String key, byte[] value) -> value.length)
            .expireAfterWrite(Duration.ofMinutes(10))
            .recordStats()
            .build();

    public byte[] get(String sku) {
        return images.getIfPresent(sku);
    }

    public void put(String sku, byte[] encodedImage) {
        if (encodedImage.length <= 1024 * 1024) {
            images.put(sku, encodedImage.clone());
        }
    }

    public void clearOnShutdown() {
        images.invalidateAll();
        images.cleanUp();
    }
}
```

This shows a clean bounded pattern; the project needs a compatible Caffeine dependency, lifecycle management for shutdown, and access-control policies for images.

The **64 MiB** limit here bounds the **sum of `value.length` per the weigher**, **not actual heap usage**: keys, map nodes, class metadata, GC overhead, and copies are not counted. Cloning prevents callers from mutating cached buffers while adding temporary allocation; returning `byte[]` from `get()` warrants immutability or defensive copying depending on app contracts.

Eviction and expiration run via cache maintenance mechanics, not necessarily freeing memory at the exact millisecond TTL expires. Never treat `expireAfterWrite(10m)` as a hard promise that entries disappear instantly at 10 minutes.

## 18. TTL, TTI, `maximumSize`, and `maximumWeight`

| Policy | Eviction trigger | Best fit |
|---|---|---|
| TTL / `expireAfterWrite` | Time elapsed since creation/write | Data needing periodic refresh |
| TTI / `expireAfterAccess` | Idle time since last access | Keep hot data, evict cold data |
| Maximum size | Total entry count exceeds cap | Uniformly sized entries |
| Maximum weight | Total weight exceeds cap | Variable-size/cost values |
| Explicit invalidation | Business event makes cached entry stale | Prices, permissions, config updates |
| Memory-pressure eviction | Library shrinks cache under resource stress | Use only if supported by library and monitoring |

**TTL does not replace maximum size/weight.** Within a 10-minute TTL, an app can receive millions of distinct keys and OOM before early entries expire.

**Maximum size does not replace TTL.** A bounded cache can still retain sensitive stale data until evicted or shutdown. If policy mandates immediate removal upon permission revocation, use explicit invalidation or do not cache that data.

## 19. Cache Stampedes and Repeated Loading

When many concurrent requests ask for a missing key, they may all query the database or downstream service simultaneously for the same data. This is a **cache stampede**.

```mermaid
flowchart LR
    R1["Request A"]
    R2["Request B"]
    R3["Request C"]
    CACHE["Cache miss: SKU-42"]
    SINGLE["Single-flight load / coalescing"]
    DB["Database / downstream"]
    R1 --> CACHE
    R2 --> CACHE
    R3 --> CACHE
    CACHE --> SINGLE --> DB
```

Mitigations:

1. Use atomic cache loading APIs (`get(key, loader)`) to coalesce concurrent loads per key.
2. Bound concurrent loads hitting downstreams.
3. Add TTL jitter so thousands of keys don't expire simultaneously.
4. Consider stale-while-revalidate when brief staleness is acceptable.
5. Set timeouts and sensible negative/error handling rather than caching exceptions forever.
6. Avoid unbounded refresh queues.
7. Monitor cache hits/misses/evictions and load failures/durations.

A poorly designed cache can **eat heap** and overload downstreams simultaneously. Good caches cut downstream load noticeably without introducing new bottlenecks.

## 20. Redis/Distributed Caches Do Not Solve Every Memory Problem

Moving sessions/caches to Redis or an external system reduces heap state inside Tomcat, yet shifts considerations elsewhere:

| Question | Consequences to evaluate |
|---|---|
| What are Redis's memory limit and eviction policy? | Can still OOM or evict critical data |
| What is the serialization format? | CPU, allocation buffers, and version compatibility |
| What if network times out or Redis goes down? | Slow requests, session/cache misses, failover |
| Are session/cache TTLs synced with business rules? | State expiring too early or too late |
| Is there a local near-cache? | Tomcat heap still retains copies |
| Who can read the stored data? | PII/tokens, encryption, and ACLs |
| Consistency under multi-node writes? | Stale writes, conflicts, invalidation |

Shoving a 5 MiB object graph into Redis and deserializing it on every request still drives huge Tomcat heap allocation peaks and adds latency. Optimize **state size**, not just storage location.

## 21. Uploads: Three Stages Prone to Peak Memory

A `multipart/form-data` request passes through:

1. **Receiving via Connector/proxy:** sockets, TLS, I/O buffers; reverse proxies may buffer bodies separately.
2. **Multipart parsing:** container/framework builds part metadata; file contents may buffer on the heap or spill to temp files depending on threshold.
3. **Application Part handling:** reading streams, validating, copying, scanning, moving to durable storage, and cleanup.

```mermaid
flowchart LR
    CLIENT["Upload client"]
    EDGE["Proxy body buffers/temp"]
    CONNECTOR["Tomcat Connector"]
    PARSER["Multipart parser"]
    MEMORY["In-memory part buffers"]
    TEMP["Temporary disk/tmpfs"]
    APP["Servlet processing"]
    QUARANTINE["Quarantine/object storage"]
    CLIENT --> EDGE --> CONNECTOR --> PARSER
    PARSER --> MEMORY
    PARSER --> TEMP
    PARSER --> APP --> QUARANTINE
```

A disk-backed upload still allocates small objects on the heap; yet reading the whole file back via `readAllBytes()` or `MultipartFile.getBytes()` creates a **second massive array**. Stashing that array in session/cache keeps heap high long after the request ends.

## 22. `@MultipartConfig`: File, Request, and Threshold Limits

The Servlet API provides `@MultipartConfig` for Servlets handling multipart uploads:

```java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/upload")
@MultipartConfig(
    location = "/srv/orders/upload-staging",
    fileSizeThreshold = 0,
    maxFileSize = 20L * 1024 * 1024,
    maxRequestSize = 25L * 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    // doPost reads Part and streams content to quarantine.
}
```

Meaning:

| Attribute | Meaning and notes |
|---|---|
| `location` | Directory used by the container to store temporary multipart content per implementation |
| `fileSizeThreshold` | Byte threshold above which content spills to disk instead of memory; `0` typically forces disk staging for file parts |
| `maxFileSize` | Byte limit for **a single file/part** per Servlet multipart implementation semantics |
| `maxRequestSize` | Byte limit for the **entire multipart request** |

**Never assume `fileSizeThreshold=0` makes upload memory zero.** The parser, request/part metadata, network/TLS buffers, and application code still allocate memory.

Configure and test limits against your exact Tomcat version. A request packed with thousands of tiny parts can still stress metadata/CPU, so also inspect Tomcat and reverse-proxy part/parameter count caps.

## 23. Upload Code: Stream to Quarantine, Never Retain `byte[]`

Illustrative Servlet avoiding `readAllBytes()`. `/srv/orders/quarantine` must be pre-created by operations with restricted service-account permissions and **never served via webroot**:

```java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.Part;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

@WebServlet("/upload")
@MultipartConfig(
    location = "/srv/orders/upload-staging",
    fileSizeThreshold = 0,
    maxFileSize = 20L * 1024 * 1024,
    maxRequestSize = 25L * 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    private static final Path QUARANTINE =
        Path.of("/srv/orders/quarantine");

    @Override
    protected void doPost(HttpServletRequest req,
                          HttpServletResponse res)
            throws ServletException, IOException {

        if (!req.isUserInRole("uploader")) {
            res.sendError(403);
            return;
        }

        Part part = req.getPart("file");
        if (part == null || part.getSize() == 0) {
            res.sendError(400, "File is required");
            return;
        }

        Path staged = Files.createTempFile(
            QUARANTINE, "incoming-", ".bin");
        boolean saved = false;

        try {
            try (InputStream in = part.getInputStream()) {
                Files.copy(in, staged,
                    StandardCopyOption.REPLACE_EXISTING);
            }

            // Content is not yet public/executable;
            // scan and metadata pipelines must be handled separately.
            saved = true;
            res.setStatus(HttpServletResponse.SC_CREATED);
        } finally {
            if (!saved) {
                Files.deleteIfExists(staged);
            }
            try {
                part.delete();
            } catch (IOException cleanupError) {
                getServletContext().log(
                    "Multipart cleanup failed", cleanupError);
            }
        }
    }
}
```

**This sample demonstrates memory-bounding technique only, not a complete upload service.** Production requires per-tenant authz, CSRF protection if cookie-authenticated, malware scanning, content/type validation, metadata, quotas, audit logging, orphan cleanup, and file promotion workflows. Saving to quarantine without TTL/worker cleanup will still fill disk unboundedly.

The code intentionally avoids using client-supplied filenames in paths; `Part.getSubmittedFileName()` is untrusted input and can cause path traversal or file overwrites if used directly.

## 24. `getPart`/`getParts` Can Parse Before Code Reads Streams

Important Servlet multipart detail: calling `request.getPart()` or `getParts()` may cause the container to **parse the multipart request and materialize parts before returning control** to application code.

Therefore:

- Using `part.getInputStream()` does not mean upstream hasn't buffered the data.
- `fileSizeThreshold` governs where part contents land per implementation.
- Reverse proxies may write the request body to disk **before Tomcat even sees the request**.
- Peak temp storage spikes can hit proxy and Tomcat simultaneously.
- Even if app code skips reading a file, parsing may already have consumed significant resources.
- Oversized multipart requests may be rejected before normal `doPost()` logic runs.

Test the full pipeline under load: browser → reverse proxy → Connector → multipart parser → Servlet → object storage. A unit test passing a mocked `Part` never exercises real parser memory/disk footprints.

## 25. Common Mistake: Reading Uploads into `byte[]` and Storing in Session

Example **to avoid**:

```java
Part upload = request.getPart("file");

byte[] wholeFile = upload.getInputStream().readAllBytes();

request.getSession(true).setAttribute("avatar", wholeFile);
```

Suppose an 8 MiB image/video is uploaded by 10,000 active sessions retaining the array:

```text
10,000 × 8 MiB = 80,000 MiB ≈ 78.125 GiB
```

These hypothetical numbers clearly cannot scale, even before object/session overhead or replication. If code also Base64-encodes, builds `String`s, JSON buffers, or extra copies to serve downloads, **peak allocations** multiply several times over file size.

Better approach:

- Upload files to bounded quarantine/object storage.
- Scan/validate, then promote to approved storage.
- Store **small file IDs/metadata** in database/session if needed.
- Serve files via controlled streaming downloads.
- Delete temp files and run orphan-upload cleanup jobs.
- Never store binary payloads in sessions or caches without an explicit memory budget.

## 26. Base64 and Extra Copies Inflate Peak Heap

A 12 MiB binary encoded as Base64 expands to roughly **4/3 as many encoded characters/bytes** (before padding, `String` encoding, and extra copies). Unoptimized code paths can simultaneously hold:

```text
byte[] source upload           12 MiB
byte[] encoded Base64          16 MiB (approx)
String/JSON serialization      extra memory per implementation
HTTP response buffer           extra memory
Multipart parser temp/buffers  extra memory/disk
```

Do not apply that ratio to claim Java `String`s always use 2 bytes/char: `String` storage varies by JDK version and contents; this simply warns that **multiple simultaneous copies can coexist**.

For large binaries, prefer streaming and avoid stuffing binary payloads into JSON/Base64 unless strictly required. If Base64 is mandatory, use bounded streaming encoders and measure peak memory on your target JDK/framework.

## 27. Temp Files, `tmpfs`, Disk Quotas, and Cleanup

Tomcat, multipart parsers, and applications write temp data to several locations:

- `java.io.tmpdir` or container/framework-configured temp directories.
- `@MultipartConfig.location`.
- `CATALINA_BASE/temp` or working directory depending on setup.
- Pod/container dedicated volumes.
- App-managed quarantine or object-store staging areas.

A 500 MiB temp file sits outside the Java heap, yet if written to **`tmpfs`**, it consumes memory-backed storage and drives cgroup memory pressure. If written to persistent/ephemeral disk, the risk is **disk/inode exhaustion** and node eviction.

Required policies:

1. Cap per-file and total-request sizes.
2. Cap concurrent uploads to prevent simultaneous spikes.
3. Choose non-public directories with strict ACLs/ownership and dedicated quotas.
4. Clean up on success, failure, client disconnect, and orphan timeouts.
5. Distinguish container-created temp files from app-copied staging files.
6. Monitor temp space, inodes, and pending file counts.
7. Check exact framework deletion rules rather than assuming restarts sweep everything clean.
8. On shared volumes, enforce unique filenames so tenants never overwrite each other.

`Part.delete()` requests cleanup of container part storage; it does not delete **files your app copied elsewhere**. Manage both lifecycles explicitly.

## 28. Servlet Multipart Limits Differ from Connector and Proxy Limits

Distinct limits exist across hops:

| Layer | Limit type | Do not confuse |
|---|---|---|
| Reverse proxy/ingress | Total request body, buffering, upload timeouts | Does not replace Servlet multipart parser limits |
| Tomcat Connector | `maxPostSize`, `maxSwallowSize`, parameter/part count limits per version | `maxPostSize` is not a universal cap on every request body type |
| Servlet multipart | `maxFileSize`, `maxRequestSize`, `fileSizeThreshold` | Does not protect temp volumes from many concurrent uploads |
| Application | Tenant/user quotas, MIME/content validation, file counts | Does not replace socket/body parsing protection |
| Filesystem/container | Disk bytes, inodes, ephemeral-storage, `tmpfs`/memory limit | Does not replace HTTP status codes and abuse controls |

Safe setups align limits **across layers**, test every hop, and return proper HTTP statuses such as `413 Content Too Large` when proxy/container rules reject oversized bodies. Never set `maxRequestSize=-1` assuming a reverse proxy protects every backend route—internal routes or bypasses may exist.

Some Tomcat versions impose separate part/parameter count caps with differing attribute names; verify docs for your exact Connector/parser version.

## 29. Slow Uploads and Peak Concurrency

Suppose 100 concurrent uploads of 8 MiB files are allowed. If code calls `readAllBytes()` into `byte[]`, in-memory content alone reaches:

```text
100 × 8 MiB = 800 MiB
```

Before accounting for sessions/caches/JVM overhead, metadata, extra copies, and direct/native buffers. Slow upload clients also hold connections open longer, multiplying in-flight requests, temp files, and state memory.

Defenses:

- Per-user/tenant/API-key upload limits.
- Concurrency and queue caps, not just file-size caps.
- Tight request/body receive timeouts at proxy and Connector.
- Offload heavy virus scanning or image/video transcoding off Tomcat request threads onto bounded executors.
- Use direct-to-object-storage uploads with short-lived signed URLs when architecture/security permit; let the backend store metadata and verify completion.
- For large files, use chunked/resumable upload protocols with idempotency and strict cleanup.
- Keep reverse proxy and Tomcat temp directories under separate quotas.

Signed upload URLs require tight scopes, short expiry, object name/size constraints, integrity checks, and authorization checks; never make direct-uploaded buckets public by default.

## 30. `ThreadLocal`, Background Tasks, and References Retaining Uploads Long-Term

Even with session/cache eviction, objects can stay pinned via:

```text
Request thread (reused in pool)
  └─ ThreadLocal value
       └─ UploadContext
            └─ byte[] / Part / HttpServletRequest
```

If `ThreadLocal.remove()` does not run in `finally`, long-lived Tomcat workers retain objects from old requests. This causes heap retention and can pin the **Webapp ClassLoader** across redeployments.

Example:

```java
private static final ThreadLocal<String> REQUEST_ID =
    new ThreadLocal<>();

public void executeWithRequestId(
        String requestId, Runnable task) {

    REQUEST_ID.set(requestId);
    try {
        task.run();
    } finally {
        REQUEST_ID.remove();
    }
}
```

Never store `HttpServletRequest`, `HttpSession`, `Part`, or large upload arrays in `ThreadLocal` without airtight scoped cleanup. With Servlet async/reactive code, `ThreadLocal` does not automatically propagate across callbacks or thread hops.

Background job queues can also capture request state via `Runnable` closures. Pass only **IDs and minimal data** into tasks, using bounded queues and lifecycle cleanup.

## 31. Webapp Classloader Leaks After Redeploy

Tomcat assigns a separate Webapp ClassLoader per WAR/Context. On redeploy, the old classloader can be reclaimed by GC only when zero live external references pin classes or objects of the old WAR.

```mermaid
flowchart TD
    COMMON["Common/container-level service"]
    THREAD["Long-lived thread / ThreadLocal"]
    LISTENER["Old listener or cache bean"]
    LOADER["Old Webapp ClassLoader"]
    OBJECTS["Old session/cache/upload objects"]
    COMMON --> THREAD --> LISTENER --> LOADER --> OBJECTS
```

Common reference retainers:

- WAR-created executor/timer threads never shut down via `shutdown()`.
- `ThreadLocal` values lingering on container worker threads.
- Uncleaned JDBC driver registrations and WAR-owned connection pools.
- Cache loaders/listeners/schedulers running past Context stop.
- Static collections in shared classloaders holding WAR objects.
- Globally registered MBeans/listeners never deregistered.
- Unfinished WebSocket sessions, callbacks, or upload tasks.

Symptoms: Metaspace/class counts and retained heap climb with every redeploy despite flat session counts on the new WAR. Compare classloader generations via heap dumps/JFR and verify framework shutdown hooks. Never rely solely on Tomcat leak warnings to assume all leaks are resolved.

## 32. Direct `ByteBuffer`, Connector I/O, and Off-Heap Memory

Tomcat NIO Connectors, HTTP/TLS, and I/O libraries may allocate outside the Java heap, e.g., **direct byte buffers** and native allocations.

To distinguish:

- `ByteBuffer.allocate(...)` allocates a heap buffer.
- `ByteBuffer.allocateDirect(...)` requests direct/native memory for buffer contents.
- TLS/native libraries and thread stacks consume off-heap memory.
- `-XX:MaxDirectMemorySize` relates to JVM direct-buffer allocation limits per version semantics, **not all native allocations**.
- `BufferPoolMXBean` exposes direct buffer counts and memory used/capacity; it does not equal total RSS.
- JVM heap dumps **cannot fully capture** native allocations or `tmpfs` usage.

Thus when post-GC heap is stable yet process/container memory rises, investigate direct buffers, threads, Metaspace, native libraries, and `tmpfs` rather than hunting Java `byte[]` inside heap dumps alone.

## 33. Heap Used, Heap Committed, RSS, and Container Memory Limits

Operational snapshot:

```text
Container memory limit:   2 GiB
JVM -Xmx:                 1.4 GiB
Heap used after GC:       0.9 GiB
Process RSS:              1.7 GiB
tmpfs files / page cache: varies by topology
```

Illustrative numbers. Process RSS spans multiple resident regions of the process and is not the sum of all filesystem caches. If a Pod uses a memory-backed volume, volume usage may charge against the container memory cgroup per platform even though it isn't JVM heap.

Never use `container limit = Xmx`. Budget room for:

- Metaspace, Code Cache, and JIT.
- Thread stacks and thread/executor counts.
- Direct/off-heap buffers, JNI/TLS/native libraries.
- GC bookkeeping and JVM runtime allocations.
- `tmpfs` volumes and co-located cgroup consumers.
- Upload/serialization/JSON/Base64 bursts.
- Sidecar containers if topology shares Pod-level limits.

When a container is **`OOMKilled`**, the JVM may not have time to log `java.lang.OutOfMemoryError` or write a heap dump; the kernel/runtime terminates the process externally. Inspect Pod/OS events, cgroup metrics, and restart reasons.

## 34. Practical Sizing: Combining Different Budgets

Suppose a Tomcat instance has these memory demands:

| Component | Illustrative estimate |
|---|---:|
| Sessions: 20,000 × 12 KiB retained | ~234 MiB |
| Cache weight/data + overhead | ~180 MiB |
| Request/JSON/temporary allocations | 150–300 MiB in workload tests |
| Framework/classes/other heap items | 200–350 MiB |
| Metaspace/direct/threads/native | measure separately |
| `tmpfs` uploads | highly variable; measure off-heap |

This is a **capacity worksheet**, not strict addition: retained graphs may share objects, allocations may be transient, cache weights exclude full heap overhead, and off-heap sits outside `-Xmx`.

Sizing workflow:

1. Measure steady-state post-GC live heap.
2. Ramp session and cache key cardinality in staging.
3. Generate realistic concurrent uploads.
4. Measure peak heap, GC pauses, RSS, `tmpfs`, disk, FDs, and HTTP p95.
5. Reserve headroom for bursts, deploys/redeploys, and downstream slowdowns.
6. Enforce **verifiable budgets** on sessions/caches/uploads.
7. Set `-Xmx` and container limits from measurements and availability policies.
8. Re-test after upgrading JDK, Tomcat, logging, cache libraries, or multipart settings.

Never apply a fixed `Xmx`/container ratio across systems without measuring actual native and `tmpfs` usage.

## 35. Metrics to Monitor for Memory Retention

| Source | Metric to watch | Notable behavior |
|---|---|---|
| JVM | Heap used/max, after-GC occupancy, GC pauses | Steady live-set growth, long pauses |
| JVM non-heap | Metaspace used, class count | Climbing across repeated redeployments |
| OS/container | RSS, working set, memory limit, OOM events | Cgroup memory hugging limit despite spare heap |
| Tomcat Session Manager | Active sessions, creations, expirations, rejected sessions | High or non-dropping session counts |
| Cache library | Estimated size, weighted size, hits/misses, evictions, load duration | Unbounded keys, eviction not running |
| Upload application | In-flight uploads, bytes, temp files, rejects, cleanup errors | Rising peak uploads or orphan files |
| Temp filesystem | Bytes/inodes and quotas | Disk/`tmpfs` nearing full |
| Direct buffers/threads | `BufferPoolMXBean`, thread count, NMT | RSS climbing disproportionately to heap |
| HTTP | Requests/s, p95/p99, 4xx/5xx, upload duration | Load bursts aligning with memory spikes |

Exact metric names differ across Tomcat, Micrometer, Prometheus, and frameworks. Some require custom instrumentation or JMX MBeans; never assume Tomcat exports every cache/upload metric automatically.

**Never use session IDs, filenames, user IDs, or request IDs as Prometheus tags**: cardinality explodes and sensitive data leaks.

## 36. Signals Distinguishing Real Leaks from Valid Session/Cache Growth

| Observation | Possibility | How to verify |
|---|---|---|
| Post-GC heap climbs with active sessions | Large session state or session growth | Measure retained bytes/session, attributes, expiry |
| Post-GC heap climbs with cache entries | Cache growth or unreached steady cap | Cache size/weight/eviction metrics |
| Heap jumps then drops at GC | Normal allocation burst | GC logs/JFR allocation profiling |
| Heap stays high after sessions expire | Live refs in cache/static/threads | Heap dump dominators/paths to GC roots |
| Metaspace climbs across redeploys | Webapp ClassLoader leak | Classloader generations, threads, MBeans |
| RSS climbs while heap stays flat | Native/direct/thread/`tmpfs` pressure | NMT, buffer pools, cgroup metrics |
| Disk/`tmpfs` grows during uploads | Uncleaned temp files or concurrent peaks | File inventory, quotas, cleanup logs |
| OOM on large file uploads | `readAllBytes()`/Base64/serializer copies | Allocation profiling, code paths |
| GC pauses rise and throughput drops | Large live-set, allocation pressure, or GC config | GC telemetry, post-GC heap, CPU |
| Only one node climbs in memory | Cache/session stickiness, leak, or version drift | Compare node configs, traffic, deployments |

Do not call a "memory leak" merely because heap rises between two GCs. Java may expand committed heap and keep it for reuse while post-GC live-set stays flat.

## 37. Diagnostic Tools: `jcmd`, JFR, Heap Dumps, and NMT

Java tools help collect evidence in staging or production under approved procedures.

JDK observation commands (where `PID` is the Tomcat process):

```bash
jcmd <PID> VM.version
jcmd <PID> GC.heap_info
jcmd <PID> Thread.print
```

Histogram:

```bash
jcmd <PID> GC.class_histogram
```

Some histogram calls induce pauses, add overhead, or require attach privileges; behavior varies by JDK/flags. **Never run repeatedly on stressed production JVMs** without impact review.

JFR captures allocation, GC, thread, and JVM events per profile:

```bash
jcmd <PID> JFR.start name=memory-check settings=profile duration=2m
jcmd <PID> JFR.dump name=memory-check filename=/srv/diagnostics/tomcat.jfr
```

Commands assume `/srv/diagnostics` is writable and JFR is supported on the running JDK. JFR adds overhead; tailor capture settings to version and data sensitivity.

Heap dump:

```bash
jcmd <PID> GC.heap_dump /srv/diagnostics/tomcat-heap.hprof
```

**Heap dumps can be massive, pause the JVM, fill disks, and contain passwords, tokens, session data, and PII.** Capture only with approval, disk quota, and security controls; never upload dumps to public locations.

Native Memory Tracking (NMT) must be enabled at JVM startup per supported flag, e.g., `-XX:NativeMemoryTracking=summary`:

```bash
jcmd <PID> VM.native_memory summary
```

NMT covers only JVM-tracked native groups; it omits third-party native allocations and `tmpfs`. If the JVM launched without NMT, do not expect `summary` to supply historical data.

## 38. Analyzing Heap Dumps: Find Retained Graphs, Not Just Byte Totals

With a heap dump and analyzer like Eclipse Memory Analyzer (MAT):

1. Identify growing object types: `byte[]`, `HashMap$Node`, `ArrayList`, session objects, cache entries.
2. Inspect the **dominator tree** and retained sizes.
3. Trace **path to GC roots** for major retainers.
4. Check whether the root is Session Manager, cache singleton, static `Map`, `ThreadLocal`, executor queue, or old classloader.
5. Compare dumps taken at matched timestamps/loads when available.
6. Correlate object counts with session/cache/upload metrics.
7. Spot where objects meant to disappear after timeout/logout/eviction/redeploy remain referenced.
8. Fix ownership/lifecycle, then re-test to confirm live-set drops.

For instance, a 30 MiB `byte[]` may be an active file upload legitimately in flight. It is a leak only if it survives **after the work finishes** with no valid reason. Conversely, millions of tiny session-attribute objects can exhaust heap without any single giant object.

## 39. Incident Runbook: High Heap or `OOMKilled`

When Tomcat triggers memory alerts:

1. **Assess impact:** latency, 5xx, restarts, OOMs, cgroup memory, and disk/`tmpfs`.
2. **Classify source:** GC heap, native/RSS, Metaspace, temp disk, or upload `tmpfs`.
3. **Correlate workload:** active sessions, cache entries, in-flight uploads, RPS, recent deploys.
4. **Check remaining headroom:** heap, disk, inodes, FDs, DB pool, thread counts.
5. **Mitigate safely:** block oversized uploads, cap concurrency, toggle off non-essential features, or roll back suspect releases.
6. **Avoid recklessly deleting live session/upload data:** doing so can drop transactions or user files.
7. **Gather safe evidence:** metrics, logs, GC telemetry, JFR; heap dump only if authorized and space allows.
8. **Inspect reference owners:** session Manager, caches, classloaders, static maps, `ThreadLocal`s, executors.
9. **Fix lifecycles:** invalidate expired sessions, bound caches, stream uploads, clean temp files, shut down resources.
10. **Canary/rolling deploy:** monitor post-GC heap, RSS, temp usage, and OOM/restart rates.
11. **Verify recovery:** memory stabilizes under matched load, cache eviction works, temp storage drops after requests.
12. **Postmortem:** add capacity budgets, alerts, regression tests, and evidence retention rules.

A larger `-Xmx` may temporarily stop heap OOMs yet **push the container over its memory limit** without headroom for native/`tmpfs`. Never rely on scheduled restarts every few hours as a permanent leak cure.

## 40. Practice A: Measuring Session Impact

**Goal:** demonstrate how session counts and attribute sizes drive live heap.

1. Prepare staging Tomcat with a Servlet creating sessions holding **small, bounded** test data.
2. Create test sessions from distinct clients and record active session counts.
3. Add a bounded attribute (e.g., a 4 KiB array) **strictly in the test environment**.
4. Compare post-GC heap and session count before/after.
5. Call logout/invalidate on sessions or wait for configured expiry.
6. Observe after natural GC and session-manager cleanup; do not expect instant byte drops.
7. Add a test static cache reference to observe objects surviving invalidation, then clean up.
8. Check `Webapp ClassLoader` across several staging redeployments.
9. Record measurements and explain gaps from GC timing, graph sharing, and committed memory.

Never use real accounts, tokens, or PII in heap tests.

## 41. Practice B: Bounded Caches and Cache Stampedes

**Goal:** contrast unbounded growth against controlled eviction.

1. Build a small unbounded cache in staging, populate dummy keys, and measure heap/entry count.
2. Swap to a cache bounded by `maximumWeight` or `maximumSize`.
3. Insert many new keys and monitor cache weight/`estimatedSize` and evictions.
4. Send concurrent requests for one missing key to observe loader invocations.
5. Add single-flight/atomic loading or concurrency caps and measure reload count.
6. Test short TTLs; verify expiration via cache access/maintenance.
7. Verify no user IDs/filenames/raw URLs appear in metric tags.
8. Stop/redeploy the app and verify cache/executor cleanup.
9. Document hit rates, load latency, peak observed heap, and trade-offs.

Never load millions of entries into an unbounded `Map` on shared machines; ramp gently with explicit stop caps.

## 42. Practice C: Large Uploads Without Proportional Heap Growth

**Goal:** distinguish temp files, heap buffers, and concurrency.

1. Prepare staging with dedicated temp directory quotas and quarantine volume.
2. Deploy a `@MultipartConfig` Servlet capping file and request sizes.
3. Upload 1 MiB, 8 MiB, and over-limit files; record HTTP statuses and memory.
4. Check where `getPart()` writes temp files rather than just reading controller code.
5. Compare streaming handling against a test implementation using `readAllBytes()` (never ship the latter to production).
6. Test 5, 20, 50 concurrent uploads **within staging quotas**; track heap, RSS, temp bytes, FDs, and p95.
7. Simulate client disconnects or mid-stream I/O errors; verify temp files are cleaned up.
8. If using `tmpfs`, watch cgroup memory; if using disk, watch disk bytes/inodes.
9. Test exceeding `maxRequestSize` and verify which layer rejects it.
10. Apply lifecycle cleanup and orphan cleanup; confirm zero temp files remain afterward.
11. Never expose unscanned quarantine files or use submitted filenames as disk paths.
12. Restore configs and write a peak-resource report by concurrency.

Test uploads require approval; avoid filling shared storage and never run against production.

## 43. Symptom-Based Troubleshooting

| Symptom | Common causes | Verification steps |
|---|---|---|
| Heap used climbs with sessions | Oversized session attributes or long inactivity timeouts | Session count, retained attributes |
| User logs out yet heap stays high | GC hasn't run or cache/static/thread retains object | Paths to GC roots |
| Heap climbs steadily across redeploys | Webapp ClassLoader/thread/listener/driver leaks | Classloaders, Metaspace, JFR/dumps |
| Rising GC pauses, high HTTP p99 | Large live-set/allocations, heap sizing, or GC pressure | GC telemetry, post-GC heap |
| RSS climbs while heap stays flat | Direct buffers, threads, native libs, `tmpfs` | `BufferPoolMXBean`, NMT, cgroup metrics |
| Pod `OOMKilled`, no Java OOME | Cgroup limit breached, kernel killed JVM | Pod events, RSS/`tmpfs`, limits |
| Small uploads OK, big files OOME | `readAllBytes()`, Base64, or multiple copies | Allocation profiling, servlet code |
| Upload returns 413 | Proxy/Servlet multipart caps blocked request | Identify returning layer and config |
| Slow uploads stall Tomcat | Excess in-flight requests, parser/disk/scan bottlenecks | Concurrency, proxy, thread dumps |
| Temp directory full | Orphan multipart files, missing quotas | Disk/inodes, cleanup logs |
| `threshold=0` yet heap still rises | Metadata/buffers/app copying payloads | Heap allocations, code paths |
| Cache memory ignores TTL | Eviction maintenance hasn't run or external refs hold values | Cache stats, heap roots |
| Low cache hit rate, DB overloaded | Cache stampede, poor keys, synchronized TTL expiry | Load counts, misses, DB RPS |
| Memory grows with tenants | Unbounded cache/session key cardinality | Per-tenant budgets/quotas |
| Using Redis yet Tomcat still OOMs | Local near-cache/serialization buffers | Heap dump, buffers, Redis client |
| Deleted files yet disk stays full | Open file descriptors or filesystem snapshots | Open file handles, storage quotas |
| Tomcat session metrics missing | Manager/MBean/binder disabled or version mismatch | JMX/config/monitoring setup |
| Raised `-Xmx` then Pod `OOMKilled` | Starved native/`tmpfs` headroom | Container limit and process memory |
| Session replication spikes bandwidth/heap | Large attributes, extra copies, serialization overhead | Cluster Manager metrics, network |

Never change session timeout, cache policy, `-Xmx`, upload threshold, and proxy limits all at once without knowing individual impact. Test one measurable hypothesis at a time and verify post-deploy.

## 44. Production Checklist: Sessions, Caches, and Uploads

- [ ] Distinguished heap, Metaspace, direct/native, thread stacks, disk, and `tmpfs`.
- [ ] Monitored post-GC heap and RSS/container memory rather than instantaneous heap used alone.
- [ ] Kept session attributes tiny without file bytes or entire entity graphs.
- [ ] Used `getSession(false)` on routes not needing sessions to prevent unnecessary session creation.
- [ ] Verified session timeout units and logout/invalidation logic.
- [ ] Sized session Manager/replication/persistence for footprint and failover.
- [ ] Treated `Serializable` neither as memory compression nor data security.
- [ ] Bounded active sessions and defended against session-creation abuse where needed.
- [ ] Bounded local caches by size/weight with TTL/TTI and explicit invalidation.
- [ ] Included keys, metadata, copies, and headroom in cache memory budgets.
- [ ] Prevented raw URLs, tokens, or unbounded user inputs from inflating cache keys.
- [ ] Tracked cache hit/miss/eviction/load-failure metrics and guarded against stampedes.
- [ ] Accounted for TTL, cost, network, and security risks in external caches/session stores.
- [ ] Bounded uploads per-file, per-request, part count, and concurrency.
- [ ] Isolated multipart temp/quarantine directories outside public webroots with ACLs/quotas/retention.
- [ ] Streamed/chunked large files instead of calling `readAllBytes()`.
- [ ] Kept `Part`, `InputStream`, and uploaded `byte[]` out of sessions and static caches.
- [ ] Avoided redundant Base64/JSON copies for large binaries.
- [ ] Cleaned up both parser temp files and app-copied files on errors/disconnects.
- [ ] Never used client-submitted filenames to build storage paths.
- [ ] Enforced malware scanning, content validation, and tenant quotas before publishing files.
- [ ] Aligned limits across reverse proxy, Connector, and Servlet multipart configs.
- [ ] Cleaned up `ThreadLocal`, executors, listeners, caches, and connections on undeploy.
- [ ] Checked classloader generations and Metaspace across multiple redeployments.
- [ ] Reserved native/direct/thread/`tmpfs` headroom between `-Xmx` and container limits.
- [ ] Monitored active sessions, cache weight, in-flight uploads, and temp bytes/inodes.
- [ ] Secured heap dumps/JFR with quotas, access approvals, and retention.
- [ ] Alerted on OOM events, GC pauses, RSS pressure, disk/`tmpfs` quotas, and cleanup errors.
- [ ] Load-tested scaling session counts, cache cardinality, and concurrent uploads.
- [ ] Refrained from treating `-Xmx` increases as the default cure for rising memory.
- [ ] Maintained a runbook separating heap/native/disk incidents with rollback and verification.

**Sessions retain user state across requests; caches retain reusable data; uploads retain content and buffers during transfer/parsing/processing.** All three can consume massive resources if **count × size × lifetime** goes unbounded. In Tomcat production, the core defense is **small sessions, bounded caches, streamed uploads with quotas and cleanup, understanding GC roots, separating heap from native/`tmpfs`, and monitoring real workloads**. Once you measure exactly which region holds memory, operations can eliminate the root cause instead of bumping `-Xmx` and waiting for the next outage.
