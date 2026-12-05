# Non-Self-Describing Tokens

In OAuth 2.0, an **opaque access token** is an access token from which the recipient—especially the **Resource Server** (API)—cannot independently infer reliable information about the subject, access permissions, or validity period by reading the token string. This property is often called **non-self-describing**. To decide whether to accept a request, the Resource Server needs a trusted verification mechanism, commonly **token introspection** with the Authorization Server.

This is the core characteristic of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module: understanding opaque access tokens, distinguishing them from JWTs, and designing verification, `scope` and `audience` controls, expiration, revocation, caching, and error handling so that unintended permissions are never granted.

## 1. What Does “Non-Self-Describing” Mean?

Suppose a client sends a request:

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_H7nTq4R8v2Kx...
```

To the Resource Server, `opq_H7nTq4R8v2Kx...` is merely a **value representing access rights**. That string does not reliably tell the API:

- **Who** is the authorized subject (`sub`), or which application the token was issued to (`client_id`)?
- **What can it do** (`scope`), on **which resource** (`audience`)?
- Is the token **still valid**, or has it expired, been revoked, or not yet reached its valid start time?
- Was the token issued by a **trusted Authorization Server**?

An opaque token may be generated as a high-entropy random string, serve as a lookup key to a record on the Authorization Server side, or have an internal structure understood only by the issuer. Therefore, **opaque describes how the Resource Server uses the token**, without requiring the token to have a specific random string format. Even if the token appears to contain data, the API must not use self-decoded data as the basis for granting access if the system contract defines it as an opaque token.

Conversely, **JWT (JSON Web Token)** is a structured token format. With a *JWT access token* configured for local verification, the Resource Server can read claims and verify the signature, issuer, audience, and expiration according to its policy. Merely **decoding a JWT payload** without verifying the signature and usage conditions also does not prove the token is valid.

> **Important distinction:** “Non-self-describing” does not mean “has no metadata”. Metadata can exist at the Authorization Server; it is just that the access token string **does not itself supply the Resource Server with trusted proof** of that metadata.

## 2. Three Roles and Trusted Information Sources

In the order service example:

| Component | Role | Information and responsibilities |
|---|---|---|
| **OAuth Client** | Web/mobile app or backend calling the API | Obtains an access token through an appropriate OAuth flow and sends the token in `Authorization: Bearer ...`. The client does not self-assert that the token is valid. |
| **Authorization Server (AS)** | Token issuer and manager | Associates the token with subject, client, scope, audience, expiration time, revocation status; provides policy-based checking. |
| **Resource Server (RS)** | Orders API | Checks the token using a trusted source, then applies **the API's own authorization rules** for the specific action and resource. |

For example, the record associated with an opaque token at the Authorization Server might carry attributes such as:

| Attribute | Illustrative value | Meaning |
|---|---|---|
| `sub` | `user-123` | Associated user/subject |
| `client_id` | `storefront-web` | Application that was issued the token |
| `scope` | `orders:read orders:write` | Granted scope-level permissions |
| `aud` | `https://api.example.com/orders` | Target API permitted to receive the token |
| `exp` | Expiration timestamp | Usage time limit |
| revocation status | Not revoked | A factor determining current validity |

These values are **illustrative examples**, not content visible inside the opaque token string. To verify, the RS can call an introspection endpoint belonging to a trusted AS, for example per **RFC 7662 — OAuth 2.0 Token Introspection**. Other implementations may use a shared session store or an internal verification mechanism, but must still clearly define which party is authorized to answer “is this token valid”.

## 3. Verification Flow via Introspection

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server (Orders API)
    C->>AS: Xin quyền qua luồng OAuth phù hợp
    AS-->>C: opaque access token
    C->>RS: GET /orders/ord-42 + Bearer token
    RS->>AS: POST /introspect (token, xác thực RS)
    AS-->>RS: active, scope, aud, exp, sub... (nếu được phép)
    RS->>RS: Kiểm tra hiệu lực và chính sách truy cập
    alt Đủ điều kiện
        RS-->>C: 200 OK + dữ liệu được phép
    else Không đủ điều kiện
        RS-->>C: 401/403 theo nguyên nhân
    end
