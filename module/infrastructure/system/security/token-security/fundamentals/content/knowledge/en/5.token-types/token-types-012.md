# Choosing token types by risk and verification requirements

## Learning objectives

After this lesson, you will be able to:

- Distinguish four decisions—**token purpose**, **token format**, **token possession proof mechanism**, and **token lifecycle**—before selecting a solution.
- Evaluate when to use self-verifiable JWTs, opaque tokens with introspection, or hybrid mechanisms to satisfy permission revocation requirements.
- Select access tokens, refresh tokens, and ID tokens for their proper roles in OAuth 2.0/OpenID Connect (OIDC), avoiding confusing token format with access rights.
- Quantify trade-offs across verification latency, availability, permission freshness, claims data leakage, and risks of token theft or replay.
- Formulate an issuance, verification, storage, revocation, and monitoring plan for a real-world scenario.

## 1. Choosing tokens is a trust-boundary design problem

In an authentication and authorization system, the question "Should we use JWT or opaque tokens?" is often asked too early. Before comparing formats, you must know **who the token is issued to, what it proves, where it is used, for how long, and which conditions the recipient must verify**.

For instance, the same user may:

1. Sign into an application using an OIDC flow, where the client receives an **ID token** to verify authentication info.
2. Receive an **access token** with audience set to Orders API to call APIs reading orders.
3. Receive a **refresh token** (if issued) to request new access tokens from the Authorization Server.
4. Perform a high-risk refund operation, where the Resource Server must **check current permissions, transaction status, and potentially require re-authentication** even though the access token has not expired.

The first three tokens **differ in purpose**; deciding between JWT or opaque tokens is a separate choice, usually concerning how the Resource Server verifies access tokens.

**Core principle:** A token with a valid signature or returning "active" from introspection is not enough to authorize every operation. Access decisions must combine token verification with scope, audience, policies, and resource state.

## 2. Four selection axes to evaluate independently

| Design axis | Common options | Questions to answer |
| --- | --- | --- |
| **Purpose** | Access token, refresh token, ID token (OIDC). | Is the token sent to a Resource Server, token endpoint, or client? |
| **Format and lookup method** | Signed JWT, opaque/reference token, profile-supported formats. | Does the Resource Server verify locally or query the Authorization Server? |
| **Usage mechanism** | Bearer or sender-constrained (DPoP/mTLS when supported). | Can someone who copies the token use it without a key/certificate? |
| **Lifecycle and revocation** | Short lifetime, introspection, revocation lists, rotation, session state, and dynamic permissions. | How quickly must permission changes or account locks take effect? |

You cannot pit **JWT** against **refresh token**, because one term denotes format while the other denotes purpose. Access tokens can be JWT or opaque; refresh tokens are typically state-managed by the AS and can be opaque; OIDC ID tokens are normally JWTs per protocol rules.

Similarly, **JWT is not inherently bearer**, and **opaque tokens are not inherently sender-constrained**. Anti-copying/anti-replay mechanisms must be designed and verified separately.

## 3. Profiling risks before choosing a format

Evaluate at least six dimensions of the use case:

| Risk / requirement dimension | Assessment questions | Resulting design implications |
| --- | --- | --- |
| **Data sensitivity** | Does the token open access to public info, orders, medical records, or payments? | Sensitive data demands tighter permissions, dynamic checks, and stricter monitoring. |
| **Damage upon abuse** | Read-only data, modifying permissions, approving transactions, or transferring funds? | Irreversible actions may require step-up, extra approvals, and duplicate-execution protection. |
| **Max acceptable stale-permission window** | After locking an account, how long at most may old tokens keep working? | Near-real-time requirements usually need online status checks or revocation synchronization. |
| **Connectivity** | Can the Resource Server query the AS on every request? | Local JWT verification reduces network dependency at the cost of accepting status-freshness limits. |
| **Client environment** | Confidential backend, SPA, mobile, IoT device, or third-party app? | Token storage, client authentication, rotation, and key binding change accordingly. |
| **API count and org boundaries** | Single API, multiple audiences, multi-tenant, or multiple trust domains? | Requires verifying issuer, audience, scope, and tenant policies; avoid forwarding tokens to wrong targets. |

