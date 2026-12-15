# API authentication boundary

## 1. What is the authentication boundary in an API?

An **API authentication boundary** is the trust boundary at which an API receives a request from a client or another service, verifies the caller's identity, and decides what evidence is trustworthy enough to continue processing. The caller may be a web application, mobile app, backend service, automation job, partner integration, or a user acting through an application on their behalf.

When a request travels across a network, an API cannot trust what a client self-asserts by default. A request may carry a username, user ID, role, tenant ID, API key, cookie, access token, certificate, or signature. The API must distinguish identity data supplied by the caller from credentials verified by a trusted issuer or trust anchor.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, the API authentication boundary connects credentials, tokens, certificates, sessions, service identity, authorization, and replay protection. A secure API needs to know who is calling, who they are acting on behalf of, which audience a token or credential was issued for, whether the evidence is still valid, and what permissions are allowed on a specific resource.

After this lesson, learners will be able to:

- Identify trust boundaries across the client, gateway, API, and backend service.
- Distinguish user identity, client identity, service identity, and delegated identity.
- Distinguish authentication from authorization.
- Choose an appropriate mechanism: session cookie, bearer token, API key, mTLS, or request signature.
- Verify access tokens by issuer, audience, lifetime, signature, and profile.
- Design the trust boundary between an API gateway and a backend.
- Avoid trusting self-asserted identity headers sent by the client.
- Apply scope, object-level authorization, tenant isolation, and least privilege.
- Protect requests against token theft, replay, CSRF, and confused deputy attacks.
- Test invalid tokens, missing permissions, leaked credentials, and broken trust propagation.

## 2. Who does an API authenticate?

Before choosing a credential, you need to identify the principal the API must verify. A single request may involve multiple identity layers at the same time.

| Principal | Meaning | Example |
| --- | --- | --- |
| **End user** | Person using the product | Customer opening an orders page |
| **Client application** | Application sending the request | Mobile app or web frontend |
| **Service principal** | Backend/workload calling the API | order-service calling inventory API |
| **Delegated actor** | Service acting on behalf of a user | Backend calling another API with delegated permissions |
| **Device/workload** | Device or runtime environment executing code | Managed laptop, Kubernetes workload |
| **Tenant/organization** | Organizational scope the caller belongs to | Company A in a multi-tenant SaaS |

Not every API needs to verify every principal. A public API may require no authentication; an internal API may verify workloads; an API operating on personal data typically requires user context alongside client/service context. What matters is identifying the exact principal that must be trusted for each kind of action.

### 2.1. User identity and client identity are different

A mobile app may have a client ID registered with an authorization server. The client ID identifies the application in the protocol, but it does not prove which user a specific request came from or that the application is running on a trusted device.

A signed-in user may receive an access token representing the user and the client. The API must understand who the token was issued to, which client, which audience, and which scope. Do not take a client ID and treat it as a user identity.

### 2.2. Service identity and delegated identity

When order-service calls the inventory API using Client Credentials, the token represents order-service. It does not by itself prove that an end user requested that action.

If a service calls an API on behalf of a user, the system must clearly preserve:
- Subject is the user whose authority is delegated.
- Actor is the service performing the request.
- Client/workload identity is the component sending the request.
- Audience and scope restrict which APIs may be called.
- Delegation chain or token exchange is verified according to the protocol.

Do not insert a user ID into a self-created header or claim and treat it as proof that the user authenticated.

## 3. Trust boundaries of an API request

A request may pass through a browser/mobile client, CDN/WAF, API gateway, authentication service, backend API, message broker, and database. Every transition across a component is a boundary where you must define what data is trusted and who is responsible for verification.

~~~mermaid
flowchart LR
    A[Browser / Mobile / Partner] -->|TLS + credential/token| B[Edge / WAF]
    B --> C[API Gateway]
    C -->|Verified identity context| D[Backend API]
    D --> E[Authorization policy]
    E --> F[Resource / Database]
    G[Identity Provider] -->|Signed token / keys| C
    G -->|JWKS / metadata| C
    H[Workload identity] -->|Service token or mTLS| C
~~~

One way to divide responsibilities:

- **Client:** holds credentials and sends proof according to the protocol; does not decide permissions itself.
- **Edge/WAF:** filters traffic, rate-limits requests, and mitigates certain types of automation; does not by default verify application-level identity.
- **API gateway:** verifies credentials/tokens per configuration, enforces route-level policy, and propagates verified context.
- **Backend API:** checks resource, action, tenant, and business authorization.
- **Identity Provider/Authorization Server:** authenticates users/clients and issues tokens according to policy.
- **Resource server:** decides whether to accept a token and allow a request.
- **Data layer:** enforces data constraints, tenant isolation, and permissions as required.

Do not assume a request is safe simply because it came from an internal network or a gateway. Trust must be grounded in the channel, component authentication, context integrity, and explicit policy.

### 3.1. External boundary and internal boundary

The external boundary sits between callers that are not fully controlled and the API system. The internal boundary appears when the gateway forwards a request to a backend, or when one service calls another.

A gateway may verify an access token and then forward user context to the backend. The backend should trust this context only if:
- The gateway-backend connection is authenticated, for example via mTLS or network/service identity.
- The gateway strips identity headers sent by external callers.
- The context is transmitted via an integrity-protected mechanism or an internal channel with explicit trust.
- The backend accepts requests only from authorized gateways/services.
- There is a clear contract covering issuer, subject, audience, tenant, and authentication context.

If the backend can be called directly from the internet or an untrusted workload, the backend must verify the token or equivalent context itself. Do not let a gateway bypass eliminate all authentication.

### 3.2. Identity headers are not inherently trustworthy

Headers such as X-User-Id, X-Role, X-Tenant-Id, or X-Authenticated-User can be useful when the gateway has verified the caller and overwritten them. However, if an API directly trusts headers sent by the client, an attacker can spoof an identity or escalate privileges.

The gateway must strip sensitive headers from external requests and reconstruct context from verified sources. The backend must authenticate the gateway and check context integrity according to the architecture. Do not rely on a plain-text header as the sole proof of admin privilege.

## 4. Authentication vs. authorization

Authentication verifies which principal the caller is. Authorization decides what that principal is permitted to do on a specific resource. The two steps are related, not interchangeable.

| Question | Authentication | Authorization |
| --- | --- | --- |
| Who is calling? | Verifies credential/token/certificate | Uses the verified principal |
| What evidence? | Password, passkey, token, mTLS, signature | Role, scope, policy, relationship, attributes |
| When does it run? | Before trusting identity context | After identity context is verified |
| Typical outcome | Principal/session established | Allow, deny, or step-up |
| Common mistake | Accepting a token with wrong issuer or expired | Valid user accessing an object they do not own |

An access token with a valid signature does not mean every API action is allowed. The API must still check scope, role, tenant, ownership, resource state, and business rules.

### 4.1. 401 and 403

Under standard HTTP semantics:
- **401 Unauthorized** indicates the request lacks valid credentials or authentication failed; the response may include an appropriate challenge.
- **403 Forbidden** indicates the server understood the request but refuses to fulfill it due to policy/permissions.

An application may choose a safe response to avoid disclosing resource existence. For example, an API may return 404 for an object the caller is not permitted to see under policy. Regardless of the external response chosen, internal logs still need a reason code for auditing.

Do not use 401/403 as a substitute for rate limiting or error handling. The response body should not leak detailed token validity state, user existence, or internal configuration to untrusted callers.

## 5. API authentication methods

The authentication method must match the caller type, threat model, rotation capability, and required level of trust.

| Method | Evidence | Key considerations |
| --- | --- | --- |
| **Session cookie** | Cookie referencing a server-side session | Requires Secure, HttpOnly, SameSite, and CSRF defense |
| **Bearer access token** | Whoever holds the token can use it | Protect like a secret; TLS, audience, scope, expiry |
| **Opaque token** | Token introspected or state-checked at the AS | Depends on introspection availability and latency |
| **JWT access token** | Token with signature/MAC and claims | Must validate the full profile, not merely decode |
| **API key** | Secret value identifying a client/key | Typically bearer-like; scope, quota, expiry, and rotation |
| **HTTP Basic** | Username/password in the Authorization header | Over TLS only; avoid for new systems when better options exist |
| **mTLS** | Client proves possession of certificate private key | PKI, SAN mapping, rotation, and authorization |
| **Request signing** | MAC/signature binding request components | Canonicalization, nonce, timestamp, and key management |

