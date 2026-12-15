# Cookie Secure

## 1. What does the Secure attribute protect?

`Secure` is a cookie attribute instructing the browser to send the cookie only over connections it considers secure—in standard web deployments, HTTPS. For cookies carrying session information, the goal is preventing the browser from sending session secrets over unprotected HTTP in transit.

For example, a login response might issue a cookie like this:

```http
Set-Cookie: __Host-session=opaque-session-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

In this example, `Secure` governs cookie transmission conditions. It does not encrypt the cookie value itself, authenticate the user, hide the cookie from JavaScript, or prevent all forms of request forgery.

A requirement saying “cookies must be secure” is therefore insufficiently specific. The specification must identify which cookies require `Secure`, which issuance paths are subject to the requirement, where final headers are observed, and how to handle applications running behind proxies or multiple TLS termination layers.

The value `opaque-session-value` is only an illustrative placeholder. A real system must still generate, store, validate, and revoke session info per separate requirements; adding `Secure` does not turn a predictable value into a secure session secret.

## 2. From session-exposure risk to control requirements

Suppose a browser holds a session cookie lacking `Secure`. The user logged in over HTTPS, then later opens an HTTP URL that still matches the cookie scope. The cookie can be sent in the HTTP request before the server returns a redirect to HTTPS. The redirect happens after that request and therefore cannot retroactively protect already-transmitted data.

With a `Secure` cookie and a standard deployment domain, the browser does not send that cookie in HTTP requests. This is the direct protection of the attribute.

| Risk | What Secure contributes | Controls still required |
|---|---|---|
| Cookie sent over scope-matching HTTP | Restricts browser from sending cookie over insecure channel | HTTPS, HTTP access control, and appropriate anti-downgrade policy |
| JavaScript reading session cookie | Does not directly prevent | `HttpOnly`, code-injection prevention, and app-side controls |
| Forged request from another context | Does not directly prevent | `SameSite` policy and suitable anti-CSRF mechanisms |
| Cookie with predictable value | Does not fix | Sufficiently strong secret generation and proper session management |
| Token written to logs or URLs | Does not protect already-leaked copies | Limit where secrets live, data masking, and log controls |
| User machine or browser extension compromised | Does not provide complete protection | Device controls and risk-based authentication |
| Stolen session used over HTTPS | Does not distinguish legitimate user from secret holder | Revocation, session limits, and re-authentication per policy |

This is a cookie transport-protection attribute depending on supporting client behavior. The server must still reject unauthorized access paths and validate sessions; one must never rely solely on clients behaving properly.

## 3. Reading Set-Cookie and Cookie accurately

### 3.1. Secure is a flag, not a Boolean variable in the header

Standard syntax sets `Secure` as a standalone attribute:

```http
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly
```

Do not use `Secure=false` to express that a cookie does not need protection. Framework Boolean config parameters are a separate layer; emitted headers must use the flag semantics browsers actually parse.

Each cookie must be verified from actual emitted headers, not just by checking a config variable name. If libraries, proxies, or filters rewrite headers, the final result may differ from the config where the cookie was created.

### 3.2. Requests do not echo cookie attributes back

When sending requests, browsers send cookie names and values, not attributes like `Secure`, `HttpOnly`, or `SameSite`:

```http
Cookie: __Host-session=opaque-session-value
```

Therefore, the backend cannot inspect a `Cookie` header and assert the cookie was issued with `Secure`. Any arbitrary client can also craft that header. Configuration evidence must come from cookie-issuing responses and verified client behavior, while session acceptance remains server-decided.

If a response issues multiple cookies, preserve individual `Set-Cookie` headers. Do not arbitrarily fold them into a comma-separated string; cookie syntax and parsing differ from ordinary list headers.

### 3.3. Distinguish sending cookies from protecting stored data

`Secure` does not mandate encrypting cookies on the device’s disk, nor does it hide values from tools owned by the browser’s user. TLS protects the connection; the `Secure` attribute avoids sending cookies over connections failing that condition. Copies in logs, application memory, or diagnostics require separate protection.

## 4. Combining with cookie scope and other attributes

### 4.1. Secure and HttpOnly

A cookie with `Secure` but without `HttpOnly` can still be accessed by JavaScript whenever other cookie-access conditions allow. Conversely, `HttpOnly` does not replace `Secure`: blocking reads via JavaScript APIs does not protect cookie transmission over HTTP.

Session cookies not needed by client-side code should typically be specified with both attributes. However, `HttpOnly` also does not render a code-injection flaw harmless: malicious script on the page can still trigger requests using the user’s session even without reading the cookie value directly.

### 4.2. Secure and SameSite

`SameSite` governs site-related cookie-sending contexts, whereas `Secure` governs transport-channel conditions. Neither attribute may be inferred from the other.

When a product requires cookies in certain cross-site flows, config must account for supported browsers’ requirements. For example, cookies using `SameSite=None` in browsers supporting this mechanism must be configured with `Secure`; yet having both attributes still does not guarantee third-party contexts allow sending cookies, given client privacy and storage policies.

Do not remove `Secure` to fix a broken login or integration flow. Diagnose whether the failure stems from cookie-sending context, domain scope, proxy config, browser policy, or callback handling.

### 4.3. Domain, Path, and cookie name prefixes

`Secure` does not narrow a cookie to a single host or path. Setting a broad `Domain` allows the cookie to be sent to many matching hosts over HTTPS. An untrusted subdomain remains a problem even when connections to it use TLS.

`Path` controls path-based cookie sending scope, not a trust authorization boundary between applications. Cookies are also not isolated by port the way many picture origins: two apps on different ports of the same host must not be treated as independent cookie jars.

Name prefixes can help supporting browsers enforce additional constraints:

| Prefix | Related constraints | Design significance |
|---|---|---|
| `__Secure-` | Cookie must carry `Secure` and be issued from a matching secure connection context | Adds reception checks; does not forbid `Domain` by itself |
| `__Host-` | Has `Secure`, `Path=/`, no `Domain`, plus matching secure issuance context | Helps bind cookie to issuing host and avoid overly broad scope configs |

Prefixes are case-sensitive and do not automatically add `HttpOnly` or `SameSite` policy. Nor do they provide port isolation. Enforcement from prefixes must be assessed across supported clients; servers must not treat prefixed names as substitutes for session checks.

## 5. HTTPS, redirects, and HSTS

### 5.1. Do not issue sessions over HTTP paths

Login routes, authentication callbacks, and endpoints issuing or renewing session cookies must use HTTPS per deployment contract. An HTTP response carrying `Secure` neither encrypts that response nor turns an HTTP issuance path into a secure path.

Browsers may reject `Secure` cookies set from contexts failing security conditions. Some local development environments apply special handling, so working on a developer machine does not prove public configuration is correct. Requirements and verification must anchor on HTTPS environments matching production deployment.

For HTTP endpoints, lock down concrete behavior: reject, or redirect for requests permitted by design. Either way, do not issue session secrets or process sensitive logins over HTTP while counting on a redirect in a later step.

### 5.2. HSTS serves a different purpose

HSTS tells supporting clients that a host must be accessed over HTTPS per received policy. It can reduce the risk of clients making HTTP requests once policy is active, yet does not replace setting `Secure` on sensitive cookies.

Host scope, subdomains, max-age, and mechanisms for clients to know policy prior to first visit require separate evaluation. Do not assume every client knows the policy just because the server just added the header to one HTTPS response.

Never promise that an HTTP-to-HTTPS redirect prevents exposure of an improperly issued cookie. The HTTP request may have already left the client before receiving any response.

## 6. Deploying behind reverse proxies or load balancers

### 6.1. Distinguish external connections from internal connections

Architectures often follow this path:

```text
Browser -- HTTPS --> TLS-terminating proxy -- internal connection --> application
```

The application may observe only the internal connection and think the request is HTTP. If adding `Secure` depends entirely on that perception, cookies sent back to browsers may lack the attribute even though users connected via HTTPS.

Requirements must specify who decides cookie attributes. For a public service supporting only HTTPS, session cookies can be configured to always carry `Secure` rather than relying on per-request inference, while properly controlling application access paths.

If the application uses original-protocol info forwarded by a proxy, trust data only from identified trusted proxies. Client-supplied headers like `X-Forwarded-Proto` must not dictate whether a session-issuance path is considered secure. Entry points must sanitize forwarded headers at defined trust boundaries and block direct paths bypassing controls.

### 6.2. Secure does not protect every hop in the architecture

The `Secure` attribute governs browser cookie-sending behavior; it does not encrypt connections from proxy to backend. If cookies cross an internal leg not protected per requirements, risk on that leg persists.

Specifications must state protection requirements and trust bounds for every hop handling secrets. Do not use “cookie is Secure” to conclude TLS termination at a proxy suffices for every architecture.

Proxies, gateways, and applications can also all modify `Set-Cookie`. Avoid multiple layers applying conflicting rules, stripping attributes, or adding duplicate-named cookies. Verification evidence must inspect the actual headers exiting the client-facing edge, identifying which layer introduced any discrepancy.

## 7. Covering the entire session cookie lifecycle

### 7.1. Issuance paths easily overlooked

Proper config on the login page does not guarantee every other path is right. Inventory of cookie issuance or replacement paths to inspect:

- Login with application credentials.
- Callbacks from identity providers.
- Completing multi-factor authentication or elevating assurance.
- Session renewal and session ID rotation.
- Account recovery when that flow creates an authenticated session.
- Remember-me mechanisms or refresh cookies capable of creating new sessions.
- Administrative or support workflows permitted to impersonate per policy.
- Error pages, redirects, or middleware that may re-create cookies automatically.

Classify by actual privilege-granting capability. A cookie not named `session` that can be exchanged for a session still needs protection commensurate with its credential role.

### 7.2. Do not let renewals drop Secure

Every response re-issuing a cookie must preserve mandatory attributes. Do not assume a previously set attribute persists automatically if the application emits a fresh `Set-Cookie` without it.

Example to avoid:

```http
Set-Cookie: session=new-opaque-value; Path=/; HttpOnly
```

If this is a session cookie in a public HTTPS-only environment, the response above lacks `Secure`, regardless of whether the initial login response included it.

### 7.3. Deletion and handling legacy cookies

Deleting cookies on the client must match the identifying scope of the issued cookie—specifically name, host or `Domain`, and `Path`. If multiple same-named cookies exist across scopes, deleting one does not eliminate the others.

Example expiring a `__Host-` prefixed cookie over an HTTPS response:

```http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

