# Modeling OAuth 2.0 and OpenID Connect Flows Within Test Scope

## 1. Why Model the Login Flow Before Running DAST?

Suppose a DevSecOps team runs OWASP ZAP against a staging ordering API. The scanner starts at `/api/orders`, receives `401 Unauthorized`, and retries with an expired cookie. The report shows very few alerts, even though customer-only and admin endpoints were never successfully reached. Another team gives the scanner a single admin-privileged access token for all tests and declares authorization safe—never checking whether Customer B can request Customer A's order.

The common root cause is **failing to model identities, sessions, and authorization boundaries before scanning**. For applications using OAuth 2.0 and OpenID Connect (OIDC), testing tools need to know who issues tokens, who consumes them, how the API validates them, what privileges users hold, and when sessions expire. Otherwise, a `401`, `403`, or redirect may reflect a **test setup error** rather than evidence of a vulnerability or API security.

This lesson belongs to the **Authentication and Sessions** chapter of the **DEVSECOPS_SAST_DAST** module. The module aims to distinguish source code analysis (**SAST**) from testing running applications (**DAST**), choose appropriate detection methods, verify alerts, handle false positives, and integrate tools like **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. Here, we build an **authentication and authorization flow model** as the foundation for authenticated DAST scope and SAST inspection of token, session, and access-control code.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **OAuth 2.0 (delegated authorization)** from **OIDC (identity layer built on OAuth 2.0)**.
2. Diagram the **Authorization Code + PKCE** flow across browser, client, authorization server/identity provider, and resource server.
3. Distinguish **authorization code, access token, ID token, refresh token, and session cookie**, and identify where each is allowed to appear.
4. Construct a **user–role–scope–resource–session state matrix** to define what DAST must scan.
5. Plan controlled login-traffic capture with ZAP without leaking tokens or scanning the identity provider by mistake.
6. Verify `401`, `403`, redirects, object permissions, and session bugs using SAST, DAST, and targeted API tests.
7. Integrate OAuth/OIDC checks into CI/CD with test accounts, synthetic data, and safety guardrails.

## 2. Understanding OAuth 2.0, OpenID Connect, and Application Sessions

### 2.1. What problem does OAuth 2.0 solve?

OAuth 2.0 is an **authorization framework** enabling a client to obtain scoped access to protected resources. For instance, a web app receives a token to call the Orders API on a user's behalf with scope `orders.read`. The token proves authorization within that system model, **not automatically complete proof of end-user identity**.

OAuth defines these core roles:

| Role | Responsibility | Illustrative Example |
|---|---|---|
| **Resource owner** | Entity capable of granting access to a resource under the authorization model. | Customer A user. |
| **Client** | Application requesting access and using tokens to reach resources. | Web frontend or backend-for-frontend (BFF). |
| **Authorization server (AS)** | Authenticates/obtains consent per policy and issues tokens to clients. | Staging identity provider. |
| **Resource server (RS)** | API hosting protected resources and validating tokens plus access policies. | Orders API. |
| **User agent** | Browser participating in login redirects. | Test user's browser. |

A system may host AS and RS on the same platform or split them into separate services. An **API gateway** may validate parts of a token, yet the backend must still enforce resource- and business-level authorization checks.

### 2.2. What does OIDC add?

**OpenID Connect** is an identity layer built on top of OAuth 2.0. When a client requests OIDC authentication (typically including scope `openid`), it can receive an **ID token** and user info per the OIDC contract to learn **who logged in**, provided the token is validated properly.

| Concept | OAuth 2.0 | OIDC |
|---|---|---|
| Primary goal | Grant scoped resource access. | Authenticate/verify user identity. |
| Key artifacts | Access token, optionally refresh token. | Adds ID token; still issues access token. |
| Token consumer | Resource server validates access token. | Client validates ID token; resource server validates access token. |
| User identity | Not guaranteed solely from an arbitrary access token. | ID token/UserInfo per contract and permitted scopes/claims. |
| Test focus | Scopes, audience, resource access, token lifecycle. | Adds issuer, nonce/claim validation, login/session binding, redirects. |

**Never substitute an ID token for an access token to call APIs merely because both can be JWTs.** ID tokens target the client (`aud` is the client); access tokens target the resource server. Validation rules and usage semantics differ.

### 2.3. Authentication, authorization, and sessions differ

- **Authentication:** Who is the subject, or how did the AS authenticate them?
- **Authorization:** Is the subject/client permitted to perform an action on a **specific resource**?
- **Session:** How does the application maintain logged-in state across requests via cookies, tokens, or other mechanisms?

A validly logged-in user does not automatically gain access to another user's resources. Likewise, a valid AS-issued access token does not prove the application enforces object/tenant permissions properly.

## 3. Mapping Trust Boundaries Before Scanning

Consider a staging architecture with these components:

```mermaid
flowchart LR
    U["Test user browser"] --> W["Web client / BFF"]
    U -. "Login redirect" .-> AS["Authorization Server / OIDC Provider"]
    W --> GW["API Gateway / WAF"]
    GW --> RS["Orders Resource Server"]
    RS --> DB[("Test DB")]
    W -. "Back-channel token request" .-> AS
    RS -. "JWKS or introspection if configured" .-> AS
```

Separate **public entry points** from **internal communication paths**:

- Browsers typically follow redirects to the IdP's authorization endpoint.
- The client or BFF may exchange the authorization code for tokens at the token endpoint server-to-server.
- APIs receive access tokens directly from the client or via a BFF/gateway, depending on design.
- Resource servers may verify JWTs locally via trusted public keys or call introspection for opaque tokens, as configured.
- An application session cookie may represent the session at the BFF; the browser **does not necessarily hold the access token directly**.

