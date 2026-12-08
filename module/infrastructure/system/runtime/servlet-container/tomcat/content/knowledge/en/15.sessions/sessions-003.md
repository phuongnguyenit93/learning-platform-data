# Creating, Accessing, Invalidating, and Expiring Sessions

HTTP is a protocol in which each request can be processed independently. Even so, Java web applications often need to remember that multiple requests belong to the same logged-in session: who the authenticated user is, which language they chose, or which step of a multi-step flow they are on. **HttpSession** is the Servlet API mechanism that enables Tomcat to maintain session-scoped state across requests.

In Apache Tomcat, a session's lifecycle involves more than creating a Java object. The container must also generate and validate session IDs, associate requests with sessions, track idle time, handle invalidation, notify listeners, and release stored objects. Understanding these state transitions is essential when implementing login/logout flows and investigating lost sessions, sessions failing to expire, or memory growth in production.

This lesson uses Jakarta Servlet APIs for Tomcat 10.1. For Tomcat 9, the corresponding package name is `javax.servlet`; HttpSession lifecycle principles remain similar, though the two namespaces must never be mixed within the same WAR.

## 1. HttpSession and Session Boundaries

`HttpSession` represents server-side session state bound to a single web application. The browser does not hold the Java object itself; typically, the browser stores only a cookie containing the **session ID**, then sends that ID on subsequent requests so Tomcat can look up the right session.

```mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat
    participant S as HttpSession in Manager
    B->>T: GET /cart (no session ID yet)
    T->>S: getSession(true): create session
    S-->>T: New session ID
    T-->>B: Response + Set-Cookie: JSESSIONID=...
    B->>T: GET /cart (Cookie: JSESSIONID=...)
    T->>S: Look up session by ID
    S-->>T: Active session
    T-->>B: Response based on session state
```

Key scope boundaries to keep in mind:

- **Per application:** a session in `/shop` does not automatically become a session in `/admin` just because they share a Tomcat instance.
- **Per browser/client:** the session ID cookie links the client to the session; the cookie is not a copy of all session attributes.
- **Per server or distributed mechanism:** by default, sessions live in memory on a single Tomcat instance; persistence, clustering, or external stores can be configured depending on architecture.
- **Over time:** a session can expire from inactivity, be ended by application calls to `invalidate()`, or be removed by the container when the Context stops or session management changes.

Sessions help manage state, but **do not by themselves prove identity**. Applications must implement proper authentication, authorization, and session ID protection.

## 2. How Does Tomcat Locate a Session?

In standard setups, Tomcat uses a cookie named `JSESSIONID`. Typical sequence:

1. The client sends a request to a Context.
2. Tomcat inspects the configured session tracking mechanism, usually cookies.
3. If the request carries a session ID, the container asks the Context's Session Manager whether a matching valid session exists.
4. If found, Servlet code can retrieve the existing session.
5. If the ID does not exist, was invalidated, or has expired, code creates a new session only when allowed by the API/application logic.

Simplified HTTP exchange example:

```http
GET /shop/cart HTTP/1.1
Host: app.example.test

HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=opaque-example-id; Path=/shop; HttpOnly; Secure
Content-Type: text/plain

Cart initialized
```

On the next request:

```http
GET /shop/cart HTTP/1.1
Host: app.example.test
Cookie: JSESSIONID=opaque-example-id
```

The illustrative cookie carries only a session identifier. Real values are container-generated and should never be guessed, manually crafted, or written into public logs.

Cookie name, Path, Domain, Secure, HttpOnly, and SameSite can be configured per Tomcat version and application policy. If the browser fails to send the right cookie on the next request, Tomcat cannot find the existing session even though the object still resides in memory.

## 3. Creating Sessions: getSession() and getSession(true)

The Servlet API lets you create or retrieve a session via:

```java
HttpSession session = request.getSession();
```

This call is equivalent to:

```java
HttpSession session = request.getSession(true);
```

Both **return the existing session if a valid one exists**; if no valid session exists, they ask the container to create a new one.

Simple Servlet example:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

@WebServlet("/cart/start")
public class CartStartServlet extends HttpServlet {
    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        HttpSession session = request.getSession(true);