Simultaneously, the server must invalidate the session per logout requirements. Client-side cookie deletion does not revoke copies of the session value held by others.

If the system previously issued cookies lacking `Secure`, migration plans must inventory legacy scopes, reset or delete the right cookies, and decide whether to revoke old sessions based on risk. Simply flipping on new config does not fix already-issued cookies immediately, nor revoke secrets that may have been exposed.

## 8. Writing verifiable requirements

The following requirements illustrate turning “protect session cookies in transit” into observable behaviors. Cookie names and scopes must be replaced with the real system’s inventory.

| ID | Sample requirement | Evidence or intended verification scenario |
|---|---|---|
| CS-01 | Every cookie able to authenticate or re-issue a session on public web interfaces must carry `Secure` in all creation, replacement, or renewal responses. | Inventory cookies and inspect each issuance path at the client-facing edge. |
| CS-02 | The system may issue session secrets only over permitted HTTPS routes; HTTP endpoints must not create authenticated sessions or return session secrets in responses. | Send requests to HTTP routes and inspect responses plus server-side session state. |
| CS-03 | Across supported browsers on standard verification domains, `Secure` session cookies must not appear in scope-matching HTTP requests. | Issue cookie via HTTPS then observe HTTP requests using non-sensitive test data and sessions. |
| CS-04 | Session cookies unneeded by JavaScript must carry both `Secure` and `HttpOnly`; `SameSite` policy must be specified separately per business flow. | Inspect final headers and test in-scope access flows. |
| CS-05 | Single-host session cookies must not carry broad `Domain` attributes without an approved sharing requirement; `__Host-` configs must satisfy corresponding constraints. | Observe headers, client cookie jars, and requests to other hosts or subdomains. |
| CS-06 | Forwarded-protocol headers from untrusted sources must not cause the system to issue cookies with altered policies or admit forbidden issuance routes. | Send spoofed protocol headers at the public edge and test in-scope direct paths. |
| CS-07 | All session rotations and authentication callbacks must preserve mandatory cookie attributes. | Compare headers before and after federated login, MFA, and renewal. |
| CS-08 | Upon logout, the system must invalidate the session server-side and emit properly scoped cookie-expiry directives over HTTPS. | Replay old test session values and check cookies across all issued scopes. |
| CS-09 | The system must detect ambiguous same-named session cookies across differing scopes; handling must not depend on arbitrarily picking the first value. | Create same-named test cookies under different paths or host scopes matching defined scenarios. |
| CS-10 | Logs and operational evidence must not record raw authentication cookie values, even when those cookies carry `Secure`. | Inspect application, proxy, and observability logs using test sessions. |

