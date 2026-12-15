# A bearer token can be used by anyone who holds it

Suppose An logs into an application and receives an **access token** to read invoices. Afterward, a malicious JavaScript snippet steals the access token string from the browser. The attacker sends that exact string to the Invoice API using a command-line tool. Can the API tell that this request was **not sent directly by An** using only the access token?

**Normally, no.** With a **bearer token**, the sender proves the right to use the token by **presenting the token**. The Resource Server (RS) does not inherently possess an independent cryptographic proof that the party holding the token is the original subject. If the token is still valid, has the right audience and scope, and satisfies authorization conditions, a party who steals the token can send requests just like the legitimate holder.

This does not mean **just any token string** works on **every API**. "Anyone who holds the token can use it" must be understood as: **anyone who can present a valid bearer token can use it within the exact scope permitted by the token and the Resource Server's policy**. Conditions such as signature, issuer, audience, expiry, revocation, scope, and resource permissions must still be verified.

This lesson in the **Bearer security** chapter of the **Security Token Security Fundamentals** module focuses on that trust model; connecting JWT and opaque tokens, OAuth 2.0/OIDC, access/refresh tokens, token leakage and replay paths, and appropriate protections. The focus is not merely on "encrypting the token," but on **preventing the token from falling into someone else's hands and minimizing the impact if that happens**.

## 1. Bearer is a presentation mechanism, not a token format

The term **bearer** refers to **how a credential is used**: anyone who presents a valid bearer token can request access without providing additional proof of possession of a cryptographic key bound to the token. This contrasts with a **sender-constrained token**, where the access token is bound to a key or certificate and the RS must verify the corresponding proof.

Three questions that are often confused:

| Question | Example | Answer |
|---|---|---|
| **What is the token used for?** | Access token, refresh token, ID token | The role of the token in OAuth/OIDC |
| **How is the token represented?** | JWT, opaque/reference token | The format or how the RS inspects it |
| **Who is allowed to present the token?** | Bearer or sender-constrained | How the right to use the token is proved |

Therefore:

- A **JWT access token** can be used as a **bearer** token.
- An **opaque access token** can also be used as a **bearer** token.
- A JWT with a valid signature **does not automatically turn a bearer token into a sender-constrained token**.
- An access token can be designed as **sender-constrained** using mTLS or DPoP when the Authorization Server (AS), client, and RS properly support the standard.
- A **refresh token** is a credential used at the AS to obtain new access tokens; if stolen, the consequences can outlast those of an access token, so binding, rotation, or protection mechanisms must be applied according to the applicable profile.
- An **OIDC ID token** is intended to convey authentication information to the **client**, not to act as a valid bearer access token for calling business APIs.

**JWT vs opaque** answers how the token is packaged/verified; **bearer vs sender-constrained** answers how the right to use it is proved. These two axes are **independent**.

## 2. Why does a username in a claim not prove who sent the request?

Consider an illustrative JWT access token:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user:an",
  "aud": "invoice-api",
  "client_id": "invoice-web",
  "scope": "invoice:read",
  "iat": 1800000000,
  "exp": 1800000900,
  "jti": "token-5b13"
}
~~~

After the RS verifies the token, it can conclude:

- `iss` is a trusted AS, and the token's integrity is protected by a valid mechanism.
- `sub` describes the subject An according to the contract with the issuer.
- `aud` indicates that the token is intended for the Invoice API.
- `scope` indicates that the granted functional scope is `invoice:read`.
- `exp` indicates when the token expires.

However, the RS **cannot conclude from these claims alone** that the **current HTTP connection** is being made by An herself or An's device. Someone who has a stolen bearer token string can send it using `curl`, a script, or another application.

Nor does `client_id` prove that the party holding the bearer token is the legitimate OAuth client. It describes the client to which the AS issued the token according to the profile, **not a per-request signature created by the client**. `jti` is only a token identifier; without appropriate state/nonce controls, it **does not prevent replay on its own**.

This is the distinction between:

1. **Authentication/token validation:** The API verifies the proof issued by the AS.
2. **Authorization:** The API checks scope, role, audience, tenant, owner, and business conditions.
3. **Proof of possession:** The API checks whether the token presenter possesses the key/certificate bound to the token, **if the system uses sender-constrained tokens**.

Never treat step 1 or step 2 as automatic proof of step 3.

## 3. How bearer tokens are stolen and replayed

