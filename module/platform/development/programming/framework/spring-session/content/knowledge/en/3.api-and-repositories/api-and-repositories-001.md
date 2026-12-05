# Sessions and Operations for Managing Identifiers, Attributes, and Lifetimes

Spring Session provides a way to manage sessions for Spring applications when session data needs to be shared across multiple instances. To use it properly, you need to understand three fundamental groups of operations: identifying a session, storing and retrieving session attributes, and controlling session lifetimes. These operations appear in the Servlet API that web code commonly uses, while also being mapped by Spring Session down to repositories such as Redis or JDBC.

In this module, Spring Session is used to manage Spring application sessions independently of a single server using a shared data store such as Redis or JDBC. This lesson focuses on how to work with sessions and repositories so an application can read the same session from multiple instances while still managing session security, data, and expiration.

## 1. A Session Consists of an Identifier and Data

HTTP does not automatically maintain state between two requests. Browsers typically send a cookie containing a session ID so the server can look up the session data. The session ID is the lookup key, while attributes such as user ID or cart ID are stored on the server side.

A session can be pictured as the following record:

| Component | Example | Meaning |
|---|---|---|
| ID | A hard-to-guess random string | Identifies the session across requests |
| Creation time | Time of login or session creation | Starting point of the lifecycle |
| Last accessed time | Most recent time the session was accessed | Basis for calculating the inactivity timeout |
| Max inactive interval | 20 minutes | Maximum inactivity interval |
| Attributes | userId, cartId, locale | User context data |

The ID is not a user ID and should not contain business information. It is a sensitive session identifier: anyone holding a valid ID can be treated by the server as using the corresponding session. Therefore, a session ID must be hard to guess, transmitted over a secure channel, and never written to public logs.

```mermaid
flowchart LR
    Browser["Browser"] -->|"Cookie: SESSION=<ID>"| App["Spring Application"]
    App -->|"Find by ID"| Repo["SessionRepository"]
    Repo --> Store[("Redis / JDBC")]
    Store -->|"Attributes + expiration"| Repo
    Repo --> App
```

Spring Session decouples session data from a single instance's memory. When the next request arrives at another instance, that instance uses the same repository to look up the session by ID and continue processing.

## 2. Two Common API Layers: HttpSession and Session

In a Servlet application, controller and service code typically interacts with jakarta.servlet.http.HttpSession (or javax.servlet.http.HttpSession in older Spring generations). This is the standard Servlet API. Spring Session registers a filter to replace the container's default session implementation, so application code can continue using HttpSession.

At the storage layer, Spring Session defines the org.springframework.session.Session abstraction. This interface describes session data independently of the Servlet container. SessionRepository works with that abstraction to create, find, save, and delete sessions.

| API | Role | Where Commonly Used |
|---|---|---|
| HttpSession | Standard Servlet session API | Controllers, filters, Servlet integration |
| Session | Spring Session's session model | Repository and infrastructure layers |
| SessionRepository<S> | Contract to create, find, save, and delete sessions | Configuration and session management code |
| HttpSessionIdResolver | Reads and issues session IDs in requests/responses | Cookie or header integration |

Do not confuse HttpSession with Session. They represent the same concept at two different layers. Servlet applications usually do not need to force every controller to depend directly on SessionRepository; use HttpSession for request context and reserve the repository for infrastructure tasks that need to operate on session records.

## 3. Creating or Retrieving a Session in Servlets

HttpServletRequest provides two ways to obtain a session:

- request.getSession() returns the current session; if none exists yet, the container or Spring Session creates a new session.
- request.getSession(false) returns only an existing session; if the request is not yet associated with a valid session, the method returns null.

For example, an endpoint that only reads cart information should avoid creating a new session when the user does not have one yet:

```java
@GetMapping("/cart/summary")
public CartSummary summary(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session == null) {
        return CartSummary.empty();
    }

    String cartId = (String) session.getAttribute("cartId");
    if (cartId == null) {
        return CartSummary.empty();
    }

    return cartService.getSummary(cartId);
}
```