CS-03 tests supporting client behavior, whereas CS-02 and server-side session checks control system access paths. A custom client intentionally sending a cookie over HTTP does not prove browsers violate the attribute, yet it explains why servers still need explicit HTTP-handling policies.

Do not take results from one endpoint or one browser as system-wide evidence if multiple issuance paths, domains, or client types are in scope.

## 9. Example: administrative portal behind a proxy

An admin portal serves solely at `https://admin.example.test`. A proxy terminates TLS and forwards requests to the application. The session cookie needs no sharing across hosts and no direct JavaScript access.

The issuance contract can be described as:

```yaml
cookieName: __Host-admin-session
secure: true
httpOnly: true
path: /
domainAttribute: OMIT
sameSite: Lax
publicTransport: HTTPS_ONLY
forwardedMetadataPolicy: TRUST_CONFIGURED_PROXY_ONLY
sessionLifecycle:
  preserveCookieAttributesOnRotation: true
  invalidateServerSessionOnLogout: true
```

This is an illustrative requirement config, not a ready-to-use config file for every framework. Choosing `Lax` must also fit actual login and integration flows; do not assume all applications share the same cookie-sending context needs.

Final response to the browser:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-admin-session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

`Cache-Control` illustrates a separate requirement for responses containing sensitive data; it neither replaces `Secure` nor retracts already-copied data.

