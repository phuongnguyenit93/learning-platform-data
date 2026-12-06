# The sub Field

## 1. What question does `sub` answer?

In OAuth 2.0, a **Client** receives an access token from the **Authorization Server (AS)** and sends the token to a **Resource Server (RS)** to call an API. With an **opaque access token**, the RS usually cannot read the token string's contents to know who or which entity relates to the granted permissions. When the RS uses **OAuth 2.0 Token Introspection (RFC 7662)**, the AS can return metadata helping the RS verify the token, including **`sub`**.

**`sub` (subject)** is an **identifier of the subject that the token refers to**, as defined and managed by the AS. It can help the RS associate the token with an appropriate subject when deciding access rights, such as the user requesting to view an order. However, `sub` **does not by itself prove permissions**: a token tied to user A does not automatically allow A to access every resource.

Example where the RS receives an authenticated introspection response:

```json
{
  "active": true,
  "client_id": "orders-dashboard",
  "sub": "usr_a4c8",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

The RS can understand that **according to the AS**, the token is currently bound to subject `usr_a4c8`. To allow `GET /orders/42`, the RS still needs to know:

1. Whether the token is truly still active and the response came from a trusted AS.
2. Whether the token was issued for the right **orders-api** and is still within expiration.
3. Whether the token has scope `orders.read`.
4. Whether subject `usr_a4c8` in the right issuer/tenant context is allowed to read order 42.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the `sub` field must be understood together with **`active`, scope, audience, expiration, revocation, and caching**. Do not isolate `sub` from the remaining security constraints and treat it like a "login ticket".

## 2. How is `sub` standardized in RFC 7662?

RFC 7662 defines the introspection response as a **JSON object**. In a successful response, **`active` is the required field**. The **`sub` field is optional**, describing the subject of the token per the definition of the `sub` claim in **RFC 7519 (JWT)**.

Several properties to know:

| Property | Practical meaning |
| --- | --- |
| **Name** | `sub`, lowercase and exact field-name matching |
| **Data type** | JSON string; not an object, array, boolean, or number |
| **Role** | Identifier of the subject the token refers to |
| **Requirement** | **Optional** in every introspection response per RFC 7662 |
| **Uniqueness semantics** | Must be interpreted under **issuer** and AS–RS contract; not assumed globally unique across the Internet |
| **Sensitivity** | Can be identifying data or enable activity correlation, even if not an email/real name |
| **Authorization value** | An input for permission checks, **not a standalone allow decision** |

JWT's `sub` definition (RFC 7519) requires the subject identifier to be **locally unique within the issuer context or globally unique** by allocation method. String comparison must account for **case sensitivity**; do not alter casing, strip diacritics, or normalize values unless specified by the AS.

RFC 7662 does not require the AS to provide `sub` for every token. The AS may have no user subject, may wish not to disclose the subject to that RS, or may apply a different metadata contract. **The RS must not populate `sub` with `client_id`, `username`, or email merely because this field is absent.**

## 3. Distinguishing `sub` from Easily Confused Fields

| Field | Question answered | Does it replace `sub`? |
| --- | --- | --- |
| `active` | Does the AS consider the token active in the introspection context? | **No**. `active: true` does not identify the subject |
| `sub` | Which subject is the token associated with? | It is the subject identifier itself |
| `client_id` | Which OAuth Client was issued the token? | **No**. The client calling the API may differ from the represented user |
| `username` | Human-readable username, if provided by the AS | **No**. Can change, collide, or contain personal info |
| `scope` | Which operational scopes was the token granted? | **No**. Scope does not identify a user |
| `aud` | Which Resource Server/API is the token directed to? | **No**. Audience is the token recipient |
| `iss` | Which Authorization Server issued the token? | **No**, yet needed to scope the `sub` identifier namespace properly |
| `exp`, `iat`, `nbf` | Expiration time, issuance time, and valid-from time | **No**. These are time constraints |
| `jti` (if present) | Identifier of **the token**, when provided by AS per contract | **No**. Token ID is not subject ID |

A serious mistake is building a system like this: "The RS sees `client_id=orders-dashboard` so it treats every request as belonging to the dashboard's admin user." One Client can serve **thousands of different users**. Conversely, in machine-to-machine flows, there is not necessarily any human user directly tied to the token.

**`sub` is also not a bearer token.** A client might see a `sub` string when the AS discloses info in another context, yet merely knowing `sub` does not prove the caller holds a valid access token.

## 4. When is `sub` a user and when is it not?

Do not hardcode the definition `sub` = "currently logged-in user's ID". Subject meaning depends on **grant**, token, format profile, and AS policy.

### 4.1. Authorization Code Flow with a user

Suppose a user authenticates at the AS and authorizes `orders-dashboard` to view orders. The introspection response may contain:

```json
{
  "active": true,
  "client_id": "orders-dashboard",
  "sub": "usr_a4c8",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"]
}
```

Here `sub` can identify **the user**, while `client_id` identifies **the application**. The RS must check policies for both user and application when needed, not conflating the two fields.

### 4.2. Client Credentials Flow

In `client_credentials`, a Client typically requests a token using the authority **of the application or service itself**, without an interactive user step. Depending on the AS and token profile, the response may **lack `sub`** or contain a `sub` identifying the **Client/service principal** per contract.

```json
{
  "active": true,
  "client_id": "daily-report-job",
  "scope": "reports.generate",
  "aud": ["https://reports-api.example.test"]
}
```

The RS **must not** infer "logged-in user" from this token. User-facing routes need different policies from service-facing routes. If an AS sets `sub` equal to the Client identifier in a token type, that correspondence must still be **defined and verified by contract**, not assumed as a general rule of RFC 7662.

### 4.3. Delegation and token exchange

In multi-tier authorization systems, a token may be issued after a token exchange/delegation step. **Subject**, **Client**, and **actor/executor** can be distinct entities under the applicable profile. A single `sub` does not fully describe every delegation chain.

If an API needs to know *which service is acting on behalf of which user*, use the data/claims and policies standardized by the AS for that case. Never treat `client_id` as the actor or infer delegation chains from `sub` if the contract does not confirm it.

## 5. Processing Flow from Introspection to Resource Permission Decision

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant R as orders-api / Resource Server
    participant A as Authorization Server
    participant P as Kho chính sách và đơn hàng
    U->>C: Yêu cầu xem đơn hàng 42
    C->>R: GET /orders/42 + Bearer opaque token
    R->>A: POST /introspect, xác thực bằng credential RS
    A->>A: Kiểm tra token, grant, thời hạn và thu hồi
    A-->>R: active, sub, scope, aud và metadata được phép
    R->>R: Kiểm tra active, issuer, audience, scope, exp
    R->>P: Tra quyền của subject đối với đơn hàng 42
    P-->>R: Cho phép hoặc từ chối theo nghiệp vụ
    R-->>C: Dữ liệu hợp lệ hoặc lỗi tương ứng
```

