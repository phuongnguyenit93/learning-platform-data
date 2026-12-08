# Serialization of Session Attributes

Java web applications commonly store short-lived user state using `HttpSession`: user IDs, UI preferences, shopping carts, or the current step of a workflow. Apache Tomcat manages these sessions through each web application's `Manager` component. During ordinary request handling, session attributes may simply remain objects in JVM memory. However, when Tomcat needs to **persist sessions for recovery**, **offload sessions to storage**, or **transfer state to another node**, the Manager must convert objects into a storable or transmittable form.

That process is **session attribute serialization**. Its success depends on the object's class, everything that object references, Manager configuration, application version, and security policy. An object implementing `Serializable` is not automatically recoverable after a WAR upgrade; conversely, an application keeping sessions strictly in RAM may run fine without serializable attributes.

This lesson explains the nature of serialization, how Tomcat 11 uses `StandardManager` and `PersistentManager`, `HttpSessionActivationListener`, cluster replication pitfalls, Java examples, recovery tests, and a production checklist.

## 1. HttpSession, Session IDs, and Attributes

### 1.1. JSESSIONID Does Not Contain the Full Session

In the standard session model, the browser sends:

~~~http
GET /shop/cart HTTP/1.1
Host: example.com
Cookie: JSESSIONID=A13F...C902
~~~

The `JSESSIONID` cookie is an **identifier** Tomcat uses to locate the corresponding session. Java object data lives server-side or in Manager-backed storage, **not packed into the cookie by default**.

~~~text
Browser
  Cookie JSESSIONID=abc123
           |
           v
Tomcat /shop Context
  Session Manager
     |
     +-- Session abc123
           +-- userView: UserView
           +-- cart: CartSnapshot
           +-- locale: "vi-VN"
           +-- creationTime
           +-- lastAccessedTime
           +-- maxInactiveInterval
~~~

Retaining the cookie across a restart does not mean the server still holds the old session. Conversely, a session still sitting in RAM cannot be found if the browser lost its cookie.

### 1.2. Each Context Has Its Own Session Scope

In Tomcat, sessions are managed per web application (Context) Manager. Two WARs on the same Host do not automatically share an `HttpSession` just because the browser sends a matching cookie name.

Developers access attributes via:

~~~java
HttpSession session = request.getSession(true);
session.setAttribute("locale", "vi-VN");
session.setAttribute("userView", userView);
~~~

`setAttribute` stores an object reference under a name. It **does not automatically produce serialized bytes** on every call. With `StandardManager` and persistence disabled, most session operations simply mutate objects in memory.

### 1.3. What Belongs in a Session

Appropriate: user ID, cart ID, workflow ID, language preference, small recoverable snapshots. Inappropriate: passwords, private keys, JDBC `Connection`s, threads, executors, services, Hibernate persistence contexts, streams, or thousands of entities.

Architecturally, sessions hold **temporary** data. Critical business records belong in a database or transactional store.

## 2. What Are Serialization and Deserialization?

**Serialization** converts an object graph's state into a form suitable for storage or transmission. **Deserialization** reconstructs the object graph from stored data.

~~~text
Session abc123
  userView -> UserView
  cart     -> CartSnapshot
  locale   -> String
        |
        v
   Serialization
        |
        v
     Byte stream
        |
        +------> File / database Store
        |
        +------> Replication message
        |
        v
   Deserialization
        |
        v
  Reconstructed object graph
~~~

Tomcat's standard Manager implementations generally use Java object serialization. However, **Jakarta Servlet permits distributed containers to choose their own session transport mechanism**, without requiring every container to invoke Java `writeObject` and `readObject`. Applications should rely on the Servlet data contract and callbacks rather than assuming a universal byte-stream format across runtimes.

### 2.1. When Does Serialization Occur?

| Event | Can Involve Serialization? | Notes |
|---|---|---|
| Normal request reading `getAttribute` | Not necessarily | Object can remain in RAM |
| Clean Tomcat stop and restart | Yes, if session persistence is enabled | Not enabled by default in Tomcat 11.0.29 `StandardManager` |
| Web application reload | Yes, if supported by Manager config | Classes must remain readable post-redeploy |
| `PersistentManager` swapping idle session | Yes | Reloaded from Store on next access |
| `PersistentManager` backing up session | Yes | Backup interval governs data freshness |
| Session replication across Tomcat cluster | Yes, or equivalent transport | Depends on Manager/topology |
| Sudden JVM kill | Final serialization not guaranteed | Requires store/replica updated prior to failure |

