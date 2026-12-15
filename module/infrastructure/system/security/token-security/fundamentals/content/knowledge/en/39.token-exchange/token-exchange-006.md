# Token Exchange Between Microservices

> **Chapter:** Token exchange  
> **Module:** SECURITY_TOKEN_SECURITY_FUNDAMENTALS  
> **Context:** Trust models and secure token lifecycles; JWT, opaque token, access token, refresh token; issuance, claims/scope/audience validation, storage, revocation, and preventing stolen or replayed tokens in OAuth 2.0/OIDC.

## Learning objectives

After this lesson, learners can:

1. Explain **OAuth 2.0 Token Exchange** and why a microservice needs to exchange tokens when calling a downstream service.
2. Distinguish **subject token**, **actor token**, **requested token type**, and the token issued by the Authorization Server.
3. Describe the difference between **delegation** (acting on behalf of a subject) and **impersonation** (acting as a subject under an authorized policy).
4. Design tokens with **audience/resource** and **scope** tailored to the target service, avoiding forwarding an overly broad bearer token.
5. Build multi-microservice call chains with client authentication, token verification, and authorization enforced at each service.
6. Identify risks of token substitution, confused deputy, token replay, trust federation, and context-mismatched token exchange caching.

## 1. What is token exchange?

**Token exchange** is the process by which a client submits an existing token to an Authorization Server to request a different token suited to the next usage context. In OAuth 2.0, the mechanism standardized in **RFC 8693 — OAuth 2.0 Token Exchange** defines an extension grant type allowing a client to request a token swap—for example, exchanging a user's access token for an access token with an audience and permissions suited to an internal API.

Consider this flow:

- A user logs into an application and receives an access token intended for the **Orders API**.
- **Orders Service** handles the request and needs to call **Inventory Service** to check stock.
- The initial access token is intended only for the Orders API. Orders Service should not forward that bearer token unchanged to the Inventory API by default.
- Orders Service submits the current token to the Authorization Server, authenticates itself, and requests a new token dedicated to the Inventory API with the required scope.
- The Authorization Server checks the subject, caller, and authorization policy, and issues a new token if valid.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User / Client
    participant O as Orders Service
    participant AS as Authorization Server
    participant I as Inventory Service

    U->>O: Request + access token for Orders API
    Note over O: Verify incoming token<br/>and order access rights
    O->>AS: Token exchange: subject token + client authentication<br/>audience=inventory-api, scope=inventory.read
    AS->>AS: Validate token, caller, and policy
    AS-->>O: New access token for Inventory API
    O->>I: Request + new token
    I->>I: Verify issuer, audience, scope, expiry
    I-->>O: Inventory result
    O-->>U: Response
~~~

The new token represents access rights granted by the Authorization Server according to policy. It can preserve the user subject, additionally express the service acting on the user's behalf, narrow the scope, and restrict the audience to the exact resource server.

**Token exchange is not a client-side token string manipulation.** It is a security decision made by the Authorization Server: verifying the input token, authenticating the client requesting the exchange, evaluating permissions, and issuing a new credential.

## 2. Components of Token Exchange

RFC 8693 defines the following key parameters:

| Component | Meaning | Example |
|---|---|---|
| **subject_token** | Token representing the subject to whom access rights are tied | Access token of user-123 |
| **subject_token_type** | Token type of `subject_token` | urn:ietf:params:oauth:token-type:access_token |
| **actor_token** | Token representing the actor acting on behalf of the subject, if present | Token of orders-service |
| **actor_token_type** | Token type of the actor token | urn:ietf:params:oauth:token-type:access_token |
| **grant_type** | Grant type used for token exchange | urn:ietf:params:oauth:grant-type:token-exchange |
| **requested_token_type** | Token type the client wishes to have issued | urn:ietf:params:oauth:token-type:access_token |
| **audience** | Identifier of the resource server expected to receive the token | inventory-api |
| **resource** | URI identifying the target resource per Resource Indicators | https://inventory.internal.example/ |
| **scope** | Permissions the client requests for the new token | inventory.read |

Token type identifiers are protocol-meaningful URIs, not URLs to visit in a browser. RFC 8693 defines common token types such as access token, refresh token, ID token, JWT, and SAML assertion. Support for each token type depends on the Authorization Server and system policy.

### Subject and actor

