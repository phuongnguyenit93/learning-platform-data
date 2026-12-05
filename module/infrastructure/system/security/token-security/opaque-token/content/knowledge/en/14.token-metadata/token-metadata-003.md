# Client Identifier

**Chapter:** Token metadata  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In OAuth 2.0, a **Client application** is an application that requests or uses access to protected resources. A **Client identifier (`client_id`)** is the identifier that the **Authorization Server (AS)** assigns to a Client upon registration, helping the AS identify which application is participating in an authorization transaction. With an **opaque access token**, information about the Client associated with the token usually resides in server-side AS metadata and can be provided to the **Resource Server (RS)** through **token introspection (RFC 7662)**.

**Most important point:** `client_id` indicates *which Client is associated with the token according to AS data*, **not** proof that the party sending the HTTP request is actually that Client. `client_id` is also not a password, not a user identifier, and does not replace `active`, `scope`, or `aud` in authorization decisions.

This lesson analyzes the meaning and lifecycle of `client_id`, how this field appears in introspection responses, trust boundaries among Client–AS–RS, how to protect multi-Client/multi-tenant systems, and common design mistakes that lead to improper authorization.

## 1. What is `client_id` and who issues it?

Under **RFC 6749, Section 2.2**, the AS issues a **client identifier** to a registered Client. This is a string representing registration information managed by the AS. It must be **unique within the AS** and **is not a secret**; `client_id` alone must never be used as a Client authentication method.

Suppose an order system has three applications:

| OAuth Client | Illustrative `client_id` | Purpose |
|---|---|---|
| Order management web backend | `orders-web` | Requests tokens to call `orders-api` on behalf of staff. |
| Mobile application | `orders-mobile` | Requests permission to read order data on a phone. |
| Automated reconciliation service | `reconciliation-service` | Uses `client_credentials` to call APIs under the service's permissions. |

These values are registration examples in an AS; **OAuth does not mandate** that a Client be named in the style `orders-web`. An AS can generate random values or configure them per system, provided uniqueness, size limits, and Client management policies are met.

### `client_id` differs from `client_secret`

| Property | `client_id` | `client_secret` |
|---|---|---|
| Role | Registered **identifier** of the Client. | Can be an **authentication secret** of a confidential Client. |
| Is it a secret? | **No.** | **Yes**, when the Client has an AS-issued secret. |
| Can appear in authorization request? | Yes, typically the `client_id` parameter. | Do not put in URLs or frontend code. |
| Proves Client identity on its own? | **No.** | Only when used with the registered authentication mechanism combined with AS verification. |
| Can an SPA/native app keep it safe? | Can be used as a public identifier. | A secret embedded in JavaScript/mobile packages cannot be treated as secret. |

A **Confidential Client** can use secret authentication, private-key JWT, or another AS-accepted mechanism. A **Public Client** such as an SPA/native app cannot safely hold static credentials; it typically uses **Authorization Code + PKCE** to protect code exchange. **PKCE does not turn a public Client into a confidential Client.**

## 2. Where does Client identifier appear?

In a single opaque access token issuance, the same `client_id` can appear in several contexts, but **each place carries a different role**.

| Location | Data | Meaning |
|---|---|---|
| **Client registration** | AS stores `client_id` with redirect URIs, grant types, and policies. | Defines an application's configuration. |
| **Authorization request** | `client_id=orders-web`. | Client states which application is requesting authorization; AS checks config/grant. |
| **Token request** | `client_id` in body or inside Client auth, depending on Client type/method. | AS verifies the code/grant is bound to the right Client, and authenticates confidential Clients when needed. |
| **AS-side token metadata** | `client_id` linked with the issued token. | Enables AS to trace the Client, apply policies/revocation, and serve introspection. |
| **Introspection response** | `"client_id": "orders-web"` if AS returns this field. | RS learns which OAuth Client the AS linked the token to. |
| **Request to Resource Server** | `Authorization: Bearer <token>`. | RS receives the credential; **does not accept a self-asserted `client_id` as authentication evidence**. |

With an opaque token, `client_id` **does not reside in a payload the RS can decode on its own**. If a token has the form `opa_...`, the RS needs a **trusted source** to verify metadata. The typical source is the AS's pre-configured introspection endpoint.

