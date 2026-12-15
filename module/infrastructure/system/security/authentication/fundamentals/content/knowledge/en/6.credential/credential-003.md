# Token Credential — Using Tokens as Access Evidence

When a user logs in with a password, passkey, or MFA, applications typically do not require them to repeat the full authentication step on every HTTP request. Instead, the system issues or accepts a **token** so the receiver knows which subject and context the request belongs to. From that moment onward, **proper possession and handling of tokens become a critical part of authentication security**: whoever steals a bearer token can use it within the scope and lifetime for which the token remains accepted.

This lesson belongs to the **Credential** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. Within the module, tokens connect credential mechanisms, passwords, MFA, passkeys, and certificates with sessions, identity linking, and account recovery. The focus is on distinguishing token types that carry different meanings, modeling trust boundaries between issuer and verifier, and preventing phishing, replay, session hijacking, and login abuse.

## 1. Learning Outcomes

After this lesson, learners can:

- Explain what a **token credential** is, when a token proves possession of a secret, and when it simply represents granted rights.
- Distinguish **access tokens**, **ID tokens**, **refresh tokens**, **session tokens**, **API keys**, and **one-time tokens**; never use them interchangeably.
- Distinguish **bearer tokens** from sender-constrained tokens bound by proof of possession; understand why a JWT signature does not by itself prevent a stolen token from being replayed.
- Design workflows for issuing, storing, verifying, scoping, rotating, revoking, and monitoring tokens.
- Properly validate `issuer`, `audience`, lifetime, token type, permission scope, and user context on the resource side.
- Define test criteria for scenarios involving expired tokens, stolen tokens, wrong target audiences, token reuse, or tokens originating from disabled accounts.

## 2. What Is a Token Credential?

A **credential** is an artifact or information used to prove a claim about identity or control. For example, a secret password proves the submitter knows the password; a passkey proves the user can produce a signature with the appropriate private key. A **token credential** is a token accepted by a receiving party as evidence to continue access or perform an action under a defined policy.

However, the word `token` appears in many protocols and **not every token authenticates a user in the same sense**:

| Type | Primary Purpose | Typical Verifier | What Not to Infer |
| --- | --- | --- | --- |
| **Access token** | Allows a client application to call resources/APIs within granted scopes | Resource server / API | A valid token does not mean the user just entered a password or has rights to every data object. |
| **ID token (OIDC)** | Delivers the user authentication result from the OpenID Provider to the client app | OIDC client / Relying Party | Never use an ID token as an access token for an API simply because it has `sub` or a valid signature. |
| **Refresh token** | Requests new access tokens per session policy and granted permissions | Authorization server | Never send a refresh token to business APIs or treat it as direct access authority. |
| **Session identifier / session cookie** | References a session managed by the application | Application backend | A cookie does not inherently carry identity; the server must map it and check session state. |
| **API key** | Identifies and/or authenticates a client, app, or integration within service scope | API gateway or backend | An API key does not by itself verify the identity of an end user. |
| **Reset token / magic-link token** | Authorizes a specific action for a short duration | Account / recovery service | Must not be treated as a long-lived session or reused outside its issuance purpose. |

For example, when an API receives `Authorization: Bearer <token>`, it is usually verifying that the caller **holds a valid access token intended for that API**. If the token was issued by an authorization server after a user logged in, it may carry information about the subject, yet the API must still check permissions on the specific resource. In machine-to-machine flows, the subject may be a **workload or client**, not a human.

### How Do Authentication, Authorization, and Sessions Relate?

- **Authentication:** verifying a subject's authentication evidence, such as a passkey or password + MFA.
- **Authorization:** determining which actions a subject/client may perform on which resources.
- **Session:** maintaining interaction context over time, which may rely on a cookie referencing a server record or another token mechanism.
- **Token issuance:** issuing a carrier of information or authority resulting from a protocol and a policy; a token does not replace permission checks at the resource.

A session may be created after authentication, whereas an access token may be issued via OAuth 2.0 authorization. The two steps are related but not synonymous: an access token does not necessarily prove the user just authenticated at the moment the request was sent.

## 3. Two Token Usage Models: Bearer and Proof of Possession