No single method fits every API. Browser APIs may use session cookies; public/mobile APIs commonly use OAuth access tokens; service-to-service may use workload identity, mTLS, or private_key_jwt; webhooks may use request signatures and event IDs.

### 5.1. An API key is not complete authorization

An API key typically identifies an integration or client. If the key is leaked, an attacker can use it within the scope of permissions bound to that key. An API key does not by itself prove end-user identity, does not inherently prevent replay, and should not automatically grant access to every resource.

API key design requires:
- Dedicated keys per integration or workload.
- Restricted scopes and resources.
- Quotas/rate limits.
- Expiry/rotation/revocation.
- Displaying the key only once upon creation where appropriate.
- Storing a hash or protected representation whenever possible.
- Never placing keys in URL query strings or public frontend code.
- Auditing creation, viewing, rotation, and usage.

API keys embedded in JavaScript bundles or mobile binaries can be extracted. Do not treat a client-side secret as if it were a long-lived confidential secret.

### 5.2. Bearer tokens

A bearer token allows anyone in possession of the token to use it within its granted scope. Therefore, tokens must be protected like credentials:
- Transmit only over TLS.
- Do not write them to URLs, logs, analytics, or error traces.
- Do not store them where JavaScript can unnecessarily read them if a safer session cookie option exists.
- Use minimal audience and scope.
- Set appropriate expiry.
- Maintain a revocation/rotation strategy and compromise response.
- Do not share tokens across unrelated environments or clients.

If a token is leaked, an attacker can use it until it expires or the resource server learns of its revocation state. For high-risk scenarios, consider sender-constrained tokens such as DPoP or certificate-bound tokens where supported by the system.

## 6. OAuth 2.0 and access tokens for APIs

OAuth 2.0 is an authorization framework. An access token is issued by the authorization server for a client to access a resource server within granted permissions. OpenID Connect adds a user authentication layer and an ID token for the client; an ID token is not an access token for APIs.

Common flows:
- Authorization Code with PKCE for public clients and interactive user applications.
- Client Credentials for confidential clients/services accessing resources under client identity.
- Token Exchange or an appropriate delegated flow when authority must be forwarded between services.
- Device Authorization Grant for input-constrained devices in supported use cases.

Do not use the Resource Owner Password Credentials Grant for new applications; this flow forces the client to collect the user's password and weakens the boundary between client and authorization server.

### 6.1. Access token vs. ID token

| Token | Purpose | Consumer |
| --- | --- | --- |
| **ID token** | User authentication information for an OIDC client | Registered OIDC client |
| **Access token** | Permission to access resources/APIs | Resource server |
| **Refresh token** | Obtain new access tokens per policy | Authorization server |
| **Client assertion** | Authenticate a confidential client at the token endpoint | Authorization server |

Do not send an ID token to an API and treat it as an access token merely because both are JWTs. A resource server must accept only the token type/profile and audience designed for it.

### 6.2. Scope and audience

Scope describes permissions or groups of operations granted to the client by the authorization server. Audience identifies the intended resource server for the token. The two concepts are related but not synonymous.

For example:
- Audience: inventory API.
- Scope: stock:read and stock:reserve.
- Client: order-service.
- Subject: order-service's service principal or the delegated user per the flow.

The inventory API must verify that the audience is itself and that the scope suffices for the action. A token issued for the reporting API must not be accepted at the inventory API even if its signature is valid.

### 6.3. Opaque tokens and JWTs

Opaque tokens do not contain directly readable claims; the resource server typically calls introspection or a trusted state store. JWT access tokens can be verified locally using the issuer's keys, reducing runtime dependency on introspection, but making immediate revocation harder without a denylist, event invalidation, or status check.

Choose based on latency, availability, revocation, privacy, and operational requirements. Do not assume JWTs are always superior to opaque tokens.

## 7. Verifying JWT access tokens

