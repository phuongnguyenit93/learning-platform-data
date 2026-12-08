# Impact of Sessions, JSP, and Library Scanning

An Apache Tomcat instance that starts slowly, shows high latency on the first request, or grows heap after several hours is not necessarily short on `maxThreads` or in need of a different Garbage Collector. Three areas rarely measured separately are **HTTP sessions**, **JSP/Jasper**, and **JAR/classpath scanning**. Each carries distinct costs: sessions hold objects in memory and may require expiration, persistence, or replication; JSPs may need translation to Servlets, compilation, and class loading; JAR scanning reads library metadata to discover Servlet pluggability components or JSP tag libraries. Combined, a large WAR packed with JARs, uncompiled JSPs, and tens of thousands of sessions suffers long deploy times, high cold-request latency, frequent GC, and failover overhead.

This lesson belongs to the **Performance** chapter of the Apache Tomcat module on operating the servlet container for Java web apps. We examine each mechanism, before/after metrics, bounded Tomcat 11 configs, production-like testing, and incident runbooks. Examples use Jakarta Servlet/Jakarta Pages and Java 17+; for Tomcat 9 using `javax.*` or different Jasper/GC behavior, verify docs for your exact version.

**Guiding principle:** optimizing never means disabling correctness or security features. Overly short session timeouts drop logged-in users; skipping the wrong JAR drops a `ServletContainerInitializer`, TLD, or `web-fragment.xml`; JSP settings suited only to immutable WARs break apps generating dynamic JSPs. Measure and verify functionality first, then apply controlled changes.

## 1. Performance Has Distinct Phases—Measure the Right Phase

Separate at least four phases:

| Phase | Dominant mechanisms | Observable indicators |
|---|---|---|
| **Startup/deploy** | JAR scanning, web fragments, `ServletContainerInitializer`, Spring startup, TLD scans, Servlet/Filter registration | Deploy duration, CPU/I/O, JARs scanned, Catalina logs |
| **First request (cold)** | JSP translation/compilation, class loading, lazy initialization, JIT, cache warm-up | First-hit TTFB, compilation logs, `work` directory, heap/CPU |
| **Steady-state** | Session lookup/update, JSP rendering, tags/EL, allocations/GC, dependency latency | RPS, p95/p99 latency, allocations, active sessions, busy threads |
| **Restart/redeploy/failover** | Session persistence/replication, classloader teardown, JSP reload, JAR re-scan | Reload duration, session survival, replication bytes, GC/Metaspace |

~~~mermaid
flowchart TD
    A["Tomcat start / deploy WAR"] --> B["Webapp classloader + JarScanner"]
    B --> C["web.xml / fragments / SCIs / TLD metadata"]
    C --> D["Context ready"]
    D --> E["First HTTP request to JSP"]
    E --> F["Jasper translates + compiles JSP if needed"]
    F --> G["JSP Servlet service"]
    G --> H["Session lookup/create/update"]
    H --> I["Response to client"]
    H --> J["Heap + expire/persist/replicate if configured"]
    D --> K["Regular requests"]
    K --> G
~~~

This is an overview path, not a rigid trace for every request. Sessions may be accessed **before** JSP via authentication Filters, frameworks, or Servlets; precompiled JSPs need no compilation on arrival; tag library discovery can also occur inside Jasper's lifecycle. The diagram separates where costs arise without prescribing fixed ordering for all apps.

### Distinguishing Wall-Clock Time from CPU

- A 20-second startup with low CPU may be waiting on disk/network/DB rather than `JarScanner`.
- A 500 ms first JSP hit may stem from compilation, or from a cold SQL cache or JIT warm-up.
- High heap with steady latency may reflect valid caching; post-GC heap rising steadily alongside session counts is far more suspicious.
- HTTP 500s after skipping JARs are not a "performance gain"—they are correctness regressions.

Every experiment must fix WAR checksum, JDK, Tomcat version, JVM flags, CPU/memory limits, session counts, data, and cold/warm state. Comparing nodes without controlling these variables produces false conclusions.

## 2. What Does `HttpSession` Store and Why Does It Affect Heap?

`jakarta.servlet.http.HttpSession` holds per-client state across HTTP requests—often user IDs, small carts, CSRF/auth state, wizard progress, or temporary data. With Tomcat's `StandardManager`, active sessions reside inside JVM memory. The cost goes well beyond a session ID string:

~~~text
StandardManager / session registry
  |
  +-- Session object + metadata (id, timestamps, status...)
  |     |
  |     +-- Attribute map
  |           +-- userId: String
  |           +-- cart: CartDto
  |           +-- preferences: Map
  |           +-- nested collections, strings, byte arrays...
  |
  +-- Runtime mechanisms: expiration, listeners, optional persistence
  +-- Optional cluster replication / external store integration
~~~

Many sessions referencing large objects keep entire object graphs alive across GC cycles. A single attribute referencing a Hibernate entity, long history list, uploaded file, or report byte array inflates retained heap far beyond the raw attribute size.

**Session cookies carry only the session identifier** (usually `JSESSIONID`), not the server-side Java objects. Claiming "every request resends the whole shopping cart in a cookie" misrepresents standard server-side sessions. Per-request overhead comes from lookup/locking/filter logic, whereas the heavy cost of sessions is **retention + expiration + persistence/replication when enabled**.

### Sessions Are Not Connections

HTTP/1.1 keep-alive or HTTP/2 connections can carry many requests, and requests for one session can arrive over different connections. Conversely, stateless requests need no session at all. Never equate session counts with open sockets or busy threads.

### Signs Sessions Are the Culprit

- `activeSessions` climbs alongside retained heap/Old Gen and GC pressure.
- After login waves, post-GC heap stays elevated compared to stateless traffic.
- Redeploys or restarts slow down when many sessions must be persisted/restored.
- In clusters, p99 latency rises alongside serialized/replicated byte volume.
- Session expiry callbacks or bulk cleanup trigger periodic CPU/GC spikes.

A high `activeSessions` count alone does not prove a leak; real users stay signed in. Evaluate real user counts, TTL, per-session size, and traffic.

## 3. Estimating Session Footprint and Memory Budgets

For rough sizing:

\[
\text{Session retained heap (approx.)}
\approx \text{activeSessions} \times \text{average retained bytes/session}
\]

With 20,000 sessions averaging **16 KiB retained heap/session**:

\[
20{,}000 \times 16\,\text{KiB} = 312.5\,\text{MiB}
\]

If those 20,000 sessions retain **64 KiB/session**, retained heap jumps to ~**1.22 GiB**, before accounting for variance and GC overhead. This is pure arithmetic, not a Tomcat default. Measure actual `retained bytes/session` via heap dumps/MAT, allocation profiling, or load tests; summing JSON file sizes rarely reflects true in-heap object graphs.