A persisted session can still expire per `maxInactiveInterval`. Persisting does not make sessions immortal.

### 2.2. Terms to Distinguish

- **Persistence:** saving data so it can be read back later.
- **Passivation:** preparing to offload/move a session to storage or another node.
- **Activation:** restoring a saved/moved session back to active use.
- **Replication:** transmitting state copies to peer nodes.
- **Sticky session:** load balancer directing same-session requests to the same node.
- **Failover:** shifting processing to another node when the current node fails.

Sticky routing does not create session copies. Replication does not replace database transactions for critical business state.

## 3. java.io.Serializable and the Entire Object Graph

### 3.1. Serializable Is a Marker Interface

A session DTO can be declared as:

~~~java
package com.example.session;

import java.io.Serial;
import java.io.Serializable;

public final class UserView implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    private final String userId;
    private final String displayName;

    public UserView(String userId, String displayName) {
        this.userId = userId;
        this.displayName = displayName;
    }

    public String getUserId() {
        return userId;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

`Serializable` defines no methods to implement. `serialVersionUID` identifies the serialized form version so Java can verify compatibility. The `@Serial` annotation aids compile-time checking of serialization-related declarations in modern Java.

### 3.2. Not Just the Root Class

Suppose another DTO:

~~~java
public final class CartSnapshot implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    private final String cartId;
    private final ArrayList<String> productIds;

    public CartSnapshot(String cartId, List<String> productIds) {
        this.cartId = cartId;
        this.productIds = new ArrayList<>(productIds);
    }
}
~~~

`String` and `ArrayList` support `Serializable`, and all list elements are `String`s. However, if the list holds non-serializable `Product` objects, serialization throws `NotSerializableException`.

Object graphs can nest deeply:

~~~text
CartSnapshot
  -> List<Product>
       -> Product
            -> Price
            -> Category
            -> SomethingNonSerializable  (error)
~~~

Serializability applies to the entire persisted state graph, not solely the root class. Even when a collection implements `Serializable`, every element inside it must also be compatible.

### 3.3. transient, static, and Constructors

| Field | Behavior in Default Java Serialization |
|---|---|
| `int`, `boolean`, or instance primitives | Saved |
| `String` or `Serializable` object | Saved if entire graph is valid |
| `transient` instance field | Not saved |
| `static` field | Does not belong to instance state |
| Non-`Serializable` object in non-transient field | Causes serialization failure |

Example:

~~~java
public final class UserPreferences implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    private final String locale;
    private transient Map<String, String> cachedLabels;

    public UserPreferences(String locale) {
        this.locale = locale;
        this.cachedLabels = new HashMap<>();
    }

    public String getLocale() {
        return locale;
    }
}
~~~

After deserialization, `cachedLabels` returns as `null`: the constructor does not execute as during normal instantiation. If the app needs that cache, rebuild it lazily on use or inside an appropriate callback.

Never slap `implements Serializable` onto a service class merely to silence an error. Services normally hold connections, threads, pools, or lifecycle-bound resources meaningless to restore as Java objects.

### 3.4. Common Value Types

| Value | Notes |
|---|---|
| `String`, `Integer`, `Long`, `Boolean`, `UUID` | Support `Serializable` |
| `BigDecimal` | Supports `Serializable` |
| `ArrayList<String>` | Valid when all elements are valid |
| `HashMap<String, String>` | Valid in standard graphs |
| DTO `implements Serializable` | Verify every field and nested object |
| `HttpServletRequest` / `ServletContext` | Never store in sessions |
| JDBC `Connection` / `ResultSet` | Unsuitable |
| `ExecutorService` / `Thread` | Unsuitable |
| `InputStream` / `OutputStream` | Unsuitable |

Never infer serializability from declared interface types like `List` or `Map`: the concrete runtime implementation and its elements decide the outcome.

## 4. Example: Storing and Reading a Session Attribute

Illustrative Servlet using `UserView` above:

~~~java
package com.example.web;

