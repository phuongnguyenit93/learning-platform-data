# Secure, HttpOnly, and the Protection Limits of Each Attribute

Spring Session typically sends the session ID to the browser in a cookie. On subsequent requests, the browser automatically sends cookies matching its domain, path, and security policies. This cookie is the key the server uses to find the corresponding session in the repository, so configuring cookie attributes directly affects resilience against session ID theft and session hijacking.

Three commonly discussed attributes are `Secure`, `HttpOnly`, and `SameSite`. They protect against different situations:

- `Secure` restricts cookie transmission to secure HTTPS connections.
- `HttpOnly` prevents browser-side JavaScript from reading the cookie via APIs such as `document.cookie`.
- `SameSite` controls whether the browser sends the cookie on requests originating from another site, helping reduce certain forms of CSRF.

No single attribute protects the entire application. Cookie configuration must be combined with HTTPS, XSS prevention, CSRF protection, session lifecycle management, and Spring Security's authentication policies. This lesson focuses on session cookies in Servlet applications using Spring Session, where sessions are managed independently of a single server and can be stored in Redis or JDBC.

## 1. Session Cookies and Session IDs

### 1.1. How Do the Browser and Server Exchange Cookies?

When an application creates a session, Spring Session needs to pass an identifier for the browser to send back on later requests. With the default cookie mechanism, the server returns a `Set-Cookie` header; the browser stores the cookie and automatically sends a `Cookie` header when a request satisfies the cookie's conditions.

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant App as Spring Application
    participant Repo as SessionRepository
    Browser->>App: First request
    App->>Repo: Create and save session
    Repo-->>App: Session ID
    App-->>Browser: Set-Cookie: SESSION=...
    Browser->>App: Subsequent request + Cookie: SESSION=...
    App->>Repo: Find session by ID
    Repo-->>App: Session data
    App-->>Browser: Response
```

A cookie should usually carry only a random session ID, not personal information, roles, passwords, or business data. Session data is stored on the server side in the repository. When using a shared Redis or JDBC store, multiple instances can look up the same session ID and retrieve the same session state.

### 1.2. Session Cookie vs. Session Data

The cookie and the server-side session have separate lifecycles:

| Component | Role | Example |
|---|---|---|
| Session ID | Key for looking up the session | Random value in the `SESSION` cookie |
| Session repository | Stores session state and expiration | Redis or JDBC table |
| Cookie `Max-Age`/`Expires` | Controls how long the browser keeps the cookie | Cookie persists for 8 hours |
| Session inactivity timeout | Controls how long the server accepts an inactive session | 30 minutes |

A cookie still present in the browser does not mean the session is still valid. If the repository has already marked the session expired or deleted it, the old session ID cannot restore the session. Conversely, the browser may delete the cookie before the server-side session data is cleaned up.

### 1.3. Cookies Are Not for Storing Application Secrets

Cookie values can be observed in DevTools, in user proxy tools, or in transit if HTTPS is not used. `HttpOnly` only restricts JavaScript from reading the cookie; it does not encrypt the cookie value. Do not place long-lived access tokens, refresh tokens, personally identifiable information, or sensitive data into a session cookie unless required by design and adequately protected.

The session ID must be unpredictable, sufficiently random, and rotated according to session fixation protection policies. After successful authentication or privilege elevation, Spring Security should apply an appropriate session fixation protection strategy so an attacker cannot force a user to keep using a pre-known session ID.

## 2. The `Secure` Attribute

### 2.1. What Does Secure Protect?

When a cookie has the `Secure` attribute, the browser sends the cookie only over connections considered secure, typically HTTPS. If a user accesses the same application over plain HTTP, the browser does not send the `Secure` cookie in that request. This reduces the risk of the session ID being intercepted on the network when transmitted over an unencrypted connection.

Example header:

```http
Set-Cookie: SESSION=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

`Secure` does not encrypt data already stored in Redis/JDBC, does not protect a compromised computer or browser, and does not automatically redirect HTTP to HTTPS. Applications still need to enable TLS, redirect HTTP to HTTPS at the appropriate layer, configure proxies securely, and avoid serving sensitive URLs or resources over HTTP.

### 2.2. Configuration in Spring Session

For Servlet applications using Spring Session, you can provide a `CookieSerializer` bean to configure the session cookie. `DefaultCookieSerializer` lets you set commonly used attributes:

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