| Factor | Potential impact | How to verify |
|---|---|---|
| Active session count | Increases session objects and total attributes | Manager JMX, login/logout dashboards |
| Large attribute maps | Retains bulky DTOs/collections | Heap dumps, retained paths |
| Long TTL | Idle sessions remain in memory longer | `session-timeout`, expiration metrics |
| Unintended session creation | Anonymous visitors consume memory | Audit `getSession()`/Filter/JSP defaults |
| Replication | Adds serialization, network traffic, cross-node copies | Cluster metrics, packets/CPU, failover |
| Persistence | Disk/DB I/O and requires `Serializable` | Restart tests, Store latency |
| Session listeners | Burns CPU/I/O on create/destroy/update | JFR, thread stacks, sampled logs |

### Headroom Matters More Than Naive `-Xmx` Math

On a 4 GiB heap, never allocate "3 GiB just for sessions" from simple multiplication. The JVM also needs room for request/response objects, JSON/XML buffers, JSP rendering, caches, non-heap class metadata, thread stacks, and direct buffers. Load-test to measure **post-GC heap, process RSS, and latency** at expected steady and peak session counts.

In a cluster using all-to-all `DeltaManager`, each node holds replicas of other nodes' sessions; adding nodes multiplies total copies and memory/network overhead. Never size with `activeSessionsLocal × size` while forgetting replicas.

## 4. Avoiding Unintended Session Creation

The Servlet API distinguishes:

~~~java
// Returns existing session or null without creating a new one.
HttpSession existing = request.getSession(false);

// Creates a new session if absent: call only when business logic requires it.
HttpSession session = request.getSession(true);
~~~

On public/stateless endpoints—images, catalogs, health, status APIs—use `getSession(false)` to read **existing** state instead of calling `getSession()` everywhere "just in case". Frameworks and security Filters can also create sessions for auth state or saved requests, so audit the entire filter chain rather than Controllers alone.

### Servlet Pattern That Avoids Creating New Sessions

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/catalog")
public class CatalogServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(false);
        boolean signedIn =
                session != null && session.getAttribute("userId") != null;

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println(
                signedIn ? "Returning customer" : "Guest");
    }
}
~~~

**Goal:** read a session only if one exists; never emit new session cookies to anonymous visitors. Test through proxies/caches and verify no upstream Filter calls `getSession(true)` beforehand.

### JSP Enables Sessions by Default

Under Jakarta Pages/JSP, JSP pages default to `session="true"`. When a page truly needs no session, declare:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" session="false" %>
<!doctype html>
<html><body><h1>Public catalog</h1></body></html>
~~~

Depending on the JSP runtime and tags/frameworks used, `session="false"` makes the implicit `session` variable unavailable in that JSP. **Never apply it blindly** to pages relying on session scope, login state, CSRF tokens, or session-dependent custom tags. Confirm effectiveness by checking `Set-Cookie: JSESSIONID`, session creation rate, and login/logout flows.

### Changing Session Semantics Carries Security Risk

Switching stateful authentication to stateless is not purely a memory optimization: it requires designing token lifetimes, revocation, CSRF, session fixation defenses, `SameSite`/`Secure`/`HttpOnly` cookies, logout, and authorization checks. Never alter Spring Security `SessionCreationPolicy` or strip session state without full end-to-end security testing.

## 5. Managing TTL and `maxActiveSessions`

In `WEB-INF/web.xml`, session timeout is specified in **minutes**:

~~~xml
<session-config>
    <session-timeout>20</session-timeout>
</session-config>
~~~

Or programmatically in a Servlet:

~~~java
HttpSession session = request.getSession();
session.setMaxInactiveInterval(20 * 60); // seconds
~~~

Watch the units: `web.xml` `session-timeout` uses minutes; `setMaxInactiveInterval` uses seconds. Timeouts govern when idle sessions expire; **they do not guarantee heap drops on that exact second**, as background expiry sweeps, listeners, and GC follow separate lifecycles.

Tomcat lets you configure `Manager` inside `Context`. Example capping active sessions for one app:

~~~xml
<Context>
    <Manager className="org.apache.catalina.session.StandardManager"
             maxActiveSessions="15000" />
</Context>
~~~

This is a lab Context fragment, not a complete `server.xml`. Per Tomcat 11 documentation:

- `maxActiveSessions=-1` is the default, meaning **no cap under this parameter**.
- Once reached, attempts to create new sessions can fail with `IllegalStateException`. It is not a queue or graceful rate limiter.
- `StandardManager` defaults to keeping active sessions in memory; `pathname` enables restart persistence when configured (defaulting to `null` in documented defaults).
- Each Context owns its own Manager. Capping one Context at 15,000 does not enforce a global limit across all WARs in the JVM.

Because failing session creation breaks logins, pair limits with capacity tests, error handling, and alerts. Never treat `maxActiveSessions` as the sole fix when an endpoint leaks sessions to anonymous traffic.

### Watch Out for Session Expiry Listeners

`HttpSessionListener.sessionDestroyed` runs cleanup logic on expiry. If listeners execute blocking SQL/network calls or scan huge maps synchronously, batch expirations spike latency. Keep listener work bounded, enforce timeouts on external calls, and test mass expirations. Optimizations must preserve logout/business cleanup correctness, not just lower CPU.

## 6. Session Persistence and Replication: Performance vs. Availability

Common models:

| Model | Where state lives | Benefit | Cost / risk |
|---|---|---|---|
| In-memory session, no replication | Single JVM | Simple, minimal serialization/network | Node loss drops sessions; users must re-login |
| Load-balancer sticky sessions | State stays on one node | Low state distribution while healthy | Stickiness alone cannot save state if node dies |
| Tomcat `DeltaManager` | Replicated to every cluster node | Failover state across nodes | Network/copy/serialization grows with cluster size |
| Tomcat `BackupManager` | Primary + one backup node | Fewer replicas than all-to-all | Still requires replication/consistency/failover testing |
| `PersistentManager` + Store | Swaps/backs up state to disk/DB store | Can trim memory per policy and aid persistence | Disk/DB latency, serialization, I/O, store availability |
| Framework-managed external store | Redis/DB or dedicated store | Scales/fails over per framework architecture | Network round trips, serialization, TTL, cache consistency |

**These options do not enable themselves just because multiple Tomcat nodes run.** Clustering, `<distributable/>`, `SessionManager`, `Store`, sticky routing, and framework layers (like Spring Session/Redis) must align. Never stack two competing session managers without understanding ownership.

### `DeltaManager` vs. `BackupManager`

Per Tomcat 11 docs, `DeltaManager` replicates session changes to **all nodes** and fits small, homogeneous clusters; clustering docs advise reconsidering beyond roughly four nodes. `BackupManager` replicates to **one backup node**, scaling better for larger clusters. Both incur serialization and data-transfer costs.