Document outcomes as **verifiable requirements**, rather than vague labels like "high security":

~~~text
Example: Refund approval API
- Accept only access tokens intended for refunds-api.
- Locked accounts must be blocked from new requests within defined operational limits.
- Every operation requires current approval rights on the right tenant and transaction.
- Exposed tokens must be revocable per incident procedures.
- Requests must prevent duplicate execution and log access decisions.
~~~

Operational bounds must be defined by the organization. No single token lifetime or token type satisfies every risk level by itself.

## 4. JWT access tokens: local verification, understanding data limits

With **signed** JWT access tokens, the Resource Server typically verifies the signature and claims using the issuer's trusted keys, avoiding calling the AS to check token status on every request.

Illustrative payload:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1730000000,
  "nbf": 1730000000,
  "exp": 1730000900,
  "jti": "example-7d2"
}
~~~

This is a dummy payload only, **not a complete JWT**. `exp` is 900 seconds (15 minutes) after `iat`; the example does not prescribe a default lifetime.

### When are JWTs advantageous?

- APIs need to verify high request volumes with low latency.
- Multiple Resource Servers can manage trusted issuers/public keys under a unified contract.
- It is acceptable for tokens to reflect claims from **issuance time**, within a defined lifetime limit.
- Connectivity to the AS may be intermittent, yet APIs have the data and policies needed to decide on valid tokens.
- Tokens carry minimal info, avoiding exposing sensitive data if clients or intermediaries inspect payloads.

### What trade-offs do JWTs carry?

**Signatures do not update permissions.** If a user loses a role at 10:02 while a JWT was issued at 10:00 and expires at 10:15, an API performing only offline JWT verification may remain unaware of the 10:02 revocation.

**Signed JWTs are normally unencrypted.** JWS payloads can usually be decoded and read, even though they cannot be altered while preserving a valid signature. Never store passwords, secrets, sensitive data, or full user profiles in claims. When content confidentiality is required, avoid putting sensitive data in tokens or use a standardized encryption mechanism; "base64url" alone is not encryption.

**Keys and algorithms belong to the trust boundary.** You need issuer-matched verification keys, an algorithm allowlist, key rotation workflows, and safe JWKS caching. Never accept algorithms dictated by the token header; never use keys fetched from untrusted token-supplied URLs.

**More claims mean higher staleness and blast radius.** Embedding every role, permission, and tenant into a JWT can tempt APIs to skip checking current policies. Embed only claims with clear verification contracts that remain valid across the token's lifecycle.

## 5. Opaque access tokens: checking status via a trusted server

An **opaque token** is a value the Resource Server does not interpret directly as a JWT under the active token contract. Typically the AS stores or resolves the token into status and attributes; the Resource Server uses **introspection** (RFC 7662) or another trusted lookup mechanism.

Example token received by client:

~~~text
access_token = "opaque_example_K4s9..."  // dummy value
~~~

The Resource Server can call the introspection endpoint after authenticating per AS requirements. Illustrative response:

~~~json
{
  "active": true,
  "client_id": "dashboard-client",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1730000900
}
~~~

An **`active: true`** response reports the token's status per the AS **at introspection time**; it does not assert the user has rights on every order. The API must still enforce audience, scope, tenant, and policies.

### When are opaque tokens advantageous?

- The organization wants centralized token control, supporting early revocation and token state updates.
- Resource Servers can securely query the AS/introspection service with acceptable latency and availability.
- Clients do not need to read token payloads and the organization wants to minimize info embedded directly in access tokens.
- Policies require limiting the ability of out-of-scope systems to read internal claims.

### Trade-offs to quantify