import com.example.session.UserView;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/session-demo")
public class SessionDemoServlet extends HttpServlet {

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response)
            throws IOException {

        // Static data for lab demo only; not authentication.
        UserView value = new UserView("demo-123", "Demo User");
        HttpSession session = request.getSession(true);
        session.setAttribute("userView", value);

        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        HttpSession session = request.getSession(false);

        if (session == null) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        UserView value =
                (UserView) session.getAttribute("userView");

        if (value == null) {
            response.sendError(HttpServletResponse.SC_NOT_FOUND);
            return;
        }

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write(value.getUserId());
    }
}
~~~

Key points:

1. `getSession(true)` creates a session if none exists.
2. `getSession(false)` looks up an existing session without creating a new one.
3. `setAttribute` puts the object into the session; it does not confirm persistence occurred.
4. `getAttribute` returns the object or `null` when absent.
5. ID and display name are demo data; never treat this attribute as proof the user is logged in.

In production, store only small snapshots and fetch fresh authorized data from repositories rather than stuffing ORM entity graphs into sessions.

## 5. When an Attribute Does Not Support Serialization

### 5.1. Errors Do Not Always Appear at setAttribute

An ordinary application **without `<distributable/>`** can place a non-`Serializable` object into an in-RAM session without immediate errors:

~~~java
session.setAttribute("reportService", reportService);
~~~

Only later when Tomcat tries to serialize for persistence/replication does the object get dropped or fail. Returning HTTP 200 after `setAttribute` proves nothing about surviving restarts.

Per Jakarta Servlet, in a distributable application the container must be able to migrate supported values and can throw `IllegalArgumentException` when an unsupported value is added.

### 5.2. NotSerializableException

Example of an invalid object graph:

~~~java
public final class BadSessionValue implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    private final String jobId;
    private final Object nonSerializableState = new Object();

    public BadSessionValue(String jobId) {
        this.jobId = jobId;
    }
}
~~~

When passed to `ObjectOutputStream`:

~~~text
java.io.NotSerializableException: java.lang.Object
~~~

The fix is not slapping `implements Serializable` everywhere. Remove or mark non-persistent state `transient`, or better yet store an ID and look up resources via services on demand.

### 5.3. Attributes Can Be Dropped During Persistence

Tomcat's `StandardSession` API notes that non-serializable attributes may be **unbound** while writing serialized sessions, firing `HttpSessionBindingListener` callbacks if implemented.

As a result, the session may survive yet lack `cart`, `userView`, or custom state. That is why recovery tests must verify actual attributes post-restart rather than merely confirming the browser still sends `JSESSIONID`.

### 5.4. Errors Can Lurk in Deeply Nested Fields

Sometimes a stack trace reports:

~~~text
java.io.NotSerializableException:
    com.example.infrastructure.RepositoryImpl
~~~

even though the attribute placed in the session was `UserProfile`. Follow the reference graph to locate the nested field or collection dragging `RepositoryImpl` along.

Never store framework resource-holders such as Hibernate sessions, repository-backed Spring beans, JDBC DataSources, HTTP clients, or services just to save one lookup.

## 6. StandardManager and Persistence Across Restarts

### 6.1. Default Manager

Tomcat defaults to `org.apache.catalina.session.StandardManager` when a web application declares no custom Manager. It holds active sessions in RAM and can save/restore them across normal reloads or Tomcat shutdowns **if persistence is explicitly enabled**.

### 6.2. Tomcat 11.0.29 Default

**Per Tomcat 11.0.29 documentation, `StandardManager`'s `pathname` attribute defaults to `null`.** Consequently, `StandardManager` restart persistence is disabled by default unless a path is explicitly specified.

Older branches like Tomcat 9 documented `SESSIONS.ser` as default. Never copy default assumptions from Tomcat 9 articles onto Tomcat 11.

### 6.3. Enabling Persistence Deliberately

In the Context descriptor:

~~~xml
<Context>
    <Manager
        className="org.apache.catalina.session.StandardManager"
        pathname="SESSIONS.ser" />
</Context>
~~~

`pathname` may be an absolute path or relative to the **Context work directory**. `SESSIONS.ser` is merely an example; never treat it as a portable format guaranteed across arbitrary Java/Tomcat upgrades.

When persistence is unnecessary, leave Tomcat 11's `pathname=null` default to avoid unnecessary disk writes.

### 6.4. Graceful Shutdown Sequence

~~~text
Running Context, sessions in RAM
               |
               v
Normal Tomcat shutdown or app reload
               |
               v
