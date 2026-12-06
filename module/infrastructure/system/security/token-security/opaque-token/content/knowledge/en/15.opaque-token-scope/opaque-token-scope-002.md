# Requested Scopes

**Chapter:** Scopes  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

When an OAuth Client wants to call a protected API, it usually needs to tell the **Authorization Server (AS)** what type of access the application needs. A **requested scope** is the list of permission scopes that the Client proposes in an authorization request or token request, depending on the grant. For example, the `orders-web` application requests `orders:read` to read orders from `orders-api`.

Key point: **a requested scope is not a granted scope**. The Client may propose `orders:read orders:write`, but the AS is the party that decides whether to approve both or grant only `orders:read`. When using an **opaque access token**, the metadata of granted permissions is usually maintained by the AS; the **Resource Server (RS)** uses **introspection (RFC 7662)** results or an equivalent authoritative source to check scope, audience, and token status.

This lesson clarifies **who requests scopes, when they are requested, what the syntax looks like, how the AS evaluates them, how the Client knows the actually granted scopes, and how the RS rejects unverified permissions**. Those decisions must coordinate with audience, token lifetime, revocation, caching, and fault-tolerance policies to build a secure token validation system.

## 1. What is a requested scope?

Scope is how a Client expresses a set of **access permission ranges** that it wants the AS to grant. For example:

| Requested scope | Purpose the application wants to perform |
|---|---|
| `orders:read` | Read order lists or order details. |
| `orders:write` | Create or modify orders when policy permits. |
| `orders:export` | Export order data. |
| `reports:read` | Read reports from an API with appropriate permissions. |

The scope names above are **example conventions**, not built-in scopes in the OAuth standard. The API and AS design teams must agree on the meaning of each name.

To understand the boundaries clearly:

- **Requested scope:** Which permissions the Client *wants to be granted*.
- **Granted scope:** Which permissions the AS *actually grants* after checking the Client, grant, user (if any), consent, and policy.
- **Required scope:** Which permissions the RS *requires* to execute a specific API operation.

For example:

```text
Client requested scopes = {"orders:read", "orders:write"}
AS granted scopes       = {"orders:read"}
GET /orders requires    = {"orders:read"}   -> đủ scope
POST /orders requires   = {"orders:write"}  -> thiếu scope
```

**Do not use requested scope as the basis for allowing access at the RS**, because the Client can send any arbitrary request string. Permissions must come from the AS's decision.

### Scope is operation-level permission, not absolute permission over every record

A token with `orders:read` does not automatically grant permission to read orders of another tenant. The RS must still check object-level permissions: owner, organization, role, order status, and business constraints.

Similarly, `orders:write` does not inherently include `orders:read`; OAuth does not define inheritance relationships between scope names. If an API uses “write includes read” logic, that must be an **explicitly defined and tested policy**.

## 2. Who requests scope and who decides to grant it?

| Component | Responsibility |
|---|---|
| **OAuth Client** | Proposes the scopes needed to complete functionality; cannot grant permissions to itself. |
| **Authorization Server** | Authenticates/identifies the Client, checks grant and policy, decides which scopes are granted. |
| **Resource Owner** | May be asked to approve authorization for the Client when the grant and policy require it. |
| **Resource Server** | Protects the API; checks the token and granted scopes, then applies business permissions. |

A simple mental formula:

```text
granted_scope ≈ requested_scope
                ∩ allowed_for_client
                ∩ allowed_for_grant_or_subject
                ∩ resource_policy
```

This is only an **illustrative model**. The AS may apply more complex rules such as consent, authentication level, tenant, risk, resource policy, or default scopes by Client type. Do not use a set-intersection formula to skip any security condition.

### Requesting, approving, and issuing a token are three distinct steps

1. The Client **requests** `orders:read orders:write`.
2. The AS **evaluates**: Client registration, subject permissions, grant, consent, and policy.
3. The AS **grants** `orders:read`, or rejects the request per system rules.
4. The RS later **evaluates the specific request** from the issued token's metadata, not from the Client's initial claim.

A user may log in successfully but **not approve or lack permissions** to grant a specific scope. Logging in does not mean every requested scope is valid.

## 3. Syntax of the `scope` parameter under RFC 6749

**RFC 6749, Section 3.3** specifies that `scope` is an **ASCII space-delimited list of scope-tokens**. Scope names are case-sensitive and have no default ordering semantics.

