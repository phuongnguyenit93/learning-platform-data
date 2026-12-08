# Session Recovery Across Restarts and Practical Limits

## 1. What Does Session Recovery Mean?

In Java web applications running on Apache Tomcat, `HttpSession` preserves state across multiple HTTP requests belonging to the same session. A session typically carries a `JSESSIONID` identifier returned by the browser via a cookie, while data such as a cart ID, temporary preferences, or login markers are stored on the server.

When Tomcat stops and restarts, **state inside the previous JVM heap ceases to exist**. For an existing session to remain usable after a restart, a mechanism must persist state externally and reload it when the application resumes. Tomcat includes Session Manager features supporting this under specific conditions, yet they are **no guarantee that every session survives every type of outage**.

Key design questions include:

- Are you aiming to survive a **clean shutdown and startup**, or a **crash, power failure, `kill -9`**, node failure, and application upgrade?
- Does the client still hold the `JSESSIONID` cookie? Was the server-side session persisted and reloaded?
- Are objects in the session serializable/deserializable, and compatible with new code versions?
- Did the session expire while the service was down?
- Are you running one Tomcat instance, multiple independent instances, or multiple nodes behind a load balancer?
- What level of data loss and recovery time is acceptable?

This lesson explains Tomcat's practical mechanisms and the boundaries between **recovery across restarts**, **durable business state**, and **high availability**.

## 2. Distinguishing HttpSession, Session IDs, and Cookies

A session has two sides:

1. **Client side:** the browser stores the `JSESSIONID` cookie if cookie policy permits. The cookie primarily holds an opaque identifier, not the entire shopping cart object or user permissions.
2. **Server side:** the web application's Session Manager maintains the session record, access timestamps, timeouts, and attributes placed via `setAttribute()`.

Example:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cartId", "cart-42");
~~~

The browser may receive the response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure; HttpOnly
Content-Type: text/plain

Cart saved
~~~

Subsequent request:

~~~http
GET /shop/cart HTTP/1.1
Host: shop.example.com
Cookie: JSESSIONID=opaque-id

~~~

If the server lost session `opaque-id` during a restart, the cookie still sitting in the browser cannot reconstruct the data. Conversely, if the Manager reloads the session yet the browser cleared the cookie, the user cannot reclaim that session via the old identifier.

Nor is a session ID complete proof of active authentication. Applications must still verify user accounts, tokens, timeouts, revocations, and security policies per their authentication model.

## 3. Three Frequently Confused Concepts

| Concept | Objective | Example | Limitations |
|---|---|---|---|
| Session persistence | Save and restore session state | Writing sessions to a file during normal Tomcat stop | Does not guarantee the latest snapshot if the process dies abruptly |
| Session replication / shared sessions | Enable other nodes to locate or use sessions | Replication, external session store | Subject to lag, conflicts, and errors during network partitions |
| Durable business data | Never lose critical business records if sessions vanish | Database storing orders and payments | Requires transactions, backups, and dedicated consistency policies |

**"Sessions can be lost while business data stays intact" is a preferred design.** For instance, a temporary cart can be reconstructed from the database or an authenticated cart ID. Confirmed paid orders should never exist solely inside `HttpSession`, even with Tomcat persistence enabled.

Never treat Tomcat session files as a primary database or disaster recovery mechanism. Their format and lifecycle are tightly coupled to the container, Java classes, and application configuration.

## 4. Lifecycle of a Session Across Shutdown and Startup

An idealized recovery flow on a single Tomcat instance:

~~~text
User sends cookie JSESSIONID
             |
             v
Tomcat /shop Context
             |
             v
Session Manager: session A
  - userId = 42
  - cartId = cart-42
             |
     normal shutdown
             |
             v
Manager serializes eligible sessions
             |
             v
Persistence file / session store
             |
    Tomcat JVM process stops
             |
          startup
             |
             v
Context and Session Manager initialize
             |
             v
Manager loads/deserializes sessions
             |
             v
Browser requests with old JSESSIONID
             |
             v
Session A reused if valid and compatible
~~~

Every arrow is a condition, not a guarantee. If shutdown is unclean, file writing fails, the file disappears, classes change incompatibly, the session expires, or the cookie vanishes, state will not recover as hoped.

Inspect the **actual configured Manager mechanism**, rather than merely assuming "sessions" handle restarts automatically.

