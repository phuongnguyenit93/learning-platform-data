# Checking the Issuer

In the **Token validation** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson focuses on **checking the issuer (the token-issuing party)** when a Resource Server (RS) protects APIs with OAuth 2.0 **opaque access tokens**. The focus is not decoding a token string, but establishing a **trusted Authorization Server (AS)**, using **introspection** to verify the token, and ensuring the verification result belongs to the **exact permitted issuing domain**.

An opaque token may contain random characters and does not reveal who issued it. Therefore, checking the issuer of an opaque token differs from checking the `iss` claim in a JWT: **the metadata source, the introspection endpoint identity, and the trust contract between RS and AS** are central to verification.

This lesson helps you:

1. Understand what an issuer is and how it differs from `client_id`, `sub`, audience, and Resource Server.
2. Identify why **RFC 7662** treats `iss` in an introspection response as an **optional** field.
3. Build safe issuer checks when there is a single AS or multiple ASs/tenants.
4. Prevent **token substitution**, **issuer confusion**, and bearer token leakage via misdirected introspection.
5. Apply issuer context to caching, revocation, resource permissions, error handling, and testing.

## 1. Who is the Issuer?

**Issuer** is the entity identified as the **token-issuing authority**. In OAuth 2.0, the issuer is typically tied to an Authorization Server or an issuing domain published by the AS.

Suppose:

- Authorization Server A: `https://auth.example.test`.
- Authorization Server B: `https://login.partner.test/tenant-b`.
- Resource Server: Orders API at `https://orders.example.test`.
- OAuth client: `orders-web`.

The client obtains an access token from an allowed AS. When the Orders API receives the token, it must know **which AS is trusted to verify this token**. If the API only accepts tokens issued by AS A, a result provided by AS B cannot automatically substitute.

| Concept | Example | Meaning |
| --- | --- | --- |
| **Issuer / `iss`** | `https://auth.example.test` | Identifier of the token-issuing domain |
| **Authorization Server** | Auth system at `auth.example.test` | Issues tokens, manages grants/state, provides introspection |
| **Introspection endpoint** | `https://auth.example.test/oauth2/introspect` | Endpoint the RS queries for token validity and metadata |
| **Resource Server / audience** | `orders-api` | API intended to consume the token |
| **OAuth client / `client_id`** | `orders-web` | Application receiving the token |
| **Subject / `sub`** | `user-8742` | Subject associated with the token under the identity contract |

**Issuer is not audience.** Issuer answers "which domain issued the token?", while audience answers "which API was the token issued for?". Both must be enforced so a token valid in one place is not wrongly accepted in another.

**Issuer is not client.** The same AS can issue tokens to thousands of OAuth clients; `client_id` does not verify the issuing domain.

## 2. Two questions that must be resolved when checking the issuer

With opaque tokens, separate two questions clearly:

1. **Is the verification source trusted?** Did the RS call a **pre-configured** introspection endpoint of an allowed AS, using TLS, authenticating the RS per contract, and receiving a valid response?
2. **Does the token belong to an allowed issuer?** Does the verified metadata confirm the matching issuer, or does the RS–AS architecture/contract guarantee that this endpoint only confirms tokens belonging to the designated issuer?

The two questions are related but not identical.

For instance, an IAM system may manage multiple tenants or issuing domains on shared infrastructure. Connecting via TLS to a legitimate host **does not automatically guarantee** every token that host can introspect belongs to an issuer accepted by the RS. Conversely, a client-supplied `iss` string **cannot prove** the token was actually issued by an issuer.

### Trust principle

```text
Không tin:
  - URL issuer trong query/header do client tự gửi
  - prefix trong chuỗi opaque token như bằng chứng phát hành
  - JSON/claim do client tự giải mã hoặc tự khai

Tin khi đủ điều kiện:
  - AS/issuer được cấu hình và cho phép trước
  - endpoint introspection được xác thực qua TLS
  - credential và quyền của RS đối với endpoint hợp lệ
  - response hợp lệ và ràng buộc với yêu cầu kiểm tra
  - metadata issuer nhất quán với hợp đồng cấu hình
```

**`active: true` from an endpoint outside the trusted AS set has no validity for the RS to grant access.**

## 3. The `iss` field in introspection responses per RFC 7662

According to **RFC 7662, section 2.2**, an introspection response contains:

- **`active` (REQUIRED):** boolean indicating whether the token is active.
- **`iss` (OPTIONAL):** string identifying the token's issuer, following the issuer concept used in JWT (`RFC 7519`).
- Other optional fields may include `scope`, `client_id`, `username`, `sub`, `aud`, `exp`, `iat`, `nbf`, `jti`, and `token_type`.