- **Subject** is the principal whose permissions are being represented, e.g., a logged-in user.
- **Actor** is the client/service performing the action on behalf of the subject, e.g., Orders Service calling Inventory Service.
- **Issued token** is the new token issued by the Authorization Server for the target context.

In a JWT, the **sub** claim typically represents the subject. The **act** claim can represent the current actor. Claim structure and identity mapping must be agreed upon by the Authorization Server and resource servers. Never infer the actor solely from a client name sent in an HTTP header.

Illustrative claims of an issued token:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "inventory-api",
  "scope": "inventory.read",
  "act": {
    "sub": "orders-service"
  },
  "exp": 1893456000,
  "jti": "issued-token-id"
}
~~~

This is an illustrative payload, not a usable token. An actual JWT must carry a valid signature; the resource server must also check issuer, audience, timestamps, algorithm, scope, and other policies.

## 3. Delegation and impersonation

These two concepts directly shape how services interpret exchanged tokens.

### Delegation — acting on behalf of a subject

In delegation, the user remains the **subject**, while the service is the **actor** executing an authorized action. For example:

- Alice asks Orders Service to view order details.
- Orders Service needs to call Inventory Service to read stock status.
- The new token represents Alice as the subject, Orders Service as the actor, and grants only `inventory.read`.

Inventory Service can log both the user and the calling service for auditability.

### Impersonation — acting as a subject under policy

In impersonation, a client is permitted to act under the identity of another subject according to an explicit Authorization Server policy. This is a sensitive privilege that can obscure the ability to distinguish the actor if the system lacks adequate audit trails.

Never treat impersonation as the default behavior of every token exchange. Grant it only when there is a clear business requirement, restricting actor, subject, audience, scope, and lifetime. Auditing must capture who performed the action and on whose behalf they acted.

| Criterion | Delegation | Impersonation |
|---|---|---|
| Principal | Subject remains explicitly represented | Caller may be represented as the subject per system semantics |
| Actor | Can be explicitly represented via `act` | Requires explicit auditing of the original caller even if downstream APIs see the impersonated identity |
| Permissions | Delegated permissions, typically bounded by subject and actor | Impersonation privilege requiring special policy and strict controls |
| Risk | Service abusing delegated permissions | Obscuring actor identity, privilege escalation, or user spoofing |
| Controls | Limit actor, resource, scope, and lifetime | Actor/subject allowlist, immutable audit, approvals, and dedicated policies |

Exact naming and semantics must be consistently defined between the Authorization Server and APIs. Do not glance at a `sub` claim and conclude whether a token uses delegation or impersonation; you must understand the issuance contract.

## 4. Why do microservices need token exchange?

Suppose an architecture has the following components:

~~~mermaid
flowchart LR
    C["Web / Mobile Client"] --> G["API Gateway"]
    G --> O["Orders Service"]
    O --> I["Inventory Service"]
    O --> P["Payment Service"]
    I --> W["Warehouse Service"]
    AS["Authorization Server"] -.-> G
    AS -.-> O
    AS -.-> I
    AS -.-> P
    AS -.-> W
~~~

If a client's token issued for the Gateway or Orders API is forwarded unchanged across every service, problems arise:

1. **Audience mismatch:** Inventory Service receives a token intended only for the Orders API. A token with a mismatched audience must be rejected.
2. **Overly broad permissions:** The initial token has `orders.read`, `orders.write`, and `payments.initiate`; Inventory Service only needs `inventory.read`.
3. **Difficult actor attribution:** Downstream logs cannot tell which user made the request and which service actually placed the call.
4. **Poor incident isolation:** A token leaked at one service can be reused across many resources if its audience/scope is too broad.
5. **Unclear trust boundaries:** Downstream services might inadvertently accept tokens issued by an unauthorized issuer or client.

Token exchange enables issuing new tokens tailored to **target usage** and **call context**. It is a tool for building least privilege, not a reason to skip client authentication or authorization at the target service.

### When is exchange unnecessary?

You do not necessarily need to exchange tokens for every call. If the architecture uses access tokens whose audience and scope are already scoped to the right resource, or if service-to-service calls appropriately use dedicated client credentials for the business case, exchange may not be needed.

The decision depends on whether downstream needs user context or only workload identity. Choose the simplest approach that preserves trust boundaries and least privilege.

## 5. Token exchange process per RFC 8693

A typical flow includes:

