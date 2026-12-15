# Session Cookie

A **session cookie** can be understood in two senses: a cookie carrying information to maintain an application session, or a cookie without persistent storage lifetimes like `Expires` and `Max-Age`. These two meanings do not fully overlap. A cookie used for authentication may be a browser session cookie or a longer-lived persisted cookie by design.

In this lesson, the focus is on cookies used to carry the session ID of an IAM application. The browser stores and sends cookies per HTTP rules, while the server decides whether the corresponding session is valid, has sufficient authentication level, and is authorized to access resources.

A cookie carrying a bearer session ID is an access secret: if captured and still accepted by the server, it can be used to impersonate the session. Cookie configuration must therefore pair with session ID protection, server-side expiration, anti-CSRF measures, and login lifecycle management.

## 1. Distinguishing Cookies, Session IDs, and Login Sessions

| Concept | Role |
|---|---|
| Cookie | Mechanism for the browser to store and send a name-value pair within scope and attributes |
| Session ID | Identifier or secret value used to link requests to a session |
| Session record | Server-managed data: subject, status, lifetimes, and related info |
| Authenticated session | Context where the system recognizes authentication results remain usable |
| Session cookie by storage lifetime | Cookie without `Expires` or `Max-Age`, relying on the browser's session concept |

Example:

```http
Set-Cookie: __Host-session={opaque-session-id}; Path=/; Secure; HttpOnly; SameSite=Lax
```

`__Host-session` is the cookie name. `{opaque-session-id}` is a placeholder for a properly generated value, not a shared string. The rest are attributes instructing the browser how to handle the cookie.

A cookie can contain an opaque session ID for server-side lookup. Another design uses a structured value protected by signature or encryption. Data residing in a cookie does not make that data trustworthy on its own; it must be verified according to the corresponding design's mechanism.

Never store user passwords in cookies for "automatic login." Also never treat a client-sent value like `role=ADMIN` as proof of administrative privileges.

## 2. Set-Cookie and Cookie Flow

RFC 6265 defines the `Set-Cookie` and `Cookie` headers for HTTP state management. The server sets cookies in responses, and the browser sends cookies back in matching requests. [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html)

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Application
    participant S as Session Store
    B->>A: Complete login per policy
    A->>S: Create session record
    A-->>B: Set-Cookie containing session ID and attributes
    B->>B: Validate and store cookie if permitted
    B->>A: Send matching request with Cookie
    A->>S: Look up and validate session
    S-->>A: Subject, auth level, status
    A->>A: Check permissions on resource
    A-->>B: Return result