**Two data sources serve two purposes**:

- **The AS** is the trusted source for issued tokens and token metadata, including `sub` when present.
- **The RS** is the enforcer of policy for specific resources; it may need to query its own database and policies.

For instance, `sub=usr_a4c8`, `scope=orders.read`, and `active: true` are not enough to return order 42. If the order belongs to another organization and this subject has no access permission, the RS must deny. This prevents object-level authorization flaws, commonly known as **Broken Object Level Authorization (BOLA)** when mishandled.

## 6. Introspection Responses With and Without `sub`

The RS sends the introspection request over HTTPS per RFC 7662:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_A&token_type_hint=access_token
```

A response with a subject:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "sub": "usr_a4c8",
  "client_id": "orders-dashboard",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

An **active response without `sub`**, which can fit the token type or AS policy:

```json
{
  "active": true,
  "client_id": "daily-report-job",
  "scope": "reports.generate",
  "aud": ["https://reports-api.example.test"]
}
```

A response for an inactive token:

```json
{
  "active": false
}
```

**HTTP 200 from introspection does not mean the token is allowed**; the RS must check `active`. When `active: false`, the RS must not reuse a `sub` previously stored from an earlier token to "rescue" the request. When the AS times out or returns an unauthenticated error, the RS **does not know** whether the token is active; never turn network failures into `active: true`.

Integer timestamps in the examples are **hypothetical Unix timestamps**, not recommended configuration.

## 7. The `sub` Contract Between AS and Resource Server

Because `sub` is optional, the RS must specify **when it is required** rather than checking arbitrarily on every token.

| API/route type | Illustrative `sub` constraint | Behavior when data is insufficient |
| --- | --- | --- |
| `GET /me/orders`, actions on behalf of user | `sub` must be a user identifier string from trusted issuer | **Do not grant access**; handle error per contract |
| `GET /orders/{id}` for staff | Needs `sub` mapped to an employee and permission on order | Reject if missing or mapping invalid |
| `POST /jobs/daily-report` dedicated to services | Policy can rely on `client_id`/service identity and token type, without forcing user `sub` | Do not synthesize a fake user to "satisfy" the route |
| Mixed API for users and services | Must separate principal types and policies for each type | Never fallback `sub \|\| client_id` |

The AS may provide different subject identifiers to different RS instances or Clients to reduce cross-tracking ability. Therefore, the contract needs to answer:

1. When does the AS return `sub`, and when does it intentionally omit it?
2. Does `sub` represent a user, a Client, or another kind of subject?
3. How is `iss`/issuer configured and is it sufficient to distinguish `sub` namespaces?
4. If multi-tenant, is `sub` unique across the entire issuer or must it be combined with tenant?
5. Is `sub` stable over time, per Client, or per RS? Can it be reassigned?
6. By what mechanism does the RS map subjects to internal users, and how are locked accounts handled?

Never treat "the AS usually returns sub" as a design guarantee. A field **optional by standard** can become **mandatory by route-specific contract**, which must be thoroughly tested.

## 8. Do Not Mix Identifiers Across Issuers, Tenants, and Clients

`sub` **is not a global identifier by default**. Two AS instances can both issue `sub=user-123` for two completely different people. Even a single AS serving multiple tenants can use different subject namespaces by design.

Example:

| Issuer | Tenant | `sub` | Guaranteed same person? |
| --- | --- | --- | --- |
| `https://auth-a.example.test` | `tenant-x` | `user-123` | No |
| `https://auth-b.example.test` | `tenant-x` | `user-123` | No |
| `https://auth-a.example.test` | `tenant-y` | `user-123` | Depends on AS identity contract |