        if (session.getAttribute("cartCount") == null) {
            session.setAttribute("cartCount", 0);
        }

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println(
                "Session created at: " + session.getCreationTime());
    }
}
```

In this example, a session is created only when the client invokes the matching endpoint. In real applications, create sessions only for clear business needs instead of creating them on every request just to count visits.

### When Is a Session Created?

Calling `getSession(true)` without an existing valid session is one direct cause. However, other components can also trigger session creation:

- JSPs enable sessions by default and access the implicit session object.
- Frameworks or security filters create sessions during request processing.
- Code somewhere calls `getSession()` instead of `getSession(false)`.
- An application component uses sessions to store state even on endpoints the development team considers stateless.

If a health check endpoint constantly creates sessions, inspect the Filter Chain, JSPs, and frameworks before concluding Tomcat is creating sessions inexplicably.

## 4. Accessing an Existing Session Without Creating a New One

For endpoints that only need to **read state if present**, use:

```java
HttpSession session = request.getSession(false);
```

When no valid session exists, the result is `null` rather than creating a new session. This method is essential for login-status checks, public pages, health endpoints, and logout logic.

Example:

```java
@WebServlet("/profile/status")
public class ProfileStatusServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        HttpSession session = request.getSession(false);
        Object userId = session == null
                ? null
                : session.getAttribute("userId");

        response.setContentType("text/plain; charset=UTF-8");

        if (userId == null) {
            response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
            response.getWriter().println("Not authenticated");
            return;
        }

        response.getWriter().println("Authenticated");
    }
}
```

Whether to return `401` or redirect to a login page depends on the API contract. Even when a valid session exists, do not assume the user is logged in: verify the attribute or security principal actually managed by the authentication system.

### Comparison Table of the Three Calls

| API | If a Valid Session Exists | If No Valid Session Exists |
|---|---|---|
| `request.getSession()` | Returns existing session | Creates new session |
| `request.getSession(true)` | Returns existing session | Creates new session |
| `request.getSession(false)` | Returns existing session | Returns `null` |

A request merely carrying a `JSESSIONID` cookie **does not** guarantee the session exists: the ID may be wrong, expired, belong to another Context, or have been invalidated.

## 5. New vs. Existing Sessions: isNew(), Creation Time, and Last Accessed Time

Key `HttpSession` APIs:

| Method | Meaning |
|---|---|
| `getId()` | Retrieves the current session ID; sensitive information |
| `getCreationTime()` | Time when the session was created, in milliseconds since epoch |
| `getLastAccessedTime()` | Most recent time the client sent a request bound to the session per the container |
| `isNew()` | Indicates the container has not yet confirmed client participation, usually true on the initial creation request |
| `getMaxInactiveInterval()` | Maximum inactivity duration of the session, in seconds |
| `setMaxInactiveInterval(seconds)` | Sets the inactivity timeout threshold |
| `invalidate()` | Invalidates the session |
| `setAttribute()`, `getAttribute()` | Stores and reads data bound to the session |

Example:

```java
HttpSession session = request.getSession(false);

if (session != null) {
    boolean newlyCreated = session.isNew();
    long createdAt = session.getCreationTime();
    long lastAccessedAt = session.getLastAccessedTime();
    int timeoutSeconds = session.getMaxInactiveInterval();

    // Use these values only for appropriate processing purposes.
}
```

Do not use `isNew()` as an authentication criterion. Browsers blocking cookies can cause clients to receive new sessions repeatedly. Furthermore, `getLastAccessedTime()` is a timestamp tracked by the container for requests, not a clock measuring every Java attribute read/write.

### Does Reading an Attribute Extend the Session?

Timeout lifecycles are generally updated via **requests associated with the session**, not merely because a background thread invokes `getAttribute()`. Running a scheduler that reads/writes attributes does not guarantee the session stays alive as users expect.

If an application needs to recognize business activity such as clicks, heartbeats, or WebSocket events, design appropriate policies and update mechanisms; do not rely on mutating a Java object inside the session to reset the idle timeout automatically.

## 6. Storing, Reading, and Removing Session Attributes

A session can hold multiple attributes mapped from String names to Java objects.

```java
HttpSession session = request.getSession(true);