- **Every introspection** incurs network cost, potential overload, and dependency on AS availability.
- If **caching `active` results**, revocations may be observed late during cache TTL, plus propagation delays across systems.
- If not caching, load capacity, endpoint protection, access limits, and AS-outage error policies are mandatory.
- If the Resource Server falls back to stale entries when the AS is unreachable, document the risk and conditions clearly; for sensitive actions, reject whenever required status cannot be verified.
- **Opaque does not prevent theft**: a copied opaque bearer value remains usable until rejected.

**Selection conclusion:** JWT makes sense when local checks are needed and revocation latency can be managed; opaque makes sense when centralized state lookups are preferred and service dependencies are acceptable. Both require resource-level authorization checks.

## 6. Comparing JWT and opaque token verification requirements

| Criterion | Signed JWT, offline verification | Opaque token, introspection |
| --- | --- | --- |
| Origin verification | Trusted signature, key, issuer, and algorithms. | Trusted introspection channel/endpoint, RS authentication, AS-returned status. |
| Validity checks | `exp`, `nbf`, audience, token type, and configured bindings. | `active`, `exp` when present, audience, scope, and contract attributes. |
| Per-request AS dependency | Typically none if keys are cached and no other online state is required. | Yes if uncached; reduced with caching in exchange for potentially stale state. |
| Reflecting early revocation | Needs blacklist/denylist, session/policy lookup, or another mechanism; not inherent to signature. | Reflects AS state when introspection is fresh enough and AS recorded the revocation. |
| Data potentially exposed in token | JWS payload is usually readable. | Client normally sees only a reference string; AS-side data still needs protection. |
| Resource-level permissions | Still requires policy/owner/tenant evaluation when appropriate. | Still requires policy/owner/tenant evaluation when appropriate. |
| Primary risks | Stale claims, improper key handling, accepting wrong audience or token type. | Network dependency, stale cache, introspection misconfig, copied tokens. |

In practice, **hybrid approaches** work well: short-lived signed JWTs verified offline plus a current-permission query for critical actions; or opaque tokens with very short introspection caches and cache invalidation on revocation. "JWT" and "opaque" do not dictate completely separate architectures.

## 7. Decision framework by revocation capability and availability

Two requirements often pull in opposite directions: **enforcing the latest permissions** and **keeping APIs working when the AS is unavailable**.

**Revocation latency** is framed by asking: after a change at the source of truth, what is the maximum time before a request using stale info is rejected?

With offline-only JWT verification lacking denylists or policy checks, acceptance of old tokens can last up to **the token's remaining lifetime**, plus allowed clock skew. If a JWT was issued right before permissions were withdrawn, that approaches the entire access token TTL.

With opaque token introspection, revocation visibility depends on at least:

1. Time for the AS to record and reflect the revocation status.
2. Introspection cache TTL (if used) at the Resource Server/gateway.
3. Propagation latency of events, replication, or other caches across infrastructure.
4. Error-handling policy when status queries fail.

Never promise "instant revocation" if active-status caches exist or authorization data replicates slowly.

~~~mermaid
flowchart TD
    A["Goal: Resource Server needs access token"] --> B{"Must reflect revocation/new permissions almost immediately?"}
    B -->|Yes| C{"Reliable online status/permission service available?"}
    C -->|Yes| D["Opaque + sufficiently fresh introspection or JWT + dynamic status check"]
    C -->|No| E["Redesign SLO, status infra, or restrict operations when status cannot be checked"]
    B -->|No, explicit TTL acceptable| F{"Need offline verification/very low latency?"}
    F -->|Yes| G["Short-lived signed JWT, check issuer/audience/scope, check resource permissions"]
    F -->|No| H["Compare JWT and opaque on performance, ops, privacy, and scale"]
    D --> I["Add storage protection, revocation, anti-copying controls per risk"]
    G --> I
    H --> I
    E --> I
~~~

The diagram is an **architectural selection guide**, not a mandatory standard rule. For low-risk read-only endpoints, accepting a bounded revocation lag can be sensible; for money-transfer or account-locking endpoints, prioritize live status verification and transaction controls.

## 8. Bearer or sender-constrained tokens?

