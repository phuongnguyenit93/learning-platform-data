# Cookies, Headers, and Selection Order When a Request Carries Multiple Identifiers

Spring Session needs to receive a session ID from each HTTP request to locate the corresponding session in the repository. For Servlet applications, session IDs are typically transmitted using cookies; some APIs or non-browser clients can transmit the ID via an HTTP header. Both transport mechanisms serve the same purpose: providing a server-side session lookup key. They do not create two different kinds of sessions, nor are they equivalent to JWTs.

When a request carries multiple session IDs—for example, both a `SESSION` cookie and an `X-Auth-Token` header—the application needs a clear selection rule. Spring Session expresses this rule through `HttpSessionIdResolver`: the resolver can return a prioritized list of IDs. `SessionRepositoryFilter` attempts to look up the session in list order and uses the first session ID found. If both IDs point to two valid sessions, this ordering determines which user becomes associated with the request.

Therefore, precedence order is a security and API design decision. You should not allow both cookies and headers to remain active without clearly defining conflict handling, how new sessions are issued, and how identifiers are cleared on logout.

## 1. Role of `HttpSessionIdResolver`

### 1.1. The Resolver Contract

Spring Session Servlet uses the `org.springframework.session.web.http.HttpSessionIdResolver` interface to read and write session IDs in HTTP requests/responses. The contract defines three operations:

| Method | Responsibility |
|---|---|
| `resolveSessionIds(request)` | Reads one or more session IDs from the request, returning a list in priority order. |
| `setSessionId(request, response, sessionId)` | Sends a new session ID back to the client using the transport method managed by the resolver. |
| `expireSession(request, response)` | Clears or expires the client-side identifier when the session is invalidated. |

The resolver only handles exchanging the ID. It does not validate passwords, make authorization decisions, or store session data. Once an ID is obtained, `SessionRepositoryFilter` uses the repository to find the session; Spring Security handles authentication and authorization as configured.

### 1.2. Request Processing Flow

```mermaid
flowchart TD
    A[HTTP request] --> B[HttpSessionIdResolver]
    B --> C[Ordered list of session IDs]
    C --> D[SessionRepositoryFilter]
    D --> E{Valid session found?}
    E -->|Current ID not found| F[Try next ID]
    F --> D
    E -->|Yes| G[Attach session to request]
    E -->|No valid IDs left| H[Request has no session]
    G --> I[Spring Security and application process request]
    H --> I
```

`resolveSessionIds` can return multiple IDs. Under Spring Session's contract, list order matters: the filter tries each ID in turn and uses the first one found in the repository. An invalid, non-existent, or expired ID can be skipped to try the next ID. If no ID yields a session, the request proceeds with no active session; the application creates a new session only when a component explicitly requests one.

This does not mean Spring Session automatically reads both cookies and headers in every configuration. Whichever resolver is configured dictates which ID source is read. The default cookie resolver reads only its cookie; a header resolver reads only its designated header. To combine two sources, the application must provide a resolver with combined behavior or choose based on request type.

## 2. Identification via Cookies

### 2.1. `CookieHttpSessionIdResolver`

`CookieHttpSessionIdResolver` is the common resolver for browser-based web applications. It reads the session ID from a cookie and issues the cookie via the `Set-Cookie` header when sending an ID back to the client. The resolver uses a `CookieSerializer`—by default `DefaultCookieSerializer`—to control the cookie name and attributes such as `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path`.

Configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
public class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("SESSION");
        serializer.setCookiePath("/");
        serializer.setUseSecureCookie(true);
        serializer.setUseHttpOnlyCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

Browsers automatically send cookies matching host, path, scheme, and `SameSite` policy. This is convenient for web apps, yet it is also why CSRF protection is necessary: browsers can attach cookies automatically to requests initiated by external sites. `Secure` and `HttpOnly` do not replace CSRF protection.

### 2.2. When Are Cookies Appropriate?

Cookies fit when the primary client is a browser and the application needs to maintain login state across navigations. Best practices:

- Use HTTPS and enable `Secure` in production.
- Enable `HttpOnly` on cookies carrying session IDs so JavaScript cannot read the credential directly.
- Choose `SameSite` based on login flows and cross-site integrations.
- Restrict `Domain` so cookies are not shared broadly across subdomains unless required.
- Set `Path` to match the application scope, without treating `Path` as a security boundary.
- Keep CSRF protection enabled for state-changing requests.