Example introspection response with issuer:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "orders-web",
  "sub": "user-8742",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "token_type": "Bearer",
  "exp": 1893456900
}
```

This is **illustrative JSON**; the timestamps illustrate Unix time in seconds. `iss` lets the RS match the token's issuing domain against the configured issuer, **yet this value is only trustworthy when it comes from an authenticated, authorized AS introspection response**.

### `iss` in introspection is optional

An AS may return:

```json
{
  "active": true,
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456900
}
```

A response **without `iss` can still comply with RFC 7662**. How the RS handles it depends on the **RS–AS contract**; one should not invent a rule that "RFC 7662 requires `iss`".

| RS policy | Response missing `iss` | Behavior |
| --- | --- | --- |
| Single trusted AS, endpoint only confirms tokens of configured issuer, `iss` not required in response | Acceptable | Still verify `active`, audience, scope, expiration, and data permissions |
| Contract requires AS to return `iss` | Contract violation | Do not accept token; alert integration error |
| Multiple issuers share an introspection endpoint with no other way to identify issuer | Insufficient info | Reject or fix design to verify issuing domain explicitly |
| Response has `iss` different from permitted issuer | Conflict | Reject, do not ignore mismatched field |

**Missing an optional field is different from having a wrong field.** If the AS returns `iss`, the RS must check its content against trusted configuration, never ignoring inconsistencies just because "the RFC allows omitting the field".

## 4. Issuer checking workflow with a single Authorization Server

Suppose the Orders API only accepts access tokens from issuer `https://auth.example.test`. The RS is pre-configured:

```yaml
# Cấu hình minh họa, không phải schema chuẩn OAuth.
oauth:
  trusted_issuers:
    - issuer: https://auth.example.test
      introspection_endpoint: https://auth.example.test/oauth2/introspect
      introspection_auth: client_secret_basic
      issuer_field_policy: if_present_must_match
      accepted_audiences:
        - orders-api
```

Here `if_present_must_match` is an **illustrative application policy name**, not a standard RFC parameter. It means:

- The RS **only** calls the configured AS endpoint.
- If introspection returns `iss`, that value **must match** issuer `https://auth.example.test`.
- If introspection omits `iss`, the RS may rely on a **verified contract that this endpoint confirms the exact issuer domain** only. Without that guarantee, require `iss` or equivalent metadata.
- Audience `orders-api` must still be checked separately.

### Flow diagram

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders API
    participant AS as AS đáng tin cậy
    participant Store as Token Store

    C->>RS: GET /v1/orders/123 + Bearer opaque token
    RS->>RS: Xác định cấu hình issuer được phép
    RS->>AS: POST /oauth2/introspect + xác thực RS
    AS->>Store: Tra token, expiry, revocation, grant
    Store-->>AS: Trạng thái và metadata
    AS-->>RS: active, iss (nếu có), aud, scope, sub...
    RS->>RS: Kiểm tra nguồn AS và issuer/iss theo hợp đồng
    RS->>RS: Kiểm tra active + audience + scope + resource policy
    alt Tất cả điều kiện hợp lệ
        RS-->>C: 200 OK + dữ liệu được phép
    else Không hợp lệ / không đủ quyền
        RS-->>C: Từ chối theo mã lỗi tương ứng
    end
```

### Introspection request

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-random-value&token_type_hint=access_token
```

- The RS uses **TLS with server certificate and endpoint identity verification**.
- The credential in the Basic header here belongs to the **RS calling the AS**, not the OAuth client's bearer token.
- The introspection endpoint must be **pre-configured as trusted**; never determined solely from client-supplied parameters.
- The AS must authenticate and authorize the RS before disclosing token metadata.

If introspection returns HTTP 200 with `{"active": false}`, the token is **inactive**. If the AS times out/5xx or the RS fails authentication with the AS, the RS **has no valid verification result** and must not treat it as `active: true`.

## 5. Where does trusted issuer configuration come from?

An RS can be deployed with static configuration, IAM management info, or **pre-established and verified** AS metadata.

### 5.1. Static configuration

For a single issuing domain, a simple approach is storing:

- **Issuer identifier** permitted by the RS.
- Introspection endpoint URL and RS authentication method.
- Permitted API audiences.
- Policy on whether `iss` is mandatory or optional per contract.
- Fields needed for authorization: scope, subject or service principal, time bounds, sender constraints.

Sensitive details like client secrets or private keys for introspection must be fetched from a secret manager or secure storage, never committed to a repository.

### 5.2. Authorization Server Metadata

**RFC 8414** defines OAuth 2.0 Authorization Server Metadata. In the metadata, `issuer` is the AS identifier, and `introspection_endpoint` may be published if supported by the AS.