When you actually need to start a session, use getSession():

```java
@PostMapping("/cart")
public void startCart(HttpServletRequest request) {
    HttpSession session = request.getSession();
    session.setAttribute("cartId", cartService.createCartId());
}
```

An unnecessary call to getSession() can create many empty sessions, issue cookies, and write data to the repository. For public endpoints, static resources, or stateless APIs, consider using getSession(false) or avoiding session access altogether.

## 4. Reading, Adding, Updating, and Removing Attributes

HttpSession works as a key-value store bound to a session:

| Operation | API | Result |
|---|---|---|
| Read attribute | getAttribute(name) | Value, or null if absent |
| Set/update | setAttribute(name, value) | Binds a value to the attribute name |
| Remove attribute | removeAttribute(name) | Removes a value from the session |
| List names | getAttributeNames() | Enumeration of existing names |
| Destroy entire session | invalidate() | Invalidates the current session |

Example:

```java
HttpSession session = request.getSession();

session.setAttribute("userId", "user-42");
session.setAttribute("cartId", "cart-815");

String userId = (String) session.getAttribute("userId");

session.removeAttribute("cartId");
```

Attribute names should be stable, meaningful, and avoid collisions across parts of the application. Constants can be used to reduce typos:

```java
public final class SessionAttributes {
    public static final String USER_ID = "userId";
    public static final String CART_ID = "cartId";

    private SessionAttributes() {
    }
}
```

In the Servlet API, calling setAttribute(name, null) has the same effect as removing the attribute; using removeAttribute generally makes the intent clearer. getAttribute returns Object, so you need to check types when reading, especially if session data is created by multiple versions of the application.

You should not treat the session as an arbitrary cache. Only store small data needed to restore request context. For large business data or data that needs querying, store it in a business repository and keep only the reference key in the session.

## 5. Choosing Data Types for Attributes

When using Redis or JDBC, session attributes must be converted into a form that can be stored and read back. The serialization capability of each repository depends on the serializer configuration. An object might work in the memory of one JVM yet fail to be written or deserialized properly on another instance.

Prefer:

- Strings, numbers, booleans, enums, and simple value types.
- Small DTOs with a stable, versioned structure.
- Reference IDs pointing to business data stored in a database or dedicated service.

Avoid storing:

- JPA entities still attached to a persistence context or containing lazy relationships.
- HttpServletRequest, HttpServletResponse, streams, sockets, connections, or objects tied to a single process's resources.
- Large objects, blobs, data that can be easily reloaded, or copies of an entire shopping cart.
- Confidential information that is not needed for subsequent requests.

Example of a simple DTO:

```java
public record UserContext(String userId, String displayName, String locale)
        implements java.io.Serializable {
}

session.setAttribute("userContext",
        new UserContext("user-42", "An", "vi"));
```

The record snippet requires a Java version that supports records; on older Java versions, a regular class can be used. Implementing Serializable may be necessary for the default Java serializer, though it is not a universal requirement for every serializer. Check the actual serializer of your repository and keep data structures compatible across running instances.

Another consideration is mutating a stored object in place. For example, retrieving a List from the session and adding an element to it may not be detected by the repository as an attribute change in every save mode. A safer, more predictable approach is to create a new value and call setAttribute again:

```java
List<String> oldItems =
        (List<String>) session.getAttribute("recentItems");
List<String> newItems = new ArrayList<>(
        oldItems == null ? List.of() : oldItems);
newItems.add("item-17");
session.setAttribute("recentItems", newItems);
```

This example requires importing List and ArrayList. In real systems, limit the list size and avoid turning the session into an unbounded history store.

## 6. Session IDs and How Browsers Send Identifiers

Spring Session uses HttpSessionIdResolver to decouple how session IDs are transmitted from the repository. The resolver reads the ID from the request and decides how to issue or clear the identifier in the response.

Common options:

| Resolver | Transport | Use Case |
|---|---|---|
| CookieHttpSessionIdResolver | Cookie | Browser-based web applications |
| HeaderHttpSessionIdResolver | HTTP header | Certain API clients that manage headers themselves |
| Custom resolver | Per system convention | Specialized integrations that have been security-reviewed |