JWT is merely a token format. Decoding the payload does not prove the token is valid. The resource server must verify the signature and all claims/constraints according to the agreed token profile.

A typical verification flow includes:

1. Select the trusted issuer from configuration, not from an arbitrary claim.
2. Fetch keys from the JWKS URI bound to that issuer.
3. Allowlist supported algorithms; reject algorithm confusion.
4. Verify the signature.
5. Check exact `iss` match.
6. Check `aud` contains the current API.
7. Check `exp` and `nbf`; apply a small, controlled clock skew.
8. Check token type/profile to distinguish access tokens from ID tokens.
9. Check scope/authorization claims per contract.
10. Check tenant, client, subject, and required state.
11. Check revocation/session status if required by policy.
12. Only then use verified claims for authorization.

~~~text
claims = verify_signature(token, trusted_issuer_keys)

require(claims.iss == configured_issuer)
require(api_identifier in claims.aud)
require(server_now < claims.exp)
require(claims.nbf is absent or server_now >= claims.nbf)
require(token_profile_is_access_token(claims))
require(required_scope in claims.scope)

principal = resolve_principal(claims.iss, claims.sub)
authorize(principal, resource, action)
~~~

This is conceptual pseudocode. Use maintained JWT/OAuth libraries and configure the specific profile. Do not write custom token parsers or ad-hoc signature verification code.

### 7.1. JWKS and key rotation

JWKS provides public keys for resource servers to verify tokens. Resource servers should:
- Obtain the JWKS URI from trusted issuer metadata.
- Cache keys with a reasonable TTL.
- Support key rotation and refresh upon encountering a new `kid` according to policy.
- Never fetch keys from arbitrary `jku`/`x5u` URLs inside the token.
- Never accept keys supplied by the caller.
- Monitor issuer metadata and TLS.
- Have a plan when the JWKS endpoint temporarily fails.

Do not treat `kid` as a secret or as proof that a key is trustworthy. `kid` merely selects a key from an already trusted key set.

### 7.2. Issuer and audience confusion

If multiple issuers issue tokens with the same `sub`, never merge them into a single principal. A principal is bound to its issuer per trust configuration. Wrong audience validation can allow a token issued for API A to be used at API B.

Each resource server needs its own audience or an explicit audience rule. Do not accept a token merely because it carries a valid signature from any issuer in the system.

### 7.3. Claims are not always current truth

Role or group claims in a token may be stale if permissions were just revoked. For sensitive permissions, consider short-lived tokens, introspection, policy lookups, or revocation events. Do not use a stale claim snapshot to grant long-lived access without bounds.

## 8. mTLS and service-to-service authentication

mTLS allows both client and server to verify certificates during the TLS handshake. It is well suited when an API needs to identify a workload or partner integration at the connection layer.

A client certificate must be verified according to PKI policy:
- Chain to a configured trust anchor.
- Validity period and revocation status.
- Appropriate SAN/identity mapping.
- Key Usage and Extended Key Usage for client authentication.
- Proof-of-possession of the private key during the handshake.
- Corresponding tenant, environment, and service identity.

mTLS authenticates the client at the transport layer. It does not automatically grant permission to call every API. The resource server must still map the certificate identity to a principal and check scope, resource, and action.

### 8.1. mTLS behind a reverse proxy

If TLS terminates at a load balancer or gateway, the backend needs to know which component verified the certificate identity. Never trust certificate headers sent by an external client.

The gateway must:
- Strip identity/certificate headers sent by the caller.
- Verify the certificate and mapping.
- Propagate context over an authenticated internal connection.
- Restrict the backend to accept requests only from trusted gateways.
- Log the source identity and verification decision.

If the backend can be called directly, equivalent protection must exist at the backend.

### 8.2. mTLS does not replace user authentication

A mobile app may use a certificate to authenticate the device or app instance while the user still needs to sign in with a passkey/MFA. The two pieces of evidence serve different purposes. A device certificate does not prove the person holding the device is the legitimate user.

## 9. Session cookies and browser APIs

Browsers automatically send cookies based on domain/path and policy. If an API uses cookie sessions, you must protect the cookies and defend against forged cross-site requests.