### Flow from registration to introspection

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client (orders-web)
    participant AS as Authorization Server
    participant Store as Token Store
    participant RS as Resource Server (orders-api)
    Note over C,AS: Client đã đăng ký với client_id=orders-web
    C->>AS: Authorization Code + PKCE, client_id=orders-web
    AS->>AS: Kiểm grant và ràng buộc Client
    C->>AS: POST /token với code, verifier và xác thực nếu cần
    AS->>Store: Lưu opaque token + metadata client_id=orders-web
    AS-->>C: opaque access_token + token_type + expires_in
    C->>RS: GET /orders, Authorization: Bearer opaque-token
    RS->>AS: POST /introspect + xác thực chính RS
    AS->>Store: Tra cứu token và trạng thái
    Store-->>AS: active, client_id, scope, aud, exp
    AS-->>RS: active=true, client_id=orders-web, scope, aud...
    RS->>RS: Kiểm active, audience, scope, client policy và quyền dữ liệu
    RS-->>C: Trả dữ liệu nếu tất cả điều kiện hợp lệ
```

**Distinguish the two identities in the diagram:** `client_id` in token metadata is the **Client the AS bound to the token**. Whereas the credential the RS uses when calling `/introspect` is the identity/permission of the **introspecting party**, which **does not necessarily match** the `client_id` of the token being checked.

## 3. `client_id` in an introspection response under RFC 7662

Under **RFC 7662, Section 2.2**, `client_id` is an **optional field** describing the **OAuth 2.0 client identifier of the Client that requested the token**. It usually takes the form of a JSON string.

An illustrative introspection request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_RANDOM_TOKEN_EXAMPLE&token_type_hint=access_token
```

`token` is a required parameter; `token_type_hint` is only a lookup optimization hint. `Authorization: Basic ...` illustrates the RS authenticating to the AS via a configured mechanism; another system may use mTLS, private-key JWT, or another suitable method. Communication must go over HTTPS, verify the endpoint/certificate, and protect the token in the request.

The AS may return a valid response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

This is an example of introspection metadata. Fields other than `active` are **optional under RFC 7662**, though a system may specify them as required in the **AS–RS contract**. `exp` is a Unix epoch timestamp in seconds; the numbers are chosen for illustration and do not represent a token currently active at the time the reader practices.

### When the token is inactive

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

The AS does not necessarily disclose the `client_id` of an expired, revoked, or non-disclosable token. **HTTP 200 only says the AS processed the introspection request**, not that the token is valid. The RS must reject the token when `active` is Boolean `false`, even if it knew `client_id` previously.

### When the response lacks `client_id`

Example:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"]
}
```

This **can be a compliant RFC 7662 response** because `client_id` is not a required field. However, if the API has a policy **allowing access only to Clients in an allowlist**, the RS **must not fill in `client_id = orders-web` by guessing**. Missing metadata required by policy must result in denying access and investigating the AS–RS contract.

Do not confuse two situations:

- **`active: false`**: the AS determines the token is inactive or does not disclose it as active to the caller.
- **`active: true`, missing `client_id`**: the token may be active, yet **Client information is missing for a specific policy**; the RS's decision depends on the contract and must not default to granting access.

## 4. Distinguishing Client identifier from subject, audience, and issuer

The metadata fields below are related yet **do not replace one another**:

| Field/concept | Question answered | Example |
|---|---|---|
| **`client_id`** | **Which OAuth Client** requested/is associated with the token? | `orders-web`. |
| **`sub` (subject)** | **Which subject**, if any, does the token relate to? | `employee-123`; not always a user. |
| **`scope`** | **Which operation scope** was granted to the token? | `orders:read`. |
| **`aud` (audience)** | **For which Resource Server** was the token issued? | `orders-api`. |
| **`iss` (issuer)** | **Which AS** issued or represents the token? | `https://auth.example.test`. |
| **`active`** | Does the AS recognize the token as active? | `true` or `false`. |
| **`exp`** | When does the token expire? | Unix epoch seconds. |
| **`jti` if present** | **Specific token** identifier per AS/profile. | `token-reference-729`. |

### `client_id` is not `sub`

An employee uses `orders-web` to read orders. The AS may record:

```json
{
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read"
}
```

Here `orders-web` is the **application** and `employee-123` is the **subject**. If two employees use the same web app, their tokens can share `client_id` while differing in `sub`. Do not use `client_id` to decide whether an employee may view another person's order.

With the **`client_credentials`** grant, a token may represent a **service** with no interactive user. Introspection may return the service's `client_id` and may or may not include `sub` depending on contract/profile. **Do not assume `sub = client_id` in every system**; if an API needs a service principal, define how to derive a trusted principal per the contract with the AS.

