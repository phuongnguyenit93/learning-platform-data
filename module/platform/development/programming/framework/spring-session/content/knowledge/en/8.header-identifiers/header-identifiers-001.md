# HttpSessionIdResolver and Decoupling Identifier Transport from Storage

## Lesson Objectives

In a Spring Session Servlet application, the Session ID needs to be transmitted from the client to the server to look up the corresponding session. The ID transport mechanism can be a cookie or an HTTP header, while session data is stored in Redis, JDBC, or another repository.

`HttpSessionIdResolver` is the abstraction that separates these two concerns. It handles reading the ID from the request and sending or expiring the ID in the response. The repository is responsible for creating, finding, saving, and deleting session data.

After this lesson, you will be able to:

- Explain why the Session ID transport mechanism should be independent of where session data is stored.
- Describe the roles of `HttpSessionIdResolver`, `SessionRepositoryFilter`, and `SessionRepository`.
- Distinguish between a cookie resolver and a header resolver.
- Choose an appropriate resolver for browsers, mobile apps, or API clients.
- Configure a resolver without modifying controllers or repositories.
- Recognize the limitations of supporting multiple identifier sources.
- Test loading the same session across different requests and repositories.

## 1. Two Different Questions When Managing Sessions

When handling a stateful request, the application needs to answer two questions:

1. Where does the client send the Session ID, and how does the response return a new ID?
2. Given that Session ID, where is the session data stored and retrieved?

These are two independent responsibilities.

**The identifier transport mechanism** is the communication layer between the client and the server. For example:

- A browser sends a cookie named `SESSION`.
- A mobile app sends the `X-Auth-Token` header.
- An API client sends the `Authorization: Bearer ...` header.

**The session repository** is where session data is stored, for example:

- Redis stores session data as key/value entries with a TTL.
- JDBC stores session data in relational database tables.
- A custom repository stores data using its own mechanism.

A Session ID can be transmitted via a cookie or a header without changing the repository. If the application migrates session data from Redis to JDBC, clients can still send the same cookie or header, provided the new instances continue to understand the same ID format and session data is migrated or stored in the new repository.

| Question | Responsible Component | Example |
|---|---|---|
| Read Session ID from request | Resolver | Cookie or header |
| Send Session ID in response | Resolver | Set-Cookie or response header |
| Find session by ID | Repository | Redis or JDBC |
| Save session changes | Repository | Write Redis key or JDBC row |
| Wrap request so the app uses HttpSession | Filter | SessionRepositoryFilter |

Separating responsibilities allows the application to change how clients transmit IDs without rewriting session storage logic.

## 2. What Is HttpSessionIdResolver?

`HttpSessionIdResolver` is a Spring Session interface in the `org.springframework.session.web.http` package. It defines how to extract the Session ID from a request and how to send identifier directives in the response.

Core operations:

| Method | Responsibility |
|---|---|
| `resolveSessionIds(request)` | Read the Session IDs sent by the client in the request |
| `setSessionId(request, response, sessionId)` | Send the Session ID back to the client when a new session is created or the ID changes |
| `expireSession(request, response)` | Instruct the client to delete or stop using the session identifier |

The resolver operates at the HTTP layer. It does not need to know whether session data resides in Redis or JDBC, does not execute SQL statements, and does not call Redis to look up attributes.

For example, when using a header resolver, the resolver simply reads the header and returns the ID string to the filter. The filter passes that ID to the repository. The repository is the component that actually looks up the session data.

### A Resolver Is Not an Authentication Mechanism

A resolver only helps the application identify a session. Having a valid ID in the request does not by itself prove that the sender is authorized to access a resource.

A stolen Session ID can be used to continue a session if the repository still holds that session. Therefore, the ID must be treated as a bearer secret and protected with HTTPS, access controls, and appropriate storage policies.

Authentication and authorization remain the responsibility of Spring Security or the application's security logic. A resolver does not replace authentication filters, authorization rules, or resource ownership checks.

## 3. SessionRepositoryFilter Connects the Resolver and the Repository

In a Servlet application, Spring Session integrates through `SessionRepositoryFilter`. This filter wraps the request and response so that the application continues using the Servlet API such as `HttpSession`, while session management is delegated to Spring Session.

High-level processing flow:

1. The client sends a request containing a cookie or header with the Session ID.
2. `SessionRepositoryFilter` calls `HttpSessionIdResolver` to read the ID.
3. The filter asks `SessionRepository` to find the session by ID.
4. If the repository finds the session, the filter exposes that session via the request wrapper.
5. A controller or downstream filter accesses the session via `request.getSession(false)` or `request.getSession()`.
6. When the application creates a new session, the resolver sends the new ID in the response.
7. When a session is invalidated, the resolver sends an instruction to clear the identifier on the client and the repository handles deleting the data.

