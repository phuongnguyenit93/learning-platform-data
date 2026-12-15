# End-to-End Identity Propagation Through an API Gateway

## 1. The Problem to Solve

A user request often travels through multiple components: a browser or mobile app, an API Gateway, business services, internal services, and sometimes asynchronous processing queues. Every component needs to know **who is requesting**, **which service is actually calling**, **which permissions were granted**, and **which trusted source provided that information**.

**End-to-end identity propagation** is how those facts are preserved and verified across every trust boundary. The goal is not necessarily forwarding the *exact same token* to every service. Rather, the goal is that each hop receives **identity proof that is intended for the right recipient, fit for purpose, currently valid, and verifiable**, sufficient to perform authorization, audit logging, and business traceability.

For example: user Alice logs in and requests to view order `42`. The Gateway forwards the request to Orders API. Orders API calls Inventory API to check stock. Inventory needs to distinguish:

- **Initiating subject**: Alice performing the order-viewing operation.
- **Direct caller**: Orders API requesting Inventory.
- **Effective authority**: Orders may be permitted to read inventory for order processing, yet Alice does not automatically have permission to call every internal API.
- **Authentication source**: this information must be verified via tokens, service authentication proofs, or trusted assertions; never read from a client-asserted header.

In token security, identity must be bound to the lifecycle of access tokens, audience, scope, issuer, claim validation, storage, revocation, and protection against token leakage/replay. Simply copying `X-User-Id` across layers without knowing who verified it exposes the system to identity spoofing, *confused deputy* attacks, and privilege escalation.

## 2. Distinguishing Identity Concepts Across a Request

The word `identity` easily causes confusion when systems use only a single `userId` field. In practice, separate these concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| **End user / subject** | User or subject on whose behalf the action is executed, if any. | `sub=user-alice` |
| **Client** | OAuth application that requested or received the token; not synonymous with the user. | `client_id=web-portal` |
| **Calling workload / actor** | Service directly executing or calling the next hop. | `orders-service` |
| **Issuer** | Party that issued the proof/token. | `iss=https://auth.example.test` |
| **Audience** | Intended resource/API permitted to accept the token. | `aud=api://orders` |
| **Authorization** | Scope, role, permission, and decision on accessing a specific resource. | `orders:read` + order ownership check |
| **Request correlation** | Identifier linking events in the same flow for diagnostics. | `traceparent`, `request-id` |

**A Trace ID is not an authentication identity**, and `sub` alone does not express permissions. A service token carries a service account as `sub`; a user-delegated token may represent both the user and an actor per Authorization Server (AS) policy. For audit logging, record both the **associated user** and the **executing workload** when business requirements demand it.

### 2.1. Three Common Execution Modes

1. **User delegation / on-behalf-of**: a service is permitted to call another API within the user's permission bounds, using a token issued for the target resource under a delegation agreement.
2. **Service identity**: a service uses client credentials or workload identity to call internal APIs. The backend may record the initiating user in verified audit metadata if needed, yet primary access permission belongs to the service.
3. **Uncontrolled impersonation**: a component may act as a user only when there is an explicit business need, policy, and approved audit trail. Never assume `sub=alice` can be constructed unilaterally by any service.

Do not collapse all three modes into a single `X-User-Id` string for making authorization decisions.

## 3. Typical Flow: From Client to Backend and Dependent Services

```mermaid
flowchart LR
    U[User / Browser] -->|OAuth 2.0 / OIDC Login| AS[Authorization Server]
    AS -->|Appropriate token| U
    U -->|Request + access token| G[API Gateway]
    G -->|Orders token or verified context| O[Orders API]
    O -->|Inventory-specific token or workload assertion| I[Inventory API]
    AS -.->|JWKS / introspection / token exchange| G
    AS -.->|JWKS / introspection| O
    AS -.->|JWKS / introspection| I
```

In this flow, **every arrow entering an API represents a trust boundary check**. The receiving component decides which issuers it trusts, which audiences it accepts, and which permissions suffice for the operation. Authentication at the Gateway is valuable, yet it does not automatically make all Gateway-forwarded data trustworthy for every backend.

