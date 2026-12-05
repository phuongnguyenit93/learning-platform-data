# CookieSerializer, DefaultCookieSerializer, and Servlet Configuration Scope

In a Spring Session application running on Servlet, the browser typically holds the session ID in a cookie and sends that cookie on subsequent requests. The cookie does not contain the entire session data; it carries an identifier so Spring Session can find the session in a repository such as Redis or JDBC. `CookieSerializer` defines how this cookie is read and written, while `DefaultCookieSerializer` is the built-in implementation for configuring the cookie name, domain, path, and security attributes.

Cookie configuration belongs to the HTTP integration layer of Spring Session. It affects every request using the cookie resolver within that Servlet application's scope. Therefore, it must be configured consistently across instances, account for reverse proxy effects, and be tested for both cookie creation and deletion.

## 1. What Does a Session Cookie Hold and Not Hold?

HTTP does not automatically remember state between requests. Servlet provides `HttpSession` for applications to store attributes such as a user ID or shopping cart ID. When using Spring Session, session data is stored in a repository. The browser only needs to send the session ID so the server can look up the data again.

Example response that may be sent:

```http
Set-Cookie: SESSION=eyJ...; Path=/; Secure; HttpOnly; SameSite=Lax
```

On the next request, the browser sends:

```http
Cookie: SESSION=eyJ...
```

The cookie value is a session identifier, not a copy of the session attributes. If someone else obtains a valid session ID, they can use that session with the user's permissions. Therefore, the cookie must be protected like a credential.

A new session ID may be issued after session creation or when a security mechanism rotates the ID, such as after authentication to prevent session fixation. The cookie serializer handles representing the ID in the cookie; it does not decide user access rights or replace authentication and authorization checks.

## 2. CookieSerializer and CookieHttpSessionIdResolver

Spring Session Servlet separates two responsibilities:

- `HttpSessionIdResolver` determines how to extract the session ID from the request and how to send or remove the ID in the response.
- `CookieSerializer` reads cookie values from the request and writes cookies to the response.

`CookieHttpSessionIdResolver` is the cookie-based resolver. It delegates cookie formatting to a `CookieSerializer`. `DefaultCookieSerializer` is the standard implementation allowing applications to configure cookie attributes without manually constructing `Set-Cookie` headers.

Typical methods of the serializer include:

| Component | Role |
|---|---|
| `readCookieValues(request)` | Reads one or more session cookie values from the request |
| `writeCookieValue(cookieValue)` | Writes a session cookie or session-deletion cookie to the response |
| `setCookieName(...)` | Selects the cookie name |
| `setCookiePath(...)` | Selects the path scope of the cookie |
| `setDomainName(...)` | Specifies the cookie domain |
| `setUseHttpOnlyCookie(...)` | Controls the HttpOnly attribute |
| `setUseSecureCookie(...)` | Controls the Secure attribute |
| `setSameSite(...)` | Controls the SameSite attribute |

Exact APIs may vary across Spring Session versions. When upgrading dependencies, consult the Javadoc and inspect the actual cookies in responses.

Simple processing flow:

```mermaid
sequenceDiagram
    participant B as Browser
    participant R as CookieHttpSessionIdResolver
    participant S as CookieSerializer
    participant F as SessionRepositoryFilter
    participant P as SessionRepository
    B->>F: Request with SESSION Cookie
    F->>R: Resolve session ID
    R->>S: Read cookie from request
    S-->>R: Session ID
    R-->>F: Session ID
    F->>P: Find session in repository
    P-->>F: Session
    F-->>B: Response and Set-Cookie when needed
```

If the application uses `HeaderHttpSessionIdResolver` to transmit the ID in a header instead of a cookie, `CookieSerializer` does not control that transmission mechanism. Verify which resolver is active before changing cookie settings.

## 3. Configuring DefaultCookieSerializer as a Bean