**Illustrative** metadata example:

```json
{
  "issuer": "https://auth.example.test",
  "authorization_endpoint": "https://auth.example.test/oauth2/authorize",
  "token_endpoint": "https://auth.example.test/oauth2/token",
  "introspection_endpoint": "https://auth.example.test/oauth2/introspect"
}
```

**Discovery does not mean the RS trusts any issuer URL supplied by a client.** Only discovery from issuers pre-approved by administrators/the organization may participate in establishing trust relationships. Metadata must also be fetched over HTTPS and checked so that `issuer` in the document matches the expected issuer per applicable profile rules.

For issuer URIs per standard metadata, **the identifier must be matched exactly per contract**, not just by host or suffix. Never convert `http` to `https`, drop paths, add trailing slashes, lowercase the entire URL, or arbitrarily rewrite URIs before matching. If canonicalization is needed, it must be defined upfront in the issuance contract and applied consistently, not broadened arbitrarily.

### 5.3. TLS and endpoint identity

TLS lets the RS connect to a server authenticated by domain/endpoint configuration, yet a **valid TLS certificate is insufficient to prove a token belongs to the right issuer**. A legitimate AS may serve multiple tenants; a legitimate gateway may route requests to multiple issuers. Thus, trusted endpoint verification must be combined with issuer binding and specific policies.

### 5.4. Sources that must never be trusted

Do not take issuer from:

```http
GET /v1/orders/123?issuer=https://attacker.example/introspect HTTP/1.1
X-Token-Issuer: https://attacker.example
Authorization: Bearer opaque-random-value
```

Both `issuer` and `X-Token-Issuer` in the request are completely client-controlled. If the RS uses them as the URL to send the bearer token for introspection, the RS may **leak the credential to an attacker**, while introducing **SSRF** or token substitution.

Authentication routing info can be carried in a trusted internal context **only if the system genuinely protects the origin**, never treating any header named "issuer" as trustworthy.

## 6. Handling `iss`: present, missing, wrong, or conflicting

A verification algorithm must explicitly define each case.

| Introspection result | Issuer status | Issuer decision |
| --- | --- | --- |
| HTTP 200, `active=true`, `iss` matches permitted issuer | Confirmed match | Continue checking audience/scope/policy |
| HTTP 200, `active=true`, `iss` differs from permitted issuer | Conflict | Reject |
| HTTP 200, `active=true`, missing `iss`, contract permits omission and endpoint only returns tokens of configured issuer | Grounded by contract | May proceed; do not treat as proof any AS is allowed |
| HTTP 200, `active=true`, missing `iss` when required by contract | Insufficient evidence | Reject |
| HTTP 200, `active=false` | No extra metadata needed | Reject token |
| HTTP 200, missing `active` or non-boolean `active` | Protocol-violating response | Verification unsuccessful |
| Introspection HTTP 401 due to wrong RS credentials | No trusted response | Handle config/auth error, do not authorize |
| Introspection timeout/HTTP 5xx | No fresh result | Use unexpired cache or fail closed |
| Response from endpoint outside allowlist | Untrusted source | Do not use to authorize |
| `iss` present with wrong data type (object, array, number) | Invalid metadata | Do not authorize based on that response |

Do not treat **every error** as "token invalid" with the same internal meaning. Distinguish:

- **Token inactive:** valid negative evidence from the AS.
- **Issuer mismatch:** protocol-valid response yet the token falls outside issuers accepted by the RS.
- **Verification unavailable:** no fresh verification evidence due to connection, config, or response errors.
- **Authorization denied:** issuer/token may be valid yet lacks audience, scope, or resource permissions.

Clear classification supports returning proper HTTP codes, monitoring, and fixing root causes.

## 7. Multiple Authorization Servers: selecting the right introspection source

An RS serving multiple organizations may accept tokens from multiple issuers:

```text
Tenant A -> https://login.example.test/tenant-a
Tenant B -> https://login.example.test/tenant-b
Partner C -> https://id.partner.test
                       |
                       v
                   Orders API
```

This is where issuer confusion happens most easily. Because **opaque tokens do not let the RS read a trusted issuer claim from the string itself**, the RS needs a model **binding tokens to permitted issuing domains**.

### 7.1. Architecturally valid approaches

**Approach A — One trusted issuer per pre-known API route or tenant.**

For example, each tenant hostname/service maps to a configured, protected issuer. The RS verifies the issuer per configuration **independent of arbitrary caller-claimed values**, while ensuring callers cannot swap tenant context to trick the RS into trusting another token.

**Approach B — An authorized introspection gateway with an explicit contract.**