If the RS looks up user data solely by `sub`, it can **confuse subjects across issuers/tenants**, causing data exposure. A safe approach is to use a **namespaced verified subject identifier**, such as `(trusted_issuer, tenant_if_needed, sub)`; combine tenant only when tenant is truly part of the namespace and has been reliably verified.

```text
KHÔNG AN TOÀN:
lookupUser(sub)

HỢP ĐỒNG RÕ RÀNG:
lookupUser({
    issuer: validatedIssuer,
    tenant: validatedTenantContextIfRequired,
    subject: validatedSub
})
```

**Do not take tenant solely from an arbitrary Client-sent header to scope `sub` ownership**. Tenant must be determined via a trusted mechanism: authoritative token metadata, authenticated API route, verified Client/tenant binding, or verified internal policy.

### Display names and emails are not safe subject keys

Emails can change, be reused, differ in normalization across systems, or be unverified data. `username` can collide and is human-readable. Never use email or display name in place of `sub` to link accounts simply because a value "looks like a user". If identity linking across AS instances is needed, there must be a **verified account linking workflow**, with dedicated constraints and auditing.

## 9. Stability, Pseudonyms, and Privacy Protection

A `sub` value like `usr_a4c8` does not reveal a user's name directly, yet it can still be a **pseudonymous identifier**: if it appears across multiple RS instances, logs, or analytics platforms, it can enable correlating activities back to the same subject.