Replication can run async or sync depending on `channelSendOptions` and config. **Sync** makes requests wait for replication acknowledgments, raising tail latency; **async** reduces request-path delay at the risk of a data-loss window if a node crashes before replication finishes. Never pick one by RPS alone while ignoring failover correctness.

### Do Not Mutate Session Attributes Silently

Replication frameworks often detect "dirty" sessions via `setAttribute`/`removeAttribute` or Manager/Valve dirty tracking. Code like:

~~~java
// May miss dirty tracking depending on implementation/replication policy.
Cart cart = (Cart) session.getAttribute("cart");
cart.addItem(item); // Mutates nested object without calling setAttribute again.
~~~

must be tested against your exact `SessionManager`. Prefer immutable values followed by `setAttribute("cart", newCart)` or framework-documented mechanisms, while accounting for concurrent requests on the same session. **Never assume every Tomcat Manager detects nested object mutations identically.**

### `Serializable` and Serialization Cost

When session persistence or replication is used, attributes generally must implement `Serializable` with serializable object graphs. Never store live `Connection`, `EntityManager`, threads, sockets, streams, or Hibernate sessions in `HttpSession`.

Even serializable objects can cause:

- Large payloads, high marshal/unmarshal CPU, GC churn.
- Version incompatibilities across rolling deployments running mixed WAR versions.
- Deserialization risks if store/replication trust boundaries are exposed.
- State corruption when mutable attributes are edited concurrently.

In clusters, protect replication networks, credentials, and stores; avoid storing excessive secrets in serialized sessions or exposing replication traffic to untrusted nodes.

## 7. Metrics and Methods for Finding Session Costs

Tomcat Manager/Context expose MBeans/metrics depending on Manager implementation and exporter. Collect:

| Metric / signal | Question answered |
|---|---|
| `activeSessions` | How many sessions are currently alive? |
| `sessionCounter` / `expiredSessions` | Are creation and expiry rates abnormal? |
| `rejectedSessions` | Are sessions hitting `maxActiveSessions`? |
| Post-GC heap, Old Gen, allocation rate | Are sessions retaining long-lived objects or churning garbage? |
| Login/logout success/error rates | Are users losing sessions or re-authenticating abnormally? |
| Per-endpoint session creation (instrumented) | Which public endpoints are creating sessions? |
| Session serialization/persistence latency | Is state sync raising tail latency or slowing restarts? |
| Cluster replication bytes/events/queues | How much network/CPU does sync consume? |
| App p95/p99, RPS, GC pauses | Does session cost impact user-facing SLOs? |

Not every metric shares identical names everywhere. `Manager` MBean names depend on Context/Host/Manager; serialization overhead may require custom instrumentation. When exporting to Prometheus, never label by `JSESSIONID`, user ID, or request ID: cardinality explodes and leaks privacy-sensitive IDs.

### Staging A/B Verification Exercise

1. Run an **anonymous stateless** workload for 15 minutes; record baseline heap/GC/latency.
2. Run identical traffic creating small sessions; measure active counts and retained heap.
3. Hold session counts constant while scaling attribute payloads from small to large under control.
4. Enable persistence/replication per target topology and measure bytes/latency.
5. Stop traffic and wait past the TTL/expiration window; verify where session count and heap settle.
6. Take an approved heap dump if needed; inspect retained paths instead of estimating from JSON sizes.

Change one factor at a time to isolate costs from **session count**, **attribute size**, or **persistence/replication**. Never create hundreds of thousands of test sessions in production.

## 8. JSP Is Not Static HTML: Jasper's Lifecycle

Tomcat 11 uses **Jasper 2** for Jakarta Pages 4.0. A JSP is a Servlet source generator: Jasper parses the JSP/taglibs, generates Java source, compiles it to bytecode, and loads the Servlet class to serve requests. Consequently, an `index.jsp` inside a deployed WAR **is not necessarily compiled** at deployment time.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat / JspServlet
    participant J as Jasper / JDT Compiler
    participant W as work/ + WebappClassLoader

    B->>T: GET /shop/index.jsp (first hit)
    T->>J: Resolve JSP + tags + dependencies
    J->>W: Generate Java & compile class
    W-->>T: Compiled JSP Servlet available
    T-->>B: HTTP 200 response
    B->>T: GET /shop/index.jsp (subsequent hits)
    T->>W: Reuse compiled servlet if valid
    T-->>B: Response without recompiling
~~~

In production, **on-demand JSP compilation** (lazy/first-hit compilation) causes latency spikes missed by warm benchmarks. Conversely, precompiling all JSPs during build shifts translation/compilation into CI/CD, cutting first-hit spikes at the cost of build time, artifact size, and strict Tomcat-version alignment.

### Where Costs Arise

- Parsing JSP syntax, directives, and tag libraries.
- Resolving `taglib` URIs, TLD metadata, and tag files.
- Generating Java servlet source and compiling with Eclipse JDT.
- Writing generated Java/class files into `scratchdir` (defaulting under Context `work`).
- Loading new classes into `WebappClassLoader`, adding Metaspace/class-loading cost.
- First-hit execution, JIT warm-up, and initial DB/cache fetches.

Not all JSP latency is compilation. JSPs can run JSTL loops, EL property lookups, reflection/DB-calling custom tags, accidental session creation, and nested includes. Even once compiled, **rendering** consumes CPU, allocations, heap, and sometimes I/O.

## 9. Separating Cold JSP Latency from Steady-State Render Latency

Hypothetical example for a WAR with 200 JSPs:

| Measurement | First hit after deploy | Warm hit after several calls |
|---|---:|---:|
| `/shop/catalog.jsp` TTFB | 480 ms | 22 ms |
| JSP compile | 330 ms | ~0 ms |
| DB/API dependency | 80 ms | 12 ms |
| Page render + other overhead | 70 ms | 10 ms |

These values illustrate **the concept**, not an official benchmark. If the first page hit takes 480 ms, you cannot blame all 480 ms on Jasper. Trace individual stages, inspect `work` directory/compile logs, stub dependencies or precompile, and re-measure under identical load.

### Warm-Up Benefits and Limits

During deployment, hitting a small set of **safe URLs** can warm JSPs, JIT, and caches:

1. Pick side-effect-free pages exposing no sensitive data.
2. Use proper identities or fixtures to exercise needed branches.
3. Warm each node before shifting production traffic onto it.
4. Measure compile time/TTFB and confirm output/version.
5. Never hit URLs that alter orders, charge payments, create bulk sessions, or touch admin endpoints just for warm-up.

Warm-up shields real users from cold-start spikes **yet does not replace** precompilation or fix slow custom tags. With many templates and dynamic JSP/tag files, hitting one URL will not compile every dependency.

### Other Diagnostic Clues