1. The client (e.g., Orders Service) authenticates with the Authorization Server using a registered mechanism, such as `client_secret_basic`, `private_key_jwt`, or mTLS.
2. The client submits `subject_token` and `subject_token_type`; it may submit `actor_token` and `actor_token_type` if policy requires a separate actor token.
3. The client requests the token type, audience/resource, and scope needed for downstream.
4. The Authorization Server verifies the input token: signature or introspection, issuer, lifetime, audience, and status.
5. The Authorization Server verifies the client, trust relationship between issuer and client, exchange permission, actor/subject, and target resource policy.
6. The Authorization Server issues a new token or denies the request.
7. The client calls the target API with the new token; the target API independently validates the token and authorizes access.

~~~mermaid
sequenceDiagram
    autonumber
    participant O as Orders Service
    participant AS as Authorization Server
    participant I as Inventory API

    O->>AS: POST /token<br/>grant_type=token-exchange<br/>subject_token + subject_token_type<br/>audience + scope
    Note over O,AS: Client authentication over TLS<br/>via registered method
    AS->>AS: Validate subject token
    AS->>AS: Authenticate client + evaluate exchange policy
    alt Policy allows
        AS-->>O: New access_token + issued_token_type + expires_in
        O->>I: GET /inventory/items/42<br/>Authorization: Bearer exchanged token
        I->>I: Validate token + audience + scope
        I-->>O: Inventory response
    else Not permitted
        AS-->>O: OAuth error
    end
~~~

### Input tokens must be verified

If `subject_token` is a JWT:

- Accept only trusted issuers; verify the signature using keys bound to that issuer.
- Check `iss`, `aud`, `exp`, `nbf` (if present), allowed algorithms, and access-token-specific requirements.
- Check token type and purpose; never treat an OIDC ID token as an API access token.
- Check scope, subject, tenant, status, and policy permitting exchange.
- If the token contains `act` or `may_act`, process them according to agreed semantics and policy.

If `subject_token` is an opaque token, the Authorization Server needs a reliable status/metadata verification mechanism, such as internal introspection. Never attempt to decode an opaque string and guess claims.

**Never ignore the input token's audience merely because you are exchanging it.** The Authorization Server must verify that the token is genuinely eligible for exchange in this context and that the current client has permission to perform the swap.

## 6. HTTP request and response examples

Token exchange uses the token endpoint published by the Authorization Server. The request body is form URL-encoded. Client authentication follows the OAuth client configuration, such as HTTP Basic, mTLS, or `private_key_jwt`; do not arbitrarily place client secrets in the body if the registered method does not require it.

### 6.1. Basic request

Example of Orders Service exchanging an incoming access token for a token targeted at Inventory API:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.internal.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&subject_token=<incoming-user-access-token>
&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&audience=inventory-api
&scope=inventory.read
~~~

In this example:

- `subject_token` is the existing access token representing the subject.
- `audience=inventory-api` requests a new token for Inventory API.
- `scope=inventory.read` restricts the required permission.
- `Authorization: Basic ...` merely illustrates client authentication; use the registered method and protect the connection with TLS.
- `requested_token_type` specifies the desired token type. The Authorization Server may reject unsupported types.

### 6.2. Request with actor token

If policy requires separate proof of the actor, the request may include:

~~~text
actor_token=<orders-service-actor-token>
actor_token_type=urn:ietf:params:oauth:token-type:access_token
~~~

The actor token must be verified and bound to the calling client. Never let a client declare an arbitrary service name in the body and treat it as the actor identity. Client identity must be proven via client authentication and/or a trusted actor token.

### 6.3. Illustrative response

~~~json
{
  "access_token": "<new-access-token>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.read"
}
~~~

The client must honor `issued_token_type`, `token_type`, `expires_in`, and `scope` per the Authorization Server's contract. Never assume the new token is always a JWT; it may be an opaque token. If it is opaque, Inventory API may need introspection to inspect metadata.

### 6.4. Calling Inventory API

~~~http
GET /inventory/items/42 HTTP/1.1
Host: inventory.internal.example
Authorization: Bearer <new-access-token>
~~~

Inventory API validates the new token against its own policy, including issuer, audience, lifetime, scope, status, and permission to access item 42. Do not skip authorization at Inventory API merely because Orders Service succeeded in exchanging the token.

## 7. Audience, resource, and scope: bounding tokens to the right target

### Audience

**audience (`aud`)** indicates which resource server is intended to receive the token. A token with `aud=orders-api` must not be accepted by Inventory API merely because both sit on the same internal network.