A trusted internal component can know which issuer a token belongs to and provide a verified response, including the issuer or an equivalent identifier, to the RS. The gateway must be authenticated, permitted to serve those issuers, and enforce anti-token-confusion rules. The RS still verifies that the resulting issuer is in the API's allowlist.

**Approach C — Pre-designed routable tokens.**

Some ASs use a prefix or routing segment in the opaque token value. The RS can use that hint **only to pick an endpoint from a fixed allowlist**, yet the hint is not proof. After introspection, the result must be bound to the exact accepted issuer.

### 7.2. Approaches to avoid

Do not:

1. Decode an opaque token and trust `iss` like a JWT claim.
2. Allow clients to pass an arbitrary `issuer_url` for the RS to send tokens to.
3. Blindly broadcast **every bearer token** to all ASs; this can leak tokens to unintended domains, increase load, and create an oracle.
4. Trust `active=true` from any system without binding audience and issuer.
5. Use the API request host, caller-supplied `X-Tenant-ID` header, or email domain as issuer proof.
6. Treat two issuers sharing the same hostname but different paths as one issuer if the identifier contract distinguishes them.
7. Use a single shared cache keyed only by raw token while ignoring issuer/RS context.

### 7.3. Multi-tenant differs from multi-issuer

One AS may serve many tenants while having **a single issuer identifier** per contract. Conversely, an IAM platform may have **a separate issuer URI per tenant**.

Never directly equate "tenant ID = issuer" or "issuer = tenant". Define the relationship:

```text
issuer_id        -> miền phát hành được tin cậy
tenant_id        -> miền nghiệp vụ/cơ sở dữ liệu
audience         -> API đích
subject_id       -> principal trong namespace định danh
resource_policy  -> quyền trên từng đối tượng
```

A token with a valid issuer but wrong tenant must still be rejected per resource policy.

## 8. How do issuer confusion and token substitution work?

### 8.1. Bug accepting a token from another AS

Suppose the RS can accept tokens from AS A and AS B. AS A is permitted to grant `orders:read` for tenant A; AS B is only permitted for tenant B.

If the RS does not tie authorization decisions to the issuer:

1. An attacker has an active token from AS B.
2. The RS queries AS B or a gateway by mistake and receives `active=true`, `scope=orders:read`.
3. The RS ignores issuer/tenant and treats `sub=user-123` as if it were an AS A user.
4. The RS accesses tenant A data even though the token only represents a subject in domain B.

This is a **trust-boundary failure**: the token may be valid under issuer B yet invalid for tenant A actions/data. Bind issuer, audience, principal namespace, and business permissions.

### 8.2. `sub` collision across issuers

Issuer A and B can both issue `sub="user-123"`, yet those are **two distinct accounts**.

Wrong:

```text
principal_key = sub
# "user-123" từ issuer A và B bị gộp làm một
```

Better per contract:

```text
principal_key = (trusted_issuer_id, sub)
# Ví dụ:
# ("https://login.example.test/tenant-a", "user-123")
# ("https://login.example.test/tenant-b", "user-123")
```

The issuer/subject pair prevents merging identities across issuing domains. For client credentials, the principal identifier may need the form `(issuer, client_id)` or another trusted workload identifier, **never assuming a user `sub` exists**.

### 8.3. Never use a client-declared `iss` field

If the RS accepts:

```http
Authorization: Bearer opaque-token-from-as-b
X-Issuer: https://login.example.test/tenant-a
```

and permits the request merely because `X-Issuer` matches tenant A's issuer, an attacker can spoof the issuer. This header has no signature/evidence and is unrelated to real token verification. Even when `iss` metadata appears in introspection, the RS must check the **response source** and **trust contract** before using it.

## 9. Checking issuer in application code

Below is a decision layer **after calling introspection on a trusted endpoint**, not a complete OAuth library.

### 9.1. Configuration model

```typescript
type TrustedIssuer = {
  issuer: string;
  introspectionEndpoint: string;
  audience: string;
  requireIssuerField: boolean;
};

// Registry này phải đến từ cấu hình quản trị đáng tin,
// không được xây từ query/header do caller tự gửi.
const issuerRegistry: Record<string, TrustedIssuer> = {
  ordersPrimary: {
    issuer: "https://auth.example.test",
    introspectionEndpoint: "https://auth.example.test/oauth2/introspect",
    audience: "orders-api",
    requireIssuerField: false, // Chỉ được phép nếu hợp đồng AS bảo đảm issuer
  },
};
```

### 9.2. Evaluation rules