**Scope boundary:** authorization to scan `https://staging.example.test` does not automatically authorize active scanning against the IdP domain, third-party login pages, production callbacks, or every upstream service. Each linked system must be scoped separately with owner approval.

## 4. Authorization Code + PKCE Flow End to End

**Authorization Code + PKCE** is the standard flow for interactive logins. PKCE (*Proof Key for Code Exchange*) binds authorization-code exchange to the initiating client, mitigating code interception or misuse. Under OIDC, the client must also validate the ID token and bind it to the originating login request.

### 4.1. Sequence diagram

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant C as Client/BFF
    participant AS as Authorization Server
    participant API as Resource Server
    B->>C: 1. Open feature requiring login
    C->>C: 2. Generate state, nonce, and PKCE verifier/challenge
    C-->>B: 3. Redirect to authorization endpoint
    B->>AS: 4. Log in / consent in test environment
    AS-->>B: 5. Redirect to callback with code and state
    B->>C: 6. Send code + state to callback
    C->>C: 7. Verify state, session, and redirect
    C->>AS: 8. Exchange code + code_verifier at token endpoint
    AS-->>C: 9. Access token, ID token (OIDC), optional refresh token
    C->>C: 10. Validate tokens and establish session
    B->>C: 11. Request resource within session
    C->>API: 12. Call API with access token per design
    API-->>C: 13. Response per token and resource permissions
    C-->>B: 14. Result returned to user