In this example, the cookie is always marked `Secure`. This is the right choice when the environment is served over HTTPS. If the development environment runs HTTP only, the browser will not send this cookie over HTTP and requests may repeatedly create new sessions. Use HTTPS in development or separate configurations per profile; never let a production profile accidentally disable `Secure`.

Spring Session can infer the Secure attribute from the request in some configurations if not forced. When the application runs behind a reverse proxy or load balancer, configure forwarded header handling properly and trust headers only from trusted proxies. If the application detects the HTTPS status incorrectly, the cookie may be issued without `Secure` or marked incorrectly. For production setups requiring certainty, inspect the actual `Set-Cookie` header along the proxy path.

### 2.3. Limits of Secure

`Secure` only governs the transport condition for sending the cookie. It does not prevent malware on the user's device from reading cookies via tools with browser access, does not prevent XSS from performing actions on the user's behalf, and does not protect the cookie if the application accidentally exposes sensitive data in URLs or logs. Treat it as a transport protection layer, always paired with HTTPS and other application defenses.

## 3. The `HttpOnly` Attribute

### 3.1. What Does HttpOnly Protect?

When a cookie has the `HttpOnly` attribute, JavaScript running on the page cannot read the cookie value via `document.cookie` or standard browser script APIs. This reduces the ability of XSS scripts to directly read the session ID and exfiltrate it.

Example cookie:

```http
Set-Cookie: SESSION=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

For session cookies managed by Spring Session, `HttpOnly` should generally be enabled. This cookie is a credential used to continue a session, and there is no reason for the application's JavaScript code to read its raw value.

### 3.2. HttpOnly Does Not Prevent XSS from Taking Actions

A critical limitation is that the browser still automatically sends `HttpOnly` cookies when JavaScript makes matching requests to the application. Malicious scripts cannot read the session ID, yet they can still invoke `fetch`, submit forms, or manipulate the UI on the user's behalf if XSS executes within the application's origin.

For instance, a malicious script can send requests to change an email address or initiate a transaction if endpoints lack appropriate protections. Therefore, `HttpOnly` reduces direct cookie theft but does not fix XSS.

To mitigate XSS, perform context-aware output encoding, validate and sanitize user-supplied HTML, avoid dangerous DOM APIs when unnecessary, apply an appropriate Content Security Policy (CSP), and keep client-side libraries updated. These measures complement `HttpOnly` rather than replacing it.

### 3.3. When Should HttpOnly Not Be Enabled?

Some cookies are designed to be read by JavaScript, such as certain CSRF token cookie implementations for SPAs. Those cookies may need to be script-accessible by design. Do not apply an `HttpOnly` rule mechanically to every cookie in the application.

Classify cookies by purpose:

- Session ID cookie: should normally have `HttpOnly`.
- Cookie holding a CSRF token that JavaScript needs to read: may need `HttpOnly` omitted, depending on the CSRF integration approach.
- Non-sensitive UI preference cookies: decide based on client-reading needs and security policy.

Do not use the same cookie for both the session ID and the CSRF token just to reduce the number of cookies. The two values have different roles and protection requirements.

## 4. The `SameSite` Attribute and Its Relationship to CSRF

Although this lesson focuses on `Secure` and `HttpOnly`, understanding `SameSite` prevents confusing those two attributes with CSRF protection.

`SameSite` controls whether the browser sends cookies in certain cross-site contexts. Common values:

| Value | General Behavior | Considerations |
|---|---|---|
| `Strict` | Restricts cookies in requests originating from another site | Stronger protection in many CSRF flows, but can disrupt navigation from external links or federated login flows |
| `Lax` | Allows cookies in some safe top-level navigations, restricts many other cross-site requests | Usually a reasonable starting point for standard web applications |
| `None` | Allows cookies to be sent in cross-site contexts subject to other rules | Modern browsers require `SameSite=None` cookies to have `Secure` |

SameSite is not a complete CSRF defense system. How sites, subdomains, schemes, and navigation flows are evaluated can create non-obvious edge cases. If the application uses cookies for authentication, keep Spring Security's CSRF protection enabled for state-changing requests and configure appropriate tokens.

Some systems involve login via an identity provider, iframes, payment gateways, or frontends and backends on different sites. Those flows may require `SameSite=None; Secure`. Test on target browsers and restrict CORS, origins, redirect URIs, and CSRF according to the integration model.

### 4.1. Configuring SameSite in Spring Session

With `DefaultCookieSerializer`, you can set:

```java
serializer.setSameSite("Lax");
```

Choose `Strict`, `Lax`, or `None` based on the application's actual login and request flows. Do not set `None` if the cookie is not issued over HTTPS; modern browsers will reject cross-site cookies without `Secure`.

### 4.2. What Do HttpOnly, Secure, and CSRF Solve?

| Measure | Primary Risk Reduced | Does Not Fully Solve |
|---|---|---|
| `Secure` | Cookie sent over plain HTTP | XSS, compromised devices, session fixation |
| `HttpOnly` | JavaScript directly reading the cookie | XSS scripts sending requests with auto-attached cookies |
| `SameSite` | Certain cross-site requests carrying cookies | All forms of CSRF, XSS, or malicious same-site requests |
| CSRF tokens and origin checks | Forged state-changing requests | XSS reading tokens or acting within a valid origin |
| HTTPS | Eavesdropping/tampering on data in transit | XSS, CSRF, data exposure in logs or endpoint devices |

## 5. Other Cookie Attributes to Understand

### 5.1. `Domain`

If `Domain` is not set, the cookie is typically a host-only cookie and sent only to the host that issued it. If `Domain=example.com` is set, the cookie can be sent to matching subdomains such as `app.example.com` and `admin.example.com`.

Sharing cookies across multiple subdomains may be necessary in a system, but it also widens the set of hosts that can receive the cookie. A weakly secured or compromised subdomain can increase risk for shared cookies. Omit `Domain` unless there is an explicit sharing requirement; avoid setting an overly broad parent domain.

`DefaultCookieSerializer` supports configuring a fixed domain or a domain pattern. If using `setDomainNamePattern`, verify the regular expression matches only the intended hosts and does not accidentally share cookies with other environments.

### 5.2. `Path`

`Path` determines the request path scope for which the browser sends the cookie. `Path=/` makes the cookie valid across the entire application; a narrower path may suit an application deployed under a distinct context path.

Path is not a strong security boundary between applications on the same host. Do not rely on `Path` to isolate applications with different trust levels. Use separate hosts or appropriate cookie prefixes when a clearer boundary is needed.

### 5.3. `Max-Age` and `Expires`

These two attributes control how long the browser keeps the cookie. Cookies without `Max-Age` or `Expires` are typically session cookies, though browser session-restore behavior can keep cookies alive across browser restarts depending on the browser and settings.

Do not equate cookie lifetime with server-side session timeout. For example, a cookie may be stored for 8 hours while the session repository only accepts a session for 30 minutes of inactivity. After the session expires, the old cookie may still be sent, but the server finds no valid session.

### 5.4. The `__Host-` Prefix

Browsers supporting cookie prefixes can enforce extra rules for cookies whose names start with `__Host-`: the cookie must have `Secure`, must have `Path=/`, and must not set `Domain`. This prefix helps reduce certain risks of cookie overwriting from subdomains or other paths.

Example:

```http
Set-Cookie: __Host-SESSION=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

In Spring Session, you can set the cookie name:

```java
serializer.setCookieName("__Host-SESSION");
serializer.setCookiePath("/");
serializer.setUseSecureCookie(true);
serializer.setUseHttpOnlyCookie(true);
serializer.setSameSite("Lax");
```

Do not configure `Domain` together with the `__Host-` cookie prefix. If the application needs cookies for subdomains or a context path narrower than `/`, this prefix may not be suitable.

## 6. Configuring Session Cookies in Spring Session

### 6.1. Declaring `CookieSerializer`

Spring Session Servlet uses `HttpSessionIdResolver` to read and write the session ID. Default cookie configuration typically goes through `CookieHttpSessionIdResolver` with `DefaultCookieSerializer`. Applications can provide a `CookieSerializer` bean to customize the cookie name and attributes.

Example production configuration running HTTPS:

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
        serializer.setCookieName("__Host-SESSION");
        serializer.setCookiePath("/");
        serializer.setUseSecureCookie(true);
        serializer.setUseHttpOnlyCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