Cookies are the common choice for web applications. You can customize the serializer to configure the cookie name and security attributes:

```java
@Bean
public CookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("SESSION");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    return serializer;
}
```

HttpOnly prevents JavaScript from reading the cookie directly; Secure requires HTTPS; SameSite controls cookie sending in cross-site contexts. Configuring SameSite=None typically requires Secure and must go along with proper CSRF design. Domain and Path attributes must match the application scope. In HTTP development environments, Secure cookies may not be sent as expected; configure this per environment instead of disabling protection in production.

Do not pass session IDs in URLs. URLs can appear in browser history, server logs, referrer headers, and analytics systems. With header resolvers, protect tokens over HTTPS, avoid logging sensitive headers, and design CORS/CSRF according to the client model.

## 7. Changing the Session ID and Preventing Session Fixation

The session ID should be rotated at authentication boundaries to prevent an attacker from preparing an ID beforehand and tricking a user into logging in with that same session. In Servlet 3.1 and later, HttpServletRequest.changeSessionId() changes the current session's ID while preserving session data:

```java
@PostMapping("/login/success")
public void afterLogin(HttpServletRequest request) {
    // Illustrates the Servlet operation only; in a Spring Security application,
    // use the framework's session-fixation protection mechanism.
    request.changeSessionId();
}
```

In Spring Security applications, session fixation protection is usually already configured in the authentication flow. Check your current configuration before calling an ID-change operation yourself to avoid duplicate handling or breaking the login flow.

Changing the ID and destroying a session are two different operations. Changing the ID keeps the current session under a new identifier; invalidate() invalidates the current session and makes its attributes unusable. On logout, you usually need to invalidate the session and clear the cookie on the client side. On login, ensure the pre-authentication ID cannot continue to be used as the authenticated session's ID.

## 8. Creation, Access, and Expiration Times

HttpSession provides timestamps and timeout configuration:

| Servlet API | Meaning |
|---|---|
| getCreationTime() | Time the session was created, in milliseconds since epoch |
| getLastAccessedTime() | Most recent recorded access time |
| getMaxInactiveInterval() | Maximum inactivity interval, in seconds |
| setMaxInactiveInterval(seconds) | Sets the timeout for the current session |
| isNew() | Indicates whether the client has joined the session according to Servlet state |

A session timeout is an inactivity duration, not an absolute lifetime. When requests continue using the session, the last accessed time is updated according to the processing lifecycle. A session with a 20-minute timeout can stay alive for days if used continuously.

Set a default timeout for sessions or adjust it per business needs:

```java
HttpSession session = request.getSession();

// 20 minutes, because the Servlet API uses seconds.
session.setMaxInactiveInterval(20 * 60);
```

A value of 0 or negative in the Servlet API indicates that the session does not expire due to inactivity. Think carefully before using this because data may persist longer than expected and consume resources. Default policies are usually configured at the application level; setMaxInactiveInterval sets the policy for a specific session.

If business requirements demand an absolute limit, such as forcing re-login after 12 hours even if the user is active, an inactivity timeout alone is not enough. You can store the authentication or session creation timestamp in a dedicated attribute and check elapsed time at the security layer.

## 9. Expiration in the Spring Session Abstraction

The org.springframework.session.Session interface represents session information independently of Servlets. In modern Spring Session versions, timestamps are represented with Instant, and the maximum inactive interval is represented with Duration. Conceptual operations include:

- Getting the ID and session creation time.
- Getting/updating the last accessed time.
- Reading or changing the max inactive interval.
- Checking whether the session has expired.
- Reading, writing, listing, and removing attributes.

The Servlet API expresses timeout in seconds, whereas the Spring Session abstraction can use Duration. When bridging between the two layers, Spring Session performs the appropriate mapping. If writing code directly against Session, check the API of the exact dependency version you are using because time data types changed across Spring Session generations.