```

This diagram illustrates a **web/BFF confidential client** for clarity. In SPAs/public clients, code exchange and token storage work differently: the browser itself may act as the client performing token exchange; **never assume a client secret can remain confidential inside browser JavaScript**. All variants still require proper rules for redirects, PKCE, token validation, storage, and request protection.

### 4.2. Building the authorization request

Illustrative request with **real values redacted**:

```http
GET /authorize?response_type=code&client_id=orders-web-stg&redirect_uri=https%3A%2F%2Fstaging.example.test%2Fauth%2Fcallback&scope=openid%20profile%20orders.read&state=STATE_TEST_RANDOM&nonce=NONCE_TEST_RANDOM&code_challenge=CHALLENGE_S256&code_challenge_method=S256 HTTP/1.1
Host: idp.staging.example.test
```

`STATE_TEST_RANDOM`, `NONCE_TEST_RANDOM`, and `CHALLENGE_S256` are placeholders, **not cryptographically random values for real use**. In real implementations, values must come from an appropriate cryptographic RNG bound to the session/request.

| Parameter | Role in Testing |
|---|---|
| `response_type=code` | Specifies authorization code flow, not implicit response. |
| `client_id` | Identifies the application registered with the AS. |
| `redirect_uri` | Registered callback validated by the AS per policy. |
| `scope` | Requested permissions; `openid` denotes an OIDC request. |
| `state` | Binds the redirect response to the initial request; helps protect against CSRF/login CSRF when designed properly. |
| `nonce` | Binds/verifies the ID token against the OIDC auth request and mitigates replay where nonce is required. |
| `code_challenge` and `code_challenge_method=S256` | Proves during code exchange that the client holds the matching `code_verifier`. |

`state`, `nonce`, and PKCE **do not replace each other**; they address distinct threats. Seeing a parameter in the URL does not prove the client/AS actually **verified** it at the required step.

### 4.3. Authorization response and token exchange

After the test user logs in, the AS redirects back to the client callback:

```http
HTTP/1.1 302 Found
Location: https://staging.example.test/auth/callback?code=<redacted-one-time-code>&state=<redacted-state>
Cache-Control: no-store
```

The client must match `state` against the stored request and consume the authorization code per design. At the token endpoint, the client sends the code along with the `code_verifier` it generated earlier; the AS validates it against the challenge. Confidential clients also perform appropriate client authentication.

**Never log or store authorization codes, code verifiers, access/ID/refresh tokens, or client secrets in plain logs, screenshots, tickets, or ZAP reports.** Codes are usually short-lived and single-use per AS policy, yet remain sensitive runtime secrets.

### 4.4. What must be verified after receiving tokens?

An OIDC client must validate the ID token per applicable profile/flow, typically checking:

- **Signature/algorithm** permitted by configuration using trusted keys; never trust algorithm choices dictated by an untrusted token.
- **`iss` (issuer)** matching the configured IdP.
- **`aud` (audience)** containing the exact client; apply multi-audience checks when required by OIDC rules.
- **Timestamps** such as `exp`, plus `iat`/`auth_time` where needed within allowed clock skew.
- **`nonce`** matched against the initiating request whenever nonce is used/required.
- Session and login state binding to prevent assigning authentication results to another user.

The **resource server** must enforce its own access-token acceptance rules: issuer, audience/target, expiration, signature or introspection, scopes, and profile/format-specific checks. Never let an API accept an ID token merely because its signature is valid; never assume access tokens are always JWTs.

## 5. Distinguishing Each Credential Type and When It Appears

| Artifact | Issued/Created By | Purpose | What to Watch During Scanning |
|---|---|---|---|
| **Authorization code** | AS after authorize step. | One-time exchange for tokens per policy. | Callback redirect; never log codes; verify single-use/TTL per design. |
| **PKCE code verifier** | Client before authorization request. | Proves authority to exchange the code matching the challenge. | Never place in authorize URL; protect during temporary storage and token exchange. |
| **Access token** | AS. | Access authorized resource servers. | `Authorization: Bearer ...` header or approved transport. |
| **ID token** | OIDC provider. | Authentication assertions for the client. | Verify `iss/aud/exp/signature/nonce` in context; never substitute for access token. |
| **Refresh token** | AS when granted. | Obtain new access tokens per policy. | Secure storage, rotation/revocation/lifetime; never send to resource APIs. |
| **Session cookie** | App/BFF or session store. | Ties browser to app session. | `Secure`, `HttpOnly`, `SameSite`, CSRF, and session lifecycle. |
| `state` / `nonce` | Client per request/flow. | Bind login requests and validate tokens. | Match after redirect, replay checks, session binding. |

An API may use **opaque** access tokens, whose payloads cannot be decoded directly like JWTs. Verification then relies on AS/RS config, introspection, or trusted state stores—**never infer permissions from token length or visual format**.

### 5.1. Scope is not role

For instance, an access token with `orders.read` only says the client/token holds **read-operation capability per policy**; it does not prove permission to view **every** order.

| Control Layer | Question |
|---|---|
| Valid token | Issued by trusted issuer, unexpired, right audience and policy? |
| Scope/permission | Allowed to invoke the order-reading group of operations? |
| Role | Does subject hold Customer, Support, or Admin role in the system? |
| Object authorization | Does this order belong to the user/tenant or within approved support scope? |
| Business state | Can a `PAID` order undergo the requested state transition? |

**BOLA/IDOR** can still exist even when token, scope, and role are all valid. Permissions must be tested on **individual resources**, not inferred from a scope label.

## 6. Web Sessions, Direct Tokens, and Browser Boundaries

### 6.1. BFF / cookie-session model

In a BFF architecture, the browser holds a **session cookie** and sends it to the web backend, while the BFF manages tokens to call downstream APIs. This keeps certain tokens out of the browser, yet testing must verify:

- Do cookies have appropriate `Secure`, `HttpOnly`, `SameSite`, and domain/path scope?
- Does the session **rotate its ID** on authentication/privilege elevation as designed (session fixation defense)?
- Does logout invalidate the server-side session rather than only clearing the client cookie?
- Do state-changing actions enforce CSRF defenses appropriate for cookies/auth?
- Could cookies leak over HTTP, misconfigured subdomains, or unintended requests?

`SameSite=Lax` or `Strict` mitigates some CSRF cases, **not a blanket guarantee that every request is safe**. Evaluate the architecture and threat model, especially with cross-site navigations, iframes, CORS, or trusted subdomains.

### 6.2. Direct client Bearer-token model

An SPA or native app may call the Orders API directly with an access token:

```http
GET /api/v1/orders HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted-test-access-token>
Accept: application/json
```

Here, testing focuses on **token acquisition, refresh, storage, replay, CORS, logout**, and how the scanner retains sessions without leaking tokens. Do not default to `localStorage` as universally safe; storage choices depend on client type, XSS resilience, BFF design, and security standards.

### 6.3. OAuth login does not imply a backend session exists

If an SPA obtains tokens and calls APIs directly, the web backend might create no session cookie at all. Conversely, if a BFF handles login, the scanner may need only a valid cookie for pages while downstream APIs receive BFF-managed tokens. **Verify the real architecture** before writing rules like “every request must carry an Authorization header” or “every request must carry a cookie.”

## 7. Mapping Authentication Touchpoints

Good modeling does more than list URLs. It records **entry points, methods, owners, state, and expected outcomes**.

| Touchpoint | Data/Credential | What Must Be Verified? |
|---|---|---|
| Client initiates login | `state`, `nonce`, PKCE challenge, redirect URI | Requests target only permitted IdPs; values protected and bound. |
| AS authorization endpoint | IdP login session, consent | App does not active-scan external IdPs out of scope. |
| Client callback | `code`, `state` | Matches initiating request, rejects forged/cross-session callbacks, prevents open redirects. |
| Token endpoint | Code/verifier, client authentication | Only legitimate client can exchange code; token responses never leaked. |
| OIDC discovery/JWKS | `issuer`, `jwks_uri`, metadata | URLs and keys come from trusted configured sources. |
| Application session | Cookie/session ID, expiry | Session fixation, cookie flags, logout, rotation. |
| Resource server | Access token, scopes, ownership | Issuer/audience/expiry checks, scopes, per-object permissions. |
| Token refresh | Refresh token, session binding | Lifetime, rotation/reuse/revocation per policy. |
| Logout and expired session | Old cookies/tokens | App session denied once expired/revoked; access tokens may stay valid until expiry unless revoked. |

Not every system exposes all endpoints. For example, `client_credentials` for service-to-service auth has no browser session or interactive OIDC user ID token.

## 8. Defining DAST Scope by Identity and Privileges

### 8.1. Scope is more than host/path

An authenticated test case should be specified at minimum by:

`(environment, entry_point, endpoint, method, identity, scopes, role, object_owner, session_state)`

For example, `GET /api/v1/orders/{id}` with Customer A and Customer B are **two separate tests** despite sharing one URL template. Sending every request with an Admin token fails to test Customer-level BOLA.

### 8.2. Account–privilege–resource matrix

| Test Principal | Expected Scope/Role | Resource | Expected Behavior |
|---|---|---|---|
| Anonymous | No token | `GET /api/v1/orders` | Denied per policy, typically `401`. |
| Customer A | `orders.read` / Customer | A's `order-A-1` | Reads allowed fields. |
| Customer B | `orders.read` / Customer | A's `order-A-1` | Does not disclose A's data. |
| Customer A | Missing `orders.write` | Order modification test | Denied per policy. |
| Support test | Limited support permissions | Orders in assigned tenant | Sees only permitted fields and actions. |
| Admin test | Approved admin permissions | Admin test resources | Tests only in-scope operations. |
| Expired token | Expired | Auth-required endpoint | Rejected; no fallback acceptance. |
| Wrong audience token | Issued for another service | Orders API | Rejected by token validation policy. |

All identities and records in the table are **illustrative test fixtures**. Never use real accounts, production tokens, or real customer data for authorization testing.

### 8.3. Session states to track

- Unauthenticated.
- Logged in with valid session.
- Session expired, token requiring refresh.
- Token rejected or wrong audience.
- Logged out at client while access token remains valid per policy.
- Switching from user A to user B within the same browser/tool.
- Different role sessions with strictly separated cookies/tokens.

A scanner running only within **one active Admin session** will miss most of the application's login and authorization paths.

## 9. Using ZAP to Observe OAuth/OIDC Flows Safely

### 9.1. Capture traffic first, scan second

With OWASP ZAP, begin by **observing a valid login flow on staging** via a browser/proxy or importing traffic from an automated test. While recording HTTP history:

1. Define permitted hostnames: web app, API, staging IdP. **The IdP may be approved only for login observation, not active scanning.**
2. Use test accounts containing zero real personal data.
3. Confirm redirects to the AS, callbacks to the client, and successful API calls under the resulting session.
4. Log **timestamps** and endpoint names, while redacting every `code`, `state`, `nonce`, cookie, token, and client secret in reports.
5. Run a **safe read request** to an auth-required endpoint to confirm user/role.
6. Let the passive scanner inspect captured traffic; **do not active-scan authorization/token endpoints**.

In ZAP, configure **Context**, in-scope URLs, Users/Authentication/Session Management, and related settings to fit your version and actual login mechanism. Some setups require scripted/custom authentication or a test harness supplying short-lived tokens. Never assume ZAP automatically handles every OIDC flow just because it sees `/authorize`.

### 9.2. Stop scanning at boundaries requiring approval

Crawlers/spiders must never freely:

- Spray passwords at the IdP or hammer login repeatedly causing lockouts.
- Scan out-of-scope IdP token/revocation/consent endpoints.
- Follow redirects into production or unapproved third-party domains.
- Fire active payloads at callback/token-exchange endpoints without a safe test plan.
- Write live tokens into widely shared reports or runner logs.
- Trigger password changes, global device logouts, account deletions, or real payments.

**Passive scanning** analyzes captured messages; however, **spiders and test clients generating that traffic still hit the application**. “Passive” does not mean zero requests reach the AS or API.

### 9.3. Using a session-managed test suite

If automating login directly inside ZAP is brittle, use dedicated **API integration tests or browser tests** to establish valid sessions and proxy their traffic through ZAP for analysis. Ensure tokens/cookies never leak into artifacts and sessions never mix across test users.

In CI, separate stages cleanly:

1. **Authentication smoke test:** can the test user log in and sustain a session?
2. **Authorization matrix tests:** run A/B/role accounts against resource fixtures.
3. **ZAP passive scan:** inspect observed responses/headers/cookies.
4. **Selective active DAST:** only on approved endpoints once guardrails are verified.

## 10. Checks to Perform at Each Boundary

### 10.1. Authorization request and redirects

Security questions:

- Does the client select the right **issuer/authorization endpoint**, or could it be steered to an untrusted provider?
- Does the AS enforce registered `redirect_uri` values per policy, without wildcards or open redirects?
- Does the client generate and **validate `state`** against the initiating request/session?
- Is PKCE `S256` used and `code_verifier` validated at token exchange?
- Do one-time values expire, block reuse, and bind to the right client?
- Could browser history, referrers, logs, or telemetry retain authorization codes or secrets?

Cases mutating `state`, codes, or redirects must run as **dedicated test cases against an authorized staging IdP**, never by spraying arbitrary payloads at an auth system serving real users.

### 10.2. ID token validation

For OIDC, verify the client:

- Rejects tokens with invalid signatures or disallowed algorithms.
- Rejects mismatched issuer/audience, expired tokens, and missing/invalid profile claims.
- Validates `nonce` when required by the flow and verifies binding to the current login.
- Does not merely Base64-decode the payload and trust user claims blindly.
- Does not trust arbitrary `role`/profile claims outside verified, trusted permission mappings.

Never assume all checks above are enabled automatically just because an OAuth/OIDC SDK is imported. Reviewers must trace the **actual validation path** in framework configs and custom code.

### 10.3. Access tokens at the resource server

Verify:

- Only tokens intended for this API are accepted; ID tokens or tokens for other APIs are rejected.
- Tokens are unexpired and issued by a trusted AS; signature or introspection is properly checked.
- Scopes/permissions suffice for the **method/route**.
- **Object/tenant permissions** are enforced in code or policy layers.
- Missing/invalid tokens return responses without sensitive data or stack traces.
- Downstream services do not blindly trust client-supplied user-ID headers.

### 10.4. Session, refresh, and logout

Scenarios to observe:

| Scenario | Result to Verify |
|---|---|
| Browser login succeeds | Session binds to right user and rotates old session ID when required. |
| Access token expires | Client handles expiration per policy without reusing expired tokens indefinitely. |
| Refresh token rotation | New token issuance and reuse/revocation follow AS design. |
| App logout | App session invalidated; old cookie rejected if policy requires. |
| IdP logout | Impact on app session depends on integration; do not assume instant sync. |
| Switching from user A to user B | None of A's cache/session/tokens carry over to B. |
| CSRF on cookie-auth actions | Appropriate CSRF defenses protect state-changing requests. |

**Logout does not automatically revoke valid access tokens** in every OAuth architecture. That depends on token type, TTL, revocation/introspection, and session design; document policy and test the actual impact scope.

## 11. Interpreting HTTP Responses in OAuth/OIDC Context

| Observed Response | Possible Meaning | Additional Evidence Needed |
|---|---|---|
| `302` to IdP | Client redirecting to login due to missing session. | `Location` chain, return URL, state, expected issuer. |
| `302` to callback | AS returning authorization code after auth. | Matching state and right callback domain; **omit code from reports**. |
| `200` on `/login` | Login form loaded. | Does not mean the user is authenticated. |
| `401` on API | Missing/expired/invalid token; gateway/RS policy. | `WWW-Authenticate` if present, auth logs, user state. |
| `403` on API | Valid token lacking privilege, WAF block, or another policy. | WAF/gateway/RS logs, scope/role/object. |
| `404` on resource | Resource absent or hidden to protect ownership privacy. | Positive control with A's fixture ID; check B separately. |
| `429` on IdP/API | Rate limit or bot protection. | Pause/adjust scan per policy; never try to evade. |
| `200` HTML instead of JSON API | Login page/SPA fallback/proxy response. | Content-Type/body, redirects/cookies, upstream logs. |
| `5xx` during auth flow | AS, BFF, gateway, or API failure. | Correlate logs before assigning cause. |

**Authentication failures/missing coverage do not mean “no vulnerabilities.”** If HTTP history consists mostly of login redirects or `401`s, the scanner never reached authenticated code paths.

### 11.1. Reading challenges without confusing them with authorization proof

A resource server might respond:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

This illustrates an auth challenge response. It says the request **was not accepted**, not that the handler behind `/api/v1/orders` is free of logic or injection bugs.

One API may return `403` for insufficient scope; another follows different conventions. Evaluate against the **defined contract and policy** rather than flagging every unexpected status code pair as a critical security flaw.

## 12. Distinguishing SAST and DAST When Testing OAuth/OIDC

| Question | SAST: Semgrep/CodeQL and Code Review | DAST: ZAP/API Tests |
|---|---|---|
| Does the client check `state`/nonce? | Find generation, storage, and comparison logic if modeled. | Test callback scenarios against approved staging IdP. |
| Does the API verify issuer/audience? | Review resource server config and custom validation. | Observe API rejecting invalid test tokens. |
| Are ID tokens misused as access tokens? | Trace token reading/forwarding and validation code. | Verify API rejects wrong token types in controlled tests. |
| Do cookies have proper flags? | Review cookie-issuing config/framework code. | Observe actual `Set-Cookie` headers at public entry points. |
| Are scopes/roles bound to endpoints? | Review method security, route policies, and code. | Test accounts with and without required permissions. |
| Is there BOLA between A and B? | Inspect owner/tenant checks and data queries. | Use resource fixtures and two test accounts. |
| Did a WAF/gateway block the request? | Can review config; full runtime behavior unseen. | Observes edge response; needs logs to identify blocking layer. |
| Do login/refresh tokens reach loggers? | Trace source → sink into loggers and exceptions. | Inspect logs/test artifacts in staging/sandbox. |

A SAST finding about missing object authorization still needs runtime and policy context. Conversely, a DAST request blocked by a WAF **does not prove backend code is safe**. Correlate both evidence streams by commit/build ID and request/trace ID.

### 12.1. Java/Spring example: token authentication is not object authorization

Hypothetical Spring API acting as a JWT resource server:

```java
@GetMapping("/api/v1/orders/{id}")
public OrderPublicResponse getOrder(
        @PathVariable String id,
        Authentication authentication) {
    // Knowing Authentication exists is not enough.
    return orderService.findPublicOrder(id);
}
```

This pattern risks **BOLA** if `findPublicOrder(id)` returns any order by ID without checking user/tenant/role. By design, pass the **framework-authenticated principal identity** into the policy layer and fetch only orders the caller is authorized to view:

```java
@GetMapping("/api/v1/orders/{id}")
public OrderPublicResponse getOrder(
        @PathVariable String id,
        Authentication authentication) {
    String subject = authentication.getName();
    return orderService.findOrderAuthorizedFor(subject, id);
}
```

`findOrderAuthorizedFor` is just an example name; **real code must enforce tenant/ownership and permission checks**, not merely include “Authorized” in the method name. Also ensure token/issuer/audience/scope validation is configured correctly; having an `Authentication` object does not guarantee all claims were validated properly.

### 12.2. Example SAST rule needing verification

A simple syntactic rule can flag logger calls directly receiving the `Authorization` header:

```yaml
# Semgrep example for Java; test with your exact CLI/rule version.
rules:
  - id: demo.oauth-authorization-header-logged
    languages: [java]
    severity: WARNING
    message: "Do not log the Authorization header directly."
    pattern-either:
      - pattern: $LOG.info(..., $REQ.getHeader("Authorization"), ...)
      - pattern: $LOG.debug(..., $REQ.getHeader("Authorization"), ...)
      - pattern: $LOG.error(..., $REQ.getHeader("Authorization"), ...)