// Store session state.
session.setAttribute("locale", "vi_VN");
session.setAttribute("cartCount", Integer.valueOf(3));

// Read back.
String locale = (String) session.getAttribute("locale");
Integer count = (Integer) session.getAttribute("cartCount");

// Remove attribute only; session still exists.
session.removeAttribute("cartCount");
```

Distinguish **removing an attribute** from **invalidating a session**:

- `removeAttribute("cartCount")` removes only one entry from the session.
- `invalidate()` renders the entire session invalid, triggering container lifecycle cleanup.

Sessions can hold mutable objects, yet the container **does not automatically make every object thread-safe**. Two concurrent requests from the same user can be processed by Tomcat on two separate threads, reading/writing the same attribute simultaneously.

Example race condition risk:

```java
Integer current = (Integer) session.getAttribute("cartCount");
session.setAttribute("cartCount", current + 1);
```

If two requests simultaneously read `3`, both may write `4`; one increment is lost. You can replace this with a concurrency-safe object, atomic operations, or updates via an appropriate data store.

```java
AtomicInteger counter =
        (AtomicInteger) session.getAttribute("cartCounter");

if (counter != null) {
    int updated = counter.incrementAndGet();
}
```

The second example is safe only when the exact same `AtomicInteger` instance was already initialized and managed consistently; the "check for null, initialize, and set attribute" step itself must also avoid race conditions. In a Tomcat cluster with session replication, atomicity within a single JVM **does not** equate to atomicity across nodes.

Do not store plaintext passwords, secret keys, JDBC connections, Threads, executors, or `ServletRequest`/`Response` objects in the session.

## 7. Invalidating a Session with invalidate()

When a user logs out, the application generally needs to end usability of the old session. The primary API is:

```java
HttpSession session = request.getSession(false);

if (session != null) {
    session.invalidate();
}
```

After invalidation:

- The old session is no longer valid to the container.
- Attributes bound to the session are no longer accessible as before.
- The container may emit listener events related to invalidation/session destruction.
- Subsequent operations on the invalidated session object, such as reading most properties, can throw `IllegalStateException`.
- Subsequent requests bearing the old session ID cannot restore the invalidated session.

Example logout Servlet via POST:

```java
@WebServlet("/logout")
public class LogoutServlet extends HttpServlet {
    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        HttpSession session = request.getSession(false);

        if (session != null) {
            session.invalidate();
        }

        response.setHeader("Cache-Control", "no-store");
        response.sendRedirect(request.getContextPath() + "/login");
    }
}
```

The example uses POST instead of GET to avoid turning a link or resource load into a state-changing action. Real systems must enforce CSRF protection for logout actions and other state-mutating operations.

### Server-Side Invalidation Does Not Mean the Browser Cookie Vanishes

After the server invalidates a session, the old session ID cookie may remain stored in the browser until replaced or cleared. The old value **is no longer valid on the server**. If you want to clear the cookie client-side, send a `Set-Cookie` with matching name, Path/Domain, and attributes so the browser overwrites it. Never treat clearing the browser cookie as a substitute for server-side `invalidate()`.

Do not call `getSession(true)` after logout just to check status, as doing so can create a brand new session right inside the logout response.

## 8. Automatic Expiration on Inactivity

Unlike explicit invalidation, **session expiration** occurs when the container determines a session has exceeded its inactivity limit and removes it.

Example:

- A session has `maxInactiveInterval = 20 minutes`.
- The user sends a valid request at minute 0.
- If valid requests bound to the session continue arriving before timeout, the last-access timestamp can be updated.
- If no request bound to the session arrives for longer than the configured interval, the session becomes eligible for expiration.
- When a subsequent request arrives, the container will not reuse the expired session.

The timeout threshold is an **idle timeout**, not an absolute lifetime from creation. A session can survive far longer than 20 minutes total if accessed validly at regular intervals.

Exactly when Tomcat cleans up an expired session also depends on the Session Manager's checking mechanism, background processing, and request events. Do not treat session removal timing as a millisecond-accurate timer.

### Configuring Default Timeout in web.xml

Example 30-minute timeout:

```xml
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    version="6.0">

    <session-config>
        <session-timeout>30</session-timeout>
    </session-config>
