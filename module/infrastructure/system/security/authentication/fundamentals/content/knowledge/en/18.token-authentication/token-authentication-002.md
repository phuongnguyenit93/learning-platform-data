# Bearer Token — Authentication and Protection of Bearer-Style Tokens

A mobile application logs in successfully and receives an access token to call an API. In subsequent requests, the app sends the token to the server instead of re-entering the password for every operation. This approach is convenient, but **bearer** tokens have an important characteristic: any party possessing a valid token can attempt to use it within the scope allowed by that token. If the token is obtained via malware, logs, XSS, or insecure storage, an attacker can access resources as the client that was issued the token without knowing the original password.

This lesson belongs to the **Token authentication** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. It focuses on bearer tokens in API authentication/authorization, relating them to credentials, passwords, MFA, passkeys, certificates, sessions, identity federation, and account recovery. Learners will understand how to model trust boundaries, verify tokens for their intended purpose, mitigate phishing/replay risks, and respond to token leakage.

## 1. Learning Outcomes

After this lesson, learners can:

- Explain bearer tokens and why possessing a token can be sufficient for access.
- Distinguish access tokens from ID tokens, refresh tokens, session cookies, API keys, and reset tokens.
- Describe how bearer tokens are sent via the HTTP Authorization header and the limitations of this mechanism.
- Verify tokens at the resource server: signature/introspection, issuer, audience, expiration, token type, scope, and resource permissions.
- Protect tokens during issuance, storage, transmission, usage, refresh, and revocation.
- Analyze token exposure vectors such as XSS, malware, logs, browser storage, referrers, and proxies.
- Understand replay, token substitution, scope confusion, and the limitations of self-verifiable JWTs.
- Select risk-mitigation mechanisms such as short token TTLs, rotation, introspection, sender-constrained tokens (DPoP/mTLS), and resource-level authorization.

## 2. What is a Bearer Token?

A **bearer token** is a credential accepted by the recipient based on the caller presenting a valid token. In this model, the token acts like a ticket: the system checks whether the ticket is still valid, intended for the right service, and carries the required permissions; whoever holds the ticket can use it according to policy.

A common API request:

```http
GET /v1/profile HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token-placeholder>
```

The string in the header is a placeholder, not a real token. Per the OAuth 2.0 Bearer Token Usage standard (RFC 6750), the recommended transport is the `Authorization: Bearer` header over TLS. Access tokens should not be placed in query strings because URLs are easily retained in browser history, proxy logs, analytics, and referrers.

### 2.1. Why is it called a bearer?

With a bearer token, the API does not require the client to sign each request using a private key bound to the token. If the token is copied, whoever holds the copy can use it until the token expires or is rejected/revoked by the system. A digital signature on a JWT only detects token tampering and verifies the issuing source; it **does not prove that the current request sender is the original token recipient**.

This differs from sender-constrained tokens, where the client must prove control over a corresponding key/certificate in addition to sending the token. The two models have different implementation requirements and levels of protection.

### 2.2. What does a bearer token prove?

A bearer token proves that the caller possesses a token accepted by the system. If the token was issued after a login, it may carry information about the subject or granted permissions. However, the API should not infer that:

- The party sending the request is the same user who originally entered the password/passkey.
- The user just completed MFA at the moment of the request.
- The caller is allowed to access every resource belonging to the account.
- A valid token guarantees the account is still active or permissions have not been revoked.

The resource server must verify the token per contract and check specific permissions before returning data.

## 3. Distinguishing Token and Credential Types

| Type | Role | Typical verifier | Should not be used in place of |
| --- | --- | --- | --- |
| **Access token** | Represents granted access rights to an API/resource | Resource server | ID token or refresh token |
| **ID token (OIDC)** | Contains identity authentication results for an OIDC client | Relying Party/client | Bearer access token for calling APIs |
| **Refresh token** | Obtains new access tokens per session/authorization | Authorization server | Token sent to business APIs |
| **Session cookie/ID** | References a session managed by the application | Application backend | OAuth tokens across every architecture |
| **API key** | Identifies or authenticates a client/integration per design | API gateway/backend | End-user identity by default |
| **Reset token** | Authorizes a limited recovery action | Account/recovery service | Normal access sessions |
| **HMAC signature** | Proves the request was created by a party knowing a shared secret | API verifier | Bearer token or asymmetric private key signature |
| **Client certificate** | Proves the client controls the corresponding private key | TLS endpoint | Business authorization permissions |