In OAuth 2.0 Bearer Token Usage (RFC 6750), the common transport method is the HTTP `Authorization` header:

~~~http
GET /api/invoices/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token-redacted>
~~~

The token acts like a **string-transferable access capability**. If the token is exposed before it expires or is revoked, an attacker can:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as An
    participant B as Browser
    participant AS as Authorization Server
    participant X as Attacker
    participant API as Invoice API
    U->>B: Log in
    B->>AS: Request access token
    AS-->>B: Bearer token aud=invoice-api
    Note over B,X: XSS/logs/malicious extension expose token
    B--xX: Token is copied
    X->>API: Authorization: Bearer stolen token
    API->>API: Verify token, aud, scope, data permissions
    alt Token valid and policy allows
        API-->>X: Return resource
    else Token rejected/revoked/expired or unauthorized
        API-->>X: 401 / 403 / 404 per policy
    end
~~~

In the example above, the AS may not yet know the token was copied; the RS does not inherently distinguish An's request from X's request. Note that **the attacker cannot always read all data**: the token is only valid for the granted audience and scope, and the RS must check permissions on each specific resource.

### Common sources of leakage

| Leak source | Example | Risk mitigation |
|---|---|---|
| **XSS in frontend** | Malicious script reads token from JavaScript-accessible storage/memory | Prevent XSS, reduce JS access to tokens, use a BFF when appropriate, CSP as a defense-in-depth layer |
| **Local storage/session storage** | Same-origin script reads the token | Avoid storing long-lived tokens in JavaScript-accessible areas when unnecessary; assess specific risks |
| **Logs, APM, tracing, crash reports** | Logging the raw `Authorization` header or token response | Redact at every layer; do not log access/refresh tokens |
| **URL/query string** | `?access_token=...` leaks into history, proxy logs, analytics, referrer, or shared screens | Use the `Authorization: Bearer` header; do not send tokens in URLs |
| **Reverse proxy/gateway** | Gateway or downstream writes bearer tokens into logs | Limit where the token is relayed; forward only to required RSs, mask sensitive data |
| **Mobile apps** | Backups/rooted devices, debug logs, insecure memory | Use platform-supported storage, shorten token lifetimes, consider binding |
| **Servers, CI/CD, or backups** | Secrets/tokens in config files, build artifacts, dumps | Secrets management, least privilege, short TTLs, audit logs and access permissions |
| **Browser extensions/malware** | Over-privileged extensions reading page content or app data | Reduce token scope and endpoint permissions; do not assume CSP blocks malware |
| **SSRF/metadata/cloud flaws** | Service forced to access internal credential endpoints and leak tokens | Block SSRF, protect metadata and workload identity, limit scope/audience |
| **Third-party integrations** | Frontend sends tokens to analytics/telemetry SDKs | Do not share tokens with parties that do not need them; audit data flows and dependencies |

**HTTPS/TLS protects tokens in transit over a properly established channel**, but it does not prevent tokens from being read from logs, XSS, a compromised server, or improper storage. Conversely, encrypting data at rest alone does not help if running code is allowed to decrypt and exfiltrate the token.

## 4. Consequences depend on which type of token is lost

| Token type | Where it is used | If stolen | Key takeaway |
|---|---|---|---|
| **Bearer access token** | Resource Server matching audience | Attacker can call APIs within the token's lifetime/scope if accepted by the RS | Shorten TTL, narrow scope/audience, protect the token, and enforce resource permissions |
| **Refresh token** | AS/token endpoint | Can obtain new access tokens while the grant remains active, depending on protections | Rotation/reuse detection or sender-constraining based on client type and policy |
| **OIDC ID token** | Client/relying party | Can expose identity/claims, or be abused if a client/API checks the wrong token type | Do not use ID tokens as bearer access tokens at APIs |
| **Authorization code** | Client exchanges for tokens at the AS | If stolen, an attacker may attempt to exchange the code | PKCE, client/redirect binding, short lifetime, and single-use |
| **Client secret/private key** | Confidential client authentication at the AS | Can help an attacker request tokens or impersonate the client within the exposed scope | Protect/rotate keys, use an appropriate authentication method |

If an **access token has only 3 minutes left**, the exploitation window may be shorter than a token valid for 24 hours. Yet "3 minutes" is not absolute safety: an API that transfers funds or exports all data can cause massive damage in just seconds. **Token lifetime limits** must be combined with **privilege limits, transaction confirmation, and abuse controls at the RS**.

