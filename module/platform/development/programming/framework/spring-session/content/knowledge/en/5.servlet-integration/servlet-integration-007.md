# Loading a Session from an Identifier Sent in the Request

## Lesson Objectives

In a Servlet application using Spring Session, each request needs to provide a way for the server to identify the corresponding working session. This information is usually sent via a cookie, though some API clients may send the Session ID via an HTTP header. The component responsible for choosing how to read and return the Session ID is called a session ID resolver.

After this lesson, you will be able to:

- Describe how Spring Session locates a Session ID in an HTTP request.
- Understand the roles of `SessionRepositoryFilter` and `HttpSessionIdResolver`.
- Distinguish between passing the Session ID via cookies and via headers.
- Configure `CookieHttpSessionIdResolver`, `HeaderHttpSessionIdResolver`, and cookie serializers.
- Understand what happens when a request has no ID, an invalid ID, or an expired session.
- Design secure Session ID transport for browsers, mobile apps, and API clients.
- Test loading, resuming, rotating IDs, and ending sessions across multiple requests.

## 1. Why Does a Request Need to Send a Session ID?

HTTP treats each request independently. When an application needs to preserve state across multiple requests, the server must have a way to determine which session the current request belongs to.

For example, a user adds an item to a cart and then opens the cart page. The add-to-cart request creates or updates session data. The read-cart request must carry an identifier so the server can look up that exact data again.

In a server-side session model, the browser typically sends only an identifier string, while the session data is stored in a repository such as Redis or JDBC.

~~~text
Request 1                              Request 2
POST /cart/items                       GET /cart
Cookie: SESSION=opaque-id              Cookie: SESSION=opaque-id
       |                                      |
       v                                      v
Spring Session                         Spring Session
       |                                      |
       +--------------+  +--------------------+
                      v  v
                Session Repository
                 SESSION -> data
~~~

The Session ID is a lookup key, not the session data itself. The server receives the ID, queries the repository, and restores the corresponding context before passing the request to the controller.

If a request has no Session ID, the application can still handle stateless endpoints. Only when application code or a framework asks to create a session is a new session created. If a request sends a non-existent ID or an expired session, the server must not treat that ID as proof of a valid session.

## 2. Session Loading Flow in Spring Session Servlet

Spring Session integrates with Servlet through `SessionRepositoryFilter`. This filter wraps the request and response so application components continue using Servlet APIs such as `HttpSession`, while reading and saving sessions are delegated to `SessionRepository`.

High-level flow:

1. The browser or client sends a request with a cookie or header containing the Session ID.
2. `SessionRepositoryFilter` calls `HttpSessionIdResolver` to extract one or more candidate IDs from the request.
3. The filter asks the repository to find the session corresponding to each ID.
4. If found, the session is attached to the request wrapper so the application can access it via `request.getSession(false)` or `request.getSession()`.
5. If no session is found, `getSession(false)` returns `null`. If the application calls `getSession()`, a new session may be created.
6. When a new session is created, the resolver writes the Session ID to the response via a cookie or header.
7. When a session is invalidated, the resolver can issue a directive to remove the identifier on the client.

Sequence diagram:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as SessionRepositoryFilter
    participant I as HttpSessionIdResolver
    participant R as SessionRepository
    participant A as Servlet Application

    C->>F: HTTP request + cookie/header
    F->>I: resolveSessionIds(request)
    I-->>F: List of Session IDs
    F->>R: findById(id)
    R-->>F: Session or not found
    F->>A: Wrapped request / HttpSession
    A->>A: Read or update attributes
    A-->>F: Finish processing
    F->>R: Save or delete session
    F->>I: setSessionId / expireSession
    I-->>C: Cookie or response header
~~~

API names in the diagram describe the main responsibilities of each component. Exact save timing depends on the repository and Spring Session's flush/save configuration.

### Two Common Servlet Access Cases

`request.getSession(false)` only returns an existing session; if the request carries no valid ID or the repository cannot find the session, the result is `null`. This is useful when you only want to check for a session without creating a new one.

