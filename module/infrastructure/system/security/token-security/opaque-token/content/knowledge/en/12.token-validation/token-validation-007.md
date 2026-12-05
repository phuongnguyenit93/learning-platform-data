# Checking Issuer and Audience Together

## 1. Why can a still-valid token still be rejected?

Suppose a system has two APIs: `orders-api` and `billing-api`. The **Authorization Server (AS)** issues an opaque access token to a dashboard application to read orders. The token is unexpired, unrevoked, and has scope `orders.read`. If the Client sends that exact token to `billing-api`, should the billing API accept it?

**No, unless the token was actually issued and permitted for use at billing-api under the security contract.** A token being active does not mean it can be used across every service. That is why **checking issuer (`iss`) and audience (`aud`)** sits at the heart of **token validation**:

- **Issuer:** Is the token-issuing party an **Authorization Server trusted by the Resource Server (RS)**?
- **Audience:** Was the token actually issued **for the specific RS receiving the request**?

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the RS typically receives an **opaque access token**: a string that does not expose a signature, `iss`, `aud`, scope, or expiration in a way the RS can verify by reading the string. The RS needs a **trusted verification mechanism**, typically **OAuth 2.0 Token Introspection (RFC 7662)**, to learn whether the token is active and obtain required metadata. From there, the RS checks **issuer, audience, scope, expiration, revocation status, and data permissions**.

**Principle:** `active: true` is status information about the token according to the AS. It **does not replace** the requirements that the token come from the right trusted source and be issued for the right API.

## 2. Exact definitions of issuer and audience

| Field | Security question | Illustrative example | Who is responsible? |
| --- | --- | --- | --- |
| `iss` (*issuer*) | Who issued the token? | `https://auth.example.test` | AS identifies itself; RS verifies trusted source |
| `aud` (*audience*) | Which API or set of recipients is the token directed to? | `https://orders-api.example.test` | AS binds at issuance; RS checks upon receipt |
| `active` | Does the AS consider the token active in the introspection context? | `true` | AS evaluates; RS trusts only results from trusted endpoints |
| `scope` | Which groups of operations does the token allow? | `orders.read` | AS grants permissions; RS checks per route |
| `sub` | Which subject is the token associated with, if any? | `user-123` | AS provides metadata; RS maps to proper context |
| `client_id` | Which OAuth Client was issued the token? | `orders-dashboard` | AS binds; RS enforces policy when needed |

`iss` and `aud` cannot substitute for one another. The **same issuer** can issue tokens for dozens of APIs. The **same audience** may appear in a multi-issuer system, yet the RS must have an explicit policy on which issuers are accepted.

Example of three outcomes:

| Issuer | Audience | Status | Decision at `orders-api` |
| --- | --- | --- | --- |
| Trusted AS | `orders-api` | `active:true` | *May* proceed to check scope, expiration, and permissions |
| Trusted AS | `billing-api` | `active:true` | **Reject**: wrong audience |
| AS outside trusted set | `orders-api` | Even if that endpoint reports active | **Reject**: untrusted issuing source |

Do not decide trust based on a "familiar-looking" domain name or a token string having an `otk_` prefix. Issuer and audience must come from **trusted configuration and verified contracts**, never decided by the Client in each request.

## 3. Threat model: issuer confusion and audience confusion

### 3.1. Audience confusion — using a valid token at the wrong API

An access token is issued for `billing-api` yet sent to `orders-api`. If orders-api only checks that the token is "active" and has a generic scope named `read`, it may mistakenly accept the token as permission to read order data.

The consequence is **token substitution / cross-resource access**: a credential meant for a less sensitive resource is used at a resource with different access privileges.

### 3.2. Issuer confusion — trusting the wrong issuing source

Suppose `orders-api` only accepts tokens from `https://auth.company.example`. An attacker stands up another AS issuing tokens claiming `aud=orders-api` and `scope=orders.read`. If the RS lets Clients specify the introspection URL, or trusts any endpoint returning `active:true`, the attacker can trick the RS into treating a fake token as valid.

**This cannot be solved by checking `aud` alone.** Only metadata verified by a trusted AS may be used. If the AS is outside the trust policy, none of the `active`/`aud`/`scope` info it returns is acceptable evidence.

### 3.3. Confused deputy