In a Spring Boot Servlet application using standard Spring Session configuration, you can provide a `CookieSerializer` bean to customize how cookies are written. For example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration(proxyBeanMethods = false)
public class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("APPSESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

When Spring Session uses the default `CookieHttpSessionIdResolver`, the standard integration configuration can pick up the application-provided serializer bean. Verify the actual behavior of the Boot/Spring Session version in use, especially if the application declares `HttpSessionIdResolver` manually or enables repository configuration explicitly.

If you create the resolver manually, you must attach the serializer to it:

```java
@Bean
HttpSessionIdResolver httpSessionIdResolver(CookieSerializer cookieSerializer) {
    CookieHttpSessionIdResolver resolver = new CookieHttpSessionIdResolver();
    resolver.setCookieSerializer(cookieSerializer);
    return resolver;
}
```

This resolver configuration is intended for cases where the application genuinely needs to provide its own resolver. Do not declare an extra resolver just to change the cookie name if the default resolver already uses the serializer bean. Having multiple resolvers or filters handling sessions can cause inconsistent cookie reading and deletion.

Cookie name, domain, path, and security policy should be treated as application-level configuration. If one application serves multiple endpoint groups with different cookie requirements, intentionally design separate resolvers and paths; do not expect a global serializer bean to vary automatically per controller.

## 4. Cookie Name and Avoiding Conflicts Between Applications

The default cookie name commonly used in Spring Session Servlet is `SESSION`. Applications can rename it, such as `APPSESSION` or `SHOPSESSION`, to avoid colliding with cookies from other applications on the same host and path.

Several situations where renaming is needed:

- Multiple independent applications running on the same domain.
- An application migrating from legacy container sessions that needs coexistence during migration.
- Multiple environments or applications sharing a test browser.
- Multiple applications on the same host with different repositories or authentication policies.

Cookies with the same name can exist on different paths. The browser may send multiple values with the same name in a single request; which value the server picks can lead to unpredictable behavior. Therefore, when changing `Path` or `Domain`, you need to delete the old cookie using the exact attributes with which it was previously issued.

Renaming a cookie does not change IDs in the repository and does not migrate existing sessions. When rolling out a rename, browsers continue sending the old name until the old cookie expires or is deleted. If you need to keep users logged in across the transition, plan for compatibility to read the old cookie and issue the new one; otherwise, users may have to log in again.

## 5. Domain and Path Determine Where the Browser Sends Cookies

### Domain

If `Domain` is not set, the cookie is typically a host-only cookie: the browser sends it only to the host that issued it. This is a good scope-limiting choice for a single application.

If you need to share the cookie across subdomains, you can set a shared domain such as `example.com` so the cookie is sent to matching hosts under that domain. Sharing sessions across multiple subdomains widens the scope where the session ID is transmitted, so only do this when the applications share a trust boundary and compatible authentication policies.

Example of fixed domain configuration:

```java
serializer.setDomainName("example.com");
```

Do not set an overly broad domain or use a public suffix domain. The cookie domain must belong to a domain under the application's control.

`DefaultCookieSerializer` may also support `setDomainNamePattern(...)` to extract the domain from the request hostname. This is useful when a single application serves multiple tenants via subdomains, but the regex must be restricted to allowed domains. Do not take an arbitrary domain from the Host header and issue cookies for it; validate hostnames at the reverse proxy and the application. Do not configure both a fixed domain and a pattern simultaneously if your API version treats them as mutually exclusive.

### Path

`Path` determines which request paths will send the cookie. Setting `/` causes the cookie to be sent across all paths on the host. If the application runs only under a specific context path, you can restrict the cookie to that context path.

Example:

```java
serializer.setCookiePath("/store");
```

Path helps limit where the cookie is sent, but it is not a security boundary replacing authorization. Another application on the same host should not be considered isolated solely because this application's cookie has a distinct path. Distinct cookie names, appropriate domains, and application isolation remain critical.

## 6. HttpOnly, Secure, and SameSite

These three attributes control how browsers handle cookies. They do not encrypt the session ID and do not replace HTTPS or CSRF protections.

### HttpOnly

`HttpOnly` instructs the browser not to allow standard JavaScript to read the cookie via `document.cookie`. This reduces the ability of JavaScript code to steal the session ID directly in some XSS scenarios.

`HttpOnly` should be enabled for session cookies. However, XSS can still make requests on the user's behalf within the browser, so output encoding, an appropriate Content Security Policy, and other XSS defenses are still required.

### Secure

`Secure` instructs the browser to send the cookie only over encrypted HTTPS connections. In production, session cookies should have this attribute.

It can be enabled explicitly:

```java
serializer.setUseSecureCookie(true);
```

If Secure is left to be inferred from the request, `DefaultCookieSerializer` may rely on whether the request is marked as secure. When TLS terminates at a reverse proxy, the backend application may receive internal HTTP connections and fail to recognize that the original request was HTTPS. In that case, cookies may lack the `Secure` attribute if the proxy is misconfigured.

There are two approaches:

- Enable Secure explicitly in production environments that always use HTTPS.
- Configure forwarded headers so the application recognizes the original protocol, trusting headers only when overwritten by a trusted reverse proxy.

Do not trust `X-Forwarded-Proto` from arbitrary clients. The reverse proxy must strip client-supplied values and set trusted headers itself. In local environments running HTTP only, explicit Secure configuration can prevent browsers from sending cookies; separate configuration per environment and test over HTTPS before deployment.

### SameSite

`SameSite` controls whether browsers send cookies in cross-site requests:

| Value | General Behavior | Common Scenarios |
|---|---|---|
| `Strict` | Restricts sending the cookie in most cross-site navigations | Applications that can accept a stricter user experience |
| `Lax` | Allows certain safe top-level cross-site navigations while restricting many other cross-site requests | Practical default suitable for many web applications |
| `None` | Allows sending the cookie in cross-site contexts if browser conditions are met | Certain cross-site frontend/API architectures or external integrations |

When using `SameSite=None`, modern browsers require the cookie to have `Secure`, meaning it must be sent over HTTPS. Setting `None` expands cross-site cookie transmission and requires careful CSRF evaluation.

Example explicit configuration:

```java
serializer.setSameSite("Lax");
```

`SameSite` does not replace CSRF tokens or origin validation. In particular, applications using cookies to authenticate state-changing requests still need a CSRF policy aligned with the security framework.

## 7. Base64 Encoding and Cookie Value Format

`DefaultCookieSerializer` has an option to Base64-encode the cookie value. This mechanism ensures the session ID is represented in a cookie-safe format and avoids certain special characters. Exact options and default values should be verified for your Spring Session version.

Do not manually decode or modify the session ID in JavaScript, reverse proxies, or other middleware. If you change the Base64 policy between versions, old cookies may no longer decode under the new policy. Plan deployments carefully and test with active sessions.

`jvmRoute` is a compatibility option for some legacy routing models, allowing a route suffix to be appended to the cookie value. When using a shared repository such as Redis or JDBC, the load balancer does not necessarily need route affinity to locate a session. Only enable a route suffix if your current architecture genuinely requires it and all instances understand that format.

Do not place business data, user info, or arbitrary tokens into the session cookie. The session cookie should carry only the identifier managed by Spring Session.

## 8. Cookie Lifetime Differs from Session Timeout

Two lifetimes must be distinguished:

- **Session timeout:** how long a server-side session may remain inactive before expiring. Spring Session stores this lifetime in the repository; Redis can use TTL, while JDBC manages timestamps and cleanup.
- **Cookie lifetime:** how long the browser keeps the cookie. Session cookies usually last for the browser session; persistent cookies have `Max-Age` or `Expires` to survive longer.

These two lifetimes do not automatically match. A cookie may still exist after the server-side session expires; in that case, the ID finds no valid session. Conversely, the browser may delete the cookie before the server-side session expires, leaving the session record until TTL or cleanup removes it.

Do not extend cookie lifetime as a substitute for server-side timeout mechanisms. If you need "remember me" functionality, use Spring Security's remember-me mechanism or an appropriate authentication policy, separate from the regular session identifier cookie.

On logout, the resolver writes an expired cookie so the browser deletes the session cookie, and the repository invalidates the session per the logout flow. The deletion cookie must match the name, domain, and path used when it was issued; if configuration changes without expiring cookies under the old attributes, the browser may retain the stale cookie.

## 9. Configuration Scope in Servlet Applications

`CookieSerializer` belongs to Spring Session's Servlet integration. The serializer bean is normally applied to the session cookie of `CookieHttpSessionIdResolver` in that application. This is application-level or context-level configuration, not automatic per-controller configuration.

A standard Spring Boot setup may combine:

- The Spring Session dependency matching the chosen repository.
- Redis or JDBC configuration.
- A `CookieSerializer` bean to control the cookie.
- `SessionRepositoryFilter` registered by Spring Session to replace the container session on the request.

The filter needs to run before filters that read `HttpSession`, especially Spring Security, so the entire processing chain uses the same session. If you register filters, resolvers, or listeners manually, check their order and avoid duplicate registration alongside auto-configuration.

Every instance in the same cluster must have compatible cookie configuration: cookie name, domain, path, SameSite, and value encoding. If app A issues `APPSESSION` but app B only reads `SESSION`, requests routed to B will not find the ID even if both point to Redis. If instances use different paths or domains, browsers may not send the cookie consistently.

This `CookieSerializer` applies only to Servlet. WebFlux applications use `WebSession` and the corresponding WebFlux resolver; do not use a Servlet serializer bean to control WebFlux cookies.

## 10. Cookies Behind a Reverse Proxy and Across Subdomains

In a common architecture, the browser connects via HTTPS to a load balancer or ingress, and then the proxy forwards the request to the Spring application. The application needs to know the original request was HTTPS to build cookies with the proper attributes.

Example:

```mermaid
flowchart LR
    B["Browser<br/>HTTPS"] --> P["Ingress / reverse proxy"]
    P -->|"Internal HTTP + trusted forwarded headers"| A["Spring app A"]
    P -->|"Internal HTTP + trusted forwarded headers"| C["Spring app B"]
    A --> R[("Redis / JDBC session store")]
    C --> R
```

If the proxy does not pass protocol information properly, the application may generate cookies without `Secure` when the serializer infers from the request. Configure a forwarded header strategy or set Secure explicitly in production, while restricting trusted header sources.

With multiple subdomains, decide whether the cookie belongs to a single host or is shared under a parent domain. Sharing cookies between `app.example.com` and `api.example.com` can be convenient, but it expands where the session ID is received. The applications must share a trust boundary, understand the same session, and have compatible security configurations. If sharing is not required, a host-only cookie offers a narrower scope.

## 11. Testing CookieSerializer

Tests should observe the `Set-Cookie` header actually returned by the application, because declaring a bean properly does not guarantee requests pass through the right resolver.

With MockMvc, you can verify basic attributes:

```java
MvcResult result = mockMvc.perform(post("/cart/item"))
        .andReturn();

String setCookie = result.getResponse().getHeader("Set-Cookie");

assertThat(setCookie).contains("APPSESSION=");
assertThat(setCookie).contains("Path=/");
assertThat(setCookie).contains("Secure");
assertThat(setCookie).contains("HttpOnly");
assertThat(setCookie).contains("SameSite=Lax");
```

This is an example of checking header strings. Depending on the Spring Framework version and test setup, a response may contain multiple `Set-Cookie` headers; in that case, fetch the specific cookie by name rather than assuming only one header exists.

Cases that should be tested:

1. Cookie is issued when the application first creates a session.
2. Subsequent requests send that cookie and the repository restores the same session.
3. Malformed cookies or non-existent session IDs are not treated as valid sessions.
4. `HttpOnly`, `Secure`, `SameSite`, `Path`, and `Domain` have the expected values.
5. Logout deletes the cookie using the exact name, domain, and path.
6. The session ID changes after authentication according to Spring Security's session fixation policy.
7. Two instances issue and read the same cookie format when sharing a repository.
8. Requests through an HTTPS reverse proxy generate Secure cookies properly.
9. Old cookies are handled properly during a name or domain transition.

MockMvc helps verify application behavior, but real browsers are needed to fully validate SameSite, Secure, and cookie storage policies. For cross-site architectures, run browser tests in an HTTPS environment equivalent to production.

## 12. Pre-Deployment Configuration Checklist

Before deploying Spring Session Servlet to production, confirm:

- The cookie contains only the session ID, no sensitive business data.
- The cookie name does not collide with other applications on the same host/path.
- Domain is restricted to the required scope; prefer host-only if subdomain sharing is unnecessary.
- Path reflects the application context and is not treated as an authorization control.
- `HttpOnly` is enabled for session cookies.
- `Secure` is enabled when production uses HTTPS.
- `SameSite` fits navigation and frontend/API flows; `None` is paired with Secure and proper CSRF protection.
- Forwarded headers are trusted only when arriving from a controlled proxy.
- Every instance shares the same repository and identical cookie configuration.
- Logout invalidates the server-side session and deletes the cookie with the exact domain/path/name.
- Server-side session timeout is configured independently of cookie lifetime.
- Creation, reading, ID rotation, logout, reverse proxy, and instance switching have all been tested.

`CookieSerializer` and `DefaultCookieSerializer` provide a clear configuration boundary between the server-side session ID and the browser-side cookie. Proper configuration ensures the browser sends the ID within the intended scope, protects the cookie with appropriate attributes, and allows multiple instances to read the same session. Ultimate effectiveness depends on the active resolver, repository, proxy configuration, browser policies, and how the application manages the authentication lifecycle.
