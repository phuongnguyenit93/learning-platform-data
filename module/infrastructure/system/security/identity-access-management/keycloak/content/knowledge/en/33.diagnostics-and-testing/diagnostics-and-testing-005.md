# Login loop due to cookies, hostname, or browser policies

## 1. Identifying a login loop accurately

A login loop occurs when the browser repeatedly cycles through steps like:

```text
Application → Keycloak → application callback → application → Keycloak → ...
```

The user may have just entered their password and completed MFA successfully, yet still gets sent back to the login page. In another case, the user never sees the login screen and only sees the page reload or multiple consecutive redirects.

A loop is a symptom. Different root causes can produce the same outward pattern:

- Cookies are not stored or not sent on a required step.
- Public URLs, callbacks, and hostnames are mixed across multiple addresses.
- The browser blocks operations inside an iframe or third-party context.
- The application cannot find the login transaction or newly created session.
- Tokens are rejected, causing the application to endlessly restart login.

This lesson focuses on cookies, hostnames, and browser policies, while pointing out branches to separate from them. The goal is to find the first step where expected state is lost, then fix the exact configuration or application behavior.

Examples use the OIDC Authorization Code Flow to illustrate common paths. Principles regarding cookies, hostnames, and browser contexts also apply when Keycloak serves other applications or identity providers.

## 2. Three types of state that must not be confused

A single login typically involves multiple independent states:

| State | Managed by? | Purpose |
|---|---|---|
| Keycloak login session | Keycloak and Keycloak-scoped cookies | Track SSO session and related authentication state |
| Application login transaction | Application or its OIDC library | Bind callback to initiated request, protected by `state`, `nonce`, PKCE per flow |
| Application local session | Application, its cookies, and corresponding session store | Recognize user after successful callback processing |

Applications may store some states in memory, cookies, or web storage depending on architecture. Do not assume all applications use the same approach.

A Keycloak SSO session can remain completely valid while the application loses its own session cookie. In that case, each return to Keycloak may immediately succeed and bounce back to the application; the loop happens very rapidly.

Conversely, the application might still hold a local session while a hidden SSO check cannot see Keycloak's cookie. If the application handles that outcome by repeatedly restarting login, users still experience a loop.

Do not conclude "Keycloak cookies are broken" solely because the Keycloak URL appears repeatedly.

## 3. Standard flow and where state must be preserved

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Application
    participant K as Keycloak
    B->>A: Open protected page
    A-->>B: Create transaction and redirect to authorization endpoint
    B->>K: Login request
    K-->>B: Authenticate, create or reuse SSO session
    K-->>B: Redirect to callback with authorization code
    B->>A: Call callback in browser context
    A->>A: Verify transaction, state, and related conditions
    A->>K: Exchange code for tokens per configured flow
    K-->>A: Tokens or error
    A-->>B: Create application session and redirect to target page
    B->>A: Send application session cookie
    A-->>B: Authenticated content
