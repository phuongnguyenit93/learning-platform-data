# Designing a Session Cookie or Header for a Specific Client

Spring Session allows Servlet applications to store `HttpSession` in Redis, JDBC, or another repository. The client must send the session ID with each request so the server can locate the session. There are two common transport mechanisms: cookies and HTTP headers. Which one to choose depends on the client type, credential protection capabilities, CSRF and CORS requirements, and how the client stores credentials.

For standard browsers, an `HttpOnly`, `Secure`, and `SameSite` cookie is usually appropriate because JavaScript does not need to read the session ID. For native mobile apps or non-browser clients, a dedicated header such as `X-Session-ID` can be easier to integrate. A session ID is always a bearer secret: anyone who obtains a valid ID may be able to use that session. Cookies and headers are merely transport mechanisms; they do not inherently make a session ID safe.

## 1. Choosing Transport by Client Type

Before configuring Spring Session, identify who sends the requests and who can read the credential.

| Client Type | Typically Suitable Approach | Key Considerations |
|---|---|---|
| Server-rendered browser | Session cookie | `HttpOnly`, `Secure`, `SameSite`, CSRF protection |
| SPA calling same-site backend | Session cookie via BFF or same-site API | Keep cookie unreadable by JavaScript; CSRF token and SameSite |
| Cross-origin SPA | Prefer BFF; if using cross-origin cookies, configure CORS credentials accurately | `SameSite=None; Secure`, specific allowed origin, CSRF |
| Native mobile | Session ID header | Store in Keychain/Keystore, TLS, log redaction, and rotation |
| Desktop client/CLI | Session ID header or token-based authentication | Protect config files/credential store and keep tokens out of shell history/logs |
| Service-to-service | Usually prefer OAuth2 client credentials, mTLS, or workload identity | User sessions are not the default choice for machine-to-machine workloads |
| Partner webhook | Webhook signatures or integration-specific tokens | Never use browser session cookies as webhook credentials |

Do not choose headers just because an API returns JSON, and do not choose cookies just because a client has a web UI. Base the decision on how credentials are stored and sent, the threat model, and CSRF/CORS feasibility.

## 2. A Session ID Is an Access-Granting Secret

In session-based authentication, the browser or client sends the session ID. The server uses that ID to load `SecurityContext` and attributes from the repository. Anyone holding a valid ID can exercise the privileges attached to the session without resending username and password.

Therefore:

- Transmit session IDs only over HTTPS.
- Never place session IDs in URLs, query strings, or paths.
- Never write cookies, `Set-Cookie`, or headers containing session IDs into access logs, traces, or metrics.
- Never embed user IDs, emails, timestamps, or roles into the session ID.
- Use the secure random generator provided by Spring Session/framework; never invent sequential IDs.
- Configure idle timeout and absolute lifetime per security requirements.
- Invalidate the session and clear client-side credentials upon logout.

Cookies and headers do not change the bearer-secret nature of the ID. If a cookie is stolen or a header is logged, an attacker can replay that value.

## 3. How Session Cookies Work

The server sends the session ID in `Set-Cookie`. The browser stores the cookie and automatically sends it back on requests matching domain, path, scheme, and `SameSite` policy.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Spring application
    participant R as Spring Session repository
    B->>A: POST /login
    A->>R: Create/save session
    R-->>A: Session ID
    A-->>B: Set-Cookie: APPSESSION=...
    B->>A: GET /profile + Cookie
    A->>R: Load session by ID
    R-->>A: SecurityContext + attributes
    A-->>B: Profile response
```

Cookies have the advantage that the browser manages sending the credential, while `HttpOnly` blocks JavaScript from reading the value directly. An important trade-off is that browsers can automatically send cookies on cross-site requests; therefore, cookie-authenticated applications require CSRF protection.

## 4. Configuring Cookies with `DefaultCookieSerializer`

In the Servlet stack, Spring Session typically uses `CookieHttpSessionIdResolver` and `DefaultCookieSerializer` to read and write the session cookie. You can declare the serializer explicitly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
class BrowserSessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("APPSESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        // Omit Domain to keep the cookie host-only when only one host is needed.
        return serializer;
    }
}
```

