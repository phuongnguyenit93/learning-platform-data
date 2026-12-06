# Audience Management

When a client receives an **access token** from an Authorization Server (AS), the question is not only "what is this token permitted to do?" but also **"at which API is this token permitted to be used?"**. The concept of **audience** answers the second question. It restricts the set of Resource Servers (RSs) an access token targets, thereby reducing the risk that a token valid for service A is reused at service B.

In systems using **opaque access tokens**, clients and Resource Servers cannot read audience information from the token string themselves. The Authorization Server is responsible for determining and storing that binding when issuing the token; the Resource Server receives trustworthy information via **introspection** or an authoritative state-lookup mechanism. With **JWT access tokens**, audience is typically the signature-protected `aud` claim, yet verifying the signature is only part of the check: the Resource Server must still match the exact audience.

This lesson focuses on **how the Authorization Server manages audience**: defining target resources, accepting requests, evaluating issuance policies, issuing tokens, reflecting audience in introspection, handling multiple APIs, and maintaining access boundaries when tokens are refreshed or revoked.

## 1. What is audience and why must it be managed?

Audience is the **identifier of one or more recipients for which a token is intended**. In the OAuth 2.0 context, an access token's audience usually represents the Resource Server or API that the client will call.

Suppose there are two services:

- **Orders API:** `https://api.orders.example`
- **Billing API:** `https://api.billing.example`

A token issued for Orders API must be rejected by Billing API, **even if the token has not expired and contains a scope whose name resembles a Billing API permission**.

### 1.1. Distinguishing audience, scope, subject, and client

| Concept | Primary question | Example |
| --- | --- | --- |
| **Audience (`aud`)** | At which API is the token used? | `https://api.orders.example` |
| **Scope (`scope`)** | Which types of operations is the client granted? | `orders.read` |
| **Subject (`sub`)** | Which entity does the token represent per AS semantics? | `user-42` |
| **Client (`client_id`)** | Which application was issued the token? | `sales-dashboard` |
| **Issuer (`iss`)** | Which system is responsible for issuance? | `https://auth.example` |
| **Expiration (`exp`)** | Until what timestamp is the token valid? | Unix timestamp in seconds |

These concepts **cannot replace one another**. A token with scope `orders.read` is not necessarily meant for Orders API; a scope name is merely a string under the AS contract. Conversely, having the right Orders API audience is not enough to execute `DELETE /orders` if the token only has `orders.read`.

A rule at the Resource Server can be expressed as follows:

```text
allow(request, token) =
    token_is_valid
    AND token_audience_matches_this_resource_server
    AND token_has_required_scope
    AND subject_or_client_can_access_requested_object
    AND current_business_policy_allows_action
```

**The Authorization Server controls audience at token issuance; the Resource Server enforces audience verification upon receiving requests.** Omitting either side can let the architecture accept tokens outside their intended destination.

### 1.2. Audience does not have to be the external API call URL

An audience identifier is typically a stable URI, e.g., `https://api.orders.example`, yet it can be a **registered logical identifier** different from the actual hostname of each instance:

```text
Public gateway: https://api.example/v1/orders
Service nội bộ: https://orders.svc.cluster.local
Audience logic: https://api.orders.example
```

Do not infer audience from hostnames or paths using arbitrary rules. The Gateway, Resource Server, and Authorization Server must **agree on the exact identifier value**. Systems may use custom URIs per policy, provided they maintain unambiguous matching and prevent confusion across services.

## 2. Responsibilities of the Authorization Server regarding audience

The AS is the **source of access permission issuance**. In an opaque access token model, a complete design typically includes the following responsibilities:

1. **Identify Resource Servers** supported by the system, including audience URIs, registration status, and owning entities.
2. **Allow or deny clients requesting audiences** based on client registration, OAuth flow, tenant, and policies.
3. **Bind scopes to target resources**, avoiding issuing meaningless or excessive scopes at the requested Resource Server.
4. **Enforce permissions of the Resource Owner**, administrators, or organizational policies at issuance; user consent does not override administrative constraints.
5. **Issue access tokens for approved audiences**, along with corresponding lifetime, scope, client, subject, and grant ID.
6. **Return appropriate state and metadata via introspection**, so the Resource Server can verify whether a token is meant for it.
7. **Maintain audience through refresh, token exchange, and revocation**, preventing renewal or token conversion steps from expanding target recipients.