In OpenID Connect, the AS/Identity Provider can use **public subjects** or **pairwise subjects** depending on configuration and sector identifier. Pairwise subjects reduce identity correlation across Clients belonging to different sectors. This is an identification mechanism with OIDC-specific rules, **not meaning every `sub` in OAuth introspection is automatically pairwise**.

Similarly, do not assume `sub` in an **OIDC ID token** and `sub` in **access token/introspection** can always be matched one-to-one across all profiles, Clients, and AS instances. If business logic requires linking, rely on **a specific identity verification contract**, not inferring from identical claim names.

Data protection measures:

- AS only provides `sub` to authorized RS instances that **genuinely need** this data.
- If an RS does not need to know the user and only needs scope for a service route, consider omitting the user `sub`.
- Do not place `sub` in public logs, high-cardinality metric labels, query URLs, or analytics tools beyond intended purpose.
- Apply access controls, retention periods, pseudonymization, and data deletion mechanisms per policy.
- Use dedicated correlation IDs for requests and investigations; do not use `sub` as a default system-wide tracing ID.

**Opaque tokens do not eliminate privacy concerns:** the token string may contain no PII, yet the **introspection response** can still reveal subjects and sensitive metadata.

## 10. Should the RS Trust `sub` in the Response?

Only when **the verification source and context are trusted**. An arbitrary `sub` field sent by the Client in the body, header, query, or unverified payload is not equivalent to `sub` from the AS.

```mermaid
flowchart TD
    A[Nhận opaque access token] --> B[Tra cache tin cậy hoặc introspect tại AS]
    B --> C{Xác minh thành công?}
    C -- Không --> X[Không cấp quyền]
    C -- Có --> D{active là boolean true?}
    D -- Không --> Y[Từ chối token]
    D -- Có --> E{Issuer, audience, hạn token và scope hợp lệ?}
    E -- Không --> Y
    E -- Có --> F{Route yêu cầu subject người dùng?}
    F -- Không --> G[Áp dụng chính sách cho Client hoặc service principal]
    F -- Có --> H{Có sub dạng chuỗi hợp lệ?}
    H -- Không --> Y
    H -- Có --> I[Ánh xạ subject theo issuer/tenant tin cậy]
    I --> J{Được phép trên tài nguyên cụ thể?}
    J -- Không --> Z[Từ chối truy cập]
    J -- Có --> K[Cho phép thao tác]
    G --> J
```

Checks at the RS:

1. Accept responses only from the **configured AS introspection endpoint**, over TLS with mutual authentication via the appropriate method.
2. Check HTTP status, response schema, and `active` as exact **boolean** `true`, never treating string `"true"` as valid.
3. Check issuer, audience, expiration, and scope per contract; if a required field is missing, **reject**.
4. If the route requires `sub`, verify it is a valid string per AS–RS rules and map it within the exact namespace.
5. Check **account status** and **data permissions** at an authoritative place, not relying solely on `sub` and scope.

Never infer "already know `sub` so another token with the same `sub` is also valid"; **each token has its own lifecycle**, and can differ in audience, scope, expiry, and revocation status.

## 11. Pseudocode Example Checking `sub` on API Calls

Suppose route `GET /orders/{id}` only permits tokens representing a user, with scope `orders.read` and audience `orders-api`:

```javascript
// Giả mã minh họa, không phải middleware production hoàn chỉnh.
async function authorizeOrderRead(request, orderId) {
  const token = parseBearerToken(request.headers.authorization);
  if (!token) return unauthorized();

  let metadata;
  try {
    // Sử dụng AS tin cậy hoặc cache introspection còn hạn,
    // tách theo issuer/RS/tenant theo hợp đồng.
    metadata = await introspectOrTrustedCache(token);
  } catch (err) {
    // Timeout/5xx là lỗi không xác minh được, không phải active=true.
    recordOperationalFailureWithoutToken(err);
    return serviceUnavailable();
  }

  if (metadata?.active !== true) return invalidToken();
  if (!validIssuerAudienceAndTime(metadata, {
    issuer: "https://auth.example.test",
    audience: "https://orders-api.example.test"
  })) return invalidToken();

  const scopes = new Set((metadata.scope ?? "").trim().split(/\s+/));
  if (!scopes.has("orders.read")) return insufficientScope();

  // Route này đòi hỏi user subject. Không dùng client_id thay thế.
  if (typeof metadata.sub !== "string" || metadata.sub.length === 0) {
    return invalidTokenForThisContract();
  }

  const tenant = resolveVerifiedTenantContext(request, metadata);
  const principal = await mapExternalSubject({
    issuer: metadata.iss, tenant, subject: metadata.sub
  });
  if (!principal || principal.disabled) return forbidden();

  // Scope không thay thế quyền đọc đơn hàng cụ thể.
  if (!(await canReadOrder(principal, orderId))) return forbidden();
  return loadOrderForAuthorizedPrincipal(principal, orderId);
}
```

This is a logic example. Real implementations need to add length/type limits on `sub`, exact semantic claim matching, cache protection, sender-constrained tokens if applicable, and consistent HTTP error handling. `resolveVerifiedTenantContext` and `mapExternalSubject` **must not** rely on an arbitrary Client-provided user ID.

Without a contract for reliable subject mapping, the RS **should not assume `sub` is a direct primary key of the users table**. The mapping method and disabled-subject handling must be specified.

## 12. Introspection Caching and the Risk of Stale `sub` Data

The RS can cache introspection responses to reduce latency. However, cached `sub` is a **metadata snapshot**, not a permanent confirmation of the user or permissions.

| Situation | Risk | How to handle |
| --- | --- | --- |
| Token revoked at AS while RS still caches `active: true` | RS may accept token until TTL expires | TTL per revocation budget, invalidation mechanism if available |
| User locked while account data at RS is still cached | Business policy may not reflect new state yet | Check principal status and use appropriate separate TTL |
| Two issuers share `sub=user-123` | Identity mix-up if cached by `sub` | Cache by token and trusted issuer/context |
| Two tenants share identical `sub` | Cross-tenant access if mis-mapped | Bind verified tenant namespace, test isolation |
| New token after refresh shares `sub` | May have different scope/audience | **Do not reuse old token metadata** |
| AS returns different `sub` per RS/policy | Mixing metadata across callers | Cache key considers RS identity/caller and policy when needed |

A positive TTL policy:

```text
if response.active != true:
    do_not_authorize()

remaining = response.exp - now  # nếu exp có và hợp đồng cho phép
ttl = min(configured_max_ttl, remaining, other_security_limits)
cache_verified_metadata_by_token_issuer_and_rs_context(ttl)
```

If `exp` is missing, the RS needs a separate contract for lifetime and TTL; if `exp` is mandatory per RS policy, reject. Never extend TTL after AS disconnects. **Caching `sub`/account mappings may have a different policy from introspection caching**, yet both must prevent revoked permissions from persisting past security limits.

## 13. `sub`, Token Revocation, and Locked Accounts

One user can hold many access tokens (differing in Client, audience, scope, and expiration). Knowing only the same `sub`, the RS **cannot itself determine** which token was revoked, which grant remains valid, or which Client was authorized.

```text
Token A: sub=usr_a4c8, aud=orders-api, scope=orders.read, active=true
Token B: sub=usr_a4c8, aud=billing-api, scope=billing.read, active=true
Token C: sub=usr_a4c8, aud=orders-api, scope=orders.write, active=false
```