```abnf
scope       = scope-token *( SP scope-token )
scope-token = 1*( %x21 / %x23-5B / %x5D-7E )
```

Examples of logical values:

```text
orders:read
orders:read orders:write
orders:read orders:export reports:read
```

In an `application/x-www-form-urlencoded` request, spaces in the value may be encoded as `+` or `%20` according to form-encoding rules. In example URLs, you may see `scope=orders%3Aread%20orders%3Awrite`; after decoding, the AS receives a string containing two scopes.

| Representation | Correct interpretation |
|---|---|
| `scope=orders:read` | One requested scope. |
| `scope=orders:read%20orders:write` | Two scopes, after URL-decoding. |
| `scope=Orders:Read` | Different from `orders:read` because it is case-sensitive. |
| `scope=orders:read,orders:write` | **Not** split into two by default; a comma can be a character inside one scope token. |
| `scope=orders:read%20%20orders:write` | Contains consecutive spaces after decoding; not in standard scope-token list form. |
| `scope=orders:read%09orders:write` | Tab is not the ASCII space `SP` delimiter. |
| Omitting `scope` | Under RFC 6749, the AS handles it with a defined default scope or rejects it if explicit specification is required. |

**Do not infer hierarchy from `:` or `.`**. For example, `orders:*` is not a wildcard by default, `orders:admin` does not implicitly contain `orders:read`, and `orders:read-all` is not equivalent to `orders:read`. Such relationships exist only if AS/RS policy specifies them.

### Notes when generating requests

- Request only **the scopes the feature actually needs** (least privilege).
- Only allow scope lists **controlled via configuration/feature**, do not directly concatenate arbitrary user-supplied strings.
- Use form/URL encoding libraries properly; do not manually concatenate parameters without escaping.
- Do not treat duplicate elements as a way to escalate permissions. Normalization and acceptance of duplicate scopes depend on the AS contract; it is best for the Client to deduplicate before sending.
- Limit request sizes and handle malformed data with appropriate errors.

## 4. Requested scope in Authorization Code + PKCE

For applications with users and redirects, the Client usually requests scopes at the **authorization endpoint**, before receiving the authorization code.

```http
GET /oauth2/authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread%20orders%3Awrite&state=STATE_DEMO&code_challenge=CHALLENGE_DEMO&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

`STATE_DEMO` and `CHALLENGE_DEMO` are only placeholders; real requests must have a `state` bound to the transaction and PKCE `S256` with a random `code_verifier` meeting requirements. **`scope` in this request is a proposal**, not proof that the Client has been granted both permissions.

A typical sequence:

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as OAuth Client (orders-web)
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)
    C->>AS: /authorize với scope=orders:read orders:write + PKCE
    AS->>AS: Kiểm client, grant, người dùng, consent và chính sách
    AS->>U: Xin chấp thuận nếu cần
    AS-->>C: Callback với authorization code và state
    C->>AS: POST /token với code và code_verifier
    AS->>AS: Kiểm code one-time, Client, redirect URI, PKCE
    AS-->>C: Opaque access token với scope thực cấp: orders:read
    C->>RS: GET /orders + Bearer token
    RS->>AS: POST /introspect + xác thực RS
    AS-->>RS: active=true, scope=orders:read, aud=orders-api
    RS->>RS: Kiểm active, audience, scope và quyền nghiệp vụ
    RS-->>C: Cho phép đọc nếu đủ quyền
```

In the example, the AS only grants `orders:read`. If the Client calls `POST /orders` requiring `orders:write`, the RS must deny it even if the token is `active: true`.

### Are additional scopes requested at the code exchange step?