- Only the first post-deploy/restart request is slow, then fast: suspect lazy compile, JIT, or cold caches.
- Every JSP request is slow: suspect rendering, DB calls, tags/EL, or development-mode file-modification checks.
- Requests sporadically stall after JSP edits: suspect recompile/dynamic development mode.
- JSON Servlets run fast while JSP views with the same business data lag: measure view rendering and tag execution directly.

## 10. Configuring Jasper for Production

Jasper is served by `org.apache.jasper.servlet.JspServlet`, declared in Tomcat's `$CATALINA_BASE/conf/web.xml`. Individual web apps may also declare custom configs/mappings; confirm the **effective `JspServlet`** before tuning, never creating duplicate mappings.

Illustrative `init-param` tweaks on the existing `jsp` servlet:

~~~xml
<!-- Add/edit init-params on the configured JspServlet.
     Not a full web.xml; never create two servlets sharing the same mapping. -->
<servlet>
    <servlet-name>jsp</servlet-name>
    <servlet-class>org.apache.jasper.servlet.JspServlet</servlet-class>

    <init-param>
        <param-name>development</param-name>
        <param-value>false</param-value>
    </init-param>
    <init-param>
        <param-name>checkInterval</param-name>
        <param-value>0</param-value>
    </init-param>
    <init-param>
        <param-name>genStringAsCharArray</param-name>
        <param-value>true</param-value>
    </init-param>
    <init-param>
        <param-name>trimSpaces</param-name>
        <param-value>single</param-value>
    </init-param>
</servlet>
~~~

| Parameter | Jasper meaning | Risk when changed |
|---|---|---|
| `development=false` | Disables per-request JSP modification checks per development mode | Unsuitable if JSPs are edited live in production |
| `modificationTestInterval` | In development mode, controls how often JSP/dependency changes are checked; default 4s | Setting too high delays picking up edits |
| `checkInterval` | When `development=false` and > 0, enables background recompile checks in seconds; default 0 | Adds background I/O and alters reload behavior |
| `genStringAsCharArray=true` | Can emit faster template output code for some JSPs | Gains vary by JSP; benchmark and diff output |
| `trimSpaces=single/extended` | Trims template whitespace | **Can alter HTML/text semantics**, JS/CSS literals, `<pre>` blocks |
| `classdebuginfo` | Includes debug info in compiled classes; default `true` | Disabling hampers stacktrace debugging |
| `keepgenerated` | Retains generated Java source; default `true` | Dropping source hinders compile debugging |
| `maxLoadedJsps` / `jspIdleTimeout` | Caps loaded JSP Servlets or idle time before unloading | Setting too low triggers repeated reloads/cold hits |
| `enablePooling` | Pools tag handler instances; default `true` | Disabling raises allocations; verify before touching |

Jasper 2 documentation recommends **JSP precompilation as the primary optimization**; when infeasible, evaluate these production parameters. Never flip every flag into an untested "fastest profile": whitespace changes and compilation lifecycles can break UI rendering.

### Choosing `development=false` Based on Deployment Model

In **immutable** WAR deployments (JSPs change only via rebuild/redeploy), `development=false` avoids per-request file timestamp checks. If operators hot-edit JSPs directly on live production disks, that workflow breaks reproducibility; fix the release pipeline instead of leaving development mode enabled permanently.

Tomcat docs note `development=true` as the out-of-the-box development-oriented default in Jasper configs, though packaged installs or org templates may already change `conf/web.xml`. Verify via approved config management and test in staging first.

### Tag Handler Pooling Is Not Page Output Caching

Jasper supports pooling Java tag handler objects. Pooling trims object allocations for custom tags without caching rendered HTML. If a tag handler queries the DB or burns CPU, pooling instances fixes nothing. To cache rendered fragments, design explicit caching scoped by authorization, user/tenant, TTL, and invalidation.

## 11. Precompiling JSPs in the Build Pipeline

Precompilation shifts JSP translation and compilation from runtime to **build time**, preventing first-hit spikes and catching syntax errors pre-release. Tomcat ships Jasper JSPC/Ant tasks for this.

General workflow:

~~~mermaid
flowchart LR
    A["JSP + taglibs + WEB-INF/lib"] --> B["Build: Jasper/JspC"]
    B --> C["Generated Java & compiled JSP servlet classes"]
    C --> D["Valid mappings in web.xml / generated fragment"]
    D --> E["Versioned/hashed WAR artifact"]
    E --> F["Deploy to matching Tomcat version"]
    F --> G["First request invokes precompiled servlet"]
~~~

Illustrative Ant snippet invoking Jasper JSPC based on Tomcat's documented pattern:

~~~xml
<project name="jsp-precompile" default="jspc" basedir=".">
    <!-- Properties typically supplied by build pipeline. -->
    <property name="tomcat.home" value="/opt/tomcat-11"/>
    <property name="webapp.path" value="build/staged-webapp"/>

    <import file="${tomcat.home}/bin/catalina-tasks.xml"/>

    <target name="jspc">
        <jasper
            validateXml="false"
            uriroot="${webapp.path}"
            webXmlInclude="${webapp.path}/WEB-INF/generated_web.xml"
            outputDir="${webapp.path}/WEB-INF/src"/>
    </target>
</project>
~~~

**This fragment only triggers JSPC; it is not a complete build pipeline.** You must also compile the generated Java into `.class` files, package them properly into `WEB-INF/classes`/`WEB-INF/lib`, merge/register the generated JSP servlet mappings into `web.xml` (Tomcat docs cover `addWebXmlMappings` in the `jasper` task and compiling), and test the assembled WAR. Never run JSPC and leave an unused `generated_web.xml` sitting idle in the WAR.

### Prerequisites and Pitfalls of Precompilation

- Match Jasper/JSPC to the **exact runtime Tomcat/Jakarta Pages version**; rebuild precompiled classes whenever upgrading Tomcat.
- Include all taglibs, JSTL, custom tags, and dependencies on the build classpath.
- Verify JSP includes, tag files, EL expressions, and JSP property groups.
- Check for dynamically generated JSPs created post-deploy—files absent at build time cannot be precompiled.
- Smoke-test login-gated or feature-flagged JSPs too.
- Ensure generated Servlets, classes, and mappings are packaged/registered cleanly; mismatches cause 404s, 500s, or broken routes.
- Account for artifact size, build time, and generated class count/Metaspace.
- Never use precompilation as an excuse to skip XSS/escaping, authz, or output tests.

Precompilation never eliminates **JSP runtime rendering cost**. A template looping over 10,000 rows or calling SQL inside a tag stays slow even after precompilation.

## 12. Optimizing JSP Rendering After Compilation

Once compiled, every request still executes the generated servlet. Common runtime costs:

| Anti-pattern | Cost | Remediation |
|---|---|---|
| DB queries inside JSP or custom tags | Repeated I/O, N+1 queries | Move queries to services/controllers; batch/paginate |
| Looping huge collections with JSTL | Allocations, `StringBuilder`/writer growth, huge responses | Paginate, bound row counts, stream appropriately |
| Repeated expensive EL expressions | Reflection/property lookups and logic | Precompute view models; verify with profiler |
| Deeply nested fragment/tag includes | Dispatch/rendering overhead and complex dependency trees | Simplify templates and component boundaries |
| Java scriptlets inside JSP | Hard-to-test/cache logic and side effects | Move logic into services/controllers |
| Storing huge objects in session from JSP | Retained heap and replication load | Store small keys/IDs; keep data in TTL-bounded stores |
| Unbounded HTML output | Slow network transfer and TTFB | Apply gzip appropriately, tested whitespace trimming, pagination |
| Unscoped page caching across users/roles | Data leakage risk | Cache strictly per authz context or do not cache |

### Dynamic Include vs. Compile-Time Include

~~~jsp
<%@ include file="/WEB-INF/jsp/header.jspf" %>
<jsp:include page="/WEB-INF/jsp/summary.jsp"/>
~~~

The `include` directive merges source into the JSP at compile time (editing the fragment can trigger recompile). `<jsp:include>` dispatches at request time, adding a runtime include/render step. Never pick solely on "which is faster": semantics, variable scope, data binding, security, and reusability differ.

### JSP Is Not Always the Bottleneck

If traces show 90% of request time sits in the database or downstream HTTP calls, tweaking `trimSpaces` or `mappedfile` achieves almost nothing. Measure p95/p99, CPU profiles, allocations, response bytes, and cache hit ratios first.

## 13. How JSP Interacts with Sessions: Public Pages Can Still Hold State

JSP enables session support by default, while frameworks often insert Filters and security layers before rendering. An endpoint can unintentionally create sessions via:

1. Implicit JSP session access.
2. Custom tags/libraries storing attributes in session scope.
3. Auth request caches or CSRF configurations creating sessions.
4. Controllers/Servlets calling default `getSession()`.
5. Error pages or login redirects touching sessions.

On a public page receiving hundreds of thousands of anonymous visits, creating a session per visit balloons heap even for tiny HTML pages. Measure:

- Share of anonymous requests receiving a new `Set-Cookie: JSESSIONID`.
- Per-route session creation rate via filters/tracing.
- `activeSessions` under load tests with cookies enabled vs. disabled.
- Session retained heap as concurrent visitors climb.

**Never disable sessions on every JSP indiscriminately:** login flows, carts, CSRF protection, security tags, and stateful pages depend on them. Instead, classify stateless views, minimize scope, run functional tests, and re-measure. Behind caching reverse proxies, configure `Cache-Control`/`Vary`/`Cookie` policies carefully so personalized HTML is never cached publicly.

## 14. What Does `JarScanner` Actually Look For?

At WAR startup, Tomcat must discover configuration metadata beyond `WEB-INF/web.xml`. The Servlet specification lets libraries contribute startup components, and Jasper must locate JSP tag libraries. Tomcat runs `JarScanner` across JARs/classpaths to feed metadata to those subsystems.

Two distinct scan types:

| Scan type | Purpose | Impact of wrong exclusion |
|---|---|---|
| **Pluggability** | Servlet web fragments, `ServletContainerInitializer` (SCI), annotations/`@HandlesTypes` per Servlet spec | Frameworks/Filters/Listeners/Servlets fail to register; app boots broken |
| **TLD** | Discovering Tag Library Descriptors for JSP, e.g., `META-INF/*.tld` | JSTL/custom tags fail to resolve; JSP compile errors |

In a hypothetical WAR:

~~~text
WEB-INF/lib/
├── my-web-framework.jar
│   ├── META-INF/services/jakarta.servlet.ServletContainerInitializer
│   └── META-INF/web-fragment.xml
├── my-company-tags.jar
│   └── META-INF/company-tags.tld
└── pure-math-utils.jar
    └── (no TLDs or SCIs in this illustrative example)
~~~

**Never** declare a JAR safe to skip from both scans simply because no `*.tld` appears inside it. It may contain an SCI, annotations, or classes scanned by an SCI in another JAR. Verify exact artifact versions and framework integration before adding exclusions.

### Which Phase Does Library Scanning Affect?

Library scanning primarily affects **deployment/startup** and JSP initialization. Keep in mind:

- WARs packed with dependencies increase CPU, I/O, and JAR open overhead.
- Network filesystems or cold container image layers amplify classpath-read latency.
- Trimming scans does not improve steady-state latency of an already-warm Servlet.
- Over-skipping silently breaks Servlets/Filters/JSPs, often without obvious startup error messages.

## 15. `StandardJarScanner` and `JarScanFilter`: Configuration Knobs

Tomcat 11 `StandardJarScanner` supports:

| Attribute | Default | Meaning / warning |
|---|---|---|
| `scanClassPath` | `true` | Can scan webapp, shared/common/system classpaths per rules; disabling can miss vital metadata |
| `scanBootstrapClassPath` | `false` | Meaningful only when `scanClassPath` is enabled |
| `scanManifest` | `true` | Follows classpath entries declared in JAR manifests |
| `scanAllDirectories` | `false` | Treats directories with `META-INF` as expanded JARs; exceptions apply for `@HandlesTypes` |
| `scanAllFiles` | `false` | Treats files without `.jar` extension as JARs |

A `JarScanner` can be declared inside `Context`; if omitted, Tomcat creates a default scanner suitable for most apps.

`StandardJarScanFilter` separates skip/scan patterns into two groups:

| Attribute | Meaning |
|---|---|
| `pluggabilitySkip` | JAR patterns skipped during Servlet pluggability scans |
| `pluggabilityScan` | JAR patterns explicitly scanned for pluggability |
| `tldSkip` | JAR patterns skipped during TLD scans |
| `tldScan` | JAR patterns explicitly scanned for TLDs |
| `defaultPluggabilityScan` | Scan or skip JARs matching no pattern; default `true` |
| `defaultTldScan` | Same for TLD scans; default `true` |

Patterns match **JAR filenames**, case-sensitively, comma-separated, supporting `*` and `?` — **not regex**. With `default*Scan=true`, matching a scan list can override a match in the skip list. Flipping `default*Scan=false` reverses allowlist/skip behavior; never invert these flags casually.

### Default System Properties

Tomcat typically defines defaults in `$CATALINA_BASE/conf/catalina.properties`:

~~~properties
# Property names: actual values come from your installation config.
tomcat.util.scan.StandardJarScanFilter.jarsToSkip=<existing-patterns>
tomcat.util.scan.StandardJarScanFilter.jarsToScan=<existing-patterns>
~~~