`request.getSession()` returns an existing session or creates a new session if none exists. If an endpoint calls this method on every request, even endpoints that need no state, the application may create many unnecessary sessions and issue extra cookies.

Example:

~~~java
@GetMapping("/profile/session-status")
public String sessionStatus(HttpServletRequest request) {
    HttpSession session = request.getSession(false);

    if (session == null) {
        return "No active session";
    }

    return "Session is available";
}
~~~

The endpoint above does not create a new session merely to check status. This is an appropriate choice for an endpoint that only needs to observe an existing session, depending on application policy.

## 3. What Is HttpSessionIdResolver?

`HttpSessionIdResolver` is the abstraction that defines how to read Session IDs from a request and how to send or remove IDs in a response.

The core operations include:

| Method | Responsibility |
|---|---|
| `resolveSessionIds(request)` | Reads the list of Session IDs from the request |
| `setSessionId(request, response, sessionId)` | Sends the session identifier back to the client when needed |
| `expireSession(request, response)` | Instructs the client to remove the session identifier |

Thanks to this abstraction, business logic does not need to parse headers or cookies manually. The application keeps using `HttpSession`, while the resolver handles exchanging the identifier.

Spring Session provides common implementations:

- `CookieHttpSessionIdResolver`: reads the ID from a cookie and sends the ID via a cookie in the response.
- `HeaderHttpSessionIdResolver`: reads the ID from an HTTP header and sends the ID in a response header.
- Custom resolver: used when a client protocol has specialized requirements and there is a clear reason to change the default mechanism.

In a typical Servlet setup, Spring Session uses the cookie resolver by default. The default cookie is usually named `SESSION`, which can be changed via a cookie serializer. Default Servlet container cookie names such as `JSESSIONID` should not be assumed to be Spring Session's cookie name.

### The Resolver Is Not the Repository

These two components have distinct responsibilities:

- The resolver knows **where the client sends the ID** and **how the response returns the ID**.
- The repository knows **which session data corresponds to an ID** and how to read/write that data in Redis, JDBC, or another store.

For example, replacing a cookie resolver with a header resolver does not move session data from Redis to JDBC. The repository stays the same; only the transport mechanism for the Session ID changes.

## 4. Loading Sessions from Cookies

Cookies are the common choice for browsers. The server sends a `Set-Cookie` header, and the browser stores the cookie and automatically sends it back on requests matching the domain, path, expiration, and security policy.

Example response when creating a session:

~~~http
HTTP/1.1 200 OK
Set-Cookie: SESSION=opaque-session-id; Path=/; HttpOnly; Secure; SameSite=Lax
~~~

Subsequent request sending the cookie back:

~~~http
GET /cart HTTP/1.1
Host: shop.example
Cookie: SESSION=opaque-session-id
~~~

Spring Session reads the cookie through `CookieHttpSessionIdResolver`, then uses the ID to look up the session in the repository.

Cookies have the advantage that the browser automatically manages resending the identifier. Web applications do not need to attach the Session ID to every request with JavaScript. However, because browsers automatically send cookies, applications must account for CSRF and cookie attributes.

### Configuring the Cookie Serializer

`CookieHttpSessionIdResolver` uses a `CookieSerializer` to determine cookie details. You can customize it using `DefaultCookieSerializer`.

Configuration example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
public class SessionCookieConfig {

    @Bean
    public CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer =
                new DefaultCookieSerializer();

        serializer.setCookieName("SESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");

        return serializer;
    }
}
~~~

Options to consider:

| Attribute | Meaning and decision |
|---|---|
| Cookie name | Name of the cookie holding the Session ID; pick a stable name and avoid colliding with other cookies |
| Path | Path scope for which the browser sends the cookie |
| Domain | Host scope; only set a broad domain when sharing across subdomains is truly required |
| HttpOnly | Prevents JavaScript from reading the cookie via standard cookie APIs |
| Secure | Sends the cookie only over HTTPS |
| SameSite | Controls cookie sending in cross-site contexts |
| Max-Age | How long the browser retains the cookie; independent of server-side TTL |