### 3.1. Bearer Tokens

With a **bearer token**, the key condition for acceptance is **presenting the token**. Much like a valid ticket, anyone holding the ticket can try to use it. A cryptographic signature protects the token from arbitrary modification, yet **does not stop a valid token from being copied and reused**.

```http
GET /api/orders/ord_123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token_placeholder>
```

In this example, the API must still verify that the token is intended for `api.example.test` / the corresponding receiving API, is unexpired, matches authorization policy, and that the caller has permission to read `ord_123`. Having `ord_123` appear in the URL does not permit skipping order ownership checks.

**Primary risk:** a bearer token leaked via XSS, logs, URLs, insecure storage, malware-infected machines, or unprotected transport can be reused by an attacker until it expires or is revoked. HTTPS protects the token in transit, but does not protect a token stolen on the client or server.

### 3.2. Sender-Constrained Tokens

Some designs require the caller to **both present the token and prove possession of a private key/credential bound to the token**. Examples:

- **mTLS sender-constrained tokens:** the resource server verifies that the token is bound to the certificate of the client TLS connection.
- **DPoP (Demonstrating Proof of Possession):** the client signs a dedicated proof for the HTTP request with the associated key; the API checks the DPoP proof and the binding between that key and the token, along with constraints such as HTTP method, URI, timestamp, and protocol replay prevention.

A copied token **alone** is harder to use if the attacker lacks the corresponding key. Even so, proof of possession does not eliminate risks such as malware executing on the device holding the key, key theft, or binding verification bugs at the resource server. The private key must be protected, and the system needs anti-replay policies for the **proof**, not just signature verification.

| Criterion | Bearer Token | Sender-Constrained Token |
| --- | --- | --- |
| Basic usage requirement | Possess a valid token | Possess a valid token and prove control of the bound key |
| If token string alone leaks | Can be reused while valid | Insufficient if the receiver enforces binding checks properly |
| Complexity | Lower | Requires key management, proof/certificate verification, and replay protection |
| Common applications | Many ordinary APIs, sessions, and integrations | Sensitive integrations, managed devices/workloads, high-assurance systems |

Mechanism selection must be based on risk and the environment's ability to protect keys. **A digitally signed token is not automatically a proof-of-possession token.**

## 4. Representations: Opaque Tokens and JWTs

An **opaque token** is a string from whose external form the receiver cannot infer permission contents. The server can look up session state, a token record, or call a trusted **token introspection endpoint** to determine whether the token is active, which subject it belongs to, and what permissions it holds.

A **JWT (JSON Web Token)** has a three-part structure when in JWS compact serialization: `header.payload.signature` (for JWS using signatures/MACs). The payload contains claims; the resource server can verify the signature and claims locally if properly configured. **Base64url is not secret encryption**: anyone holding a standard JWS JWT can read its header and payload. A JWT can also be encrypted in JWE form, so one cannot assume every JWT exposes plaintext contents; you must know the actual format in use.

Example payload of a **hypothetical access token**:

```json
{
  "iss": "https://login.example.test",
  "sub": "user_042",
  "aud": "orders-api",
  "exp": 1900003600,
  "iat": 1900000000,
  "nbf": 1900000000,
  "jti": "tok_a1b2",
  "scope": "orders:read"
}
```

This is strictly illustrative data, **not an active token**, and the numeric timestamps carry no policy significance. Some JWTs include `client_id`, `azp`, `tenant_id`, `acr`, `amr`, `auth_time`, or a key-confirmation claim like `cnf`; rely only on claims **confirmed by a trusted issuer** and part of a configured protocol contract. Do not assign high security significance to arbitrary claims.

| Attribute | Common Meaning | Verification Focus |
| --- | --- | --- |
| `iss` | Token issuer | Match strictly against the configured trusted issuer |
| `aud` | Intended recipient(s) | Must contain the exact audience of the validating service |
| `exp`, `nbf`, `iat` | Expiration, not-before, issued-at time | Validate time and small clock skew per policy |
| `sub` | Subject within the issuer's scope | Map scoped by issuer; never trust `sub` alone across arbitrary IdPs |
| `jti` | Token identifier when provided by issuer | Can support tracing, revocation, or one-time checks if state is tracked |
| `scope` or permissions | Granted permission scopes | Necessary condition for the API; still must check per-object permissions |
| `cnf` | Confirmation key info for sender-constrained tokens | Verify actual proof/cert matching the token and request |