APIs sometimes have stronger access to databases or downstream services than Clients do. When an API accepts a token with the wrong audience and acts on behalf of the caller, it becomes a **confused deputy**. Checking audience protects boundaries between resources of differing trust levels.

## 4. For opaque tokens, how is the issuer verified?

With **signed JWTs**, the RS can usually read `iss` and verify the signature via keys belonging to a **configured trusted issuer**. With **opaque access tokens**, the RS must not parse the string itself to infer issuer or audience.

A common model:

1. The RS is configured to trust issuer `https://auth.example.test` and its corresponding introspection endpoint.
2. The Client sends the opaque token to the RS via `Authorization: Bearer ...`.
3. The RS calls the **configured** AS introspection endpoint, authenticating the RS itself over HTTPS/TLS.
4. The AS checks token, grant, expiration, revocation, and policy; returns `active` along with permitted metadata.
5. The RS checks status and issuer/audience info per the **RS–AS contract** before evaluating scope and business permissions.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant O as orders-api (RS)
    participant A as AS tin cậy
    C->>O: GET /orders/42 + Bearer opaque token
    O->>A: POST /introspect + credential của RS
    A->>A: Xác minh token, thời hạn, revoke và chính sách
    A-->>O: active + metadata được phép trả
    O->>O: Xác minh nguồn AS, issuer, audience
    alt Nguồn/issuer/audience phù hợp
        O->>O: Kiểm tra exp, scope và quyền với đơn hàng 42
        O-->>C: 200 nếu đáp ứng mọi điều kiện
    else Không đủ bằng chứng
        O-->>C: Từ chối token
    end
```

**Never send the same bearer token sequentially to every AS on the Internet** asking "who recognizes this token?". Doing so can leak credentials and expand the attack surface. If the system accepts multiple issuers, there must be a **pre-designed issuer-selection mechanism**, never relying on arbitrary URLs from the Client or unverified strings.

## 5. `iss` in introspection responses: optional by standard, can be mandatory by contract

Under **RFC 7662**, a successful introspection response is a JSON object with a **boolean `active` field**. Both **`iss`** and **`aud`** are **optional per the standard**, though they are often very useful to the RS.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "client_id": "orders-dashboard",
  "sub": "user-123",
  "exp": 1893456000
}
```

**`iss` in the response does not authenticate itself.** It has value only if the response arrives over a trusted channel with proper RS/AS authentication per architecture. When metadata comes from an untrusted source, comparing the `iss` string is meaningless.

Two conceptually valid implementation approaches:

- **Contract requiring `iss`:** The RS accepts only when `iss` is an exact string matching the configured issuer. Missing or wrong `iss` → do not authorize.
- **Fixed AS contract omitting `iss`:** The RS may rely on the **AS identity inferred from the authenticated introspection endpoint and trusted configuration**, **only if** the AS contract guarantees every token reported `active:true` belongs to that issuer. Audience or equivalent evidence must still be verified.

Do not pick the second approach simply because the AS forgot to return `iss`. **Issuer evidence must be designed and documented upfront**; missing required fields must never silently become "any issuer is fine".

## 6. Checking audience per the Resource Server's contract

In an introspection response, `aud` may be provided as a **string** or a **list of strings** per the contract and applicable standard data types. The RS must clearly define supported forms.

```json
{
  "active": true,
  "aud": "https://orders-api.example.test"
}
```

```json
{
  "active": true,
  "aud": [
    "https://orders-api.example.test",
    "https://reports-api.example.test"
  ]
}
```

**Correct rule:** verify that the audience actually **contains the resource identifier the RS is configured to represent**, using exact matching per contract. Do not treat a string merely "containing the name" as an audience match.

```text
expectedAudience = "https://orders-api.example.test"

matchesAudience(aud):
    if aud is an allowed string:
        return aud == expectedAudience
    if aud is an allowed array of strings:
        return expectedAudience is an exact element of aud
    return false
```

Wrong examples:

```text
SAI: audience.includes("orders-api")
SAI: audience.startsWith("https://orders-api.example.test")
SAI: audience thiếu → cho phép mọi API
SAI: active == true → khỏi kiểm tra audience
```