Even if the framework sees the internal connection as HTTP, public configuration must still emit proper `Secure` cookies. If someone sends `X-Forwarded-Proto: http` externally, that header must not strip the flag from session cookies. If they send `X-Forwarded-Proto: https` to a forbidden HTTP route, it must not turn that route into a valid issuance path either.

## 10. Required acceptance scenarios

The scenarios below support implementation design and later verification, not already-run test results.

**Login over HTTPS:** Cookie-issuing response must have the exact name, `Secure`, and other mandatory attributes. Check both actual headers and client cookie acceptance, not only UI login success.

**HTTP access post-login:** Using test domains and non-sensitive data, observe requests. `Secure` cookies must not be sent by supported browsers; HTTP responses must not issue a replacement authenticated session.

**Redirect from HTTP:** Inspect initial requests and redirect responses separately. Ending at HTTPS must not excuse an unflagged cookie sent in the initial request.

**Session renewal or rotation:** New session must carry rotated values and preserve protective attributes. A renewal branch missing flags fails the requirement even if initial login succeeded.

**Alternate callback paths:** Complete federated login or step-up authentication via another endpoint. Cookies created on that branch must follow the same policy, even if different middleware creates them.

**Proxies and spoofed headers:** Send forwarded-protocol headers from untrusted sources. Cookie attributes and session-issuance authorization must not deviate from the contract.

**Duplicate-named cookies:** Create same-named test cookies on another path or host scope to verify handling. Do not pass simply because a tool displays one entry with `Secure` while another entry coexists.

**Logout and old cookies:** Confirm expiry directives match issued cookie scopes, then attempt replaying old session values to verify server-side revocation. Both goals must be confirmed independently.

**Local vs. deployment environments:** Results on a dev host with special treatment do not replace HTTPS verification on domains representing public environments.

## 11. Evidence and common specification mistakes

Evidence should record endpoint, flow type, host, proxy path, config version, cookie name, attribute presence, and client behavior results. Mask authentication cookie values; verifying flags does not require storing raw session secrets in reports.

| Understanding or practice | Problem | How to specify more clearly |
|---|---|---|
| “Using HTTPS so cookies are automatically secure” | Unflagged cookies can still be sent in matching HTTP contexts | Mandate flag on every sensitive cookie and check all issuance paths |
| “Secure means the cookie is encrypted” | Confuses transport condition with value or storage encryption | State role of TLS and locations holding copies of secrets |
| “HttpOnly is enough” | Does not protect against sending over HTTP | Apply both requirements independently |
| “Only need to fix app config” | Proxies or other branches can alter headers | Observe final responses reaching the client |
| “Trust all Forwarded headers” | Clients can influence how apps perceive transport | Identify trusted proxies and block bypass routes |
| “Enabling Secure eliminates subdomain risk” | Broad `Domain` can still send cookies to unwanted hosts over HTTPS | Narrow host scope and control sharing needs |
| “Cookie deleted so session is revoked” | Copied session values remain usable | Server-side invalidation and replay verification |
| “Login is right so all flows are right” | Renewals, callbacks, or error pages may emit unflagged cookies | Inventory and verify the entire lifecycle |

A Cookie Secure specification must link the risk of transmitting secrets over insecure channels with emitted headers and client cookie-sending behavior. Results are reliable only when covering the full cookie scope, all issuance paths, and the deployment layers that actually handle sessions.
