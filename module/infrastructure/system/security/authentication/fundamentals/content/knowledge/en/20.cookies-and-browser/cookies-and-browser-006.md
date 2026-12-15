# Cookie prefix — Cookie prefixes and protecting authentication cookies

## 1. What is a cookie prefix?

A **cookie prefix** is a cookie naming convention that enables supporting browsers to enforce additional constraints when a cookie is created or updated. Common prefixes include **__Secure-** and **__Host-**; some browsers also support **__Http-** and **__Host-Http-**. These prefixes help bind a cookie to an HTTPS context, a host-only scope, and the requirement that it only be set via an HTTP response header.

For example, an application can set a session cookie:

~~~http
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

In browsers supporting **__Host-** rules, this cookie must be set from a secure origin, have the **Secure** attribute, have **Path=/**, and have **no Domain attribute**. As a result, the cookie is host-only and is not shared with subdomains. This is a useful choice for a session cookie of a web application running on a specific hostname.

In the **Cookies and browser** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, cookie prefixes relate directly to session identifiers, tokens, credentials, MFA, and post-login session protection. Learners need to understand how browsers enforce prefix rules, which prefix fits authentication cookies, and what risks still require TLS, HttpOnly, SameSite, CSRF protection, XSS prevention, and server-side session checks.

**A prefix is not a form of encryption or signature.** It is a rule enforced by the user agent when receiving a Set-Cookie instruction. A prefix does not make the cookie value harder to guess, does not authenticate the user on its own, and does not replace server-side session/token verification.

## 2. Common prefixes

The rules below apply **in browsers that support the corresponding prefix**:

| Prefix | Core conditions when setting cookie | Meaning |
| --- | --- | --- |
| **__Secure-** | Cookie is set from a secure origin and has the Secure attribute. | Only allows cookies bearing this prefix to be created in a secure context and sent only over secure connections. |
| **__Host-** | Secure origin, Secure, Path=/, and **no Domain**. | Creates a host-only cookie, applies across all paths on the host, and prevents the cookie from expanding to a parent domain. |
| **__Http-** | Secure origin, Secure, and HttpOnly. | In supporting browsers, the cookie must be set via HTTP Set-Cookie and cannot be created via JavaScript document.cookie. |
| **__Host-Http-** | Secure origin, Secure, HttpOnly, Path=/, and no Domain. | Combines the host-only constraint of `__Host-` with the HTTP-response-only setting requirement of `__Http-`. |

### Two foundational prefixes

**__Secure-** is suitable when ensuring a cookie is only set in a secure context and carries the Secure attribute. This prefix **does not forbid the Domain attribute**; the cookie can still be shared across subdomains if the server sets `Domain=example.org`.

**__Host-** imposes stricter constraints: no Domain, Path=/, and Secure. Supporting browsers will reject a cookie bearing this prefix if any condition is missing. Because there is no Domain, the cookie is only sent to the host that set it. This reduces the risk of a subdomain creating a cookie of the same name scoped to the parent domain (*cookie tossing*).

### Two additional prefixes

**__Http-** and **__Host-Http-** are supported in some modern browsers. They add an HttpOnly requirement, helping prove the cookie was set via an HTTP response header rather than JavaScript. Check browser compatibility matrices before relying on these prefixes in production applications; do not assume all browsers or embedded webviews support them identically.

Prefixes are matched by **exact, case-sensitive string**. For example, **__Host-session** is a prefixed name, whereas **__host-session** is not the same prefix under these rules. Keep casing consistent across server and client.

## 3. Where are cookie prefixes checked by the browser?

Cookie prefixes are checked when the browser receives a new cookie or an updated cookie, usually from a `Set-Cookie` response header. If the cookie name starts with a supported prefix but its attributes fail to meet the requirements, the browser will reject storing that cookie.

~~~mermaid
sequenceDiagram
    participant A as Application server
    participant B as Browser
    participant S as Session store
    A->>S: Create new session ID
    S-->>A: Session ID
    A-->>B: Set-Cookie: __Host-session=...; Secure; HttpOnly; Path=/; SameSite=Lax
    B->>B: Check prefix and attributes
    alt Valid conditions
        B->>B: Store host-only cookie
    else Missing required condition
        B->>B: Reject cookie
    end
    B->>A: Next request + Cookie: __Host-session=...
    A->>S: Verify session ID
    S-->>A: Principal and session state
~~~

The server must construct the cookie accurately from the start. If the browser rejects the cookie due to missing Secure or wrong Path, users may be logged out immediately after signing in, or the application may fall into hard-to-diagnose failure flows.

### Which attributes are sent back to the server?

In requests, the browser typically sends a header:

~~~http
Cookie: __Host-session=<opaque-random-id>; theme=dark
~~~

Attributes such as Secure, HttpOnly, SameSite, Path, and Domain **are not sent back as metadata inside the Cookie header**. They are directives instructing the browser how to store and send the cookie. The server must configure them in `Set-Cookie`; it cannot inspect a request and conclude that the browser properly enforced every attribute.

Thus, prefixes help the browser enforce client-side cookie creation rules, while the server must still verify the session ID and enforce authorization on every request.

## 4. The __Secure- prefix in detail

A cookie whose name begins with **__Secure-** must be set in a secure context and have the Secure attribute:

~~~http
Set-Cookie: __Secure-session=<random-id>; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

This example is valid under prefix rules in supporting browsers. The cookie may use the Domain attribute if the application needs to share it across certain subdomains:

~~~http
Set-Cookie: __Secure-sso=<value>; Domain=example.org; Path=/; Secure; HttpOnly; SameSite=None
~~~

Domain sharing must be weighed carefully: any matching subdomain enters the cookie's scope, expanding the trust surface. **__Secure-** does not create a host-only cookie and does not prevent eligible subdomains from interfering with a domain-wide cookie.

### When to use?

- The cookie needs Secure and the application has a valid reason to use Domain scope.
- A cookie integrates multiple subdomains already governed as a single trust domain.
- You want browser enforcement checking the prefix name alongside the Secure attribute.

### Limitations

- Does not mandate HttpOnly; the application must still set that attribute separately for secret cookies.
- Does not forbid Domain; does not replace host-only scope.
- Does not prevent CSRF, XSS, or session hijacking if the bearer value is stolen.
- Does not replace TLS, session rotation, expiration, and revocation.

## 5. The __Host- prefix in detail

A cookie whose name begins with **__Host-** must satisfy these conditions:

1. Set from a secure origin.
2. Has the Secure attribute.
3. Has Path=/.
4. **Must not have a Domain attribute**, even when Domain matches the current hostname.

Example of a compliant session cookie:

~~~http
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Do not write:

~~~http
Set-Cookie: __Host-session=<id>; Domain=app.example.org; Path=/; Secure; HttpOnly
~~~

Supporting browsers will reject the second cookie because it includes the Domain attribute. Even if Domain appears to match only the exact hostname, the presence of this attribute violates the `__Host-` rule.

### What is the benefit of a host-only cookie?

Suppose the main application runs at `app.example.org`, while another subdomain runs a content service managed by a different team. A host-only cookie from `app.example.org` is only sent to that host. A subdomain cannot instruct the browser to set a `__Host-session` cookie with `Domain=example.org` to expand its reach to the main application in browsers supporting this rule.

~~~mermaid
flowchart TD
    R["example.org"]
    A["app.example.org<br/>sets __Host-session"]
    B["docs.example.org<br/>another subdomain"]
    A -->|"Host-only cookie<br/>Domain attribute forbidden"| A
    B -.->|"Cannot set __Host-session<br/>for Domain=example.org"| A
~~~

This helps reduce **cookie tossing** and several risks associated with domain-wide cookies. However, it does not isolate applications running on the same host/origin. If multiple untrusted applications share `app.example.org`, separate hosts or application-layer security design is required.

### Why Path=/?

The `__Host-` prefix requires the cookie to apply to the entire host path. The Path attribute helps the browser decide which requests receive the cookie, but **should not be treated as a security boundary between applications**. Applications on the same host can interact in complex ways; using separate hosts provides a clearer trust boundary.

## 6. The __Http- and __Host-Http- prefixes

These prefixes add the HttpOnly requirement:

~~~http
Set-Cookie: __Http-session=<random-id>; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

In supporting browsers, a `__Http-` cookie must be created via a `Set-Cookie` header in a secure context, with both Secure and HttpOnly. JavaScript cannot set the HttpOnly attribute using `document.cookie`, so the prefix adds a rule confirming the cookie's creation origin.

Combined prefix:

~~~http
Set-Cookie: __Host-Http-session=<random-id>; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

A `__Host-Http-` cookie must also omit Domain and have Path=/, matching host-only constraints. This is a strict configuration for session cookies when target browsers support it.

### Compatibility notes

- Support for these prefixes is not uniform across all browsers, versions, webviews, or HTTP clients.
- A user agent that does not understand a prefix may treat the cookie name as an ordinary name without enforcing the extra constraints.
- Never rely on a prefix to substitute for actual attributes: still explicitly set Secure, HttpOnly, Path, and SameSite.
- Test browser support and login/SSO flows before deployment.

If an application requires broad compatibility, `__Host-` paired with standard attributes and strict server-side configuration is usually a more practical choice than depending on newer prefixes not yet uniformly supported.

## 7. Which prefix to choose for a session cookie?

For a cookie carrying a session ID of a web application on a single hostname, the typically suitable choice is **__Host-**:

~~~http
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Reasons:

- Secure forces the browser to send the cookie only over HTTPS.
- HttpOnly prevents regular JavaScript from directly reading the session ID.
- SameSite=Lax reduces some cases where cookies are automatically sent in cross-site requests; CSRF protection per flow is still needed.
- Path=/ satisfies prefix rules and applies the cookie host-wide.
- Omitting Domain makes the cookie host-only, reducing the risk of subdomains interfering with a domain-wide cookie.

If a cookie must be shared across multiple subdomains, `__Host-` is unsuitable because it forbids Domain. `__Secure-` with Domain may be considered if the architecture genuinely needs sharing, provided every subdomain in scope is evaluated as part of the trust boundary. Another option is using distinct hosts per application and exchanging login via OIDC/SAML rather than sharing a session cookie across hosts.

### Not every cookie needs the same prefix

| Cookie type | Example configuration | Notes |
| --- | --- | --- |
| Authentication session | **__Host-session** | Prefer host-only, Secure, HttpOnly, and appropriate SameSite. |
| CSRF cookie | Depends on double-submit or synchronizer token model | Do not confuse CSRF tokens with session IDs; avoid exposing tokens to cookie tossing. |
| UI preferences | Non-sensitive cookie, e.g., theme | May omit HttpOnly; still consider scope and SameSite. |
| Cross-subdomain SSO | May need **__Secure-** with Domain | Use only when trust boundaries across subdomains are explicitly governed. |

Do not attach a prefix merely to "look secure." Choose based on function, scope, and user-agent support.

## 8. Cookie prefixes and other security attributes

Prefixes enforce cookie-setting rules, while other attributes address separate aspects:

| Mechanism | Primary protection | Does not replace |
| --- | --- | --- |
| **Secure** | Sends the cookie only over HTTPS. | HttpOnly, SameSite, CSRF tokens, or XSS prevention. |
| **HttpOnly** | Prevents regular JavaScript from reading the cookie value. | Preventing XSS scripts from sending requests with the session. |
| **SameSite** | Restricts sending cookies in certain cross-site contexts. | Comprehensive CSRF defense or XSS defense. |
| **Path/Domain** | Defines cookie sending scope by host/path. | Authorization or security boundaries between same-host apps. |
| **Cookie prefix** | Browser enforcement of specific constraints when the cookie is set. | TLS, session validation, token revocation, or API permissions. |
| **CSP/output encoding** | Reduces execution of untrusted scripts. | Protection against all XSS variants or device theft. |
| **CSRF token/Origin check** | Verifies state-changing requests were legitimately initiated. | User authentication or protecting cookies from malware. |

A `__Host-session` cookie can still be stolen via malware or a compromised device. XSS may not be able to read an HttpOnly cookie, yet can still make same-origin requests and read data the page is authorized to access. Therefore, prefixes must sit inside a defense-in-depth strategy.

## 9. Cookie tossing and cookie shadowing

**Cookie tossing** is a scenario where one host/subdomain tries to set a cookie with the same name as another application's cookie, typically using a broad Domain attribute. **Cookie shadowing** is how cookies with the same name but different Path/Domain can produce multiple values in a request, causing the server to misidentify which cookie is authoritative.

Example:

~~~http
Set-Cookie: session=attacker-value; Domain=example.org; Path=/
Set-Cookie: session=legitimate-value; Path=/admin
~~~

On matching requests, the browser may send multiple cookies with the same name according to cookie rules. Servers/frameworks may pick the first value, the last value, or handle them differently; if components in the system parse them inconsistently, security bugs can arise.

### How do prefixes help?

- `__Host-` prevents supporting browsers from accepting a cookie bearing that prefix with a Domain attribute, reducing the ability of subdomains to set a domain-wide cookie with the same name.
- `__Secure-` requires Secure but still allows Domain, so it does not fully solve cookie tossing from subdomains.
- `__Host-Http-` combines host-only and HttpOnly in supporting browsers.

### What must the server still do?

- Use distinct cookie names, hard to confuse with unauthenticated cookies.
- Choose host-only cookies for sessions whenever possible.
- Handle duplicate cookie names deterministically; for session cookies, consider rejecting requests carrying multiple values of the same name instead of picking arbitrarily.
- Use maintained cookie frameworks/parsers and test duplicate-name handling.
- Do not let untrusted subdomains share domain-wide cookies.
- Do not use client-set cookie values as a source of principal; look up the session server-side.

## 10. Cookie prefixes do not replace session validation

Browsers only apply prefix constraints when setting cookies. When a request reaches the server, the server receives the cookie value and must independently verify:

1. Does the session ID exist in the session store?
2. Is the session active, unexpired, and unrevoked?
3. Which principal and tenant is the session bound to?
4. Is the account still active?
5. Is the assurance level sufficient for the requested action?
6. Does the principal have permission to access the resource/action?

~~~mermaid
flowchart TD
    A["Request with __Host-session cookie"] --> B["Strict cookie parsing"]
    B --> C{"Missing or duplicate name?"}
    C -->|"Yes"| X["Reject / require re-login"]
    C -->|"No"| D["Look up session store"]
    D --> E{"Active, unexpired,<br/>unrevoked?"}
    E -->|"No"| X
    E -->|"Yes"| F["Determine principal + assurance"]
    F --> G{"Authorized for resource/action?"}
    G -->|"No"| H["403 / deny per policy"]
    G -->|"Yes"| I["Process request"]
~~~

Never treat the name `__Host-session` as proof of a valid cookie. A client cannot fabricate a server-side session simply by sending a string under the right prefix name. The server only accepts IDs issued by the system itself that remain valid.

## 11. Cookie prefixes, XSS, and CSRF

### XSS

Authentication cookies should have HttpOnly; if using the `__Host-Http-` prefix on supporting browsers, the browser also checks that the cookie was set via an HTTP response. Nevertheless:

- HttpOnly prevents regular JavaScript from reading the cookie value.
- XSS can still make same-origin requests; the browser attaches the cookie automatically.
- XSS can read response contents that the page is allowed to read, alter the UI, or perform actions within the session.
- Prefixes do not fix missing output encoding, sanitizers, or vulnerable script dependencies.

Therefore, contextual output encoding, avoiding HTML injection, CSP, third-party script controls, and XSS testing remain necessary.

### CSRF

Cookies are typically sent automatically by the browser according to scope and SameSite. An attacker can cause a victim's browser to send requests to the application without knowing the cookie value. Prefixes do not change this principle.

For state-changing endpoints:

- Use CSRF tokens bound to the session/transaction.
- Check Origin and Referer per policy.
- Choose an appropriate SameSite; do not treat Lax/Strict as a reason to drop all other controls.
- Never use GET to change state.
- Require step-up for sensitive actions such as adding a passkey, changing recovery email, or creating an API key.

## 12. SSO and cookie prefixes

Federated OIDC/SAML login flows typically redirect across multiple hosts. RP, IdP, and application cookies each have their own scope. Do not share a single domain-wide session cookie merely to make SSO easier.

A better model:

1. The user authenticates at the IdP via an OIDC/SAML flow.
2. The RP validates state, nonce, issuer, audience, signatures, and protocol bindings.
3. The RP creates its **own session** for its host.
4. The RP sets a host-only session cookie, such as **__Host-session**.
5. When the user opens another application, that application runs its own federation flow and creates its own session after verifying the result.

Cookie SameSite can affect cross-site callbacks. Choose configurations aligned with the response mode and actual OIDC/SAML flow, and test on target browsers. Never drop Secure or widen Domain broadly just to patch callback errors.

## 13. Examples of valid and invalid configurations

### Host-only session cookie

~~~http
Set-Cookie: __Host-session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

In browsers supporting `__Host-`, this configuration satisfies prefix conditions. The server must still manage TTL, rotation, and revocation.

### Secure cookie with Domain

~~~http
Set-Cookie: __Secure-sso=OPAQUE_VALUE; Domain=example.org; Path=/; Secure; HttpOnly; SameSite=None
~~~

This configuration can fit when subdomain sharing is genuinely needed and all subdomains in scope are trusted. The `__Secure-` prefix does not make the cookie host-only.

### Examples rejected by supporting browsers

~~~http
# Missing Secure
Set-Cookie: __Secure-session=abc; Path=/; HttpOnly

# __Host- with Domain
Set-Cookie: __Host-session=abc; Domain=app.example.org; Path=/; Secure; HttpOnly

# __Host- missing Path=/
Set-Cookie: __Host-session=abc; Path=/admin; Secure; HttpOnly

# __Host-Http- missing HttpOnly
Set-Cookie: __Host-Http-session=abc; Path=/; Secure
~~~

Exact behavior depends on whether the browser supports the respective prefix. In unsupported browsers, the cookie name may be treated as a normal name; hence, the server must always set full, proper attributes and test user agents.

## 14. Testing cookie prefixes

A test suite should verify both accepted and rejected cases:

| Scenario | Expected result on supporting browser |
| --- | --- |
| `__Secure-id` over HTTPS with Secure | Accepted if other cookie conditions are valid. |
| `__Secure-id` missing Secure | Rejected. |
| `__Secure-id` set from insecure HTTP | Rejected per secure origin rules. |
| `__Host-id` with Secure, Path=/, no Domain | Accepted as a host-only cookie. |
| `__Host-id` with Domain, even matching hostname | Rejected. |
| `__Host-id` with Path other than `/` | Rejected. |
| `__Host-id` missing Secure | Rejected. |
| `__Http-id` missing HttpOnly or Secure | Rejected on browsers supporting this prefix. |
| `__Host-Http-id` with Domain or missing Path=/ | Rejected on browsers supporting this prefix. |
| JavaScript attempts to create an HttpOnly cookie via document.cookie | Cannot set HttpOnly; browsers supporting the Http prefix also enforce specific conditions. |
| Older browser without prefix support | Do not rely on prefix enforcement; verify cookie attributes and server-side validation independently. |
| Subdomain tries to set a Domain cookie named `__Host-` | Supporting browser rejects the prefix-violating cookie. |
| Request contains two cookies with the same session name | Parser handles deterministically or rejects; does not pick a value at random. |

### Application testing

- Inspect actual `Set-Cookie` headers across all login, refresh, and rotation responses.
- Verify cookies do not appear in URLs, logs, or analytics.
- Test SSO callbacks and cross-site flows with the chosen SameSite setting.
- Confirm logout revokes the session server-side rather than only deleting the cookie.
- Verify browser support across supported desktop, mobile, and embedded webviews.
- Verify session ID unpredictability, TTL, rotation, and authorization independently of prefixes.

## 15. Implementation checklist

- [ ] Choose prefixes based on host scope and compatibility requirements.
- [ ] For host-only session cookies, prefer `__Host-` if target browsers support it.
- [ ] Always set Secure on authentication cookies.
- [ ] Set HttpOnly on session IDs and tokens not needing JavaScript access.
- [ ] Set Path=/ and omit Domain completely when using `__Host-`.
- [ ] Choose SameSite based on application/SSO flows and maintain proper CSRF protection.
- [ ] Do not share domain-wide cookies across subdomains outside the same trust domain.
- [ ] Check duplicate cookie names and use a parser with deterministic behavior.
- [ ] Do not treat a prefix as proof of authentication; the server must look up the session/token.
- [ ] Test browser support, webviews, and real login flows.
- [ ] Enforce session rotation, idle/absolute timeouts, logout, and server-side revocation.
- [ ] Maintain XSS prevention, CSP, output encoding, and CSRF protection.
- [ ] Never write raw cookie values or tokens into logs, traces, URLs, or telemetry.

## 16. Self-check questions

**Question 1.** Why must `__Host-session` have Path=/ and no Domain?

**Hint:** These are the prefix conditions ensuring the cookie is host-only, does not expand to parent domains, and applies across the host in supporting browsers.

**Question 2.** Does `__Secure-` prevent a cookie from being shared with subdomains?

**Hint:** No. This prefix requires a secure origin and Secure; Domain can still be set. For host-only behavior, `__Host-` rules are required.

**Question 3.** If a browser does not support cookie prefixes, can the server rely on the name `__Host-session` to conclude the cookie was created properly?

**Hint:** No. Older browsers may treat the prefix as an ordinary name. The server must set proper attributes and verify sessions server-side.

**Question 4.** Does HttpOnly prevent XSS from making requests using the session?

**Hint:** No. It prevents JavaScript from reading the cookie value; the browser still automatically sends the cookie in matching same-origin requests.

**Question 5.** Do cookie prefixes replace CSRF tokens?

**Hint:** No. Prefixes do not prove user intent and do not alter the browser's automatic sending of cookies.

**Question 6.** Why should a single domain-wide session cookie not be used merely to share login across all subdomains?

**Hint:** Every subdomain expands the trust surface; a weak subdomain can increase cookie injection/tossing risks. SSO can create separate sessions per host.

## 17. Key takeaways

**Cookie prefixes are naming rules that help supporting browsers enforce constraints when cookies are set.** `__Secure-` requires a secure origin and Secure; `__Host-` adds Path=/ and forbids Domain to create host-only cookies; `__Http-` and `__Host-Http-` add HttpOnly in supporting browsers. For a single host's session cookie, `__Host-session` with Secure, HttpOnly, and appropriate SameSite is a strong choice. Nevertheless, prefixes do not encrypt or authenticate sessions, do not prevent all XSS/CSRF, and do not replace TLS, server-side session validation, rotation, revocation, or authorization.