StandardManager unload
               |
               v
Serialize eligible sessions/attributes
               |
               v
Write file at pathname
               |
               v
Tomcat/Context starts again
               |
               v
StandardManager load + deserialize
               |
               v
Restore unexpired sessions with compatible classes
~~~

Prerequisites:

- Manager lifecycle executes cleanly.
- File storage has read/write permissions.
- Object graphs are valid.
- Post-deploy classes can read the saved state.
- Sessions have not expired.

**`kill -9`, JVM crashes, or power failures do not guarantee the session file was written.** If recovery from sudden crashes is required, use storage/replication updated continuously at runtime rather than shutdown hooks.

### 6.5. persistAuthentication

`persistAuthentication` controls whether container/Realm authentication state is persisted. Per Tomcat 11 Manager documentation, the default is `false`. When enabled, the `Principal` and any nested classes must support serialization and satisfy class filters.

An application-set attribute like `userView` does not imply container authentication restored. After a restart, `userView` may exist while requests still require re-authentication per Realm policy. Test authentication lifecycles independently.

## 7. PersistentManager and Store

### 7.1. When to Use PersistentManager

`org.apache.catalina.session.PersistentManager` manages sessions alongside a `Store`. Use cases:

- Swapping idle sessions out to storage to reduce RAM usage.
- Writing backups of idle sessions.
- Restoring sessions across normal restarts.
- Reloading sessions from the Store upon request access.

A `Store` is mandatory with `PersistentManager`; you cannot simply swap `className` and omit the nested `Store`.

### 7.2. FileStore Example

~~~xml
<Context>
    <Manager
        className="org.apache.catalina.session.PersistentManager"
        maxIdleSwap="600"
        saveOnRestart="true">

        <Store
            className="org.apache.catalina.session.FileStore"
            directory="sessions" />
    </Manager>
</Context>
~~~

This is a **learning configuration**, not a production blueprint. Tomcat 11 notes that `PersistentManager` requires proper activity checking, such as system property `org.apache.catalina.session.StandardSession.ACTIVITY_CHECK=true` or `org.apache.catalina.STRICT_SERVLET_COMPLIANCE=true` per version guidance. When swapping by idle time, the Manager must avoid swapping sessions currently serving active requests.

### 7.3. FileStore vs. DataSourceStore

| Store | Storage Mechanism | Trade-offs |
|---|---|---|
| `org.apache.catalina.session.FileStore` | One file per session ID in configured directory | Easy to test; scaling problems when file counts grow huge |
| `org.apache.catalina.session.DataSourceStore` | One database row via JNDI DataSource | Requires schema, connections, credentials, monitoring |

Tomcat explicitly warns that `FileStore` faces scaling limits at high session counts and should be viewed mainly as an experimental/demo store. For production, select persistence based on RPO/RTO, payload size, update rate, and recoverability.

### 7.4. Idle Attributes

- `maxIdleSwap`: maximum idle time before a session becomes eligible for swapping out.
- `minIdleSwap`: minimum idle threshold before swapping to keep active session count within limits.
- `maxIdleBackup`: idle time before a session is backed up while still kept in RAM.
- `saveOnRestart`: whether sessions are saved on Manager shutdown for restoration; `PersistentManager` defaults to `true`.

Related idle values are typically in **seconds**. Distinguish them from `<session-timeout>` in `web.xml`, which uses minutes.

Backups may lag behind the newest state in RAM. If a node crashes after a session mutates yet before the next backup pass, the Store lacks that final update.

## 8. Distributable Sessions and Cluster Replication

### 8.1. Declaring distributable

In the application's `WEB-INF/web.xml`:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.1">
    <distributable/>
</web-app>
~~~

This indicates the application is built for distributed environments. Under Jakarta Servlet, the container must support migrating `Serializable` objects and reject unsupported values per specification rules.

**`<distributable/>` does not automatically configure clustering**, open node-to-node links, or make non-serializable classes serializable.

### 8.2. DeltaManager vs. BackupManager

| Manager | Mechanism | Notes |
|---|---|---|
| `DeltaManager` | Replicates session deltas to cluster nodes | Better suited to small clusters |
| `BackupManager` | Keeps one backup copy on a designated node | Cuts overhead as node count grows |
| `PersistentManager` + Store | Persists to storage backend | Evaluate consistency and I/O independently |