### Opaque or JWT?

Neither format is "always more secure" in every system. Opaque tokens favor centralized state checks but can depend on a lookup store or introspection calls. JWTs allow local verification by services, reducing network round-trips, yet are harder to revoke immediately if services only check signatures and `exp`. Whichever is chosen, the resource server must still validate purpose, permissions, audience, lifetime, and subject status when business logic requires it.

## 5. Across Which Boundaries Are Tokens Issued and Used?

A common example is a web application using **OpenID Connect/OAuth 2.0 Authorization Code Flow + PKCE**:

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client application
    participant AS as Authorization Server / IdP
    participant API as Resource Server
    U->>C: Request access
    C->>AS: Initiate authorization code + PKCE
    AS->>U: Authenticate (password, passkey, MFA...)
    U->>AS: Complete authentication
    AS-->>C: Authorization code via registered redirect
    C->>AS: Exchange code with PKCE verifier
    AS-->>C: Tokens per permissions and policy
    C->>API: Send appropriate access token
    API->>API: Verify token, scope, and resource permissions
    API-->>C: Valid data or controlled error
```

This is a conceptual diagram; in real implementations, where the code is exchanged, tokens are stored, and keys are used depends on client architecture (web backend, BFF, mobile app, SPA). The **ID token** must be verified by the OIDC client app according to OIDC rules, while the **access token** is verified by the resource server per the API/authorization server contract. Refresh tokens, if issued, stay in the token-refresh flow and do not accompany individual API requests.

Boundaries to distinguish:

1. **Device/browser → client application:** exposed to XSS, malicious extensions, phishing, or session hijacking. Never trust identity/role data self-declared by the UI.
2. **Client application → authorization server:** must validate redirect URIs, `state` against CSRF/mix-up per protocol, PKCE binding the code, and `nonce` where applicable for OIDC flows.
3. **Authorization server → client/resource server:** tokens must be issued by a trusted source for the intended recipient; never accept a token from another issuer just because the structure looks identical.
4. **Client → resource server:** tokens can be stolen; the API checks the token and **actual permissions on the resource** server-side.
5. **Resource server → data store:** queries must ensure the subject/tenant has rights to each object; `sub` does not inherently allow reading someone else's data.

Do not use an **ID token** as an "API pass" or send a **refresh token** to a resource server. Confusing token types is a form of **token substitution** that can cause a service to accept evidence not intended for it.

## 6. Access Token Verification Checklist at the API

An API must never trust a token merely because it can decode the payload. Minimum verification steps by token type:

1. **Determine accepted mechanism:** the API accepts only the designed token type and channel; restrict header inputs and never put tokens in URLs.
2. **Authenticate the issuer:** for JWTs, verify signature/MAC with keys from the trusted issuer, appropriate key, and allowed algorithms; never accept `alg: none` arbitrarily or let the token dictate untrusted keys or key-fetch URLs. For opaque tokens, verify via the token store or authenticated introspection with the right AS.
3. **Validate context:** `iss`, `aud`, token type/claim profile, `exp`, `nbf`, any `iat` constraints, and token status. Never load issuer configuration from untrusted input.
4. **Validate bindings:** if it is a DPoP/mTLS token, verify key/certificate proof of possession, match to the token, and request context; never fall back to bearer acceptance if proof is missing.
5. **Validate permissions:** granted scopes, per-resource permissions, organization/tenant, account status, and reauthentication requirements for sensitive actions.
6. **Handle errors safely:** never return token contents, sensitive claims, or infrastructure details; log error codes, relevant issuer/routing info, and sanitized event identifiers minimizing data leakage.

The following pseudocode shows verification responsibilities using a dedicated library rather than implementing signature algorithms manually:

```ts
async function readOrder(request, orderId) {
  const token = readBearerAuthorizationHeader(request);
  if (!token) return unauthorized();

  // The verifier uses fixed trust config for orders-api; checks signature,
  // algorithm, issuer, audience, expiration, and token profile.
  const claims = await verifiedAccessToken(token, {
    trustedIssuer: "https://login.example.test",
    expectedAudience: "orders-api",
    allowedAlgorithms: ["RS256"]
  });
  if (!claims) return unauthorized();

  const principal = await findActivePrincipal({
    issuer: claims.iss,
    subject: claims.sub
  });
  if (!principal) return unauthorized();
  if (!hasGrantedScope(claims, "orders:read")) return forbidden();

  const order = await loadOrder(orderId);
  if (!order || !mayReadOrder(principal, order)) return notFoundOrForbidden();

  return success(order);
}
```

The function `verifiedAccessToken` is **conceptual**, not a specific library API. In a real system, you must also configure token type, pinned public-key retrieval/refresh, clock skew, anti-replay if required by policy, distinguishing access tokens from ID tokens, and sender constraints where applicable. Verification steps must fail closed. `mayReadOrder` is resource-level authorization and must never be replaced by `scope` alone.

## 7. Secure Token Storage and Transmission

### 7.1. Web Applications

A common pattern is a **backend/BFF holding tokens server-side**, while the browser receives a session cookie with appropriate `Secure`, `HttpOnly`, and `SameSite` flags plus strict path/domain rules. `HttpOnly` keeps browser scripts from directly reading the cookie, yet cookies still accompany requests automatically, so state-changing operations must defend against CSRF. XSS can still trigger actions through an open session; thus XSS must be mitigated and sensitive actions protected with reauthentication/step-up.

For SPAs holding tokens directly, evaluate XSS risks, tabs/extensions, token refresh, and lifetime. Long-term storage of sensitive tokens in `localStorage` allows any same-origin script to read them; it is not a safe default choice. Short-lived access tokens kept in memory reduce persistence exposure, yet **do not stop active XSS**. Specific designs should follow the application model and platform security guidance.

### 7.2. Mobile and Machine-to-Machine Applications

- **Mobile:** use OS secret storage mechanisms for long-lived credentials; never hardcode client secrets into apps distributed to users. Prevent leaks via crash reports, backups, and logs.
- **Server-to-server:** use workload identities, keys/certificates, or suitable client authentication mechanisms; restrict scope/audience, apply least privilege, and rotate secrets. The `client_credentials` flow represents the client/workload's authority and does not inherently carry an end-user identity.
- **Managed devices:** tokens may be bound to device keys/certificates and device posture checked when needed; key issuance, rotation, and revocation are part of the credential lifecycle.

### 7.3. Transport and Logging

Transmit tokens only over trusted TLS channels. Never place tokens in query strings, copied fragments, screenshots, access logs, analytics events, error headers, or support messages. Pay close attention to URLs containing reset or magic-link tokens: if a link must be used, make it single-use, short-lived, prevent leaks via referrer, browser history, and logs, and redirect to a clean state after verification.

When random secret tokens need to be stored for lookup/revocation, store an appropriate **hash / token handle** and match server-side instead of storing the raw token; exact storage mechanics depend on token format, entropy, and lookup design. Never write full tokens to logs just for debugging convenience.

## 8. Token Lifecycle: Issuance, Usage, Refresh, Revocation

```mermaid
flowchart TD
    A[Valid authentication or authorization] --> B[Issue scoped token]
    B --> C[Store and transmit securely]
    C --> D{Token valid for request?}
    D -- Yes --> E[Check resource permissions]
    E --> F[Execute permitted action]
    D -- No --> G[Reject]
    C --> H{Expired or needs refresh?}
    H -- Yes --> I[Check refresh policy]
    I -- Allowed --> B
    I -- Denied --> G
    B --> J[Revoke, logout, or disable]
    J --> K[Block via chosen revocation mechanism]