### 2.1. Resource Server Registry

An AS may maintain a policy registry like this (illustrative data, **not a mandatory OAuth standard format**):

| Resource Server | Audience ID | Supported scopes | Permitted clients (example) |
| --- | --- | --- | --- |
| Orders API | `https://api.orders.example` | `orders.read`, `orders.write` | `sales-dashboard`, `order-web` |
| Billing API | `https://api.billing.example` | `billing.read` | `finance-portal` |
| Profile API | `https://api.profile.example` | `profile.read` | `account-web` |

Depending on the system, the registry can add service owner, environment, tenant, data classification, TTL policy, client authentication requirements, and allowed token types.

**Do not issue tokens for arbitrary audience strings sent by the client**. The AS must match the audience against a trusted catalog and access conditions. A resource identifier from a request is **input data to be verified**, not an authorization decision.

### 2.2. Policies that should be separated

- **Resource policy:** Is the AS permitted to issue tokens for the target API? Which scopes and token types does it support?
- **Client policy:** Is this client allowed to request tokens for that API? Are grant type and authentication method appropriate?
- **Subject/grant policy:** Do the resource owner, organization, or authorization session allow the client to perform the corresponding operations?
- **Token policy:** Which audience to issue the token for, how long its lifetime is, and whether there is a *sender constraint*?

A token request is approved only when all applicable policy groups are satisfied.

## 3. How does the client specify the Resource Server?

Core OAuth 2.0 does not require every token to use an identical way of expressing audience. **RFC 8707 — Resource Indicators for OAuth 2.0** adds the `resource` parameter so a client can specify the intended Resource Server for the access token.

Suppose the `sales-dashboard` app needs to read Orders API:

```http
GET /authorize?response_type=code&client_id=sales-dashboard&redirect_uri=https%3A%2F%2Fdashboard.example%2Fcallback&scope=orders.read&resource=https%3A%2F%2Fapi.orders.example&state=RANDOM_STATE&code_challenge=PKCE_CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: auth.example
```

In this request:

- `resource=https://api.orders.example` specifies the **requested target resource** per RFC 8707.
- `scope=orders.read` specifies the **type of operation** requested for authorization.
- `client_id` identifies the client; `redirect_uri` must match client registration.
- `state` helps the client correlate the response with the initial transaction; `code_challenge` and `code_challenge_method=S256` belong to PKCE to protect the authorization code.
- Sample values like `RANDOM_STATE` and `PKCE_CHALLENGE` are illustrative only; in practice they must be generated, stored, and verified per standard.

The AS authenticates the user when needed, checks permissions/consent and policies, and then issues an **authorization code** if valid.

### 3.1. Exchanging the authorization code for a token

With a public client using Authorization Code + PKCE, an illustrative token endpoint request:

```http
POST /token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=AUTHORIZATION_CODE&redirect_uri=https%3A%2F%2Fdashboard.example%2Fcallback&client_id=sales-dashboard&code_verifier=ORIGINAL_VERIFIER&resource=https%3A%2F%2Fapi.orders.example
```

The `resource` parameter may appear at both the authorization endpoint and the token endpoint depending on flow and how the AS implements RFC 8707. **The AS must bind the token request to the granted permissions**: a client must not exchange a code meant for Orders API into a token issued for Billing API merely by swapping the `resource` parameter at the token exchange step in the normal semantics of the authorization code grant.

Hypothetical response:

```json
{
  "access_token": "opq_X7Kw2q9aN...random...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read",
  "refresh_token": "rt_Y8b1...secret..."
}
```

In the example, the response uses an **opaque access token**. The client receives the token string and lifetime, yet **cannot determine the audience from the string's shape**. The AS stores the audience in token state or internal management structures so the RS can verify it later.

### 3.2. Meaning of the `resource` parameter

In RFC 8707, a resource indicator is an **absolute identifier of the intended resource**; an HTTPS URI is typically used. It is not:

- An arbitrary URL the AS must call or fetch content from.
- The client's callback/redirect URI.
- The Authorization Server's `iss` value.
- A scope, subject, or proof of client authentication.
- An automatic guarantee that the client will be granted a token for that resource.

**The AS must apply policy** before accepting a resource indicator. Systems should use registered URIs and clear normalization rules. Never match by prefix `https://api.example` and accidentally accept `https://api.example.attacker.test`.