The example above enables `Secure`, which fits HTTPS production environments. In a local HTTP-only environment, a Secure cookie may not be sent as expected. Use separate configuration profiles for local and production, while ensuring production always uses HTTPS.

Do not set `Domain` to a parent domain broader than necessary. An overly broad cookie expands the scope of subdomains that can receive the session identifier.

### Cookie Expiration and Session Timeout Are Different

A cookie's `Max-Age` or `Expires` controls how long the browser keeps the cookie. Session timeout controls how long the repository keeps session data, or how much inactivity passes before the session expires.

These two lifetimes can diverge:

- Cookie still exists, but the session expired in Redis/JDBC: the client sends the old ID, and the repository finds no session.
- Session still exists in the repository, but the cookie was removed from the browser: the browser no longer has the ID to access that session.
- Browser closes and deletes a session cookie: server-side data may persist until TTL or cleanup removes it.

Therefore, do not use a cookie's Max-Age as a substitute for server-side timeout policies.

## 5. Loading Sessions from HTTP Headers

Some non-browser clients, such as mobile applications or integrated devices, prefer managing Session IDs themselves. In such cases, the ID can be passed via an HTTP header.

`HeaderHttpSessionIdResolver` is the header-based implementation. Spring Session provides common factory methods:

- `HeaderHttpSessionIdResolver.xAuthToken()`: uses the `X-Auth-Token` header.
- `HeaderHttpSessionIdResolver.bearerAuth()`: uses the `Authorization` header with Bearer format.

Example choosing `X-Auth-Token`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.HeaderHttpSessionIdResolver;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
public class SessionIdResolverConfig {

    @Bean
    public HttpSessionIdResolver httpSessionIdResolver() {
        return HeaderHttpSessionIdResolver.xAuthToken();
    }
}
~~~

Client sends a request:

~~~http
GET /api/cart HTTP/1.1
Host: api.example
X-Auth-Token: opaque-session-id
~~~

When a new session needs to be created, the resolver can return the Session ID in the corresponding response header. The client must read the response header, store the ID securely, and send it back on the next request.

If using the Bearer resolver, the request looks like:

~~~http
GET /api/cart HTTP/1.1
Host: api.example
Authorization: Bearer opaque-session-id
~~~

Be clear on what this means: with this resolver, the Bearer string is being used as Spring Session's Session ID. It does not automatically become an OAuth access token or a JWT. The application must distinguish session IDs from authentication tokens issued by another system.

### When to Choose a Header Resolver?

A header resolver suits clients that actively manage requests, such as:

- Mobile apps storing the Session ID in the OS secure storage.
- Service-to-service clients with their own credential management mechanism.
- API clients required by an API contract to send session identifiers in headers.

A header resolver does not authenticate the user by itself. Finding a session only indicates that the repository holds corresponding session data; authorization and permission checks must still be performed in the application's security layer.

### Cookie Resolver and Header Resolver Are Two Protocol Choices

An application should clearly define how clients send Session IDs. If accepting multiple ID sources, define precedence rules and handle requests sending conflicting IDs. Supporting cookies, headers, and query parameters simultaneously without clear rules can produce unpredictable behavior.

For an API serving only mobile clients, a header resolver may be chosen. For a web application used via browsers, a cookie resolver is usually more convenient and aligns with how browsers manage cookies.

## 6. What Happens When a Request Lacks an ID or Has an Invalid ID?

A request can fall into one of the following states:

| Request state | Session loading outcome |
|---|---|
| No cookie/header containing an ID | No current session |
| ID present, but not found in repository | No session restored |
| Session has expired | ID no longer points to a valid session |
| Valid ID and session exists | Corresponding session restored |
| Application calls getSession when no session exists | Creates a new session per configuration |
| Application calls getSession(false) when no session exists | Returns null |

Do not treat a client sending a string shaped like a Session ID as sufficient reason to trust it. The repository must find a matching session. Random, unpredictable, and well-protected IDs are essential to reduce session hijacking risks.