This is an illustrative configuration. When running production over HTTPS, enable `Secure`. When running local HTTP in tests, `Secure` may prevent test clients from sending cookies like production browsers; use a dedicated test profile and never carry that relaxed setting into production.

### `HttpOnly`

`HttpOnly=true` prevents JavaScript from reading the session cookie via `document.cookie`. This reduces the risk of XSS directly stealing the session ID. It does not stop malicious scripts from sending requests on the user's behalf from a logged-in browser; therefore, XSS defenses, output encoding, and CSRF protection are still needed.

Do not disable `HttpOnly` just so an SPA can read the session ID. If JavaScript needs to know whether the user is signed in, provide an endpoint returning minimal user info instead of exposing the credential.

### `Secure`

`Secure=true` requires the browser to transmit the cookie only over HTTPS. If TLS terminates at a reverse proxy, application configuration must match the public scheme and trust forwarded headers only from controlled proxies. Never let session cookies travel over unencrypted HTTP.

### `SameSite`

| Value | General Behavior | Typical Use Cases |
|---|---|---|
| `Strict` | Restricts sending cookies on cross-site navigations | Applications that can accept stricter UX |
| `Lax` | Allows some safe top-level navigations while restricting many cross-site requests | Typical same-site websites |
| `None` | Allows cookies in cross-site contexts | SPAs/APIs genuinely needing cross-site cookies; must pair with `Secure` |

`SameSite` is an additional defense layer, not a replacement for CSRF tokens and request origin checks. Exact behavior also depends on browsers and site context.

### `Domain` and `Path`

When `Domain` is omitted, cookies are typically host-only and sent solely to the host that issued them. This is the narrower-scope option. Only set `Domain=example.com` when multiple trusted subdomains must share the cookie. Never broaden the domain to all subdomains if less-trusted hosts exist.

`Path=/` is usually needed when multiple endpoints on the same host share the session. If a narrower path is set, requests to other endpoints may omit the cookie. On logout, expiring the cookie must use the exact `Path` and `Domain` used when issuing it.

## 5. CSRF When Using Cookies

Browsers automatically attach cookies according to their rules. An external website may attempt to make a victim's browser send requests to an application where the victim is logged in. This is the basis of Cross-Site Request Forgery.

For applications using session cookies:

- Keep Spring Security's CSRF protection enabled for state-changing requests.
- Use CSRF tokens according to Spring Security and frontend conventions.
- Do not treat `SameSite=Lax` as the sole defense.
- Never allow GET endpoints to mutate data.
- Validate `Origin`/`Referer` where aligned with your threat model.
- Use a CORS allowlist; CORS does not by itself replace CSRF protection.

If an SPA needs to read the CSRF token, you can configure a separate CSRF cookie per Spring Security's guidance. The CSRF cookie may need to be readable by JavaScript, but the session cookie should remain `HttpOnly`. Never use the session ID itself as the CSRF token.

## 6. SPAs and Backend-for-Frontend (BFF)

For SPAs, the BFF pattern typically simplifies session protection:

1. The browser communicates with a same-site backend via session cookies.
2. The backend stores the session ID in an `HttpOnly` cookie.
3. JavaScript calls BFF endpoints without reading the session ID.
4. The BFF handles sessions and calls server-side APIs as needed.

This avoids storing bearer credentials in `localStorage` or JavaScript memory. The BFF still requires proper CSRF protection because the browser sends cookies automatically.

If an SPA calls cross-origin APIs directly with cookies:

- The cookie may require `SameSite=None; Secure`.
- The frontend must send requests with credentials enabled via the browser client API.
- The server must allow only specific origins and enable credentials properly.
- Never combine `Access-Control-Allow-Credentials: true` with wildcard origin `*`.
- Configure preflight handling for required methods and headers.
- Still enforce CSRF protection and origin validation.

Do not open CORS to all origins simply to work around cookies not being sent. CORS is a browser access policy, not a client authentication mechanism.

## 7. How Header Sessions Work

With a header resolver, the client sends the session ID in an HTTP header. Spring Session reads the ID from that header and returns a new ID in a response header when needed.