`jarsToSkip` supplies defaults for **both** `tldSkip` and `pluggabilitySkip`; `jarsToScan` supplies defaults for the scan lists. Example values are placeholders, **not copy-paste config lines**. Tomcat ships curated default exclusions; replacing them with `*.jar` or wiping the lists alters correctness and performance unpredictably.

## 16. Context Example: Skip Only Verified-Unneeded JARs

Suppose a specific artifact `pure-math-utils-2.5.jar` has been verified to hold no TLDs/SCIs and no classes/metadata needed by Servlet pluggability. You can test in staging via a Context descriptor:

~~~xml
<Context reloadable="false">
    <JarScanner scanClassPath="true"
                scanManifest="true">
        <JarScanFilter
            tldSkip="${tomcat.util.scan.StandardJarScanFilter.jarsToSkip},pure-math-utils-*.jar"
            pluggabilitySkip="${tomcat.util.scan.StandardJarScanFilter.jarsToSkip},pure-math-utils-*.jar" />
    </JarScanner>
</Context>
~~~

Items to verify:

- `pure-math-utils-*` is a **fictional name**; never skip real libraries based on filenames alone.
- Preserve default skip patterns via `${tomcat.util.scan.StandardJarScanFilter.jarsToSkip}` where property substitution applies.
- When you have only verified a JAR has no TLDs, consider adding it only to `tldSkip` rather than jumping straight to `pluggabilitySkip`.
- Keep `scanClassPath=true` and `scanManifest=true` unchanged to isolate one variable.
- `reloadable=false` is the Context default suited to immutable deploys; it does not skip startup scans.
- Place the Context descriptor according to your install's precedence rules without duplicating across `server.xml`, `META-INF/context.xml`, and `conf/Catalina/...`.

**Post-test condition:** every Servlet/Filter/Listener, security filter, login/CSRF flow, taglib-using JSP, `ServletContextInitializer`, WebSocket mapping, error page, and framework integration must work. If any route or feature vanishes after skipping, roll back.

### Inspecting JARs in Staging

List entries with JDK tooling on a known build artifact:

~~~bash
# Illustrative only; never modify production JARs.
jar tf /opt/staging/shop/WEB-INF/lib/pure-math-utils-2.5.jar
~~~

Look for `META-INF/*.tld`, `META-INF/web-fragment.xml`, `META-INF/services/jakarta.servlet.ServletContainerInitializer`, and framework integration annotations/classes. Listing entries **cannot by itself prove** all `@HandlesTypes` are irrelevant, because an SCI in another JAR or the container may scan those classes.

## 17. TLD and Pluggability Cannot Follow One Blanket Rule

### TLD Scanning

TLDs define URIs, tag handlers, validators, and functions for JSPs. Example:

~~~jsp
<%@ taglib prefix="ui" uri="https://example.invalid/tags/ui" %>
<ui:card title="Order status">Ready</ui:card>
~~~

This URI is illustrative, not a live endpoint. Skipping a JAR holding a TLD breaks Jasper taglib URI resolution and fails JSP compilation. Even WARs with no JSPs in primary flows may still use JSPs for error pages, admin views, or rarely tested screens.

### Servlet Pluggability

SCIs, `web-fragment.xml`, and annotation discovery bootstrap frameworks. Wrongly skipping a JAR can:

- Prevent Servlets/Filters/Listeners from registering.
- Drop security filters—a **security regression**, not merely a bug.
- Break CDI/JSF/Spring/WebSocket or plugin initialization.
- Fail only on low-traffic routes missed by shallow smoke tests.

Tomcat notes: skipping a `WEB-INF/lib` JAR in pluggability scans prevents SCIs provided by **that JAR** from loading, yet does not block **container-provided** SCIs. `Context.containerSciFilter` is the separate mechanism for filtering container SCIs; never expect `pluggabilitySkip` to suppress all SCIs.

### `metadata-complete` and `absolute-ordering`

`metadata-complete="true"` and `absolute-ordering` are Servlet deployment descriptor settings affecting annotation/fragment discovery per spec:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.1"
         metadata-complete="true">
    <!-- Use only when explicit registrations satisfy the full Servlet contract. -->
</web-app>
~~~

This is a **skeleton** for Servlet 6.1/Tomcat 11, not a deployable descriptor for a real app. Never assume `metadata-complete` disables all SCIs/TLDs or is safe across frameworks. Understand every annotation, fragment, ordering rule, and bootstrap contract in your WAR first.

## 18. Trimming Scan Cost via Dependency Hygiene

Removing unneeded JARs from the WAR is usually easier to verify than maintaining a giant skip list:

1. Audit runtime dependencies of the released build.
2. Remove test/build-only libraries, duplicate JARs, and unused optional modules.
3. Never bundle `jakarta.servlet-api` as a runtime dependency when Tomcat supplies it; use `provided` scope.
4. Check for duplicate classes/versions across `CATALINA_HOME/lib` and `WEB-INF/lib` to avoid classloader conflicts.
5. Build a new checksummed artifact and run full integration/regression suites.
6. Measure JAR count, startup/deploy duration, class loading/Metaspace, and JSP behavior.
7. Only then consider per-Context `JarScanFilter` tuning.

**`JarScanner` is not a CVE scanner.** Skipping a library during Servlet/JSP metadata scanning makes nothing safer. Maintain SBOMs, vulnerability scans, and dependency patching.

### Other Settings Affecting Startup

| Setting | Impact | Trade-off |
|---|---|---|
| `Context reloadable=false` | Avoids hot-reload polling overhead on classes/JARs | Requires controlled deploys/restarts |
| `Host autoDeploy=false` | Stops scanning `appBase` for new artifacts at runtime | Will not auto-detect files dropped into a running server |
| `Host unpackWARs` | Changes filesystem I/O when unpacking/serving WARs | Varies by app, write permissions, resource paths |
| `JarScanner scanManifest=false` | Stops following Manifest `Class-Path` entries | May miss required metadata |
| `JarScanFilter` | Skips scanning verified-unneeded JARs | Can break taglibs/SCIs/bootstrapping |
| JSP precompile | Moves compilation to build time | Build/artifact cost and version coupling |

Never toggle all of these in one pass. If startup gets faster while a Filter or JSP tag vanishes, you need to know which edit broke it.

## 19. When Sessions, JSP, and JAR Scanning Compound

These three mechanisms interact across user experience after a rolling deploy:

~~~mermaid
sequenceDiagram
    participant CI as CI/CD
    participant T as Tomcat
    participant S as Session Manager
    participant J as Jasper
    participant U as Browser
    CI->>T: Deploy WAR
    T->>T: Scan JARs, web fragments, SCIs, TLDs
    T-->>CI: Context ready
    U->>T: GET /dashboard.jsp
    T->>S: Lookup/create session if flow requires
    T->>J: Compile JSP if not precompiled
    J-->>T: Generated JSP Servlet
    T->>S: Update state
    S-->>T: Optional replication/persistence
    T-->>U: HTML response