```

### Lifetime and Scope

The broader a token's permissions, the longer it lives, and the more services accept it, the greater the blast radius if leaked. Choose a **narrow audience**, **minimal scopes**, and **appropriately short lifetime** balanced against risk, performance, refresh capability, and business needs. No single TTL fits every system. For sensitive actions, do not rely on `exp` alone: you also need to check whether the session is fresh enough, what authentication level was reached, and whether the user is authorized for the action.

### Refresh Token Rotation

When a refresh token is a long-lived bearer credential, **refresh token rotation** limits the window in which an attacker can exploit a leaked secret: on each valid exchange, the authorization server issues a new token and invalidates the previous version. If reuse of an old token is detected, it can be treated as a leak signal and the entire related token family/session revoked per policy. Concurrency handling for **nearly simultaneous refresh requests** must be designed to avoid falsely locking out legitimate users, without turning a reuse grace window into a replay avenue.

Refresh tokens should be tightly protected, time-bounded, appropriately client-bound, and revoked upon logout, credential change, or risk events per policy. Do not treat rotation as sufficient protection if the client machine itself is compromised.

### Revocation and Logout

**Self-contained JWTs** can continue to be accepted by resource servers until expiration if the API does not check revocation state. Therefore, "the user logged out" in a browser or "the account was disabled" in an admin UI **does not automatically guarantee** that all circulating access tokens are invalidated. Common approaches include:

- Short-lived access tokens and bounded session policies to narrow the exposure window.
- Introspection or centralized session/status checks when rapid revocation is required.
- Revocation lists by `jti`/session or security version, depending on scale and requirements; revocation data retention must be managed.
- API-side user status/permission checks for critical operations.
- Revoking refresh tokens and related sessions upon password change, device loss, or detected hijacking.

Organizations should specify the **maximum duration access can continue after revocation** and verify it with tests against real APIs, rather than checking status only on an admin screen.

## 9. Common Threats and Controls

| Threat | Scenario | Appropriate Controls |
| --- | --- | --- |
| **Token theft** | Malicious script or logs expose a bearer access token | XSS mitigation, TLS, secure storage, no secret logging, TTL, and sender constraints when suitable |
| **Replay** | Attacker reuses a valid token or proof | Expiration, audience, one-time tokens/nonces when needed, key binding, `jti`, and protocol-specific duplicate detection |
| **Token substitution** | API accepts an ID token or a token meant for another API | Validate token type/profile, issuer, audience, scope, and intended target |
| **Signature/algorithm confusion** | Verifier accepts an algorithm/key suggested by an untrusted token | Allowed algorithm list, issuer-pinned keys, vetted libraries, reject `none` outside safe profiles |
| **Phishing** | User enters password/OTP on a fake page and attacker hijacks session | Prefer passkeys/phishing-resistant auth, protect OIDC `state`/`nonce`/PKCE, anomaly alerts |
| **Refresh token reuse** | Old refresh token reused after rotation | Reuse detection, token-family revocation policy, concurrency handling |
| **CSRF or session abuse** | Cookies sent automatically when user is lured to open a page | Appropriate SameSite, CSRF tokens / Origin checks when needed, step-up for sensitive actions |
| **Excessive scope / confused deputy** | API accepts overly broad token or grants access to another tenant's data | Minimal audience and scope, server-side permission checks by subject and tenant |
| **Stale privilege** | Account locked yet old JWTs still accepted by API | Revocation/introspection or status checks, suitable TTL, disablement SLA |
| **Recovery token abuse** | Password reset code leaked, reused, or valid too long | Strong random token, single-use, bound to action/account, short TTL, attempt limits, and notifications |

An **OTP** or recovery code can be considered a token in a broad sense, yet must never be confused with an access token. With manually entered OTPs, real-time phishing remains a risk: an attacker can relay the code straight to the legitimate site. Conversely, passkeys/WebAuthn provide origin binding, offering stronger phishing resistance; that authentication outcome can be used to issue a session/token, though bearer tokens issued afterward must still be protected from theft.

## 10. Practical Example: Order System with Step-Up Authentication

An e-commerce platform has three services: `web-app`, `orders-api`, and `payouts-api`. Users sign in with a passkey. The authorization server can issue access tokens tailored to each API:

- `orders-api` receives a token with audience `orders-api`, scope `orders:read` or `orders:write`.
- `payouts-api` receives a token with audience `payouts-api` and appropriate permissions. This service also requires proof of **sufficiently fresh authentication** before changing a payout account.
- Refresh tokens are used only with the authorization server to obtain new tokens if policy allows.

**Correct case:** the browser requests order `ord_123`; the backend/API verifies that the access token matches the issuer, audience, and lifetime, then checks the order's account/tenant against the caller. A request to change a payout account must pass step-up authentication and business permission checks before writing.

**Wrong case 1:** `payouts-api` accepts an access token meant for `orders-api` simply because it shares the same issuer signature. This is an `aud` validation failure leading to misplaced token usage.

**Wrong case 2:** the application treats an old `auth_time` or the mere presence of an access token as proof the user just verified MFA. A hijacked session could perform financial operations without a corresponding step-up check. When evaluating assurance, validate `auth_time`, `acr`, and `amr` claims per the trust contract with the IdP and bind them to the specific session/action rather than inferring from UI state.

**Wrong case 3:** an employee is disabled at the IdP, yet `payouts-api` continues accepting old JWTs for a long time because there is no suitable status/revocation mechanism. If the business commits to near-immediate access cut-off, the architecture must support measuring and meeting that commitment.

## 11. Acceptance Criteria and Testing

Critical tests must verify **server behavior** and security invariants, not merely UI error messages:

| Test Scenario | Expected Outcome |
| --- | --- |
| Valid access token, matching `iss`, `aud`, lifetime, and scope; user owns resource | API allows the granted action |
| Decodable JWT with invalid signature or disallowed key/algorithm | API rejects |
| Validly signed token with another API's `aud` | API rejects |
| ID token presented to an endpoint accepting only access tokens | API rejects |
| Expired token, or `nbf` in the future beyond allowed skew | API rejects |
| Valid token yet user requests an order belonging to another tenant | API rejects via resource permission check |
| DPoP/mTLS-bound token missing or having invalid proof/certificate | API rejects; never falls back to bearer acceptance |
| Already-consumed recovery code re-submitted | Action not executed a second time |
| Rotated-out refresh token reused | Detected and handled per security policy; no unauthorized new session issued |
| Account disabled/revoked | Access stops within the published and tested boundary |
| Token placed in URL or logs | Verify the app neither writes nor propagates secrets in those channels |
| Session not fresh enough attempts payout account change | Step-up required and no data written beforehand |

### Monitoring Metrics

To verify both authentication objectives and business experience, monitor token rejection rates by reason (`exp`, `aud`, issuer, signature errors, missing scope), detected refresh-reuse counts, token verification latency, access revocation time, login/token-refresh success rates, step-up completion rates, and false-lockout incidents. Distinguish configuration/software bugs from attack indicators; never store raw tokens for analytics.

## 12. Self-Check Exercise

You are designing APIs for a healthcare application. Users log in with a passkey, view lab results, and can change their account recovery email address. An external integration also needs to read **a subset** of data once authorized.

Answer the following questions:

1. Which APIs need dedicated access tokens? Why should an ID token meant for another application not be accepted?
2. If an access token leaks via logs, what determines whether an attacker can or cannot use it? Which damage-mitigation measures would you select?
3. When a user changes their recovery email, what additional checks are needed beyond verifying the token's `exp` and signature?
4. If an employee must be disabled immediately upon leaving the company, what are the limitations of self-contained JWTs? What revocation mechanism would you propose and how would you test it?
5. Contrast protecting a user's refresh token with protecting credentials of a machine-to-machine application.

**Evaluation hints:** a solid answer must specify **token issuer, token holder, verifier, protected resource, lifetime, and permission scope**. For sensitive actions, verify authentication level/freshness and object permissions. For replay, distinguish between **a properly signed JWT** and **a token usable only by the rightful holder**. For revocation, describe practical time bounds and how to test them directly against the APIs.

---

**Remember:** token credentials extend authentication/authorization results across multiple requests and services. Security depends on ensuring that **tokens are issued for the right purpose, accepted only by the intended recipient, kept confidential or key-bound, scoped to minimal lifetime and permissions, verified at trust boundaries, and revocable per business requirements**. A valid token does not replace authorization, step-up authentication, or session protection.