In the RFC 6749 Authorization Code flow, the Client normally **includes scope in the authorization request**, while the **token request** exchanging the code has `grant_type=authorization_code`, `code`, `redirect_uri` when needed, and Client/PKCE authentication info. **Do not add a new `scope` by default at the token endpoint to elevate the permissions of an already-issued authorization code**.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-client-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_DEMO&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=VERIFIER_DEMO
```

If the Client needs different permissions later, it must use a **valid authorization mechanism supported by the AS**, which may be a new authorization request and additional consent. Do not alter the grant or modify the scope string to bypass a prior authorization decision.

### Consent is not the only mechanism that authorizes scope

A system may show a consent screen, use stored consent, or rely on organizational policy for trusted Clients. However, **not showing a consent screen does not mean skipping scope control**: the AS must still verify the Client, subject/grant, and permissions on resources.

## 5. Requested scope in other grants

Not every OAuth flow uses the same endpoint to request scopes.

| Grant / case | Where is scope requested? | Important limitation |
|---|---|---|
| **Authorization Code + PKCE** | Primarily at the authorization request. | AS decides permissions; token request must not self-elevate the code's scopes. |
| **Client Credentials** | Optional `scope` at the token endpoint. | Only application/service permissions allowed by AS; do not assume a user exists. |
| **Refresh Token** | Optional `scope` at the token endpoint. | Must not request scopes exceeding the originally granted scope under RFC 6749, Section 6. |
| **Profile-extended grants** | Per the AS/profile contract. | Do not guess where to send or what scopes mean outside the corresponding standard. |

### Client Credentials: application permissions

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-service-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports%3Aread
```

Here `reports:read` is a permission **the service is requesting**, without necessarily involving an interactive user. The AS authenticates the confidential Client and checks permissions against registration/policy; the RS afterward still must check audience, scope, and opaque token status.

If a Client Credentials request asks for `payments:write` when the service is only permitted `reports:read`, the AS must reject it or only grant permissions according to explicit policy. It must not grant permissions merely because the Client sent the scope string.

### Refresh Token: requesting reduced permissions, not elevated ones

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-client-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=REFRESH_TOKEN_DEMO&scope=orders%3Aread
```

Under **RFC 6749, Section 6**, scope in a refresh request is **optional**. If included, it **must not include any scope beyond what was originally granted by the Resource Owner**. If omitted, the scope is treated as equivalent to the originally granted scope as specified, while still having to satisfy the AS's **current policy**.

For example, if the original grant had `orders:read orders:write`, the Client can request a new token with only `orders:read` if the AS supports downscoping that way. It **must not request `payments:admin`** from an order grant's refresh token. The AS may also reduce permissions or reject if policy changed, rather than being forced to maintain broad permissions forever.

Refresh tokens must be protected as sensitive credentials; depending on Client type and policy, the AS uses rotation or sender-constraining. **Do not send refresh tokens to the Resource Server**.

## 6. Requested scope vs. granted scope

After the AS evaluates the request, possible outcomes are:

| Requested scope | Policy/condition | Valid outcome |
|---|---|---|
| `orders:read` | Client/grant is allowed to read. | Grant `orders:read`. |
| `orders:read orders:write` | Only reading is allowed; AS allows narrowed issuance. | Grant `orders:read` and notify via the token response. |
| `orders:write` | Client is completely disallowed from requesting this permission. | Reject with an appropriate error, e.g., `invalid_scope`. |
| Omit `scope` | AS has a documented default scope. | Grant default per policy, or error if explicit scope is required. |
| `orders:read` for `payments-api` | Resource/grant boundary mismatch. | Reject or handle per AS contract on resource/audience. |

### How does the Client know the actually granted scope?

Under **RFC 6749, Section 5.1**, the `scope` field in the token response is **required if the granted scope differs from what the Client requested**; if they are identical, this field may be omitted.

Example of the AS granting a narrowed scope:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_DEMO_RANDOM_TOKEN",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

The Client must **respect the actually granted `scope`**. Do not use `requestedScopes` in UI state or logs as proof that a sensitive API can be called. If permissions are missing for a feature, the Client needs to display/adjust the feature or run an appropriate authorization request flow.

### When the AS grants no scopes

Behavior depends on policy and grant; one should not infer that the token has all permissions. A token with no scope, or an introspection response returning no scope, **is not a default license to access any endpoint**. If the RS requires `orders:read` and has no trusted evidence that the token possesses that scope, it must deny access.

## 7. Requested scope differs from requested audience

**Scope** states *what type of action the Client wants to perform*; **audience/resource** states *at which resource the token will be used*. These are two independent security axes.

| Attribute | Scope | Audience / resource |
|---|---|---|
| Question | “What is allowed to be done?” | “At which API is the token used?” |
| Example | `orders:read` | `orders-api` or a specific resource URI. |
| Field in introspection | `scope` if provided by AS. | `aud` if provided by AS. |
| When mismatched | RS denies for insufficient permission. | RS denies token intended for another API. |

**RFC 8707 Resource Indicators** defines the `resource` parameter for a Client to specify the resource it wants to access when the AS supports it. For example:

```http
GET /oauth2/authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&resource=https%3A%2F%2Forders.example.test&state=STATE_DEMO&code_challenge=CHALLENGE_DEMO&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