~~~

- **Deployment readiness** slows down from `JarScanner`, classpaths, and framework bootstrap.
- **First-hit latency** spikes from Jasper/JSP compilation and cache warm-up.
- **Steady-state** suffers from JSP rendering, session retention, or per-request state mutations triggering replication.
- **Failover/redeploy** slows down from restoring sessions, loading classes, cold-start JSPs, and state transfers.

This diagram is illustrative rather than enforcing a strict order. A Filter may touch sessions before JSP, or precompiled JSPs may skip compilation entirely.

### Example First-Hit Latency Breakdown

~~~text
Proxy / network                         15 ms
Authentication / filters                12 ms
Session lookup/update                    8 ms
JSP translate + compile                420 ms
DB/service                               60 ms
View render                              25 ms
Other                                    10 ms
---------------------------------------------
Hypothetical TTFB                      550 ms
~~~

These numbers are purely synthetic and do not add linearly in real traces. If precompiling removes 420 ms while slow SQL remains, re-measure under matching load. Concurrent first-hits on the same cold JSP can also contend on compilation locks/CPU.

## 20. Instrumentation: Knowing Exactly Where Time Goes

Tomcat/JULI, JMX, Servlet metrics, JVM Flight Recorder, and app tracing supply complementary views:

| Measurement point | Source | Question |
|---|---|---|
| JVM startup, Context deploy | Timestamped Catalina/JULI logs | Slow in Connector, deployer, or Context? |
| JAR/TLD scanning | Staging `JarScanner`/`TldScanner` diagnostics, JFR file I/O | Which JARs and I/O dominate? |
| JSP compile | Jasper logs, first-hit timers, `work` output | Slow from compile or business logic? |
| JSP runtime | Profilers, controller/view timings, traces | N+1 queries, slow custom tags, or huge HTML? |
| Session | Manager JMX, create/expire counts, retained heap | Unintended creation or bloated state? |
| Replication/store | Cluster/Store metrics, network, traces | Does serialization/network stretch requests? |
| JVM/OS | Post-GC heap, GC pauses, CPU, disk I/O, RSS | Is CPU, GC, disk, or network limiting? |
| UX | HTTP p95/p99, TTFB, error rate, RPS | Do users actually see gains? |

You can enable `DEBUG` on `org.apache.tomcat.util.scan` or `org.apache.jasper.servlet.TldScanner` in **staging** for detailed timings, then turn it back off. Never leave `DEBUG` enabled indefinitely in production due to log I/O overhead.

### Defining Readiness Milestones

1. JVM process starts.
2. Connector binds and listens.
3. Context deployment finishes.
4. App readiness/health logic passes.
5. Representative JSP URLs are warmed or precompiled.
6. Application meets SLOs at expected concurrency.

A `JarScanner` tweak can shorten milestone 3 without improving milestone 6. If health endpoints skip JSPs, readiness passes even while real users still hit cold JSP compilation.

### Keep Metric Labels Safe

Use stable low-cardinality labels like `service`, `instance`, `Tomcat_version`, `JDK_version`, `WAR_version`, `deployment_id`, `route_class`. Never put `JSESSIONID`, user IDs, request IDs, or token-bearing query strings into Prometheus labels. Keep fine details in sampled, masked, access-controlled logs and traces.

## 21. Reproducible Benchmarking

Run in resettable staging, **changing one factor at a time**:

| Scenario | Variable changed | Metrics to measure |
|---|---|---|
| B0: Baseline | Default WAR/Tomcat/JDK | Startup, cold JSP, warm p99, heap |
| S1: Stateless public | Disable guest sessions on eligible routes/JSPs | Session creation rate, retained heap, correctness |
| S2: Slim session state | Shrink large object graphs to small DTOs/IDs | Post-GC heap, replication bytes |
| S3: Replication | `DeltaManager` vs. `BackupManager` in lab cluster | Tail latency, network, failover |
| J1: Jasper production | `development=false` | Runtime checks, warm JSP p99 |
| J2: JSP precompile | Generated classes and valid mappings | Cold JSP latency, build/deploy duration |
| R1: Dependency hygiene | Drop one truly unused runtime JAR | Startup, class count, regression suite |
| R2: Verified skip | One `tldSkip` or `pluggabilitySkip` | Scan duration, framework/JSP correctness |

### Request Groups to Keep Separate

- **Anonymous stateless:** no cookie jar; confirm zero new `JSESSIONID`s created.
- **Returning session:** preserve session ID; measure lookup/update and login/logout correctness.
- **Cold JSP:** run against a fresh Context with scenario-appropriate compiled artifacts/caches.
- **Warm JSP:** fixed warm-up iterations, then measure identical data.
- **Redeploy:** measure classloaders, session survival, JAR scans, and repeated first hits.
- **Failover:** drain/kill a node per lab runbook to measure consistency and latency.

**Hypothetical** results table:

| Scenario | Context deploy p95 | JSP first-hit p95 | Warm route p99 | Heap after GC | Regression |
|---|---:|---:|---:|---:|---|
| B0 | 18 s | 520 ms | 110 ms | 1.8 GiB | PASS |
| J1 | 18 s | 515 ms | 104 ms | 1.8 GiB | PASS |
| J2 | 20 s | 95 ms | 104 ms | 1.9 GiB | PASS |
| S2 | 18 s | 520 ms | 95 ms | 1.3 GiB | PASS |
| R2 | 15.5 s | 520 ms | 110 ms | 1.8 GiB | PASS |
| Over-broad skip | 13 s | HTTP 500 | Invalid | N/A | **FAIL** |

A change that boots faster while breaking a Servlet Filter or JSP tag **cannot count as a success**.

For trustworthy measurements: repeat runs, separate cold vs. warm, hold WAR hash/JVM/CPU/disk/memory limits constant, report medians and p95/p99 given enough samples, and compare errors alongside correctness—not latency alone. Never quote a p99 from three requests as representative of production.

## 22. Typical Troubleshooting Scenarios

### A. Heap Grows Even Though RPS Stays Flat

~~~text
HTTP RPS                    steady
activeSessions              climbing steadily
heap after GC               climbing steadily
Old Gen and GC pauses       gradually rising
~~~

Audit session creation/expiry, public routes/JSPs/Filters creating sessions, large attributes, and retained heap paths. Re-measure after slimming footprints/TTL **with login and security tests**. Never simply raise `-Xmx` or force GC to hide runaway session growth.

### B. Only the First JSP Request After Rollout Is Slow

~~~text
JSON Readiness Servlet       fast
First /reports.jsp           1.2 s
Second /reports.jsp          40 ms
GC                           normal
work/                        contains generated JSP classes
~~~