Choosing JWT/opaque **does not solve token copying on its own**. Most OAuth access tokens operate as bearer credentials: anyone holding the token string can try using it unless additional bindings exist.

Measures to evaluate together:

| Measure | What risk does it reduce? | Limitation |
| --- | --- | --- |
| TLS, no tokens in URLs, log redaction | Reduces leaks in transit and observability systems. | Does not stop tokens from being taken from compromised clients/devices. |
| Short-lived access tokens | Narrows the abuse window of a copied token. | Does not stop use before expiration without revocation. |
| Narrow scope and audience | Limits which APIs and actions a leaked token can reach. | Does not prevent impersonation within granted boundaries. |
| **DPoP** | Binds token to client key and per-request proof. | Requires proof checks, anti-replay, and key protection; compromised devices remain dangerous. |
| **mTLS-bound tokens** | Binds token to client certificate/key. | Environment-dependent; certificate and TLS channel management carry cost. |
| Introspection/denylists | Enables early intervention before expiry. | Depends on state, caching, and propagation speed. |
| Transaction idempotency/nonces | Prevents duplicate execution of business operations. | Distinct from proof/token anti-replay; must be designed at the app layer. |

With **DPoP** (RFC 9449), the Resource Server must verify the proof against request method and URI, timing, jti/nonce per policy, public key, and access token binding. Seeing a DPoP header alone is insufficient. With **mTLS** (RFC 8705), the Resource Server must verify certificate binding against the token per the exact profile.

If a client cannot protect its keys, sender-constraining still mitigates certain attack classes yet **does not turn a compromised device into a trustworthy one**.

**Decision point:** With third-party clients, distributed devices, or sensitive privileges, weigh the benefits of DPoP/mTLS against implementation feasibility; never call a bearer token "safe" merely because it is a validly signed JWT.

## 9. Access, refresh, and ID tokens: pick the right purpose first

### Access tokens for calling APIs

A Resource Server accepts only the access token types and profiles it is configured to support. Minimum conditions usually include:

- Trusted issuer, verifying signature or introspection per format.
- Unexpired token, valid start time, unrevoked if the system requires status checks.
- Audience matching the **exact Resource Server**; avoid using tokens issued for other services.
- Granted scopes matching the endpoint, via exact value matching.
- Current authorization for the specific subject and resource, including tenant, ownership, and transaction state.
- If sender-constrained: verify the corresponding proof/key.

### Refresh tokens for requesting new access tokens

Clients send refresh tokens to the **Authorization Server**, never to business APIs. Issuing refresh tokens depends on client type, grant, and session policy. For public clients, follow refresh token protection requirements in OAuth 2.0 Security Best Current Practice (RFC 9700), commonly using **refresh token rotation or sender-constraining**.

Refresh tokens can outlive access tokens and thus require secure storage, lifetimes, client binding, revocation capability, and reuse controls. When refresh token rotation is active, valid exchanges return a new refresh token and invalidate the old one; anomalous reuse of an old token signals potential copying.

### ID tokens for clients handling OIDC authentication info

ID tokens in OIDC are issued **to the relying party/client** to convey info about the authentication event. They are not API access tokens and must not be accepted by Resource Servers merely for containing **`sub`**, **`email`**, or **`roles`**.

If a transaction needs recent authentication, the client/app can apply OIDC re-authentication mechanisms and policies, such as requesting **`max_age`** or inspecting **`auth_time`** where appropriate. A newly refreshed access token does not prove the user just completed MFA.

## 10. Storage by environment and trust boundary