```

This is a **narrow educational rule** that misses intermediate variables, framework wrappers, cookies, MDC, refresh tokens, or DTOs whose `toString()` leaks secrets. Add positive/negative test cases and proper dataflow modeling before using as a CI gate. CodeQL can analyze more complex data paths depending on supported query packs, libraries, and models.

## 13. Concrete Test Scenarios with Granted Privileges

### 13.1. Authentication and authorization test set

| Case | Test Condition | Behavior to Verify |
|---|---|---|
| A01 | No session/token, GET protected API | Rejected; no sensitive data returned. |
| A02 | Valid test token, right issuer/audience, sufficient scope | Accesses permitted resource. |
| A03 | Expired token | Rejected; no fallback bypass. |
| A04 | Wrong audience or issuer token | API rejects per validation policy. |
| A05 | ID token sent instead of access token | API rejects wrong token type. |
| A06 | Token missing required scope | Denies corresponding operation. |
| Z01 | Customer A reads order A | Returns allowed data/schema. |
| Z02 | Customer B reads order A | Does not leak A's data; error code matches policy. |
| Z03 | Customer A attempts admin-only operation | Denied; zero side effects. |
| S01 | Logout, then replay old session cookie | App session no longer accepted per policy. |
| S02 | Access with test token after refresh/expiry | Token lifecycle follows design. |
| S03 | Switch accounts in same browser | No cached state/session from prior account remains. |
| O01 | Authorization response with mismatched `state` | Client rejects in approved test auth environment. |
| O02 | ID token `nonce` mismatch when nonce required | Client rejects instead of logging into wrong session. |

**Testing wrong issuer/audience/expiry tokens** requires an approved IdP/test harness or fixtures—never use real tokens, alter real user traffic, or abuse third-party IdP endpoints. Cases hard to construct at runtime can be verified with unit/integration tests on the validation layer, followed by DAST on permitted public paths.

### 13.2. Distinguishing “can open the page” from “can view the data”

An SPA may always return `200` for `/orders/123` because the web server serves `index.html`. Testing BOLA requires inspecting the **actual data-fetching API requests**, not just the HTML page status.

To verify:

1. Create synthetic order `order-A-1` owned by Customer A.
2. Log in as A to identify the real API endpoint and expected fields.
3. Log in as B using an **isolated session/account** and call the **exact resource ID** per approved plan.
4. Confirm B receives none of A's data and causes no side effects.
5. Check resource server logs if status codes could originate from a gateway/WAF.

Never use a WAF `403` as proof that the backend enforces owner authorization; identify which layer generated the response.

## 14. Handling False Positives, False Negatives, and Missing Coverage

| Observation | Appropriate Classification | Action |
|---|---|---|
| ZAP reports few alerts because all requests hit login redirects | **Insufficient coverage** | Fix session/test context; cannot declare API secure. |
| SAST rule flags missing scope check, but middleware enforces policy | **Possible FP** | Inspect filters, annotations, configs, and code paths. |
| SAST misses BOLA because query checks only `@PreAuthorize` | **Possible FN** if BOLA confirmed | Add regression test and review object-level authorization. |
| API accepts ID token instead of access token in controlled test | **Verified issue** if violating design/policy | Fix token validation, add regression, assess impact. |
| 401 when token is expired | **Expected behavior** per policy | Separate valid auth enforcement from defects. |
| 403 when Customer B requests A's order | Possibly **correct denial**; still verify response source | Check policy, logs, and confirm no data leaked. |
| Test account locked out by active login scan | **Test safety incident** | Halt test, resolve lockout, revise scan plan. |
| Scanner cannot test refresh because IdP flow is out of scope | **NOT_COVERED** | Use dedicated authorized tests or config/source review. |

**False positive** requires proof that a rule alerted erroneously relative to ground truth and detection contract; **false negative** requires a proven flaw missed by a tool. Without sufficient evidence, record `NEEDS_REVIEW` or `NOT_COVERED`, never default to “secure.”

## 15. Protecting Privacy and Security of Session Data in Reports

OAuth/OIDC puts sensitive values into URLs, headers, cookies, and bodies. ZAP HTTP history, proxy logs, browser HARs, CI console output, and SARIF/JSON findings can all leak them.

### 15.1. Fields to redact or restrict

| Category | Examples | Handling |
|---|---|---|
| Authorization code | `code` in callback URL | Never print raw values in reports, logs, or tickets. |
| Bearer/refresh/ID tokens | `Authorization`, token responses | Mask full values; protect any retained artifacts. |
| Session cookies | `Cookie`, `Set-Cookie` | Keep cookie names and security flags if needed; strip values. |
| Client secrets | Token endpoint form/body, config | Never store in source/reports; use a secret manager. |
| `state`, `nonce`, verifier | Flow/request binding values | Mask or replace with dummy markers; never reuse. |
| PII and claims | Email, phone, `sub`, sensitive role/tenant info | Minimize data, pseudonymize per policy. |
| Log correlation | `requestId`, `scanId` | Store only non-credential identifiers; control linkability. |

**Use dummy markers** like `<redacted-test-token>` in documentation, never active values. When raw evidence is needed to investigate a real bug, keep it in an access-controlled, encrypted store with short retention; widely shared reports must be scrubbed.

### 15.2. Test guardrails

Workflows require:

- Scope allowlists covering only staging web/API hosts; IdP observation strictly within approved bounds.
- Dedicated test users, permissions, and fixture resources sufficient for the role/tenant matrix.
- Request budgets, concurrency caps, timeouts, and monitoring for errors/latency/account lockouts.
- Scan stop procedures, disabling unintended auto-retries, and verifying scanner traffic halts.
- No active scanning of login, token, revocation, consent, or logout endpoints unless explicitly approved via dedicated scenarios.
- No password spraying, brute-forcing, or operations with out-of-scope side effects.

A “scan completed” status **is insufficient** if test accounts locked out, tokens expired mid-run, or reports exposed sensitive data.

## 16. Integrating the OAuth/OIDC Model into CI/CD

A DevSecOps pipeline should verify **source and configuration on PRs**, followed by **runtime login and authorization paths in staging**.

```mermaid
flowchart TD
    A["PR changes client/API/IdP config"] --> B["Semgrep / CodeQL + config review"]
    B --> C["Unit tests: tokens, state, PKCE, owner checks"]
    C --> D["Build + deploy staging + test IdP"]
    D --> E["Auth smoke: login, callback, session"]
    E --> F["Authorization matrix A/B/role/tenant"]
    F --> G["ZAP passive + bounded API tests"]
    G --> H["Triage findings + coverage + artifact redaction"]
    H --> I{"Policy satisfied?"}
    I -- "Yes within scope" --> J["Record release decision"]
    I -- "No / insufficient coverage" --> K["Fix code, fixtures, or scope"]
    K --> A