Separate Jasper compilation from JIT/caches/SQL; test precompilation or safe URL warm-up; confirm generated mappings, taglibs, and runtime compatibility. If concurrent clients hit cold JSPs simultaneously, watch compilation contention and CPU/locks.

### C. Context Startup Slows After Adding a Dependency

~~~text
WAR size and JAR count       rose sharply
Context deploy               7 s -> 25 s
Warm request latency         nearly unchanged
JAR/TLD diagnostics          many new entries
~~~

Diff dependency manifests and separate `JarScanner` time from framework boot or DB migrations. Remove unnecessary dependencies first; if needed, test skipping **one** verified JAR and run full Servlet/Filter/security/JSP/SCI regressions. Never turn off `scanClassPath` just because a WAR carries many JARs.

### D. Adding Cluster Nodes Raises Login/Checkout p99

~~~text
Nodes                         2 -> 6
DeltaManager                  all-to-all
Session payload               large
Replication bytes             climbed sharply
Login/checkout p99            climbed
~~~

Measure serialized bytes, replication modes, `setAttribute` frequency, network queues, and p99. Trim session state and benchmark `BackupManager` or an external store against failover requirements. Never switch sync to async purely for nicer latency while ignoring the state-loss window on node crashes.

## 23. Production Rollout and Remediation Runbook

1. **Inventory:** Tomcat/JDK/Jasper versions, WAR hash, Manager/cluster mode, `JarScanner` settings, JSP configs, and deploy mode.
2. **Baseline:** startup/deploy duration, cold/warm JSP, `activeSessions`, post-GC heap, replication traffic, HTTP p95/p99/error rates.
3. **Locate bottleneck:** state retention, JSP compile/render, JAR scanning, or external dependencies.
4. **Prioritize safe edits:** stop accidental session creation, shrink attributes, prune unused dependencies, set valid Jasper production configs or precompilation.
5. **One change at a time:** keep commit/config diffs and rollback readiness.
6. **Regression:** login/logout, CSRF, Servlets/Filters/Listeners, JSP/JSTL/custom tags, SCIs, WebSockets/REST if used, and failover.
7. **Benchmark:** cold start, first hit, warm throughput, p99, and GC under identical load.
8. **Canary:** drain node, deploy safely, admit small traffic first and ramp up.
9. **Observe:** JSP 404/500s, startup scan logs, session expirations, abnormal logouts/re-logins, p99, and heap.
10. **Rollback:** restore known-good artifact/config if functionality or SLOs degrade.
11. **Post-change:** archive measurements, conclusions, and approved JAR exclusion lists.

If a new `JarScanFilter` drops a security Filter or taglib, roll back **immediately** via pipeline. If session heap balloons, shed traffic or drain gracefully and fix the root cause—never purge all sessions and drop active transactions. If JSPs fail to compile due to `work` permissions, fix the specific `scratchdir`/mount/ACL rather than running `chmod 777` across Tomcat.

## 24. Performance Optimization Checklist

- [ ] Separated deploy time, first-hit JSP latency, and steady-state latency.
- [ ] Confirmed Tomcat/Jakarta Pages/Servlet versions, JDK, and WAR checksum.
- [ ] Tracking `activeSessions`, session creation/expiry/rejection, post-GC heap, and GC pauses.
- [ ] Measured retained heap/session rather than guessing from cookie size.
- [ ] Confirmed public routes do not accidentally create sessions via Servlets/Filters/JSPs.
- [ ] Enabled JSP `session=false` only on session-free views with regression coverage.
- [ ] Balanced TTL between security and UX without prematurely expiring active transactions.
- [ ] Paired `maxActiveSessions` with alerts, capacity plans, and failure-mode awareness.
- [ ] Kept uploaded files, `Connection`/`EntityManager`, and huge objects out of sessions.
- [ ] Benchmarked replication/stores across performance, consistency, and failover.
- [ ] Aligned Jasper `development`/`checkInterval`/`modificationTestInterval` with deployment style.
- [ ] Added cold JSP benchmarks, precompilation, or warm-up when first hits break SLOs.
- [ ] Verified JSPC artifacts and generated mappings match Tomcat/Jakarta versions.
- [ ] Profiled runtime rendering, custom tags, EL, and DB calls before tweaking whitespace.
- [ ] Distinguished `JarScanner` TLD scans from Servlet pluggability scans.
- [ ] Never used `*.jar` to skip everything or dropped security SCIs/filters blindly.
- [ ] Preserved default JAR skip lists and added only verified JARs.
- [ ] Addressed dependency hygiene before building complex skip lists.
- [ ] Changed `metadata-complete`/`absolute-ordering` only when bootstrap contracts are fully known.
- [ ] Covered Servlets, Filters, Listeners, auth, taglibs, and Spring/JSF/CDI in regressions.
- [ ] Repeated experiments under fixed CPU/memory limits, artifact hashes, and datasets.
- [ ] Prepared canary, health checks, observability metrics, and tested rollback plans.

## Conclusion

Tomcat performance depends on **sessions, Jasper/JSP, and `JarScanner` across different lifecycle phases**. Sessions drive heap retention, expiry overhead, and sometimes serialization/replication; JSPs drive first-hit compilation latency and per-request rendering cost; library scanning governs bootstrap time, startup I/O, and accurate Servlet/tag discovery. Effective optimization eliminates unnecessary session state, applies Jasper production configs or precompilation where warranted, trims unused dependencies, and skips JAR scans only once proven safe.

Measure deploy times, cold hits, warm p99, `activeSessions`, retained heap, GC, and functional/security regressions together. **Booting faster at the cost of a missing auth Filter, broken JSPs, or lost session failover is never an acceptable performance improvement.**

## References

- [Apache Tomcat 11 — Jasper 2 JSP Engine How-To](https://tomcat.apache.org/tomcat-11.0-doc/jasper-howto.html)
- [Apache Tomcat 11 — Jar Scanner Component](https://tomcat.apache.org/tomcat-11.0-doc/config/jar-scanner.html)
- [Apache Tomcat 11 — Jar Scan Filter Component](https://tomcat.apache.org/tomcat-11.0-doc/config/jar-scan-filter.html)
- [Apache Tomcat 11 — System Properties: JAR Scanning](https://tomcat.apache.org/tomcat-11.0-doc/config/systemprops.html)
- [Apache Tomcat 11 — Manager Component: Session](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html)
- [Apache Tomcat 11 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — ClusterManager Implementation](https://tomcat.apache.org/tomcat-11.0-doc/config/cluster-manager.html)
- [Apache Tomcat 11 — Context Container](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Host Container](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/)
- [Jakarta Pages 4.0 Specification](https://jakarta.ee/specifications/pages/4.0/)