Tomcat clustering requires configuring Cluster components, membership, transport, Managers, and deployment symmetry. Never assume setting `Manager` in one Context alone yields high availability.

### 8.3. In-Place Mutations May Not Replicate

Example:

~~~java
List<String> cart =
        (List<String>) session.getAttribute("cart");

cart.add("item-42");
~~~

On the local node, the list mutated. Yet delta replication mechanisms often watch `setAttribute` events and miss mutations happening inside mutable objects.

A safer pattern builds a new snapshot and rebinds it:

~~~java
List<String> current =
        (List<String>) session.getAttribute("cart");

List<String> updated = new ArrayList<>(current);
updated.add("item-42");

session.setAttribute("cart", updated);
~~~

Ensure the object graph is serializable. Concurrent requests can still read and overwrite sessions simultaneously; the container protects the attribute map structure, **not concurrent consistency of mutable objects** inside.

### 8.4. Rolling Deployments and Session Schemas

If Node A runs WAR v1 and Node B runs v2, sessions serialized by A may fail to deserialize on B. Sticky routing reduces node switching yet does not eliminate failover mismatches.

Design version-tolerant session DTOs and plan migrations/invalidations for breaking changes. Keep critical transactional records in business storage instead of relying on session objects.

## 9. HttpSessionActivationListener

### 9.1. Passivation and Activation Callbacks

An attribute value stored in a session can implement `HttpSessionActivationListener`:

- `sessionWillPassivate(HttpSessionEvent)`: session is about to passivate.
- `sessionDidActivate(HttpSessionEvent)`: session has just activated.

The Servlet specification requires containers migrating sessions across VMs or persisting sessions to fire these notifications on implementing attributes. These are not per-request callbacks.

### 9.2. Temporary Cache Example

~~~java
package com.example.session;

import jakarta.servlet.http.HttpSessionActivationListener;
import jakarta.servlet.http.HttpSessionEvent;
import java.io.Serial;
import java.io.Serializable;
import java.util.Map;

public final class PreferenceSnapshot
        implements Serializable, HttpSessionActivationListener {

    @Serial
    private static final long serialVersionUID = 1L;

    private final String locale;
    private transient Map<String, String> cachedLabels;

    public PreferenceSnapshot(String locale) {
        this.locale = locale;
    }

    public String getLocale() {
        return locale;
    }

    @Override
    public void sessionWillPassivate(HttpSessionEvent event) {
        cachedLabels = null;
    }

    @Override
    public void sessionDidActivate(HttpSessionEvent event) {
        cachedLabels = null; // rebuild lazily when used
    }
}
~~~

Callbacks clean up derived state; they are not meant for opening database connections to hold in the session. Obtain services from dependency injection or application context at request time.

### 9.3. Distinguishing Listeners

| Interface | Responsibility |
|---|---|
| `HttpSessionListener` | Session created/destroyed |
| `HttpSessionAttributeListener` | Attribute added/replaced/removed |
| `HttpSessionBindingListener` | Value itself receives bind/unbind events |
| `HttpSessionActivationListener` | Value itself receives passivate/activate events |

Never manually write serialized sessions inside `HttpSessionListener.sessionDestroyed()`. Destruction fires on timeout/logout; persistence and replication belong to the Manager.

### 9.4. Do Not Depend Exclusively on writeObject/readObject

While Tomcat uses Java serialization for the Managers discussed, Jakarta Servlet does not require every distributed container to call Java `writeObject` and `readObject`. Use `HttpSessionActivationListener` for passivation/activation contracts and verify behavior on your actual Manager.

## 10. serialVersionUID and Data Compatibility After Releases

### 10.1. InvalidClassException

Example when saved data and new class diverge:

~~~text
java.io.InvalidClassException:
  com.example.session.UserView;
  local class incompatible:
  stream classdesc serialVersionUID = 1,
  local class serialVersionUID = 2
~~~

Keeping `serialVersionUID` stable avoids mismatches caused by auto-generated UID changes on compatible edits. It does **not** guarantee every binary/schema edit remains compatible.

### 10.2. Changes to Evaluate