Session cookies should consider:
- `Secure` so they are sent only over HTTPS.
- `HttpOnly` so JavaScript cannot read them directly.
- `SameSite` appropriate to login and cross-site flows.
- Restricted `Path`/`Domain` as needed.
- Random session IDs containing no sensitive data.
- Rotation after login or privilege change.
- Idle and absolute timeouts.
- Server-side invalidation on logout/revocation.

### 9.1. CSRF

Because browsers attach cookies automatically, an attacker can trick a browser into sending requests to an API if the application lacks CSRF defense. Use CSRF tokens, Origin/Referer validation, or Fetch Metadata per architecture; proper `SameSite` configuration serves as an additional layer.

`HttpOnly` does not prevent XSS from issuing requests within the browser context. You still need output encoding, CSP, and protection against script injection.

### 9.2. CORS is not authentication

CORS is a browser policy controlling which JavaScript origins may read cross-origin responses. It does not authenticate the caller on the server side and does not stop `curl`, scripts, or server-to-server clients from calling the API.

The API must still verify credentials and authorization on every request. Do not treat an origin being in a CORS allowlist as proof of a valid user or application.

## 10. API gateway and backend enforcement

A gateway can centralize token validation, route-level scopes, rate limits, and telemetry. However, the gateway does not know all business rules or object-level permissions inside the backend.

A sound division of duties:
- Gateway: TLS, client authentication, token validation, coarse scopes, request size/rate limits, and routing.
- Backend: object-level authorization, tenant isolation, ownership, business state, and transaction policies.
- Data layer: tenant/resource constraints and access controls where needed.
- Identity/authorization service: issuer, token issuance, policies, and key lifecycle.

Do not check roles only at the gateway and let the backend trust any resource ID. An attacker can change an object ID in the request to access someone else's data (BOLA/IDOR).

### 10.1. Context propagation

If the gateway propagates user context to the backend:
- Authenticate the gateway via mTLS or workload identity.
- Strip corresponding headers from external requests.
- Build context from verified tokens.
- Scope context by service and audience.
- Protect the integrity of forwarded data.
- Backend verifies tenant, resource, and action.
- Keep correlation IDs separate from identity claims.

Do not allow the backend to accept identity context from arbitrary workloads on a private network. Network location is not proof of trust.

### 10.2. The gateway is not the only checkpoint

If an API has multiple entry paths, such as a public gateway, internal load balancer, message consumer, and admin endpoint, every path must enforce corresponding authentication/authorization. Disabling auth on an internal route because "only the gateway calls it" creates a bypass path if network rules change.

## 11. Tenant isolation and object-level authorization

In a multi-tenant SaaS, a token may carry tenant context or the API resolves the tenant from verified membership. Do not trust a client-supplied tenant ID without checking that the caller has membership and permissions in that tenant.

A request to read an invoice must verify:
- The principal is verified.
- The client/issuer is appropriate.
- The tenant is within the principal's scope.
- The invoice actually belongs to that tenant.
- The principal has permission to read the invoice.
- The invoice state permits the action.
- Purpose or workflow matches if the data is sensitive.

~~~text
allow =
    authenticated(principal)
    AND client_is_trusted(client)
    AND tenant_membership(principal, tenant)
    AND resource.tenant_id == tenant
    AND permission(principal, "invoice:read")
    AND business_policy_allows(resource)
~~~

Do not merely check that a token has scope `invoice:read` and return any invoice by ID. Scope is part of policy; object-level authorization is still required.

### 11.1. Least privilege

Issue the smallest scopes required by the API. Separate read, write, delete, export, and admin. For service-to-service calls, give each workload its own principal. For user tokens, avoid overly broad scopes simply to save the frontend from requesting additional tokens.

### 11.2. Delegation and confused deputy

A high-privilege backend can be tricked into accessing resources on behalf of an under-privileged caller. This is the confused deputy problem. APIs must explicitly track actor, subject, client, and delegation context, and verify the end user's permissions when an action is performed on their behalf.

Do not use a broad service token to elevate every user request into an action with full service privileges.

## 12. Request signing, nonces, and replay protection