## 5. A valid token does not mean unlimited access

Even when an attacker holds a bearer token, the RS must still verify:

| Condition | Failure example | Typical response |
|---|---|---|
| **Trusted token/issuer** | Forged JWT signature or unknown issuer; inactive opaque token | **401 Unauthorized** |
| **Correct token type** | Sending an ID token or refresh token instead of an access token | **401** |
| **Correct audience** | Token with `aud=profile-api` calling `invoice-api` | **401** |
| **Still valid** | `exp` has passed, `nbf` is in the future, or token revoked per policy | **401** |
| **Scope/functional permission** | Only has `invoice:read` but calls `invoice:approve` endpoint | **403 Forbidden** |
| **Object/tenant permission** | An's token attempts to read an invoice belonging to another tenant | **403** or **404** per policy |
| **Business state/risk** | Order is locked or transaction requires fresh authentication | Reject/step-up per policy |

A JWT with a valid signature but the **wrong `aud`** cannot be used at an API that is not the intended recipient. A bearer token with `scope=invoice:read` does not allow an attacker to elevate it to `invoice:delete` simply by editing the payload: the signature will fail verification after tampering. However, never assume that a validly signed token cannot be stolen.

With **self-contained JWTs**, revocation is not always known immediately by the RS without an external state check. With **opaque tokens** or introspected JWTs, the AS can return the `active` status; timeliness depends on how updates and caching are handled. What matters is that **the system's revocation policy genuinely affects token acceptance decisions**.

### Pseudocode at the Resource Server

~~~text
function readInvoice(request, invoiceId):
    context = validateAccessToken(
        bearer = request.authorizationHeader,
        trustedIssuer = "https://auth.example.test",
        expectedAudience = "invoice-api",
        expectedPurpose = "access"
    )
    if context.invalid:
        return HTTP_401

    if not context.grantedScopes.containsExactly("invoice:read"):
        return HTTP_403

    invoice = repository.findWithinAllowedTenant(
        invoiceId, context.verifiedTenant
    )
    if invoice == null:
        return HTTP_404

    if not policy.mayRead(
        subject = context.subject,
        actor = context.clientOrActor,
        invoice = invoice
    ):
        return HTTP_403_or_404_by_policy

    return HTTP_200_with_allowed_fields
~~~

This is **pseudocode**: `verifiedTenant` and `clientOrActor` represent application context constructed from verified sources, not mandatory claims present in every access token. If the API uses **sender-constrained tokens**, the `validateAccessToken` step must also verify the **sender's proof**; the example above only illustrates bearer validation.

## 6. Protecting bearer tokens in the browser

No single token storage location fits every web architecture. You must understand the different risks of **JavaScript-readable tokens**, **credential-bearing cookies**, and **Backend For Frontend (BFF)**.

### Pattern A: JavaScript holds the access token

A Single-Page Application (SPA) may receive an access token and send it via a header:

~~~http
GET /api/invoices HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token-redacted>
~~~

If the token resides in `localStorage`/`sessionStorage`, any script running on the same origin can read it. If the token is kept only in **memory**, it does not persist across page reloads, yet a malicious script currently running can still steal the token or issue requests using the application's privileges. **Storing in memory reduces some leak paths but does not cure XSS**.

Recommended defensive layers:

- Prevent **XSS** via output encoding, avoiding arbitrary HTML rendering, dependency auditing, and an appropriate CSP.
- Request only the needed scope/audience; shorten access token lifetimes.
- Avoid sending tokens to analytics, URLs, logs, or `postMessage` to untrusted origins.
- Protect the Authorization Code + **PKCE** flow; PKCE mitigates authorization code interception, **not** by automatically binding issued bearer access tokens to the client.
- When possible, consider a **BFF** or sender-constraining mechanisms appropriate to the architecture.

### Pattern B: BFF keeps tokens on the server

With a **Backend For Frontend**, the browser holds a **session cookie** to call the BFF, while the BFF stores access tokens/refresh tokens server-side and calls resource APIs:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as Backend For Frontend
    participant AS as Authorization Server
    participant API as Invoice API
    B->>F: Request with session cookie
    F->>AS: Authorization Code + PKCE, token endpoint
    AS-->>F: Access/refresh token
    Note over F: Token stays server-side, never given to JS
    F->>API: Authorization: Bearer access token
    API-->>F: Result per scope and policy
    F-->>B: Application data