A processing chain can preserve identity even when access tokens are **re-issued or downscoped** at each hop. Conversely, copying the exact same token across numerous services without checking audience or separating actors undermines accurate identity propagation.

## 4. Identity Flow at Each Hop

### Hop A — Login and Access Token Issuance

The client uses an OAuth 2.0/OIDC flow appropriate for its application type. The Authorization Server authenticates the user when necessary, identifies the client, approved permissions, and target resource, and issues an access token. **ID tokens** serve OIDC client authentication and typically have the client ID as `aud`; **never** use an ID token instead of an access token to call APIs.

Illustrative JWT access token intended for Orders API:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-alice",
  "aud": "api://orders",
  "client_id": "web-portal",
  "scope": "orders:read",
  "iat": 1795000000,
  "exp": 1795000600,
  "jti": "example-unique-token-id"
}
```

This is an **illustrative payload**, not a signed token. Claim formats and issuance rules depend on the AS/profile; never infer permissions merely from decoding the payload. JWT is a token format, whereas *access token*, *ID token*, and *refresh token* denote intended usage. Opaque access tokens can also represent identity metadata at the AS that backends check via introspection.

### Hop B — Gateway Verification and Routing

The Gateway typically enforces perimeter checks:

1. Determine the route and target API from normalized path/method using controlled configuration.
2. Authenticate the access token via the appropriate mechanism: JWT signature with trusted issuer/algorithm/keys, or opaque-token introspection; verify timestamps, token type, and status per policy.
3. Verify `aud` against the **target route/resource**, applicable `scope`/permissions, and constraints such as sender-constrained tokens.
4. Reject requests failing conditions. If passed, apply the designed identity propagation model: relay an eligible token, exchange the token, or emit a trusted internal assertion.
5. Forward only to allowed upstreams; strip all untrusted identity headers from external requests before adding verified internal headers.

A Gateway acting purely as a perimeter guard **does not have to appear in `aud`** for every token traversing it. If the real resource is Orders API, `aud=api://orders` can be appropriate. The Gateway must check audience per route rather than pinning one fixed audience across all backends and blindly relaying.

### Hop C — Orders API Independently Authenticates and Authorizes

Orders API must know which identity sources it accepts. With access tokens, the API verifies issuer, token signature/introspection, audience `api://orders`, expiration, and scope; it then checks permissions for **order 42**. `scope=orders:read` only grants permission to perform read-type operations; it does not prove Alice owns someone else's order.

If the backend receives only a Gateway-issued identity assertion, the API must verify the assertion and protect the call path appropriately (e.g., mTLS/workload identity, dedicated internal audience, short TTL, caller restrictions). The backend must never trust a header like `X-User-Id: user-admin` that a client can send directly.

### Hop D — Orders API Calls Inventory API

An access token meant for Orders API is **not automatically accepted** at Inventory API. If `aud=api://orders`, Inventory API must reject that token when presented as its own credential, even if the signature is valid and the token has not expired.

Two standard, well-modeled approaches:

- **Downstream delegation (delegation/token exchange)**: Orders is authorized by the AS to exchange the user's token for a new access token with `aud=api://inventory` and minimal scope, preserving subject/actor details per policy.
- **Service-to-service (workload/service identity)**: Orders obtains a token for Inventory using Orders' own identity, e.g., client credentials. If business logic needs to know about Alice, pass verified reference context for auditing; Inventory still authorizes the call based on the service token and its own policies.

Never arbitrarily alter `aud`, `sub`, or `scope` inside a JWT and sign it with a random service key, unless that service is explicitly designed as an issuer/authorization service trusted by the recipient.

## 5. Three Common Ways to Propagate Identity

| Approach | Data Flowing Between Hops | When Appropriate | Risks to Manage |
| --- | --- | --- | --- |
| **Relay original access token** | Same access token received from client | Target API is already the token's audience; architecture allows backend to receive it | Token spreading across services, wrong audience, replay if leaked |
| **Token exchange / on-behalf-of** | New access token issued by AS for target resource | Backend has a different audience; need user delegation, narrowed scope, or actor representation | Over-granting permissions; confusing subject and actor; AS lacks exchange support |
| **Trusted internal identity assertion** | Dedicated assertion or verified metadata, paired with workload authentication | Architecture centralizes edge auth or integrates backends not using end-user access tokens | Header spoofing, missing audience/TTL/binding, ambiguous verification lifecycle |