Some APIs, webhooks, or partner protocols use HMAC/signatures to protect requests. Signatures must bind method, target URI, timestamp, nonce, and body digest according to an agreed profile.

Timestamps limit the freshness window but do not prevent replay within that window. You need a nonce/request ID and a replay cache with atomic consume-once semantics. Operations with side effects require a separate idempotency key.

Principles:
- Use TLS even when requests are signed.
- Sign the exact canonical representation.
- Verify the key belongs to the expected client.
- Check timestamps and clock skew.
- Consume the nonce before performing side effects.
- Retain replay records long enough.
- Handle retries idempotently.
- Rotate/revoke keys upon compromise.

Do not invent ambiguous custom canonicalization. Use an established standard or reviewed profile with test vectors for headers, URI, body, and encoding.

## 13. Webhooks and partner APIs

Webhooks are typically requests sent from external systems to your endpoint. The receiver must verify the sender and event integrity rather than trusting IP addresses or JSON bodies alone.

Controls may include:
- HMAC signature over raw body bytes and metadata per protocol.
- Signed timestamp to limit freshness.
- Event ID for deduplication.
- TLS and per-partner secrets.
- IP/network controls as an extra layer, not as sole proof.
- Rate limits, request size limits, and schema validation.
- Idempotent processing for retries.

A valid webhook signature proves only that the request was generated by a party holding the corresponding secret per design; it does not prove the business payload is valid or that the partner is authorized for every resource. The backend still needs to verify event type, tenant, resource, and state.

## 14. Error handling and information disclosure

Authentication endpoints can become oracles allowing attackers to probe accounts, token validity, issuers, or system state. Responses must give valid clients enough information to act without leaking unnecessary internal data.

Principles:
- Use consistent status codes and error formats.
- Never return stack traces, sensitive key IDs, or verifier internals.
- Do not distinguish nonexistent accounts from wrong passwords where that enables account enumeration.
- Never return tokens or credentials in error bodies.
- Include a correlation ID for internal support lookup.
- Log detailed reason codes in secure audit logs.
- Rate-limit login/token/introspection endpoints.
- Avoid obvious timing differences between existing and nonexistent account paths.

Do not obscure errors so much that legitimate clients cannot recover. You can provide a generic error code and safe actionable guidance such as signing in again, refreshing the token, or contacting support.

## 15. Logging, monitoring, and incident response

API authentication requires telemetry to detect token theft, credential stuffing, spoofed clients, and anomalous permissions.

What to log:
- Timestamp and endpoint.
- Protected principal/client/service reference.
- Issuer, audience, client ID, and required scope.
- Authentication method/context at an appropriate level.
- Authentication and authorization outcome.
- Reason code and correlation ID.
- Minimized resource/action reference.
- Source/device/network signals per policy.
- Token ID or keyed reference when correlation is needed.

Never log:
- Passwords, OTPs, TOTP seeds, or recovery codes.
- Client secrets, private keys, or HMAC secrets.
- Raw access tokens/refresh tokens/ID tokens.
- Session cookies or Authorization headers.
- Full sensitive request bodies.
- Certificate private key material.

When token compromise is suspected:
1. Identify the issuer, client, subject, audience, and token scope.
2. Identify which APIs/resources were called.
3. Revoke tokens/grants or disable clients/credentials where possible.
4. Revoke associated sessions as needed.
5. Rotate secrets/keys/certificates if compromised.
6. Inspect logs and side effects.
7. Narrow scopes/audiences and fix trust configurations.
8. Notify owners and affected users per policy.

## 16. Threat model for the API authentication boundary