If a request carries no `resource`, audience selection behavior depends on AS policy and contract: it may use a registered default resource or require the client to specify one explicitly. **Never assume that omitting `resource` means the token works with all APIs**.

## 4. Workflow for the AS to decide audience when issuing tokens

This can be modeled in the following steps:

```mermaid
flowchart TD
    A[Client yêu cầu authorization / token] --> B[AS xác định client và grant]
    B --> C{Resource indicator hợp lệ?}
    C -->|Không| X[Từ chối yêu cầu]
    C -->|Có| D[Kiểm tra registry Resource Server]
    D --> E{Client được phép xin audience?}
    E -->|Không| X
    E -->|Có| F[Kiểm tra scope, subject, consent, policy]
    F --> G{Đủ quyền cấp cho resource?}
    G -->|Không| X
    G -->|Có| H[AS tạo token với audience giới hạn]
    H --> I[Lưu token state hoặc ký claims]
    I --> J[Trả token cho client]
```

Pseudocode for the AS (business illustration, **not production code**):

```text
function issueAccessToken(client, grant, requestedResource, scopes):
    resource = registry.findExactRegisteredResource(requestedResource)
    if resource is absent:
        reject invalid_target_or_policy_error

    if !policy.clientMayAccessResource(client, resource):
        reject

    if !policy.grantAllowsResource(grant, resource):
        reject

    approvedScopes = policy.intersectAllowedScopes(
        client, grant, resource, scopes
    )
    if approvedScopes do not satisfy the requested operation:
        reject or return reduced scopes per protocol and policy

    token = generateCryptographicallySecureOpaqueValue()

    storeServerSide({
        token_hash: secureTokenLookupDigest(token),
        issuer: configuredIssuer,
        audience: resource.registeredAudienceId,
        client_id: client.id,
        subject: grant.subjectIfApplicable,
        scopes: approvedScopes,
        expires_at: selectedExpiry,
        grant_id: grant.id,
        state: "active"
    })

    return token_and_response_metadata
```

The AS can store a hash/identifier derived from the token to avoid storing raw Bearer secrets, but must use a token-generation mechanism with **sufficient cryptographic entropy**, appropriate key/digest management, and datastore protection. The fields above are a reference model; **OAuth does not mandate such a token storage schema**.

### 4.1. Why issue tokens with narrow audiences?

A token dedicated to Orders API reduces the blast radius if leaked or misused out of context. If a token is simultaneously valid for Orders, Billing, and Profile, anyone holding the token can reach more Resource Servers, subject to the respective scopes and policies.

Multiple audiences can be granted to a single token **when protocol and policy allow**. However, that must be an intentional choice evaluated alongside scopes, lifetime, and API sensitivity. Do not issue multi-audience tokens merely to save the client from requesting new tokens.

### 4.2. Resource and scope must be compatible

Suppose the client sends:

```text
resource = https://api.billing.example
scope = orders.read
```

The AS needs to evaluate whether `orders.read` is valid and allowed for Billing API. If the registry specifies Billing API understands only `billing.read`, the AS should reject or handle per its published scope-reduction policy, **never silently issuing a token that misleads about permission scope**.

It is especially dangerous to use a generic scope like `read` across multiple APIs and assume identical scopes mean equivalent access rights. Audience still must be checked **independently of scope**.

## 5. Introspection: the AS provides audience to the Resource Server