An access token can be opaque or a JWT. Both can be used under the bearer model. Token format and token transport/binding are two separate concepts: a JWT is not automatically bearer or proof-of-possession; the verification and binding rules of the profile determine how the token is accepted.

## 4. Bearer Access Token Lifecycle in OAuth 2.0

In an OAuth 2.0 system, the authorization server issues an access token after the client completes an allowed grant/flow and meets policy requirements. The client uses the access token to call the resource server.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client / App
    participant AS as Authorization Server
    participant RS as Resource Server / API
    U->>C: Request login or permission grant
    C->>AS: Authorization request (appropriate flow)
    AS->>U: Authenticate and request consent when needed
    U->>AS: Complete authentication/consent step
    AS-->>C: Grant result / authorization code
    C->>AS: Exchange code or execute grant
    AS-->>C: Access token (and possibly refresh token)
    C->>RS: Authorization: Bearer access_token
    RS->>RS: Verify token and check resource permissions
    RS-->>C: API response
    C->>AS: Refresh token (when needed and allowed)
    AS-->>C: New access token or denial
```

This conceptual diagram does not replace choosing the proper flow by client type. Web apps with backends, SPAs, mobile apps, and machine-to-machine workloads have different credential protection profiles. For user-interactive apps, Authorization Code Flow + PKCE is the common choice; do not use the Resource Owner Password Credentials grant for new applications. Client credentials suit workloads/clients and represent application permissions rather than proving an end user.

### 4.1. An access token is not proof of fresh login

An access token typically represents permissions granted to a resource server over a period of time. An API should not treat an unexpired token as proof that the user just authenticated with MFA/passkey. If an operation requires recent authentication, check trusted authentication attributes such as `auth_time`, `acr`, or session context per the authorization server contract, or trigger a separate step-up flow.

### 4.2. Audience and scope

- **Audience (`aud`):** which resource server or recipient the token is intended for.
- **Scope:** the set of actions/permissions granted to the token, e.g., `orders:read`.
- **Subject (`sub`):** the principal within the issuer's scope; for workloads this may be a client/workload rather than a human.
- **Issuer (`iss`):** the authorization server that issued the token.

An API should accept only tokens intended for itself. A token with a valid signature whose audience is a different API must still be rejected. Scope is a necessary condition but does not replace per-object and per-tenant permission checks.

## 5. Transmitting Bearer Tokens Safely

### 5.1. Using the Authorization header over TLS

Send the token in the header:

```http
Authorization: Bearer <token>
```

Do not send via:

- Query string: `?access_token=...`
- URL paths or fragments that get saved/shared.
- Cookies without an explicit protection policy if the token is designed for headers.
- Form fields, analytics events, telemetry, crash reports, or error messages.

TLS protects the token in transit between TLS termination points. If TLS terminates at a reverse proxy/gateway, secure the connection from proxy to backend and prevent unnecessary logging/forwarding of headers. TLS does not prevent tokens from being extracted from the browser, device, process memory, or server logs.

### 5.2. Avoiding leaks through logs

Gateways, web servers, APMs, tracing, and debug middleware can record request headers. Configure redaction for `Authorization`, cookies, and all sensitive fields before logging. Do not include tokens in exception messages or support tickets. If event correlation is needed, use a token ID/`jti` or a fingerprint designed so the token cannot be recovered.

### 5.3. CORS is not a token protection mechanism

CORS controls how browsers allow JavaScript to read cross-origin responses; it is not client authentication and does not prevent arbitrary requests from being sent to a server. Do not treat CORS configuration as protection for access tokens against XSS or malware. The API must still verify tokens and permissions server-side.

## 6. Storing Bearer Tokens on the Client

Tokens must be kept where unauthorized reading or usage is minimized.

| Environment | Design approach | Risks to evaluate |
| --- | --- | --- |
| Backend web/BFF | Keep access/refresh tokens server-side; browser uses a protected session cookie | CSRF, session hijacking, backend compromise |
| SPA | Consider a BFF; if tokens stay in the browser, prefer short lifetimes and avoid persistent tokens | XSS can read tokens in storage or use them via active scripts |
| Mobile | Use OS keystore/secure storage for long-lived credentials; avoid hardcoded secrets | Malware, backups, rooted/jailbroken devices, crash logs |
| Server-to-server | Secret manager/KMS, workload identity, and least privilege | Exposure in CI/CD, container images, overly broad IAM |

### 6.1. localStorage and sessionStorage

Same-origin JavaScript can read data in `localStorage` and `sessionStorage`. If an app has an XSS vulnerability, malicious code can extract bearer tokens. `sessionStorage` is scoped to the tab/session lifetime but is still readable by same-origin scripts; it does not inherently prevent XSS.

Do not treat `localStorage` as a secret vault for long-lived access tokens. Use a BFF or an architecture that minimizes token exposure whenever possible. If an SPA must hold tokens, maintain a clear threat model, CSP/XSS defenses, dependency hygiene, short token TTLs, and revocation mechanisms.

### 6.2. HttpOnly cookies and CSRF

An `HttpOnly` cookie prevents JavaScript from reading the cookie directly, but browsers automatically attach cookies based on domain/path/SameSite rules. That introduces CSRF risk. Set appropriate `Secure`, `HttpOnly`, and `SameSite` attributes, apply CSRF defenses for state-changing operations, and consider Origin/Referer checks depending on architecture.

A BFF session cookie and a bearer access token in an Authorization header have different semantics. Do not simply swap a token into a cookie and assume all risks are solved.

## 7. Verifying Bearer Tokens at the Resource Server

An API must not trust a token just because it parses or decodes a payload. For JWTs, base64url decoding is not signature verification. For opaque tokens, look up state via a trusted store or authenticated introspection endpoint.

### 7.1. Verification checklist

1. **Select the right token type:** the endpoint must accept only access tokens per profile; reject ID tokens, refresh tokens, or reset tokens.
2. **Verify the issuer:** check against a trusted configured issuer; never pull issuer/JWKS URLs from the token or arbitrary client input.
3. **Verify the signature:** for JWTs, use the public key for the correct issuer, allowed algorithms, and a trusted library; reject disallowed algorithms or insecure `none` configurations.
4. **Check audience:** the token must be intended for the exact API/resource server.
5. **Check expiration:** validate `exp`, `nbf`, and related time bounds; allow only small clock skew per policy.
6. **Check profile/claims:** token type, subject/client, scope, tenant, and protocol-required claims.
7. **Check status:** introspection, denylist, session version, or account status if rapid revocation is required.
8. **Check sender constraint:** if the token is bound with DPoP/mTLS, verify the proof/certificate and its relation to the token; never fall back to bearer when proof is missing.
9. **Authorization:** verify the principal has permission to perform the action on the specific resource/tenant.

### 7.2. Illustrative JWT access token

```json
{
  "iss": "https://identity.example.test",
  "sub": "user-204",
  "aud": "orders-api",
  "exp": 1900003600,
  "iat": 1900000000,
  "scope": "orders:read",
  "jti": "at-7f29"
}
```

This payload is illustrative only, not a usable token. Claims are not trustworthy until the token is verified. `sub` is meaningful within the scope of `iss`; do not use `sub` alone to map identities across IdPs. `jti` can help with tracing or revocation if the system tracks corresponding state; `jti` alone does not prevent replay.

### 7.3. Opaque tokens and introspection

Opaque tokens do not contain claims readable by the API itself. The resource server calls the authorization server's introspection endpoint or queries a trusted token store to determine whether the token is active, which client/subject it belongs to, and what scopes/audiences it carries. Introspection reflects revocations faster, but creates a dependency on AS availability and security; use appropriately scoped cache TTLs and fail closed for sensitive resources.

### 7.4. Access token verification pseudocode

```ts
async function handleOrdersRequest(req) {
  const token = readBearerHeader(req);
  if (!token) return unauthorized();

  const claims = await verifyAccessToken(token, {
    trustedIssuer: "https://identity.example.test",
    expectedAudience: "orders-api",
    allowedAlgorithms: ["RS256"],
    requiredTokenProfile: "access"
  });
  if (!claims) return unauthorized();

  if (!hasScope(claims, "orders:read")) return forbidden();

  const principal = await resolveActivePrincipal(claims.iss, claims.sub);
  if (!principal) return unauthorized();

  const order = await loadOrder(req.params.orderId);
  if (!order || !mayReadOrder(principal, order)) return notFoundOrForbidden();
  return success(order);
}
```

This is pseudocode, not a specific library API. `verifyAccessToken` must verify signature/issuer/audience/time/profile; `resolveActivePrincipal` and `mayReadOrder` must verify identity status and resource permissions. Do not merely check scope and return data by a client-supplied ID.

## 8. Key Risks: Token Theft and Replay

### 8.1. Token theft

Tokens can leak via:

- XSS or compromised JavaScript dependencies.
- Infostealers/malware reading browser storage, memory, or files.
- Logs, traces, proxies, crash dumps, and support systems.
- Query strings, referrers, analytics, or screenshots.
- Shared machines, unprotected backups, or container images.
- Attackers compromising the backend, secret manager, or token-issuing device.

When a token is leaked, an attacker can use it as a bearer within its audience/scope/lifetime. If the access token is short-lived but the refresh token is leaked, the attacker can keep obtaining new tokens; therefore refresh tokens require stricter protection.

### 8.2. Replay

If a valid bearer token is copied, new requests can reuse that token. JWT signatures do not prevent this. Risk-reduction measures include:

- Short TTLs, narrow scopes, and specific audiences.
- Sender-constrained tokens (DPoP or mTLS) when clients can protect keys.
- Checking session/token status and revoking on anomalies.
- For one-time or sensitive operations, using nonces/idempotency and business-layer replay defenses.
- Never using the same token across multiple unrelated APIs or purposes.

### 8.3. DPoP and mTLS sender-constrained tokens

**DPoP** requires the client to sign a proof per HTTP request with a private key; the resource server validates the proof, token binding, and bound claims such as method/URI/time/nonce per profile. **mTLS-bound access tokens** bind the token to a client certificate; the API verifies the certificate on the TLS channel and the corresponding `cnf` binding.

These mechanisms reduce the value of a token copied in isolation, but do not eliminate all risks: the private key could be compromised, the endpoint hijacked, or the API could validate proofs incorrectly. Keys must be protected and sender constraints enforced across every resource server accepting the token.

## 9. Access Token, Refresh Token, and Session Lifecycle

### 9.1. Access token

An access token should have:

- An audience matching the specific API.
- Minimal required scope.
- A lifetime suited to risk and revocation capability.
- An explicit token type/profile.
- Client/key binding if needed.

There is no single right TTL for every system. Tokens that are too short increase refresh overhead and AS dependency; tokens that are too long widen the exposure window if leaked.

### 9.2. Refresh token

Refresh tokens typically grant the ability to obtain new access tokens and have longer lifespans. Therefore:

- Send only to the authorization server at the token endpoint, never to business APIs.
- Store in an appropriate backend/secure storage; avoid logs or URLs.
- Use rotation and reuse detection when supported by the profile/AS.
- Bind to the client and session, enforce time limits, and revoke on logout or risk events.
- If reuse of an old refresh token is detected, revoke the entire token family/session per policy.

### 9.3. Logout and revocation

Logging out in the UI by simply deleting client-side tokens does not guarantee server-side token revocation. In particular, self-verifiable JWTs may remain accepted until `exp` if APIs do not check state. Decisions must cover:

- Revoking refresh tokens and sessions at the authorization server.
- Clearing application cookies/sessions.
- Checking session version or user status on sensitive APIs.
- Using introspection/denylist when rapid access token revocation is required.
- Defining the SLA from logout/reset/account disablement until all APIs stop accepting old tokens.

Never claim "the user logged out so the token can no longer be used" unless the architecture has a mechanism proving it.

## 10. Abuse Prevention and Error Handling

APIs should return errors aligned with HTTP/OAuth semantics:

| Scenario | Common response | Meaning |
| --- | --- | --- |
| Missing token or invalid/expired token | `401 Unauthorized` and appropriate `WWW-Authenticate: Bearer` | Valid credential required |
| Valid token but insufficient scope | `403 Forbidden`, optionally with `insufficient_scope` per RFC 6750 | Authenticated, but granted permissions are insufficient |
| Wrong audience or wrong token type | Reject as invalid credential | Token is not intended for this resource server |
| Account disabled or token revoked | Deny access per policy | Identity/authorization state is no longer valid |
| Resource does not exist or should not be disclosed | May return `404` per policy | Avoid disclosing resource existence; still verify permissions |

Do not return tokens, sensitive claims, key material, or internal details in error responses. Log categorized error codes while redacting credentials.

### 10.1. Rate limiting

A valid bearer token does not eliminate DoS or scraping risks. APIs need rate limiting by client/principal, endpoint, and resource; cap expensive requests; monitor anomalies; avoid relying solely on IP since many users may share NAT. Rate limiting does not replace authorization.

### 10.2. Confused deputy and overly broad scope

If an API accepts a token with broad scope from a client and then uses the server's own privileges to read arbitrary resources by a client-supplied ID, it can become a confused deputy. Restrict scope/audience, map the principal explicitly, and verify permissions per object, tenant, and action. Never trust frontend-sent roles or claims unverified by a trusted issuer.

## 11. Modeling Trust Boundaries

```mermaid
flowchart LR
    U[User] --> C[Client / Browser / Mobile]
    C -->|Authorization request| AS[Authorization Server]
    AS -->|Access token| C
    C -->|Bearer token over TLS| RS[Resource Server]
    RS -->|JWT verification or introspection| V[Token verifier]
    V --> K[(JWKS / introspection / revocation state)]
    V --> P[Principal + scopes]
    P --> Z[Authorization policy]
    Z --> DB[(Resource data)]
    C -. token may leak .-> X[Attacker]
    X -. replay bearer token .-> RS