During exchange, a client can request `audience` or `resource` depending on the Authorization Server and deployment profile. The system must map them to registered resource servers and never issue tokens for arbitrary caller-supplied URIs.

**Resource Indicators for OAuth 2.0 (RFC 8707)** defines the `resource` parameter to specify the target resource. It is a related concept, but you should not assume `resource` and `audience` are always identical fields; follow the exact Authorization Server profile.

### Scope

**scope** describes granted permissions, for example:

- `inventory.read`: read inventory.
- `inventory.reserve`: reserve stock.
- `payments.create`: create a payment request.
- `orders.cancel`: cancel an order.

A client requesting a scope does not oblige the Authorization Server to grant it. The server may grant less, reject, or require additional conditions.

A sound principle is **downscoping**: the new token has narrower permissions than the input token. For instance, the input token has `orders.read orders.write inventory.read payments.create`, while Orders Service requests only `inventory.read` for Inventory API.

~~~mermaid
flowchart TD
    A["Input token<br/>aud=orders-api<br/>scope=orders.read orders.write<br/>inventory.read payments.create"] --> E["Token Exchange Policy"]
    E --> B["Output token<br/>aud=inventory-api<br/>scope=inventory.read"]
    B --> I["Inventory API<br/>accepts only inventory.read"]
~~~

New permissions should never exceed what the subject is permitted to delegate or what the actor is permitted to execute. Policy can combine subject permissions, actor permissions, client registration, resource, tenant, operation type, and session state.

## 8. Distinguishing token exchange from similar mechanisms

| Mechanism | Purpose | Resulting token/credential |
|---|---|---|
| **Token forwarding** | Forward the current token to another service | Still the same token; audience and scope unchanged |
| **Token exchange (RFC 8693)** | Exchange current token for a new token per subject/actor/resource/policy | New token issued by the Authorization Server |
| **Client Credentials Grant** | Service authenticates itself to request a token | Token typically represents the client/service; has no user subject by default |
| **Refresh token grant** | Use a refresh token to get a new access token | New access token within the same authorization grant per policy |
| **Token introspection (RFC 7662)** | Query token status and metadata | Does not issue a new token |
| **OIDC ID token** | Convey login authentication info to an OIDC client | Not an access token for resource APIs |
| **mTLS / workload identity** | Authenticate peer or workload at the connection layer | Does not itself issue access tokens or define API permissions |

### Token forwarding

Simple forwarding may fit when the token was issued upfront for the downstream resource or shares a clearly designed audience. However, forwarding a token with the wrong audience is a security flaw and easily grants overly broad permissions.

### Client credentials

If Orders Service only needs to read inventory data as itself without retaining user context, it can use client credentials to obtain an `orders-service` token for `inventory-api`. If business logic needs to know the operation is performed on Alice's behalf, token exchange can express subject Alice together with actor Orders Service per policy.

### Refresh token

A refresh token is used at the token endpoint to obtain a new access token under the original grant. Token exchange uses an existing token as input to issue a token in a different subject/actor/resource context. The two grant types are not interchangeable.

## 9. Token exchange across a chain of microservices

Suppose:

API Gateway → Orders Service → Inventory Service → Warehouse Service

Each subsequent call must clearly define subject, actor, audience, and scope.

~~~mermaid
flowchart LR
    U["User Alice"] --> G["API Gateway"]
    G -->|"Token A<br/>aud=orders-api"| O["Orders Service"]
    O -->|"Exchange A → B<br/>aud=inventory-api"| I["Inventory Service"]
    I -->|"Exchange B → C<br/>aud=warehouse-api"| W["Warehouse Service"]
    AS["Authorization Server"] -.-> O
    AS -.-> I
~~~

Example:

| Hop | Subject | Actor | Audience | Scope |
|---|---|---|---|---|
| Gateway → Orders | Alice | Gateway or client per policy | orders-api | orders.read |
| Orders → Inventory | Alice | orders-service | inventory-api | inventory.read |
| Inventory → Warehouse | Alice | inventory-service | warehouse-api | warehouse.stock.read |

When each service exchanges tokens further, the Authorization Server must evaluate the actor chain and policy. The output token can record the current actor; if the system needs to retain prior actor history, appropriate representation and auditing must be designed. Never assume every issuer preserves the full actor chain in the same format.

### Avoiding confused deputy