### `client_id` is not `aud`

A token requested by `orders-web` can be intended for `orders-api`, **not** for `orders-web` itself. `client_id` identifies the app requesting the token; `aud` restricts where the token is accepted.

For example, a token has `client_id=orders-web` and `aud=["payments-api"]`. The `orders-api` RS **must not accept it** merely because it knows `orders-web` is an internal app. Audience checking must be independent.

### `client_id` is not a global identifier

RFC 6749 requires `client_id` to be unique **within a single AS**; the same string `orders-web` can exist at two different issuers. In a multi-AS or multi-tenant system, identify correctly:

```text
trust_identity = (trusted_issuer, tenant_context, client_id)

# "orders-web" ở issuer A không tự bằng "orders-web" ở issuer B.
# Tùy hệ thống, tenant còn có thể nằm trong hoặc ngoài ranh giới issuer.
```

Do not build an allowlist based solely on a `client_id` string when multiple issuers or registration domains exist; bind the issuer/tenant and corresponding introspection endpoint.

## 5. `client_id` in Authorization Code, Client Credentials, and Refresh Token

### Authorization Code + PKCE: Client identifier bound to the code

When starting an authorization request, the Client has a registered `client_id` and redirect URI. The AS verifies the Client/grant and links the authorization code to the transaction. When exchanging the code at the token endpoint, the AS must verify the code **matches the Client**, has not been used, has not expired, matches redirect URI/PKCE, and passes client authentication when required.

```http
GET /oauth2/authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&state=STATE_DEMO&code_challenge=CHALLENGE_DEMO&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

`client_id` is information the AS needs to look up Client config, **not a password**. The Client must not change `client_id` during code exchange to obtain a token under another application's identity. PKCE protects code exchange yet **does not prove that a bearer access token is being sent by the original Client**.

### Client Credentials: Client is simultaneously the authorized service party

A backend service requests a token using its own identity:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-service-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports%3Aread
```

The AS authenticates the confidential Client, checks grant type and permitted scopes, and issues a token with metadata `client_id=reconciliation-service` if that is the calling service. The RS can check a dedicated policy for this Client **together with** scope, audience, and token status. Do not infer user `employee-123` when there is no user transaction.

### Refresh Token: keeping the Client/grant link

If the AS issues a refresh token, it is normally **bound to the Client/grant** and has protection/rotation policies. When the Client requests a new access token, the AS checks the binding and policy before issuing. Another Client cannot use the refresh token merely by asserting the valid Client's `client_id`.

A refresh token is a **credential sent to the AS**, not an access token for the RS. The `client_id` metadata of the new access token must come from the AS's token issuance decision, not from an untrusted parameter supplied by the API caller.

## 6. Resource Server using `client_id` for access control

An RS may have a policy allowing only certain OAuth Clients to use sensitive functions. For example:

| Action | Example verification conditions |
|---|---|
| `GET /orders` | Token active, audience `orders-api`, scope `orders:read`, valid data permissions. |
| `POST /orders/{id}/export` | Conditions above plus scope `orders:export`; may require Client to belong to an export allowlist. |
| `POST /internal/reconcile` | Token active, dedicated audience, scope `reconcile:run`, Client belongs to registered service group. |

**A `client_id` allowlist is an extra layer of permission restriction, not standalone request authentication.** If a bearer token of an allowlisted Client is stolen, an attacker can send the same token string and receive the same `client_id` metadata from the AS. Therefore, to ensure the sender truly possesses the key/credential bound to the Client, use **sender-constrained** tokens such as mTLS or DPoP, and have the RS verify the corresponding proof.

### Safe decision flow

```text
function authorize_sensitive_request(request):
    token = extract_single_bearer_token(request)
    if token missing_or_malformed:
        return 401

    result = trusted_introspection_or_valid_permitted_cache(token)
    if result unavailable_or_invalid_protocol:
        return 503                 # Không đoán token đang active

    if result.active is not boolean_true:
        return 401
    if not matches_expected_issuer_and_tenant(result):
        return 401
    if not matches_expected_audience(result.aud, "orders-api"):
        return 401
    if token_expired_or_not_yet_valid(result):
        return 401
    if not has_exact_scope(result.scope, "orders:export"):
        return 403

    # Chính sách export yêu cầu biết ứng dụng đã nhận token.
    if not is_valid_string_client_id(result.client_id):
        return 403                 # Không có bằng chứng Client được cấp
    if not allowed_client_for_issuer_and_tenant(
        result.client_id, result.issuer_context, result.tenant_context
    ):
        return 403

    if not validate_sender_binding_if_required(request, result):
        return 401
    if not subject_can_export_requested_order(result, request.order_id):
        return 403

    return export_order()
```