Logically, a session expires when the current time exceeds the last accessed timestamp plus the max inactive interval. When a repository detects an expired session, findById should not return it as a valid session. Physical deletion of stale data may happen through each store's own mechanism.

## 10. SessionRepository and Basic Operations

SessionRepository<S extends Session> is the central contract for working with abstracted sessions. Its main operations:

| Method | Purpose |
|---|---|
| createSession() | Creates a new session with an initial ID and timeout |
| save(session) | Persists the session or its changes |
| findById(id) | Finds a session by identifier; may return null if absent or expired |
| deleteById(id) | Deletes a session by identifier |

The following example illustrates using the repository in an infrastructure task. Repository initialization is omitted because it depends on the store and application configuration:

```java
// S is an implementation of org.springframework.session.Session.
S session = repository.createSession();
session.setAttribute("userId", "user-42");
repository.save(session);

String sessionId = session.getId();
S loaded = repository.findById(sessionId);

if (loaded != null) {
    Object userId = loaded.getAttribute("userId");
}

repository.deleteById(sessionId);
```

This is a conceptual example of the generic contract; S is the repository's concrete type and the repository variable is supplied by application configuration. In a typical Servlet application, SessionRepositoryFilter calls the repository during request processing, so controllers do not need to manually create and save a Session for every request.

save should not be mistaken for a business transaction spanning an entire request. It persists session state according to the repository's and filter's policy. Saving a session does not automatically guarantee atomicity for concurrent updates across multiple attributes or across other business data.

## 11. Repository Types and How to Choose

Spring Session provides multiple implementations. Repositories differ in where they store data, query capabilities, and how they manage expiration:

| Repository | Storage Location | Typical Use Case |
|---|---|---|
| MapSessionRepository | In-process memory Map | Testing, demos, or simple applications |
| RedisIndexedSessionRepository | Redis | Multi-instance applications needing fast access and shared sessions |
| JdbcIndexedSessionRepository | Relational database | Systems that already have a database and want to store sessions there |

MapSessionRepository is not a shared store across JVMs. If each instance creates its own map, sessions remain fragmented just like local sessions. Do not use an in-memory repository as a production solution for a multi-instance cluster without an external sharing mechanism.

Redis generally fits high session read/write loads and can leverage key TTLs. JDBC leverages existing relational infrastructure, though you must watch query load, indexing, and expired record cleanup. The choice should be based on traffic, session size, latency requirements, operational capabilities, and system availability requirements.

## 12. Looking Up Sessions by User

The basic SessionRepository looks up sessions by session ID. Some applications need to find all sessions belonging to a user, for example to display signed-in devices or revoke other sessions. Spring Session provides the FindByIndexNameSessionRepository abstraction to extend lookup capabilities via indexes.

One predefined index is PRINCIPAL_NAME_INDEX_NAME. When the repository and security integration are configured to index the principal, you can look up sessions by username:

```java
Map<String, ? extends Session> sessions =
    repository.findByIndexNameAndIndexValue(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        "user-42"
    );
```

The example above assumes the repository is a configured FindByIndexNameSessionRepository and the principal index is recorded. Not every SessionRepository supports this query. Indexing capability and principal synchronization depend on the implementation and Spring Security integration.

To sign a user out of a specific device, the application can identify the session to revoke and delete it through the repository or Spring Security's session management mechanism. Verify the caller's authorization and avoid letting a session-lookup endpoint become a way to read another user's login information.

## 13. TTL in Redis and Expiration Time in JDBC

The logical expiration of a session is determined by the last accessed time and the max inactive interval. Each repository implements storage and data cleanup in its own way.

**With Redis:** session data can be assigned a TTL so Redis expires keys automatically. Spring Session may also use keys or metadata to support expiration event handling and lookups. Effective TTLs may be set so that cleanup and event publishing work properly, so do not assume every related key has the exact same TTL value. Configure Redis notifications according to the documentation of your Spring Session version if the application relies on expiration events.

**With JDBC:** the repository stores the expiration timestamp in the session record. On query, an expired session is treated as invalid; the physical record may be cleaned up by a cleanup job. Consequently, the time the application stops accepting the session and the time the row disappears from the table may differ.