Two complementary tools serve distinct roles: OAuth 2.0 **Resource Indicators** (RFC 8707) let clients request tokens for a specific resource if the AS supports it; OAuth 2.0 **Token Exchange** (RFC 8693) lets an authorized party exchange a token for one suited to another resource per AS policy. Both enforce audience isolation and least privilege.

### 5.1. Targeted Access Token Relay

Suppose the Gateway receives a JWT issued by the AS for `api://orders`. The Gateway routes to Orders API, verifies the token, and may relay the exact token when policy permits. Orders API **independently verifies** the JWT and accepts only its own audience. Both Gateway and Orders share the same proof, yet each still checks its required conditions.

Do not relay the Orders token onward to Inventory simply because Inventory is a dependency of Orders. If an access token holds multiple audiences, each resource must still appear in the audience, check scopes, and accept the risks of multi-resource tokens; never issue multi-audience tokens by default merely for relay convenience.

### 5.2. Token Exchange with Explicit Actor and Subject

Illustrative token exchange flow:

```mermaid
sequenceDiagram
    participant U as Client
    participant G as Gateway
    participant O as Orders API
    participant AS as Authorization Server
    participant I as Inventory API
    U->>G: GET /orders/42 + token aud=orders
    G->>O: Forward access token aud=orders
    O->>O: Verify token, authorize order
    O->>AS: Request token exchange for Inventory audience
    AS->>AS: Verify exchange permission and delegation policy
    AS-->>O: New token aud=inventory, narrowed permissions
    O->>I: Call API with Inventory token
    I->>I: Verify issuer, audience, actor/scope, and permissions
    I-->>O: Result
    O-->>G: Order status
    G-->>U: Response
```

Example OAuth 2.0 Token Exchange request (parameters/client authentication determined by the AS):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials-redacted>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&subject_token=<orders-access-token>
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&requested_token_type=urn:ietf:params:oauth:token-type:access_token
&audience=api://inventory
&scope=inventory:read
```

The AS can issue a new access token expressing both user identity and actor, depending on the system's spec/profile. RFC 8693 defines the `act` claim to describe the actor in delegation contexts; **never assume token exchange always emits `act` or copies all original claims**. Backends must rely on actual AS configuration and policy, distinguishing:

- **Who is the delegated subject?**
- **Which workload is the executing actor?**
- **What actions is the actor permitted to perform on the target resource?**
- **Are there privilege-reduction conditions or limits on chained exchanges?**

Effective permissions can be constrained from multiple sides (user, client, workload, and resource). Never take the union of all permissions and treat it as allowed.

### 5.3. Internal Assertions: Source Identification and Recipient Binding

A system can use an **internal** JWT assertion issued by a trusted component, or mTLS plus verified metadata, when backends do not consume external access tokens. Internal assertions must have an explicit contract: issuer, audience, subject, actor/caller, permitted privileges if any, expiration, signing keys/protection mechanism, replay defense, and forwarding rules. Never call an `X-Authenticated-User` header trustworthy merely because it was set at the Gateway.

Example of an **illustrative internal assertion** (unsigned payload):

```json
{
  "iss": "https://identity-gateway.internal.example.test",
  "aud": "api://orders-internal",
  "sub": "user-alice",
  "act": {"sub": "gateway-workload"},
  "request_context": {
    "origin": "web-portal",
    "auth_time": 1795000000
  },
  "iat": 1795000001,
  "exp": 1795000061
}
```

In this example, `request_context` is a **custom claim**, while `act` carries actor semantics when used under an RFC 8693 contract. The backend must verify signature, issuer, `aud=api://orders-internal`, expiration, actor policy, and call-path trust; never treat the payload above directly as an OAuth access token or assume it is a built-in format emitted by a Gateway product.

## 6. Trust Boundaries and Preventing Identity Header Spoofing