## 5. StandardManager and Persistence on Graceful Shutdown

For a typical Tomcat Context, `StandardManager` is a common Session Manager. It keeps sessions in memory and includes a mechanism to save sessions for **normal shutdown/startup**, when persistence is enabled by configuration.

Illustrative Context descriptor:

~~~xml
<Context>
    <Manager
        className="org.apache.catalina.session.StandardManager"
        pathname="SESSIONS.ser" />
</Context>
~~~

The `pathname` attribute specifies the file used to store session state. Relative paths resolve against the Context's work directory per Tomcat rules, typically inside the instance's `work` tree. Never guess paths on a production host: verify configuration and logs for your exact version.

`SESSIONS.ser` is used during lifecycle save/restore, not as a synchronous transaction log written after every `session.setAttribute()`. Thus, if the JVM dies suddenly before a snapshot is written, in-heap session changes are lost.

Example disabling `StandardManager` persistence:

~~~xml
<Context>
    <Manager
        className="org.apache.catalina.session.StandardManager"
        pathname="" />
</Context>
~~~

`pathname=""` disables shutdown saving on `StandardManager` configurations supporting this attribute. Do not use this snippet if business requirements demand session recovery. Always check documentation for your exact Tomcat version before altering defaults.

**Important:** `StandardManager` having a `pathname` attribute does not prove sessions survive every redeploy, reload, or crash. Test directly against the exact scenario your system must withstand.

## 6. Where Are Session Files Stored?

In typical setups, the session file is written under the Context work directory, such as:

~~~text
$CATALINA_BASE/
└── work/
    └── Catalina/
        └── localhost/
            └── shop/
                └── SESSIONS.ser
~~~

The exact path depends on Engine, Host, Context, Manager configuration, and deployment layout. If `pathname` is an absolute path, ensure the target directory has proper permissions and is not wiped by automated cleanup jobs.

A common pitfall in containers/Kubernetes is storing session files on ephemeral container filesystems. When a Pod is replaced, all local data vanishes even if the file was written cleanly on shutdown. A new Pod sharing the same service name does not share the same local filesystem.

Never copy session files from another instance and load them arbitrarily. Serialized sessions depend on application code, versions, classloaders, and metadata; copying across nodes can cause incompatibilities or session hijacking risks if uncontrolled.

## 7. What Actually Happens When Tomcat Stops and Starts?

Distinguish these scenarios:

- **Graceful shutdown:** Tomcat receives a proper stop signal, runs component stop lifecycles cleanly, and gives the Manager an opportunity to serialize sessions. Recovery succeeds more reliably if the file writes cleanly and persists.
- **Service restart with a short timeout:** `systemd`/service managers send a stop signal but forcefully kill the process if it exceeds the timeout. The Manager may fail to finish serializing if time runs short.
- **`kill -9`, JVM crash, OOM kill, power outage:** the Manager never gets to write a shutdown snapshot; standard `StandardManager` offers no protection against session loss here.
- **Restarting a new container with ephemeral storage:** even a clean shutdown loses the file if no persistent volume retains it.
- **Individual application redeploy/reload:** Context and Manager lifecycles cycle; whether sessions survive depends on deployment rules, Manager config, file retention, and app compatibility.

Measure stop duration, session counts before and after restart, save/load logs, and how many sessions clients actually resume. Never assume `systemctl restart tomcat` returning exit code `0` proves persistence succeeded.

## 8. Only Serializable Objects Can Be Persisted

Tomcat cannot restore a live JVM reference into another process. Attributes must be representable in serializable form.

With Java serialization, `java.io.Serializable` is the core contract for persisted objects. Implementing `Serializable` on the top-level class alone is insufficient if any field references a non-serializable object without being marked `transient` or handled appropriately.

Example of a small, relatively stable DTO:

~~~java
package com.example.session;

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

Using it in a Servlet:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cart", new CartSummary("cart-42", 3));
~~~

`CartSummary` holds only a `String` and an `int`, with a stable `serialVersionUID`. In real systems, prefer storing at most a `cartId` or lookup identifier queryable from the database; mutable quantities, prices, and statuses should not have their sole source of truth in the session.

Serialized data is not encrypted by default; treat session files as sensitive data whenever attributes hold personal identifiers, access tokens, or login state.

## 9. Objects That Should Never Be Stored in HttpSession