The pseudocode presents **authorization principles**, not production middleware. `result.issuer_context` can come from the configured introspection endpoint and trust relationship, **not necessarily the `iss` field** in the response. If policy does not require a Client allowlist, the RS does not need `client_id` for that decision; but if policy **does require it**, do not skip it when the field is missing.

### TypeScript: checking `client_id` against an issuer-bound whitelist

```typescript
type Introspection = {
  active?: unknown;
  client_id?: unknown;
  scope?: unknown;
  aud?: unknown;
  exp?: unknown;
};

const exportClients = new Map<string, ReadonlySet<string>>([
  ["https://auth.example.test", new Set(["orders-web", "orders-admin-bff"])]
]);

function isAllowedClient(
  introspection: Introspection,
  trustedIssuer: string
): boolean {
  if (introspection.active !== true) return false;
  if (typeof introspection.client_id !== "string") return false;
  if (introspection.client_id.length === 0) return false;

  const clients = exportClients.get(trustedIssuer);
  return clients !== undefined && clients.has(introspection.client_id);
}

// Đầu vào trustedIssuer phải do cấu hình RS gắn với AS,
// không được nhận trực tiếp từ query/header do Client gửi.
```

**The function above only illustrates checking a Client allowlist.** Do not use it alone to grant access: it must be combined with verification of the introspection channel, `aud`, `scope`, `exp`, and business permissions. In a multi-tenant system, the allowlist key must include the trusted tenant context.

## 7. Do not treat `client_id` as proof of which Client is calling the API

### Bearer tokens can be stolen

Example:

1. AS issues an opaque access token to `orders-web`, with metadata `client_id=orders-web`.
2. The token is leaked via logs or a compromised user machine.
3. The attacker sends **that exact token** to `orders-api`.
4. RS introspects and receives `client_id=orders-web` along with `active: true` if the token is still valid.

At step 4, **the metadata is still accurate**: the AS really did issue the token bound to `orders-web`. Yet the RS **has no proof** that the HTTP request came from the original Client. Therefore, `client_id` cannot replace channel authentication or anti-replay mechanisms.

Additional defense layers depending on risk model:

- **Keep tokens secret**, do not write tokens to logs/URLs, use TLS, and protect token storage.
- **Limit scope, audience, and TTL** to reduce scope and duration of abuse if leaked.
- **Revoke tokens/grants** when incidents are detected; watch for latency caused by RS introspection caching.
- **Sender-constrained access tokens**, such as mTLS/DPoP when supported, with key/sender proof verification at the RS.

### Client authentication at the token endpoint differs from verifying the API caller

The AS may authenticate a confidential Client when issuing a token; this proves the Client **at issuance time** under the mechanism used. It does not by itself prove **every subsequent Bearer request** to the RS is sent by that same Client. The `client_id` field in introspection is issuance metadata, not a signature of the API request.

### Spoofing Client via HTTP parameters