~~~

Session cookies should use appropriate attributes such as **`Secure`, `HttpOnly`, `SameSite`**, and the application must manage sessions, prevent **CSRF**, validate origins when needed, and protect logout/rotation. **`HttpOnly` prevents JavaScript from reading the cookie directly**, but a malicious script running on the same origin can still **make requests through the browser** if XSS and action permissions are not blocked. A BFF reduces exposure of access/refresh tokens to the frontend, **but does not automatically eliminate session hijacking or action abuse risks**.

### CORS, CSRF, and the bearer header

**CORS is not authorization**: it controls when JavaScript from another origin is permitted by the browser to read a response; it does not stop an attacker from using `curl` with a stolen bearer token.

**CSRF** is especially relevant when the browser automatically sends credentials such as **cookies**. If an API only accepts an `Authorization` header explicitly added by JavaScript, a cross-origin page usually cannot automatically attach a secret token, though you must still evaluate CORS, XSS, and actual credential configuration. When moving to session cookies/BFF, **you must design CSRF defenses**, rather than relying solely on `SameSite` in all scenarios.

## 7. Protecting tokens at the backend, gateway, and in transit

In a multi-service system, an access token may travel through:

~~~text
Browser / Mobile
    -> Edge / API Gateway
    -> Resource Server A
    -> Downstream API B
~~~

Every component the token passes through is a **potential point of logging or leakage**. Determine which components genuinely need to see the token and forward it only where necessary.

### Practical principles

1. **Use TLS/HTTPS** on appropriate transport paths, verify endpoints, and prevent downgrades; protect gateway–backend hops as well according to the trust boundary.
2. **Never place bearer tokens in URLs**. The `Authorization` header is the standard way for OAuth bearer tokens; for special protocols, follow the standard and assess log/referrer risks separately.
3. **Redact end-to-end**: gateway access logs, APM, tracing, exceptions, error reports, and debug dumps must never record raw `Authorization` headers, refresh tokens, authorization codes, or client secrets.
4. **Do not blindly relay** a token with `aud=service-A` to service B; B must check B's own audience. When needed, use token exchange or an AS-supported downstream token issuance mechanism.
5. **Do not trust self-asserted identity headers** such as `X-User-Id` or `X-Tenant-Id` without a trusted channel and verification mechanism; strip spoofed headers from clients before the gateway injects internal context.
6. **Restrict read access to tokens on servers**; use secrets management, appropriate session stores, and restrict access to logs, backups, and snapshots.
7. **Every RS enforces API permissions independently**, including scope, tenant/owner/role, and state; the gateway does not replace full object-level authorization.

**Token relay does not change the audience**: having the gateway rewrite the HTTP request host/path does not automatically change the JWT's `aud`. If a different access token is needed for a backend, a trusted issuer must issue a new token or the system must use internal proof with a dedicated trust contract.

### Are IP address or User-Agent proof of possession?

Comparing IP/User-Agent alone can help with **risk assessment**, but it is not cryptographic proof of key possession. IPs can change due to NAT, mobile networks, or proxies; User-Agent is trivial to spoof. Hard-binding to IP often causes false rejections while failing to stop an attacker on the same network/proxy. If you need to stop someone holding the **token string** from using it on another machine, consider true sender-constrained tokens rather than guessing from network metadata.

## 8. Sender-constrained tokens: when holding the token string is not enough

Traditional bearer tokens are used by **presenting the token string**. A sender-constrained access token adds a condition: **the request must also include proof of possession of a key/certificate bound to the token**. Two prominent mechanisms are **mTLS** (RFC 8705) and **DPoP** (RFC 9449).

| Property | Bearer token | mTLS certificate-bound token | DPoP-bound token |
|---|---|---|---|
| Basic proof | Access token string | Access token **and** matching bound client certificate when calling the RS | Access token **and** DPoP proof signed with the corresponding key |
| Bound to | No sender key required | Client certificate public key/certificate info per standard | Public key of the DPoP key pair, typically via `cnf.jkt` |
| Stealing **only the token string** | Can be used if the token is valid | Typically unusable without the matching certificate/private key | Typically unusable without the matching private key |
| If attacker gets both key and token | Still abusable | Binding protection is bypassed | Binding protection is bypassed |
| Infrastructure requirements | TLS and Bearer token validation | Client-cert TLS & RS binding check; proxy termination must be designed | Client creates proof, AS/RS both verify key binding; nonce/replay handling |