The value `https://orders-api.example.test.evil.invalid` has a similar prefix yet **is not** the trusted resource identifier. Do not arbitrarily normalize URLs by stripping paths, ports, or ignoring case if the resource identifier contract does not define it that way.

**If the contract requires `aud` and the introspection response omits `aud`, the RS must reject.** If the AS uses another mechanism to guarantee the token is uniquely bound to the RS, that mechanism must be verified and explicitly written in the contract; never infer it from the opaque token string.

## 7. What role does `resource` in RFC 8707 play?

**RFC 8707 — Resource Indicators for OAuth 2.0** defines the `resource` parameter so a Client can specify the intended target resource when requesting authorization or a token, where supported by the AS. The AS uses that info alongside grant and policy to issue an access token for the right recipient.

Example token request:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Forders-api.example.test
```

Here `resource=https://orders-api.example.test` is a **Client request**, not guaranteed proof the AS will issue a token for that resource. The AS must verify whether the resource is allowed, the grant supports it, the scope is valid, and other constraints. The AS can bind the corresponding audience to the token state.

**Do not confuse RFC 8707's `resource` with standard introspection parameters (RFC 7662).** A standard introspection request contains `token` and optional `token_type_hint`; RFC 7662 **does not specify `resource` as a mandatory introspection parameter**. An AS vendor may add an extension, yet must document the protocol, authentication, authorization, and how the RS uses that extension.

### Why issue tokens scoped to narrow resources?

Issuing one token usable simultaneously across orders, billing, and admin helps the Client manage fewer tokens yet **widens blast radius if the token leaks**. Restricting tokens to minimal resources and scopes limits abuse impact. Not every system mandates one token per API; the choice must be grounded in policy and threat model.

## 8. Same issuer, multiple Resource Servers

One AS can issue tokens for `orders-api`, `billing-api`, and `profile-api`. All three RSs may be configured to trust the same issuer.

```mermaid
flowchart TD
    A[AS tin cậy: auth.example.test] -->|Token O: aud orders-api| O[orders-api]
    A -->|Token B: aud billing-api| B[billing-api]
    A -->|Token P: aud profile-api| P[profile-api]
    X[Client có token O] -->|Gọi orders-api| O
    X -->|Thử dùng token O| B
    B --> C{Audience chứa billing-api?}
    C -- Không --> D[Từ chối token]
    C -- Có --> E[Tiếp tục kiểm tra scope và quyền]
```

With **token O**, `orders-api` can proceed if `active:true`, right audience, scope, and permissions. `billing-api` must reject if the token audience only contains orders-api, **even with the same issuer or same user**.

Do not use `sub` or `client_id` to deduce that a token is valid for all RSs; a Client or user may be issued multiple tokens with different audiences/scopes.

## 9. Multiple issuers and multi-tenant environments

In a large organization, RSs may integrate with multiple ASs: an internal employee AS, partner ASs, or tenant-specific ASs. This is where **issuer confusion** bugs happen easily.

| Situation | Risk | Design rule |
| --- | --- | --- |
| Two ASs both issue tokens for orders-api | Accepting an issuer not allowed by policy | Maintain an issuer allowlist and specific trust policy |
| Two issuers both have `sub=user-123` | Mixing identities of different people/tenants | Map subjects by issuer and verified tenant when needed |
| Client sends arbitrary `issuer` in header | RS calls a fake introspection endpoint | Never build dynamic URLs from untrusted input |
| Multiple tenants share the same AS | Metadata or cache used cross-tenant | Have trusted tenant context and partitioning controls |
| Issuer endpoint or keys change | Temporary mis-verification due to stale config | Govern trusted config with controlled rollouts |

**Illustrative** configuration example:

```yaml
trusted_issuers:
  - issuer: https://auth-a.example.test
    introspection_endpoint: https://auth-a.example.test/introspect
    allowed_audiences:
      - https://orders-api.example.test
  - issuer: https://auth-b.example.test
    introspection_endpoint: https://auth-b.example.test/introspect
    allowed_audiences:
      - https://orders-api.example.test
```

This is only design configuration, **not a standard OAuth schema**. In practice, Client/tenant bindings, separate RS credentials per AS, pre-introspection issuer selection, and network/connection management are also needed.

### Selecting issuer before introspecting an opaque token

Opaque tokens have no reliably readable issuer claim. Thus the RS needs a **non-arbitrary trust-domain selection mechanism**, such as:

- Pre-authenticated endpoint/tenant configuration before reading the token, with a one-to-one mapping to an AS.
- Separating gateways/routes per issuer, if architecture and policy permit.
- A dedicated, protected mechanism resolving which trust domain a token belongs to, without exposing tokens to arbitrary ASs.

Do not implement "try every AS until one returns `active:true`" without a clear security justification and protective design. **Never take `iss` from raw tokens, Client-declared content, or redirect URLs to automatically pick where to send credentials.**

## 10. Relationship between issuer, audience, and remaining checks

Checking issuer and audience is **necessary**, not the entirety of token validation.

| Check | Question | If failed |
| --- | --- | --- |
| **Trusted introspection source** | Is it the configured AS, TLS, and RS credentials? | Do not trust metadata |
| **`active`** | Is it boolean `true` from the verified AS? | Reject token |
| **Issuer** | Does the token belong to a trust domain allowed by the RS? | Reject token |
| **Audience** | Is the token permitted at this exact RS? | Reject token |
| **Expiration** | Is the token still valid, before `exp`, and satisfying `nbf` if used by contract? | Reject token |
| **Scope** | Does the token have permission for the invoked operation? | Reject operation |
| **Subject/Client** | Does metadata match the right principal type, tenant, and Client? | Reject per policy |
| **Resource permissions** | Does the subject have permission to view/edit the specific record? | Reject operation |
| **Sender constraint** (if applicable) | Does the sender prove possession of the corresponding key? | Reject token |

For example, introspection returns `active:true`, `iss=https://auth.example.test`, and `aud=orders-api`. On `DELETE /orders/42`, the RS must still verify delete scope, relevant roles, permissions on order 42, and business rules; **valid issuer and audience do not grant delete permission**.

## 11. Implementing the validation flow for opaque tokens

A clear processing order prevents situations where **one check is missed yet access is still granted**:

```mermaid
flowchart TD
    A[Nhận Bearer token] --> B{Có issuer/AS tin cậy theo route/config?}
    B -- Không --> X[Không cấp quyền]
    B -- Có --> C[Tra cache đúng ngữ cảnh hoặc introspect]
    C --> D{Nhận metadata tin cậy?}
    D -- Không --> Y[Không cấp quyền, lỗi xác minh/hạ tầng]
    D -- Có --> E{active đúng kiểu boolean true?}
    E -- Không --> Z[401 invalid_token]
    E -- Có --> F{Issuer phù hợp hợp đồng?}
    F -- Không --> Z
    F -- Có --> G{Audience khớp chính xác RS?}
    G -- Không --> Z
    G -- Có --> H{Thời hạn và scope phù hợp?}
    H -- Không --> I[Từ chối token/thao tác theo nguyên nhân]
    H -- Có --> J{Có quyền trên tài nguyên cụ thể?}
    J -- Không --> K[403 hoặc 404 theo chính sách]
    J -- Có --> L[Cho phép xử lý API]
```

**JavaScript pseudocode** example, not a complete middleware:

```javascript
async function authorizeReadOrder(request, orderId) {
  const token = parseBearerToken(request.headers.authorization);
  if (!token) return unauthorizedBearer();

  // Cấu hình server-side: không lấy từ header của Client.
  const trustedIssuer = "https://auth.example.test";
  const expectedAudience = "https://orders-api.example.test";

  let metadata;
  try {
    metadata = await introspectUsingTrustedConfiguration({
      token,
      issuer: trustedIssuer,
      endpoint: "https://auth.example.test/introspect"
    });
  } catch (error) {
    // Lỗi mạng/cấu hình không được chuyển thành active=true.
    reportIntrospectionFailureWithoutToken(error);
    return serviceUnavailable();
  }

  if (metadata?.active !== true) return invalidToken();
  if (typeof metadata.iss !== "string" ||
      metadata.iss !== trustedIssuer) return invalidToken();

  const aud = metadata.aud;
  const audienceMatches =
    (typeof aud === "string" && aud === expectedAudience) ||
    (Array.isArray(aud) &&
      aud.every(x => typeof x === "string") &&
      aud.includes(expectedAudience));
  if (!audienceMatches) return invalidToken();

  if (!isNotExpiredAndWithinTimePolicy(metadata)) return invalidToken();

  const scopes = new Set((metadata.scope ?? "").trim().split(/\s+/));
  if (!scopes.has("orders.read")) return insufficientScope();

  if (!(await canReadOrderForPrincipal(metadata, orderId))) {
    return forbiddenByBusinessPolicy();
  }
  return loadOrder(orderId);
}
```