```

Subsequent requests may carry:

```http
GET /api/me HTTP/1.1
Host: accounts.example.test
Cookie: __Host-session={opaque-session-id}
```

The browser does not send back `Secure`, `HttpOnly`, or `SameSite` in the `Cookie` header. Therefore, the server cannot tell merely by inspecting incoming requests whether all initial attributes were set properly. Actual responses and configuration at cookie-issuing points must be verified.

Applications send multiple cookies using multiple `Set-Cookie` headers. Do not merge them into a comma-separated string; some attributes like dates in `Expires` already contain commas, and merging easily causes misinterpretation.

Routine frontend JavaScript cannot read the `Set-Cookie` header from Fetch responses. Being unable to read that header does not prove the browser did not process the cookie; distinguish script access from browser cookie storage.

## 3. Core Protective Attributes

### Secure

`Secure` requires the browser to send the cookie only over secure connections per applicable rules. For production deployments, serve session flows over HTTPS. Do not drop this attribute to work around HTTPS or reverse proxy misconfiguration.

`Secure` does not encrypt cookie contents under an application algorithm. It also does not protect internal hops behind TLS termination or a copy of the cookie already extracted from the client machine. Those layers have separate protection scopes.

### HttpOnly

`HttpOnly` prevents scripts from reading the cookie via standard cookie APIs. This reduces the ability of a script to directly steal the session ID, yet scripts running on the page can still send requests to which the browser automatically attaches the cookie.

Therefore, XSS can still cause impact even when the cookie has `HttpOnly`. Application code and rendered data must be protected, rather than treating this attribute as eliminating all XSS risks.

### SameSite

This attribute affects cookie transmission in same-site or cross-site contexts:

| Value | Practical Interpretation |
|---|---|
| `Strict` | Restricts sending cookies in cross-site contexts more strongly |
| `Lax` | Allows certain cross-site navigations, typically top-level navigations using safe methods, while restricting many other requests |
| `None` | Allows sending in cross-site contexts subject to other conditions; current browsers require pairing with `Secure` |

`SameSite` attributes and behavior are documented specifically in browser references; set an explicit value rather than relying on defaults that may vary across environments. [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)

Not every application should use the same value. `Strict` can alter UX when opening links from another site; `Lax` may not fit certain cross-site POST callbacks; `None` widens cookie-sending contexts and requires corresponding defenses.

Do not switch all cookies to `None` just because one SSO flow broke. First understand which cookie needs to be sent at which step, to which host, and from which context.

## 4. Domain, Path, and the __Host- Prefix

### Host and Domain Scope

If `Domain` is omitted, the cookie is host-only: the browser sends it to the host that set the cookie, subject to remaining conditions. If an allowed parent domain is set, scope may include corresponding subdomains.

For example, a cookie set by `accounts.example.test` without `Domain` does not need to be sent to `forum.example.test`. Expanding to `Domain=example.test` increases the hosts exposed to that secret.

Do not widen scope merely so applications can "share logins." Protocol-based SSO lets each application maintain its own session without sharing the same bearer session ID across all subdomains.

Cookies also lack port-level isolation like a full origin. Two applications on the same host but different ports should not rely on cookies to establish an independent trust boundary.

### Path Is a Sending Rule, Not Authorization

`Path=/` allows the cookie to be sent to matching paths on the host. A narrow path can reduce sending scope, yet is not an authorization mechanism protecting resources.

Two cookies with the same name at different paths can even appear together in one request. Applications must avoid ambiguous configurations and never arbitrarily pick an identity based on "the first value" under an undesigned assumption.

### The __Host- Prefix

In supporting browsers, a cookie starting with `__Host-` must be set over a secure context, carry `Secure`, carry `Path=/`, and have no `Domain`. The prefix helps bind scope to the host, though it does not automatically add `HttpOnly` or `SameSite`.

The example above uses:

```text
Name:      __Host-session
Secure:    yes
Path:      /
Domain:    omitted
HttpOnly:  added separately
SameSite:  chosen per application flow
```

If an application genuinely needs a path other than `/`, that cookie does not satisfy `__Host-` prefix conditions. Choose names and configurations consistent with the architecture, rather than merely renaming to create a sense of stronger protection.

## 5. Cookie Lifetime Differs from Session Validity

A cookie without `Expires` and `Max-Age` is called a session cookie by browsers. A cookie with a storage lifetime is a persistent cookie. A cookie carrying an authenticated session ID can belong to either category.

`Max-Age` expresses storage duration in seconds; `Expires` expresses a timestamp. If both are present, `Max-Age` takes precedence per browser handling specifications. Avoid emitting both attributes with conflicting meanings and expecting the client to choose as hoped.

Closing the browser is not the sole guarantee for ending a security session. Browser session-restore features can retain or restore cookie state. [MDN — Using HTTP Cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies)

The server still needs to check:

- Whether the session exists.
- Whether it has been revoked.
- Idle timeout and absolute lifetime limits.
- Account status and authentication level remain suitable.

A cookie still being sent does not guarantee the session is valid. Conversely, deleting a cookie in one browser does not automatically invalidate a copy captured by someone else.

A "Remember me" option should also not merely increase `Max-Age` indefinitely for the same session. It needs a lifetime model, remember-me evidence, reauthentication, and revocation aligned with application risk.

## 6. Automatically Sent Cookies and CSRF

Browsers decide to attach cookies based on request context without asking users to re-enter secrets every time. This convenience for sessions relates directly to CSRF: another site may try causing the browser to send requests using the user's privileges.

`HttpOnly` does not stop that kind of request. `Secure` also does not confirm user intent. `SameSite` aids defense, yet is not proof that every state-changing endpoint is safe.

Applications need anti-CSRF mechanisms fitting their framework and deployment model, such as server-verified tokens or origin and request checks per design. Never use GET for state-changing operations. [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)

An important distinction:

| Cookie or Data | Does JavaScript Need to Read It? |
|---|---|
| Session credential in an HttpOnly design | Usually no; browser sends it automatically |
| Anti-CSRF token in certain cookie-to-header models | Possibly yes, per framework mechanism |

Therefore, do not apply a mechanical rule that every cookie in the system must have identical attributes. Protecting authentication secrets and transmitting anti-CSRF tokens are two responsibilities that must coordinate, not two identical pieces of data.

CORS also does not replace CSRF. CORS primarily controls whether scripts in another origin may read responses per policy; certain requests can still be sent even when scripts cannot read the result.

## 7. Cross-Origin Frontend and API

Consider two addresses both using HTTPS:

```text
Frontend: https://app.example.test
API:      https://api.example.test
```

They differ in origin because they differ in host, yet in the example structure they may be same-site. Hence, **cross-origin** and **cross-site** are not synonyms.

The API can set a host-only cookie for `api.example.test`; the frontend does not need to read or receive that cookie on its own host. When calling the API, the browser decides whether to send the cookie based on the target URL and remaining conditions.

Example Fetch reading a profile:

```javascript
const response = await fetch("https://api.example.test/api/me", {
  credentials: "include"
});
```

`credentials` controls credential handling in Fetch. The default `same-origin` differs from `include` for cross-origin requests; cookie constraints still apply. [MDN — Request.credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials)

With CORS for a permitted origin, responses may need:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

If responses vary by `Origin`, `Vary: Origin` helps caches distinguish those cases. The server must validate origins against an allowlist or trusted policy; never reflect any client-sent value to open arbitrary read access.

Never use `Access-Control-Allow-Origin: *` as a configuration for CORS responses with credentials. Also do not attempt to manually set the `Cookie` header from browser JavaScript to bypass credential rules; that is a browser-controlled header.

If the frontend and API are truly cross-site, `SameSite`, third-party cookie policies, and browser environments must also be evaluated. `SameSite=None; Secure` does not guarantee cookies bypass all third-party cookie blocking policies. A same-site architecture or backend serving the frontend can reduce those dependencies when appropriate for the product.

## 8. Configuration Illustration in Jakarta Servlet

In a Servlet application, the container's session manager should own the session cookie. Do not manually add a cookie with the same name in controllers to patch individual responses and make configuration inconsistent.

The example below shows configuration calls during a **valid initialization phase**, before `ServletContext` finishes initializing. It assumes `servletContext` is container-provided and domain settings at other layers do not broaden cookies:

```java
import java.util.Set;
import jakarta.servlet.SessionCookieConfig;
import jakarta.servlet.SessionTrackingMode;