</web-app>
```

The `session-timeout` value in the deployment descriptor is specified in **minutes**.

### Setting a Custom Timeout for an Active Session

```java
HttpSession session = request.getSession(true);

// 15 minutes: API accepts seconds.
session.setMaxInactiveInterval(15 * 60);
```

`setMaxInactiveInterval()` takes **seconds**, unlike `session-timeout` in XML. Negative values indicate the session does not expire from inactivity per the Servlet API contract; avoid these in applications requiring security and resource control.

Do not use `setMaxInactiveInterval()` as a scheduled timer to execute business code at a specific moment. If a token must expire 10 minutes after issuance regardless of activity, check a separate **absolute expiry timestamp** rather than relying solely on `HttpSession` idle timeout.

## 9. Comparing Ways to End or Modify a Session

| Operation | Initiated By | Outcome |
|---|---|---|
| `session.removeAttribute(name)` | Application code | Removes one attribute; session remains active |
| `session.invalidate()` | Application code | Session actively invalidated |
| Idle expiration | Tomcat Session Manager | Session exceeding inactivity limit is removed |
| Rotate session ID | Application/container code | Session may continue existing, but ID is rotated |
| Clear browser cookie | Client or `Set-Cookie` | Browser stops sending old cookie; server object may not have expired yet |
| Stop/redeploy Context | Container or operations | Session may be stopped, lost, or saved/restored per Manager config |
| Close browser | Browser | Does not guarantee server-side session is immediately invalidated |

A user might close the browser while the session on Tomcat survives until timeout or container lifecycle handling. Conversely, a session may already be expired while the browser still holds a `JSESSIONID` cookie.

## 10. Complete HttpSession Lifecycle Diagram

```mermaid
stateDiagram-v2
    [*] --> NoSession
    NoSession --> Active: getSession(true)
    NoSession --> NoSession: getSession(false) -> null
    Active --> Active: Valid request / read & write attributes
    Active --> Active: changeSessionId()
    Active --> Invalidated: invalidate()
    Active --> Expired: idle timeout
    Invalidated --> NoSession: Next request has no valid session
    Expired --> NoSession: Next request has no valid session
    NoSession --> Active: Create new session if needed
```

Points to note:

1. Clients cannot directly create a server-side `HttpSession` simply by picking their own session ID.
2. Receiving a request with a valid cookie does not mean the application must create a new session.
3. Rotating the session ID at login does not necessarily discard attributes.
4. Invalidation and expiration both render the old session invalid; their triggers and timing differ.
5. Creating a new session after logout or timeout starts a fresh state scope without automatically restoring old login attributes.

## 11. Preventing Session Fixation During Authentication

**Session fixation** occurs when an attacker causes a victim to use a predetermined session ID, then exploits that session becoming authenticated once the victim logs in.

Mitigate this risk by **rotating the session ID when elevating authentication state**, alongside HTTPS and secure cookies.

The Servlet API provides:

```java
String newId = request.changeSessionId();
```

This method changes the ID of the current session without forcing recreation of the entire session and its attributes. Use it only when the request has an existing session and within a designed authentication flow; if no session exists, create one first.

Example illustrating the step **after credentials have been successfully verified**:

```java
// Execute only in the successful authentication branch.
HttpSession session = request.getSession(true);

// Replace the old ID to prevent reuse of any pre-login ID.
request.changeSessionId();

// Store minimum necessary identity.
session.setAttribute("userId", authenticatedUserId);
```

The `authenticatedUserId` variable represents a user previously verified by the authentication system; this example **does not implement** password verification or an authentication provider.

Beyond rotating the ID:

- Do not accept session IDs from URLs unless strictly necessary; prefer cookie tracking.
- Never place session IDs in logs, URLs, analytics, or JSON responses.
- Enable `Secure` and `HttpOnly` cookies over HTTPS.
- Configure `SameSite`, CSRF protection, and XSS defenses matching the application flow.
- Set timeouts commensurate with risk; avoid endlessly long sessions.
- Revoke sessions upon logout, account lock, or risk events as required by policy.

ID rotation does not replace authentication and authorization. A valid session still requires permission checks for every sensitive action.

## 12. Session Cookies: Secure, HttpOnly, and SameSite

The cookie carrying the session ID links client and server, making cookie configuration part of session protection.

| Attribute | Effect |
|---|---|
| `Secure` | Browser sends the cookie only over secure connections per browser rules |
| `HttpOnly` | Restricts JavaScript from accessing the cookie via `document.cookie` |
| `SameSite` | Governs sending cookies in cross-site contexts |
| `Path` | Limits URL paths for which the browser sends the cookie |
| `Domain` | Defines domain scope when configured |
| `Max-Age/Expires` | Limits client-side cookie storage duration; distinct from server session timeout |

In `web.xml`, basic session cookie configuration can be declared:

```xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
    <tracking-mode>COOKIE</tracking-mode>