The snippet **explicitly requires both `iss` and `aud` to be present**, matching the example contract. If the AS uses a different method to guarantee issuer, the RS must **implement a specified verification branch**, not simply skip the check. In real integrations, add token/response size limits, JSON schema checks, TLS verification, caching, timeouts, sender-constraining if applicable, and auditing.

An important detail: **never use `scope.includes("orders.read")`** because a scope like `orders.readonly` can cause a false match. Scopes must be split into tokens according to the AS's representation and rules.

## 12. Comparing issuer/audience validation between opaque tokens and JWTs

| Aspect | Opaque token verified via introspection | JWT access token verified locally |
| --- | --- | --- |
| Data before verification | Opaque string provides no proof of issuer/audience | Claims can be read, yet **must not be trusted before verification** |
| Basis of trusted source | Configured AS introspection URL and RS credentials/TLS | Signature/verification keys from trusted issuer, allowed algorithms |
| Issuer check | Verified metadata or AS binding per contract | Check `iss` claim after verifying signature against right trust domain |
| Audience check | Compare `aud` from introspection or equivalent resource binding | Compare `aud` per token profile/contract |
| Early revocation | Fresh introspection can reflect changes | Requires additional state mechanism if fast revocation is needed |
| Latency | Can incur AS round trip; reduced via bounded cache | Usually low once keys are cached and signature verified locally |
| Specific risks | AS outage/stale cache, fake introspection endpoint, metadata leakage | Picking wrong key/algorithm, wrong token type or issuer, slow revocation |

With JWTs, **reading claims before verification may only be used as untrusted hints**, never as authorization grounds. The RS must restrict algorithms and key sources to trusted configuration, never dynamically fetching keys from unverified `jku`/`x5u` URLs. After signature verification, issuer, audience, expiration, scope, and access token type must still be checked per applicable profile (e.g., RFC 9068 if implemented).

For opaque tokens, the AS may internally use any mechanism to verify tokens; the RS should not assume a token is a JWT merely because the string "looks like three dot-separated parts". **Verification method is decided by contract with the AS**, not by trying to decode an unauthenticated string.

## 13. Introspection caching must not erase issuer/audience boundaries

Caching introspection results reduces the number of requests the RS sends to the AS, yet creates risks if results are used out of context.

Wrong example:

```text
cacheKey = hash(token)
cache[cacheKey] = { active: true, scope: "read" }

# Sau đó API khác dùng cùng token và kết luận "đã active".
```

If a cache is shared across multiple RSs or multiple issuers, **the same token string does not mean the same trust source or the same valid audience**. Introspection results may differ depending on the issuer and querying party (the AS may filter metadata per caller).

Cache keys should bind the dimensions that alter decisions:

- Token (via a protected key/fingerprint mechanism).
- **Validly selected issuer/AS**.
- **Resource Server identity and audience** being applied.
- Tenant/policy context when they affect trust or metadata.
- Configuration/policy version if changes require invalidating old caches.

Positive TTL must be bounded by token expiration and revocation detection budget. Example:

```text
if metadata.active is not boolean true:
    do_not_authorize()

ttl = min(
    configured_max_positive_ttl,
    metadata.exp - now,        # khi exp có và theo hợp đồng
    other_security_limits
)

cache_only_if_ttl_positive_and_context_matches(ttl)
```

If `exp` is not returned by the AS, the RS needs a conservative policy and separate contract for caching; if `exp` is mandatory, reject. **Do not extend cache past TTL when the AS fails**. After a cache hit, the RS must still check audience, scope, and resource authorization on the current request. Never reuse the introspection result of an **old token** for a **new token** after refresh.

## 14. Revocation and issuer/audience policy changes

State-changing events can affect validation decisions:

| Event | Risk if unhandled |
| --- | --- |
| Token revoked at AS | RS with `active:true` cache may continue accepting during TTL |
| Grant or Client locked | Issued tokens may no longer comply with policy |
| RS changes audience identifier | Previously issued tokens no longer match new audience, needing a migration plan |
| Untrusting an issuer | Cached metadata from old issuer may still authorize if uninvalidated |
| AS changes resource binding | RS must enforce new contract, avoiding overly broad-audience tokens |
| Changing tenant routing | Risk of verifying tokens via wrong-tenant issuer |

For example, operations removes `https://auth-legacy.example.test` from accepted issuers at 14:00. **Do not wait for a 5-minute introspection cache to expire before enforcing the new trust policy**, if security requirements state that issuer is blocked immediately. A mechanism is needed to invalidate caches belonging to the removed issuer and update config consistently across all RSs.

Similarly, revocation at the AS is noticed by the RS only upon fresh introspection, reliable invalidation, or equivalent status updates. **Cache TTL must stay within the revocation latency budget** while accounting for replication lag, clocks, and multiple gateway/cache layers.

## 15. Common errors and appropriate HTTP status codes

| Situation | Interpretation | Usually appropriate RS behavior |
| --- | --- | --- |
| No Bearer token | Client did not send credential | `401` with `WWW-Authenticate: Bearer` |
| Introspection returns `active:false` | Token not accepted | `401`, optionally `invalid_token` |
| Token active yet wrong `iss` | Issuing source not permitted | `401`, do not serve data |
| Token active yet wrong `aud` | Token issued for another API | `401`, do not serve data |
| Metadata missing required issuer/audience | Insufficient evidence per contract | Do not accept token |
| Valid token yet missing scope | Insufficient permission for operation | `403`, optionally `insufficient_scope` |
| Token has scope yet no permission on record | Business policy denies | `403` or `404` per API policy |
| AS timeout/`5xx`, no valid cache | RS **cannot verify** | Fail closed; possibly `503` per API contract |
| AS rejects RS's introspection credentials | RS–AS config/permission error | Operational error, do not treat as bad Client access token |

Note that **HTTP 200 from introspection does not prove a valid token**; the response may be `{"active":false}`. Likewise, **HTTP 401 from the introspection endpoint** may be an authentication error of the RS itself, not meaning the Client supplied a bad token. Do not return raw introspection JSON metadata or internal reasons to the Client.

Example bearer token error at RS per RFC 6750:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Do not infinitely auto-retry introspection when the AS is overloaded. Timeouts, backoff/jitter, concurrency limits, and single-flight per cache key help curb retry storms. **Never turn network errors into `active:true` to maintain uptime**.

## 16. Issuer/audience implementation and testing checklist

| Scenario | Expected outcome |
| --- | --- |
| Token `active:true`, right issuer/audience/scope, and record permission | RS permits valid operation |
| Active token yet `aud` of billing-api sent to orders-api | Orders-api rejects |
| Active token yet `iss` differs from trusted issuer | RS rejects |
| Issuer not in config | Never auto-introspect at Client-supplied URL |
| AS omits `iss` under `iss`-mandatory contract | RS rejects |
| AS omits `aud` under `aud`-mandatory contract | RS rejects |
| `aud` is an exact string | RS accepts audience check if other conditions pass |
| `aud` is an array containing matching audience | RS accepts audience check if other conditions pass |
| `aud` is object/number or mistyped array | Do not coerce; reject |
| `aud` contains prefix-similar domain (`orders-api.example.test.evil.invalid`) | RS rejects |
| `scope=orders.readonly` yet route needs `orders.read` | RS does not confuse scopes |
| Two issuers share the same `sub` | Never map identities across issuers wrongly |
| Multi-tenant: tenant A token hits tenant B route | RS disallows cross-tenant access |
| Shared cache across RSs/issuers | Never return cached verification from a different source/target |
| Issuer removed from trust policy while cache unexpired | RS stops using untrusted cache/source as required |
| AS disrupted, no valid cache | Fail closed and return appropriate service error |
| Token revoked while cache still `active:true` | Measure latency from revoke to RS rejection |
| Refreshed token has different audience | RS verifies new token independently |
| Introspection returns `active:true` yet user does not own record | RS denies business permission |

These tests should run against both **mock introspection** (to produce every response shape) and a real AS (to verify configuration, credentials, metadata, trust policy, and caching). Do not test only `isTokenActive()`; prove that the **final decision at the RS** is right under wrong issuer, wrong audience, and outage conditions.