### Requests Carrying an Old ID

For instance, a user has logged out, yet the browser still sends the old cookie because it was not deleted or the cookie-deletion response was not received. Because the repository no longer holds that session, the request does not restore the logged-out session.

If an endpoint subsequently calls `getSession()`, the application may create a new session and issue a new ID. That does not mean the old session was restored.

### Requests with Multiple IDs

The resolver interface allows returning a list of IDs. A custom resolver can support multiple sources or candidate IDs, but behavior when multiple values appear must be clearly defined. If a request sends both cookie ID A and header ID B, the outcome should not depend on undocumented ordering.

A safe, understandable policy is typically to accept only one identifier channel per client type. If multiple channels must be supported, define precedence explicitly, reject conflicts, or log diagnostic events without logging secret values.

## 7. Creating, Rotating, and Deleting Session IDs

The resolver does more than read IDs. It also works with the filter to send new IDs when sessions are created and clear ID traces when sessions are destroyed.

### Creating a New Session

When a request has no session and the application calls `getSession()`, Spring Session creates the session through the repository. When saving the session, the resolver sends the new ID back to the client:

- Cookie resolver sends `Set-Cookie`.
- Header resolver sends the ID in the configured response header.

The client must retain the new ID for subsequent requests.

### Changing the Session ID

After successful authentication, applications often need to rotate the Session ID to prevent session fixation. The Servlet API provides `request.changeSessionId()` on containers supporting the corresponding Servlet version. Spring Session integrates with the request wrapper to update the identifier and have the resolver send the new ID to the client.

Example:

~~~java
@PostMapping("/login/complete")
public String completeLogin(HttpServletRequest request) {
    HttpSession session = request.getSession();

    // After successful authentication, change the ID to prevent session fixation.
    request.changeSessionId();

    session.setAttribute("authenticated", true);
    return "Login completed";
}
~~~

This example only illustrates when to rotate the ID. In a real application, authentication must be performed by Spring Security or a trusted authentication mechanism; never set an authenticated attribute based solely on client input.

When using Spring Security, let the framework's session fixation protection handle this according to appropriate configuration. Avoid manually rotating the ID in conflict with the configured strategy.

### Invalidating a Session

On logout, the application invalidates the current session:

~~~java
@PostMapping("/logout")
public String logout(HttpServletRequest request) {
    HttpSession session = request.getSession(false);

    if (session != null) {
        session.invalidate();
    }

    return "Logged out";
}
~~~

After the session is invalidated, the resolver is used to instruct the client to clear the cookie or header ID according to the protocol. With header-based clients, the application must ensure the client processes the response and clears the locally stored ID.

Do not merely delete the cookie while skipping server-side session invalidation. If the repository still holds a valid session, anyone holding a copy of the Session ID can continue using it.

## 8. Security When Receiving Session IDs from Requests

A Session ID is a bearer secret: anyone who obtains the ID and sends it back properly may be able to continue the session. Protecting both transport and storage of the ID is mandatory.

### For Cookies

- Enable `Secure` so cookies are sent only over HTTPS.
- Enable `HttpOnly` so JavaScript cannot read the cookie via standard APIs.
- Choose `SameSite` suited to navigation flows and cross-site integrations.
- Use the narrowest path and domain that satisfy requirements.
- Protect state-changing requests with CSRF tokens or appropriate defenses.
- Do not place Session IDs in URLs or logs.

Cookies are sent automatically by browsers with requests, so applications using cookie sessions must evaluate CSRF. `SameSite` helps reduce risk in certain scenarios, but does not replace all CSRF protections.

### For Headers

- Always transmit over HTTPS.
- Do not log headers containing Session IDs in access logs, traces, or public telemetry.
- Store Session IDs in the client's secure storage when possible.
- Do not embed the ID in query strings as a substitute for headers.
- Check CORS policy if clients run in browsers on a different origin.
- Restrict access to the header at proxies, gateways, and observability systems.