Two concepts to distinguish:

- **Logical expiration:** the session is no longer accepted when the application looks it up.
- **Physical deletion:** stale data is removed from Redis or the database to free resources.

If you see expired records still sitting in a table or auxiliary keys still present, check the repository's cleanup mechanism and event configuration before concluding that a user can still use that session.

## 14. Concurrent Session Updates and Consistency

Multiple requests from the same browser can run concurrently. For example, a user opens two tabs and both update the cart attribute. Two requests may read the same initial state, produce two different updated versions, and save nearly simultaneously. The result can be the later update overwriting the earlier one.

Spring Session provides a shared store so instances read the same session; that does not turn attribute operations into a distributed-locked transaction. Nor does the repository replace business database transactions.

For data requiring consistency such as balances, inventory counts, redeemed coupon codes, or orders, store and update it in business services/repositories with appropriate transactions, optimistic locking, or atomic operations. The session should only hold IDs or UI state as needed.

When you must update session attributes concurrently, define clear merge or overwrite rules and test against a real repository. Testing two requests against a single mock session is not enough to prove Redis/JDBC behavior across multiple instances.

## 15. Logout and Session Revocation

Logout must handle both server-side data and the client-side identifier trace. In Servlets, you can retrieve the current session without creating a new one and invalidate it:

```java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
```

With Spring Session, invalidation is translated by the filter into deleting the session in the repository. The resolver can issue an expired cookie so the browser stops sending the old ID. If you only clear the cookie without deleting the session on the server, a leaked copy of the ID can still be used until the session expires.

In Spring Security applications, use the standard logout flow and configure session cookie deletion accordingly. If offering a sign-out-all-devices feature, look up sessions by the principal index when supported, verify ownership, and delete the selected sessions. Handle cases where the repository is temporarily unreachable; never report logout as complete if server-side revocation failed.

## 16. Testing the API and Repositories

Testing should verify both API behavior and persistence through the repository:

1. **Session creation:** the first request needing a session creates an ID and the response issues a cookie.
2. **Reading attributes:** subsequent requests carrying the cookie read back the stored value.
3. **Updating and removing attributes:** new values are visible in subsequent requests; removed attributes no longer appear.
4. **No unintended session creation:** requests using getSession(false) do not generate new sessions.
5. **Timeout:** a session inactive past its timeout is no longer returned as valid.
6. **ID rotation:** after authentication, a new ID is used and the old ID no longer represents the authenticated session.
7. **Logout:** the session is invalidated and subsequent requests with the old cookie cannot restore the session.
8. **Multiple instances:** create a session on instance A, then read with the same cookie on instance B and verify identical data.
9. **Concurrency:** execute two requests updating the same attribute, then verify the outcome according to the chosen conflict policy.

MockHttpSession is useful for controller unit tests and checking Servlet logic. To confirm Redis or JDBC works, write integration tests with the corresponding repository. You should also test cookies, TTLs, serializers, principal indexes, and behavior when the store loses connectivity.

## 17. Session Design Checklist

- Use getSession(false) when you only need to read an existing session.
- Use consistent attribute names and store small, stable DTOs.
- Do not place unnecessary sensitive data or process-resource-bound objects in the session.
- Set an appropriate inactivity timeout; add a separate check if there is an absolute session age limit.
- Protect cookies with HTTPS, HttpOnly, Secure, and an appropriate SameSite setting.
- Rotate the session ID at authentication boundaries and invalidate the session on logout.
- Separate namespaces by application/environment and ensure all instances use the same repository.
- Monitor connection errors, session counts, storage size, and cleanup activity.
- Test timeouts, revocation, serialization, concurrent requests, and instance failover.

Good session management requires controlling identifiers, attributes, and lifetimes together. Spring Session preserves the familiar Servlet API for web applications, provides the Session and SessionRepository abstractions at the storage layer, and maps that data to Redis or JDBC. When session data is designed to be compact, has clear timeouts, and is tested across multiple instances, an application can maintain user context without depending on the memory of a specific server.
