# `CookieHttpSessionIdResolver` and Receiving, Sending Session Identifiers via Cookie

In a Spring Session application running on Servlet, the browser typically holds a cookie containing the session identifier. Each subsequent request sends that cookie so the server can look up the `HttpSession` data in a repository such as Redis or JDBC. `CookieHttpSessionIdResolver` is the component responsible for reading the session ID from the request cookie and writing the cookie to the response when the session is created, changes its identifier, or ends.

The resolver only handles how the session ID is transmitted between the client and the server. It does not store session data, does not authenticate users, and does not decide which resources a user is allowed to access. Those responsibilities belong to `SessionRepositoryFilter`, the repository, and the authentication/authorization layer. Understanding this boundary helps configure cookies properly, share sessions across multiple instances, and avoid confusing an expired cookie with expired session data on the server.

## 1. A Session Cookie Carries an Identifier, Not the Entire Session

A session can contain `userId`, a shopping cart, language preference, or temporary state. These attributes are stored on the server side in the repository. The browser only needs to keep an identifier sufficient for the server to locate the right record.

Example of a response that creates a session:

```http
HTTP/1.1 200 OK
Set-Cookie: SESSION=abc123; Path=/; HttpOnly; Secure; SameSite=Lax
```

The subsequent request sends the cookie:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: SESSION=abc123
```

`abc123` is only an illustrative value. In real configurations, the session ID is typically an unpredictable value, and the cookie serializer may encode its representation. You should not generate predictable IDs yourself or write real session IDs to logs.

The `Path`, `Domain`, `HttpOnly`, `Secure`, and `SameSite` attributes are sent in `Set-Cookie` so the browser knows how to store and send the cookie. In requests, the browser typically sends only the cookie name/value pair; protection flags are not sent back as part of the `Cookie` header.

## 2. Role of CookieHttpSessionIdResolver

Spring Session Servlet uses `HttpSessionIdResolver` to abstract how session IDs are retrieved and issued. `CookieHttpSessionIdResolver` is the implementation that uses HTTP cookies. It works with `CookieSerializer` to read the cookie value from the request and create or expire the cookie in the response.

The `HttpSessionIdResolver` contract consists of three main operations:

| Method | Role |
|---|---|
| `resolveSessionIds(request)` | Reads the session IDs sent by the client in the request |
| `setSessionId(request, response, sessionId)` | Sends a cookie carrying the session ID when necessary |
| `expireSession(request, response)` | Sends an expired cookie so the browser stops using the current session identifier |

Typical processing flow:

1. The browser sends the `SESSION` cookie in the request.
2. `SessionRepositoryFilter` calls the resolver to retrieve the session ID.
3. The filter uses that ID to query `SessionRepository`.
4. If a valid session is found, the filter provides the wrapped `HttpSession` to the application.
5. If the application creates a new session, the filter saves the session via the repository and the resolver issues a cookie containing the ID.
6. When the session is invalidated, the resolver issues an expired cookie so the browser deletes the cookie.

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant Filter as SessionRepositoryFilter
    participant Resolver as CookieHttpSessionIdResolver
    participant Repo as SessionRepository
    Browser->>Filter: Request + Cookie: SESSION=...
    Filter->>Resolver: resolveSessionIds(request)
    Resolver-->>Filter: List of session IDs
    Filter->>Repo: findById(sessionId)
    Repo-->>Filter: Session or not found
    Filter->>Filter: Provide HttpSession to application
    Filter->>Repo: Save new/modified session when needed
    Filter->>Resolver: setSessionId(...), if ID needs to be issued
    Resolver-->>Browser: Set-Cookie: SESSION=...
```

The diagram illustrates the conceptual flow. Exact timing of saving and issuing the cookie also depends on whether the request creates a session, changes the ID, or invalidates the session.

## 3. Default Resolver and CookieSerializer Configuration

When Spring Session for Servlet is enabled, the cookie mechanism is usually used by default via `CookieHttpSessionIdResolver`. In typical cases, there is no need to write a custom resolver. You can customize how the cookie is created by providing a `CookieSerializer` bean.