SessionCookieConfig cookies = servletContext.getSessionCookieConfig();
cookies.setName("__Host-session");
cookies.setPath("/");
cookies.setSecure(true);
cookies.setHttpOnly(true);
cookies.setMaxAge(-1);
cookies.setAttribute("SameSite", "Lax");

servletContext.setSessionTrackingModes(Set.of(SessionTrackingMode.COOKIE));
```

`SessionCookieConfig` allows configuring the session tracking cookie. The `setAttribute` API has existed since Servlet 6.0, so verify container version before using it. Setters can reject calls once context initialization has completed. [Jakarta Servlet 6.1 — SessionCookieConfig](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/SessionCookieConfig.html)

In the example, `setMaxAge(-1)` chooses the API's session-cookie storage lifetime; it does not configure server-side idle timeout or absolute timeout.

Selecting only `SessionTrackingMode.COOKIE` declares the permitted session tracking mechanism at the container layer rather than accepting IDs via URL rewriting. This operation also belongs to the API-permitted configuration phase. [Jakarta Servlet 6.1 — ServletContext](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/ServletContext.html#setSessionTrackingModes(java.util.Set))

The snippet is neither a standalone Java program nor a complete login configuration. With frameworks or embedded platforms, use the configuration mechanism supported by that platform, verify application order, and inspect actual responses after deployment.

Renaming the default cookie can also affect load balancers, proxies, or tools relying on the name `JSESSIONID`. Coordinate those components rather than changing the name at a single layer alone.

## 9. Login, ID Rotation, and Logout

### After Successful Authentication

If an anonymous session existed before login, a session ID rotation or appropriate session establishment mechanism is needed against fixation. The browser receives the new cookie, while the old ID must not continue representing the authenticated session outside policy scope.

Merely re-setting a cookie with the same ID already known to someone else does not eliminate risk. Value quality, server acceptance, and managing the new session mapping are the decisive parts.

OWASP emphasizes ID management, cookie protection, server-side expiration, and session invalidation as parts of a single session management mechanism. [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)

### Upon Logout

The flow must invalidate the server session while instructing the browser to delete the cookie with the exact name and scope:

```http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