This example does not set `Domain`, matching the `__Host-` rules. If deploying under a context path or needing to share cookies across subdomains, re-evaluate cookie name, path, and domain before using this prefix.

### 6.2. Cookie Serializer and Header Resolver

`CookieSerializer` applies only when the session ID is transmitted via cookies. Spring Session also supports resolvers that transmit session IDs via headers, such as `HeaderHttpSessionIdResolver`. With a header resolver, the browser or client must send the header itself according to the application protocol; cookie attributes such as `Secure`, `HttpOnly`, and `SameSite` do not apply to that header.

Do not switch to a header resolver merely to avoid cookie configuration. Choose the session ID transport mechanism based on client type, CSRF model, credential storage capabilities, and how APIs are invoked. For browser cookie authentication, maintain appropriate CSRF protections.

### 6.3. Relationship to Spring Boot Configuration

Spring Boot has cookie properties for Servlet container sessions, such as `server.servlet.session.cookie.*`. When Spring Session replaces `HttpSession` management via `SessionRepositoryFilter`, the session ID cookie is handled by Spring Session's resolver/serializer. How Spring Boot maps server properties to the cookie serializer can vary by version and auto-configuration.

Therefore, verify the documentation for your exact Spring Boot/Spring Session version and inspect the actual `Set-Cookie` header in the running environment. If you declare a custom `CookieSerializer` bean, treat it as the direct configuration source for the Spring Session cookie and avoid assuming that Servlet container properties still override it.

## 7. Protection Limits in Real-World Scenarios

### 7.1. XSS

`HttpOnly` helps prevent scripts from reading the session ID, but XSS can still perform same-origin requests using cookies automatically sent by the browser. An attacker can modify data, submit forms, or read response data if scripts execute in the application's context. Defend against XSS with output encoding, input sanitization, CSP, and client-side dependency management.

### 7.2. CSRF

`Secure` and `HttpOnly` do not prevent CSRF. Browsers automatically attach cookies according to cookie rules, so a malicious site can attempt to send requests to an authenticated application. `SameSite` mitigates some cases but does not replace CSRF tokens and request origin validation. With Spring Security, do not disable CSRF merely because the session cookie has `HttpOnly` or `Secure`.

### 7.3. Session Fixation and Session Hijacking

If an attacker knows or forces a victim to use a session ID, they may attempt to continue using the session after the victim logs in. Spring Security provides session fixation protection to change the session ID per policy after authentication. When a session ID is exposed, `Secure` and `HttpOnly` cannot revoke a copy that has already been taken; invalidate the session in the repository and require re-authentication.

### 7.4. TLS Termination at a Reverse Proxy

In many systems, TLS terminates at a load balancer or reverse proxy and internal requests reach the application over HTTP. The application may see requests as non-secure if forwarded headers are not handled properly. Configure the proxy to set `Forwarded` or `X-Forwarded-Proto`, configure Spring Boot to trust the appropriate proxy, and block external clients from spoofing these headers. Then inspect `Set-Cookie` on public responses to ensure `Secure` is present.

### 7.5. Cookies Across Multiple Subdomains

Cookies with a broad `Domain` can be sent to many subdomains. If one subdomain runs a legacy or less-protected application, a wide cookie scope can increase risk. Prefer host-only cookies; if sharing is required, list trusted subdomains, separate environments, and consider `__Host-` when the architecture permits.

## 8. Testing and Verifying Cookie Attributes

### 8.1. Inspecting in the Browser

Open Developer Tools, select Network, and inspect the response that creates a session. In the response headers, check `Set-Cookie`. Cookies stored in the Application/Storage tab display attributes such as `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, and `Expires`/`Max-Age`.

Also inspect subsequent requests: is the cookie sent over HTTPS, is it blocked by the browser due to `SameSite=None` missing `Secure`, and is it sent to the right host/path? Do not share screenshots or logs containing real session IDs.

### 8.2. Automated Testing

You can use MockMvc or integration tests to verify cookie headers issued by the application. Example verifying the response after an endpoint creates a session:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void sessionCookieHasSecurityAttributes() throws Exception {
    mockMvc.perform(get("/session/create").secure(true))
        .andExpect(status().isOk())
        .andExpect(header().string("Set-Cookie", containsString("Secure")))
        .andExpect(header().string("Set-Cookie", containsString("HttpOnly")))
        .andExpect(header().string("Set-Cookie", containsString("SameSite=Lax")));
}
```