Avoid placing these objects in sessions:

| Data Type | Problem During Recovery | Better Choice |
|---|---|---|
| JDBC `Connection`, transaction, `ResultSet` | Resource bound to connection/process; cannot be restored as-is | Keep in request/service scope; reopen as needed |
| `HttpServletRequest`, `HttpServletResponse` | Bound to request lifecycle and sockets | Store reference IDs or extracted primitives |
| `Thread`, `ExecutorService`, locks | Bound to live JVM/threads | Initialize as app-level resources on startup |
| Hibernate `EntityManager` or large entity graphs | Unsuitable for serialization; lazy proxies/classes evolve | Store primary keys / tiny DTOs and re-query |
| `InputStream`, `OutputStream`, `FileDescriptor` | I/O state unrepresentable across restarts | Store location metadata or object storage IDs |
| Large caches or unbounded collections | Huge session files, slow loads, high heap pressure | Dedicated caches or external stores |
| Plaintext secret tokens | Session file becomes a secret-leakage vector | Store minimal metadata; enforce secret and session policies |

If a class declares `transient` fields, Java serialization skips them; after deserialization, those fields must be lazily or explicitly reinitialized. Never rely on `transient` to "preserve" a JDBC connection across restarts.

An application can run smoothly for weeks and hit `NotSerializableException` only during shutdown. Test persistence lifecycles on staging rather than discovering failures during production maintenance.

## 10. serialVersionUID and Compatibility Across Application Versions

Java deserialization depends on class names, structure, and `serialVersionUID`. If a new WAR alters DTO/session classes incompatibly, sessions written by the old WAR fail to reload.

Example:

- Version A saves `CartSummary` with `serialVersionUID = 1L`.
- Version B modifies the class, fields, or serialization logic.
- Tomcat restarts with Version B and attempts to deserialize old sessions.
- Some sessions may be rejected, attributes dropped, or exceptions logged depending on Manager behavior and error type.

Keeping a fixed `serialVersionUID` does not guarantee semantic compatibility. If the new version interprets an existing field differently, business logic can still break even when deserialization succeeds.

Before releasing:

1. Audit every class that can reside in sessions.
2. Keep session data small with minimal internal implementation coupling.
3. Plan a migration strategy if sessions must survive major upgrades.
4. Test stop/start transitions using the exact old and new WAR artifacts.
5. Support a clean fallback when sessions cannot restore: prompt re-login or reconstruct state from the database.

Never run `ObjectInputStream` arbitrarily on untrusted data. Session files deserialized inside the JVM are sensitive assets; protect write permissions, provenance, and supply-chain integrity.

## 11. Listeners for Passivation and Activation

The Servlet API includes `HttpSessionActivationListener` so session-bound objects are notified when the container prepares to passivate or activate a session. This helps when objects must release or reinitialize reconstructible transient state.

Example:

~~~java
package com.example.session;

import jakarta.servlet.http.HttpSessionActivationListener;
import jakarta.servlet.http.HttpSessionEvent;
import java.io.Serializable;

public class SessionPreferences
        implements Serializable, HttpSessionActivationListener {

    private static final long serialVersionUID = 1L;

    private String locale = "vi";
    private transient Object derivedCache;

    @Override
    public void sessionWillPassivate(HttpSessionEvent event) {
        derivedCache = null;
    }

    @Override
    public void sessionDidActivate(HttpSessionEvent event) {
        // Recompute derived cache lazily if genuinely required.
        derivedCache = null;
    }
}
~~~

On older Tomcat versions using `javax`, change imports to `javax.servlet.http.*`. Listener signatures and callbacks must match the container's API level.

This listener does not make non-serializable objects serializable or provide durable transactions. Never perform heavy work, remote calls, or network-dependent logic inside these callbacks; shutdown and startup will stall or fail.

Distinguish this from `HttpSessionBindingListener` (notified on attribute bind/unbind) and `HttpSessionListener` (session created/destroyed events). Never use listener counts as sole proof that a session restored cleanly; depending on the Manager and lifecycle, callback sequences differ from fresh session creation.

## 12. Timeouts and Service Downtime

Sessions normally enforce an inactivity limit. In `WEB-INF/web.xml`:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
</session-config>
~~~

`session-timeout` here is in minutes. Per session:

~~~java
HttpSession session = request.getSession();
session.setMaxInactiveInterval(30 * 60);
~~~

`setMaxInactiveInterval` uses seconds.

Suppose a user is last active at 10:00 with a 30-minute timeout, and the server stops at 10:05 and resumes only at 10:45. Even if the session file was written cleanly on shutdown, the session may be treated as expired upon restoration or next access, depending on Manager logic.

Surviving a restart does not "pause the clock" while the server is down. Account for last-access time, timeout duration, security policy, and total downtime.

Never configure infinite session timeouts just to ensure sessions survive maintenance. Non-expiring sessions amplify stolen-cookie risks and inflate data Managers must retain and serialize.

## 13. Session IDs, Cookies, Path, Domain, and Secure

Server-side persistence helps only if the client still sends the matching session identifier. Cookies can be discarded or withheld by browsers when:

- The cookie is a browser session cookie deleted upon closing the browser.
- `Path` or `Domain` changes after deployment.
- The app switches between HTTP and HTTPS or proxy config breaks `Secure` detection.
- A reverse proxy alters Host, context path, or session cookie path.
- Browser `SameSite` policy, private browsing, or cookie blocking applies.
- The application rotates the session ID on login/logout or fixation defense.

Example hardened cookie:

~~~http
Set-Cookie: JSESSIONID=opaque-id; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

`HttpOnly` restricts JavaScript from reading the session ID; `Secure` mandates secure transport; `SameSite` restricts certain cross-site requests. Attributes do not replace CSRF defenses, XSS prevention, or server-side checks.

If users appear logged out after a restart, check **both the client cookie and the Session Manager**. Never immediately blame lost session files. A session may restore cleanly while the browser sends the cookie to a different Path, preventing Tomcat from matching the ID.

## 14. PersistentManager and Store: An Alternative Approach

Alongside `StandardManager`, Tomcat offers `PersistentManager`, which pairs with a `Store` to persist sessions outside memory. Built-in backends include `FileStore` and `JDBCStore`, with exact attributes and behavior varying by Tomcat branch.

Example **for staging experiments only**, not a universal production blueprint:

~~~xml
<Context>
    <Manager
        className="org.apache.catalina.session.PersistentManager"
        saveOnRestart="true"
        maxIdleSwap="600"
        minIdleSwap="300"
        maxIdleBackup="300">
        <Store
            className="org.apache.catalina.session.FileStore"
            directory="/srv/secure/tomcat-session-store" />
    </Manager>
</Context>
~~~

General meanings:

- `saveOnRestart`: instructs the Manager to persist sessions per policy during normal restarts.
- `maxIdleSwap` and `minIdleSwap`: govern when idle sessions can move from memory into the Store.
- `maxIdleBackup`: supports backing up in-memory sessions to the Store after an idle period.
- `FileStore`: writes sessions as files under the specified directory.

Never assume every `setAttribute` call immediately flushes to disk. Stores operate on configured intervals and conditions, so recent updates can still be lost in crashes. `FileStore` directories require strict permissions, sufficient capacity, cleanup jobs, and backup policies.

Verify exact attribute names and semantics against your **exact Tomcat version**. Negative values, idle thresholds, and swap interactions carry specific rules; never tweak settings blindly without testing.

## 15. FileStore and JDBCStore: Operational Limits

| Topic | FileStore | JDBCStore |
|---|---|---|
| Storage location | Filesystem | Configured database |
| External dependencies | Disk/volume and file permissions | Database, JDBC driver, pool/connections |
| Risks | Lost volume, full disk, wrong permissions, deleted files | Database outage, schema errors, timeouts, transactions |
| Recovery | Requires intact files and compatible classes | Requires database records and compatible classes |
| Management | Directory planning and storage lifecycle | DB schema, permissions, connection tuning, backups |
| Multi-node HA | Not automatic on local disk | Not automatic simply by sharing a DB; requires concurrency/ownership design |

Never point multiple Tomcat nodes at one shared filesystem `FileStore` directory assuming it creates a safe distributed session store. Likewise, never assume two `PersistentManager` nodes sharing a `JDBCStore` provide automatic isolation, locking, transactions, and session affinity like a cluster-aware session store.

If high availability is the goal, evaluate Tomcat clustering/replication or a dedicated external session store designed explicitly for concurrent multi-node access. `PersistentManager` is a persistence/swapping mechanism, not an automatic distributed stateless service converter.