Diagram:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as SessionRepositoryFilter
    participant I as HttpSessionIdResolver
    participant R as SessionRepository
    participant A as Servlet Application

    C->>F: Request + cookie/header
    F->>I: resolveSessionIds(request)
    I-->>F: Session ID
    F->>R: findById(id)
    R-->>F: Session or not found
    F->>A: Wrapped request and HttpSession
    A->>A: Read or update attributes
    A-->>F: Processing complete
    F->>R: Save or delete session
    F->>I: setSessionId / expireSession
    I-->>C: Cookie or response header
~~~

Method names in the diagram represent component responsibilities; exact saving and flushing details depend on the repository and Spring Session configuration.

### Role of SessionRepository

`SessionRepository` is the session storage abstraction. A repository provides core operations such as:

- Create a new session.
- Find a session by ID.
- Save a session or its changes.
- Delete a session by ID.

The repository does not need to know whether the ID came from a cookie or a header. Once it receives the ID, it only handles looking up and persisting session data.

That is why the same resolver can work with multiple different repositories. Switching from Redis to JDBC does not require changing the cookie name or header name.

## 4. CookieHttpSessionIdResolver

`CookieHttpSessionIdResolver` is a resolver that uses cookies to transmit the Session ID. It is a common choice for web applications where a browser is the client.

When a new session is created, the response typically includes a `Set-Cookie` header:

~~~http
HTTP/1.1 200 OK
Set-Cookie: SESSION=opaque-session-id; Path=/; HttpOnly; Secure; SameSite=Lax
~~~

On the next request, the browser sends the cookie back:

~~~http
GET /account HTTP/1.1
Host: app.example
Cookie: SESSION=opaque-session-id
~~~

The resolver reads the cookie, returns the Session ID to the filter, and the filter looks up the session in the repository.

### Cookie Serializer

`CookieHttpSessionIdResolver` uses a `CookieSerializer` to determine the cookie name and its attributes. Spring Session provides `DefaultCookieSerializer` to configure common attributes.

Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
public class SessionCookieConfiguration {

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

Attributes to consider:

| Attribute | Meaning |
|---|---|
| Cookie name | Name of the cookie carrying the Session ID |
| Path | URL scope for which the browser sends the cookie |
| Domain | Host scope permitted to receive the cookie |
| HttpOnly | Prevents JavaScript from reading the cookie via standard cookie APIs |
| Secure | Sends the cookie only over HTTPS |
| SameSite | Controls cookie transmission in cross-site contexts |
| Max-Age | Cookie lifetime in the browser, independent of server-side timeout |

In production, session cookies should be transmitted over HTTPS with `Secure` enabled. `HttpOnly` reduces the ability of JavaScript to directly read the cookie, though it does not eliminate XSS vulnerabilities. `SameSite` helps mitigate certain CSRF scenarios, but it does not replace full CSRF protection mechanisms.

A cookie with an overly broad domain or path increases the range of requests that send the identifier. Only configure subdomain cookie sharing when the application genuinely requires it.

### When Should You Use the Cookie Resolver?

The cookie resolver is suitable when:

- The primary client is a browser.
- You want the browser to automatically store and send the Session ID.
- The application uses traditional web flows or a web frontend that relies on cookie sessions.
- You can properly configure CSRF, SameSite, CORS, and credentials.

Because browsers automatically attach cookies, the application must assess CSRF risks. If the frontend and backend are on different origins, CORS and credentials must be configured carefully; cross-site cookies may require `SameSite=None` together with `Secure`.

## 5. HeaderHttpSessionIdResolver

`HeaderHttpSessionIdResolver` uses an HTTP header to transmit the Session ID. This approach fits clients that actively construct requests and manage identifiers themselves, such as mobile apps or certain API clients.

Spring Session provides common factory methods:

- `HeaderHttpSessionIdResolver.xAuthToken()` uses the `X-Auth-Token` header.
- `HeaderHttpSessionIdResolver.bearerAuth()` uses the `Authorization` header in Bearer format.

Bean configuration example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.HeaderHttpSessionIdResolver;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
public class SessionResolverConfiguration {