This example matches the host-only cookie with `Path=/` used above. For cookies with `Domain` or a different path in another design, the deletion operation must target that exact scope. Do not treat deleting a cookie of the same name at the wrong path as a completed logout.

Old cookies should be inventoried when changing configuration. An application might inadvertently retain both old and new path cookies, or keep the default name alongside a new name. Migration handling must target the application's exact cookies without arbitrarily deleting another application's data.

Logging out of an application does not inherently revoke standalone access tokens, IdP sessions, or sessions on all devices. Clearly describe and execute the exact logout scope provided by the product.

## 10. Reverse Proxies, SSO, and Application Boundaries

### HTTPS Terminated at a Proxy

Browser connections may be HTTPS while proxy-to-application connections have different settings. Cookies and redirects must reflect the external architecture without blindly trusting client-sent forwarded headers.

Configure a trusted proxy list and how protocol information is conveyed. Never omit `Secure` in production to mask an application receiving the wrong connection context. Attributes rewritten by proxies must also be verified in responses after all layers.

### SSO and Correlation Cookies

An SSO flow may use a short-lived cookie to bind a login request to its callback, alongside the post-login full session cookie. The two cookies serve different purposes and may need different policies.

For example, a cross-site POST callback may not carry a `SameSite=Lax` correlation cookie. Resolve this per protocol and specific implementation; never skip `state` checks or transaction binding just to make the callback go through.

IdP cookies and application cookies also belong to separate scopes. An RP does not need to read IdP cookies to receive a valid authentication result via protocol. A still-valid IdP session does not automatically mean every RP session remains permitted.

### Multiple Applications on the Same Host

Host or path prefixes do not turn applications sharing a host into independent trust domains. If a less-trusted application can affect content or cookies on a shared host, evaluate deployment architecture and separate hosts when needed.

In multi-tenant systems, cookies also do not replace server-side tenant checks. A user modifying an organization-selection parameter must not grant a session privileges in another organization.

## 11. Diagnosing Failures Layer by Layer

| Symptom | Points to Inspect |
|---|---|
| Response has `Set-Cookie` yet cookie is not stored | Invalid attributes, domain, prefix, secure context, browser policy, and credentials |
| Cookie stored yet not sent to API | Host, path, HTTPS, SameSite, Fetch credentials, and third-party cookie policy |
| Cookie sent yet API reports not logged in | Server session, timeout, revocation, session store, and node mapping |
| Script cannot read cookie | May be due to `HttpOnly`, which can be expected behavior |
| CORS error despite cookie existing | Allowed origin, credentials, preflight, and corresponding response headers |
| Cookie with same name remains after logout | Different deletion scope, multiple paths/domains, or another component re-setting cookie |
| SSO callback loses state | Correlation cookie, SameSite, callback method, and transaction check |

Do not look solely at the cookie storage tab. Distinguish the cookie-issuing response, the browser's storage decision, whether subsequent requests send it, and whether the server accepts the session. Each layer can fail for a different reason.

When inspecting with browser tools or sharing support evidence, mask session cookie values. Support teams usually only need name, attributes, host, path, and flow outcome, not an active bearer credential.

Do not disable `HttpOnly`, open CORS to all origins, or switch all cookies to `SameSite=None` as a default diagnostic step. Those changes alter the security model; first identify which layer is rejecting and which condition was unmet.

## 12. Conditions to Maintain in IAM Design

A session cookie design can be checked through these scenarios:

1. Cookie contains a value generated by the session mechanism and carries no plaintext password.
2. Protective attributes appear in actual responses, including re-login or ID-rotation flows.
3. `Domain` is not opened wider than components genuinely needing the secret.
4. Client cookies do not self-declare roles, tenant, or MFA level for the server to trust directly.
5. Expired or revoked server sessions are still rejected even if the cookie is still sent.
6. State-changing operations have CSRF controls matching the cookie model.
7. Cross-origin frontends use proper credentials and clearly scoped CORS configuration.
8. Logout invalidates the session and targets the exact cookie to delete.
9. URLs, logs, traces, and support tools do not expose session credential values.
10. SSO flows, proxies, and co-hosted applications do not open a path bypassing the conditions above.

Cookies are a transport vehicle for state; authentication validity remains decided by session mechanisms and IAM policy. Keeping this boundary clear helps browser settings, servers, and login flows work together properly.