</session-config>
```

Certain other cookie attributes, including `SameSite`, are managed through Tomcat configuration. Illustrative Context setup for Tomcat supporting `Rfc6265CookieProcessor`:

```xml
<Context>
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="Lax" />
</Context>
```

Supported values and attributes must be checked against your exact Tomcat branch. `SameSite=Lax` does not replace CSRF tokens or origin checks when an application performs state-changing actions.

If TLS terminates at a reverse proxy, Tomcat may receive HTTP from the proxy. Configure the proxy, trusted forwarded headers, and Connector/`RemoteIpValve` properly so the container recognizes the original request as HTTPS. Avoid trusting `Forwarded`/`X-Forwarded-*` headers directly from external clients.

## 13. Cookie Tracking vs. URL Rewriting

Alongside cookies, the Servlet API can support URL rewriting to carry the session ID in the URL when a client refuses cookies. Conceptual path format:

```text
/shop/cart;jsessionid=some-session-id
```

When an application uses URL rewriting, it may need `response.encodeURL()` or `encodeRedirectURL()` so the container decides how to attach the ID.

However, session IDs in URLs are prone to leaking via browser history, bookmarks, server access logs, shared links, and tracking systems. In modern apps, prefer cookie-based tracking and consider restricting tracking mode exclusively to `COOKIE` when URL rewriting is not needed.

Do not manually concatenate `;jsessionid=...` into URLs. All paths and redirects must be controlled to avoid inadvertently sending session IDs to external domains.

## 14. HttpSessionListener and Lifecycle Events

The Servlet API provides listeners to track session creation and destruction:

- `HttpSessionListener.sessionCreated()`.
- `HttpSessionListener.sessionDestroyed()`.

Example:

```java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionListener;

import java.util.concurrent.atomic.AtomicInteger;

@WebListener
public class SessionCountListener implements HttpSessionListener {
    private final AtomicInteger active = new AtomicInteger();

    @Override
    public void sessionCreated(HttpSessionEvent event) {
        active.incrementAndGet();
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        active.decrementAndGet();
    }

    public int currentCount() {
        return active.get();
    }
}
```

This counter sample illustrates listener mechanics and concurrency within **a single JVM/Context**; it is not a reliable distributed measurement system. When an app redeploys, a fresh counter starts from zero; in a cluster, each node maintains its own state and events. For production metrics, prefer Manager/JMX metrics or telemetry with well-defined semantics.

Other related listeners:

| Listener | When Used |
|---|---|
| `HttpSessionAttributeListener` | Track attributes added, replaced, or removed |
| `HttpSessionBindingListener` | Attribute object itself receives callbacks when bound/unbound |
| `HttpSessionActivationListener` | Object receives callbacks when the session passivates/activates per Manager mechanism |

Avoid heavy work or long network waits inside lifecycle listeners since callbacks may execute on container management threads. When a session is destroyed, attribute listener/binding events can fire according to the Servlet container's mechanism; do not assume an unguaranteed callback order.

## 15. Tomcat Session Manager: Storage and Cleanup

Each Context has a Session Manager responsible for creating, looking up, tracking, and expiring sessions. The default setup typically uses Tomcat's in-memory session mechanism, though applications can choose different managers or persistence architectures.

High-level overview:

```mermaid
flowchart LR
    CLIENT["HTTP request + JSESSIONID"]
    VALVE["Connector / Container"]
    MANAGER["Context Manager"]
    STORE["Active sessions"]
    TIMER["Background expiration"]
    CLIENT --> VALVE --> MANAGER
    MANAGER <--> STORE
    TIMER --> MANAGER
    MANAGER -->|"idle session"| EXPIRE["Expire / destroy"]