```typescript
type IntrospectionResponse = {
  active: unknown;
  iss?: unknown;
  aud?: unknown;
  scope?: unknown;
  sub?: unknown;
  client_id?: unknown;
  exp?: unknown;
};

type Decision =
  | { ok: true; issuer: string; subject?: string; clientId?: string }
  | { ok: false; reason: string };

function checkTokenMetadata(
  response: IntrospectionResponse,
  trusted: TrustedIssuer,
  requiredScope: string,
  nowSeconds: number
): Decision {
  if (response.active !== true) {
    return { ok: false, reason: "inactive_or_invalid_response" };
  }

  if (response.iss === undefined) {
    if (trusted.requireIssuerField) {
      return { ok: false, reason: "missing_required_issuer" };
    }
    // Chỉ chấp nhận khi token được xác minh qua endpoint
    // có hợp đồng giới hạn đúng issuer này.
  } else if (
    typeof response.iss !== "string" ||
    response.iss !== trusted.issuer
  ) {
    return { ok: false, reason: "issuer_mismatch" };
  }

  const audience = Array.isArray(response.aud)
    ? response.aud
    : typeof response.aud === "string" ? [response.aud] : [];

  if (
    !audience.every((v): v is string => typeof v === "string") ||
    !audience.includes(trusted.audience)
  ) {
    return { ok: false, reason: "audience_mismatch" };
  }

  if (typeof response.scope !== "string") {
    return { ok: false, reason: "missing_scope" };
  }

  const grantedScopes = new Set(
    response.scope.trim().split(/\s+/).filter(Boolean)
  );
  if (!grantedScopes.has(requiredScope)) {
    return { ok: false, reason: "insufficient_scope" };
  }

  if (response.exp !== undefined) {
    if (
      typeof response.exp !== "number" ||
      !Number.isFinite(response.exp) ||
      nowSeconds >= response.exp
    ) {
      return { ok: false, reason: "expired_or_invalid_exp" };
    }
  }
  // Nếu policy yêu cầu exp, hãy từ chối cả trường hợp exp bị thiếu.

  const subject =
    typeof response.sub === "string" ? response.sub : undefined;
  const clientId =
    typeof response.client_id === "string" ? response.client_id : undefined;

  return {
    ok: true,
    issuer: trusted.issuer,
    subject,
    clientId,
  };
}
```

**Limitations of the example:** The function above **does not** make network requests, verify TLS/AS, parse the full RFC 7662 schema, check sender-constrained tokens, or decide record-level permissions. Callers must ensure `response` was fetched **from the configured trusted endpoint**, the introspection request was authenticated, and the response corresponds to the token being checked. The function illustrates only part of the issuer/audience/scope/expiry logic.

**Specifically:** `requireIssuerField: false` is valid only when the **contract with the AS guarantees** the endpoint never confirms tokens from unintended issuing domains. Without this guarantee, require `iss` or an equivalent mechanism.

### 9.3. Selecting an issuer without relying on untrusted data

A simple architecture with one AS:

```typescript
// Chọn cấu hình tin cậy, không nhận issuer URL từ client.
const trusted = issuerRegistry.ordersPrimary;

// introspect(trusted.introspectionEndpoint, token, rsCredential)
// ... kiểm tra phản hồi và authorization
```

If an API supports multiple issuers, a verification-domain selection step may exist, but it must select **from an allowlist and by a designed context**, with corresponding issuer guarantees, never assembling endpoints from requests.

## 10. Tokens from the right issuer must still check audience and scope