Do not assume that a vendor-specific `audience` parameter is understood by every AS. If the system requires a resource indicator, it must follow the format and endpoint/profile supported by the AS.

A token that only has `scope=orders:read` but `aud=["payments-api"]` **must not be used at `orders-api`**, even if the scope string appears suitable. The RS must verify audience independently of scope.

## 8. Opaque tokens and where granted scopes are stored

With an **opaque access token**, the token string is usually randomly generated using a CSPRNG; claims are not self-contained in a form that can be directly read or verified from the token. The AS can store metadata:

```json
{
  "token_lookup_digest": "HMAC_DEMO_LOOKUP",
  "client_id": "orders-web",
  "subject_id": "employee-123",
  "grant_id": "grant-demo-456",
  "scopes": ["orders:read"],
  "audiences": ["orders-api"],
  "issued_at": "2030-01-01T00:00:00Z",
  "expires_at": "2030-01-01T00:10:00Z",
  "revoked": false
}
```

This is an **AS-side storage model**, not the contents of the opaque token string and not a mandatory OAuth 2.0 schema. The AS can use SQL, key-value, or another state store as long as the RS can verify through an authoritative source.

When the Client uses the token:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_DEMO_RANDOM_TOKEN
```

The RS sends the token to the AS's introspection endpoint over HTTPS, with RS authentication:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-resource-server-minh-hoa>
Content-Type: application/x-www-form-urlencoded

token=opa_DEMO_RANDOM_TOKEN&token_type_hint=access_token
```

The AS can return metadata about the **granted scope**:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

In RFC 7662, **`active` is a required field**; `scope`, `aud`, `exp`, and other metadata are **optional by protocol**, although the AS–RS contract may require them. The RS must not decode `opa_...` like a JWT or ask the Client “what scopes did you request?” instead of using the AS source.

**Important distinction:** `scopes` data in the internal record example may be stored by the AS as an array for management convenience, but **`scope` in an RFC 7662 introspection response is a space-separated string of scopes**, not a standard JSON array.

## 9. How does the RS check the granted scope?

An orders API may set the policy:

| Endpoint | Required scope | Additional check |
|---|---|---|
| `GET /orders` | `orders:read` | Only see orders belonging to permitted tenants. |
| `GET /orders/{id}` | `orders:read` | Check permission on the specific order. |
| `POST /orders` | `orders:write` | Check quota/organization/business workflow. |
| `POST /orders/{id}/export` | `orders:export` | Check permission to export sensitive data. |

The RS must accept only scopes **confirmed by the AS in trusted data**, matching exact token names. Using substring search is unsafe:

```typescript
const grantedScopeText = "orders:read-all";

// SAI: "orders:read-all" chứa chuỗi con "orders:read".
const unsafe = grantedScopeText.includes("orders:read"); // true

// ĐÚNG: so sánh token scope đầy đủ theo quy tắc chuỗi chuẩn.
const grantedSet = new Set(grantedScopeText.split(" "));
const allowed = grantedSet.has("orders:read"); // false
```

The simple example above only illustrates matching; real middleware must also check **scope string format**, token type, `active`, audience, issuer/tenant, lifetime, and business permissions.

### Full validation chain pseudocode

```text
function can_read_order(request, order_id):
    token = extract_single_bearer_token(request)
    if token missing_or_malformed:
        return 401

    info = trusted_introspection_or_valid_permitted_cache(token)
    if info unavailable_or_untrusted:
        return 503                    # Không biết token có hợp lệ hay không
    if info.active is not boolean_true:
        return 401
    if not matches_expected_audience(info.aud, "orders-api"):
        return 401
    if time_claims_not_valid(info):
        return 401
    if not exact_scope_present(info.scope, "orders:read"):
        return 403
    if not sender_binding_valid_if_required(request, info):
        return 401
    if not subject_allowed_to_read_order(info.sub, order_id):
        return 403

    return order_data(order_id)
```

If `scope` is missing or has the wrong type while the endpoint requires `orders:read`, the RS **must not self-grant permissions**. An introspection response can be RFC 7662 compliant even without `scope`, but **the API's security contract** may require this field to process the request.

**`active: true` does not guarantee sufficient scope.** An active token must be distinguished from permissions allowed per operation.

## 10. Errors when a Client requests scopes

Some common error scenarios:

| Situation | Typical consequence/error type | Remediation |
|---|---|---|
| Client requests unrecognized or unpermitted scope. | `invalid_scope` at the appropriate endpoint or AS grants narrowed scope per policy. | Fix permitted scopes and display actually granted permissions. |
| Malformed scope, duplicate parameters, or missing required request data. | `invalid_request`. | Format/encode properly; do not repeat ambiguous parameters. |
| Client is not allowed to use the grant type being called. | `unauthorized_client` or endpoint grant error. | Fix registration/grant type. |
| Client Credentials requests unpermitted user scope. | AS rejects/reduces per policy. | Only request registered service permissions. |
| Refresh token requests a scope not previously granted. | Token endpoint rejects, typically `invalid_scope`. | Do not elevate scopes via refresh; use a new grant when appropriate. |
| AS issues opaque token with narrowed scope but Client uses old scope assumptions to call API. | RS may return 403 for insufficient scope. | Client reads granted scope, adjusts features, or requests valid permissions. |
| Token active but wrong audience. | RS rejects token intended for another API. | Request a token for the right resource per AS contract. |
| Introspection timeout/infrastructure failure. | RS has not verified permissions yet. | Fail closed, handle dependency error; do not use requested scope as evidence. |

### Difference between the authorization endpoint and token endpoint

At the **authorization endpoint**, an `invalid_scope` error can be returned via redirect **only when the redirect URI is verified as valid and safe**; if the URI is invalid, the AS must not redirect to an arbitrary destination. At the **token endpoint**, `invalid_scope` is one of the errors in RFC 6749 Section 5.2, usually accompanied by an error JSON body and HTTP 400.

Example of token endpoint rejecting a request:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_scope"
}
```

The Client must handle **error codes** according to the protocol/AS contract, rather than relying on arbitrary description strings to automatically request broader permissions.

## 11. Principles for designing safe requested scopes

### 11.1. Request only needed permissions at the time they are needed

Avoid requesting `orders:write orders:export` for a screen that only displays an order list. Broad scopes increase the blast radius if a token is leaked or the Client has a bug. When an application introduces sensitive features, it can request **incremental permissions through AS-supported flows**, rather than always granting the highest permissions from the start.

### 11.2. Maintain a clear feature → scope mapping table

Example Client configuration:

```typescript
const requestedScopes = {
  orderList: ["orders:read"],
  orderEditor: ["orders:read", "orders:write"],
  orderExport: ["orders:read", "orders:export"]
} as const;

function makeScopeString(
  feature: keyof typeof requestedScopes
): string {
  return [...new Set(requestedScopes[feature])].join(" ");
}