## 16. Sticky Sessions, Replication, and Recovery After Node Failure

In a multi-node Tomcat setup behind a load balancer:

~~~text
Browser JSESSIONID
       |
       v
Load balancer
   |       |
   v       v
Node A   Node B
Session  Session
Manager  Manager
~~~

Three distinct strategies exist:

1. **Sticky sessions (session affinity):** clients route to the same node. Cuts cross-node sharing overhead, yet if Node A fails while holding sessions only in Node A memory, Node B cannot recover them.
2. **Session replication/clustering:** state transfers to peer nodes per cluster configuration. Evaluate serialization, latency, bandwidth, consistency, and compatible Managers.
3. **External session store or minimal-state design:** nodes read shared state from an external system; design timeouts, security, transactions, and conflict resolution.

`StandardManager` persistence on clean shutdown solves a **different problem** from seamless node failover. High-availability SLOs typically require multiple nodes, traffic draining, proper state sharing, and application tolerance for session loss.

In multi-node tests, measure more than HTTP 200 rates. Verify users can keep working when a session-holding node abruptly leaves the pool, and check that old sessions neither split-brain nor silently rebind.

## 17. Risks of Large Sessions and Serialization

Persisting thousands of sessions holding large objects causes:

- **Slow stops:** the Manager must iterate and serialize many sessions on shutdown.
- **Slow starts:** loading session data, deserializing objects, initializing classes, and populating memory.
- **Heap spikes:** reloading all sessions simultaneously triggers GC pressure.
- **Disk/DB exhaustion:** huge files or Store records strain I/O capacity.
- **Intermittent errors or latency:** incompatible attributes or expired sessions.
- **Security exposure:** session snapshots hold authentication state or sensitive user info.

For example, across 20,000 sessions, holding tens of KiB per session produces massive serialized payloads before accounting for in-memory overhead and copies. Actual figures depend on classes, data, and serialization format; measure using real artifacts and workloads.

Shrink session sizes by retaining only small IDs, immutable DTOs, and bounded short-lived values. Never store full product lists, transaction histories, or entity graphs that can be re-queried.

Establish a **session budget**: concurrent sessions, average/p95 serialized size, save time, restore time, and storage footprint. Without measurement, a single feature adding a bloated attribute can multiply restart times unexpectedly.

## 18. Sessions Are Not for Critical Business State

Never rely solely on `HttpSession` for:

- Confirmed orders and payment results.
- Reservations or inventory needing cross-session or cross-user consistency.
- Long-running background tasks or non-repeatable multi-step workflows.
- Sensitive tokens or secrets lacking rotation/revocation controls.
- Audit logs and disaster recovery state.

Instead:

1. Persist business records in a database inside proper transactions.
2. Use sessions only for `orderId`, `cartId`, or current UI step if helpful.
3. When a session disappears, rely on authenticated identity and durable data to rebuild the UI.
4. For retryable operations, enforce idempotency keys or versioning to prevent duplicate transactions.

This architecture shields core business data from Tomcat restarts, redeploys, and scaling events. Session persistence then enhances user convenience rather than acting as the sole guardian of data correctness.

## 19. Securing Session Files and Deserialized Data

Session files contain live application runtime state. Anyone gaining write access can trigger deserialization failures, corrupt state, or pose severe JVM security risks.

Mandatory protections:

- Grant Store read/write access solely to the Tomcat service user and authorized backup processes.
- Never store session directories inside web roots or static paths downloadable over HTTP.
- Never grant shared write access to unrelated accounts.
- Apply encryption at rest, volume permissions, and backup controls if sessions carry sensitive data.
- Never log session IDs, cookies, or secret attributes.
- Purge stale persistence data per retention policy; avoid orphaned file copies outside managed storage.
- Never deserialize session files from untrusted sources in production.

Tomcat and Java provide deserialization filtering mechanisms depending on version and config. When class/attribute filters are active, verify they allow legitimate DTOs and never disable them recklessly just to "make sessions load."

Compliance rules governing backups, access control, and personal data apply to Store files as well, even when labeled "temporary" state.

## 20. Hands-On Exercise: Verifying StandardManager Across a Graceful Restart

**Goal:** on a single-node staging environment, verify sessions save and reload across a clean Tomcat stop and start.