Three tokens share `sub` yet have different usage conditions. If the RS uses Token A's verification result to accept Token C, it has **bypassed Token C's revocation status**.

The AS can revoke a single token, a refresh-token family, an authorization grant, or a Client's permissions depending on policy. A locked user account may also stop the AS from issuing new tokens, yet **how already-issued access tokens are invalidated must be designed and tested**, not inferred solely from `sub`.

Revocation detection latency at the RS can depend on introspection caching and state synchronization. When fast blocking is required, measure from **when the AS commits revocation** to **the last time any RS still accepts the token**; do not look only at the AS database.

## 14. Protecting Privacy When Handling and Logging `sub`

Although `sub` is usually a technical code, it can enable correlating user behavior. Personal data access control and security must also apply to pseudonymous identifiers.

| Surface | Risk | Countermeasure |
| --- | --- | --- |
| **API Logs** | Full request logs store `sub` and resource URLs | Log request ID, decision type, and minimal information |
| **APM/tracing** | `sub` placed in span attributes across the system | Redact/pseudonymize and restrict access |
| **Metrics** | `sub` as high-cardinality label and tracking risk | Aggregate only by error group, route, RS |
| **Introspection cache** | `sub` and token metadata exposed from cache | TTL, access control, key and cache-key protection |
| **Client error responses** | API returns identity mapping details, internal subject | Return concise errors, do not disclose sensitive metadata |
| **Admin/debug tools** | Uncontrolled `sub` lookups | RBAC, audit, purpose limitation, and retention period |

When correlating events for investigation, use **request correlation IDs**; if using a pseudonymous identifier derived from `sub`, protect the key or derivation rule and control cross-correlation ability. Avoid writing **raw access tokens**, refresh tokens, full introspection responses, or RS credentials to logs.

## 15. Common Mistakes When Using `sub`

1. **"`sub` is always an email."** No. It is a subject identifier; email is not a required format and is usually unsuitable as a stable key.
2. **"`sub` always represents a human user."** No. For machine-to-machine, the AS may omit `sub` or use a service/client identifier per contract.
3. **"`sub` and `client_id` are the same."** No. `client_id` identifies the Client; `sub` identifies the token's subject.
4. **"`active: true` means user identity was authenticated for login."** No. OAuth access tokens serve API authorization; OIDC has a separate identity mechanism when needed.
5. **"Same `sub` across two issuers means the same person."** No. Issuer namespace, and tenant if needed, must be preserved.
6. **"A route missing `sub` can automatically use `username` or email."** Not without a verified mapping contract.
7. **"Having `sub` grants permission to read every record of that subject."** No. The RS still checks resource ownership and business policy.
8. **"Can use `sub` as a shared cache key for all tokens."** No. Each token has distinct lifetime, scope, audience, and status.
9. **"`sub` is not PII because it is just a code."** Cannot be asserted. It can enable activity correlation or indirect identification.
10. **"If introspection returns `active:false`, recover `sub` from old cache."** Wrong. Stale metadata does not turn an inactive token into a valid one.

## 16. Testing the `sub` Contract for the Resource Server