One may encounter a token:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "scope": "billing:read",
  "aud": ["billing-api"],
  "client_id": "billing-web"
}
```

The issuer matches the trusted AS, yet the Orders API **must not** accept it because the token is intended for the Billing API. This is why issuer, audience, and scope have distinct responsibilities.

| Check | Role | What it does not prove |
| --- | --- | --- |
| **Issuer** | Issuing party belongs to an allowed domain | Whether the token is intended for this API |
| **Active** | AS considers the token active | That the client is authorized for all actions |
| **Audience** | Target API/RS permitted to use the token | Sufficient scope or record-level permission |
| **Scope** | Granted operations | Whether the caller has permission for a specific object/tenant |
| **Subject/client identity** | Verified identity per contract | That target data is owned by them |
| **Object/tenant policy** | Permission to access a specific object | Replacing token or issuer verification |

For example, a token from the right issuer, audience `orders-api`, scope `orders:read` must still be rejected when user A requests user B's order if policy forbids it.

### Issuer and expiration/revocation

With opaque tokens, the AS can change token or grant status; a fresh introspection may return `active: false` when the token expires or is revoked. Checking the issuer **does not replace** checking `active` and expiration.

Nor should one assume "valid issuer ⇒ all issued access tokens remain active". Revoked credentials must be rejected even while the issuer still exists and is trusted.

## 11. Comparing issuer checks for opaque tokens vs. JWTs

**JWT access tokens** under an appropriate profile carry `iss` in signed claims. The Resource Server must verify the signature using a trusted key for the right issuer, check allowed algorithms, issuer, audience, and expiration.

**Opaque access tokens** have no contract requiring readable claims. The RS queries the AS via introspection or an agreed trusted verification mechanism. `iss` in an RFC 7662 response is **optional**.

| Aspect | Opaque token + introspection | JWT access token |
| --- | --- | --- |
| Where RS gets issuer | From trusted endpoint config and `iss` if returned by AS | `iss` claim in JWT after verifying signature/key |
| Can issuer be read from token string? | Should not / no guarantee | Can read claim, yet **must not trust before verification** |
| Verification conditions | TLS + RS authentication + introspection response + issuer binding | Signature, key/algorithm, issuer, audience, expiration, token profile |
| Missing `iss` | Can be valid per RFC 7662; decided by contract | Usually invalid per JWT access token profile when `iss` is required |
| Early revocation | AS changes state; RS affected by cache TTL | Needs short TTL, denylist, or extra status checks if fast revocation required |
| Network dependency on cache miss | Usually yes | Usually less if RS already holds valid verification keys |
| Source confusion risk | Querying wrong AS / accepting wrong response / cross-issuer cache | Trusting keys not bound to issuer, accepting wrong issuer/audience |

**A JWT with `iss="https://auth.example.test"` forged by an attacker is untrusted** if the signature is invalid or the issuer/key mismatches. Similarly, a client-sent HTTP `iss` header is untrusted for opaque tokens.

### Watch out for issuer in Authorization Responses

**RFC 9207** defines an `iss` parameter in the **authorization response** of the OAuth Authorization Code Flow to help clients detect **authorization-server mix-up**. That is a **different context** from `iss` in an RFC 7662 introspection response.

Do not use `iss` from the OAuth client's callback as evidence replacing the RS verifying an opaque access token with the AS. The two checks protect different steps and components.

## 12. Introspection cache must bind the issuer

Caching introspection results reduces latency and AS load, yet wrong-namespace caching can lead to accepting tokens from an inappropriate issuer.

### 12.1. Context-correct cache keys

Do not merely use:

```text
cache_key = raw_access_token
```

Because:

- It easily leaks bearer tokens if cache keys appear in logs or monitoring tools.
- It fails to record which issuer/AS the result came from.
- It can mix results across Resource Servers or tenants with different policies.

An illustrative model:

```text
cache_key =
  trusted_issuer_id + ":"
  + resource_server_id + ":"
  + policy_version + ":"
  + hex(HMAC_SHA256(cache_secret, raw_access_token))
```

`trusted_issuer_id` must come from **trusted configuration/routing**, never from a client-populated issuer header. The cache key secret must be protected and have a rotation plan. If the AS authorizes introspection per RS, do not share results among unauthorized RSs without a trust contract.

### 12.2. TTL and revocation requirements

Suppose an active introspection response has `exp`:

```text
time_left = exp - trusted_now - safety_margin
effective_ttl = max(0, min(configured_ttl, time_left))
```

- If the token only has 8 seconds left and configured TTL is 30 seconds, the RS must not cache the active result past its validity deadline.
- If `exp` is missing, a tight TTL per AS contract must be used; never treat the token as infinite.
- If the issuer mismatches, **never cache as a reusable active result** at the current RS.
- Never turn timeouts/5xx into `active=true`.

If the AS revokes a token after the RS caches `active=true`, the RS may continue accepting the token until the cache TTL expires or is invalidated. **Revocation delay must be defined and measured**; a valid issuer does not eliminate cache staleness.

### 12.3. Invalidation by issuer

If an issuer is removed from the allowlist due to a security incident, waiting for tokens to expire is not enough. The RS must update policy and **invalidate caches/verification paths** tied to that issuer as required. Configuration and policy version should participate in cache decisions to avoid serving results under stale policies.

Blocking **an issuer** differs from revoking **a token**. An issuer compromise scenario may require rejecting all tokens from that issuer even if previously `active=true`.

## 13. Fault tolerance and response codes

In opaque token systems, introspection may sit on the critical path of API requests. Classify clearly:

| Situation | Classification | Typical RS behavior |
| --- | --- | --- |
| Missing/malformed Bearer token | Request lacks suitable credential | `401 Unauthorized`, Bearer challenge |
| AS returns HTTP 200 + `active=false` | Inactive token | `401 Unauthorized` |
| Token `active=true` yet `iss` differs from allowed issuer | Token unaccepted at RS | Reject, typically `401 invalid_token` per policy |
| Token `active=true`, right issuer but wrong audience | Wrong API context | Reject, typically `401 invalid_token` |
| Valid token but missing required scope | Insufficient operation permission | `403 Forbidden`, `insufficient_scope` |
| Valid token but no permission on resource | Missing business permission | `403` or `404` per policy |
| AS timeout/HTTP 5xx | Verification unavailable | Unexpired cache per policy or temporary error, usually `503` |
| Wrong RS introspection credentials | System/integration error | Do not authorize; fix config |
| Wrongly typed `active` or invalid JSON | Protocol response error | Do not authorize |
| Missing `iss` under mandatory contract | Issuer verification error | Do not authorize and alert integration error |

**Fail closed** is the default rule: when valid issuer/token evidence is lacking and no suitable cache exists, the RS does not let the request reach protected resources.

Example rejected token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Example insufficient scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
```