Custom headers typically trigger CORS preflight requests in browsers for cross-origin calls. CORS configuration must allow only the required origins, methods, and headers. Do not enable wildcard credentials indiscriminately.

### A Session ID Is Not Authorization

A valid session does not mean the user is authorized to read every resource. The application must still verify identity, permissions, tenant boundaries, and data ownership on each request. The session merely provides context for the framework or application to look up authentication state and related attributes.

## 9. Filter Order and Proxies in Deployment Environments

`SessionRepositoryFilter` needs to run before other filters or components that may access `HttpSession`. If a custom filter reads the session before Spring Session wraps the request, that component may interact with the Servlet container's session instead of the Spring Session repository.

When using Spring Boot auto-configuration, the framework usually registers the filter in the right order. If registering filters manually or customizing filter ordering, verify the actual order in the Servlet filter chain.

In systems with a reverse proxy or API gateway, verify:

- Whether the proxy forwards the Session ID header.
- Whether headers are altered in casing, stripped, or overwritten.
- Whether cookies remain intact across domain/path mappings.
- Whether TLS terminates at the proxy or at the application server.
- Whether proxy logs accidentally record secret cookies or headers.

If TLS terminates at the load balancer, configure forwarded headers and secure cookies to match the topology. Do not disable Secure cookies merely to work around an improperly configured proxy.

## 10. Testing Session Loading via Request Identifiers

Tests should verify both requests and responses. A test checking only that a controller returns HTTP 200 does not prove the session was loaded properly.

### Testing with Cookies

Workflow:

1. Send the first request that creates a session.
2. Extract the Session ID cookie from the response.
3. Send a follow-up request with that cookie.
4. Verify attributes saved during the previous request.
5. Invalidate the session.
6. Resend the old ID and verify the session is no longer restored.

MockMvc skeleton example:

~~~java
MvcResult createResult = mockMvc.perform(post("/cart/items"))
        .andExpect(status().isOk())
        .andReturn();

Cookie sessionCookie =
        createResult.getResponse().getCookie("SESSION");

mockMvc.perform(get("/cart")
        .cookie(sessionCookie))
    .andExpect(status().isOk());
~~~

The cookie name must match the application's serializer configuration. In tests, retrieve the cookie from the response instead of guessing Session ID values.

### Testing with Headers

When configured with `HeaderHttpSessionIdResolver.xAuthToken()`, tests should:

1. Send a request that creates a session.
2. Read the `X-Auth-Token` header from the response.
3. Send that header value back on the follow-up request.
4. Verify the session is restored.
5. Invalidate the session and verify the resolver emits an expiration signal or the client stops using the old ID.

Skeleton example:

~~~java
MvcResult createResult = mockMvc.perform(post("/api/cart/items"))
        .andExpect(status().isOk())
        .andReturn();

String sessionId =
        createResult.getResponse().getHeader("X-Auth-Token");

mockMvc.perform(get("/api/cart")
        .header("X-Auth-Token", sessionId))
    .andExpect(status().isOk());
~~~

The header name must match the configured resolver. Do not mix this header with a cookie resolver in the same test if the goal is to test each protocol independently.

### Testing Sessions Across Two Instances

To verify that an identifier sent in a request loads the same session across multiple instances:

1. Send a session-creating request to instance A.
2. Extract the cookie or header containing the ID.
3. Send a request to instance B with the same ID.
4. Verify B reads the attribute written by A.
5. Invalidate the session on one instance.
6. Resend the old ID to the other instance and verify the repository no longer returns that session.

This test requires two application instances using the same repository and resolver configuration. If instances have different cookie names, namespaces, or serializers, the check may fail even when Redis/JDBC itself is healthy.

## 11. Example Resolver Configuration for Servlet

The example below shows keeping the default cookie resolver while customizing the cookie serializer. When using Spring Boot auto-configuration, a serializer bean can be used to configure Spring Session's cookie.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
public class ServletSessionConfiguration {