```

What needs checking is not just whether Keycloak accepts the password. You must determine:

1. Does the application preserve the initial transaction until callback?
2. Does the callback reach the right host, scheme, path, and instance able to read state?
3. Does the application exchange the code and validate tokens successfully?
4. Does the browser accept the application session cookie?
5. Does the request to the target page send that cookie back?
6. Can the server decode the cookie or look up the corresponding session?

In browser-heavy applications, some steps are handled client-side. Keep the same state- and trust-boundary analysis; only the responsible component changes.

## 4. Capturing bounded traces

Use browser network and storage tools, enabling preserve-log across page navigations. Reproduce the failure once cleanly using a test account, then stop the loop for easier analysis.

Record:

- Browser, version, normal vs. private mode, and relevant privacy settings.
- Starting application URL, Keycloak URL, and callback URL.
- Request sequence, HTTP status codes, and `Location` headers of redirects.
- Which responses set cookies, for which host/path, and with what attributes.
- Whether the browser flags cookies as blocked or dropped.
- Which requests should have sent cookies but did not.
- First error in console and application/Keycloak logs in the same time window.
- Whether the issue affects one user, one tenant, one browser, or all users.

Cookies, authorization codes, tokens, and authentication details are sensitive data. HAR files or screenshots may contain them in headers, URLs, and response bodies. Share only sanitized artifacts via appropriate channels, with limited retention.

Do not enable logging of full tokens or cookies just to find a state bug. Usually, cookie names, attributes, error codes, observability-safe transaction IDs, and timestamps are sufficient.

### 4.1. Finding the shortest cycle

Instead of reading hundreds of requests, find the shortest repeating cycle:

```text
GET /protected
302 to Keycloak
302 back to /callback
302 to /protected
302 to Keycloak
```

Ask: why is the second `/protected` request still treated as unauthenticated?

If the cycle mainly stays inside Keycloak or between Keycloak and an identity provider, the investigation direction changes. In that case, trace authentication transactions, each party's cookies, and broker configuration instead of only inspecting the application session.

## 5. Under what conditions are cookies sent?

A response containing `Set-Cookie` does not guarantee the cookie was stored. A stored cookie also does not guarantee it will be sent on every request.

| Attribute or condition | Diagnostic role |
|---|---|
| Host and `Domain` | Determines which hosts can receive the cookie per cookie rules |
| `Path` | Restricts the paths on which the browser sends the cookie |
| `Secure` | Cookie is only sent over secure connections per browser rules |
| `HttpOnly` | Restricts JavaScript from reading the cookie; does not prevent browser sending valid cookies |
| `SameSite` | Controls cookie transmission based on site relationship and request context |
| `Max-Age` or `Expires` | Affects lifetime |
| Browser policies | May block, partition, or limit storage by context |
| Duplicate cookie names | Can cause server to receive multiple values across different paths/domains |

A host-only cookie, without a `Domain` attribute, is normally scoped to the host that created it. A cookie for `login.example.com` does not automatically become a cookie for `portal.example.com`.

This is normal behavior. Keycloak and applications normally keep separate cookies on separate hosts; Keycloak session cookies do not need to be shared with applications for OIDC to work.

`Path` helps select which requests receive a cookie, but must not be relied upon as a complete security boundary between untrusted applications on the same origin.

## 6. Same-site and same-origin are different concepts

**Origin** is defined by scheme, host, and port. **Site** in modern cookie policies relies on scheme and registrable domain per browser rules, not simple hostname comparison.

Simple examples using domain `example.com`:

| URL pair | Typical relationship |
|---|---|
| `https://portal.example.com` and `https://login.example.com` | Cross-origin, potentially same-site |
| `https://portal.example.com` and `https://login.identity.example` | Cross-origin and cross-site |
| `http://portal.example.com` and `https://portal.example.com` | Cross-origin; scheme difference can cause context to be treated as cross-site |
| Two different ports on same scheme and host | Cross-origin; port is not a site separator in the same way |

Public suffix rules and specific deployment environments can make simple string-suffix reasoning inaccurate. When diagnosing, rely on the actual browser context and warnings.

### 6.1. `SameSite=Lax`

Lax cookies can usually be sent in eligible top-level navigations, such as a cross-site GET navigation. They are not sent in all embedded requests or all cross-site POSTs.

An OIDC callback using query response over a GET navigation behaves differently from a callback using `form_post` over POST. If the cookie holding the application's login transaction is omitted on a cross-site POST callback, the application may report missing `state` or transaction not found.

Do not rely on temporary browser exceptions to guarantee authentication flows.

### 6.2. `SameSite=Strict`

Strict is more restrictive when requests originate cross-site. An application might not receive necessary cookies immediately upon returning from the identity provider.

Whether Strict is appropriate must be evaluated per cookie type and flow. Applying Strict to every cookie does not automatically make an OIDC flow both secure and functional.

### 6.3. `SameSite=None; Secure`

None allows cookies to participate in cross-site contexts per cookie mechanics, but major browsers require pairing it with Secure. Third-party cookie blocking policies can still stop cookies from working inside iframes.

Do not flip all cookies to None as a "quick fix." Identify which cookie needs to cross which context, preserve CSRF defenses, and follow software-supported configuration options.

## 7. Distinguishing top-level redirects from hidden iframes

An application may check the SSO session using an iframe or background mechanism. In cross-site contexts, Keycloak cookies may be treated by the browser as third-party cookies.