```

Operational points:

- Session Managers are Context-scoped; two web applications maintain separate session sets.
- Timeouts can be evaluated on request access and/or during container maintenance tasks.
- Active sessions, rejected sessions, expired sessions, and other management stats can be observed via JMX or monitoring APIs per Tomcat version.
- In-memory sessions consume heap; sessions with large attributes increase GC pressure.
- Session persistence/restoration across restarts depends on Manager configuration, graceful shutdown versus crash, and compatibility of stored data. Never assume all sessions automatically survive restarts.

Mechanisms such as `StandardManager`, `PersistentManager`, or replication-capable managers have distinct responsibilities; consult the documentation for your target Tomcat version and instance operations policies.

## 16. Restarts, Redeploys, and Multiple Tomcat Nodes

If a single Tomcat node holds sessions in memory, clients bound to that node may lose state when the node crashes, restarts, or the Context redeploys.

With multiple nodes behind a load balancer, three common approaches exist:

| Architecture | Idea | Trade-offs |
|---|---|---|
| Sticky session | Load balancer tries to route the client back to the node holding its session | Simple, but failover is difficult when a node goes down |
| Session replication | Nodes exchange session data per cluster configuration | Increases network/serialization cost and complexity |
| External session store | State is stored in a shared repository managed by a framework/system | Requires managing consistency, latency, and store availability |

If session attributes require replication or passivation, involved objects typically must be serializable per the mechanism used, while still ensuring thread safety and valid data. Do not store JDBC connections, executors, or objects referencing classloaders directly inside sessions.

A client holding a session ID does not guarantee the load balancer sends requests to the node containing the data. If users are occasionally logged out after a few requests, examine routing/sticky policies, replication or external session stores, as well as cookie Path/Domain and potential session expiration.

## 17. Troubleshooting: Why Is a Session Missing or Expiring Early?

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| `getSession(false)` always returns null | Browser is not sending cookie or session already expired | DevTools cookies, `Set-Cookie`, request `Cookie`, Context path |
| New session ID on every request | Cookie blocked, not stored, or wrong Path/Domain/Secure | Compare response cookie with subsequent request |
| Session exists but `userId` is null | Code has not set attribute or session is unauthenticated | Login flow, Filters, attribute names |
| Redirects back to login right after login | Session cookie not sent after redirect | HTTPS/proxy, domain, path, SameSite, URLs |
| Still "logged in" after logout | Session not invalidated, auth cache or other tokens still active | Check server state and all authentication mechanisms |
| Session expires despite user thinking they are active | No HTTP requests bound to session, or timeout too short | Last accessed time, actual requests, timeout configuration |
| Session does not expire as expected | Negative max inactive interval, background polling keeping alive, or expecting absolute timeout | Check `web.xml`, per-session overrides, request cadence |
| Multiple tabs lose state | Concurrent requests unsafely updating the same attribute | Race conditions, atomic operations, session state design |
| Logged out on node A, node B still has state | Session sharing/replication and invalidation out of sync | Cluster/replication config, topology, consistency |
| Session lost after redeploy | Manager does not persist or attributes fail to restore | Context lifecycle, serialization, startup logs |
| Memory grows with session count | Attributes too large, long timeout, no cleanup | JMX Manager metrics, heap dump, histogram |
| `IllegalStateException` using session | Code accessing an already invalidated object | Invalidation order, callbacks, concurrent requests |

Never log raw session IDs. When correlating requests, use a request ID or controlled hash complying with security policy; avoid writing raw `Cookie` or `Authorization` headers to access logs.

## 18. Testing Sessions with curl and Browsers

Use a curl cookie jar to simulate a browser retaining cookies. Example with an illustrative application endpoint:

```bash
# Save cookie set by the server.
curl -i -c cookies.txt http://localhost:8080/shop/cart

# Send saved cookie back on the next request.
curl -i -b cookies.txt http://localhost:8080/shop/cart