```

When threat modeling, identify:

- Where access tokens are issued and what client types receive them.
- Everywhere tokens are stored, transmitted, cached, logged, and deleted.
- Issuer, audience, scope, subject, and token profile.
- TLS termination points and where headers are forwarded.
- JWT/opaque token verification mechanisms, key rotation, and introspection.
- Revocation, logout, refresh rotation, and replay detection mechanisms.
- How the API enforces resource and tenant permissions.

A bearer token leaked at the client can traverse multiple APIs if audience/scope is too broad. Shrink the trust boundary: each resource server should accept only tokens intended for it, and access rights must be checked server-side.

## 12. Real-World Scenario: Order Management Application

A web application allows customers to view orders and update shipping addresses. After logging in with a passkey, the authorization server issues an access token with audience `orders-api` and scope `orders:read orders:update`. The app sends the token to the API via the Authorization header.

### Correct flow

1. The client sends the token over HTTPS.
2. The API verifies issuer, signature, audience, expiration, and token profile.
3. The API verifies the scope matches the endpoint.
4. The API loads the order and verifies it belongs to the right subject/tenant.
5. For sensitive changes, the API additionally verifies session/authentication freshness and business confirmation.

### Incorrect flow

- The API only decodes the JWT and reads `sub`, skipping signature verification.
- The API accepts a token whose audience is `billing-api` because it shares the same issuer.
- The client sends `userId` in the body and the API trusts that value to select orders.
- The token is written to logs; an attacker extracts it and sends requests before expiration.
- Logout only deletes the token in the browser, leaving the refresh token active to obtain new access tokens.

### Damage mitigation

- Use a dedicated access token audience per API and least-privilege scopes.
- Never log tokens; protect browser storage or use a BFF.
- Configure appropriate TTLs and refresh rotation; revoke sessions during incidents.
- Use DPoP/mTLS if client token binding is required.
- Enforce permissions per order and tenant; never trust client-asserted IDs.

## 13. Pseudocode: Client Calling API and API Verification

Client:

```ts
async function loadOrders(accessToken) {
  return fetch("https://api.example.test/v1/orders", {
    method: "GET",
    headers: {
      "Authorization": `Bearer ${accessToken}`,
      "Accept": "application/json"
    }
  });
}
```

Do not log `accessToken`; this example only illustrates headers. If the application is a browser SPA, evaluate BFF and token storage carefully. Never mint access tokens directly in the frontend using embedded secrets.

Server:

```ts
async function getOrders(request) {
  const token = parseBearerHeader(request);
  if (!token) return unauthorizedWithBearerChallenge();

  const access = await tokenVerifier.verify(token, {
    issuer: configuredIssuer,
    audience: "orders-api",
    tokenType: "access",
    allowedAlgorithms: configuredAlgorithms
  });
  if (!access) return invalidTokenResponse();

  const principal = await principalStore.resolve(access.iss, access.sub);
  if (!principal?.active) return invalidTokenResponse();
  if (!access.scopes.includes("orders:read")) return insufficientScope();

  const orders = await orderStore.findVisibleTo(principal);
  return json(orders);
}
```

Pseudocode does not replace actual verifier configuration. Revocation status, sender constraints if applicable, tenant, object permissions, and key rotation/JWKS handling must be implemented. Do not use a custom-written library to parse/verify JWTs when standard maintained libraries exist.

## 14. Acceptance Criteria and Testing

| Scenario | Expected outcome |
| --- | --- |
| Valid token, matching issuer/audience/expiry/scope | API permits the granted action if resource permissions pass |
| Missing Authorization header | API returns 401 and appropriate Bearer challenge |
| Invalid signature or tampered token | API rejects |
| Valid signature but wrong audience | API rejects |
| ID token sent to an endpoint accepting only access tokens | API rejects |
| Expired or not-yet-valid token | API rejects |
| Token missing required scope | API rejects with 403/insufficient_scope per contract |
| Token has scope but resource belongs to another tenant | API rejects per authorization |
| Revoked token or disabled principal | API rejects within the committed SLA |
| Token exposure in logs/analytics | Tests confirm no raw credentials are recorded |
| Refresh token used at resource API | API rejects |
| DPoP/mTLS-bound token missing proof/certificate | API rejects; does not downgrade to bearer |
| Replayed bearer token | System limits damage via TTL, revocation, sender constraint, and business controls |
| Logout/reset/account disablement | Sessions/refresh/access tokens are handled per published policy and timing |

### Operational Metrics

Track token rejection rates by reason, verification latency, introspection/JWKS errors, revocation propagation time, refresh token reuse, detected token leaks, insufficient-scope request rates, and false positives. Never log raw tokens to generate metrics.

## 15. Self-Check Exercise

A medical appointment platform has a web app and a mobile app. Users log in with passkeys, then receive an access token to read schedules and a refresh token to maintain sessions. The API has three data groups: personal schedules, lab records, and admin configuration.

Tasks:

1. Choose audiences and scopes for each API; explain why a single broad token is not used for all of them.
2. Describe how to store access/refresh tokens on web and mobile.
3. List where bearer tokens could leak and measures to mitigate the risks.
4. Design logout and revocation when a device is lost; analyze the limitations of self-verifiable JWTs.
5. Explain when DPoP or mTLS-bound tokens are more suitable than plain bearer tokens.
6. Write test cases demonstrating that the API rejects ID tokens, wrong audiences, missing scopes, and revoked tokens.

**Evaluation guide:** A strong solution must distinguish tokens from human identity, specify issuer/audience/scope/expiry, describe storage and revocation, check per-resource permissions, and note that copied bearer tokens can be replayed without additional safeguards.

---

**Remember:** A bearer token is a credential following the rule "whoever holds a valid token can use it." Protect it with **TLS, secure storage, no logging, minimal audience/scope, appropriate lifetimes, thorough resource-server verification, and revocation mechanisms**. When token theft risk is high, consider sender-constrained tokens such as DPoP or mTLS. Token verification does not replace per-resource authorization.