Common outcome:

```text
Main window login: succeeds
Session check in iframe: sees no session
Application treats result as requiring re-login
Application repeats same check after returning
```

This is not necessarily a lost Keycloak session. The cookie may exist and work in top-level navigations while being blocked in iframes.

When testing:

1. Separate interactive top-level login from hidden SSO checks.
2. Observe whether cookies are blocked in the iframe.
3. Check how the application handles an "unknown" or "no session" result from the background check.
4. Inspect fallback behaviors supported by the OIDC library or adapter in use.
5. Ensure the fallback does not endlessly invoke the same failing operation.

If third-party cookies cannot be relied upon, design the login experience using supported top-level mechanisms or a better-suited architecture. Do not require all users to disable browser protections as a permanent operating condition.

Partitioned cookies also do not automatically restore legacy cross-site SSO patterns. Compatibility depends on browser, partitioning context, and software capabilities; do not inject cookie attributes at a proxy and assume the problem is solved.

## 8. How inconsistent hostnames lose state

Suppose the application starts on:

```text
https://portal.example.com
```

but the callback returns to:

```text
https://portal-internal.example.net/callback
```

If the transaction cookie belongs only to `portal.example.com`, the callback lacks the needed cookie. The application may fail to validate the transaction and restart login.

Another case:

```text
Initial Keycloak: https://sso.example.com
Subsequent redirect: http://keycloak:8080
```

Changing hostname or scheme causes cookies, origins, return URLs, and security policies to mismatch. The browser may not even be able to reach the internal host.

Verify consistently:

- Keycloak's public URL.
- The application's public URL.
- Actual sent redirect URI and received callback.
- Hostname, scheme, port, and path in every `Location`.
- Proxy header configurations used by both Keycloak and the application.
- Public context path versus proxy rewrites.

Both Keycloak and the application may sit behind a proxy. Fixing Keycloak's hostname does not automatically fix an application building callbacks with an internal scheme or host.

### 8.1. Canonical hostname and aliases

A system may have multiple DNS aliases, yet host-only cookies and OIDC configs remain tied to specific URLs. Choose a canonical URL for each party and route consistently by design.

Do not widen cookie `Domain` to a parent domain just to mask users bouncing between hostnames. That can widen cookie exposure without resolving accompanying issuer, callback, or origin mismatches.

## 9. Secure flag errors and HTTPS awareness behind a proxy

In TLS-termination-at-proxy models, the backend may only see HTTP connections. If the application is unaware external users are on HTTPS, it may:

- Emit HTTP redirects instead of HTTPS.
- Set cookies with unsuitable attributes.
- Reject a request due to origin or URL mismatch.
- Ping-pong between two URLs with different schemes.

The proxy must supply accurate forwarding info and the backend must trust only authorized proxies. Configuration option names depend on version and software; verify against the exact deployment.

Do not fix this by removing Secure from authentication cookies. Authentication cookies over HTTP weaken session protection and do not guarantee compatibility with SameSite rules.

Inspect external responses received by the browser as well. A proxy might unexpectedly rewrite `Set-Cookie`, `Location`, Domain, or Path. Compare behavior across layers in a controlled manner to pinpoint where values change.

If browser policies report a cookie was rejected due to Secure requirements or an insecure URL, that is direct evidence to fix; do not keep extending session timeouts looking for relief.

## 10. Path, stale cookies, and migrated configurations

After moving an application or Keycloak from root to a prefix like `/auth`, old cookies may carry a different Path than new requests. Conversely, a new cookie set with an overly narrow Path may fail to reach the callback or session-protected resources.

Cookies with the same name but different Domain or Path can coexist. When the browser sends multiple values with the same name, server parsing can behave confusingly, especially after a hostname/path migration.

Inspection workflow:

1. List relevant cookies by name, host/domain, and path without copying secret values.
2. Identify which response creates or clears each cookie.
3. Compare against the callback and target page host/path.
4. Check whether a proxy rewrites cookie attributes.
5. When testing cookie clearing, clear only the needed scope and record results.