# Call logout endpoint via POST with the same cookie.
curl -i -X POST -b cookies.txt \
  http://localhost:8080/shop/logout
```

These URLs are illustrative; matching endpoints must exist in the WAR. The `cookies.txt` file holds a session token, so protect it as sensitive data and delete it after testing.

In the browser:

1. Open DevTools and inspect `Set-Cookie` responses.
2. Check cookie name, Path, Domain, Secure, HttpOnly, and SameSite.
3. Verify subsequent requests send `Cookie: JSESSIONID=...`.
4. Verify HTTP/HTTPS redirects, subdomains, and reverse proxies.
5. Use both a single browser tab and multiple tabs to test concurrent session updates.
6. Wait past the idle timeout threshold and observe subsequent request behavior.
7. Test logout and verify the old session is no longer accepted.

Do not disable `Secure`/`HttpOnly` in production just to ease debugging. Reproduce issues in a test environment configured with HTTPS and proxies matching production.

## 19. Design Scenario: Login, Access, and Logout

A minimal, intentional flow:

```mermaid
flowchart TD
    LOGIN["POST /login"]
    VERIFY{"Credentials valid?"}
    DENY["Return 401 / error message<br/>do not create authenticated session"]
    START["Get or create HttpSession"]
    ROTATE["changeSessionId()"]
    SAVE["Save userId / minimal state"]
    USE["Next request<br/>getSession(false)"]
    CHECK{"Valid userId present?"}
    ACCESS["Perform authorization check"]
    UNAUTH["401 or redirect to login"]
    LOGOUT["POST /logout"]
    INVALID["invalidate()"]
    LOGIN --> VERIFY
    VERIFY -->|"No"| DENY
    VERIFY -->|"Yes"| START --> ROTATE --> SAVE --> USE
    USE --> CHECK
    CHECK -->|"No"| UNAUTH
    CHECK -->|"Yes"| ACCESS
    ACCESS --> LOGOUT --> INVALID
```

Technical decisions:

- Store only the minimum necessary data in the session.
- Never use mere session existence as proof of authentication.
- Rotate the session ID when privileges increase, especially after login.
- Enforce authorization on endpoints, not just in the UI.
- Logout uses POST, CSRF protection, server-side invalidation, and proper cache control.
- Distinguish session idle timeout from authentication token lifetime or re-authentication policies.
- Do not keep sessions alive forever just to avoid user re-login; use dedicated refresh/token mechanisms if business needs dictate and security design supports it.

## 20. Production Checklist

- [ ] Distinguish `getSession()`, `getSession(true)`, and `getSession(false)`.
- [ ] Avoid accidental session creation on public endpoints, health checks, or stateless APIs.
- [ ] Use attributes for essential session data; do not store secrets or non-serializable resources requiring cleanup.
- [ ] Ensure mutable attribute updates are safe under concurrent requests.
- [ ] Configure default timeout in `web.xml`, noting the unit is minutes.
- [ ] When overriding via `setMaxInactiveInterval()`, note the unit is seconds.
- [ ] Do not use idle timeout to replace absolute token expiration or security policies.
- [ ] Use `invalidate()` on logout and block old sessions from continuing to be accepted.
- [ ] Rotate session IDs after authentication using an appropriate mechanism like `changeSessionId()`.
- [ ] Enable HTTPS, `Secure`, `HttpOnly`, and appropriate `SameSite` configuration.
- [ ] Prefer `COOKIE` tracking; restrict URL rewriting carrying session IDs.
- [ ] Apply CSRF protection and authorization independently of the session ID.
- [ ] Monitor active sessions, expired sessions, heap, and GC using appropriate tooling.
- [ ] Test timeouts, logout, multiple tabs, concurrent requests, and blocked cookies.
- [ ] Verify behavior on restarts, redeploys, and cluster failover.
- [ ] Never write session IDs or sensitive session contents to logs.

**A session is created when the application requires it, accessed by session ID and Context, and terminated via invalidation, inactivity timeout, or container lifecycle.** Understanding the differences between `getSession(false)` and `getSession(true)`, between logout and timeout, and between client cookies and server-side Tomcat objects enables applications to manage logins consistently and operate reliably in production.