**Confused deputy** occurs when a highly privileged service is tricked into using its privileges for an insufficiently authorized caller. For example, Orders Service might be able to request a `payments.refund` token for any order, whereas user Alice is only allowed to view her own orders.

To prevent this:

- Verify the subject token and the subject's permissions before exchange.
- Bind the actor to the authenticated client; never trust a caller-declared actor name.
- Authorization Server allows Orders Service to exchange only for permitted resources/scopes.
- Preserve subject and actor details so downstream can enforce policy.
- Resource servers enforce object-level authorization (owner, tenant, status), not just scope.
- Never allow clients to self-escalate scopes or swap audience for arbitrary URIs.

## 10. Client authentication and trust boundaries

Token exchange does not bypass **client authentication**. The Authorization Server needs to know exactly which service is requesting the exchange. Methods usable per registration include:

- **client_secret_basic:** client sends client ID and secret via HTTP Basic over TLS; secrets must be protected and properly rotated.
- **private_key_jwt:** client signs an assertion with a private key, and the Authorization Server verifies the registered public key.
- **mTLS client authentication:** client proves possession of the private key for a registered certificate.
- Other methods supported by the Authorization Server and permitted by policy.

Beyond client authentication, the Authorization Server must verify the trust relationship of the `subject_token` issuer. If a token was issued by another IdP, explicit federation configuration and issuer mapping are required; never accept a token from an arbitrary issuer merely because its signature validates under a shared CA.

### Trust boundary example

~~~mermaid
flowchart TD
    A["Orders Service<br/>authenticated client identity"] --> T["Token Endpoint"]
    S["Subject token<br/>registered issuer"] --> T
    P["Exchange policy<br/>actor + subject + resource + scope"] --> T
    T -->|Allowed| N["New token<br/>audience=inventory-api"]
    T -->|Denied| D["OAuth error"]
    N --> I["Inventory API<br/>independently verifies token"]
~~~

If the token endpoint is called by an unauthorized service, even with a valid subject token, the server can still reject. Even if Orders Service has exchange permission, it must not be free to exchange tokens for every resource and every scope.

## 11. JWT and opaque tokens after token exchange

Token exchange does not require the output token to be a JWT. Choosing JWT or opaque token belongs to the Authorization Server and resource server architecture.

| Characteristic | JWT access token | Opaque access token |
|---|---|---|
| Data | Base64URL-encoded and signed claims | Reference string that does not self-expose claims |
| Verification | Resource server verifies signature and claims | Resource server calls introspection or a trusted lookup mechanism |
| Actor/subject info | Can be expressed via `sub`, `act`, and other claims | Can be returned from introspection |
| Revocation | Offline validation may keep accepting until `exp` without additional mechanisms | Can check active status, depending on cache and server |
| Caching | Must manage keys/JWKS and token lifetime | Must manage introspection results and revocation lag |
| Risks | Claims with wrong audience or weak key validation | Insecure introspection, stale cache, or exposed token endpoint |

With JWTs, the resource server must verify signature, issuer, audience, timestamps, algorithm, and policy. Never merely decode the payload and trust `sub`, `scope`, or `act`.