If clearing cookies lets login succeed once before the bug returns, something may still be writing incorrect or duplicate cookies. Clearing cookies is a test to narrow a hypothesis, not a substitute for fixing configuration.

Exact cookie names and detailed roles can change across Keycloak versions or app libraries. Do not manually alter cookies via JavaScript or proxies based solely on a guide for a different version.

## 11. Classifying loops from network traces

| Observed cycle | Step to investigate first |
|---|---|
| Keycloak repeatedly prompts for credentials before callback | Keycloak cookies/transaction, hostname, proxy, or authentication flow |
| Callback reports missing/wrong state and redirects back to login | Application transaction state, callback cookies, SameSite context |
| Callback succeeds, target page treats user as unauthenticated | Application session cookie, session store, cookie protection keys, app cluster |
| Fails only on iframe SSO check | Third-party cookie policy, iframe, and fallback behavior |
| App received token, API errors trigger login redirect | Token validation, audience, issuer, expiration, or authorization |
| URL alternates between HTTP/HTTPS or two hosts | Public URL, proxy headers, and hostname canonicalization |
| Fails intermittently after switching nodes | Cluster config, state sharing, keys, and routing |

In particular, an API returning 403 due to missing permissions must not be interpreted by the application as "need to re-login" infinitely. Re-logging in does not create permissions policy has not granted.

Similarly, a token rejected due to wrong issuer requires fixing the trust contract and issuing URL; changing cookies will not solve that cause.

## 12. Application state lost even when cookie is sent

If the request already carries the appropriate cookie yet the server still fails to recognize the user, leave the "browser is not sending cookies" branch and inspect server-side.

Examples:

- Application uses single-node in-memory session storage, while callback and target page hit different nodes.
- Nodes have mismatched cookie protection keys and cannot decrypt each other's cookies.
- Shared session store is unavailable or records expire prematurely.
- Cookie/session configuration differs across deployment rollouts.
- OIDC transaction was consumed, expired, or overwritten when the user opened multiple tabs.

Sticky sessions can affect routing paths, but do not substitute for state-sharing or key design required by the architecture. Nor should sticky sessions be slapped on blindly to hide poorly understood inconsistencies.

For multi-node Keycloak, verify cluster status, configuration parity, and mechanisms required by the deployment. Do not assume every node-switching failure is a missing cookie.

Clock skew can also cause transaction or token expiration errors. When cookies are sent properly and errors mention timing, inspect clocks and lifetime policies instead of editing Domain further.

## 13. Three real-world scenarios

### 13.1. POST callback lacks transaction cookie

**Symptom:** Keycloak authenticates successfully; app callback receives a cross-site POST; logs report transaction not found or state unverifiable. The application then restarts login automatically.

**Evidence to seek:** Transaction cookie existed before leaving the app but was omitted on callback; browser devtools indicate a SameSite or request-context reason.

**Resolution:** Configure transaction cookies and response mode as supported by the library, ensuring compatibility with the flow while keeping state, nonce, and PKCE checks intact. Do not disable state checks to accept unbound callbacks.

### 13.2. Application session created on a different hostname

**Symptom:** Callback runs on `app.example.com`, but the final redirect sends the user to `www.app.example.com`. The session cookie belongs only to the first host. The target page prompts for login again.

**Evidence to seek:** `Set-Cookie` on callback, host-only cookie, and `Location` redirecting to another host; request to target page lacks the session cookie.

**Resolution:** Unify the canonical hostname and how the application constructs public URLs. Re-check valid redirect URIs. Do not automatically widen cookie scope without evaluating why two hosts exist and security impacts.

### 13.3. Hidden SSO fails in browsers blocking third-party cookies

**Symptom:** Interactive login succeeds; once the app loads, an SSO-check iframe fails to see the session. The app redirects back to login and the cycle repeats.

**Evidence to seek:** Keycloak cookie is sent on top-level navigation to Keycloak but blocked inside cross-site iframe; the loop starts from the hidden SSO check handler.

**Resolution:** Use supported fallback behavior, bound automatic retries, and design login suitable for environments without third-party cookies. Do not tell users to turn off browser protections as a default solution.

## 14. Verified remediation workflow

Apply one change at a time following an evidence-backed hypothesis:

1. Pick a representative environment and test account.
2. Record the redirect chain and the first step where state is lost.
3. Identify the state category: Keycloak, app transaction, or app session.
4. Check cookies being set, stored, and sent at each step.
5. Compare host, scheme, port, path, and same-site/third-party context.
6. If cookies are sent properly, inspect server-side logs and state.
7. Fix the root cause in managed config, then verify effective runtime config/artifacts.
8. Re-run happy path, error paths, and supported browsers.
9. Confirm the loop stopped while security checks remain active.

Avoid changing SameSite, disabling HTTPS, widening redirect URIs, and extending session lifetimes simultaneously. When multiple variables change together, it is hard to tell the root cause and evaluate impact.

Applications also need bounded failure handling. After an unrecoverable transaction or token error, display an actionable error and let the user intentionally restart rather than trapping them in an infinite cycle.

## 15. Post-fix test matrix

| Case | What to confirm |
|---|---|
| First-time login | Callback binds properly and app session is recognized |
| Existing SSO session | App completes flow without looping |
| App session expired, Keycloak session active | Re-establishes session per design without looping |
| Keycloak session expired | User re-authenticates per policy |
| Browser blocking third-party cookies | Fallback works or clear state is displayed |
| Private browsing mode | Behavior fits supported scope without infinite self-loop |
| OIDC GET/POST callbacks used in system | Cookies and transaction checks work in each context |
| Multiple tabs or hitting back to old page | Old transactions handled safely; does not break new flow |
| Switching app or Keycloak nodes | Sessions and transactions handled per cluster architecture |
| User lacking API permissions | Receives proper denial, not routed into infinite login |
| Logout then login again | Cookies and sessions managed per chosen policy |
| Non-canonical hostname/path | Routed or rejected by design, no unintended state loss |

If the system has multiple tenants or identity providers, include representative cases across distinct configurations. Passing on a single same-site client does not prove cross-site flows or external brokers also work.

## 16. Workarounds to avoid

- Disabling state or nonce checks to bypass callback errors.
- Dropping Secure or using HTTP for auth sessions because backend HTTPS is misconfigured.
- Setting all cookies to `SameSite=None` without analyzing context.
- Sharing session cookies across all subdomains to mask hostname changes.
- Opening redirect URIs with overly broad patterns to accept any callback.
- Trusting forwarding headers from any source without a proxy boundary.
- Treating clearing cookies or disabling browser policies as a long-term operational fix.
- Turning every 401/403 error into a new login attempt.
- Relying on cookie names and behaviors from another Keycloak version without verifying.

These approaches may alter symptoms while breaking transaction binding or widening trust boundaries unintentionally.

## 17. Diagnostic exercise

A partner portal at `https://portal.company.example` uses Keycloak at `https://identity.provider.example`. Main-window login succeeds. As soon as the portal loads, it runs an SSO check in an iframe, gets a no-session result, and redirects to login. The user returns to the portal and the cycle repeats.

Observed data:

```text
1. Keycloak session cookie exists.
2. That cookie is sent during top-level navigation to Keycloak.
3. The cookie is omitted inside the portal's iframe.
4. Application session was created successfully after callback.
5. The loop originates from handling the hidden SSO check result.
```

Explain:

1. Why should you not conclude the user lost their Keycloak session?
2. Which browser policy fits the symptoms above?
3. Which cookie should be checked first: Keycloak session cookie or app session cookie?
4. How should the application handle being unable to run a hidden SSO check?
5. Which test proves the fix works when third-party cookies are blocked?
6. Why do disabling state checks or changing the issuer fail to fix the root cause?

An appropriate resolution stops treating failed hidden checks as a signal for infinite re-login, applies supported fallback behavior, and retains full transaction checks. Then separately test top-level flow and session checking in target browser environments.

## 18. Key principle to remember

Successful authentication at Keycloak does not guarantee the application preserved its transaction and session. To locate a loop, trace the redirect chain to the exact first step where state is lost.

Separately check whether cookies are set, stored, and sent; compare hostname, scheme, path, and browser context. Once cookies arrive at the right place, check server-side state and error handling. This approach fixes root causes while preserving the login flow's security boundaries.