**Never check only that a token has a `cnf` claim and assume it is sender-constrained.** The RS must verify the actual proof matching the mechanism under which the token was issued.

### 8.1. mTLS certificate-bound access token

When the AS issues an access token bound to a client certificate, confirmation metadata (*confirmation*) can bind the token to the certificate's fingerprint, such as `cnf.x5t#S256` per the profile. The RS verifies that the TLS client certificate used to call it matches the binding.

If a gateway **terminates the client's mTLS** and opens a separate TLS connection to the backend using the gateway's certificate, the backend must not automatically treat the downstream hop's certificate as the original client certificate. You can verify the binding at the gateway and pass **protected** internal context, or use another appropriate downstream token/proof. **Forwarding a certificate name header** supplied by the client is not secure mTLS verification.

### 8.2. DPoP — proof for a specific request

With **DPoP**, the client possesses a key pair and generates a signed JWT proof for the request. An illustrative **payload** example (not a complete JWT):

~~~json
{
  "jti": "proof-8f3",
  "htm": "GET",
  "htu": "https://api.example.test/invoices/42",
  "iat": 1800000001,
  "ath": "hash-of-access-token"
}
~~~

Key components:

- `htm`: HTTP method.
- `htu`: Target URI following DPoP canonicalization rules.
- `iat`: Time when the proof was created.
- `jti`: Proof identifier for replay detection within the acceptance window.
- `ath`: Base64URL-encoded SHA-256 hash of the access token per DPoP rules when the proof is used at an RS.
- `nonce`: May be required by the AS/RS to strengthen replay resistance.

The client typically sends:

~~~http
GET /invoices/42 HTTP/1.1
Host: api.example.test
Authorization: DPoP <dpop-bound-access-token-redacted>
DPoP: <signed-proof-jwt-redacted>
~~~

The RS must verify the proof signature, public key, token binding, `htm`, `htu`, `iat`, `ath`, and enforce `jti`/nonce controls per the standard and configuration. If the proof/token is only partially checked, an attacker can still bypass the binding. When proxies rewrite URLs, components must agree on the authenticated external URL, **not** rely on `X-Forwarded-*` headers from untrusted sources.

**Important warning:** DPoP/mTLS reduces impact if **only the access token string** is stolen. If an attacker compromises **the private key as well**, or executes code inside the client itself to sign requests, this protection is not enough. Nor does DPoP turn a token into permission to view every record: issuer, audience, scope, and authorization still must be checked.

## 9. Mitigating the impact of a stolen token

Because you cannot assume the system will prevent every leak, you need defense in depth:

| Control | Purpose | Limitation |
|---|---|---|
| **Short access token TTL** | Narrows the window for using an exposed token | Does not stop immediate actions; overly short TTLs increase refresh load |
| **Minimal scopes** | Limits actions that can be performed | Does not replace per-object permissions |
| **Narrow audience** | Limits which APIs accept the token | Does not stop an attacker from using it at that target API |
| **Object/tenant authorization** | Prevents horizontal and cross-tenant privilege escalation | Does not stop an attacker from acting within the compromised subject's rights |
| **Refresh token rotation/reuse detection** | Limits session persistence if a token is copied | Requires handling race conditions, state storage, and revocation responses |
| **Token revocation/introspection** | Stops accepting stolen tokens per policy | Self-contained JWTs may not learn of revocation immediately; depends on caching |
| **DPoP/mTLS** | Requires key proof beyond the token string | Does not protect against losing the key too or malicious code inside the client |
| **Reauthentication/step-up** | Increases assurance for sensitive operations | Must bind to the action/time, not just accept an existing access token |
| **Rate limiting and fraud detection** | Slows data exfiltration/actions, detects anomalies | Does not replace token validation or authorization |
| **Auditing and incident response** | Identifies abused actions, revokes, and investigates | Must avoid writing tokens into logs |

### Access tokens and refresh tokens need different strategies

Access tokens are typically shorter-lived and sent to the RS. Refresh tokens are typically valuable because they **sustain the ability to obtain new access tokens** and should be strongly protected at the client. Under OAuth 2.0 Security Best Current Practice (RFC 9700), public clients must use measures such as **sender-constrained refresh tokens or refresh token rotation** to detect/limit abuse, per applicable rules.