With opaque tokens, the resource server or gateway needs a protected introspection endpoint, usually authenticating the resource server. Introspection results may include `active`, `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, and other metadata depending on the Authorization Server.

## 12. Verification and authorization at the target service

Inventory Service must not assume Orders Service already checked everything. It needs to:

1. Verify the token was issued by a trusted issuer.
2. Verify `aud` contains Inventory API itself or its defined identifier.
3. Check `exp`, `nbf`, system time, and token profile requirements.
4. Check scope `inventory.read` for read operations.
5. Read subject and actor per the agreed contract; determine which actions the calling service is allowed to perform.
6. Check tenant, owner, item status, and business conditions.
7. Audit the action with trace ID, subject, actor, and resource ID; never log raw tokens.

### 401 and 403

- **401 Unauthorized:** token missing, malformed, expired, invalid issuer/audience, or unacceptable token.
- **403 Forbidden:** token valid, but missing scope/permission or actor/subject is not permitted to access the resource.

Exact HTTP statuses depend on API policy, but a request must never succeed simply because the calling service succeeded in token exchange.

## 13. Caching token exchanges properly

Token exchange can add load to the Authorization Server. Clients often cache output tokens while valid, but the cache key must include sufficient security context.

Cache key components may include:

- Authenticated client/actor identity.
- Subject identity and required authorization context.
- Target audience/resource.
- Actually granted scope.
- Requested token type.
- Tenant or policy context if it affects authorization decisions.
- Credential or policy version when invalidation is needed.

**Never cache solely by audience** if different users or actors can receive different tokens. If Alice's token is cached and served to Bob, the service may inadvertently lend Alice's privileges to Bob.

### TTL and invalidation

- Cache lifetime must not exceed `expires_in` or `exp`; deduct margin for clock skew and downstream call latency.
- Never store access tokens in public caches, shared logs, or systems without ACLs.
- When a subject session is revoked or policy changes, define how to invalidate token exchange caches.
- For opaque tokens, account for introspection status and cache TTL.
- Upon receiving `401` due to an expired or revoked token, re-exchange only per policy; never retry infinitely.
- Avoid stampedes when concurrent requests exchange the same token; use single-flight keyed by the cache key.

## 14. Security risks and mitigations

| Risk | Description | Control |
|---|---|---|
| **Token substitution** | Using a wrong token type or wrong issuer as the subject token | Check token type, issuer, audience, signature/status |
| **Audience confusion** | Token intended for API A is used at API B | Dedicated per-resource audience, strict downstream checks |
| **Scope escalation** | Caller requests permissions exceeding delegated rights | Downscoping, policy combining subject + actor + resource |
| **Confused deputy** | Privileged service tricked into acting for an unauthorized subject | Check subject, actor, and object-level authorization |
| **Actor spoofing** | Caller self-declares `orders-service` in headers/body | Client authentication and trusted actor tokens |
| **Token replay** | Stolen bearer token is replayed | TLS, short token TTL, sender-constrained tokens, mTLS/DPoP when suitable |
| **Token leakage** | Token appears in logs, traces, URLs, or exceptions | Redaction, secret handling, restrict read access |
| **Issuer confusion** | Accepting tokens from an unfederated issuer | Issuer allowlist, key mapping, and trust policy |
| **Cross-user cache** | One subject's token served to another subject | Cache key includes subject/actor/context |
| **Exchange endpoint abuse** | Client uses token endpoint to request tokens for unrelated resources | Rate limiting, client allowlist, resource/scope policy, audit |
| **Overly long token lifetime** | Token exchange issues new tokens with excessive lifetimes | Short TTL, bounded by input token and policy |
| **Refresh token misuse** | Arbitrarily using refresh tokens as subject tokens or sending them to APIs | Restrict token types and grants; refresh tokens only at token endpoint |

### Mitigating replay

A bearer token can be used by whoever holds it. To reduce risk:

- Send tokens only over TLS; never place them in URLs or query strings.
- Use short-lived access tokens with narrow audiences.
- Consider **mTLS certificate-bound access tokens** or **DPoP** when supported by resource servers and clients.
- Protect private keys, certificates, and token caches.
- Never write tokens into logs, traces, metric labels, exceptions, or crash reports.
- Use `jti`/replay detection if supported by the token profile and policy, though never assume `jti` alone prevents replay.

Token exchange does not automatically turn a bearer token into a sender-constrained token. Binding a token to a certificate/key requires explicit issuance and binding verification mechanisms.

## 15. Example command to test the token endpoint

You can use `curl` to test the flow in a development environment. The example below uses placeholders; never place real tokens or secrets into shell history, tickets, or shared logs.

~~~bash
curl --fail-with-body --silent --show-error \
  --request POST "https://auth.internal.example/oauth2/token" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --user "<client-id>:<client-secret>" \
  --data-urlencode "grant_type=urn:ietf:params:oauth:grant-type:token-exchange" \
  --data-urlencode "subject_token=<incoming-access-token>" \
  --data-urlencode "subject_token_type=urn:ietf:params:oauth:token-type:access_token" \
  --data-urlencode "requested_token_type=urn:ietf:params:oauth:token-type:access_token" \
  --data-urlencode "audience=inventory-api" \
  --data-urlencode "scope=inventory.read"
~~~

This command illustrates client authentication via HTTP Basic using `--user`; use it only if the client is registered for `client_secret_basic`. In production, prefer credential injection from a secret manager and mechanisms that avoid exposing secrets in command history or process listings. Never use `--insecure` to bypass TLS certificate verification.

### Testing negative cases

| Test | Expected result |
|---|---|
| Expired subject token | Authorization Server rejects exchange |
| Subject token wrong issuer/signature | Rejected |
| Subject token audience not allowed in exchange | Rejected per policy |
| Client lacks exchange permission | Client rejected |
| Actor token invalid or mismatches client | Rejected |
| Requested scope exceeds subject/actor permissions | Narrower scope granted or rejected |
| Audience not in resource allowlist | Rejected |
| Output token sent to wrong-audience API | Resource server returns 401 |
| Token has right audience but lacks scope | Resource server returns 403 |
| Using subject A's token in subject B's request | Must not cross over; cache and policy must isolate |
| Using ID token as access token when unsupported | Rejected |
| Token replayed from a client lacking key/cert | Rejected when sender-constrained policy is enabled |

## 16. Scenarios and analysis

### Scenario A — Orders Service forwards the token unchanged to Inventory API

Alice's token has `aud=orders-api`. Orders Service sends that token to Inventory API. Inventory API checks the audience and returns 401.

**Analysis:** This is the correct outcome. Orders Service needs to exchange the token for audience `inventory-api` if policy permits, or use a workload token if Alice's context is not needed. Do not modify Inventory API to accept all audiences.

### Scenario B — Orders Service exchanges a token with overly broad scope

Orders Service requests `inventory.read inventory.write warehouse.admin`, whereas the business operation only needs to read stock. The Authorization Server grants all scopes because policy lacks restrictions.

**Analysis:** The exchange policy is allowing escalation. You must downscope, constrain scopes per actor/resource and subject permissions, and the resource server must still check actual operations.

### Scenario C — Inventory API does not know who the user is

Orders Service obtains a token representing only itself via client credentials. Inventory API sees `sub=orders-service` and does not know Alice was the original subject.

**Analysis:** This may be a valid design if business logic only needs to trust Orders Service. If auditing or authorization by Alice is required, use token exchange with delegation context and an appropriate subject/actor contract. Never add `X-User-Id` yourself to replace a verified subject token.

### Scenario D — Token exchange cache mixes up two users

The cache is keyed by `audience + scope`. Alice and Bob both request `inventory.read`; Bob's request retrieves the token exchanged for Alice from the cache.

**Analysis:** The cache key lacks subject/actor context. Isolate caches by identity and policy context; if a safe key cannot be determined, never share tokens across subjects.

### Scenario E — Spoofed actor token

A client sends a self-created `actor_token` or declares `orders-service` in the request. The Authorization Server fails to verify the actor token and still issues a new token.

**Analysis:** The server is trusting self-asserted input. You must authenticate the client, verify the actor token, and bind the actor to client registration/policy. A service name in a header is not proof of identity.

## 17. Pre-production design checklist

- Does the Authorization Server support RFC 8693? Which subject/actor token types are supported?
- Which clients are allowed to exchange? Is the client authentication method strong enough?
- Is the subject token's issuer in the trust configuration?
- Does the input token have the right type, right audience, and remaining validity?
- Are subject and actor consistently represented in the output token and audit logs?
- Is resource/audience restricted to registered APIs?
- How is scope downscoped per subject permissions, actor permissions, and business needs?
- Is the output token JWT or opaque? How does the resource server verify signatures or run introspection?
- Do token lifetime, revocation, caching, and retries meet security requirements?
- Are sender-constrained tokens used if bearer token replay must be mitigated?
- Do downstream services independently verify tokens and check object-level authorization?
- Have tokens/secrets been scrubbed from logs, traces, metrics, and exceptions?
- Do negative tests cover wrong issuer, wrong audience, missing scope, spoofed actor, expired tokens, and cross-user caching?

## 18. Summary

**Token exchange** lets a microservice use an existing token as input to ask an Authorization Server for a new token tailored to a target service and authorization context. In OAuth 2.0, RFC 8693 standardizes this grant type with parameters such as `subject_token`, `subject_token_type`, `actor_token`, `requested_token_type`, `audience`, and `scope`.

When designing microservice call chains, distinguish **subject** (represented principal) and **actor** (executing service), understand delegation vs. impersonation, restrict audience/resource, downscope permissions, and authenticate clients. Every resource server must still independently check issuer, audience, lifetime, scope, and authorization on specific resources.

Token exchange helps reduce forwarding overly broad bearer tokens, but is only secure when the Authorization Server enforces strict policies, tokens are protected, caches are isolated by subject/actor, and output tokens are verified at the target service. A new token is valid only within the trust boundaries and permissions granted by the system.