| Client / environment | Typically appropriate approach | Things to avoid |
| --- | --- | --- |
| **Backend confidential client** | Store refresh tokens/secrets server-side in a secret store or restricted zone; authenticate client at AS. | Putting tokens in logs, unprotected backups, or secrets in source code. |
| **Web with Backend-for-Frontend (BFF)** | Keep sensitive tokens on backend; browser maintains session via secure cookies. | Mistaking `HttpOnly` cookies for immunity to CSRF/XSS; skipping `Secure`, `SameSite`, CSRF checks. |
| **Pure browser SPA** | Minimize lifetime and permissions; assess whether refresh tokens are needed, apply rotation/sender constraints if issued. | Treating `localStorage` as an XSS-proof vault; storing long-lived refresh tokens unchecked. |
| **Mobile app** | Use Keychain/Keystore or equivalent secure storage; bind tokens/keys when appropriate. | Writing tokens to crash logs, clipboards, or easily extracted backups. |
| **Service-to-service** | Client credentials with narrow-audience/scope access tokens, mTLS when appropriate; usually no user-session refresh tokens needed. | Using one broad token across all microservices. |
| **Edge/IoT device** | Consider signed JWTs for local offline verification; short lifetimes and device/key management. | Assuming offline verification reflects the latest revocation status. |

Regardless of choice, keep tokens out of URLs and logs; use TLS, manage sessions, rotate/revoke as appropriate, and monitor anomalous usage.

If an application works offline, **displaying local data** and **permission to call server APIs** are separate concerns: a client decoding a JWT offline cannot replace Resource Server token checks when syncing or submitting actions to the server.

## 11. Configuration examples by scenario

The choices below are **conditional illustrative options**, not mandatory standards for every organization.

| Scenario | Risk / operational profile | Options to consider | Non-negotiable checks |
| --- | --- | --- | --- |
| **Internal business read API** | High load, fairly stable permissions; tolerates short-TTL revocation lag. | Short-lived signed JWT access token. | Signature, issuer, aud, exp/nbf, scope, tenant, and record-level policy. |
| **Refund approval API** | High impact, permission changes must take effect quickly. | Opaque + sufficiently fresh introspection, or JWT + online status/policy checks; optionally add step-up. | Current approval rights, transaction state, duplicate prevention, revocation, and audit. |
| **Multiple internal microservices** | High traffic, clear service boundaries, machine-to-machine clients. | JWT or opaque access tokens per SLA; narrow audience, mTLS if fitting. | Reject wrong-audience tokens; never arbitrarily forward privileged tokens across services. |
| **User mobile app** | Tokens risk extraction from devices; needs persistent sessions. | Short-lived AT; protected refresh token with rotation/sender constraint; AT format agreed by AS–API. | Secure storage, session/revocation management, scope/aud checks, reuse detection. |
| **Multi-tenant SaaS app** | Risk of cross-org access, tenant-scoped roles. | Either JWT or opaque works; crucial piece is tenant authorization at the API. | Derive resource tenant from trusted server data; never infer global roles from contextless claims. |
| **Gateway/edge verifying with limited AS link** | Offline validation prioritized; revocation state may lag. | Signed JWT with trusted keys, suitable TTL, and key-rotation workflow. | Issuer, aud, time, scope, and policies capping operations when fresh status is missing. |

Sometimes the right answer is **no user token needed**: fully public endpoints may not require access tokens. Conversely, a high-impact request may require extra approval, re-authentication, and transaction controls even after a token passes full verification.

## 12. Concrete example: a company running three APIs

Suppose a company operates:

- **Catalog API** reading public product data.
- **Orders API** reading/updating orders per tenant.
- **Payments API** creating refunds, requiring current approval permission checks and duplicate-execution protection.

The employee app uses Authorization Code + PKCE. The Authorization Server issues separate access tokens per audience, or performs token issuance matching each API's contract.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant O as Orders API
    participant P as Payments API
    participant POL as Current permission source

    C->>AS: Request token with proper audience/scope
    AS-->>C: Access token intended for orders-api
    C->>O: GET /orders/123 with Orders token
    O->>O: Verify token and scope
    O->>POL: Check tenant and read permission
    POL-->>O: Allow / deny
    O-->>C: Result

    C->>P: POST /refunds with Orders token
    P-->>C: Reject due to wrong audience

    C->>AS: Request token for payments-api per granted rights
    AS-->>C: Access token for Payments (if granted)
    C->>P: POST /refunds with Payments token
    P->>P: Verify token and required status
    P->>POL: Check approval permission, tenant, transaction
    POL-->>P: Current policy result
    P-->>C: Result or rejection