| Change | Risk |
|---|---|
| Adding a nullable new field | Must handle default `null` values post-deserialization |
| Removing an old field | Old data ignored if otherwise compatible |
| Changing a field's type | Can break deserialization |
| Renaming package/class | `ClassNotFoundException` in new release |
| Changing `serialVersionUID` | `InvalidClassException` |
| Changing hierarchy/interfaces | Can break serialized form |
| Adding custom `readObject`/`writeObject` | Requires compatibility and security testing |
| Changing nested collection element classes | Can render the entire graph unreadable |

Constructors of `Serializable` objects do not run normally on deserialization, so constructor-enforced invariants may not hold on restored old data.

### 10.3. Prefer Small DTOs Over Large Domain Graphs

Keeping a few fields like:

~~~text
userId: String
locale: String
cartId: String
~~~

upgrades far more cleanly than persisting Hibernate entities, lazy proxies, and service dependencies. Place long-lived data in a database; store only IDs in the session for re-fetching.

### 10.4. Tomcat Upgrades or Rolling Updates

Before upgrading:

1. Determine whether the Manager uses persistence or replication.
2. Inventory all session attribute classes and fields.
3. Test serializing with the old build and deserializing with the new build.
4. Test session timeouts and versioned classloaders.
5. Prepare an invalidation/re-login plan if serialized data becomes incompatible.
6. Never build ad-hoc tools to restore sessions from untrusted files.

Exercise extra care when migrating from `javax.servlet` to `jakarta.servlet` or upgrading many dependencies.

## 11. Security of Serialized Sessions

### 11.1. Serialization Is Not Encryption

`SESSIONS.ser` files or session BLOBs can hold user IDs, preferences, and private data. That is **binary encoding**, not encryption.

Minimize storing passwords, long-lived access tokens, private keys, and sensitive payment details in sessions. Store only essentials; secure filesystems, databases, backups, and snapshots.

### 11.2. Java Deserialization Risks

Java `ObjectInputStream.readObject()` is dangerous when fed bytes from untrusted sources. Never deserialize HTTP request bodies, uploads, or attacker-controlled files straight into Java objects.

For Tomcat session persistence, block unauthorized writes to Stores, keep Tomcat/JDK patched, restrict allowed restoration classes, and apply Java serialization filters where appropriate.

### 11.3. Filtering Attributes in the Manager

Tomcat provides:

- `sessionAttributeNameFilter`: regex matching attribute names.
- `sessionAttributeValueClassNameFilter`: regex matching value implementation class names.
- `warnOnSessionAttributeFilterFailure`: logs warnings when an attribute is filtered out.

Example:

~~~xml
<Context>
    <Manager
        className="org.apache.catalina.session.StandardManager"
        pathname="SESSIONS.ser"
        sessionAttributeNameFilter="(userView|locale)"
        sessionAttributeValueClassNameFilter="(com[.]example[.]session[.]UserView|java[.]lang[.]String)"
        warnOnSessionAttributeFilterFailure="true" />
</Context>
~~~

These regexes **match the entire name or class name**. If you refactor a class package without updating the regex, the attribute will stop persisting/replicating.

Attribute class filters do not replace auditing the full object graph or securing serialized storage; never configure `.*` simply to suppress warnings.

### 11.4. Access Permissions and Retention

Apply least privilege to the Tomcat OS account and Store credentials. Keep session files outside the web root. Protect network transport to external backends, purge expired files, control backups, and consider encryption at rest based on data sensitivity.

## 12. Performance, Size, and Concurrency

### 12.1. Large Sessions Carry High Overhead

If each session takes 20 KiB serialized, 10,000 sessions consume roughly 200 MiB of raw payload before overhead. Under multi-node replication, network and memory costs scale with topology.

Oversized sessions cause:

- Higher heap usage and GC pressure.
- Higher serialization/deserialization CPU load.
- Higher Store I/O.
- Longer restart times.
- Greater class-versioning complexity.
- Higher risk of losing state on serialization failures.

Measure real sizes and timings rather than treating illustrative figures as production benchmarks.

### 12.2. Keep Sessions Lean

Do: store IDs and small snapshots, remove attributes once workflows end, set sensible timeouts, invalidate on logout.

Avoid: uploaded files in `byte[]`, lists of thousands of entities, huge SQL results, framework object graphs, secrets, or unbounded caches.

### 12.3. Session Attributes Are Not Automatically Thread-Safe

Jakarta Servlet requires containers to protect the session attribute collection itself, yet **the application owns thread safety for stored values**. Two requests can grab the same mutable list and mutate it concurrently, losing data.