```

### 16.1. Example check depth by stage

| Stage | Checks | What Must Not Be Inferred |
|---|---|---|
| PR/SAST | Token validation config, loggers, handlers, missing owner checks per rules. | Zero findings does not guarantee all redirects/sessions/roles are right. |
| Unit tests | Validate `state`, `nonce`, `iss/aud/exp`, claim mapping. | Passing mocks does not guarantee staging IdP/gateway config is correct. |
| Integration tests | Mock AS or test IdP, code exchange/refresh/logout flows. | Does not automatically cover every browser/SDK/client type. |
| Staging smoke | Login as right user, valid auth context, cookie/token lifecycle. | One Admin session does not prove Customer A/B authorization. |
| Authorization tests | Matrix of scopes, roles, tenants, ownership, and business states. | Testing one object ID is insufficient coverage. |
| DAST | ZAP traffic analysis and safe active scans on approved endpoints. | Never turn auth-related redirects/401/403 into “0 vulnerabilities.” |
| Release gate | Findings report + coverage + test safety + owner. | CI exit 0 does not prove all scenarios executed cleanly. |

### 16.2. Pipeline statuses to distinguish

```text
AUTH_FLOW_OK             Test login, callback, and session succeeded
AUTH_FLOW_FAILED         Login/redirect/PKCE/state or IdP failed
AUTH_NOT_CONFIGURED      Scanner lacked test credentials/session context
TOKEN_VALIDATION_FAILURE Test showed RS/client accepted policy-violating token
AUTHZ_VIOLATION          Unauthorized user/role accessed resource
NOT_COVERED              Role, object, or session state not tested
SCAN_ABORTED_SAFETY      Stopped due to lockout, rate limit, or system impact
FINDING_NEEDS_TRIAGE     Alert lacks sufficient verification evidence
TESTED_NO_FINDING        Designated tests ran; no matching flaw observed
```

A run can have **successful login** yet still leave **NOT_COVERED** on other roles. Never collapse everything into a single PASS.

### 16.3. Never expose real tokens in artifacts

When exporting results, retain only URLs stripped of codes/secret queries, HTTP methods, status codes, assumed token types/roles, expected policies, and safe trace IDs. Never print token response bodies or session cookies to CI console logs. For 401/403 checks, save redacted evidence alongside trusted-layer logs for investigation.

## 17. Practical Scenario: “Logged In, Yet Scanner Only Gets 401”

### 17.1. Context

Hypothetical staging application:

- Web client: `https://staging.example.test`.
- Test OIDC Provider: `https://idp.staging.example.test`.
- Orders API: `https://staging.example.test/api/v1/orders`.
- Customer A and B have separate synthetic orders.
- Login uses Authorization Code + PKCE; web app uses a BFF storing access tokens and issuing session cookies to the browser.