A common attack is a client intentionally sending:

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <valid-user-access-token>
X-User-Id: super-admin
X-User-Roles: admin
X-Service-Name: billing-service
```

If the Gateway fails to strip external headers, the backend may mistake `X-User-Roles: admin` as the Gateway's authentication result. The fix is defining **a single party authorized to emit identity context** with a mechanism to prove its origin. The Gateway strips reserved internal header names from untrusted requests, authenticates the token, and then generates new assertions/headers per policy. Backends accept only authenticated sources rather than relying on the mere presence of a header.

Requests may bypass the Gateway via secondary ingresses, service meshes, private load balancers, or internal endpoints. Combine **network policies, service-to-service workload authentication, TLS/mTLS when appropriate, dedicated audiences, and verification at resource servers**. Headers like `X-Forwarded-For`, `X-Forwarded-User`, `X-Original-URI`, and similar fields must be processed against a trusted proxy list; they are not standalone proof of identity.

The **zero trust** principle here is that every hop must establish caller identity and permissions based on verifiable proof, even inside internal networks. Service accounts and end users are distinct principal types; never automatically escalate between user and service privileges.

## 7. Policy Design: Route, Audience, Actor, and Scope

A conceptual configuration can express intended recipients and permitted actions:

```yaml
# Pseudoconfig: describes policy, not syntax for a specific Gateway.
routes:
  - path: /orders/**
    methods: [GET]
    upstream: orders-service
    incomingAccessToken:
      trustedIssuer: https://auth.example.test
      audience: api://orders
      requiredScopes: [orders:read]
    identityPropagation:
      mode: relay

outboundCalls:
  - caller: orders-service
    target: inventory-service
    method: GET
    audience: api://inventory
    scopes: [inventory:read]
    identityPropagation:
      mode: token-exchange
      actor: orders-service
```

This policy is only a design blueprint. Real systems must carefully handle route rewriting, method normalization, path traversal/encoding, route precedence, tenant permissions, and business object checks. Never allow clients to select upstream URLs or audiences via arbitrary parameters.

Pseudocode at the resource server (Java to illustrate the flow, not a standalone copy-paste snippet):

```java
// Framework/security middleware has already validated JWT or introspection.
VerifiedPrincipal principal = tokenVerifier.verify(
    request.bearerToken(),
    "https://auth.example.test",
    "api://orders"
);

if (!principal.hasScope("orders:read")) {
    throw new ForbiddenException("Insufficient scope");
}

Order order = orderRepository.findById(orderId);
if (!authorization.canReadOrder(principal.subject(), order)) {
    throw new ForbiddenException("Order is not accessible");
}

audit.record(
    principal.subject(),       // verified user/subject
    principal.actor(),         // actor if provided by token contract
    "orders.read",
    orderId
);
```

`VerifiedPrincipal`, `tokenVerifier`, and `authorization` are **hypothetical types/components** illustrating validation prior to consuming claims. In Spring Security or other frameworks, configure the corresponding JWT/opaque token validator, ensure `aud` is verified, and only then map principals and permissions. Simply Base64URL-parsing, calling `JWT.decode()`, or reading a username from an HTTP header is not authentication.

## 8. Propagating Identity Across Asynchronous Flows, Queues, and Background Jobs

When Orders API publishes an `OrderPlaced` event to a queue, consumers may process it **after the user's access token has expired**. Do not stuff a user's access token or refresh token into the message payload for consumers to replay indefinitely.

An appropriate design usually includes:

1. The producer authenticates/authorizes the request and records **who initiated the action** as audit metadata under a verifiable contract.
2. The event carries an identifier, timestamp, event type, minimal business data, schema version, and appropriate source provenance.
3. The consumer authenticates message origin (producer permissions, broker ACLs, signatures if needed) and runs under its **own workload identity**. If the consumer truly must act on a user's behalf, use an explicitly designed delegation/persistent authorization mechanism and re-verify permissions at execution time if required by business rules.
4. Enforce replay protection/idempotency and restrict consumer privileges. Never treat `userId` inside a payload as a credential to call other APIs.

Example event metadata:

```json
{
  "eventId": "evt-00042",
  "eventType": "OrderPlaced",
  "orderId": "42",
  "initiatedBy": {
    "subject": "user-alice",
    "issuer": "https://auth.example.test"
  },
  "producer": "orders-service",
  "occurredAt": "2026-11-23T09:00:00Z"
}
```

`initiatedBy` is **audit-only** metadata confirmed by the producer at the time of the business action, **not proof allowing the consumer to impersonate Alice**. Processing rights must exist on the consumer under policy and business constraints, and permissions can be re-evaluated if state changes.

## 9. Token Lifecycle, Theft, and Replay Across Multi-Hop Chains

### 9.1. Token Expiration and Revocation

A token may be valid at the Gateway at `t0` yet expire before Orders calls Inventory at `t1`. Never skip `exp` checks just because the Gateway verified it earlier; a renewed/exchanged token at a later hop must still be valid at the moment that hop checks it. Token exchange can mint short-lived tokens for target APIs with narrowed scopes to reduce damage if exposed.

Offline JWT validation reduces AS queries, yet it does not equal **immediate revocation**. When near-real-time revocation is needed, design short-lived access tokens, introspection, or revocation/blocklist/session-management mechanisms fitting security requirements and operational cost. With opaque tokens, resource servers can introspect `active` under a cache policy; cache TTLs must be tightly controlled. **Refresh tokens** should remain at components authorized to refresh tokens (client/BFF/AS) rather than passing through every microservice.

### 9.2. Bearer Tokens vs. Sender-Constrained Tokens

A stolen bearer token can be replayed against **its valid audience** until it expires or is revoked; audience only limits where it works and does not stop replay at that exact API. Protect with TLS, short lifetimes, minimized privileges, restricted storage, zero token logging, and fewer hops handling the credential.

With **mTLS-bound access tokens** or **DPoP-bound access tokens**, recipients must also check proof of key possession. A DPoP proof binds HTTP method/URI and related fields, so a proof sent to the Gateway URL is not automatically valid for the backend URL. Where Gateway termination or proxying changes hops, implement a dedicated verification/handoff design; **never** forward a client-bound token/proof to another hop as an ordinary bearer token.

### 9.3. Confused Deputy Warnings

Inventory may trust Orders as a legitimate service, yet if Orders accepts unverified input and uses a broad service token to call Inventory, Orders becomes a *confused deputy*. Prevent this by having Orders check Alice's permissions before calling onward, forwarding only authorized actions/data, narrowing service token scopes, and having Inventory still check caller permissions and resource context. Holding a service privilege does not mean every forwarded request should succeed.

## 10. Verifiable Auditing and Observability

To trace a request end-to-end, combine three data categories without conflating them:

| Data Category | Purpose | Trusted Source |
| --- | --- | --- |
| **Security identity** | User subject, issuer, client, actor, audience, scope, token type | Verified token/assertion or trusted IAM system |
| **Business audit** | Who initiated, who approved, what action on which resource | Authorization decisions and business events from the owning service |
| **Distributed tracing** | Which services the request traversed, latency, and where errors occurred | Trace context/telemetry, often client-initiated so never used as credentials |

For example, logs may include `traceId`, `routeId`, `verifiedIssuer`, `subjectPseudonym`, `actorId`, `decision`, `resourceType`, and `outcome`. Never log raw `Authorization`, access tokens, refresh tokens, JWT payloads containing PII, DPoP proofs, or client secrets. For user identifiers, apply data minimization, audit viewing access controls, and appropriate retention periods.

A `traceparent` trace helps locate hops of a request, yet **does not prove** the request came from Alice. Allowing admin access when `traceId` matches a pattern or when a client supplies `X-Actor` is an authorization design flaw.

## 11. Decision Matrix for Common Scenarios

| Scenario | Correct Handling | What to Reject |
| --- | --- | --- |
| Gateway receives `aud=orders` access token, calls Orders | May relay after verification/policy; Orders checks `aud` and authorizes | Reusing that token for every backend |
| Orders needs to call Inventory using Alice's permissions | Request/exchange an Inventory token per delegation policy | Copying the `aud=orders` token or editing `sub/aud` |
| Orders calls Inventory for Orders' own internal task | Use service identity with least-privilege Orders permissions | Impersonating Alice merely because the request started with Alice |
| Client sends `X-User-Roles: admin` | Gateway strips untrusted headers; backend trusts verified assertions | Trusting client headers |
| Opaque token whose audience is not yet verified | Introspect / AS contract before accepting | Inferring audience from token string or scopes |
| Service processes queue hours later | Use workload identity, provenance audit, proper authz/idempotency | Storing and replaying expired user access tokens |
| DPoP/mTLS-bound token traverses Gateway | Design per-hop proof verification or valid token exchange | Relaying as an unbound bearer token |
| Token has matching scope, but user does not own resource | Return resource authorization error | Allowing access solely because scope passed |

### HTTP Error Codes to Distinguish

With Bearer Tokens (RFC 6750), missing/expired/invalid-signature/wrong-audience access tokens typically yield `401 Unauthorized` and an appropriate `WWW-Authenticate` (`invalid_token` when applicable). If the token is valid yet lacks scope or permissions, return `403 Forbidden` (`insufficient_scope` when applicable). Avoid returning raw tokens, keys, sensitive introspection bodies, or internal details in error responses.

## 12. Practice Checklist and Test Scenarios

When designing **end-to-end identity propagation**, walk through the chain:

1. Identify user, OAuth client, caller workload, and resource server **for every hop**; separate initiator from direct caller.
2. Specify issuer, audience, scope, resource permissions, and where each proof is verified.
3. Choose relay, exchange, or service token based on **target recipient and privilege type**; document policies clearly.
4. Strip spoofed headers at the perimeter; bind internal assertions to issuer, audience, TTL, caller origin, and verification method.
5. Design audit and trace correlation; ensure trace IDs never replace authentication.
6. Verify token expiration/revocation, sender-constrained tokens, asynchronous flows, and token protection across logs, caches, and messages.
7. Test Gateway bypass paths and cross-service failure cases.

Tests should cover both allow and deny outcomes:

| Test | Context | Expected Outcome |
| --- | --- | --- |
| T1 | Alice has `aud=orders` + `orders:read` token, accesses her own order | Token verified; request allowed if policy/resource permits |
| T2 | Token with `aud=billing` sent to Orders | Rejected even if signature/issuer are valid |
| T3 | Orders forwards `aud=orders` token to Inventory | Inventory rejects wrong audience |
| T4 | Orders exchanges for valid `aud=inventory` token with minimal scope | Inventory accepts at token layer if issuer/actor/claims valid, then authorizes |
| T5 | Alice has read scope yet accesses Bob's order | Rejected at resource authorization check |
| T6 | Client injects `X-User-Id: admin` | Has no effect on backend's verified principal |
| T7 | Direct backend access bypassing Gateway | Still protected by authn/authz or blocked by ingress policy |
| T8 | Expired JWT, opaque token `active=false`, or revoked token per policy | Rejected even if user metadata matches |
| T9 | DPoP/mTLS-bound token lacking valid proof at hop | Rejected |
| T10 | Queue event has `initiatedBy=Alice`, consumer lacks workload permission | Consumer cannot execute action merely via `initiatedBy` |
| T11 | Request carries valid trace ID but no credentials | Trace ID never used to infer identity |
| T12 | Service A sends header pretending to be Service B | Rejected by workload authentication or assertion verification |

In microservice architectures, also test **mid-chain failures**: if token exchange fails, Orders must return an appropriate error; never fall back to an overly privileged service token or relay a wrong-audience token just to keep going.

## 13. Conclusions and Reference Standards

**End-to-end identity does not mean an end-to-end token.** What must cross each hop is *verifiable identity semantics*: who the subject is, who the direct caller actor is, which API the token targets, which permissions the AS granted, and which service makes the final authorization decision. The gateway authenticates and enforces perimeter policies; every resource server needs trusted proof intended specifically for itself. Use relay when audience matches, token exchange when a new token is needed for a different resource, and service identity when execution authority belongs to the workload.

Further reading on foundational standards:

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, access tokens, and client credentials.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, clients, and user authentication claims.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `sub`, `aud`, `exp`, and standard claims.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): context-aware token validation and reducing token confusion risks.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): profile and validation requirements for JWT access tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): specifying resource/audience when requesting tokens.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging tokens, actors, and delegation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque tokens and `active` status.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer tokens in HTTP and error responses.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding tokens to keys and HTTP proofs.