Example of Redis session and cookie configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 30 * 60)
public class SessionConfiguration {

    @Bean
    public CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("SESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

In this example, the cookie is named `SESSION`, applies to the entire application, is only sent over HTTPS, and cannot be read by JavaScript via standard cookie APIs. `SameSite=Lax` is a common choice for same-site web applications, but should be re-evaluated if the login flow uses SSO or cross-site navigation.

`DefaultCookieSerializer` performs cookie serialization and parsing. Spring Session's default cookie name is usually `SESSION`; it differs from `JSESSIONID`, which a Servlet container typically uses when managing sessions itself. If you want to use `JSESSIONID` for compatibility with existing clients or systems, configure it explicitly and verify there are no old cookies with the same name but different `Path` or `Domain`.

API properties may vary depending on the Spring Session version. When using an older version, check the serializer methods available in your dependency, especially for `SameSite` and cookie protection options.

## 4. How Cookies Are Read from Requests

### 4.1. Finding the Cookie by Name

When a request arrives, the resolver uses the serializer to look for a cookie with the configured name. If found, the value is parsed into a session ID and returned to `SessionRepositoryFilter`. If there is no matching cookie, the request is processed as not providing a session ID.

You should not manually read the `Cookie` header in a controller to restore a session. Controllers should use `HttpSession`; Spring Session and the resolver are responsible for mapping the cookie to the session. Parsing cookies manually can introduce inconsistent logic around encoding, multiple cookies with the same name, path/domain, and session changes.

### 4.2. Missing Cookie or No Longer Valid ID

Having a cookie does not mean having a valid session. Several cases include:

- The browser does not send the cookie because it expired, was deleted, or does not match the domain/path.
- The cookie has a different name from the one configured on the serializer.
- The cookie value was altered or cannot be parsed.
- The ID is validly formatted, but the repository no longer has corresponding data because the session expired or was deleted.

The resolver is responsible for reading the identifier. Looking up the ID and determining whether the session is still active are handled by the repository and filter. The application must not treat the mere presence of a cookie as proof that the user is authenticated.

### 4.3. Multiple Cookies with the Same Name

Browsers can store multiple cookies with the same name if they were created with different `Path` or `Domain` values. In that case, a request may send multiple pairs with the same name, and which value is chosen depends on how the serializer parses the cookies. This is often the cause of hard-to-reproduce bugs after renaming a cookie, changing its path, or moving domains.

When changing cookie configuration in a running environment, you need a migration plan:

1. Identify the name, domain, and path currently being issued.
2. Issue the new cookie using the target configuration.
3. Expire the old cookie with the exact old name, path, and domain if you still control it.
4. Test browsers that hold multiple cookies with the same name and clear old cookie data during verification.

Do not simply change `cookieName` and assume the old cookie disappears automatically. Browsers may continue sending the old cookie until it expires or is deleted within the exact matching scope.

## 5. How Cookies Are Issued in Responses

### 5.1. When Creating a New Session

When the application calls `request.getSession()` and no valid session exists yet, Spring Session can create a new session. After the repository saves the session, `CookieHttpSessionIdResolver` sends a `Set-Cookie` header containing the new ID back to the browser.

Simple controller example:

```java
@PostMapping("/cart")
public ResponseEntity<Void> createCart(HttpServletRequest request) {
    HttpSession session = request.getSession();
    session.setAttribute("cartId", "CART-908");
    return ResponseEntity.noContent().build();
}
```

The controller does not construct `Set-Cookie` itself. Spring Session's filter handles saving the session and the resolver issues the cookie according to configuration. If you only want to check the current session without creating a new one, use `request.getSession(false)`.

### 5.2. When the Session ID Changes

Certain security operations may change the session ID while preserving or transferring session data according to the framework's policy. For example, Spring Security may apply session fixation protection after authentication. When the ID changes, the client needs to receive the new ID so subsequent requests reference the correct session.

Applications should not set session IDs from user IDs, emails, or predictable values. Session IDs must be generated by the framework's secure mechanism. Do not transmit session IDs in URLs, query strings, or logs because those channels are easily stored in browser history, proxies, and monitoring systems.

### 5.3. When a Session Is Invalidated

When the application calls `HttpSession.invalidate()`, Spring Session deletes the session from the repository according to the session management flow and the resolver sends an expired cookie to the browser. An expired cookie is typically issued via `Set-Cookie` with the same cookie name and scope, but with a past expiration date or an appropriate `Max-Age`.

Deleting the cookie in the browser is not enough to revoke a session ID that has already been copied. What matters is that the server-side session data is deleted or invalidated so the old ID is no longer accepted. Cookie expiration only ensures the current client stops sending that ID.

## 6. Important Cookie Attributes

### 6.1. Cookie Name

The cookie name must be consistent across all instances and all application versions serving the same users. If instance A issues `SESSION` while instance B only reads `JSESSIONID`, instance B will not receive the ID sent by A. When changing the cookie name, consider rolling deployments and compatibility with requests carrying the old cookie.

### 6.2. Path

`Path` restricts the request paths for which the browser sends the cookie. `Path=/` causes the cookie to be sent to paths across the entire application. If the application sets `Path=/shop`, requests to `/admin` will not carry that cookie.

With multiple applications on the same host, path can help separate cookies, but it must remain consistent across instances of the same application. When deleting a cookie, you must use the same path that was used when creating it.

### 6.3. Domain

If `Domain` is not set, the cookie is typically host-only and sent only to the host that issued it. If you need to share a cookie across subdomains, you can configure a common domain, but you must assess the risk of widening the cookie's scope.

Do not set a domain broader than necessary. A cookie shared across many subdomains increases the number of components that can receive the session ID. Avoid configuring the domain as a public suffix or a domain not under the application's control.

### 6.4. Secure

`Secure` instructs the browser to send the cookie only over HTTPS connections. Production should use HTTPS and enable `Secure`. If TLS terminates at a reverse proxy, the application must configure proxy headers properly so the framework recognizes the original request as HTTPS when the serializer determines this attribute automatically.

In a local HTTP environment, a `Secure` cookie may not be sent by the browser. You can use a separate configuration for local/test, but ensure that configuration is never accidentally used in production.

### 6.5. HttpOnly

`HttpOnly` prevents JavaScript from reading the cookie via `document.cookie`. This reduces the risk of malicious JavaScript directly stealing the session ID through cookie APIs. It does not prevent the browser from automatically sending the cookie with requests and does not replace XSS protection.

### 6.6. SameSite

`SameSite` controls whether the browser sends the cookie in cross-site contexts:

| Value | General Behavior | When to Consider |
|---|---|---|
| `Strict` | Restricts sending the cookie on navigations from another site | The application can accept users having to re-authenticate when returning from an external link |
| `Lax` | Allows some safe top-level navigations while restricting many cross-site requests | Usually suitable for standard web applications |
| `None` | Allows cookies in cross-site contexts if accepted by the browser; requires `Secure` | SSO or cross-site frontend/backend setups that require cross-site cookies |

`SameSite=None` must be paired with `Secure` in modern browsers. If the frontend and backend are on different sites, CORS credentials and cookies must be configured properly; `SameSite=None` alone does not cause cross-origin requests to send cookies automatically. Check both browser policies and `Access-Control-Allow-Credentials` along with allowed origins.

### 6.7. Max-Age and Session Cookies

If neither `Max-Age` nor `Expires` is set, the cookie is usually a session cookie and the browser manages its lifetime per browsing session. If an expiration is set, the cookie can persist after closing and reopening the browser.

Client-side cookie lifetime is independent of session TTL in Redis/JDBC. A cookie that has not expired does not revive an expired session on the server. Conversely, a session may still exist in the repository after the browser has deleted the cookie. When configuring persistent cookies, ensure the client-side lifetime does not give the impression that the session is guaranteed to last longer than the server's policy.

## 7. Detailed CookieSerializer Configuration Example

An illustrative configuration can set commonly used attributes:

```java
@Bean
public CookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("SESSION");
    serializer.setCookiePath("/");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    // Do not set Max-Age to use a browser session cookie.
    return serializer;
}
```

If you want to restrict the domain, you can configure `setDomainName(...)` or the domain pattern mechanism supported by `DefaultCookieSerializer`. Only use domain patterns when you clearly understand the host-matching rules and have tested against all valid domains. Do not take the domain from a client-supplied header without validation, as that could issue cookies for an unintended scope.

In a system with multiple environments, separate configurations for local, test, staging, and production. Production cookies should have appropriate `Secure`, `HttpOnly`, and `SameSite` flags and clearly defined domain/path values. Every instance in the same environment must use the same configuration.

## 8. When Do You Need to Declare CookieHttpSessionIdResolver Manually?

With standard configuration, Spring Session Servlet usually uses `CookieHttpSessionIdResolver` automatically. If you need to change how session IDs are resolved, the application can provide its own `HttpSessionIdResolver` bean. Example of explicitly creating a cookie resolver:

```java
@Bean
public HttpSessionIdResolver httpSessionIdResolver(
        CookieSerializer cookieSerializer) {
    CookieHttpSessionIdResolver resolver = new CookieHttpSessionIdResolver();
    resolver.setCookieSerializer(cookieSerializer);
    return resolver;
}
```

This is the option when the application wants direct control over the resolver. If the current configuration already creates the default resolver and wires `CookieSerializer` automatically, there is no need to declare an extra resolver bean just to change the cookie name. Choose one configuration approach and avoid creating multiple competing resolver beans.

Some applications use `HeaderHttpSessionIdResolver` instead of cookies, such as API clients sending the session ID in a header. That is a different mechanism; you should not simultaneously issue both a cookie and a header for the same purpose without a clear policy on precedence, revocation, and identifier protection.

## 9. Cookies in Multi-Instance Systems

Cookies are sent by the browser to the application's host, and then the load balancer forwards the request to an instance. Every instance needs to read the same cookie name and parse the value the same way. To restore the session, they also need access to the same repository, namespace, and compatible serializer configuration.

```mermaid
flowchart TD
    B[Browser<br/>Cookie: SESSION=id] --> LB[Load balancer]
    LB --> A[Instance A<br/>CookieHttpSessionIdResolver]
    LB --> C[Instance B<br/>CookieHttpSessionIdResolver]
    A --> R[(Shared repository)]
    C --> R
```

If instances use different cookie names, paths, domains, or encodings, requests may not carry or decode the session ID properly. If the cookie is read correctly but the repositories differ, lookups still will not find the session. Therefore, synchronizing cookie configuration and repository configuration are two separate requirements.

When deploying a new version using rolling deployment, avoid having two versions issue cookies with the same name but incompatible formats. If you need to change the serializer or encoding, prepare a migration strategy, test old/new requests, and allow a compatibility period long enough for existing cookies to expire.

## 10. Session ID Security

A session ID is a bearer credential: anyone who obtains a valid ID may be able to use the corresponding session until it expires or is revoked. Therefore:

- Transmit cookies only over HTTPS in production and enable `Secure`.
- Enable `HttpOnly` to reduce the ability of JavaScript to read the cookie directly.
- Choose `SameSite` according to application flows and implement appropriate CSRF protection.
- Do not include session IDs in URLs, logs, analytics, error messages, or frontend source code.
- Do not generate IDs from user information or predictable sequential values.
- Protect logout endpoints with an appropriate HTTP method and CSRF policy; do not use arbitrary GET requests to end a session.
- After authentication, apply session fixation protection; on logout, delete the server-side session and expire the cookie.
- Do not accept a cookie merely because it is present; always let Spring Session look up the repository and the Security layer verify permissions.

`HttpOnly`, `Secure`, and `SameSite` reduce certain risks but do not replace XSS prevention, CSRF protection, transport security, authorization management, and session revocation.

## 11. Testing Cookie Receiving and Sending

Testing should verify both HTTP headers and repository state. Key cases include:

| Scenario | How to Test | Expected Result |
|---|---|---|
| Create new session | Send a request that creates a session and inspect `Set-Cookie` | Cookie exists with configured name and attributes |
| Subsequent request | Resend the cookie from the previous response | Repository restores the same session |
| No cookie | Send a request without a session cookie | Old session is not restored; only creates a session if requested by the application |
| Non-existent cookie ID | Send an ID not present in the repository | Not treated as authenticated |
| Invalidate | Log out and inspect response | Repository deletes session and response issues an expired cookie |
| Cookie path/domain | Send requests to different paths/hosts | Browser sends cookie only within configured scope |
| Secure | Test HTTPS and HTTP | Production cookie is sent only over HTTPS |
| SameSite | Test same-site and cross-site browser flows | Cookie is sent according to expected policy |
| Multiple instances | Create session on A, send cookie to B | B finds the same session in the shared repository |
| Rolling deployment | Send cookie created by old version to new version | Both versions read a compatible cookie format during transition |

Example Spring MVC test using MockMvc:

```java
@Test
void shouldReuseSessionWhenCookieIsSent() throws Exception {
    MvcResult first = mockMvc.perform(post("/cart"))
        .andExpect(status().isNoContent())
        .andReturn();

    Cookie sessionCookie = first.getResponse().getCookie("SESSION");
    assertNotNull(sessionCookie);

    mockMvc.perform(get("/cart")
            .cookie(sessionCookie))
        .andExpect(status().isOk());
}
```

The snippet is an illustrative skeleton; endpoints and statuses should match the real application. Integration tests should use a real Redis/JDBC repository or equivalent environment, then send the same cookie across two instances to verify the session is shared.

## 12. Common Errors and Troubleshooting

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Request does not send cookie | Wrong `Path`, `Domain`, `Secure`, or cookie expired | Check `Set-Cookie` and browser request conditions |
| Resolver cannot find ID | Cookie name mismatch or value cannot be parsed | Check `CookieSerializer` and `Cookie` header |
| Session lost on next request after login | Cookie not saved/sent, ID changed, or repository not shared | Check first response, next request, and repository |
| Cookie remains after logout | Resolver did not issue expired cookie or wrong path/domain | Check logout response and original cookie attributes |
| Multiple `SESSION` cookies exist | Old configuration created cookie with different path/domain | Inspect browser cookies and expire with exact scope |
| Cookie works over HTTP | Missing `Secure` or HTTPS proxy not recognized properly | Check TLS, forwarded headers, and serializer |
| Cross-site SSO fails | Incompatible `SameSite` or CORS credentials | Check `SameSite=None; Secure`, origin, and credentials |
| Instance A sees session but B does not | Different cookie resolver or repository configuration | Synchronize cookie name, serializer, namespace, and store |

## 13. Guidelines for Use

- Use `CookieHttpSessionIdResolver` to transmit session IDs via cookies in Servlet applications.
- Let the resolver read, issue, and expire cookies; let the repository store session data.
- Customize cookies with `CookieSerializer` when you only need to change the name, path, domain, or security flags.
- Only provide a custom resolver bean when you need to change the resolution mechanism; avoid registering competing resolvers.
- Use appropriate `Secure`, `HttpOnly`, and `SameSite` settings; production must use HTTPS.
- Synchronize cookie name, serializer, path/domain, and repository across all instances.
- Distinguish browser cookie lifetime from server-side session TTL.
- On logout, revoke the session in the repository and issue an expired cookie.
- Test `Set-Cookie` headers, `Cookie` headers, non-existent IDs, duplicate cookie names, and multi-instance flows.

`CookieHttpSessionIdResolver` connects the browser-side session identifier with `SessionRepository` on the server. When cookies are issued and read consistently, every instance can use the same session ID to look up session state in the shared data store. Cookie protection, TTL management, and session revocation still need to be configured and tested as separate parts of the authentication lifecycle.