A malicious request can send on its own:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_ATTACKER_TOKEN
X-Client-Id: orders-web
```

The RS must not trust `X-Client-Id` as a granting source; it is merely caller-controlled data. If an API gateway architecture uses signed/authenticated internal headers, it must design **trust boundaries, anti-spoofing, and stripping externally supplied headers**. In an OAuth introspection flow, the trusted source of Client metadata is the AS and the token verification contract.

## 8. Registration changes, revocation, and Client lifecycle

`client_id` does not appear only at token issuance. It also relates to subsequent Client governance:

| Event | Impact to evaluate |
|---|---|
| **New Client registration** | Creates a unique identifier in the AS, grants, redirect URIs, scopes, and Client authentication method. |
| **Rotating client secret/key** | Affects the Client's ability to authenticate when requesting new tokens; **does not revoke already-issued tokens by default**. |
| **Disabling a Client** | AS must decide whether to block new grants, revoke existing tokens, or re-evaluate state during introspection. |
| **Narrowing scope/changing Client rights** | May affect only new tokens or require revoking old tokens per policy. |
| **Changing Client display name** | Should not unexpectedly alter principal/`client_id`. |
| **Deleting Client registration** | Needs a policy handling grants, refresh tokens, and still-valid access tokens. |
| **Moving Client to a new issuer/tenant** | Do not treat the old `client_id` as a globally trusted identifier without an explicit migration procedure. |

**Disabling a Client does not automatically turn every issued access token into `active: false` immediately.** The AS must have a clear policy on revoking tokens by Client/grant and how RSs receive the new state; if introspection is cached, revocation effect at RSs can lag.

### Expiration, revocation, and Client metadata

If the AS returns:

```json
{
  "active": false
}
```

The RS must not infer which Client requested the token, even if it once had an old cache record. An `active: false` outcome requires rejection. If the RS caches `active: true` with `client_id`, the cache may be used only when permitted by the AS, within TTL and token lifetime; **do not reuse stale metadata after expiration**.

### Introspection caching must be context-aware

When an RS caches introspection, the key must distinguish the token and **trust source/tenant/RS**. Using an HMAC/digest as the key can avoid leaking raw bearer tokens into telemetry. Respect `Cache-Control: no-store` from the AS and bound TTL by policy and `exp` if present; **do not cache indefinitely when `exp` is missing**.

If `client_id` is used in a sensitive allowlist, allowlist changes also require reviewing **authorization-decision caches**: token metadata cache and allowlist decision cache are two separate layers. A Client just removed from the allowlist should not be granted access merely because an old allow decision was stored past policy limits.

## 9. Common design and handling mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating `client_id` as a password. | Anyone knowing the Client name can impersonate when AS checks only the string. | Authenticate confidential Clients properly; use PKCE and grant checks for public Clients. |
| Using `client_id` to identify users. | Permissions of multiple users sharing a Client get mixed. | Use trusted `sub`/principal and check data permissions. |
| Trusting `client_id` from Client-supplied headers/requests. | Client can arbitrarily escalate privileges. | Use verified AS metadata; protect internal headers if using a gateway. |
| Accepting a token because `client_id` is in the allowlist while skipping `aud`. | Tokens meant for another API are used cross-API. | Check audience independently. |
| Treating `client_id` in introspection as proof of who holds the bearer token. | Stolen tokens are still accepted as the real Client. | Protect tokens; use sender-constraining if sender proof is needed. |
| Checking only `client_id` without checking `active`. | Accepts expired, revoked, or nonexistent tokens. | Mandatory check of `active` from AS. |
| Using `client_id` as the distinguishing key across multiple ASs. | Mixes registration identities of different issuers. | Bind trusted issuer/tenant with Client ID. |
| Defaulting `client_id=orders-web` when introspection lacks the field. | Bypasses Client policy checks when metadata is incomplete. | Fail closed if the contract requires the field. |
| Rotating secret and assuming old tokens were revoked. | Misunderstands state and leaves an exposure window. | Maintain an independent token/grant revocation policy. |
| Logging raw bearer tokens to trace by Client. | Leaks credentials usable to call APIs. | Log internal IDs, role-restricted audits, or protected HMAC traces. |

## 10. Testing the AS–RS contract regarding `client_id`

Suppose `orders-api` has endpoint `POST /orders/{id}/export`. Policy requires:

- Introspection comes from the trusted AS `https://auth.example.test`.
- Token `active: true`, audience is `orders-api`, has scope `orders:export`, and is unexpired.
- `client_id` is in the allowlist `orders-web` or `orders-admin-bff`.
- The subject is permitted to export that specific order.

Required test cases:

| Scenario | Correct result |
|---|---|
| `active=true`, `client_id=orders-web`, valid aud/scope and data rights. | Allow. |
| `active=true`, `client_id=other-app`, valid aud/scope. | Deny per Client policy. |
| `active=true`, missing `client_id`. | Do not grant access on endpoint requiring Client allowlist; alert contract if needed. |
| `active=true`, `client_id` is array/number instead of string. | Deny per schema/contract check, do not coerce type. |
| `active=true`, `client_id=orders-web`, `aud=payments-api`. | Deny due to wrong audience. |
| `active=true`, `client_id=orders-web`, missing `orders:export`. | Deny due to missing scope. |
| `active=true`, all metadata valid but subject lacks order export rights. | Deny per business authorization. |
| `active=false`, `client_id=orders-web` if AS still sends that field. | Deny because token is inactive. |
| AS timeout, RS only has TTL-expired cache. | Fail closed, do not infer from old Client ID. |
| Token issued by issuer B having same `client_id=orders-web` as issuer A. | Do not mix identities; trust only allowed issuer/tenant. |
| Attacker sends `X-Client-Id: orders-web` with another Client's token. | Ignore self-asserted header; do not bypass Client policy. |
| `orders-web` token is stolen while still active. | `client_id` remains orders-web; bearer protection/sender-constraining required if anti-replay is needed. |