| Threat | How it happens | Controls |
| --- | --- | --- |
| **Token theft** | Token leaked via logs, browser storage, or malware | TLS, secure storage, short lifetime, revocation, and sender constraints |
| **Token substitution** | Token from another API/client is used | Issuer, audience, token type, and client binding |
| **JWT validation bypass** | Decode-only, alg confusion, or untrusted keys | Standard library, algorithm allowlist, issuer-bound JWKS |
| **Header spoofing** | Caller sends X-User-Id/X-Role directly | Strip external headers and use signed/internal context |
| **BOLA/IDOR** | Changing resource ID to read another object | Object-level authorization in the backend |
| **CSRF** | Browser automatically sends cookies to API | CSRF token, SameSite, Origin/Fetch Metadata |
| **CORS confusion** | Treating allow-origin as authentication | Server-side credential validation |
| **Replay** | Request/token/signature is re-sent | Nonce, replay cache, sender constraint, and idempotency |
| **Confused deputy** | High-privilege service acts for an under-privileged caller | Delegation context and downstream authorization |
| **mTLS identity confusion** | Valid certificate mapped to wrong service | SAN/issuer mapping, trust domain, and scope |
| **API key leakage** | Key placed in frontend, URL, or repository | Secret manager, key rotation, and scope |
| **Tenant confusion** | Client alters tenant ID in request | Server-side membership and tenant binding |
| **Gateway bypass** | Backend called directly bypassing gateway | Network/service identity and backend validation |
| **Webhook forgery** | Attacker sends forged event | Signature, timestamp, event ID, and schema validation |
| **Enumeration** | Response reveals account/token state | Error normalization, timing review, and rate limits |
| **Credential stuffing** | Leaked credentials tested against API | Backoff, rate limits, MFA, and breached-password controls |

## 17. Example: Invoice reading API in a multi-tenant SaaS

A web application calls an API to read invoices. The user belongs to tenant A, and the API sits behind a gateway and a backend invoice-service.

Flow:
1. The user signs in via OIDC Authorization Code with PKCE.
2. The client receives an access token intended for the invoice API.
3. The browser sends the request over TLS.
4. The gateway verifies the token signature/profile, issuer, audience, expiry, and scope.
5. The gateway strips caller-supplied identity headers and constructs context from verified claims.
6. The backend authenticates the gateway connection and receives the trusted context.
7. Invoice-service resolves the principal using issuer + subject.
8. The service verifies the principal has membership in tenant A.
9. The service loads the invoice and verifies the invoice belongs to tenant A.
10. The service checks the `invoice:read` action and business policy.
11. The API returns only the fields the caller is permitted to view.
12. Audit records principal, tenant, resource, action, and outcome without logging the token.

~~~mermaid
sequenceDiagram
    participant U as Browser / User
    participant G as API Gateway
    participant ID as Identity Provider
    participant API as Invoice API
    participant DB as Invoice Store
    U->>ID: OIDC + PKCE login
    ID-->>U: Access token for invoice API
    U->>G: GET /invoices/123 + token
    G->>G: Verify signature, iss, aud, exp, scope
    G->>API: Request + trusted identity context
    API->>API: Resolve principal and tenant membership
    API->>DB: Load invoice 123
    DB-->>API: Invoice + tenant_id
    API->>API: Check object-level authorization
    API-->>U: Return permitted fields only
~~~

If the user changes the invoice ID to an invoice belonging to tenant B, the backend must deny access even though the access token is valid and carries the `invoice:read` scope. Authentication proves the principal; authorization checks the specific resource.

## 18. Testing the API authentication boundary

| Test case | Expected result |
| --- | --- |
| No credential on protected endpoint | 401 or appropriate challenge |
| Token with invalid signature | Rejected |
| Token from untrusted issuer | Rejected |
| Token audience is a different API | Rejected |
| ID token sent to resource API | Rejected per token profile |
| Token expired or before `nbf` | Rejected |
| Token missing scope | 403 or appropriate policy response |
| Valid token but user lacks object permission | Object-level denial |
| Caller sends spoofed X-User-Id/X-Role | Header stripped/ignored |
| Backend called directly | Trust boundary cannot be bypassed |
| Tenant A token accessing tenant B | Rejected |
| Revoked API key | Request rejected per state |
| Untrusted mTLS certificate | Handshake/authentication fails |
| Valid certificate with wrong principal mapping | Rejected |
| Cookie session missing CSRF proof | State-changing request rejected |
| Disallowed CORS origin | Browser cannot read response; API still enforces auth |
| Tampered HMAC timestamp | Signature verification fails |
| Replayed nonce | Duplicate request rejected |
| Replayed webhook event ID | Side effect not repeated |
| Token refresh after revocation | No unauthorized access granted |
| JWKS rotation | Valid new tokens verified; old keys handled per policy |
| Error response | No user existence, token, or stack trace disclosed |
| Log inspection | No secrets, cookies, or raw bearer tokens |