A cookie storing a session ID is a credential. Never write cookie values into logs, URLs, or error messages. On logout, the resolver must issue an expired cookie so the browser stops sending the ID; the repository must also invalidate the server-side session.

## 3. Identification via HTTP Headers

### 3.1. `HeaderHttpSessionIdResolver`

`HeaderHttpSessionIdResolver` reads the session ID from a configured HTTP header. Spring Session provides the `xAuthToken()` factory method for the `X-Auth-Token` header; a custom header name can also be passed via the constructor.

Example using the `X-Session-Id` header:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.HeaderHttpSessionIdResolver;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
public class HeaderSessionConfiguration {

    @Bean
    HttpSessionIdResolver httpSessionIdResolver() {
        return new HeaderHttpSessionIdResolver("X-Session-Id");
    }
}
```

Or using the factory's default header:

```java
@Bean
HttpSessionIdResolver httpSessionIdResolver() {
    return HeaderHttpSessionIdResolver.xAuthToken();
}
```

With this resolver, the server reads the session ID from the header and returns the ID in the corresponding response header when creating a session. The client must actively store the ID and send it back on subsequent requests. Browsers do not attach custom headers automatically the way they send cookies; JavaScript or the client application must set the header.

### 3.2. A Header Resolver Does Not Turn a Session into a JWT

A session ID in a header remains an identifier for a server-stored session. Requests carrying that ID still require the repository to look up session state. This is a stateful model, even though the ID travels in a header rather than a cookie.

A JWT bearer token is a different kind of credential: the token carries claims and is verified via its signature along with claims like issuer, audience, and expiration. Do not place a JWT in the `X-Auth-Token` header expecting it to become a Spring Session ID automatically. If an API uses JWTs, it typically configures Spring Security OAuth2 Resource Server with `Authorization: Bearer ...`; if an API uses Spring Session, the header must carry an actual session ID that the repository can look up.

### 3.3. When Are Headers Appropriate?

A header resolver can suit native apps, devices, service clients, or API clients that manage credentials themselves. It avoids browsers automatically sending cookies on every request, though it does not create end-to-end security by itself.

If an SPA's JavaScript stores the session ID in memory or web storage, XSS can read and exfiltrate the ID. If a browser client uses a custom header, configure CORS for allowed origins and headers; never enable `Access-Control-Allow-Origin: *` alongside credentials arbitrarily. Headers lack built-in `Secure`, `HttpOnly`, or `SameSite` flags; credential storage and transmission fall on the client and application protocol.

## 4. A Single Request Carrying Multiple Session IDs

### 4.1. Ordered List of IDs

The `HttpSessionIdResolver.resolveSessionIds` contract allows returning multiple IDs. For instance, a custom resolver might read the ID from a header first and then fall back to cookies:

```java
List<String> resolveSessionIds(HttpServletRequest request) {
    List<String> ids = new ArrayList<>();

    String headerId = request.getHeader("X-Session-Id");
    if (headerId != null && !headerId.isBlank()) {
        ids.add(headerId);
    }

    ids.addAll(this.cookieResolver.resolveSessionIds(request));
    return ids;
}
```

This snippet illustrates the algorithm of a custom resolver, not a complete bean. You must also implement `setSessionId` and `expireSession` under the same policy. In this example, the header has higher priority than the cookie. If the header ID is missing or expired, the filter tries the cookie ID. If both IDs are valid and point to two different sessions, the session from the header is chosen first.

If you reverse the order:

```java
ids.addAll(this.cookieResolver.resolveSessionIds(request));
if (headerId != null && !headerId.isBlank()) {
    ids.add(headerId);
}
```

then the cookie takes precedence. Ordering is not merely a convenience for reading; it determines which principal and `SecurityContext` get attached to the request. Choose the order based on product requirements and the trust level of each source, not on whether the header or cookie seems newer.

### 4.2. Behavior Matrix When Two IDs Are Present

Suppose the resolver returns `[headerId, cookieId]`:

| Header ID | Cookie ID | Lookup Result | ID Used |
|---|---|---|---|
| Absent | Valid | Session found via cookie | Cookie ID |
| Valid | Absent | Session found via header | Header ID |
| Non-existent | Valid | Header not found, falls back to cookie | Cookie ID |
| Expired | Valid | Header has no session, falls back to cookie | Cookie ID |
| Valid | Valid, same session | Header found first | Header ID (same session) |
| Valid | Valid, two different sessions | Header found first | Header ID; cookie ignored |
| Invalid | Invalid | No session found | Request has no current session |

The case where both IDs are valid yet belong to two different users should be treated as an identifier conflict. Even though resolver order decides which ID is used, silently accepting one of them can mislead the client about identity, cause transaction bugs, or open an attack vector if one channel has weaker controls. For systems serving multiple client types, it is generally better to choose the identifier source by route or reject requests containing conflicting identifiers.

### 4.3. There Is No Automatic "Header Always Wins Over Cookie" Rule

Spring Session does not apply a global default rule that headers take precedence over cookies. The outcome depends on whichever resolver bean is active and the list of IDs it returns.

- When using `CookieHttpSessionIdResolver`, the `X-Session-Id` header is not read by this resolver.
- When using `HeaderHttpSessionIdResolver`, the `SESSION` cookie is not read by this resolver.
- When using a custom resolver combining both sources, list order is determined by the application.

Therefore, having both a cookie and a header on a request does not mean the filter automatically picks the header. Inspect the actual `HttpSessionIdResolver` bean and its `resolveSessionIds` behavior.

## 5. Designing Policies for Browsers and APIs

### 5.1. Prefer Separation by Client Type

An application may serve both a browser UI and APIs for devices/services. A clear approach is selecting the identifier channel by route or client type:

| Request Group | Identifier Channel | Policy |
|---|---|---|
| `/web/**` from browsers | `SESSION` cookie | `Secure`, `HttpOnly`, `SameSite` cookie; keep CSRF protection enabled |
| `/api/**` from controlled clients | `X-Session-Id` header | Client stores and sends ID explicitly; restrict CORS/origins and protect credentials |
| Stateless APIs using OAuth2/OIDC | `Authorization: Bearer` | Use Spring Security Resource Server to verify JWT or opaque tokens; do not treat tokens as session IDs |

Separating channels prevents a single request from accidentally carrying both a logged-in browser user's cookie and an API client's session ID. If a single `SessionRepositoryFilter` uses one shared resolver across the application, you can write a resolver that routes by path or client policy, ensuring consistent behavior across all routes.

### 5.2. Example Selecting the Resolver by Route

The code below illustrates selecting the ID source by route. `setSessionId` must also emit the ID on the selected channel; `expireSession` clears identifiers on both channels so no stale ID causes conflicts.

```java
import java.util.List;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.session.web.http.CookieHttpSessionIdResolver;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.HeaderHttpSessionIdResolver;
import org.springframework.session.web.http.HttpSessionIdResolver;

public class RouteAwareSessionIdResolver implements HttpSessionIdResolver {

    private final CookieHttpSessionIdResolver cookieResolver;
    private final HeaderHttpSessionIdResolver headerResolver =
        new HeaderHttpSessionIdResolver("X-Session-Id");

    public RouteAwareSessionIdResolver(CookieSerializer cookieSerializer) {
        this.cookieResolver = new CookieHttpSessionIdResolver();
        this.cookieResolver.setCookieSerializer(cookieSerializer);
    }

    private boolean isApiRequest(HttpServletRequest request) {
        return request.getRequestURI().startsWith(request.getContextPath() + "/api/");
    }

    @Override
    public List<String> resolveSessionIds(HttpServletRequest request) {
        return isApiRequest(request)
            ? this.headerResolver.resolveSessionIds(request)
            : this.cookieResolver.resolveSessionIds(request);
    }

    @Override
    public void setSessionId(HttpServletRequest request, HttpServletResponse response, String sessionId) {
        if (isApiRequest(request)) {
            this.cookieResolver.expireSession(request, response);
            this.headerResolver.setSessionId(request, response, sessionId);
        }
        else {
            this.headerResolver.expireSession(request, response);
            this.cookieResolver.setSessionId(request, response, sessionId);
        }
    }

    @Override
    public void expireSession(HttpServletRequest request, HttpServletResponse response) {
        this.cookieResolver.expireSession(request, response);
        this.headerResolver.expireSession(request, response);
    }
}
```

Register this resolver class as a bean for `SessionRepositoryFilter` to use:

```java
@Configuration
public class SessionIdResolverConfiguration {

    @Bean
    HttpSessionIdResolver httpSessionIdResolver(CookieSerializer cookieSerializer) {
        return new RouteAwareSessionIdResolver(cookieSerializer);
    }
}
```

The example above illustrates a route policy and must be tested against your Spring Session version and actual cookie serializer configuration. In production systems, avoid naive `startsWith` checks if paths can be spoofed or the application has complex context paths; use route matching rules consistent with your security matchers. You can configure the resolver via dependency injection to reuse the same `CookieSerializer` configured for the application.

This pattern reads only one source per route, so if an `/api/**` request sends both a cookie and a header, the header is used and the cookie is ignored. This is usually easier to reason about than implicit fallback. If the product truly needs multi-source fallback, explicitly define both the order and conflict-handling rules.

### 5.3. If Fallback Is Needed, Define the Complete Rule Set

A combined cookie/header resolver needs to decide at least four things:

1. Session lookup order: header first or cookie first?
2. When both IDs are valid but different, prefer one source or reject the request?
3. When creating a new session, does the response send the ID via cookie, header, or a route-dependent channel?
4. On logout or invalidation, does the resolver clear both identifiers or only the channel used?

For sensitive systems, the safer option is usually rejecting requests with two conflicting IDs rather than silently falling back. Rejection should happen in a filter/adapter capable of returning a clear HTTP error before `SessionRepositoryFilter` uses a session, or inside a custom resolver using an application-controlled error mechanism. Do not rely on "first ID wins" as a substitute for handling business conflicts.

## 6. Creation, ID Rotation, and Logout

### 6.1. `setSessionId`

When a new session is created or the session ID changes, Spring Session calls `setSessionId` to send the identifier back to the client. The resolver must send the ID over the exact channel the client will use on the next request.

For a cookie resolver, this emits `Set-Cookie`. For a header resolver, this sets the response header. For a combined resolver, define a canonical channel policy: for example, browser routes emit only cookies, API routes emit only headers. Avoid blindly emitting the same ID on multiple channels because clients might store two copies and send both back on later requests.

### 6.2. `expireSession`

When a session is invalidated, the resolver must clear the client-side identifier. A cookie resolver issues an expired cookie; a header resolver can emit an empty header per its convention. A combined resolver must clear every channel on which it could have issued an ID; otherwise, an old ID may persist in requests and trigger unintended fallback.

Deleting the cookie or header on the client only removes the client copy of the identifier. The application must still invalidate the session in the shared repository so other instances cannot keep accepting the old session ID.

### 6.3. Session Fixation

After authentication, Spring Security may rotate the session ID to protect against session fixation. The resolver must support delivering the new ID over the right transport channel. If a custom resolver emits the new ID in a cookie while the next request prioritizes an old header, the application may keep using the old ID or land in a different session. Test ID rotation together with your resolver and ensure old identifiers are invalidated according to policy.

## 7. Security When Using Multiple Identifier Channels

### 7.1. Cookies and CSRF

Cookies are attached automatically by browsers, so a request can carry a session ID even when the user did not explicitly set a header. When authentication relies on cookies, keep CSRF protection enabled for state-changing requests. `SameSite` is an additional mitigation layer, not a replacement for CSRF tokens in all scenarios.

### 7.2. Headers and CORS

Custom headers like `X-Session-Id` may require a CORS preflight when sent from another browser origin. Allow only required origins and required headers. CORS is not an authentication mechanism; the server must still verify the session ID and check permissions. Never arbitrarily reflect the `Origin` value or allow all origins with credentials.

### 7.3. The Session ID Is a Bearer Credential

Anyone possessing a valid session ID can attempt to use the corresponding session. For cookies, use appropriate `Secure`, `HttpOnly`, `SameSite` flags, and HTTPS. For headers, avoid writing IDs to logs, URLs, or unprotected local storage; transmit only over TLS and protect client credential storage. Never share a single long-lived session ID across untrusted clients.

### 7.4. Do Not Mix Session IDs with Bearer Tokens

The `Authorization: Bearer` header is normally reserved for OAuth2/OIDC access tokens. `X-Session-Id` or `X-Auth-Token` in Spring Session can carry an opaque session ID. The header name does not define the credential's nature; how the server verifies it does. Use clear naming and ensure a resolver never accidentally treats a JWT as a session ID.

## 8. Testing Priority Order and Conflicts

Test the resolver at three levels: unit tests for reading the ID list, integration tests for filter session lookup, and HTTP tests for response headers/cookies.

### 8.1. Unit Test Matrix

For a resolver returning `[headerId, cookieId]`, verify:

| Case | Expected Result |
|---|---|
| Header only | List contains header ID |
| Cookie only | List contains cookie ID |
| Both present | List preserves the defined priority order |
| Empty or whitespace-only header | Empty ID is not added to the list |
| Cookie has the same ID as header | Duplicate ID can be deduplicated to avoid redundant lookups |
| Invalid cookie/header value | Value is not used for authentication; repository finds nothing or request is rejected per policy |

### 8.2. Integration Tests with the Repository

Create two separate sessions, e.g., `session-web` belonging to Alice and `session-api` belonging to Bob. Send a request with a cookie pointing to Alice and a header pointing to Bob. If the resolver returns the header first, the filter will bind Bob's session when both IDs are valid. If it returns the cookie first, the filter will bind Alice's session.

This test proves that ordering affects identity. For applications that do not want such behavior, verify that the resolver rejects requests carrying two different valid IDs or reads only one source per route.

### 8.3. Testing Session Creation and Logout

Inspect responses when creating a new session: the cookie resolver must emit `Set-Cookie` with the proper flags; the header resolver must emit the response header under the configured name. After logout, verify the client receives the identifier-clearing directive and the repository no longer returns a session when looking up the old ID. With a combined resolver, verify both cookie and header are cleared.

### 8.4. Multi-Instance Testing

When using a shared Redis/JDBC repository, send the first request through instance A and the next request through instance B using the same session ID. Then repeat with both cookies and headers. Instance B must locate the exact session from the shared repository. Also test scenarios where one ID is expired while the other is valid, two conflicting valid sessions, logout on A followed by sending the old ID to B, and session ID rotation after authentication.

## 9. Common Issues and Resolutions

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Sending header still causes server to create a new session | `CookieHttpSessionIdResolver` is active with no header resolver | Check the actual `HttpSessionIdResolver` bean |
| Sending cookie fails to load session on API | `HeaderHttpSessionIdResolver` is active and reads only headers | Select the proper resolver or route sources by path |
| Both cookie and header present, wrong user selected | Unsuitable ID list order or both IDs are valid | Inspect `resolveSessionIds`, define a canonical source, and reject conflicts if needed |
| Requests still authenticate after logout | Only cleared cookie/header without invalidating repository, or custom resolver cleared only one channel | Invalidate session server-side and expire every channel that could issue IDs |
| Session fixation protection drops the session | Resolver failed to deliver the new ID over the channel the client uses | Test `setSessionId` after ID rotation and invalidate the old ID |
| Header session ID leaked | Logging headers, plain HTTP transport, or insecure client storage | Mask headers in logs, enforce TLS, and protect client credentials |
| Browser API hit by CSRF | Switched session ID to header while cookies still auto-send or CORS is too broad | Separate auth channels, keep CSRF protection, and restrict origins |
| Instances interpret IDs differently | Inconsistent resolver config, cookie/header names, or versions | Standardize configuration across all instances |

## 10. Selection and Implementation Workflow

When designing session ID transport, follow this sequence:

1. Identify whether clients are browsers, native apps, or service-to-service callers.
2. Choose a cookie resolver for browser sessions or a header resolver for clients managing headers explicitly.
3. If both are needed, clearly define which routes use which source or define an ordered fallback list.
4. Decide how to handle two valid IDs belonging to different sessions; for sensitive flows, prefer rejecting conflicts.
5. Implement `setSessionId` to emit new IDs on the right channel and `expireSession` to clear all relevant channels.
6. Preserve cookie flags and CSRF protection for browsers; protect header credentials and CORS for APIs.
7. Test session fixation, logout, expired IDs, two simultaneously valid IDs, and cross-instance routing.
8. Keep resolver and repository configurations synchronized across the entire cluster.

Cookies and headers are two ways of transporting the same session ID. `HttpSessionIdResolver` determines where IDs are read from, the order in which they are tried, how new IDs are returned, and how identifiers are cleared. When a request carries multiple IDs, Spring Session follows the order in the list supplied by the resolver and selects the first ID found in the repository. Applications must make this rule explicit, testable, and aligned with the trust level of each client.

## References

- [Spring Session API — HttpSessionIdResolver](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/HttpSessionIdResolver.html)
- [Spring Session API — CookieHttpSessionIdResolver](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/CookieHttpSessionIdResolver.html)
- [Spring Session API — HeaderHttpSessionIdResolver](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/HeaderHttpSessionIdResolver.html)
- [Spring Session — Guide to Transmitting Session IDs via Headers](https://docs.spring.io/spring-session/reference/guides/java-rest.html)