### Preparation

1. Run a known Tomcat instance with known `CATALINA_BASE`.
2. Deploy a test WAR containing a Servlet creating a session, storing a `Serializable` `CartSummary`, and reporting `isNew`, `cartId`, and counts.
3. Configure `StandardManager` with an explicit `pathname` and a timeout long enough for the exercise.
4. Confirm the volume storing the session file persists across restarts.
5. Confirm URL/context path and the `JSESSIONID` cookie.

Example test Servlet:

~~~java
package com.example.web;

import com.example.session.CartSummary;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/session-check")
public class SessionCheckServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession();
        CartSummary cart = (CartSummary) session.getAttribute("cart");

        if (cart == null) {
            cart = new CartSummary("cart-42", 3);
            session.setAttribute("cart", cart);
        }

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println("sessionId=" + session.getId());
        response.getWriter().println("isNew=" + session.isNew());
        response.getWriter().println("cartId=" + cart.getCartId());
        response.getWriter().println("itemCount=" + cart.getItemCount());
    }
}
~~~

This example uses the `jakarta.servlet` namespace for Jakarta-based Tomcat branches. For Tomcat 9, switch to `javax.servlet` and compile against matching APIs.

### Running the Test

On staging loopback HTTP, preserve cookies with `curl`:

~~~bash
curl -i -c cookies.txt -b cookies.txt \
  http://127.0.0.1:8080/shop/session-check

curl -i -c cookies.txt -b cookies.txt \
  http://127.0.0.1:8080/shop/session-check
~~~

Verify the second request reuses the same ID, `isNew=false`, and the same `cartId`. Next, stop Tomcat **gracefully**, wait for the JVM to exit, inspect logs for session saving, and verify the persistence file at the configured path. Start **the same instance and same WAR** again, then repeat the request using that cookie jar.

If recovery succeeds, the session ID and `cartId` remain preserved per Manager rules while unexpired. Do not test by opening a fresh incognito browser window, since it lacks the old cookie.

**Security note:** `cookies.txt` contains a sensitive session ID; use only on staging, never commit it, and delete it after testing. Never use unencrypted HTTP over public networks.

### Essential Additional Scenarios to Test

- Session holding a non-`Serializable` object.
- Deploying a newer class version with incompatible `serialVersionUID` or structure.
- Session timing out while Tomcat is stopped.
- Session file missing read/write permissions or deleted.
- Container/Pod replaced instead of restarting on the same volume.
- Application redeployed without restarting the entire Tomcat server.
- Force-killing the JVM after mutating a session.
- Multiple concurrent requests writing to the same session.

For each case, record **whether the session survived**, whether attributes remained intact, which log errors appeared, and how the application handled creating a fresh session.

## 21. Observing via JMX, Logs, and Metrics

Tomcat exposes session manager data via JMX depending on deployment/version. Helpful metrics include:

| Category | What to Observe | Question |
|---|---|---|
| Active sessions | Current session count | Is session count growing unboundedly? |
| Created/expired | Creation and expiration rates | Is there a burst of new sessions post-restart? |
| Persistence | Saved/loaded counts, serialize/deserialize errors | Did the Manager actually save and reload? |
| Startup/stop duration | Context stop and start times | Are huge sessions slowing restarts? |
| Heap/GC | Memory usage, GC pauses | Do restored sessions spike heap usage? |
| Disk/Store | Usage, I/O, permissions, latency | Is file/DB storage bottlenecked or full? |
| Authentication | Login success/failure and re-auth rates | Are users forced to log in after restarts? |

Not every Manager exposes identical metrics or MBean attributes. Inspect actual MBean names, JMX exporters, and Tomcat versions rather than assuming a generic dashboard covers everything.

Logs commonly capture session save/load messages, serialization exceptions, and classloader errors. Trace down to root causes rather than stopping at the first HTTP 500 error.

## 22. Session Recovery Troubleshooting Table