```

The flow above represents the case where **no valid verification result exists in the cache**. When caching is used, the RS may skip the introspection call for some requests, but must accept limits on token revocation detection delay.

A point to observe is that the AS returns metadata over a **protected backend channel**; the client only carries the token and does not self-supply `scope`, `sub`, or `aud` for the API to trust. The RS does not grant access simply because it receives HTTP 200 from the introspection endpoint: the RS must evaluate the **content** and permissions for the current endpoint.

### Example Introspection Request

```http
POST /introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <thong-tin-xac-thuc-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_H7nTq4R8v2Kx...&token_type_hint=access_token
```

In the example, the RS authenticates to the AS using a method configured between the two parties; HTTP Basic is only **one illustrative choice**. Real implementations can also use mTLS or another suitable client authentication method. Transmit tokens over TLS, and do not put real credentials or tokens in documentation or logs. `token_type_hint` helps the AS quickly find the token type but is only a **hint**, not proof that the token is of that type.

When the token is active and the RS is permitted to view the relevant fields, the AS may return:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "user-123",
  "scope": "orders:read orders:write",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "exp": 1924992000
}
```

This is **illustrative** data, where `exp` is a Unix timestamp (seconds). According to RFC 7662, `active` is the core field; many remaining fields are **optional**, depending on token type and the AS's data disclosure policy. Do not assume every introspection system returns all fields in this example.

For a token that is no longer active or whose information disclosure is not permitted, the response usually takes the form:

```json
{
  "active": false
}
```

An `active: false` result can stem from the token not existing, being expired, being revoked, or not being recognized in the query context. The RS should not speculate on the detailed reason from this minimal response. More importantly, **timeouts, HTTP 5xx, or RS-to-AS authentication errors are not equivalent to `active: false`**: those are verification errors that the system must handle explicitly per its fault-tolerance policy.

## 4. `active: true` Is a Necessary Condition, Not Sufficient to Grant Access

In an API system, verifying token validity and **authorizing a specific action** are two separate steps.

Suppose the request is `GET /orders/ord-42`:

1. **Validity:** introspection returns `active: true`; if `exp`, `nbf`, and related timestamps exist, the RS checks them further per the contract with the AS and API policy.
2. **Issuer and trust context:** metadata comes from the exact configured AS; if there are multiple tenants/issuers, do not let one tenant's token be mistakenly verified through another tenant.
3. **Audience:** the token must be intended for Orders API. A token issued specifically for Billing API must not be used at Orders API even if still `active`.
4. **Scope:** the read-order endpoint requires `orders:read`; the modify-order endpoint needs an appropriate permission such as `orders:write`.
5. **Resource-level authorization:** even with `orders:read`, the API still needs to check whether `user-123` has permission to view `ord-42` (order owner, staff role, organization relationship...).

Examples:

| Verification result | Request | Decision |
|---|---|---|
| `active: true`, valid `aud`, has `orders:read`, permitted to view `ord-42` | `GET /orders/ord-42` | Allow |
| `active: true`, valid `aud`, only has `orders:read` | `DELETE /orders/ord-42` | Deny due to missing required permission |
| `active: true`, `aud` only for Billing API | `GET /orders/ord-42` | Deny due to wrong audience |
| `active: true`, right scope, but `ord-42` belongs to someone else | `GET /orders/ord-42` | Deny per resource policy |
| `active: false` | Any protected API | Reject token |

In the Bearer protocol, an invalid token usually leads to **401 Unauthorized** with `WWW-Authenticate: Bearer` and an appropriate error code; a valid token lacking scope can lead to **403 Forbidden** with `insufficient_scope` (RFC 6750). Specific status codes must be consistent with API policy, while never turning missing scope or wrong audience into default access.

> **Trust boundary:** `scope` describes the types of operations authorized, whereas `aud` specifies where the token can be used. Neither field replaces permission checks on individual business records.

## 5. Why Do Opaque Tokens Differ from JWT Access Tokens?