## 17. Real-world scenario: replacing the Authorization Server while keeping the Resource Server

Suppose `orders-api` initially trusts only `https://auth-v1.example.test`. The organization is migrating to `https://auth-v2.example.test`.

**Risky design:** During migration, the engineering team removes the issuer check altogether and lets the RS call introspection at a Client-sent `issuer_url`. An attacker can supply a URL to a fake server returning `active:true`, `aud=orders-api`.

**Controlled design:**

1. Create an **allowed issuer list** for the migration period, containing only v1 and v2 when approved by policy.
2. Configure introspection endpoint, RS credentials, TLS, and exact audience **for each issuer**.
3. Define a trusted issuer-selection mechanism for opaque tokens or separate routes/tenants by trust domain; never let Clients pick endpoints arbitrarily.
4. Check `active`, issuer/binding, audience, and other constraints on every request.
5. While running two issuers concurrently, caches must be partitioned by issuer without mixing metadata or `sub` namespaces.
6. Set a sunset date for trusting v1; purge related caches and config on time, never using old v1 results after v1 is removed.
7. Test v1 tokens, v2 tokens, fake tokens, wrong-audience tokens, untrusted issuers, AS errors, and sync across multiple RS instances.

Supporting two issuers simultaneously is a **deliberate, time-bounded policy**, not "allow any issuer". For sensitive APIs, a dedicated counter or alert on tokens from the old issuer helps spot un-migrated Clients and handle them before full cutoff.

## 18. Common misconceptions

1. **"`active:true` is enough to allow the API."** No. Issuer, audience, expiration, scope, and resource permissions are needed.
2. **"Same AS means any token works on any RS."** No. Audience restricts target recipients.
3. **"Having `scope=read` means reading every resource."** No. Scope and audience are two orthogonal axes.
4. **"`iss` in JSON proves a real AS."** No. Introspection source and trust domain must be authenticated first.
5. **"Opaque tokens can be decoded locally to extract issuer."** Not under the opaque reference token contract; the RS must use a trusted verification source.
6. **"`aud` just needs to contain the API name."** No. It must match per contract identifier and syntax.
7. **"`iss`/`aud` always appear in introspection."** No. Under RFC 7662 they are optional fields; the RS contract may require them.
8. **"`resource` is a mandatory parameter of RFC 7662."** No. `resource` is defined in RFC 8707 for authorization/token requests when supported by the AS.
9. **"Caching by token alone suffices for all issuers and audiences."** No when trust domains or callers differ.
10. **"AS timeout means let the token pass because it worked before."** No. Never use expired caches or mark `active:true`.

## 19. Self-check questions

1. What two classes of security confusion do `iss` and `aud` solve?
2. Why is `active:true` from introspection insufficient for `orders-api` to return data?
3. If an opaque token is just a random string, where does the RS get issuer/audience info?
4. Does RFC 7662 require introspection responses to always include `iss` and `aud`? When may the RS require those fields?
5. Distinguish `resource` in RFC 8707 from `aud` used by the RS during validation.
6. Why can checking `aud.includes("orders-api")` introduce a security vulnerability?
7. In a multi-issuer system, why should you not try the token against any endpoint provided by the Client?
8. If `iss` is missing yet the RS calls a statically configured AS, under what condition can endpoint-derived issuer binding be used?
9. Why must introspection caches distinguish issuer, RS/tenant, and relevant policy dimensions?
10. A token is revoked yet the RS still caches `active:true`: what determines how quickly revocation is recognized?
11. When migrating AS from v1 to v2, which configs and caches must change so the old issuer is not trusted too long?
12. How should a token with valid issuer/audience yet missing scope or missing record permission be handled?

**Key takeaway:** **Issuer identifies the trusted issuing source; audience identifies the Resource Server where the token is permitted to be used.** With opaque access tokens, the RS typically relies on **introspection from a configured, authenticated AS** to obtain status, issuer/audience, or equivalent binding evidence. The RS must match **exact issuer and exact audience per contract**, while also checking `active`, scope, expiration, revocation, and data permissions. Never trust Client-specified endpoints, never reuse caches out of context, and when valid evidence is absent, **do not grant access**.