The scanner is configured to send `GET /api/v1/orders` directly without carrying the application cookie. HTTP history:

```text
1. GET /orders                    -> 302 /login
2. GET /login                     -> 302 https://idp.staging.example.test/authorize?...
3. GET /auth/callback?code=***    -> 302 /orders   (redacted)
4. GET /orders                    -> 200 HTML
5. GET /api/v1/orders             -> 401 JSON
6. GET /api/v1/orders             -> 401 JSON
```

These lines are **simulated data** and are insufficient alone to pinpoint what generated the `401`.

### 17.2. Investigation questions

1. Did the browser receive a session cookie after the callback? Do `Domain`, `Path`, `Secure`, and `SameSite` allow sending it to the API path via the BFF?
2. Is ZAP sending requests **through the browser/BFF session**, or calling the API directly without a Bearer token?
3. Does the Orders API require an access token sent by the BFF, or accept cookies directly? Which flow diagram matches the implementation?
4. Did a token expire or fail to refresh mid-scan?
5. Did the 401 come from the gateway or the resource server? Are request IDs and correlated logs available?
6. Did the scanner accidentally reuse another user's cookie or lose context across hosts?
7. Did the scan actually cover authenticated Orders endpoints?

### 17.3. Ordered remediation steps

1. **Do not repeat active scans hoping it works.** Stop jobs causing repeated 401/429s if thresholds are hit.
2. **Compare against one successful request from a test client:** path, host/path, and redacted cookie or Authorization header.
3. **Determine how the scanner must maintain sessions:** configure Context/session/roles or use a harness generating proper traffic.
4. **Re-run a safe read request** as Customer A, recording response schema and request ID.
5. **Isolate Customer B's session** and add object-level authorization tests targeting A's orders.
6. **Report coverage accurately:** prior 401s represent missing session/unverified state, not proof of security.
7. Save results, add refresh/expiry checks, and add pipeline regression tests.