```mermaid
sequenceDiagram
    participant M as Mobile client
    participant A as Spring application
    participant R as Session repository
    M->>A: POST /login
    A->>R: Create/save session
    R-->>A: Session ID
    A-->>M: X-Session-ID: opaque-value
    M->>A: GET /profile + X-Session-ID
    A->>R: Load session by ID
    R-->>A: Session data
    A-->>M: Profile response
```

Headers are not attached automatically by browsers like cookies. The client must store the ID and explicitly attach it to requests. This can reduce certain traditional CSRF risks, while placing token-protection responsibilities on the client and HTTP infrastructure.

## 8. Configuring `HeaderHttpSessionIdResolver`

Spring Session provides `HeaderHttpSessionIdResolver`. You can use the default `X-Auth-Token` header or specify a custom name:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.HeaderHttpSessionIdResolver;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
class NativeClientSessionConfiguration {

    @Bean
    HttpSessionIdResolver httpSessionIdResolver() {
        return HeaderHttpSessionIdResolver.header("X-Session-ID");
    }
}
```

Or use:

```java
@Bean
HttpSessionIdResolver httpSessionIdResolver() {
    return HeaderHttpSessionIdResolver.xAuthToken();
}
```

The resolver uses the header to read the session ID from requests and emits the corresponding header when a session ID needs to be sent to the client. Clients must update their stored value when the server rotates the ID, such as after login under session fixation protection. When a session expires or logs out, the resolver signals expiration via its header mechanism; the client must delete the stored value.

Header names must be consistent across mobile/desktop clients, gateways, CORS policies, and log redaction rules. Avoid using `Authorization` for session IDs if the system also uses Bearer access tokens; the two credentials have different semantics and lifecycles.

## 9. A Header Session ID Is Still a Bearer Credential

Headers are not automatically safer than cookies. Headers can leak through:

- Reverse proxies, API gateways, or WAFs logging all request headers.
- HTTP tracing/APM capturing headers.
- Client or server debug logs.
- Mobile app crash reports or telemetry.
- Insecure storage in config files or local storage.
- Rooted/jailbroken devices or malware reading app data.

Countermeasures:

- Use HTTPS exclusively.
- Redact session headers in proxies, gateways, APMs, and application logs.
- Store in iOS Keychain or Android Keystore-backed storage; avoid plain preferences/files.
- Never pass session IDs in URLs or command-line arguments that end up in shell history.
- Restrict credential read permissions on the device and support remote logout/revocation.
- Rotate session IDs after login and upon authentication level changes if policy requires.
- Enforce idle timeouts, absolute lifetimes, and rate limits.

With browser JavaScript, if header tokens are stored in `localStorage`, XSS can read the token. Keeping it in memory reduces persistence time but still offers no protection against scripts running inside the origin. Thus, a BFF with `HttpOnly` cookies is often preferable for SPAs.

## 10. Choosing Cookie vs. Header for Mobile/Native Clients

Mobile apps are not governed by browser cookie rules identically to web apps, yet they can still use cookie jars. Choose cookies if the HTTP stack manages cookies reliably and you want to share the same server-rendered/browser session model. Choose headers if the app has an explicit API client, needs intentional credential attachment, and wants full control over storage and rotation.

With headers:

- Store the ID in OS secure storage.
- Attach the header in a centralized interceptor rather than manually per request.
- Never attach the session ID to foreign hosts or non-allowlisted redirects.
- Delete the ID when receiving session expiration signals or successful logout responses.
- Update to the new ID after login/rotation.
- Isolate multiple accounts/profiles with separate credential stores rather than a single global token.

With cookies:

- Use a platform-protected cookie jar.
- Verify domain/path and cookie persistence behavior.
- Handle cookie expiration and logout properly.
- Never copy cookies into analytics or crash reports.

If a native app can use OAuth2/OIDC authorization code flow with PKCE, standard-managed access/refresh tokens may fit better than custom session cookies or headers. Choose based on overall authentication architecture.

## 11. Service-to-Service and Machine API Clients

User sessions typically tie to browser/mobile identities and interactive state. For service-to-service calls, a shared session ID complicates auditing, revocation, and service identity separation.

Prefer considering:

- OAuth2 client credentials or workload identity.
- mTLS for workload authentication.
- Short-lived access tokens with specific audiences/scopes.
- Dedicated integration API keys with clear lifecycles and rotation.

Only use Spring Session headers for machine clients if there is a concrete reason, such as a service continuing an explicitly designed stateful workflow. In that case, the session ID must be issued to the exact service principal with least privilege and never shared across workloads.

## 12. Can One Application Support Both Cookies and Headers?

By default, a Servlet application configuration selects one `HttpSessionIdResolver` for `SessionRepositoryFilter`: either a cookie resolver or a header resolver. Do not assume declaring both beans causes Spring Session to combine them safely.

If browsers and native clients share a backend, there are three approaches:

1. **Separate entry points/applications:** browsers use a host/BFF with cookies; native APIs use a dedicated host or security chain with headers.
2. **Split applications per client:** each app has its own resolver and policy while optionally sharing a repository if needed and trust boundaries are controlled.
3. **Custom resolver with strict rules:** accept only the allowed transport per route/client; define precedence, response headers/cookies, logout, and rotation; reject ambiguous requests carrying both credentials.

A custom resolver must strictly control:

- Which routes accept cookies and which accept headers.
- What happens when a request contains both a cookie and a header.
- Preventing clients from choosing arbitrary IDs outside issued credentials.
- Emitting the new ID after rotation only through that client's transport.
- Ensuring logout invalidates/deletes the right credential without leaving the other transport holding a valid session unintentionally.
- Per-transport CORS/CSRF and log redaction.

Avoid a hybrid resolver out of mere convenience without clear client requirements. Coexisting credential transports can create session confusion, such as a browser sending an old cookie while a header carries a new ID.

## 13. Cookies and Headers in the Same System

If multiple client types must be supported, define the contract explicitly:

| Aspect | Browser cookie client | Native header client |
|---|---|---|
| Request credential | Cookie `APPSESSION` | Header `X-Session-ID` |
| Response issuing ID | `Set-Cookie` | `X-Session-ID` response header |
| JavaScript reads ID | No, due to HttpOnly | Possible if browser JS; avoid long-term storage in localStorage |
| CSRF | Mandatory appropriate protections | Reduces traditional CSRF since headers aren't auto-sent; still enforce CORS/XSS |
| Client storage | Browser cookie jar | Keychain/Keystore or credential store |
| Logout | Invalidate session and expire cookie | Invalidate session and delete header token on client |
| Rotation | Browser automatically stores new cookie | Client must update from new response header |

Do not put the same session ID in both a cookie and a header unnecessarily. If a custom resolver allows both, designate one authoritative source and test precedence thoroughly.

## 14. Configuring the Spring Session Repository

ID transport and session storage are two independent decisions. The cookie/header resolver dictates only how the client sends the ID; the Redis/JDBC repository dictates where session data lives.

Redis Servlet session example:

```java
@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
class RedisSessionConfiguration {
}
```

JDBC Servlet session example:

```java
@Configuration
@EnableJdbcHttpSession(maxInactiveIntervalInSeconds = 1800)
class JdbcSessionConfiguration {
}
```

Annotations and packages depend on your Spring Session version. If using Spring Boot auto-configuration, you can configure the store and timeout via properties instead of manual annotations. Never enable two repository implementations simultaneously without an explicit design.

A cookie-based app and a header-based app can still point to the same Redis/JDBC repository if they share the session ID and serialization contract. However, differing transports do not resolve differing principal/attribute schemas or trust boundaries.

## 15. Session Fixation and ID Rotation

Upon successful authentication, Spring Security normally applies session fixation protection to replace the session ID or create a new session per the configured strategy. Clients must accept and use the new ID.

With cookies, the browser processes `Set-Cookie` responses automatically. With headers, the client must read the response header and replace the stored ID. If the client keeps sending the old ID, subsequent requests may not find the session or will be treated as unauthenticated.

Testing:

1. Send a pre-login request and record the ID if a session already exists.
2. Log in successfully.
3. Verify the server issues a new ID per the session fixation strategy.
4. Send the next request using the new ID and verify authentication.
5. Send the old ID and verify it cannot access the authenticated session.

Never disable session fixation protection just because a header client struggles to update its ID. Fix the client to handle response header rotation.

## 16. Logout and Expiration by Transport

Logout must invalidate the session in the shared repository. Afterward:

- Cookie clients receive an expired cookie with matching name/path/domain.
- Header clients delete the session ID from secure storage upon receiving a successful logout response or expiration signal.
- Subsequent requests with the old ID must not restore `SecurityContext`.
- Other nodes can no longer load the invalidated session.

Do not merely delete the browser cookie while leaving the session in Redis/JDBC. Do not merely invalidate the repository while letting a native app send the old ID forever. Clients must handle expired states and prompt re-login.

Idle timeouts can extend upon activity. For sensitive applications, consider absolute lifetimes, re-authentication for critical actions, and session revocation from a device management page.

## 17. CORS When Browsers Use Session Headers

If an SPA sends a custom session ID header to a cross-origin API, the browser typically triggers a CORS preflight because custom headers are not simple requests. The server must:

- Allow the specific origin.
- Allow the `X-Session-ID` header in `Access-Control-Allow-Headers`.
- Allow the required HTTP methods.
- Return proper CORS responses for unauthenticated preflight requests if needed.
- Never enable wildcard origins alongside credentials.
- Protect endpoints with standard authentication/authorization.

Header session IDs do not prevent XSS by themselves. Malicious scripts inside an allowed origin can send requests with the header if they access the token. You still need CSP, output encoding, dependency hygiene, and safe token storage.

If using cross-origin cookies instead, credentials config and `SameSite=None; Secure` may be required, and CSRF must still be addressed. Never treat CORS as CSRF prevention.

## 18. Proxies, Gateways, and Log Redaction

Reverse proxies and API gateways can:

- Strip or alter headers not on an allowlist.
- Fail to forward `X-Session-ID` if misconfigured.
- Log request/response headers in access logs.
- Capture cookies in tracing or WAF audits.
- Cache responses containing `Set-Cookie` if cache policies are misconfigured.
- Redirect to another host where cookies/headers are no longer sent.

Trace the full path from client to application. Session headers must be forwarded explicitly while remaining redacted in logs. Never allow gateways to cache responses containing personal or session data; use `Cache-Control: no-store` on sensitive responses when appropriate.

For cookies, ensure proxies do not strip `Set-Cookie` or rewrite domain/path incorrectly. When TLS terminates at a proxy, verify the app issues `Secure` cookies matching public HTTPS configuration.

## 19. Testing Cookie Resolvers

For cookie clients, integration tests should:

1. Send a session-creating request through `SessionRepositoryFilter`.
2. Verify the response includes `Set-Cookie` with the configured cookie name.
3. Check `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` against policy.
4. Send the next request with the received cookie.
5. Verify attributes are restored from Redis/JDBC.
6. Log in and verify session ID rotation if required by policy.
7. Log out, verifying the cookie expires and the session no longer exists.

MockMvc example:

```java
MvcResult first = mockMvc.perform(post("/test/session")
        .with(csrf())
        .param("value", "browser-state"))
    .andExpect(status().isOk())
    .andReturn();

