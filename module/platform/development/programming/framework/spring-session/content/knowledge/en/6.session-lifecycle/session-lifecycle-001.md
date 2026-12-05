# Creating a New Session, Using an Existing Session, and Session Start Conditions

HTTP is a stateless protocol between requests. When a Spring application needs to remember a logged-in user, a shopping cart, or an ongoing workflow, it can use an HTTP session. A session provides a server-side data area identified by a session ID; the browser sends that ID in subsequent requests so the server can look up the data again.

Spring Session replaces the servlet container's in-memory session storage with a repository that can be backed by Redis or JDBC. The Servlet API used by the application remains familiar: HttpServletRequest.getSession(), HttpSession.getAttribute(), setAttribute(), and invalidate(). Therefore, it is important to clearly understand when a session is created, how a request finds an existing session, and what happens when the ID is no longer valid.

## 1. When Does a Session Start?

A session does not necessarily need to be created as soon as a user opens the home page. A session only needs to be created when the application or a component in the request processing chain needs to store state for subsequent requests. For example:

- A user adds a product to the shopping cart and the application needs to retain the cart ID.
- A user logs in and the application needs to associate subsequent requests with the authenticated identity.
- The application starts a multi-step workflow that needs to store temporary data between steps.
- A security feature or framework needs to store server-side state information.

Conversely, a request that reads public content without needing user state can be processed without creating a session. This helps reduce the number of sessions stored, reduce unnecessary cookies, and reduce load on Redis or the database.

With the Servlet API, calling request.getSession() or request.getSession(true) requests the current session; if no valid session exists yet, a new session is created. Calling request.getSession(false) only looks up an existing session and returns null if none is found. This is the most important difference when writing controllers, filters, or interceptors.

| Call | Looks up existing session? | Creates new session if absent? |
| --- | --- | --- |
| request.getSession() | Yes | Yes |
| request.getSession(true) | Yes | Yes |
| request.getSession(false) | Yes | No |

If you only want to check whether a user already has a session, use getSession(false). Calling getSession() on every request just to check state can accidentally create a session even for unauthenticated users.

## 2. How Does Spring Session Participate in the Lifecycle?

In a Servlet application integrated with Spring Session, SessionRepositoryFilter wraps the request and response. This filter provides an HttpSession managed by Spring Session. When the application requests a session, the filter works with the configured SessionRepository to find or create the session.

The repository is responsible for storing the session. With Redis, data is stored in Redis; with JDBC, data is stored in the database's session tables. Multiple instances of the application can use the same repository to access the same session.

High-level flow:

~~~mermaid
flowchart TD
    A["Browser sends HTTP request"] --> B["Cookie carries session ID (if present)"]
    B --> C["SessionRepositoryFilter"]
    C --> D{"Repository finds valid session?"}
    D -->|Yes| E["Use existing session"]
    D -->|No| F{"Application requests session creation?"}
    F -->|No| G["Continue request without session"]
    F -->|Yes| H["Create new session"]
    E --> I["Controller / Service reads or updates"]
    H --> I
    G --> J["Generate response"]
    I --> J
    J --> K["Save changes and send cookie when needed"]
~~~

When the request ends or the response is committed, Spring Session saves changes according to the configured repository and flush mode. If a new session is created, the browser needs to receive a cookie containing the new ID to identify the session in subsequent requests. The cookie is usually sent in the Set-Cookie header; the cookie name depends on the CookieSerializer configuration and Spring Session defaults.

Using a shared repository does not make sessions appear automatically. The application must still request session creation or use a feature that requires creating a session. The repository only provides the place to store and retrieve that state.

## 3. Intentionally Creating a New Session

The following example illustrates creating a session when a user performs the action of adding a product to the shopping cart. A request to read the cart only checks the existing session; a write request creates a session if one does not exist yet.

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CartController {

    @GetMapping("/cart")
    Map<String, Object> readCart(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return Map.of("hasSession", false, "items", 0);
        }

        Integer items = (Integer) session.getAttribute("cartItems");
        return Map.of(
            "hasSession", true,
            "items", items == null ? 0 : items
        );
    }

    @PostMapping("/cart/items")
    Map<String, Integer> addItem(HttpServletRequest request) {
        HttpSession session = request.getSession();
        Integer items = (Integer) session.getAttribute("cartItems");
        int nextValue = (items == null ? 0 : items) + 1;
        session.setAttribute("cartItems", nextValue);
        return Map.of("items", nextValue);
    }
}
~~~

When a user calls GET /cart for the first time without a session, the controller returns an empty cart and does not request session creation. When the user calls POST /cart/items, getSession() creates a session if needed, and then the cartItems attribute is stored. The browser receives the cookie in the response and sends that cookie in the next request.