~~~

In this design:

- Public Catalog API may need no bearer token.
- Orders API can use short-lived JWT access tokens to cut verification overhead; it must still check tenant and order permissions.
- Payments API may prioritize introspection or online session/permission checks plus duplicate-transaction protection. **Opaque tokens do not replace policy checks.**
- Clients must not send ID tokens instead of access tokens to any API.
- Refresh tokens go only to the AS to request new ATs when still permitted. If revoked, clients cannot self-"extend" by editing `exp` inside a JWT.

## 13. A decision algorithm for design documents

To align engineering teams, write a short architecture record with these steps:

1. **Define principal and purpose.** Does the token represent a user, service, or client? Is the action read, write, approve, or merely establishing a session? Who is the exact recipient?
2. **Choose the right functional token.** Resource Servers require access tokens; token endpoints process refresh tokens; OIDC clients process ID tokens.
3. **Define permission boundaries.** What are each API's audience, scopes, resource-level permissions, and tenant rules? Is sender-constraining needed?
4. **Set measurable revocation requirements.** After an account lock or permission revocation, how long at most may stale tokens or operations remain accepted? Who owns ensuring that latency?
5. **Choose verification form.** Offline JWT if revocation, privacy, and latency requirements are met; opaque/introspection or hybrid state checks if freshness is required.
6. **Design lifecycle.** Access token expiry, refresh token issuance conditions, expiration/inactivity timeouts, rotation, revocation, session and key management.
7. **Specify failure behavior.** If JWKS fails to load, introspection times out, policy store errors, or cache expires, do you fail closed or allow per risk tier?
8. **Define monitoring/testing.** Test wrong audience, scope, issuer, token type, expiration, stale roles, replay, concurrent refreshes, account locks, and revocation.

API conditions can be expressed in the pseudocode below. This is a **verification blueprint**, not production security library code:

~~~text
function authorize(request, resource):
    access = extractAccessToken(request)

    tokenContext = validateByConfiguredProfile(
        access,
        trustedIssuer = service.issuer,
        expectedAudience = service.audience,
        expectedTokenUse = "access",
        allowedAlgorithmsOrIntrospection = service.validationProfile
    )
    if tokenContext.invalid:
        return DENY_401

    if senderConstraintRequired:
        require validateSenderProof(request, tokenContext)

    require tokenContext.isWithinValidityWindow
    require exactScopeMatch(tokenContext.scopes, requiredScope(resource.action))

    if requiresFreshStatus(resource.action):
        require checkCurrentTokenOrSessionState(tokenContext)

    require accountAndTenantAreActive(tokenContext.subject, resource.tenant)
    require currentPolicyAllows(
        subject = tokenContext.subject,
        client = tokenContext.client,
        action = resource.action,
        resource = resource
    )

    return ALLOW
~~~

Here, **`validateByConfiguredProfile`** accepts only the profile configured by the server. Never infer trusted format or algorithms from caller-supplied contents. If a mandatory status/policy query cannot complete, sensitive actions should fail closed per defined policy.

## 14. Controlling errors and testing the design decision

After choosing token types, prove the model holds when initial assumptions break.

| Test | Expectation |
| --- | --- |
| Send validly signed token with **`aud=other-api`**. | API rejects because the token is not intended for it. |
| Use ID token as Bearer for Resource Server. | Reject for wrong token type/purpose. |
| Unexpired JWT while account was just locked. | Follows designed revocation SLA and policy layer; does not equate signature with active rights. |
| Revoked opaque token while introspection cache stays active. | Measure actual propagation time; tune TTL/invalidation to meet requirements. |
| Issuer rotates JWT keys. | Accept valid tokens under proper keys during transition; reject invalid tokens. |
| Bearer token copied from logs. | Leak monitoring and revocation controls execute; avoid logging tokens in the first place. |
| DPoP-bound token sent without proof or with invalid proof. | Reject and verify key/method/URI bindings. |
| Two requests use same refresh token under rotation. | Client synchronizes single refresh; AS detects/rejects reuse per policy. |
| API loses connectivity to AS/policy store. | Explicit risk-based behavior; never silently fail open. |
| Client holds read scope only while user has manager role. | API rejects write action even though role looks sufficient. |
| User with tenant A role requests tenant B data. | API rejects unless explicit rights exist in tenant B. |