| Symptom | Possible Cause | Resolution |
|---|---|---|
| All users logged out after restart | Persistence disabled, file deleted, session expired, or cookie not sent | Check Manager, `pathname`, volumes, cookies, and timeouts |
| `SESSIONS.ser` file never appears | Saving disabled, unclean shutdown, different Manager, or save error | Check Context Manager, shutdown logs, and exact path |
| Tomcat reports `NotSerializableException` | Attribute holds non-serializable object | Reduce attributes to `Serializable` DTOs or IDs |
| `InvalidClassException` / class load failure | New WAR incompatible with old object | Check class names, `serialVersionUID`, artifact versions |
| Session file exists yet fails to load | Wrong path/permissions, classloader error, or corrupted file | Inspect Manager logs, work dir, filesystem permissions |
| Cookie present yet request spawns new session | Session failed to load, expired, or Path/Domain/Host mismatch | Compare ID, cookie, and serving Context |
| Very slow stop or start | Too many sessions or huge attribute graphs | Measure session size, I/O, heap, and serialization time |
| Node B lacks Node A's session | Sticky-only without replication/shared store | Design proper HA rather than relying solely on `StandardManager` |
| State lost after crash despite `PersistentManager` | Updates not flushed to Store yet, or Store failed | Review backup/swap policy and data-loss tolerance |
| Old and new apps display diverging state | Incompatible class/schema, parallel deployment | Review versioning and migration strategy |
| Session restores yet login fails | Auth token, account, or SSO expired/revoked | Re-authenticate; never force stale sessions past security policy |
| Container restarts with empty data | Ephemeral filesystem or unmounted volume | Use persistent storage or design statelessly |

If a system must never lose sessions when a process is killed, the answer is not simply raising timeouts or renaming `SESSIONS.ser`. Redesign the session architecture and state storage layer.

## 23. Operational Strategy for Production Restarts

A controlled procedure:

1. Clarify business requirements: is user re-login or temporary UI state loss acceptable?
2. Inventory the Session Manager, session timeout, cookie scope, and load balancer strategy.
3. Measure session count and size prior to maintenance.
4. In clusters, drain a node out of traffic and wait for active requests to finish.
5. Stop Tomcat gracefully; avoid force-killing prematurely while shutdown serialization is running.
6. Inspect shutdown logs and persistence errors; never assume saving succeeded silently.
7. Start Tomcat with compatible artifacts and config, ensuring the Store remains reachable.
8. Verify readiness, session load logs, a test session carrying an old cookie, and core flows.
9. Return the node to the pool and proceed with rolling restarts cleanly.
10. Monitor re-login rates, session errors, latency, and rollback readiness.

If a release includes schema migrations or changes to session classes, test compatibility before maintenance. When sessions cannot be preserved, provide clean UX: notify session expiration, issue a fresh secure session, and retain business records in durable storage.

Never preserve old sessions at all costs if doing so conflicts with logout, privilege changes, revocations, or security timeouts. Correctness and security outweigh avoiding one extra login.

## 24. Deployment and Testing Checklist

**Configuration**

- Identify the active Manager for the exact web application Context.
- Verify `StandardManager pathname` or `PersistentManager`/Store per Tomcat version.
- Verify persistence paths, read/write permissions, and filesystem/volume lifecycle.
- Verify session timeouts and cookie `Path`/`Domain`/`Secure`/`HttpOnly`/`SameSite`.
- Never equate session persistence with cluster replication or database backups.

**Application**

- Keep session attributes small, `Serializable`, and loosely coupled to internal classes.
- Never store JDBC connections, requests/responses, thread pools, or unnecessary secrets.
- Define a serialization compatibility plan across WAR upgrades.
- Keep critical business state in databases, not solely in `HttpSession`.
- Implement safe fallback behavior when session restoration fails.

**Operations**

- Test graceful restarts, crashes, expired sessions, incompatible classes, and lost volumes.
- Verify old cookie jars and restored attributes post-recovery.
- Monitor serialization/deserialization errors, session counts, stop/start durations, and Store I/O.
- Protect session files like sensitive data, enforcing retention and backup policies.
- For multi-node setups, explicitly validate stickiness, replication, or shared session stores.

## 25. Conclusion

Tomcat can preserve sessions across a **clean stop and restart** when its Session Manager is configured to persist and reload state, attributes are serializable, the file/Store remains intact, and sessions have not expired. Yet this capability does not protect against crashes, node loss, lost volumes, incompatible redeploys, or security changes.

Practical limits stem from session data quality, class compatibility, I/O speed, timeouts, Store permissions, and multi-node architecture. Therefore, treat session persistence as an operational convenience while anchoring critical business records in durable storage and designing applications to recover safely whenever sessions cannot be restored.