This is an illustrative example; the endpoint must actually create a session and the response must issue the cookie. If a response contains multiple `Set-Cookie` headers, retrieve all values and inspect the specific `SESSION` or `__Host-SESSION` cookie, avoiding assertions based on a different cookie. Also test the production profile and the path through the reverse proxy because MockMvc tests do not prove the proxy forwards HTTPS state accurately.

### 8.3. Security Testing Matrix

| Scenario | Expected Result |
|---|---|
| HTTPS request creating a session | Cookie has `Secure` and `HttpOnly` as configured |
| JavaScript reading `document.cookie` | Session ID cookie with `HttpOnly` is not visible |
| Plain HTTP request | Browser does not send `Secure` cookie |
| `SameSite=None` cookie without `Secure` | Modern browser rejects or withholds cookie per its rules |
| Cross-site state-changing request | CSRF protection rejects request without a valid token per application policy |
| `__Host-SESSION` cookie | Has `Secure`, `Path=/`, and no `Domain` |
| Logout | Session is invalidated in repository and cookie is expired/deleted on client |
| Old session ID after authentication | ID is rotated according to session fixation protection policy |

## 9. Common Configuration Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Every request creates a new session | Cookie is `Secure` but requests use HTTP, cookie path/domain mismatch, or browser blocks cookie | Check HTTPS, `Set-Cookie`, `Cookie`, Path, Domain, and SameSite |
| Cookie lacks `Secure` in production | Application does not detect HTTPS due to proxy or serializer config does not enforce Secure | Configure forwarded headers and trusted proxies; inspect public response headers |
| JavaScript cannot read session cookie | `HttpOnly` is enabled | This is expected behavior for a session ID; do not disable just for debugging |
| XSS can still perform actions | `HttpOnly` blocks reading the cookie, not same-origin requests | Fix XSS, apply CSP, and enforce server-side authorization |
| CSRF still occurs | Relying on Secure/HttpOnly and omitting CSRF protection | Enable CSRF protection, use tokens, and validate origin |
| External login flow loses session | `SameSite=Strict` or Lax does not fit cross-site callback flow | Evaluate SameSite, redirects, and `None; Secure` cookie when needed |
| Cookie sent to unwanted subdomains | Domain set too broadly | Omit Domain for host-only cookie or narrow the domain |
| `__Host-` prefixed cookie is not stored | Missing Secure, Path other than `/`, or Domain is present | Satisfy all three prefix conditions |

## 10. Secure Configuration Workflow

When configuring session cookies for Spring Session, follow this sequence:

1. Determine whether the session ID is transmitted via cookie or header; if by cookie, use an appropriate `CookieSerializer`.
2. In production, serve the application over HTTPS and enable `Secure` on the session cookie.
3. Enable `HttpOnly` for the session ID so JavaScript cannot read the credential directly.
4. Choose `SameSite` based on navigation flows, federated login, iframes, and cross-site integrations.
5. Set `Domain` only if cross-host cookie sharing is required; prefer host-only cookies whenever possible.
6. Choose `Path` according to application scope; do not use Path as a security boundary.
7. Align cookie lifetime with session timeout while understanding the two lifetimes are enforced in different places.
8. Keep CSRF protection, XSS prevention, and Spring Security's session fixation policy enabled.
9. Test `Set-Cookie` and real requests in browsers, through proxies, and across multiple instances.
10. When logging out or revoking sessions, invalidate the session in the repository and delete the cookie in the browser.

`Secure` protects cookie transport, `HttpOnly` restricts JavaScript from reading the session ID, and `SameSite` partially controls cross-site cookie-sending behavior. These attributes are valuable when configured to fit the application architecture, but each addresses only a specific class of risks. A secure Spring Session application still requires HTTPS, CSRF protection, XSS prevention, post-authentication session ID rotation, and centralized session management in the repository.

## References

- [Spring Session — CookieHttpSessionIdResolver and DefaultCookieSerializer](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/DefaultCookieSerializer.html)
- [Spring Session — Servlet Configuration and HTTP Session ID Resolver](https://docs.spring.io/spring-session/reference/guides/java-custom-cookie.html)
- [Spring Security — CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [MDN — Set-Cookie and Cookie Attributes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie)