After receiving the opaque token, the client calls Orders API:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_X7Kw2q9aN...random...
```

The Resource Server (or a gateway entrusted with verification) calls the Authorization Server via **OAuth 2.0 Token Introspection (RFC 7662)**:

```http
POST /introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_X7Kw2q9aN...random...
```

The AS authenticates and authorizes the Resource Server calling introspection, looking up the token and its status. An illustrative response:

```json
{
  "active": true,
  "token_type": "Bearer",
  "iss": "https://auth.example",
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

**`active` is the required property of a successful introspection response under RFC 7662.** `aud`, `scope`, `sub`, `exp`, and other metadata are optional per the standard, provided depending on token and AS policy. Therefore, the system needs an agreed **mandatory metadata contract** so the RS can verify audience.

An invalid token may simply receive:

```json
{"active": false}
```

The AS may withhold the reason why the token is inactive. The RS must reject whenever `active` is not strictly `true`, never trusting HTTP 200 alone.

### 5.1. AS should consider caller context when introspecting

A Resource Server submitting a token to introspect **does not implicitly have permission to receive all information about the token**. The AS must:

1. **Authenticate the RS/gateway** with an appropriate method: confidential client authentication, mTLS, or a method supported by the AS.
2. **Restrict returned information** by caller permissions, avoiding leaking sensitive token metadata to other services.
3. **Bind token and caller** if policy states introspection is allowed only for specific Resource Servers.
4. **Evaluate revocation, expiration, and still-valid policies** when determining `active`.
5. **Avoid revealing token existence** via error details or responses to unauthorized callers.

RFC 7662 permits the AS to decide not to reveal a token as active to an unauthorized Resource Server. Some implementations may return `active: false` when the token is invalid in the caller's context. Do not leave an introspection endpoint open to anyone holding a token string.

### 5.2. How must the RS match audience?

At Orders API, minimal decision logic:

```text
if introspection.active is not exactly true:
    reject 401
if confirmed audience does not include "https://api.orders.example":
    reject 401
if required scope "orders.read" is not present:
    reject 403
if subject/client lacks access to order "ord-123":
    reject 403 or 404 according to resource policy
allow
```

This is illustrative logic; actual code must distinguish token errors from introspection infrastructure errors. Audience checks can accept a **single value** or a **list of values** per the metadata contract. Match the exact registered and approved identifier; **do not use `contains("orders")`, URI prefixes, or client-supplied hostnames**.

If the response lacks `aud` while the RS still needs audience to make a decision, there must be **an equivalent trustworthy guarantee** per the AS–RS contract; otherwise, reject. Do not assume `active: true` means the token works at all APIs.

## 6. When multiple APIs trust the same Authorization Server

Common scenario: Orders API, Billing API, and Profile API all trust AS `https://auth.example`. All three can accept tokens issued by the same AS, yet **that does not mean every token is meant for all three**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant O as Orders API
    participant B as Billing API
    C->>AS: Xin resource=Orders, scope=orders.read
    AS-->>C: Opaque token T-orders
    C->>O: T-orders
    O->>AS: Introspect T-orders
    AS-->>O: active=true, aud=Orders, scope=orders.read
    O-->>C: Cho phép nếu có quyền tài nguyên
    C->>B: T-orders
    B->>AS: Introspect T-orders
    AS-->>B: Metadata tùy quyền caller / trạng thái
    B->>B: Token không có audience Billing
    B-->>C: Từ chối
```

Whether introspection for Billing API returns `active: true` or not, **Billing API must accept the token only if there is evidence it is a valid audience**. An AS can enforce extra policies on the introspection caller, but this **is not a reason to skip audience checking at the RS** when the architecture assigns that responsibility to the RS.

### 6.1. An API gateway does not eliminate audience requirements

When services sit behind a gateway:

```text
https://api.example/orders/*  -> Orders Service
https://api.example/billing/* -> Billing Service
```

It must be agreed which audience each route's token must carry. There are two typical architectural choices:

- **Audience per backend:** the gateway checks Orders/Billing audience and forwards verified context to the backend. Fits when clear permission-domain separation is desired.
- **Audience for a shared API facade:** the token targets a shared gateway/logical resource; the gateway enforces route separation and backends need an additional internal trust mechanism. This choice must be intentional because a shared audience does not by itself distinguish access permissions across individual backends.

In both approaches, the gateway must protect routes, check scopes, prevent forged identity headers, and the backend must check permissions on resources. **Audience does not replace object-level authorization.**

### 6.2. Avoiding token reuse across services

Suppose Orders Service needs to call Billing Service on behalf of the user. It **should not automatically forward a token that has only the Orders audience** to Billing Service.

If supported by the system, **OAuth 2.0 Token Exchange (RFC 8693)** can be used to exchange it for a new token intended for Billing, after the AS verifies the caller, delegation rights, and intended purpose. Another option is service-to-service credentials with separately issued scopes/audiences per contract. Do not self-elevate audience by editing client metadata or changing the hostname in headers.

Token exchange can produce a **new token with the target audience**, yet that is **a fresh AS authorization decision**, not assuming the source token gained extra rights.

## 7. Audience in refresh tokens and the grant lifecycle

Access tokens typically have short lifetimes; clients may hold refresh tokens to obtain new access tokens. When refreshing tokens, the AS must guard audience boundaries:

1. Authenticate or bind the right client using the refresh token.
2. Verify the refresh token is still valid, tied to the grant and current policy.
3. Verify the requested resource/scope falls within granted permissions or the range allowed by the AS.
4. Do not let a client self-expand from a token valid only for Orders API to Billing API simply by altering parameters in the refresh request.
5. Issue the new access token with an explicit audience; apply appropriate lifetime, revocation, and policies.

Example refresh request for Orders API (illustrative; client authentication required depending on client type and mechanism):

```http
POST /token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_Y8b1...secret...&client_id=sales-dashboard&resource=https%3A%2F%2Fapi.orders.example&scope=orders.read
```

In practice, altering `resource` or scopes in a refresh request is valid only **if the AS supports it and policy/grant allows it**; RFC 6749 sets constraints on scopes during refresh, while resource rules are governed by RFC 8707 and the AS. Do not assume every token provider supports the `resource` parameter on every endpoint.

### 7.1. When a Resource Server's audience changes

Suppose Orders API migrates from an old identifier to a new identifier. This is a **security contract change**, not simply a DNS change:

- The AS must update its registry and audience issuance policies.
- The RS/gateway must accept the new identifier and handle the old identifier under a bounded transition plan.
- Old unexpired tokens may still be valid for the old audience, so an explicit policy for temporary acceptance or revocation/expiry wait is needed.
- Do not leave both identifiers open indefinitely for "compatibility" without assessing risk.

Maintain configuration versioning, test before switching, monitor tokens rejected for audience, and plan rollback if AS/RS configurations fall out of sync.

## 8. Opaque vs. JWT: how is audience represented?

Audience is an **access permission attribute**, independent of whether the access token is opaque or JWT.

| Aspect | Opaque access token | Signed JWT access token (JWS) |
| --- | --- | --- |
| AS stores audience | In authoritative token state/metadata | In signed `aud` claim, optionally with internal state |
| RS obtains audience | Via trusted introspection/lookup | From claims after verifying signature |
| RS verifies validity | `active` from trusted source, TTL, and metadata | Signature, `iss`, `aud`, `exp`, `nbf`, and profile |
| Early audience/token revocation | AS updates state; RS sees on fresh check (cache may lag) | Offline signature check does not detect revocation; needs denylist/introspection/events or short TTL |
| Common error | Trusting `active` yet skipping `aud`; caching metadata across contexts | Verifying signature properly yet skipping `aud` or trusting wrong issuer |
| Multiple audiences | Needs explicit contract on metadata and policy | `aud` can be a string or array per JWT |

In JWT access tokens per **RFC 9068**, the RS must verify audience and profile requirements. **Base64URL decoding is not signature verification**. A JWT payload is readable even when signed; avoid putting sensitive data into claims without reason and protection.

Regardless of token type chosen, **the Resource Server must know exactly which audience it represents**. A token issued by a trusted issuer but not intended for that RS must still not be allowed there.

## 9. Introspection caching and the risk of using the wrong audience

Introspection responses for opaque tokens are often cached at a gateway or RS to reduce AS query overhead. When the cache stores `active: true`, systems easily overlook that **this metadata may depend on the context of the Resource Server asking**.

### 9.1. Cache keys should reflect trust context

A reference design:

```text
cache_key = HMAC(server_cache_key, raw_access_token)
            + issuer_namespace
            + introspection_caller_or_audience_context
```

This is a **design idea**, not a mandatory standard key. An appropriate HMAC or hash avoids putting raw Bearer token strings into cache keys that easily surface in logs/metrics; cache keys still need protection.

If the AS lets Orders API see metadata only for Orders tokens, **do not reuse Orders's cached result for Billing API** without proving equivalent trust conditions. A gateway serving multiple routes should enforce audience/scope checks **on every request**, even when reusing unexpired metadata.

### 9.2. Capping TTL by `exp` and revocation requirements

For responses containing `exp`:

```text
remaining = max(0, exp - now - clockSkewMargin)
ttl = min(configuredMaxCacheTtl, remaining)
```

If `exp` is absent, the AS and RS must establish a finite maximum TTL rule or skip positive caching for sensitive APIs. When the AS revokes a token or changes audience/grant state, the cache may still contain `active: true` until TTL expires or an invalidation event arrives.

For example, a 30-second cache creates a window of nearly 30 seconds during which a revoked token may still be accepted. If security requirements demand blocking within 5 seconds, a lower TTL, direct introspection, or reliable invalidation is needed. **Revocation at the AS and effective enforcement at the RS can occur at different times.**

### 9.3. Introspection errors must fail closed

| Situation | Safe behavior |
| --- | --- |
| `active: false` | Reject token |
| `active: true`, wrong audience | Reject token at current RS |
| `active: true` yet missing required audience | Reject, unless equivalent trusted binding exists |
| AS timeout, cache unexpired and right context | May use per policy accepting revocation delay |
| AS timeout, no valid cache | Do not grant access; return appropriate service error |
| Cache corrupted or inconsistent metadata | Do not skip audience/scope; fail closed |

When AS infrastructure fails, `503 Service Unavailable` may be returned instead of treating the token as definitely invalid and returning 401; yet **never allow the request merely because verification data is missing**.

## 10. Attack patterns and configuration errors related to audience

### 10.1. Cross-resource token replay

A token issued for Orders API is presented to Billing API. If Billing checks only "trusted issuer + token active", it could accept a token not intended for it.

**Fix:** AS issues narrow audiences; RS mandates audience checking. Scope and resource permissions still require separate checks.

### 10.2. Checking audience by prefix or substring

```text
aud = "https://api.orders.example.attacker.test"

# Sai:
aud.startsWith("https://api.orders.example") == true

# Đúng về ý nghĩa:
aud == registeredAudienceId
```

If the system accepts multiple audiences, check membership in the set of trusted registered identifiers rather than using arbitrary string matching. Handle URL normalization, trailing slashes, and case sensitivity via an explicit contract without turning two distinct identifiers into equivalents.

### 10.3. Overly broad scopes and overly broad audiences

A token with a `read` scope and a shared audience across many APIs can create broader access than intended. The AS should register scopes per resource, restrict clients, and consider issuing separate tokens for APIs in distinct sensitive domains.

### 10.4. Omitting tenant checks during token issuance

In multi-tenancy, a client may be permitted to access Orders API, but only within tenant A. Audience `Orders API` **is not** a license to access tenant B. The AS must enforce tenant policies when issuing permissions; the RS still must verify tenant and data permissions.

### 10.5. Confusing client identifier with audience

`client_id` identifies the app receiving the token; `aud` identifies the API receiving the token. If the RS checks `client_id=sales-dashboard` and skips `aud`, a token from another API belonging to the same client could be misused in the wrong place.

### 10.6. Trusting client-asserted metadata

A client sending `X-Audience: orders` or `X-Scope: orders.read` headers is not proof the token holds those rights. The Gateway/RS trusts only AS-verified metadata or internal context from a secured source.

### 10.7. Passing tokens across services without restricting audience

Service A must not automatically forward an access token meant for itself to Service B. A token suited for audience B is required, potentially issued by the AS via token exchange or a separately authorized service flow.

### 10.8. Valid JWT signature yet missing audience check

A valid signature proves the claims were issued by the party holding the trusted key; **it does not prove the token is meant for the API handling the request**. Verify `iss`, `aud`, `exp`, `typ`/profile, and configured conditions—not just the signature.

## 11. Example token issuance policy for two APIs

Suppose we have:

- Client `sales-dashboard` allowed to request `orders.read` on Orders API.
- Client `finance-portal` allowed to request `billing.read` on Billing API.
- User `user-42` has permission to view some orders but has no finance permissions.

Illustrative requests:

| Request | How the AS should handle it | Explanation |
| --- | --- | --- |
| `sales-dashboard` requests Orders + `orders.read` for `user-42` | May issue if grant/policy valid | Right client, audience, scope, and permissions |
| `sales-dashboard` requests Billing + `billing.read` | Reject if client lacks registered permission | Do not open audience solely per client request |
| `finance-portal` requests Billing + `billing.read` for `user-42` | Reject if subject/grant lacks permission | Client permission alone is insufficient |
| `sales-dashboard` requests Orders but scope `billing.read` | Reject or handle per valid scope policy | Scope incompatible with resource |
| Client omits resource | Apply default audience only if clear policy exists | Do not auto-issue multi-API tokens |
| Orders token presented at Billing API | Billing rejects | Audience mismatch |

In the first case, even when the AS issues the token successfully, Orders API still must check which **specific orders** `user-42` may view. Audience and scope do not replace record-level permissions.

## 12. Test matrix for Authorization Server and Resource Server

| Test | Expected result |
| --- | --- |
| Client requests registered, allowed resource and right scope | AS issues token with approved audience |
| Resource indicator not in registry | AS rejects |
| Client not permitted to request API B's audience | AS rejects |
| Subject/grant lacks permission for requested resource | AS rejects or grants reduced scope if protocol/policy permits |
| Scope incompatible with audience | AS rejects or restricts per published contract |
| Client swaps `resource` in token request to exceed authorization code grant | AS must not issue token exceeding approved permissions |
| Refresh request asks for audience outside grant | AS must not elevate audience against policy |
| Opaque token introspection returns `active: true` and right `aud` | RS proceeds to check scope and resource permissions |
| Opaque token active yet `aud` is API B sent to API A | API A rejects |
| Introspection missing mandatory audience metadata | RS does not grant access by default |
| JWT has valid signature yet wrong `aud` | RS rejects |
| JWT has `aud` as an array | RS accepts only if its own registered audience is present and profile matches |
| Right audience, missing scope | RS rejects operation |
| Right audience/scope yet user lacks record permission | Backend rejects |
| Cache holds metadata of audience A tried at audience B | Do not pass across wrong context |
| Token revoked, RS still caches active | Measure effective latency against TTL/invalidation |
| AS unavailable, RS has no valid cache | Do not grant access |
| Gateway changes route from Orders to Billing using same Orders token | Must re-verify audience for target route |
| Two tenants share identical resource IDs | Must not allow cross-tenant access |

Also observe **audience mismatch error counts**, clients frequently requesting unauthorized resources, cache hit/miss ratios, introspection time, token issuance latency, missing metadata errors, and revocation reflection times. When logging/auditing, use resource identifiers and request IDs; **never log raw Bearer tokens**.

## 13. Audience management design checklist

Before deploying, the Authorization Server, gateway, and Resource Server teams must agree on:

1. **Stable Audience IDs:** exact resource URIs/identifiers, registration method, environments, and renaming rules.
2. **Audience request rules:** whether RFC 8707 `resource` is used, which endpoints support it, and how missing resources are handled.
3. **Client/resource policies:** which clients may request which audiences, by grant type, tenant, and sensitivity.
4. **Scopes matching audiences:** valid scope lists, consent criteria, and how disallowed permissions are reduced/rejected.
5. **Token scope:** single or multiple audiences, lifetimes, and whether separate tokens are issued per API.
6. **Opaque introspection:** trusted endpoint, RS authentication method, `active`, mandatory audience metadata, and handling missing `aud`.
7. **JWT access tokens:** if supported, profile, issuer, algorithms/JWKS, `aud` checks, and revocation state.
8. **Gateway/backend:** route mapping, trust boundaries, anti-bypass, resource permission checks, and secure identity propagation.
9. **Refresh and token exchange:** binding audience to grants, resource-switching policy on refresh, and token exchange.
10. **Caching/revocation/errors:** TTL capped by token expiry, context-keyed cache, invalidation, revocation targets, timeouts, and fail closed.
11. **Testing and operations:** cross-resource reuse cases, multi-tenancy, audience changes, auditing, and token-free metrics.

**Audience is the boundary between Resource Servers.** The Authorization Server must manage that boundary from when a client requests authorization through issuance and providing token state. With opaque access tokens, **introspection lets the Resource Server know who the token was issued to and which API it targets**; with JWTs, APIs check the audience claim after verifying the signature. In both models, **a token is accepted only when it has the right audience, sufficient scope, valid status, and permission for the requested resource**.

### Standard references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** AS/RS roles, authorization grants, scope, and access token issuance.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** sending Bearer tokens to APIs and authentication/authorization errors.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, `aud`, `scope`, metadata, and protecting the introspection endpoint.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** `resource` parameter and restricting access tokens by target resource.
- **RFC 8693 — OAuth 2.0 Token Exchange:** issuing new tokens for appropriate subjects/resources per policy.
- **RFC 7519 — JSON Web Token (JWT):** semantics of `aud`, `iss`, `exp` claims and JWT format.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile and audience verification at RS.
- **RFC 8725 — JSON Web Token Best Current Practices:** verifying token type, algorithms, issuer, and audience.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation requests and lifecycle impact.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** current OAuth 2.0 security guidelines.