| Aspect | Opaque access token (verified by introspection) | JWT access token (verified locally) |
|---|---|---|
| Readable data at RS | Cannot self-infer reliable claims from the token string | Can read claims after parsing JWT structure; must **verify signature and claims** before trusting |
| Source of validity decision | AS or authoritative token-checking service | Valid signature, claims, and verification policy at RS; may be combined with status lookup |
| Connectivity requirement at check time | Usually must connect to AS on cache miss | Can check offline if required keys/policies are already available |
| Revocation before expiration | AS can return `active: false` on next introspection; caching creates delay | Signature checks alone do not know the token was revoked; requires extra mechanisms if early revocation is needed |
| Operational cost | Introspection traffic, RS auth, latency, and AS availability | Key management, claim checking, key rotation; avoiding accepting wrong algorithms or issuers |
| Information exposure to token holder | Usually little directly readable data from the token | Standard signed JWT payloads can be read by the holder; not encrypted by default |

One should not use the number of dot-separated segments or Base64-decodability to infer that a token is "definitely valid". **JWTs can also be introspected**, and a system can combine access token types per recipient. The selection criterion is the **verification contract and trust model** between AS and RS, not just the outward appearance of the token string.

## 6. Expiration, Revocation, and Caching: The Freshness Trade-Off

**Expiration** is a time-based validity condition. **Revocation** is a decision to terminate validity early, such as when a user logs out of a session, an administrator disables permissions, or token exposure is suspected. With opaque tokens, the AS can reflect changes in introspection results, yet the RS only sees the new state **when it actually checks again**.

Example of a token with 10 minutes remaining, revoked at 10:03:

| Verification method | When RS learns the token was revoked |
|---|---|
| Introspection on every request | On the very next AS call, provided the AS updated state and connectivity works |
| Cache `active: true` result for 30 seconds | Can lag up to roughly 30 seconds after the last verification, if no active cache clearing exists |
| 5-minute cache | Window accepting the revoked token can stretch to nearly 5 minutes |

Therefore, **caching increases performance and reduces AS dependency**, in exchange for a **window accepting stale state**. This is a security and product decision that must be made deliberately.

A basic strategy:

```text
cache_key = hash_an_toan(issuer/tenant + token + ngu_canh_kiem_tra)

neu co cache entry va chua het TTL:
    dung ket qua introspection da cache
nguoc lai:
    goi introspection qua kenh da xac thuc
    neu AS loi/mat ket noi: xu ly loi xac minh, khong tu cho phep
    neu active == false: tu choi token
    neu active == true: cache trong gioi han TTL duoc phep

sau do luon kiem tra aud, scope va quyen nghiep vu cho request hien tai
```

Points to finalize during implementation:

- **TTL limit:** one can set `TTL = min(policy_TTL, remaining_time_to_exp)` if `exp` is available and trusted; do not keep active entries past token expiration. If the AS does not return `exp`, a clear short TTL policy or no caching is needed.
- **Context separation:** caches must distinguish AS/issuer, tenant, and introspection context if these factors affect results. A token accepted at one API is not automatically accepted at another.
- **No secret leakage:** do not put raw bearer tokens into logs, metric labels, or error messages. If cache lookup keys are needed, use a suitably protected hash function and protect cache memory like sensitive data.
- **Negative result caching:** `active: false` can be cached very briefly if justified by load/performance, but do not mistakenly cache network errors, HTTP 5xx, or auth failures as revoked tokens.
- **Revocation events:** for systems needing near-instant revocation, consider event-driven cache deletion, lowering TTL, or re-checking on sensitive actions. Do not describe a 30-second cache as “instant revocation”.

### When the Authorization Server Is Unavailable

If introspection times out or the AS returns errors, the RS **does not have sufficient fresh evidence** to assert the token is valid. For systems requiring high security, the default is **fail closed**: do not grant access when unable to verify; depending on design, return temporary service errors and apply bounded retries, timeouts, and circuit breakers to prevent congesting the system.

If an API proactively uses **unexpired cached results**, the API is relying on a previously verified decision, with a defined stale window. Allowing **stale after TTL expiration** is an additional risk policy that should only apply when explicitly designed and approved, bounded, and not used for sensitive operations. Regardless of choice, **AS failure is not proof of a valid token**.

## 7. Protecting Tokens and the Introspection Endpoint

Opaque tokens help prevent APIs or token holders from reading metadata directly from the token string, but **do not inherently prevent theft or replay**. With bearer tokens, anyone holding the token string can generally try using it until the token expires, unless the system adds an appropriate holder-binding mechanism.