This is a simple example to illustrate the lifecycle. In a real application, product quantities, inventory, and orders usually must be stored in the business database. The session should hold reference IDs or small temporary state, rather than becoming the sole storage location for transactional data.

## 4. Using an Existing Session

In a subsequent request, the browser sends the session ID cookie. Spring Session uses that ID to look up the session in the repository. If the session still exists and has not expired, the application can read or update attributes:

~~~java
HttpSession session = request.getSession(false);

if (session != null) {
    Object userId = session.getAttribute("userId");
    Object cartId = session.getAttribute("cartId");
    // Use existing values according to business logic.
}
~~~

A session can hold multiple attributes. Use stable attribute names and data types that are easy to serialize. Do not store overly large objects or objects that depend on the internal state of a single instance, because a session may be read by another instance or by a different version of the application during a rolling deployment.

When updating an attribute, use setAttribute(). When an attribute is no longer needed, use removeAttribute(). When the entire session is no longer valid, use invalidate(). Avoid keeping multiple copies of business data in the session if they can be modified elsewhere and become stale.

### Distinguishing Between Non-Existent and Invalid Sessions

The Servlet API provides several methods to check whether a request carries a session ID and whether that ID is still valid:

~~~java
String requestedId = request.getRequestedSessionId();
boolean suppliedId = requestedId != null;
boolean fromCookie = request.isRequestedSessionIdFromCookie();
boolean validId = request.isRequestedSessionIdValid();
HttpSession session = request.getSession(false);
~~~

- getRequestedSessionId() returns the ID sent by the client in the request, if present.
- isRequestedSessionIdFromCookie() indicates whether the ID was obtained from a cookie.
- isRequestedSessionIdValid() indicates whether the submitted ID is accepted as valid by the container or session management layer.
- getSession(false) returns the existing session if found; otherwise, it returns null.

Do not rely solely on the presence of a cookie to conclude that the user has a valid session. The cookie may contain an old ID, a deleted ID, an expired ID, or an ID that is no longer recognized by the repository.

## 5. What Happens When the Session ID Is Not Found?

Having a cookie does not mean the session data still exists on the server. The repository may not find the ID because:

- The session has expired due to exceeding the inactivity timeout.
- The user has logged out and the session was invalidated.
- The session was deleted by an administrative task or data cleanup policy.
- The Redis store or database lost data due to an incident or operational action.
- The browser sent an old cookie after the session ID was changed.
- The cookie belongs to a different environment, domain, or application.

If the application calls getSession(false), the result is null when there is no active session. The application can require logging in again, display an empty-cart state, or initiate a new business flow. If the application calls getSession(), the Servlet API may create a new session and issue a new ID.

Do not automatically create a new session for every request carrying an invalid ID without considering business logic. For example, an endpoint requiring an authenticated user should return an unauthenticated result or let Spring Security handle it, rather than creating an empty session and treating the user as having a valid state.

## 6. Cookies and Session Identification

The session ID is usually transmitted via a cookie. When creating a session, Spring Session can send a cookie in the response. The browser stores the cookie and automatically sends it back in requests that match the domain, path, expiration, and SameSite policy.

The cookie only carries the identifier; it should not contain all user data or business data of the session. The repository holds the actual data on the server side. Several important configurations:

- HttpOnly: prevents ordinary JavaScript from reading the cookie.
- Secure: sends the cookie only over HTTPS.
- SameSite: controls cookies in cross-site requests; choose Lax, Strict, or None depending on the navigation and authentication flow.
- Path and Domain: determine the scope within which the cookie is sent.

Example of configuring CookieSerializer:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("SESSION");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
~~~

Only enable Secure when the application is accessed over HTTPS. If running locally over HTTP, configure it separately for the development environment. In production, use HTTPS and do not put the session ID in the URL. URL rewriting can expose the ID in browser history, access logs, referrers, or shared links.

## 7. Session Expiration and Access Activity

Sessions usually have an inactivity timeout (idle timeout). When this period elapses without refreshing activity according to the repository policy, the session expires and is no longer considered valid. Spring Boot can configure a global timeout:

~~~yaml
spring:
  session:
    timeout: 30m
~~~

You can set the timeout for a specific session using the Servlet API:

~~~java
HttpSession session = request.getSession();
session.setMaxInactiveInterval(30 * 60);
~~~

setMaxInactiveInterval() accepts a number of seconds. A negative value means the session does not expire by idle timeout; do not use this arbitrarily as it can retain session data indefinitely. The repository TTL needs to be configured consistently with the application's expiration policy.

Idle timeout is different from absolute lifetime. A session can continue to exist if it is frequently used, even if it was created a long time ago. If business requirements demand re-authentication after an absolute period of time, the application needs to store the authentication timestamp or creation timestamp appropriately and check it separately; do not confuse idle timeout with the maximum age limit of a session.