    @Bean
    public HttpSessionIdResolver httpSessionIdResolver() {
        return HeaderHttpSessionIdResolver.xAuthToken();
    }
}
~~~

Client sends a request:

~~~http
GET /api/profile HTTP/1.1
Host: api.example
X-Auth-Token: opaque-session-id
~~~

When a new session is created, the resolver can return the ID in the corresponding response header. The client must read that header, store the ID securely, and send it back on subsequent requests.

If using the Bearer resolver:

~~~http
GET /api/profile HTTP/1.1
Host: api.example
Authorization: Bearer opaque-session-id
~~~

Be clear on the distinction: with the Bearer resolver, the string in the header is used as the Session ID. It does not automatically become an OAuth access token or JWT. If the API supports both OAuth/JWT and Spring Session, you must clearly define which header belongs to which mechanism to avoid conflicts.

### When Should You Use the Header Resolver?

The header resolver is suitable when:

- A mobile app manages credential lifecycles itself.
- An API client needs to send the ID explicitly on each request.
- A service-to-service client has its own mechanism for storing and passing the Session ID.
- The API protocol specifies a dedicated session identifier header.

The client must protect the Session ID in memory or secure storage. Do not write this header to logs, analytics, or URLs.

## 6. Resolver and Repository Can Change Independently

The most important benefit of this abstraction is that the resolver is not tightly coupled to the repository.

For example, the same application can use:

| How Client Transmits ID | Repository | Resolver |
|---|---|---|
| Browser sends SESSION cookie | Redis | Cookie resolver |
| Browser sends SESSION cookie | JDBC | Cookie resolver |
| Mobile app sends X-Auth-Token | Redis | Header resolver |
| Mobile app sends X-Auth-Token | JDBC | Header resolver |

When switching from Redis to JDBC, if Session IDs and data structures are migrated or compatible, the client does not need to know that storage changed. When switching from cookies to headers, the repository can remain unchanged.

However, changing the repository does not automatically migrate data. If moving from Redis to JDBC, you need a migration plan or must accept that users will have to create new sessions. The resolver only preserves the ID transport protocol; it does not copy session data between two stores.

Similarly, replacing a cookie resolver with a header resolver changes the client API contract. Clients must know how to read and send the ID over the new channel. This is a protocol change that must be rolled out in coordination.

### Changing the Repository Without Changing the Client

Suppose the application initially uses Redis:

~~~text
Browser
  |
  | Cookie: SESSION=abc
  v
CookieHttpSessionIdResolver
  |
  v
SessionRepositoryFilter
  |
  v
RedisSessionRepository
~~~

Later, the application uses JDBC:

~~~text
Browser
  |
  | Cookie: SESSION=abc
  v
CookieHttpSessionIdResolver
  |
  v
SessionRepositoryFilter
  |
  v
JdbcIndexedSessionRepository
~~~

The resolver still reads the SESSION cookie. Only the repository changes. For existing cookies to keep working, the session data with the corresponding ID must exist in the new repository and all instances must use compatible configurations.

### Changing the Resolver Without Changing the Repository

An API can switch from cookies to headers while keeping Redis:

~~~text
Mobile Client
  |
  | X-Auth-Token: abc
  v
HeaderHttpSessionIdResolver
  |
  v
SessionRepositoryFilter
  |
  v
RedisSessionRepository
~~~

Data still resides in Redis. The client and server only change how they exchange the ID. If migrating gradually, a compatibility phase or versioned endpoint is needed so older clients do not lose sessions abruptly.

## 7. What Happens When No ID Is Present or the ID Is Not Found?

The resolver may not find a Session ID in the request. Several scenarios can occur:

| Request | Result |
|---|---|
| No cookie/header | No ID to load a session |
| ID present but not found in repository | Session cannot be restored |
| ID belongs to an expired session | No valid session to return |
| Valid ID and session exists | Filter provides the session to the application |
| Application calls getSession(false) when no session exists | Returns null |
| Application calls getSession() when no session exists | Creates a new session if permitted |

Example:

~~~java
@GetMapping("/session/status")
public String status(HttpServletRequest request) {
    HttpSession session = request.getSession(false);

    if (session == null) {
        return "No active session";
    }

    return "Session loaded";
}
~~~

The endpoint above only checks for an existing session. It does not create a new session when the client has not sent a valid ID.

A non-existent ID must never be treated as a valid session. The repository must find the corresponding data. If authentication is required, the application must also check authentication state and access permissions.

## 8. Supporting Multiple Identifier Channels Requires a Clear Policy

Some systems want to support cookies for browsers and headers for mobile clients. You can create a custom resolver or choose a resolver per application, but you should not arbitrarily read from multiple ID sources.

Suppose a single request contains both:

~~~http
Cookie: SESSION=session-A
X-Auth-Token: session-B
~~~

If the application does not define which source takes precedence, it may load a different session than the client expects or introduce hard-to-diagnose bugs.

An easy-to-operate policy:

- Web applications use only the cookie resolver.
- Mobile APIs use only the header resolver.
- If a single application must support both, clearly identify the client type or route and select one appropriate resolver.
- If multiple IDs appear at the same time, reject the request or apply a documented precedence rule.
- Do not put the Session ID in a query parameter as a third source.

Do not assume you can declare two `HttpSessionIdResolver` beans and Spring Session will automatically combine them. An application context typically needs a single resolver selected for the filter. If you want a composite resolver, you must design and test its rules yourself.

## 9. Writing a Custom Resolver When the Protocol Has Specific Requirements

You should only write a custom resolver when the built-in cookie/header implementations cannot satisfy the client communication contract.

A custom resolver needs to do three things:

1. Read the Session ID from the request according to the protocol rules.
2. Return the ID in the response when a new session is created or the identifier changes.
3. Send an expiration directive so the client removes or stops using the ID.

For example, an internal API might require a custom header name. Before writing a new resolver, check whether `HeaderHttpSessionIdResolver` already supports a custom header name in your project's version. If it does, using the built-in implementation reduces code to maintain.

When writing a custom resolver, you need to determine:

- Whether the header name is case-insensitive according to HTTP rules.
- How duplicate headers or multiple values are handled.
- Whether whitespace is trimmed or malformed values are rejected.
- Which response header sends the new ID.
- How a logout response signals deleting the ID so the client understands it.
- Whether proxies and gateways forward that header.
- How to mask the sensitive header in logs.

A custom resolver should not access Redis/JDBC directly. If it both reads the header and queries the database for the session, the two responsibilities become mixed and changing repositories becomes difficult.

## 10. Changing the ID and Ending the Session

The resolver also participates in updating the identifier on the client side.

### Changing the ID After Login

After a user authenticates successfully, the application often needs to change the Session ID to prevent session fixation. The Servlet API provides `request.changeSessionId()`. Spring Session integrates with the request wrapper and resolver to send the new ID back to the client.

Illustrative example:

~~~java
@PostMapping("/login/complete")
public String completeLogin(HttpServletRequest request) {
    HttpSession session = request.getSession();

    // In practice, authenticate the user before this operation.
    request.changeSessionId();

    session.setAttribute("authenticated", true);
    return "Login completed";
}
~~~

In applications using Spring Security, let Spring Security's session fixation protection handle this according to appropriate configuration. Do not build a custom ID-rotation mechanism that overlaps with the framework.

### Logging Out and Expiring the ID

On logout, the application invalidates the session:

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

The filter and resolver work together to delete or invalidate the identifier on the client side. With cookies, the response typically sends a cookie with the same name/path/domain but an empty value or expired lifetime according to the serializer implementation. With headers, the client needs to read the response according to the resolver's contract and clear its stored ID.

Clearing the ID on the client does not replace deleting the session in the repository. Conversely, server-side invalidation should also be accompanied by an instruction for the client to stop sending the old ID.

## 11. Security and Operations

Whether the ID is transmitted via a cookie or a header, the Session ID remains sensitive information.

- Use HTTPS on every connection carrying a Session ID.
- Do not write Session IDs to access logs, application logs, traces, or analytics.
- Do not transmit Session IDs in URLs because URLs can appear in browser history, referrers, and logs.
- For cookies, configure `Secure`, `HttpOnly`, `SameSite`, path, and domain appropriately.
- For headers, store the ID in client secure storage and control forwarding through proxies.
- If a browser sends a custom header cross-origin, configure CORS for the right origins, headers, and methods; the response header containing the ID may need to be exposed to JavaScript.
- If using cookies, implement appropriate CSRF protection because browsers send cookies automatically.
- Restrict access to the session store and use an appropriate TTL.

The resolver does not encrypt or sign the Session ID by itself. IDs must be generated by Spring Session or an appropriate security mechanism with sufficient randomness and unpredictability. Never generate IDs from timestamps, sequence numbers, or personal data.

In a multi-instance environment, all instances must use compatible resolvers. With cookie resolvers, cookie name/path/domain and serializer settings must match. With header resolvers, header name and value format must match. The repository, namespace, and session data serializer must also be compatible.

## 12. Testing the Separation Between Resolver and Repository

Tests should prove that the two layers of responsibility can change independently.

### Testing the Same Resolver with Different Repositories

With the same cookie resolver:

1. Create a session using a Redis repository.
2. Extract the cookie from the response and send a follow-up request.
3. Run another test with a JDBC repository while keeping the cookie name and resolver mechanism.
4. Verify that the client still sends the same cookie format to load the session.
5. If preserving IDs across migration is required, verify that the corresponding data was migrated to the new repository.

This test verifies protocol independence, though data migration itself must be tested separately.

### Testing the Same Repository with Different Resolvers

With the same Redis repository:

1. Configure a cookie resolver and create a session.
2. Verify that the next request can load the session using the cookie.
3. Configure a header resolver in a separate test application context.
4. Create a new session, read the response header, and send it back in the next request.
5. Verify that the repository still reads and writes session data correctly.

Do not use two resolvers simultaneously in one application context unless a composite custom resolver has been explicitly designed.

### MockMvc Skeleton Example for a Header Resolver

~~~java
MvcResult created = mockMvc.perform(post("/api/session/create"))
        .andExpect(status().isOk())
        .andReturn();

String sessionId =
        created.getResponse().getHeader("X-Auth-Token");

mockMvc.perform(get("/api/session/status")
        .header("X-Auth-Token", sessionId))
    .andExpect(status().isOk());
~~~

The header name must match the configured resolver. A complete test should verify that the response creates an ID, a subsequent request loads stored attributes, logout invalidates the session, and the response instructs the client to clear the ID.

## 13. Common Misconceptions

**"The resolver is where sessions are stored."**  
The resolver only reads and sends the Session ID. The repository is what stores session data.

**"Switching from Redis to JDBC requires changing the cookie name."**  
No. The resolver and repository are independent. The cookie can stay the same if session data and configuration remain compatible.

**"The header resolver automatically authenticates a Bearer token."**  
No. The Bearer resolver uses the header value as a Session ID. Authentication and authorization are separate responsibilities.

**"You can declare multiple resolver beans and Spring Session will choose per request."**  
Do not assume this. The filter needs a configured resolver. Combining multiple sources requires an explicit policy and a thoroughly tested custom resolver.

**"If a Session ID is not found, the request is always rejected."**  
The resolver only supplies the ID. If the repository does not find a session, the request has no current session; the application can handle public endpoints or create a new session if `getSession` is called.

**"Deleting the cookie completes logout."**  
You must invalidate the session in the repository so the old ID can no longer be used, while also sending a directive to the client to clear the ID.

## 14. Self-Check

1. Which responsibilities does `HttpSessionIdResolver` separate from `SessionRepository`?
2. Why can the same cookie resolver be used with both Redis and JDBC?
3. How do `CookieHttpSessionIdResolver` and `HeaderHttpSessionIdResolver` differ?
4. When using a header resolver, what must the client do after a response creates a session?
5. Why is a resolver not an authentication mechanism?
6. If a request sends both cookie ID A and header ID B, what does the application need to do?
7. Why should you not put a Session ID in a URL?
8. During logout, why should you both invalidate the session on the server and tell the client to clear the ID?
9. When should you write a custom resolver?
10. What should you test to prove that the resolver and repository are independent?

### Suggested Answers

1. The resolver handles reading/sending the ID over HTTP; the repository handles session data by ID.
2. Because the repository does not depend on whether the ID was sent via a cookie or a header.
3. The cookie resolver reads and sends cookies; the header resolver reads and sends HTTP headers.
4. Read the response header, store the ID securely, and send it back in subsequent requests.
5. The resolver only identifies the session; the application must still authenticate and check permissions.
6. Define a clear precedence source or reject requests with conflicting IDs.
7. URLs easily appear in browser history, referrers, and access logs.
8. Invalidating renders the server-side session unusable; expiring the ID helps the client stop sending the old identifier.
9. When a custom protocol contract is not satisfied by the built-in resolvers.
10. Keep the resolver unchanged while swapping the repository, and keep the repository unchanged while swapping the resolver in separate test contexts.

## Conclusion

`HttpSessionIdResolver` separates the Session ID transport mechanism from where session data is stored. In a Servlet application, `SessionRepositoryFilter` uses the resolver to read the ID from requests and send IDs or expiration directives in responses; `SessionRepository` handles creating, finding, saving, and deleting sessions.

The cookie resolver fits browsers, while the header resolver fits clients that actively manage requests. The same resolver can be used with Redis or JDBC, and the same repository can be accessed via different resolvers across separately configured applications. Keeping these two responsibilities independent makes infrastructure and protocol changes easier to control, while still requiring protection of the Session ID, consistent configuration across instances, and thorough testing of create, load, ID rotation, and logout flows.