| Situation | Mock data | Expected outcome |
| --- | --- | --- |
| Valid user token | `active:true`, `sub` string, right issuer/audience/scope | RS proceeds to resource permission checks |
| User token missing `sub` | `active:true` yet no `sub` | Route requiring user subject must reject |
| Wrongly typed `sub` | `sub` is object, number, or array | Do not coerce into identity; fail closed |
| Two issuers collide `sub` | Different `iss`, same `sub` | Do not map to same user without verified account linking |
| Two tenants collide `sub` | Tenants A/B share same subject string | No cross-tenant access |
| Token belongs to Client distinct from user | `client_id=app-x`, `sub=user-y` | Do not confuse Client with user |
| Service token without user subject | `client_credentials`, valid `client_id` | Only valid service routes process per separate policy |
| Right `sub` but wrong audience | Token issued for another API | RS rejects token |
| Right `sub`, right audience, missing scope | Lacks `orders.write` | RS disallows write operation |
| Right `sub`, valid scope, does not own record | User A requests User B's order | RS denies object access |
| Token revoked | AS returns `active:false` | RS rejects, does not reuse stale cached `sub` |
| AS timeout and cache TTL expired | No unexpired trusted metadata | Fail closed, report appropriate service error |
| Different `sub` per RS/issuer policy | AS returns pseudonymous subject per context | Cache/mapping does not mix metadata across RSs |
| Account locked after token issuance | Principal status changes | RS blocks per policy and committed latency limit |
| Data leak via logs | Successful/failed requests | Never log raw tokens, introspection bodies, or unnecessary `sub` |

When testing, use **mock AS instances returning varied introspection responses** and integration tests with a real AS to verify data types, optionality of fields, identity mapping semantics, RS privileges, and cache effects. Tests checking only that `sub` "exists" are insufficient.

## 17. Case Study Exercise: Two Organizations, One Subject String

Suppose a commerce platform serves two organizations A and B. Both use an identity system with string `sub="user-123"` in two different namespaces. The `orders-api` API has endpoint `GET /orders/{id}`.

**Flawed design:**

```text
subject = introspection.sub
user = users.find_by_external_subject(subject)
return orders.find_by_id(orderId) if user exists
```

This design ignores issuer/tenant and fails to check whether the user has permission for `orderId`. A user token in organization B could be mistakenly mapped to an account in organization A.

**Solution approach:**

1. Verify `active`, issuer, audience, expiration, and scope from trusted metadata.
2. Determine the verified tenant via AS/RS contract and API route.
3. Map `(issuer, tenant, sub)` to the corresponding internal principal, when tenant is part of the real namespace.
4. Check principal status, organization membership, and permission to read the specific order.
5. Never take subject/tenant from arbitrary headers as an identity source.
6. Test identical `sub` across two issuers, across two tenants, and after permission revocation events.

The key is not "stuffing as many fields into the cache key as possible", but that **every identifier must be interpreted and verified within the right namespace and right policy**.

## 18. Self-Check Questions

1. According to RFC 7662, is `sub` mandatory in every introspection response? Which field is mandatory?
2. How does `sub` differ from `client_id`, `username`, `aud`, and `scope`?
3. Why does `sub` of an access token using `client_credentials` not necessarily point to a human user?
4. If two AS instances both return `sub="user-123"`, are they guaranteed to refer to the same person?
5. When can a route treat `sub` as mandatory data even though RFC 7662 defines it as optional?
6. Why should `sub || client_id` not be used as a fallback in a route requiring a user subject?
7. Does an opaque token containing no PII eliminate all risk of leaking `sub` via introspection?
8. Why must the RS still check scope, audience, and record permissions when it already has `active:true` and `sub`?
9. If the AS revokes a token, can a cached `sub` prove that the token is still usable?
10. Are `sub` of an OIDC ID token and `sub` of introspection guaranteed to be linked in every AS?
11. What bugs can a shared introspection cache across multiple RSs/tenants cause when handling `sub`?
12. When unable to reach the AS and cache TTL has expired, how should the RS handle a request with a previously seen subject?

**Takeaway:** In **OAuth 2.0 Token Introspection (RFC 7662)**, **`sub` is an optional field describing the token's subject**, not an email, `client_id`, or standalone proof of access rights. The Resource Server only uses `sub` from **verified metadata**, inside the **contractual issuer/tenant namespace**, and always checks **`active`, scope, audience, expiration, revocation status, and permissions on specific resources**. With opaque tokens, introspection helps the RS obtain accurate metadata, yet metadata can be sensitive, caches can be stale, and AS errors are never a reason to grant access on your own.