// makeScopeString("orderList") === "orders:read"
```

The code only illustrates **how a Client prepares requested scopes from trusted configuration**. It does not grant permissions: the AS must still approve, and the RS must still check granted scopes. In multi-tenant applications, permitted scope lists also depend on tenant boundaries and policies.

### 11.3. Secure the OAuth flow before talking about scope

Even properly requested scopes will not protect against intercepted codes or spoofed callbacks. With Authorization Code, the Client needs **PKCE S256**, `state`/transaction management per profile, registered redirect URIs, TLS, confidential Client authentication when needed, and issuer binding in multi-AS systems.

**Do not embed client secrets in SPAs/mobile apps** and do not put bearer tokens in URLs/logs. Least-privilege scope is only one of several risk-reduction layers.

### 11.4. Log requested and granted scopes separately

To investigate incidents or missing permissions, the AS/Client can log **the requested scope and granted scope lists** in access-controlled logs without logging the raw access token. This helps investigate why a Client asked for `orders:write` but was granted `orders:read`.

In multi-API systems, also log **issuer, Client, resource/tenant, and decision code** at the minimal necessary level. Do not expose sensitive user data, authorization codes, refresh tokens, or bearer tokens via telemetry.

## 12. How do revocation, caching, and fault tolerance affect this?

### Do scopes of stored tokens change automatically when policy changes?

Not by default. Once the AS has issued an opaque token bound to `orders:write`, an administrator reducing a user's role may:

1. Affect only **newly issued tokens**.
2. Trigger **revocation** of existing tokens/grants.
3. Cause the AS to re-evaluate policy at introspection and return `active: false` or appropriate metadata, if the architecture is designed that way.

The RS must understand the AS's permission-state contract; do not assume every authorization change is immediately reflected in tokens already in use.

### Introspection cache can retain old permissions

If the RS caches `active: true` and `scope=orders:write` for 30 seconds, and then the AS revokes the token due to a permission change, the RS may continue relying on the cache during the TTL if it has not received invalidation. That is **revocation latency** that must be evaluated and tested.

When the AS allows caching, the TTL must be finite, not exceed token expiration, and respect directives such as `Cache-Control: no-store`. If `exp` is missing, do not cache indefinitely. For sensitive APIs, reduce TTL or use continuous introspection/reliable invalidation mechanisms.

### When the AS is unavailable

An introspection timeout is not proof that a token is active, nor is it a reason to take the **requested scope** held by the Client and let the request through. The RS must **fail closed** when there is no unexpired, trusted evidence; it may use valid cached results permitted by policy, or return a service error such as HTTP 503 when unable to verify.

## 13. Testing and self-assessment scenarios

Suppose `orders-api` protects `GET /orders` with `orders:read` and `POST /orders` with `orders:write`.

| Scenario | Correct outcome |
|---|---|
| Client requests `orders:read`; AS grants exact scope; token active, valid audience. | GET may be allowed after business checks. |
| Client requests `orders:read orders:write`; AS grants only `orders:read`. | GET may be allowed; POST must be rejected for lacking `orders:write`. |
| Client requests `orders:write` without permission. | AS rejects/reduces permissions per policy; must not self-grant just because requested. |
| Client Credentials requests `reports:read`. | AS checks service permissions; does not assume a user exists. |
| Refresh request asks for new scope beyond original grant. | AS must not expand permissions this way. |
| Token `active: true`, valid scope, but audience is `payments-api`. | `orders-api` rejects due to wrong audience. |
| Token `active: true`, has `orders:read-all` but not `orders:read`. | Does not treat as sufficient read scope. |
| Introspection `active: true` but missing `scope` for endpoint requiring scope. | Does not grant access when lacking evidence per contract. |
| Token `active: false` despite old scope metadata. | Reject token. |
| AS timeout, old cache TTL expired. | Fail closed; do not substitute requested scope. |

### Self-check questions

**1. If a Client requests `orders:read orders:write`, may the RS assume the token has both permissions?**  
No. The AS may grant only part of them or reject. The RS must trust the **granted scope** confirmed by the AS.

**2. Can a public Client obtain `admin` by adding `scope=admin`?**  
It can send that request string, but **the AS must check policy**; declaring it does not create permission.

**3. In Authorization Code, may the Client add a new scope when exchanging the code for a token?**  
Not by default. Scopes are normally requested in the authorization request; elevating permissions requires a valid flow supported by the AS.

**4. Can a refresh token request a broader scope than the original grant?**  
No, under RFC 6749. Refresh scope, if specified, must not expand beyond the originally granted range.

**5. Is a valid scope with the wrong audience accepted by the RS?**  
No. Audience and scope are two independent constraints.

**6. Why can `active: true` still result in an API returning HTTP 403?**  
Because the token may lack the required scope or the subject may not have permission on the business resource.

## 14. Key takeaways

- **Requested scope is the permission the Client proposes; granted scope is the permission the AS actually grants.** Never use Client-asserted requests as authorization evidence.
- Under **RFC 6749**, `scope` is a string of **ASCII space-delimited** scope-tokens, case-sensitive; scope names do not inherently carry hierarchical relationships.
- **Authorization Code + PKCE** typically requests scopes at the authorization endpoint; **Client Credentials** and **Refresh Token** can request scopes at the token endpoint according to the respective grant.
- **Refresh Token must not expand scopes** beyond originally granted permissions; if the Client needs new permissions, it must go through a valid authorization mechanism.
- With **opaque access tokens**, the AS stores permission metadata; **the RS introspects** to check `active`, `scope`, `aud`, and lifetime, then checks per-object permissions.
- **Scope differs from audience**, and **active does not imply sufficient scope**. Do not infer full permissions when metadata is missing.
- Design with **least privilege**, protect bearer tokens, control caching/revocation, and **fail closed** when tokens cannot be verified.

### Reference standards

- [RFC 6749 `3.3 — Access Token Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [RFC 6749 `5.1 — Successful Token Response](https://www.rfc-editor.org/rfc/rfc6749#section-5.1)
- [RFC 6749 `6 — Refreshing an Access Token](https://www.rfc-editor.org/rfc/rfc6749#section-6)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