Cookie cookie = first.getResponse().getCookie("APPSESSION");
assertThat(cookie).isNotNull();

mockMvc.perform(get("/test/session").cookie(cookie))
    .andExpect(status().isOk())
    .andExpect(content().string("browser-state"));
```

`MockMvc` verifies the filter and resolver in the test context when the filter is registered properly. To test actual browser behavior, domains, `SameSite`, and HTTPS, add tests running against a Servlet container and browser automation in an HTTPS test environment.

## 20. Testing Header Resolvers

For header clients, verify both the response header issuing the ID and the request header reusing it:

```java
MvcResult first = mockMvc.perform(post("/test/session")
        .param("value", "native-state"))
    .andExpect(status().isOk())
    .andReturn();

String sessionId = first.getResponse().getHeader("X-Session-ID");
assertThat(sessionId).isNotBlank();

mockMvc.perform(get("/test/session")
        .header("X-Session-ID", sessionId))
    .andExpect(status().isOk())
    .andExpect(content().string("native-state"));
```

This example assumes the test controller saves the attribute, the resolver uses `HeaderHttpSessionIdResolver.header("X-Session-ID")`, and the repository is configured. Do not hard-code fake IDs or use `MockHttpSession` when the goal is verifying the header resolver.

### Testing Error Cases

- Missing header: request is handled as sessionless per policy.
- Blank or malformed header: grants no access.
- Expired or logged-out ID: does not restore old authentication.
- Old ID after rotation: rejected.
- Request containing both cookie and header if a custom resolver allows them: verify precedence or reject ambiguity.
- Proxy strips header: run integration tests through the gateway if that is your production topology.
- Response header logged: verify redaction in the telemetry pipeline.

## 21. Checklist for Choosing Transport for a Specific Client

Before implementation, answer:

- Is the client a browser, SPA, native mobile app, desktop app, or service?
- Does the client send cookies automatically or attach headers explicitly?
- Does JavaScript need to read the credential? If yes, can a BFF eliminate that need?
- How is CSRF handled if browsers send cookies?
- Is CORS needed; what is the exact origin and header allowlist?
- Where is the credential stored and who can read it?
- Do proxies/gateways forward and redact cookies/headers properly?
- How does the client handle session ID rotation after login?
- How do logout, expiration, and remote revocation clear credentials?
- Can one application-wide resolver serve all clients, or are separate entry points needed?
- Are the Redis/JDBC repository, namespace, and principal contract compatible across apps?
- Do tests exercise the real filter, resolver, and repository?

## 22. Common Mistakes

| Mistake | Risk | Recommended Practice |
|---|---|---|
| Disabling `HttpOnly` so SPA can read session ID | XSS can steal the bearer credential | Use BFF/`HttpOnly` cookies; endpoint returns user info |
| Using cookies without CSRF protection | Cross-site requests can act on user's session | CSRF tokens, SameSite, and origin validation |
| Using `SameSite=None` without `Secure` | Browsers may reject cookies or send them insecurely | `SameSite=None; Secure` over HTTPS |
| Setting overly broad cookie domain | Less-trusted subdomains can affect credentials | Host-only cookies if possible; narrow domain |
| Using headers while logging all headers | Session ID leaks into gateways/APM | Redact headers across the entire path |
| Storing header tokens in plain preferences/localStorage | Credentials easily read if device/origin is compromised | Keychain/Keystore or BFF depending on client |
| Using `Authorization` for session ID alongside access tokens | Credential and middleware confusion | Separate header with clear semantics |
| Thinking headers eliminate all CSRF/XSS | XSS can still use tokens; misconfigured CORS remains dangerous | XSS defenses, CORS allowlists, and token protection |
| Enabling cookie and header without precedence | Session confusion and ambiguous credentials | One clear resolver or custom resolver with route policy |
| Failing to update header after rotation | Client keeps sending the old session ID | Read response header and update secure storage |
| Deleting cookie without invalidating repository | Old session remains usable if ID leaks | Invalidate session and expire client credential |

## 23. Design Principles

- Choose cookies for browsers when you want the browser to manage credentials and keep session IDs out of JavaScript.
- Choose dedicated headers for native/desktop clients when clients have secure storage and manage tokens explicitly.
- Prefer BFF for SPAs to avoid JavaScript holding bearer credentials.
- Configure cookie `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` to match client/site topology.
- Keep CSRF protection enabled for cookie authentication; configure explicit CORS when cross-origin is required.
- Use `HeaderHttpSessionIdResolver` for header transport and protect headers from logs and tracing.
- Never assume a single default `HttpSessionIdResolver` safely supports all transports simultaneously.
- When supporting multiple client types, separate entry points or write a custom resolver with strict rules.
- Handle session ID rotation, logout, timeouts, and revocation on both server and client.
- Never use a session ID as an access token, CSRF token, or service identity.
- Test cookie/header round-trips through `SessionRepositoryFilter` and a real Redis/JDBC repository.

Cookies and headers are two ways of transmitting session IDs for different client types. Browsers typically suit `HttpOnly`, `Secure`, and appropriately scoped `SameSite` cookies paired with CSRF protection; native clients can use a dedicated header if credentials live in secure storage and IDs update on rotation. Spring Session provides `CookieHttpSessionIdResolver` and `HeaderHttpSessionIdResolver`, but applications must explicitly choose transport, control proxies/logging, handle CORS/CSRF, and implement logout. Good design starts from client characteristics and threat modeling, then tests the full lifecycle of session creation, ID resubmission, rotation, expiration, and revocation.