### 17.4. Illustrative outcome matrix

| Test | Observation | Initial Conclusion |
|---|---|---|
| Browser login and callback | Succeeded against test IdP | `AUTH_FLOW_OK` for tested path. |
| Scanner calls Orders API without cookie/token | 401 | `AUTH_NOT_CONFIGURED`; protected logic unreached. |
| Customer A reads order A with right session | 200 valid JSON | One authorized read verified. |
| Customer B reads order A | 403 from resource server per logs | Denied properly in that case; still check other resources. |
| Wrong-audience token | 401 per test fixture | Validation works for tested case. |
| Access token expires mid-run | Scanner fails to refresh | `NOT_COVERED` for later checks; fix session management. |

## 18. Self-Assessment Exercises

1. How do OAuth 2.0 and OIDC differ in goal and tokens?
2. In Authorization Code + PKCE, at which steps are `code_challenge` and `code_verifier` used?
3. Why can `state`, `nonce`, and PKCE not be treated as three names for one mechanism?
4. Can a valid ID token be sent instead of an access token to every API? Why or why not?
5. Why does the `orders.read` scope not prove Customer A can view B's order?
6. When ZAP keeps receiving `/login` redirects, what can you conclude about coverage?
7. If an access token still works until expiration after logout, is that always a misconfiguration?
8. How do you test two roles without accidentally sharing cookies/tokens in one scanner context?
9. If a client relies on a BFF session cookie, where should CSRF protection live and where should access tokens be checked?
10. Which values must never appear in HTTP history reports and CI logs?
11. When a WAF returns `403` during a test, why can't you assume the backend enforces object authorization?
12. Why are unit tests checking `iss/aud` helpful yet unable to replace runtime testing on staging?