Tests should measure **actual revocation latency**, beyond simple pass/fail. An approach labeled "short-lived tokens" with generous TTLs and large clock skew can still violate operational requirements.

## 15. Misconceptions that skew selection

**"JWT is always safer than opaque because it is signed."** Signatures protect integrity and origin when verified properly; opaque tokens can be verified via a trusted AS and simplify state management. Both models carry distinct risks.

**"Opaque always revokes instantaneously."** Introspection only reflects data currently held by the AS and caching layers. Replication lag, caches, and network errors determine when the Resource Server actually observes revocation.

**"JWTs cannot be revoked."** Offline-verified JWTs lack built-in revocation polling, yet systems can add denylists, session/policy state, or short TTLs; each carries its own cost.

**"Bearer tokens with short `exp` don't need leak prevention."** While still valid, a copied token remains usable. Storage, transport, logs, and sender constraints still matter.

**"All APIs in the same company can share one token."** Tokens need exact audience and scope; sharing broad tokens increases blast radius if one component is compromised.

**"Refresh tokens fix revoked permissions."** Refresh tokens only permit requesting new tokens when the AS accepts; circulating access tokens still need separate revocation and authorization rules.

**"A JWT containing `roles` means authorization is done."** Roles/permissions in claims can be stale, wrong-tenant, or missing business conditions. Resource Servers must check resource-level permissions when policy requires.

## 16. Self-assessment exercises

Choose an initial approach and state the **conditions** under which it fits.

**Scenario A.** A system only reads internal statistical reports at thousands of requests/second, with rare permission changes; the organization tolerates a known revocation lag. The API must stay available during brief AS outages.

**Hint:** Signed JWT access tokens with narrow audience and short SLA-aligned lifetime are a solid candidate to evaluate. Still verify scopes and required permissions/resources; omit sensitive data from claims.

**Scenario B.** A refund API requires fast employee permission lockouts, per-transaction approval verification, and zero duplicate executions.

**Hint:** Choose opaque + sufficiently fresh introspection, or JWT + online status/policy checks; add re-authentication if policy demands and per-transaction idempotency. No token format fulfills every requirement on its own.

**Scenario C.** A mobile app must maintain multi-day sessions, users can lose devices, and API permissions are scoped per customer.

**Hint:** Short-lived access tokens, refresh tokens protected with secure storage and rotation/sender-constraining per config, device/session revocation, narrow scope/audience, and current per-customer permissions. Access token format depends on API and AS needs.

**Scenario D.** An edge gateway validates tokens in a remote region with unstable connectivity to the AS; meanwhile, the org requires account lockouts to take effect within seconds.

**Hint:** Conflicting requirements. Pure offline JWTs with long TTLs struggle to guarantee multi-second revocation; you need a state sync channel, local policy store with propagation guarantees, or restricted functionality while disconnected. Clarify SLA commitments before finalizing token design.

## Conclusion

Token selection begins with **operation risk and verification requirements**, before format. **Access tokens** for Resource Servers, **refresh tokens** for Authorization Servers, and **ID tokens** for OIDC clients serve different functions. For access tokens, **JWT** fits when local verification is needed and state-lag bounds are manageable; **opaque tokens with introspection** fit when centralized state control is needed and trusted lookup infrastructure exists. Both may still require policy checks at access time.

A sound decision explicitly documents **issuer, audience, scope, claims, lifetime, revocation, sender constraints, storage, and dependency-failure behavior**. Above all, measure how long the system continues accepting stale rights after a token is revoked or an account changes state. Those exact trust boundaries and practical limits determine whether a token design fits.

### References

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