### Practice scenario: skipped Client policy checks

**Context:** An internal API wants only enterprise apps to export data. Middleware reads `client_id` from introspection and compares:

```text
if introspection.client_id == "orders-web":
    allow_export()
```

**Problem:** This logic skips `active`, audience, scope, expiration status, and data permissions; even leaked or misdirected bearer tokens could be accepted.

**Correct design:** treat `client_id` as **one additional condition**, not the sole condition. Middleware checks:

```text
trusted_introspection_result
AND active == true
AND issuer/tenant được phép
AND audience == orders-api
AND scope contains_exactly_required_rights
AND token còn thời hạn / đáp ứng sender binding nếu có
AND client_id thuộc allowlist của issuer/tenant
AND quyền trên đơn hàng được chấp nhận
```

Checks must rely on **authoritative metadata**, not self-asserted payloads or permitting access when required data is missing.

## 11. Implementation checklist and self-check questions

Before using `client_id` in an opaque token system, verify:

1. **AS issues unique Client identifiers within its scope** and keeps Client registrations/grant policies clearly governed.
2. **Do not treat `client_id` as a secret or standalone authentication proof**; choose Client authentication properly for public/confidential Clients.
3. **Introspection endpoint is protected** with HTTPS and RS authorization, with responses containing only metadata necessary for the caller.
4. **RS parses `client_id` as optional data**: if an endpoint policy requires a Client allowlist, missing/wrong-type values must be denied.
5. **Do not equate Client with subject, issuer, or audience**; verify fields per contract and proper trust boundaries.
6. **In multi-AS/multi-tenant systems**, allowlists must bind to trusted issuer/tenant rather than treating Client ID as global.
7. **`active`, scope, audience, lifetime, and business permissions** are still checked completely, even if Client ID is in the trusted list.
8. **Control cache TTL, token revocation, and Client policy changes**; do not let stale metadata keep granting access past allowed time.

**Question 1 — Is `client_id` a secret?**  
No. RFC 6749 states `client_id` is not a secret and must not be used alone to authenticate a Client.

**Question 2 — A Client has `client_id=orders-web`, so do all tokens of that Client share the same `sub`?**  
No. Many users can use one Client, while `sub` can differ. Some grants have no user at all.

**Question 3 — Does introspection `active: true` without `client_id` violate RFC 7662?**  
Not by default. `client_id` is optional in the standard response. However, an API needing a Client allowlist must reject if it lacks trusted info to evaluate policy.

**Question 4 — Can a token with `client_id=orders-web` be used at `payments-api`?**  
Only if the token was actually issued for that API per audience and has the corresponding permissions. Client ID **does not** determine audience.

**Question 5 — Does `client_id` from introspection prove the current request was sent by the original Client?**  
No. With a leaked bearer token, someone else can present the token and the AS still returns the same Client ID. Protecting the sender requires designing sender-constrained tokens.

## 12. Takeaways

- **`client_id` identifies an OAuth Client** registered by the AS, **not a password** and **not a user subject**.
- In an **RFC 7662 introspection response**, `client_id` is **optional metadata** showing the Client linked to the token; the trusted source is the AS, not a Client-asserted header.
- With opaque tokens, the RS does not decode Client ID from the string, but **verifies the token through the AS** or an equivalent authoritative state source.
- **Client ID differs from subject, audience, issuer, and scope**. Authorization must combine these fields: `active`, `aud`, `scope`, expiration, and business permissions.
- **A Client ID allowlist does not prevent bearer token theft**; protect tokens, bound TTLs, and use mTLS/DPoP when sender binding is needed.
- **Multi-AS/multi-tenant needs issuer/tenant binding**; a `client_id` string does not inherently carry global uniqueness across the entire system.
- Missing `client_id` may be RFC-compliant, yet **cannot authorize under a policy requiring that field**. Verification failures and expired caches must likewise never turn into allow decisions.

### Standard documents

- [RFC 6749 `2.2 — Client Identifier](https://www.rfc-editor.org/rfc/rfc6749#section-2.2)
- [RFC 6749 `2.3 — Client Authentication](https://www.rfc-editor.org/rfc/rfc6749#section-2.3)
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662#section-2.2)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