    @Bean
    public CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer =
                new DefaultCookieSerializer();

        serializer.setCookieName("SESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");

        return serializer;
    }
}
~~~

If you want to use a header resolver, declare a resolver bean instead of relying on the default cookie resolver:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.HeaderHttpSessionIdResolver;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
public class ApiSessionConfiguration {

    @Bean
    public HttpSessionIdResolver httpSessionIdResolver() {
        return HeaderHttpSessionIdResolver.xAuthToken();
    }
}
~~~

The two configurations above illustrate two protocol choices. Do not register both configuration classes simultaneously unless the application has a clearly designed and tested policy for handling multiple ID sources.

## 12. Common Mistakes

**Request has a cookie, yet the controller sees no session.**  
Verify cookie name, domain, path, and HTTPS environment. Check resolver, filter order, repository, and TTL.

**Session ID is sent in a header, yet the server keeps creating new sessions.**  
Check whether the header name and resolver bean are registered properly. Verify whether proxies/gateways forward the header and whether the client sends the exact ID.

**Cookie is lost when calling an API on a different domain.**  
Check SameSite, Secure, domain, path, CORS, and the client's credentials-sending option. Cross-site cookies usually require explicit configuration and HTTPS.

**Logged out, yet the next request still accesses the session.**  
Check whether the application invalidated the session in the repository, whether the response cleared the client identifier, and whether multiple repositories or instances use different namespaces.

**Using getSession in a read-only status endpoint.**  
This can create unintended new sessions. If only checking the current session, use getSession(false).

**Header resolver mistaken for token authentication.**  
The resolver only passes the Session ID between client and server. Authentication and authorization must still be configured separately.

**Session ID appears in logs.**  
Configure redaction for sensitive cookies and headers in the application, proxy, gateway, tracing, and monitoring systems.

## 13. Self-Check

1. Which component reads the Session ID from the request in Spring Session Servlet?
2. What are the main responsibilities of `HttpSessionIdResolver`?
3. Why is the cookie resolver suited to browsers?
4. When using a header resolver, what must the client do after receiving a session-creating response?
5. How does `getSession(false)` differ from `getSession()` when the request has no valid ID?
6. Why should Session IDs not be placed in query strings or URLs?
7. How does repository session timeout differ from cookie Max-Age?
8. Why does a valid session not automatically prove a user is authorized to access a resource?
9. When do you need to check the position of `SessionRepositoryFilter` in the filter chain?
10. What must be verified when a session is created on instance A and loaded on instance B?

### Suggested Answers

1. `SessionRepositoryFilter` calls the resolver to read the ID, then uses the repository to find the session.
2. Reading the ID from the request, sending a new ID in the response, and instructing the client to remove the ID when the session ends.
3. Browsers automatically store and send cookies according to domain, path, and cookie policies.
4. The client reads the response header, stores the Session ID securely, and sends it back in the next request.
5. `getSession(false)` returns `null` if no session exists; `getSession()` can create a new session.
6. URLs easily appear in browser history, access logs, referrers, and telemetry.
7. Max-Age controls client-side cookie lifetime; session timeout controls server-side session data lifecycle.
8. A session is only context; authorization must still be checked on the server side.
9. Whenever a custom filter or another component might access the session before Spring Session.
10. Same repository, resolver, cookie/header, namespace, and serializer; then verify attributes can be read on instance B.

## Conclusion

In Servlet applications, Spring Session loads sessions by reading the Session ID from the request via `HttpSessionIdResolver`. `SessionRepositoryFilter` coordinates with the resolver and repository to restore `HttpSession` before the application processes the request. Cookies are the common default choice for browsers; header resolvers fit clients that actively manage identifiers.

The choice of transport channel must remain consistent across clients and instances. Cookies must have proper security attributes and CSRF protection; headers must be protected over HTTPS and kept out of logs. When creating, rotating, or destroying sessions, the resolver must update the identifier on the response so the client continues using the right session. Tests should carry the same cookie or header across multiple requests and also verify scenarios where multiple instances share a repository.