Not every request necessarily has to create a session. A request might only read public resources and not access HttpSession. When you need to check if a session exists without creating a new one, use getSession(false). When you need to create a session, call getSession() at the business point where state needs to be saved. Accessing the session and saving attributes must be considered carefully because it can refresh the idle timeout or generate read/write operations to the repository.

## 8. Sessions in Login and Logout Flows

Login is usually a critical point in the session lifecycle. After successful authentication, the application or Spring Security associates the user's identity with the session. To prevent session fixation, the session ID needs to be changed or the old session migrated according to the framework's security strategy. Do not write a custom authentication flow that keeps the same old session ID without understanding the active session fixation policy.

When using Spring Security, configure session management and session fixation protection in the security filter chain. The default strategy may vary depending on the Servlet/Spring Security version and application configuration; check the behavior of the version in use. Login, logout, and authenticated requests should be tested with actual cookies.

Upon logout, the session must be invalidated on the server side. You can call session.invalidate() in a Servlet application or let Spring Security handle it via the configured logout flow. After invalidation, the old cookie may still remain in the browser until deleted or replaced, but that ID no longer represents a valid session. Deleting the cookie in the response helps the browser stop sending the old ID; the name, path, and domain when deleting must match the created cookie.

## 9. Common Issues When Creating and Using Sessions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Every request gets a new session ID | Application code creates a session but the cookie is not saved or sent back | Check Set-Cookie, domain, path, Secure, SameSite, and HTTPS proxy |
| Sessions are created on public pages | A filter/controller calls getSession() just to check | Use getSession(false) when only reading or checking |
| Cookie exists but application treats user as logged out | ID expired, invalidated, or not found in repository | Check TTL, session store, namespace, and logout flow |
| One instance sees the session, another does not | Instances do not use the same repository or have inconsistent configuration | Check endpoint, namespace, database/schema, and credentials |
| Session is lost after login | Cookie configuration, session fixation, or proxy alters the cookie | Check ID before/after login and cookie policy |
| Session count grows abnormally | Sessions are created in requests that do not need state | Find getSession() calls in filters, interceptors, and controllers |

A hard-to-spot cause is a filter or interceptor creating a session before the controller runs. When investigating, check the entire Servlet filter chain, Spring Security configuration, and state-storing features. Filter ordering also matters: SessionRepositoryFilter must run before any component that needs HttpSession, so that component receives the session managed by Spring Session.

## 10. Testing Session Creation and Usage

Good tests need to distinguish three scenarios: a request without a cookie, a request with a valid session cookie, and a request with an old or invalid cookie.

Example using curl to test the flow:

~~~bash
# First request reading the cart does not create a session if the controller uses getSession(false).
curl -i http://localhost:8080/cart

# Add item: application creates a session and response may contain Set-Cookie.
curl -i -c session.cookie -b session.cookie -X POST http://localhost:8080/cart/items

# Read again with the same cookie jar to use the newly created session.
curl -i -b session.cookie http://localhost:8080/cart

# Send request without cookie to check new client state.
curl -i http://localhost:8080/cart
~~~

The cookie jar preserves cookies across requests. When inspecting the output, check the Set-Cookie header on the response that creates the session and the Cookie header on the next request. Do not share the cookie jar file because it contains a session ID that can be used to access the session.

Integration tests should cover the following cases:

1. A request without a cookie that only reads public data does not create a session.
2. A request performing a stateful action creates a session and returns a cookie.
3. A subsequent request using the valid cookie reads the stored attribute.
4. A request using an expired or invalidated ID is handled as an invalid session.
5. Logout invalidates the session; the old cookie can no longer access protected data.
6. Two instances sharing the same repository can read a session created by the other instance.
7. The session expires according to the configured timeout.

In automated tests, use a cookie jar or MockHttpSession depending on the test type. MockHttpSession is useful for unit testing controllers, but it does not prove that Redis/JDBC or real cookies work across multiple instances. To verify Spring Session, integration tests with a real repository or appropriate test containers are needed.

## 11. Design Principles

- Only create a session when business logic needs to retain state across multiple requests.
- Use getSession(false) to check or read an optional session without creating a new one.
- Create the session at the starting point of a business flow that needs to store state.
- Only store small, necessary data that can be serialized stably.
- Configure secure cookies and use HTTPS in production.
- Set an appropriate idle timeout; if an absolute lifetime is needed, implement a separate policy.
- Let Spring Security manage sessions during authentication flows and session fixation when the application uses Spring Security.
- Invalidate the session on logout or when business logic requires ending the session.
- Test new sessions, existing sessions, expired sessions, and sessions shared across instances.

Creating a session is a processing-flow decision, not a mandatory consequence of every HTTP request. When the application clearly distinguishes checking an existing session from requesting a new session, the session lifecycle becomes much more predictable. Spring Session handles mapping the ID to the repository and sharing data across instances, while the application decides when to start, use, and end user state.