Introspection can return HTTP 200 with `active:false`; the HTTP code the RS returns to the OAuth client is **a separate interface**, and should never mechanically mirror HTTP 200 from the AS.

### Bounding retries

When the AS is unavailable, the RS should use finite timeouts, connection pooling, bounded retries with backoff and jitter when appropriate, circuit breakers, single-flight per token, and concurrency limits. When no unexpired cache exists, **never let requests through** just because the AS is failing.

If there are multiple issuers, an error from AS A must not become an excuse to send A's bearer token to AS B to "try whether it is valid".

## 14. Practical scenario: Orders API accepting tokens from two issuers

Suppose Orders API serves tenant A and tenant B:

| Tenant | Trusted issuer | Audience |
| --- | --- | --- |
| Tenant A | `https://login.example.test/tenant-a` | `orders-api` |
| Tenant B | `https://login.example.test/tenant-b` | `orders-api` |

Configuration and business policy determine how the RS selects the verification domain. Assume the tenant API route is established via a trusted context.

### Request from tenant A

Client calls:

```http
GET /tenants/tenant-a/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opaque-token-issued-for-tenant-a
```

The RS selects **issuer A** from the route/tenant config (established and protected), introspects with AS A, and receives:

```json
{
  "active": true,
  "iss": "https://login.example.test/tenant-a",
  "sub": "user-123",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

RS:

1. Verifies response came from trusted AS A endpoint, in issuer A context.
2. Confirms `active=true`.
3. Compares `iss` **exactly** against tenant A's configured issuer.
4. Checks `aud=orders-api` and scope `orders:read`.
5. Derives principal `(issuer A, user-123)`, checks permissions on tenant A and order 123.
6. Only when all pass, returns permitted data.

### Attacker tries using a tenant B token at tenant A

An attacker sends a token issued by AS B to the tenant A path. With a trusted design:

- The RS still selects tenant A's verification domain per resource policy.
- AS A may return `active:false` for token B.
- If AS A shares a database and returns `active:true` for token B with `iss=issuer B`, the RS detects the mismatch and rejects.
- If AS A omits `iss` while capable of confirming tokens across multiple issuers, the contract lacks sufficient evidence: **the contract/design must be fixed**, never treating B's active token as A's token.
- The RS does not switch over to introspect at AS B to make the attacker's token valid for tenant A's resource.

**An important detail:** the `tenant-a` path in the request is only the requested resource. The RS's selection of issuer A config may rely on the route, yet **the subject's permission for tenant A must still be verified separately**. A client cannot gain tenant A permissions merely by editing the URL.

## 15. Common mistakes and fixes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Checking only `active=true` on any endpoint | Accepts tokens from untrusted ASs | Pin AS/issuer allowlist and protect connections |
| Using `X-Issuer` or query `issuer` as introspection URL | Bearer token leakage, SSRF | Use only trusted endpoint configuration |
| Reading opaque string to find `iss` | Trusts unverified data | Introspect per contract with AS |
| Ignoring `iss` differing from expected issuer | Cross-issuer token substitution | Reject mismatches |
| Requiring `iss` even when AS never committed to return it | Unnecessary integration failure | Define contract; may use issuer-exclusive endpoint if guaranteed |
| Allowing missing `iss` on shared multi-issuer introspection without guarantees | Issuing domain confusion | Require issuer metadata or another routing/verification solution |
| Matching issuer by hostname only | Confuses path-based tenant issuers | Match exact issuer identifier |
| Equating `sub` across issuers | Merges distinct identities | Namespace by issuer + subject |
| Caching token metadata without issuer | Cross-issuer cache poisoning/confusion | Key cache by issuer/RS/policy |
| Allowing token with right issuer but wrong audience | Cross-resource token replay | Check `aud` independently |
| Allowing on AS timeout | Fail-open authentication | Use only valid cache or return error |
| Logging raw tokens to debug issuer | Exposes bearer credentials | Log request ID / safe fingerprint/HMAC |
| Automatically introspecting the same token at every AS | Broadcasts bearer tokens, increases load | Route based on trust context and allowlist |
| Confusing RFC 9207 authorization response `iss` with introspection `iss` | Uses evidence from wrong flow | Separate OAuth client flow and RS validation |

## 16. Implementation and testing checklist

### Configuration checklist

- [ ] Every RS has an **allowed issuer list** and corresponding audiences.
- [ ] Every introspection endpoint is pre-defined, uses HTTPS, and authenticates the RS.
- [ ] Policy for present/absent `iss` is documented per AS contract.
- [ ] Never use caller-supplied issuer URLs as targets to send bearer tokens.
- [ ] When multiple issuers exist, have a proper token–issuer binding method preventing token substitution.
- [ ] Principal/subject is namespaced by issuer, avoiding user confusion across tenants/ASs.
- [ ] Introspection cache keys include issuer/RS/policy, with tight TTL and invalidation capability.
- [ ] Active tokens still require audience, scope, and per-resource permissions.
- [ ] Introspection errors are never turned into `active=true`.
- [ ] Logs/tracing never expose tokens or RS credentials.

### Test matrix

| Case | Expectation |
| --- | --- |
| Issuer A token, introspect AS A, `iss=A`, `aud=orders-api`, sufficient scope | May proceed to evaluate resource permissions |
| Issuer A token, response `iss=B` | Reject issuer mismatch |
| Active token, missing `iss` yet required by contract | Reject |
| Active token, missing `iss` yet endpoint only confirms A per contract | May proceed |
| Active token, `iss` is array/object | Reject mistyped metadata |
| Response `active="true"` instead of boolean | Reject protocol-violating response |
| Response `active=false`, HTTP 200 | Token rejected |
| Token A sent to AS B under invalid context | Must not authorize resource A |
| Client sets `X-Issuer: A` | Never trust header |
| Client supplies `issuer_url` pointing to attacker domain | Never issue introspection request to attacker |
| Two issuers share `sub=user-123` | Never merge identities |
| Issuer A and B share host but differ in path | Distinguished per issuer config |
| Token with right issuer but Billing API audience | Orders API rejects |
| Token with right issuer, wrong scope | Reject |
| Token with right issuer, sufficient scope, wrong owner/tenant | Reject |
| AS timeout, cache TTL expired | Do not authorize |
| Token revoked after active cache | Reject within designed TTL/invalidation limit |
| Issuer removed from allowlist | Related cache no longer causes token acceptance |
| AS introspection endpoint changed | Use new endpoint only after trusted config update |
| AS metadata has issuer in RFC 8414 yet issuer mismatches expected | Do not accept metadata |
| Client Credentials Grant without user `sub` | Apply workload principal per contract |

### Self-check questions

1. Why cannot a trusted issuer be obtained by "decoding" an opaque token string?
2. Under RFC 7662, is `iss` required when `active=true`?
3. If an RS only accepts issuer A yet introspection returns `iss=B`, what must be done?
4. If introspection omits `iss`, when can an RS still verify safely?
5. How can two users with the same `sub` across two different issuers be confused?
6. Why is accepting `issuer_url` from a request and calling introspection an SSRF/token-leak risk?
7. Does a valid issuer replace audience and scope checks?
8. What contexts must an introspection cache include to prevent issuer confusion?
9. When the AS loses connectivity and the cache expires, how should the RS handle it?
10. What is the difference between `iss` in RFC 9207 and `iss` in an RFC 7662 introspection response?

## 17. Key Takeaways

**Checking the issuer with opaque access tokens is checking the trust boundary of the verifier and the issuing domain**, not decoding a token string. The Resource Server must connect to an **authorized Authorization Server/introspection endpoint**, check `active`, and if `iss` is present verify it per the issuer contract; **`iss` in RFC 7662 is optional**, so handling missing fields depends on guaranteed architecture rather than default assumptions.

When there are multiple issuers, a safe mechanism for selecting the verification domain is required, binding principals to the issuer namespace, protecting tokens from being sent to the wrong AS, and preventing cross-issuer cache mixing. **A valid issuer still does not replace audience, scope, expiration, revocation, or per-resource permissions**. When unable to verify a token due to AS failure or conflicting metadata, the RS must never open access on its own.

### Standard references

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` required, `iss` and other metadata optional.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS, RS, client, grant, and access token roles.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): `issuer` identifier and introspection endpoint metadata.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): definition of `iss` claim in JWT.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): authorization response `iss` to mitigate AS mix-up.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer tokens and Resource Server errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience identifiers.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): verifying issuer and claims in JWT access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security practices, token binding, and flows.