Measures that need to accompany opaque access token design:

1. **Issue unpredictable tokens:** handle-style tokens need sufficiently large entropy, generated by a secure random number generator; do not use incrementing numbers or user info as guessable tokens.
2. **Protect transit and storage:** always use TLS; restrict storing bearer tokens in easily exposed places; do not output tokens in URLs/query strings or system logs.
3. **Protect the introspection endpoint:** only authorized RSs/clients may query; authenticate callers, grant metadata viewing permissions as needed, and rate-limit to prevent token probing or AS overload.
4. **Bind the right issuer and resource:** the RS trusts the configured AS, checks audience, and does not accept tokens from another environment/tenant just because the AS returns `active: true` in an inappropriate context.
5. **Non-leaking monitoring:** measure introspection latency, cache hit rates, verification errors, and rejection counts; use error codes/correlation IDs instead of logging raw tokens.

Systems with stronger anti-replay requirements can consider **sender-constrained access tokens** (such as mTLS-bound or DPoP when components support them). This is a separate security axis from whether a token is self-describing.

## 8. Scenario Example: Same Token, Two Different APIs

A sales application receives an opaque access token issued for `https://api.example.com/orders` with `orders:read`. The application calls:

```http
GET /orders/ord-42
Authorization: Bearer opq_H7nTq4R8v2Kx...
```

Orders API introspects the token, receives `active: true`, matching audience, `orders:read` present, and then checks that `ord-42` belongs to a user permitted to view it. The request can succeed.

Later, the application accidentally uses this exact token to call:

```http
GET /billing/invoices
Authorization: Bearer opq_H7nTq4R8v2Kx...
```

Even if Billing API could receive `active: true` from the AS, the API must still **reject** it when the token is not intended for Billing API; `active` does not grant permission to use the token across all services. If the token is revoked, the next check at Orders API must see `active: false`, barring the designed delay due to caching.

This scenario demonstrates three decision layers: **AS confirms token status → RS checks audience/scope → business logic checks permission on specific data**. Missing one of the three layers can lead to over-privileged access.

## 9. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| “An opaque token contains no information.” | The token does not itself provide **trusted metadata to the RS**; the AS can still manage metadata attached to the token. |
| “Just having a properly formatted token string makes it valid.” | Format cannot confirm status, issuer, audience, or access permissions. |
| “`active: true` means any endpoint can be called.” | Audience, scope, and resource policies must still be checked. |
| “When a token is revoked, caches automatically recognize it immediately.” | Caches may retain the old active result until TTL expires or it is actively invalidated. |
| “Introspection returned an error so let it through to keep uptime.” | A verification error is an uncertain state; it must not be turned into granted access. |
| “JWT is always safer because it checks offline.” | Each approach has different trade-offs; JWT requires verifying signatures/claims and separate mechanisms if early revocation is needed. |

## 10. Self-Check Exercise

**Scenario:** A Resource Server receives an opaque token; introspection returns `active: true`, `scope: "reports:read"`, `aud: "https://api.example.com/reports"`; the called endpoint is `POST /reports/export`, requiring `reports:export`. The token is cached for 60 seconds and revoked by the AS after 5 seconds.

- **Should `POST /reports/export` be allowed?** No. The token lacks the `reports:export` scope; `active: true` does not replace permission checks.
- **If the API only checks `active`, where is the bug?** In the endpoint-level authorization step; the RS is bypassing the permission boundaries granted by the AS.
- **If the token is revoked, how long can the RS continue considering the token active?** Until the cache entry is refreshed, up to approximately 60 seconds from when the cache entry was created in the hypothetical scenario, unless there is an early cache-clearing mechanism or shorter token expiration.
- **What happens if the AS loses connectivity after the cache expires?** The RS has no fresh verification result; by default it denies access and handles it as a verification error per the API's fault-tolerance policy.

## Key Takeaway

Opaque access tokens are **non-self-describing to the Resource Server**. The recipient cannot decide access permissions solely by reading the token string. Introspection provides status and metadata from a trusted source, yet **validity verification** and **per-request authorization** must still be combined. Choosing cache TTL, handling revocation, and behavior when the AS fails directly determine the latency, availability, and security boundaries of the system.

**Foundational reference documents:** [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662), [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750), [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