## 19. Common Misconceptions

**“OAuth 2.0 is a login protocol.”** OAuth is an authorization framework; OIDC adds the identity layer. Login can be built atop OAuth in various ways, yet an arbitrary access token is not proof of verified user authentication.

**“A validly signed JWT works on any API.”** False. Tokens must match issuer, audience, expiration, intended purpose, and privileges; ID tokens are not API access tokens.

**“With PKCE, we don't need state or session checks.”** False. PKCE binds code exchange to the verifier, whereas `state`/session binding and OIDC `nonce` address different risks.

**“A logged-in user can view any resource covered by a read scope.”** False. Scopes/roles do not replace per-object ownership/tenant checks.

**“Scanning with an Admin token tests authorization completely.”** False. Assessing BOLA/BFLA requires a matrix of principals, roles, resources, and states.

**“Receiving 401/403 means the scanner tested the API successfully.”** False. Requests may never have reached the backend or lacked valid sessions, inputs, and privileges.

**“Disabling WAF or skipping login makes DAST more accurate.”** Do not unilaterally bypass controls. Assess environment, scope, and test permissions; the WAF is part of the real serving path, while backend bugs can be verified through approved code/tests.

**“Logout invalidates every token immediately.”** Not across all architectures. Self-contained access tokens can remain valid until expiry unless revocation/denylisting mechanisms exist.

**“Using test data means logs don't need redaction.”** Not quite. Test tokens are still live credentials within their scope and should not spread via uncontrolled reports and artifacts.

## 20. Checklist for an OAuth/OIDC Test Run

| Before Scan | During Scan | After Scan |
|---|---|---|
| Identify client type: SPA, BFF, or confidential server. | Verify right issuer, redirects, and staging callbacks. | Document flows/roles/states actually exercised. |
| List AS/IdP, resource servers, gateways, allowed hosts. | Monitor 302/login, 401/403, 429, session expiry. | Separate FPs, verified issues, and `NOT_COVERED`. |
| Prepare test A/B/admin users and owned resources. | Confirm each token/cookie belongs to the right user. | Strip/redact tokens, codes, and cookies from reports. |
| Configure scope and endpoints excluded from active scans. | Watch logs and guardrails; stop on lockout/load. | Revoke test credentials when needed per policy. |
| Identify state/nonce/PKCE cases needing unit/integration tests. | Do not expand into unapproved external IdPs. | Add regressions for token validation/owner checks. |
| Review storage and protection of test credentials. | Avoid indiscriminate active scans on auth/token endpoints. | Record tool/rule/build versions, request IDs, and owners. |

## 21. Summary

**Modeling OAuth 2.0 and OpenID Connect is a prerequisite for meaningful authenticated DAST.** Your map must capture **clients, authorization servers, resource servers, browsers/BFFs, redirects, tokens, cookies, and trust boundaries**. In Authorization Code + PKCE, understand code exchange, `state`, `nonce`, and purpose-specific token validation; never confuse ID tokens with access tokens or scopes with per-resource permissions.

During testing, what matters is not merely **logging in**, but **using the right identity, role, scope, session state, and resource** on every request. DAST with **OWASP ZAP** observes runtime HTTP behavior; API tests prove concrete authorization scenarios; SAST with **Semgrep/CodeQL** inspects token handling, loggers, validation, and owner checks in source code. In CI/CD, always report **coverage, causes of 401/403s, session errors, false positives, and untested gaps**, while keeping tokens and login data out of all artifacts. This ensures authentication and session conclusions rest on verifiable evidence rather than a single zero-alert scan.