## 19. Review checklist

| Question | Sign of good design |
| --- | --- |
| Are callers clearly identified? | User, client, service, and delegated actor separated |
| Are trust boundaries mapped? | Client, gateway, backend, IdP, and data layer have clear responsibilities |
| Is authentication separated from authorization? | Valid token does not automatically grant access to every resource |
| Do credentials match client types? | Cookies, OAuth tokens, mTLS, keys, or signatures match threat model |
| Is the token profile verified? | Issuer, audience, expiry, signature, type, and scope checked |
| Can ID tokens be misused? | Resource server accepts only the access token profile |
| Are identity headers protected? | External headers stripped; internal context has integrity |
| Is gateway bypass prevented? | Backend trusts only authenticated gateways/services |
| Is tenant isolation enforced? | Membership and resource tenant verified |
| Is object-level authorization present? | Every resource/action checked in the backend |
| Do tokens/keys have a lifecycle? | Expiry, rotation, revocation, and monitoring |
| Do cookies have CSRF defense? | Secure, HttpOnly, SameSite, and anti-CSRF |
| Is CORS misunderstood? | CORS never replaces authentication |
| Does request signing have replay protection? | Timestamp, nonce, canonicalization, and cache |
| Is delegation clear? | Actor/subject and token exchange follow profile |
| Are webhooks verified? | Signature, event ID, timestamp, and idempotency |
| Is logging safe? | No raw credentials or tokens recorded |
| Are negative cases tested? | Wrong issuer/audience, spoofed headers, BOLA, replay, and bypass |

### Self-check scenarios

**Scenario 1:** A JWT has a valid signature. Can the API accept that token without checking the audience?

**Answer:** No. The token may have been issued for a different API. The resource server must verify its own audience along with issuer, lifetime, token profile, and other constraints.

**Scenario 2:** The client sends header `X-Role: admin`. The gateway verified a regular user's access token. Should the backend trust this header?

**Answer:** No. The gateway must strip headers sent by the client and construct identity context from verified claims. The backend trusts context only over an established trust channel.

**Scenario 3:** The API gateway already verified the token. Can the backend skip object-level authorization?

**Answer:** No. The gateway can verify identity and coarse-grained scopes, but the backend must check permissions on the specific resource, tenant, and action.

**Scenario 4:** An API uses a CORS allowlist limited to the official frontend. Can authentication be omitted because unknown browsers cannot read responses?

**Answer:** No. CORS is a browser policy; it does not stop `curl`, scripts, or server-to-server callers. The API must verify credentials on the server.

**Scenario 5:** mTLS authenticates order-service. Does that mean the request is permitted to delete every order?

**Answer:** No. mTLS authenticates the workload at the connection layer; the API must still check scope, resource, action, and business policies.

**Scenario 6:** An access token is leaked and has 30 minutes remaining. Is clearing the browser session cookie enough?

**Answer:** No. A leaked bearer token can be used independently of the cookie. You must revoke tokens/grants where possible, handle related sessions, and inspect API access.

**Scenario 7:** A service calls downstream using a Client Credentials token but adds a user ID in a header. Can the downstream service treat the request as that user's action?

**Answer:** No. A self-asserted header does not prove delegation. You need a proper delegated/token exchange flow preserving actor/subject and verified downstream.

## 20. Key takeaways

**The API authentication boundary defines what evidence an API trusts to identify a caller and where trust is transferred across components.** APIs must distinguish user, client, service, and delegated identities; verify credentials/tokens/certificates against the proper issuer, audience, lifetime, and profile; and keep authentication separate from authorization.

A gateway can validate tokens and enforce route-level policies, yet the backend must still verify tenant, resource, action, and business rules. Never trust self-asserted client headers, never treat CORS as authentication, never use ID tokens as access tokens, and never treat mTLS as authorization. Protect tokens and keys, enforce replay protection, CSRF defense, confused-deputy prevention, safe logging, and credential lifecycles to keep the trust boundary consistent from client to data layer.