**Refresh token rotation** issues a new refresh token and invalidates the old refresh token upon a successful refresh. If an old refresh token is reused, the AS can detect possible duplication; the response policy can revoke the token family and require re-login. Clients must coordinate across tabs/threads using **single-flight refresh** to avoid unintentional concurrent use of the same token.

Never view rotation as a protection against theft of an **active access token**. If an attacker holds an unexpired access token, the RS may still accept it until expiry/revocation per policy.

## 10. Detecting and responding when token exposure is suspected

When a token may have appeared in logs, telemetry, an XSS-affected browser, or a source repository:

1. **Stop further leakage:** disable or fix the collection path (debug logging, SDKs, XSS, proxy headers); avoid copying the token into additional incident tracking tools.
2. **Identify the token type and scope:** bearer access token or refresh token, which issuer, which audience/scope/tenant, remaining lifetime, and whether sender-constraining applies.
3. **Revoke appropriately:** revoke the refresh token/session or token family as supported by the AS; handle access tokens via introspection, denylist, key/claim version change, or wait for expiry **depending on policy and severity**. Do not rotate system-wide signing keys solely because one access token leaked if the disruption outweighs the benefit and suitable revocation mechanisms exist.
4. **Review suspicious activity:** inspect audit logs by subject/client, resource, timestamp, request ID, and source/device; distinguish evidenced facts from speculation.
5. **Force reauthentication when needed**, invalidate sessions, and rotate client secrets or private keys if **they** were exposed; change user passwords only if there is a relevant reason.
6. **Fix the root cause:** patch XSS, lock down logs, block SSRF, secure storage, enforce least privilege, and add regression tests.

If a token was posted publicly, assume **the token string was copied by others**, even if the post or log was subsequently deleted. Revocation and review must be based on the token's actual usability, not merely on having "deleted the leak location."

### Revocation does not mean removing claims from a JWT

A signed JWT contains fixed data; the AS cannot alter `exp`, `scope`, or `aud` inside an already issued token string while preserving the original signature. Revocation is a matter of **the RS stopping acceptance of the token** through state/checking strategies, not editing the payload directly on the attacker's device. Opaque tokens typically support centralized status checks more easily, though responsiveness still depends on implementation/caching.

## 11. Configuration and enforcement example at the API

For **Spring Security 6.x** when the Invoice API receives bearer JWT access tokens, functional permissions can be declared using authorities corresponding to scopes:

~~~java
@Configuration
@EnableMethodSecurity
class InvoiceApiSecurity {
    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/invoices/**")
                .hasAuthority("SCOPE_invoice:read")
            .requestMatchers(HttpMethod.POST, "/api/invoices/*/approve")
                .hasAuthority("SCOPE_invoice:approve")
            .anyRequest().denyAll()
        );
        http.oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

**This is not a complete production configuration.** The application must also configure **issuer and audience validators**, trusted algorithms/keys, the proper access-token profile, revocation handling, and CSRF if any credential type requires protection; mapping `scope` to `SCOPE_...` can be customized. This snippet itself **does not enable DPoP or mTLS token binding**; if sender-constraining is desired, proofs must be implemented and verified separately per the standard.

**Important:** Even if the bearer token is valid and contains `invoice:read`, the service must still verify the subject's relationship to **each individual invoice**. If an attacker obtains An's token, the attacker should at most be able to access **what An is genuinely authorized to access**, not data belonging to other users or tenants.

### Why are 401 and 403 different?

| Situation | Common status code | Interpretation |
|---|---|---|
| Missing token or wrong issuer/signature/audience/expired | **401 Unauthorized** | No bearer access token accepted by the RS |
| Valid token, missing functional scope | **403 Forbidden** | Not permitted to perform the action based on scope |
| Valid token, valid scope, but resource belongs to another tenant | **403** or **404** per policy | No object-level permission |
| Valid token, but required sender proof is incorrect | Rejected per profile, typically **401** | Insufficient sender proof per binding mechanism |

Example bearer challenge for an invalid token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

Do not return full claims, bearer tokens, signing keys, or sensitive resource lists in error responses. When receiving a token with the wrong purpose or wrong binding, apply the error/challenge appropriate to the deployed profile (for example, DPoP has its own rules), rather than blindly applying the `Bearer` template in every case.