Immutable snapshots or transactional storage are far safer when concurrent requests or nodes update state.

### 12.4. Limiting Session Counts

Tomcat Manager's `maxActiveSessions` limits active sessions; `-1` defaults to no limit via this property. This does not replace rate limiting or login endpoint protection.

Monitor active session counts, rejected session creations, expirations, heap, Store latency, and serialization errors.

## 13. Unit Testing Java Serialization for DTOs

JUnit 5 round-trip test for `UserView`:

~~~java
package com.example.session;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import org.junit.jupiter.api.Test;

class UserViewSerializationTest {

    @Test
    void roundTrip() throws Exception {
        UserView original = new UserView("u-123", "An");

        byte[] bytes;
        try (ByteArrayOutputStream buffer =
                     new ByteArrayOutputStream();
             ObjectOutputStream output =
                     new ObjectOutputStream(buffer)) {

            output.writeObject(original);
            output.flush();
            bytes = buffer.toByteArray();
        }

        UserView restored;
        try (ObjectInputStream input = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {

            restored = (UserView) input.readObject();
        }

        assertEquals(original.getUserId(), restored.getUserId());
        assertEquals(original.getDisplayName(),
                     restored.getDisplayName());
    }
}
~~~

The bytes deserialized here are generated directly inside the unit test. Never substitute bytes from HTTP requests or untrusted sources.

This test proves the DTO serializes in isolation; it **does not** prove Tomcat persistence is enabled, filters permit the attribute, `JSESSIONID` recovers, or two WAR versions are compatible. Verify those via integration tests on an actual Manager.

## 14. Practical Session Recovery Exercise with Tomcat

### 14.1. Configure and Create a Session

In an isolated test environment, configure:

~~~xml
<Context>
    <Manager pathname="SESSIONS.ser" />
</Context>
~~~

Deploy a WAR containing `/session-demo`; assume context path `/demo`.

Create a session and save the cookie:

~~~bash
curl -i -c cookies.txt -X POST \
  http://localhost:8080/demo/session-demo

curl -i -b cookies.txt \
  http://localhost:8080/demo/session-demo
~~~

`POST` stores `UserView`. `GET` resends `JSESSIONID` and reads back the attribute.

### 14.2. Graceful Restart

Stop Tomcat using normal operational tooling, verify logs show no session-save errors, and start the exact same WAR and Context again.

Invoke:

~~~bash
curl -i -b cookies.txt \
  http://localhost:8080/demo/session-demo
~~~

If `StandardManager` saved/restored cleanly and the session has not timed out, `GET` reads the same `UserView`. Never test with real user cookies or production data in shared environments.

### 14.3. Testing Without Persistence Enabled

On Tomcat 11.0.29, remove `pathname` from `StandardManager`, create another session, stop, and restart. Without persistence, the old session does not recover from disk even though the browser still sends the cookie.

### 14.4. Testing Failure Cases

Add tests for:

1. A non-`Serializable` value to observe logs and save behavior.
2. A `transient` field to verify its value after restoration.
3. Changing `serialVersionUID` to observe `InvalidClassException`.
4. Renaming the DTO's package to observe `ClassNotFoundException`.
5. Setting a non-matching `sessionAttributeValueClassNameFilter` with warnings enabled to observe attribute dropping.
6. Letting the session time out before restart to confirm restoration does not resurrect expired sessions.

If using `PersistentManager` or clustering, also test swapping, replication, failover, and cross-node class compatibility.

## 15. Troubleshooting Session Serialization

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Session lost after restart | Persistence disabled or expired | Check Tomcat version, `pathname`, and logs |
| `NotSerializableException` | Object graph includes non-`Serializable` class | Trace nested fields; replace resources with IDs |
| `InvalidClassException` | Incompatible `serialVersionUID` or class schema | Compare old/new WARs and plan migrations |
| `ClassNotFoundException` on restore | Old class missing from new WAR | Check package, JARs, and classloader |
| Session survives, attribute missing | Attribute non-serializable or filtered out | Check filter warnings and regex |
| Node A works, Node B lacks state | Replication/Store issue or class mismatch | Check cluster, topology, and versions |
| Cart loses items on failover | In-place collection mutation without `setAttribute` | Use new snapshots; test delta replication |
| `transient` field becomes `null` | Not written during serialization | Reconstruct state lazily on demand |
| Huge session file, slow restarts | Oversized graph, high session count | Shrink data; measure I/O and object sizes |
| Store permission error | Manager cannot read/write file/DB | Verify filesystem/DataSource permissions |
| Session exists yet auth lost | `persistAuthentication` defaults to `false` | Check Realm, Principal, and auth policy |
| State vanishes after regex edit | Filter misses class/attribute name | Check anchored regex and warnings |
| Crash drops newest sessions | Not persisted/replicated prior to crash | Redesign RPO/HA rather than relying on graceful persistence |

## 16. Choosing a Strategy Based on Requirements

| Requirement | Option to Consider | Trade-offs |
|---|---|---|
| No survival across restarts needed | Default `StandardManager`, RAM sessions | Simple; users start fresh sessions post-restart |
| Survive graceful restarts | `StandardManager` with `pathname` | Must protect files and verify class versioning |
| Swap idle sessions to Store | `PersistentManager` and Store | Adds storage I/O and operational complexity |
| Recover across node failures | Replication or shared session store | Requires HA design, consistency, and capacity planning |
| Long-term business data persistence | Database or business services | Independent of `HttpSession` lifecycle |

No single `Serializable` or `<distributable/>` toggle guarantees zero data loss on sudden JVM crashes.

## 17. Production Checklist

Before deploying an application with session state:

1. Identify the effective Manager and Tomcat/JDK versions.
2. Never assume `pathname` defaults from older Tomcat branches.
3. Clarify whether persistence, swapping, replication, or RAM-only is needed.
4. Audit every session attribute for necessity and serializability.
5. Inspect full nested object graphs, not just top-level classes.
6. Keep JDBC objects, threads, services, requests/responses, and secrets out of sessions.
7. Version DTOs and plan compatible class upgrades.
8. Handle `transient` fields cleanly upon restoration.
9. Maintain DTO serialization unit tests and Manager-level integration tests.
10. Test graceful restarts, timeouts, reloads, and unreadable persistence files.
11. Ensure `PersistentManager` has a valid `Store` and activity-check config.
12. Ensure clusters have tested replication and failover.
13. Never mutate session objects in ways bypassing delta propagation.
14. Secure Store data against unauthorized reads and writes.
15. Verify attribute-name/class filters and warnings.
16. Have a rotation/invalidation policy for incompatible data.
17. Cap session sizes, session counts, and state lifetimes.
18. Monitor serialization errors, restore failures, active sessions, and storage latency.
19. Maintain a rollback plan covering WAR and classloader versions.
20. Never keep critical business records solely in `HttpSession`.

## 18. Summary

**Session attribute serialization** turns Java object graphs inside `HttpSession` into storable or transmittable data. Implementing `Serializable` is only step one: the entire reachable graph must be valid, the runtime must load compatible classes, and the Manager must actually enable persistence or replication.

In **Tomcat 11.0.29**, `StandardManager` defaults `pathname` to `null`. To recover sessions across graceful restarts, configure a persistence path intentionally. `PersistentManager` provides Store/swap/backup features, while cluster replication brings its own operational rules. `HttpSessionActivationListener` lets attributes react to passivation and activation without replacing proper resource lifecycle management.

The guiding rule is **tiny sessions, clean object graphs, upgrade-friendly DTOs, secured storage, verified recovery tests, and HA tailored to real requirements**. Never turn sessions into dumping grounds for live resources or long-lived business data.

## References

- [Apache Tomcat 11.0.29 – Manager Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html): `StandardManager`, `pathname`, `PersistentManager`, `Store`, filters, and `persistAuthentication`.
- [Apache Tomcat 11 – StandardSession API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/session/StandardSession.html): session attributes, passivation, activation, and serialization.
- [Apache Tomcat 11 – Cluster How-To](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html): `DeltaManager`, `BackupManager`, and replication strategies.
- [Apache Tomcat 11 – Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html): session persistence security and deserialization filters.
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html): sessions, distributable applications, and threading.
- [Jakarta Servlet 6.1 – HttpSessionActivationListener](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSessionActivationListener.html): passivation and activation callbacks.
- [Java SE 21 – Serializable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/Serializable.html): `Serializable`, `serialVersionUID`, `transient`, and object graphs.
- [Java SE 21 – ObjectInputFilter](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/ObjectInputFilter.html): constraining deserialization in Java object streams.