## 12. Misconceptions that easily create vulnerabilities

| Statement | True or false? | Explanation |
|---|---|---|
| "If a JWT is signed, someone else holding the token cannot use it." | **False** | A signature prevents token tampering, not sender substitution |
| "Opaque tokens are safer than JWTs against someone holding an exposed token." | **Not automatically true** | If both are bearer tokens, a stolen token string can be used; opaque only differs in verification/management |
| "`sub=user:an` proves the request comes from An's device." | **False** | `sub` describes the subject, not sender proof |
| "`jti` is enough to prevent replay." | **False** | State/nonce or an appropriate proof mechanism is required; bearer access tokens are typically multi-use |
| "HTTPS prevents all types of token theft." | **False** | TLS does not stop XSS, logs, or compromised machines |
| "CORS blocks an attacker with a bearer token from sending requests with `curl`." | **False** | CORS is a browser mechanism, not API authorization |
| "`HttpOnly` renders XSS completely harmless." | **False** | Scripts can still make requests using the cookie session, even without reading the cookie directly |
| "PKCE prevents an access token from being reused after issuance." | **False** | PKCE protects the authorization code exchange; it does not automatically bind bearer access tokens |
| "As long as the scope is right, the API does not need to check owner/tenant." | **False** | Scope does not replace object-level authorization |
| "A token leaked, but once the logs are deleted the risk is gone." | **False** | An attacker may have already copied it before the logs were deleted |
| "DPoP makes a token impossible to abuse under any circumstances." | **False** | Losing the key as well or XSS/malicious code on the client remains risky |
| "Short-lived access tokens reduce the exploitation window." | **True, but insufficient** | A single sensitive request can still cause immediate damage |

## 13. Bearer token testing matrix

A good test suite must test both **a valid token sent from a different client** to demonstrate the limits of bearer tokens, and ensure the RS rejects tokens outside the allowed scope or audience.

| Scenario | How to test | Expected result |
|---|---|---|
| **Valid bearer token from primary client** | Call API with correct audience/scope and data permissions | Allowed per policy |
| **Copy bearer token to another machine** | Send the exact valid token from an independent tool in a test environment | May be accepted if no sender-binding/other controls exist; used to demonstrate risk |
| **Expired token** | Use token after `exp` | **401** |
| **Revoked token** | Revoke and call again once the system has updated state | Rejected per revocation policy |
| **Wrong audience token** | `aud=profile-api` at the Invoice API | **401** |
| **Missing scope** | `invoice:read` calling an approval endpoint | **403** |
| **Wrong tenant/owner** | Has read scope but accesses an ID outside ownership | **403/404** |
| **JWT with tampered payload** | Modify `sub` or `scope` without re-signing | **401** |
| **ID token instead of access token** | Send OIDC ID token to the RS | Rejected as wrong token purpose |
| **Refresh token sent to resource API** | Send refresh token in Bearer header | Rejected |
| **Sender-bound access token missing proof** | Send only the DPoP/mTLS token without the matching key/proof | Rejected |
| **DPoP proof with wrong method/URI** | Alter `htm`, `htu`, or the request | Rejected per profile |
| **Replayed DPoP proof** | Reuse proof `jti` within the check window | Rejected when replay detection applies |
| **Proxy logging tokens** | Send test request then inspect authorized logs | Contains no raw bearer/refresh tokens |
| **BFF with XSS/CSRF tests** | Verify JS cannot read server tokens; test CSRF-invalid requests | No token leak; policy-violating actions blocked |
| **Wrong target for token exchange** | Use a token meant for API A at API B | B rejects if no dedicated token/proof for B is present |
| **High request volume with leaked token** | Generate controlled test traffic | Rate limiting/monitoring activates as required; authorization is not bypassed |

### Practical scenario

The Invoice API requires `aud=invoice-api` and `scope=invoice:read`. An holds a token with 8 minutes remaining and is permitted to view invoice `INV-42` of tenant A. An XSS script extracts the access token from the browser and sends it to an attacker.

~~~text
Issued token:
  iss   = https://auth.example.test
  sub   = user:an
  aud   = invoice-api
  scope = invoice:read
  exp   = in 8 minutes

Attacker:
  GET /api/invoices/INV-42
  Authorization: Bearer <stolen-token-redacted>
~~~

**Question 1: If this is a standard bearer access token, can the API return the invoice to the attacker?**

**Possibly yes.** If the token is still valid and policy lets An read the invoice, simply changing who holds the token does not invalidate the signature. This is the core risk of bearer tokens.

**Question 2: Can the attacker change the token to `scope=invoice:delete` and use it?**

**No**, if the RS properly verifies the signature/issuer. Modifying the payload invalidates the token; if the attacker has compromised the trusted signing key, that is a far more severe incident.

**Question 3: Can the attacker use the Invoice API token to call the Payment API?**

**No**, if the Payment API properly validates audience `payment-api`. A token valid at the Invoice API is not a token for every API.

**Question 4: What if the attacker uses that token to read tenant B's invoices?**

The API must deny it based on object/tenant permissions. A bearer token does not replace data-level permission checks.

**Question 5: What if the token is DPoP-bound and the attacker only stole the access token string?**

When the RS properly enforces DPoP, the attacker **cannot produce a valid proof** without the corresponding private key. However, if a malicious script can control the client to sign requests or steal the key, risk remains. Preventing XSS and protecting keys remain essential prerequisites.

**Question 6: Is reducing TTL to 60 seconds enough?**

**Not yet.** An attacker can still exploit it within 60 seconds, and high-value actions can complete very quickly. You also need minimal scope/audience, storage protection, step-up auth, per-record authorization, rate limiting, and appropriate revocation response.

## 14. Design checklist before putting bearer tokens into production

1. **Understand the exact credential type:** Is this an access, refresh, or ID token; bearer or sender-constrained; JWT or opaque?
2. **Protect issuance:** Authorization Code + PKCE or appropriate flow, client/grant authentication, and minimal scope/audience?
3. **Prevent transport/channel leaks:** Properly configured TLS; bearer tokens excluded from URLs, logs, telemetry, or unneeded SDKs?
4. **Store according to risk:** Does the SPA address XSS; does BFF/session cookie prevent CSRF; do mobile/servers have proper storage and access controls?
5. **Verify at every RS:** `iss`, signature or introspection, `aud`, `exp`, token profile/type, scope, and revocation per policy?
6. **Business authorization:** Are tenant, owner, role, state, and field-level authorization checked independently of scope?
7. **Protect against token exposure:** TTL, narrow audience/scope, rate limiting, auditing, step-up auth, and revocation/logout plan?
8. **Manage refresh tokens:** Rotation or sender-constraining when needed, reuse detection, and handling multi-tab/client race conditions?
9. **Consider proof of possession:** mTLS/DPoP if appropriate; does the RS enforce the binding; do proxies preserve/forward proof properly?
10. **Control token forwarding:** Does the gateway avoid relaying tokens with the wrong audience or passing principals via untrusted headers?
11. **Adversarial testing:** Copied tokens, expired tokens, wrong audience/scope, misused ID/refresh tokens, invalid DPoP proofs, log leaks, and cross-tenant access?
12. **Prepare incident response:** When a token leaks, who can revoke tokens/sessions, inspect audit logs, and stop re-exposure quickly?

**Remember:** With a **bearer token**, **possession of the token string is the basis for using it**, not independent authentication of who currently holds it. A JWT signature verifies the issuer/integrity; opaque introspection verifies status/context; `aud` and `scope` restrict intended recipients and permissions; **none of those alone prevents a token from being copied and reused at the target API**. Therefore, protect tokens wherever they appear, grant minimal privileges, enforce authorization at the RS, and consider **sender-constrained tokens** when the risk level demands it.

### Reference standards

- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer concept, how to send access tokens, and threats/mitigations.
- **RFC 6749 — OAuth 2.0 Authorization Framework:** Access tokens, refresh tokens, client, AS, and RS.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `sub`, `aud`, `exp`, and the JWT Claims Set.
- **RFC 7662 — OAuth 2.0 Token Introspection:** Looking up opaque/reference token status and context.
- **RFC 7009 — OAuth 2.0 Token Revocation:** Token revocation mechanism.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** Using JWT as an OAuth access token according to a profile.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** Certificate-bound access tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** Key-bound tokens, proofs, token hash, and replay protection.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** Securing OAuth, mitigating bearer token and refresh token abuse.
- **OpenID Connect Core 1.0:** Distinguishing ID tokens (for clients) from access tokens (for APIs).
