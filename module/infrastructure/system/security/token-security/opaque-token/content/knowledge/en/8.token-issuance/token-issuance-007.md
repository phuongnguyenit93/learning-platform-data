# Granted Audience

In OAuth 2.0, the **Authorization Server (AS)** does not only decide *what* an access token allows doing, but must also decide *where* that token is permitted to be used. The **audience** attribute identifies the target **Resource Server (RS)** or resource intended to accept the token. When the AS issues an access token, the chosen audience must come from a trusted authorization decision, not from arbitrarily copying a value sent by the client.

With an **opaque access token**, the audience typically resides in the state record managed by the AS and is supplied to the RS via **token introspection** when authorized. With a **JWT access token**, the audience is typically represented in the `aud` claim that the RS must verify alongside the signature and other claims. Two different representations yet following the same principle: **a token intended for API A must not be accepted by API B simply because the token is still unexpired and has a scope that sounds fitting**.

This lesson belongs to the **Token issuance** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, focusing on how the AS determines and issues audience, the relationship between audience and scope, choosing narrow audiences, verification at the RS, revocation, caching, and fault tolerance.

## 1. What question does audience answer?

Suppose a system has two APIs:

- `orders-api`: manages orders, supporting scopes `orders.read` and `orders.write`.
- `billing-api`: manages invoices, supporting scopes `invoices.read` and `invoices.write`.

The `sales-portal` application needs to view orders. The AS can issue an access token with metadata:

```json
{
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1924992000
}
```

This is **illustrative metadata**, not the opaque token value the client sees; timestamps are dummy data. The token is designated for `orders-api`. If the client takes the same token to call `billing-api`, `billing-api` must reject it, even if the token has not been revoked.

| Attribute | Question answered by the attribute | Example |
| --- | --- | --- |
| **Audience** | *Which API/resource is allowed to receive this token?* | `orders-api`. |
| **Scope** | *Which operation types was the token granted?* | `orders.read`. |
| **Subject** | *Which subject does the token relate to?* | `user-123` or a service. |
| **Client ID** | *Which application was issued the token?* | `sales-portal`. |
| **Lifetime/status** | *Can the token still be accepted?* | Unexpired and unrevoked. |
| **Resource permissions** | *Does the subject have permission on this record?* | Permitted to view order `42` in the corresponding tenant. |

**Audience is not scope.** Having `orders.read` does not allow a token to bypass audience checks. Conversely, having the right audience `orders-api` does not automatically authorize every operation at that API.

**Access token audience also differs from ID token audience in OpenID Connect**: an ID token is typically aimed at the OIDC client itself, whereas an access token is used to access an RS. Never use `client_id` as the default audience for every access token just because the token was issued to that client.

## 2. Audience is decided at token issuance time

A token issuance request may contain an indication of the target resource, such as the `resource` parameter per **OAuth 2.0 Resource Indicators (RFC 8707)**. However, that indication is an *input* to the authorization decision, not an already-approved outcome.

The AS must cross-check multiple factors:

1. **Registered client:** which client is requesting, has it authenticated via the required mechanism, and is the client allowed to call that resource?
2. **Grant/authorization:** is the authorization code, client credentials, refresh token, or other grant valid; which subject/session/consent is it bound to?
3. **AS-recognized resource:** does the identifier match a registered, governed, and issuable resource?
4. **Relationship between resource and scope:** are the requested scopes supported and allowed at the selected resource?
5. **Current policy:** which permission limits, tenant, data sensitivity, client constraints, authentication method, and TTL apply?
6. **Final decision:** issue a token with the actual approved audience and scope, or reject the request.

```mermaid
flowchart TD
    A["Client yêu cầu token với grant và resource"] --> B{"Grant và client có hợp lệ?"}
    B -- "Không" --> X["Từ chối cấp token"]
    B -- "Có" --> C{"Resource được AS nhận diện và client được phép?"}
    C -- "Không" --> X
    C -- "Có" --> D{"Scope và audience phù hợp chính sách/ủy quyền?"}
    D -- "Không" --> X
    D -- "Có" --> E["Chọn audience được cấp, scope, TTL và ràng buộc"]
    E --> F["Sinh access token và ghi metadata đáng tin cậy"]
    F --> G["Trả access token cho client"]
```

There is no general rule that the AS must approve every audience the client requests. The AS may reject or restrict resources to match the grant and policy. When the resource parameter is absent, the AS must also have a **clear rule for determining default audience**; never issue a token with an arbitrary or unexpectedly broad audience.

## 3. Requesting audience via Resource Indicators (RFC 8707)

RFC 8707 allows the client to use the `resource` parameter to state the **intended target resource** when making OAuth requests where permitted by the specification. The `resource` value is an absolute URI per RFC 8707 rules; whether the AS accepts the parameter and maps it to an audience depends on configuration.

Example backend using **Client Credentials** to request order-reading permission:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-client-hop-le>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Forders.example.test%2F
```

`Authorization: Basic ...` here merely depicts where client authentication goes; replace with real credentials per an AS-supported method. Communication to the token endpoint must use TLS. The AS may map resource URI `https://orders.example.test/` to internal audience `orders-api`, **if this is a registered contract**; never assume every URI sharing the same hostname is equivalent.

Example token endpoint response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_example_R8cT6pV2",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

The value `opq_example_R8cT6pV2` is illustrative only. This response **is not required to contain an `aud` field**; the AS must still record the actual audience in the data used for token verification. The client must not treat the absence of `aud` in the token response as evidence that the token works across all APIs.

In the **Authorization Code + PKCE** flow, resource can also be specified during authorization per the AS-supported mechanism. On code exchange, the AS must ensure the requested resource matches the bound authorization transaction; the client must not expand audience after the user approved only one API. Including or omitting `resource` at each step must follow the AS's protocol contract and implementation.

If the target/resource is invalid or unsupported where RFC 8707 applies, the AS may return `invalid_target`; grant, client authentication, or scope errors must be classified per corresponding rules. Never “solve” an invalid audience by issuing a token with access to all APIs.

## 4. Choosing audience identifiers and matching rules

In systems, an audience can be a **logical identifier** like `orders-api` or a **URI** like `https://orders.example.test/`. There is no requirement that every system use physical domain names as audiences; what matters is that the AS and RS agree on **a trusted set of identifiers**.

| Representation | Example | What needs agreement |
| --- | --- | --- |
| Logical ID | `orders-api` | Is the ID stable and unique across environments/issuers? |
| Resource URI | `https://orders.example.test/` | Which URI is registered, and are trailing slashes and paths significant? |
| Multiple audiences | `["orders-api", "reporting-api"]` | Which RSs are allowed to accept the token and what is the token's minimal scope? |

**Never use substring matching, hostname suffixes, or implicit wildcards** to verify audience. For example, `https://orders.example.test.attacker.test/` is not the `https://orders.example.test/` audience. If aliases are needed, AS and RS must maintain a controlled mapping table rather than guessing URIs from tokens.

In JWT, `aud` per RFC 7519 can be a string or an array of strings. Introspection per RFC 7662 also has an optional `aud` field, whose value may follow the format of the corresponding claim definition. **Match each value exactly** against the audience set configured for the RS; never treat the presence of an arbitrary string as valid.

Audiences for **staging** and **production** environments should be clearly separated if sharing an AS or issuer. A token intended for a test environment should not access production APIs simply because both use the `orders.read` scope.

## 5. Why prefer tokens with a single narrow audience?

Conceptually, a token can be used for multiple resources when supported by the AS and RS. However, **issuing a token for multiple audiences increases blast radius** if the token is leaked or mistakenly forwarded.

Example:

| Issued token | Where acceptable by audience | If the token is stolen |
| --- | --- | --- |
| `aud=orders-api` | Only `orders-api`, if all other checks pass | Attacker can only try exploiting the designated API. |
| `aud=billing-api` | Only `billing-api` | Cannot be used directly on `orders-api` if RS enforces properly. |
| `aud=["orders-api","billing-api"]` | Both APIs, if each accepts and scope/permissions allow | Abuse surface is wider, requiring closer risk assessment. |

Therefore:

- For each API, consider **a single narrow-audience, least-privilege-scope access token**, especially across different trust boundaries.
- Do not issue multi-audience tokens merely to reduce how often the client requests tokens or for convenient forwarding across services.
- If a client needs to call multiple APIs, it can request **separate tokens** per resource per AS policy.
- When service A needs to call service B, **OAuth 2.0 Token Exchange (RFC 8693)** may be used if supported by the AS to exchange the source token for a new token with the right audience, limited scope, and short lifetime; do not forward A's raw bearer token to B by default.

### Illustrating token exchange when calling chained services

```mermaid
sequenceDiagram
    autonumber
    participant Client
    participant A as orders-api
    participant AS as Authorization Server
    participant B as billing-api
    Client->>A: Bearer token, audience=orders-api
    A->>A: Xác minh token và quyền
    A->>AS: Token exchange được xác thực, xin audience=billing-api
    AS->>AS: Kiểm tra chính sách delegation, scope, target
    AS-->>A: Token mới dành cho billing-api
    A->>B: Bearer token mới, audience=billing-api
    B->>B: Xác minh token, audience, scope, quyền
    B-->>A: Kết quả
    A-->>Client: Kết quả phù hợp
```

Token exchange is only an **architectural option**, not an automatic behavior of access tokens. The AS must authenticate the party performing the exchange and verify delegation/forwarding permissions; the new token must not carry permissions exceeding policy limits.

## 6. Mapping scope to audience: two separate conditions

Suppose the AS receives a request with `scope=orders.read invoices.read` yet `resource=https://orders.example.test/`. The AS should not issue a token intended for `orders-api` that also contains `invoices.read` merely because the client sent both scopes, unless policy allows it and the meaning of each scope at the resource is clearly defined.

A simple policy matrix:

| Client | Permitted resource | Permitted scopes at resource |
| --- | --- | --- |
| `sales-portal` | `orders-api` | `orders.read`, `orders.write` |
| `sales-portal` | `billing-api` | `invoices.read` |
| `ops-daemon` | `orders-api` | `orders.read` |
| `ops-daemon` | `billing-api` | Disallowed |

With the matrix above:

1. `sales-portal` requests `orders.read` for `orders-api`: **may be approved** if the grant and other conditions are valid.
2. `sales-portal` requests `invoices.write` for `billing-api`: **reject or restrict** per policy, as the client has not been granted invoice-writing permission.
3. `ops-daemon` requests any scope for `billing-api`: **reject audience**, never silently fall back to `orders-api` and issue a token that misleads the client.
4. `sales-portal` requests both `orders.read` and `invoices.read` for only one resource: AS must enforce a clear scope/resource contract, never silently issuing an unintended broad token.

If the granted scope differs from the requested scope, the AS must reflect the actual scope in the token response per OAuth rules. **The client must not assume** all scopes it requested were granted simply because the token endpoint returned `200`.

## 7. Process for issuing an opaque access token with bound audience

With opaque tokens, the AS needs to persist the audience in metadata at issuance time so later introspection yields consistent decisions.

```text
1. Nhận grant, client và resource (nếu có).
2. Xác thực client nếu cần; kiểm tra grant, consent, PKCE/refresh binding...
3. Ánh xạ resource đã đăng ký thành audience chuẩn của hệ thống.
4. Kiểm tra client được phép nhận token cho audience đó.
5. Kiểm tra và tính tập scope thực sự hợp lệ tại audience.
6. Chọn subject, TTL, chính sách thu hồi, binding, giới hạn audience.
7. Sinh opaque bearer token không đoán được bằng CSPRNG.
8. Lưu fingerprint/token handle cùng audience, scope, subject,
   client_id, issued_at, expires_at, revoked_at và các ràng buộc.
9. Chỉ sau khi lưu thành công, trả access_token và metadata cần thiết.
```

The pseudocode illustrates that **audience is the outcome of policy before generating a token**, not a client-asserted string the AS immediately trusts:

```python
def issue_access_token(request, authenticated_client, grant, policy, store):
    # Các hàm bên dưới biểu diễn cơ chế hệ thống, không phải thư viện OAuth.
    if not grant.is_valid_for(authenticated_client):
        raise OAuthError("invalid_grant")

    resource = policy.resolve_registered_resource(
        request.resource, authenticated_client, grant
    )
    if resource is None:
        raise OAuthError("invalid_target")  # khi giao thức/hỗ trợ cho phép

    audience = policy.audience_for(resource)
    if not policy.client_may_access(authenticated_client, audience, grant):
        raise OAuthError("invalid_target")

    granted_scopes = policy.approved_scopes(
        client=authenticated_client,
        grant=grant,
        audience=audience,
        requested_scopes=request.scope,
    )
    if not granted_scopes:
        raise OAuthError("invalid_scope")

    expires_at = policy.expiration_for(authenticated_client, audience, grant)
    token = secure_random_urlsafe_token()  # CSPRNG, ví dụ >= 256 bit entropy
    token_fingerprint = protected_hmac_lookup_key(token)

    store.insert_atomically({
        "lookup_key": token_fingerprint,
        "audience": audience,
        "scopes": granted_scopes,
        "client_id": authenticated_client.id,
        "subject": grant.subject,
        "expires_at": expires_at,
        "revoked_at": None,
    })
    return {
        "access_token": token,
        "token_type": "Bearer",
        "expires_in": policy.remaining_seconds(expires_at),
        "scope": " ".join(sorted(granted_scopes)),
    }
```

This is **pseudocode**, without complete concurrency handling, single-use grant persistence, endpoint authentication, refresh tokens, auditing, or storage errors. `secure_random_urlsafe_token()` must use a true CSPRNG; avoid predictable tokens. If writing the record fails, the AS must return an error and **must not return a token that introspection cannot verify**. The secret used for the HMAC fingerprint must be protected independently of the database and never appear in logs.

With **Client Credentials**, `grant.subject` may represent the service/client per contract; do not arbitrarily assign a user to the token. With **Authorization Code + PKCE**, the AS must also bind the token to the scope, resource, and subject approved in the authorization transaction. When **refreshing**, the AS must not allow switching to a completely new audience outside grant/token bindings and AS policy.

## 8. When multiple audiences are issued, what extra controls are needed?

Some applications need a token accepted at multiple resources. If the AS allows issuing **multi-audience tokens**, it must clearly determine:

- Do the audiences share the same **issuer and trust model**? If one audience belongs to a third party or lower trust level, a multi-audience bearer token can introduce token forwarding risk.
- How does the scope set apply to each resource? One flat `scope` string easily causes confusion if APIs define scopes differently.
- Does each RS check **its own audience** in the `aud` set, alongside the scopes it recognizes?
- Should revocation due to an incident at one API invalidate the token across all related resources? When a token is shared, the revocation boundary is also shared.
- Is the token sent through logs, proxies, internal networks, or less trusted services during forwarding?

In systems with differing policies per API, choosing **separate tokens per audience** is usually easier to audit and contain. Multi-audience should only be used when clearly designed and mutually supported by AS and RS.

## 9. RS verifies opaque token audience via introspection

The AS grants audience, yet the **RS must enforce audience**. With opaque tokens, the RS can perform introspection per **RFC 7662** over a protected and authenticated endpoint.

Example `orders-api` introspecting a token:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_example_R8cT6pV2&token_type_hint=access_token
```

`Basic` only illustrates one RS authentication method; the AS may require another method. The introspection channel needs TLS, and the RS must not send raw tokens to logs. An illustrative response:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1924992000
}
```

In RFC 7662, **`active` is the core field**; `aud` and many other attributes are optional per the specification. For APIs requiring audience binding, the **AS–RS contract must ensure the RS receives a trusted audience**, or an equivalent mechanism to restrict tokens to the right resource. If metadata lacks mandatory conditions, the RS must reject; never assume “empty audience means every API”.

Workflow at `orders-api`:

1. Receive `Authorization: Bearer <token>` over HTTPS, extract token per specification.
2. Retrieve verification data from authenticated introspection or a **still-valid** cache.
3. Verify `active: true`, lifetime, and other constraints required by the API.
4. Match `aud` exactly against the configured `orders-api` identifier; **reject tokens intended for `billing-api`**.
5. Match `scope` against required method/route and verify user/tenant permissions on the specific record.
6. Return data only if every condition passes.

If the AS returns `active: false`, the token is inactive and the RS rejects. If the AS **does not respond**, that is an incomplete verification error, not a reason to grant access.

### Example audience verification policy

```python
def intended_for_this_api(introspection, configured_audience):
    if introspection.get("active") is not True:
        return False
    aud = introspection.get("aud")
    if isinstance(aud, str):
        values = [aud]
    elif isinstance(aud, list) and all(isinstance(x, str) for x in aud):
        values = aud
    else:
        return False  # audience là dữ liệu bắt buộc của API này
    return configured_audience in values
```

This function expresses only **one audience condition**, assuming introspection data comes from a trusted adapter. Never use it alone to grant access: the RS must still verify scope, expiration, token binding if any, and object permissions.

## 10. JWT access token: audience resides in the `aud` claim

When the AS issues a **JWT access token**, `aud` is normally placed inside the signed payload and the RS can read it after verifying the signature. Illustrative payload example:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "sales-portal",
  "scope": "orders.read",
  "iat": 1924991000,
  "exp": 1924992000
}
```

Do not merely base64url-decode and trust `aud`. The RS must:

- Accept only configured **issuers, algorithms, and verification keys**; verify the signature completely.
- Verify the applicable token type/profile (e.g., **RFC 9068**), `iss`, `aud`, `exp`, `nbf` if present, and other constraints.
- Match audience against registered identifiers, not against request URL or client-sent `Host`.
- Check scope and permissions on the object, tenant, subject, and business policy.

The difference: with opaque tokens, the AS can change token state and return `active: false` on introspection; with locally verified JWTs, a valid signature does not reflect post-issuance revocation. If rapid revocation is required, a JWT system needs an online check or supplementary blocklist. **Audience is a mandatory condition in both models**, independent of format choice.

## 11. Audience and token lifecycle: expiration, revocation, refresh

Granted audience is part of the **authorization context** throughout the token lifecycle:

| Event | Expected behavior |
| --- | --- |
| Initial token issuance | Choose audience based on grant, client, supported resources, and policy. |
| API call | RS verifies audience before processing scope and business permissions. |
| Access token refresh | AS verifies refresh token and policy, issuing only authorized audiences; never self-escalate targets/permissions. |
| Exchanging token for another API | Use appropriate grant or AS-supported/permitted token exchange, issuing a new token with the right audience. |
| Revocation or expiration | Token must not be accepted at any granted audience, per verification mechanism and cache limits. |
| Permission change at a tenant/resource | AS/RS must update authorization decisions or token state per policy, even when audience still matches. |

Suppose token `T1` was issued for `orders-api` with a 15-minute lifetime. After 3 minutes, the AS revokes `T1`. From that point, fresh introspection may return `active: false`, yet an RS using a short `active: true` cache may still accept the token until the cache expires. **A matching audience does not remove the requirement to check revocation state.**

If scope or audience changes due to permission updates, editing stored metadata does not automatically guarantee all RSs notice immediately while caches remain. The system needs an **invalidation latency SLO** and matching TTL/cache invalidation design.

## 12. Introspection caching and AS errors must not bypass audience

The RS often caches introspection results to reduce latency and AS load. A cache is valid only if the metadata source is trusted, TTL is within policy, and the verification context matches.

- **Cache keys** should tie to the token fingerprint/handle plus issuer/AS and needed context; never mix results between `orders-api` and `billing-api` if AS policies differ by introspecting caller.
- **TTL** must not exceed confirmed remaining validity; if `exp` is absent, there must be a TTL cap and clear validity contract.
- **Cached results** must still pass audience, scope, and business permission checks matching the current request.
- **Revocation** can have a maximum lag corresponding to cache TTL or the actual invalidation mechanism.
- **AS timeout/error** without a valid cache means the token could not be verified; never turn a dependency error into “token has a valid audience”.

| Verification result | Meaning | RS behavior |
| --- | --- | --- |
| `active: true`, right audience, sufficient scope/permissions | Checked conditions all satisfied | May allow processing. |
| `active: true`, different audience | Token was not issued for this RS | Reject, typically `401 invalid_token`. |
| `active: true`, right audience yet missing scope | Token lacks action permissions | Reject, typically `403 insufficient_scope`. |
| `active: false` | Token inactive | Reject, typically `401 invalid_token`. |
| Introspection timeout, no unexpired cache | Unable to verify | Deny access; may return `503` per API policy. |
| Audience metadata missing in mandatory contract | No proof token is intended for this RS | Reject, never allow by default. |

Operationally, use bounded timeouts, appropriate retries/backoff, circuit breakers, latency metrics, and AS error rates. Never write raw bearer tokens to metrics, observable cache keys, or traces.

## 13. Common audience issuance mistakes

| Error at AS or RS | Consequence | Remediation |
| --- | --- | --- |
| AS copies client-sent `resource` without checking | Client can request tokens for disallowed resources. | Map resources through registry and client/grant policies. |
| AS defaults audience to “all APIs” when client omits resource | Overly broad token scope, easy to abuse. | Narrow, explicit default audience or require specifying resource. |
| AS grants right `aud` yet mismatched scope | Ambiguous permissions, risk of RS misinterpretation. | Bind scopes per resource and shared policy. |
| API checks only `scope`, skipping audience | Tokens intended for other APIs may be accepted. | Verify exact audience from verified metadata. |
| API uses substring matching on `aud` | Easy to confuse similar hostnames/identifiers. | Exact-match every audience value. |
| Using `client_id` as every access token's audience | Confuses the receiving API with the application issued the token. | Clearly distinguish client ID, resource, and audience. |
| Gateway forwards bearer token down to all microservices | Expands acceptance surface and leaks tokens. | Issue separate tokens or exchange to target audience. |
| Using an `orders-api` access token at `billing-api` after refresh | Permissions leak across two APIs. | Refresh with proper bindings or request a new token per resource. |
| Cache does not distinguish issuer/RS | Uses metadata from another trust context. | Partition cache keys and re-verify audience. |
| On introspection error, accepts token by string format | Fail-open, bypasses audience binding. | Do not grant access without valid verification. |

## 14. Practical problem: one application calling two APIs

The `sales-portal` application needs to read orders and invoices of the same user `user-123`.

**Recommended design:**

1. Client completes an appropriate OAuth flow (e.g., Authorization Code + PKCE), receiving corresponding authorization.
2. Client requests access token **T-orders** intended for `orders-api`, scope `orders.read`; AS verifies grant, audience, scope, and issues token.
3. Client requests access token **T-billing** intended for `billing-api`, scope `invoices.read` via an AS-permitted mechanism (valid grant, token exchange, or appropriate authorization); AS does not copy `orders.read` into `invoices.read`.
4. When calling `GET /orders/42`, client sends **T-orders**. `orders-api` introspects, checks `aud=orders-api`, `scope=orders.read`, and permission on order `42`.
5. When calling `GET /invoices/77`, client sends **T-billing**. `billing-api` verifies `aud=billing-api`, `scope=invoices.read`, and permission on invoice `77`.
6. If the client mistakenly sends T-orders to billing-api, billing-api **rejects immediately due to wrong audience**; it does not attempt to swap audience or authorize based on another scope.

In a system using multi-audience tokens, AS and RS may pick a different approach, yet must clearly analyze token exposure scope, scope checks, and trust boundaries. Using two narrow-audience tokens is easier to reason about and test when APIs are independent.

### Audience test matrix

| Scenario | Expectation |
| --- | --- |
| T-orders calls `orders-api`, has `orders.read`, user has order read permission | Allow after all checks. |
| T-orders calls `billing-api` | Reject due to wrong audience. |
| T-billing calls `orders-api` | Reject due to wrong audience. |
| Token has right audience yet lacks scope | `403 insufficient_scope` per policy. |
| Token has right audience and scope yet user is not in tenant | Reject per resource permissions. |
| Token revoked while `aud` matches | Reject when RS detects token is no longer active. |
| Introspection fails to return mandatory audience | Reject, never default to all APIs. |
| Introspection timeout, no valid cache | Deny access; report verification dependency error. |
| Token carries `aud=orders-api-v2` and RS expects `orders-api` | Reject, unless alias was explicitly registered. |
| Client requests `billing-api` without AS authorization | AS rejects rather than issuing a broad-audience token. |

## 15. Checklist for designing audience issuance

Before putting token issuance into production, confirm:

- Does the AS maintain a governed resource/audience list and check which resources a client may request?
- When `resource` is absent, does the system have a clear and safe default audience rule?
- Are grant, consent, scope, audience, and client verified as **concurrent prerequisites** before issuing a token?
- Does an opaque token store audience alongside scope, subject, lifetime, and status so introspection returns trusted information?
- Is the introspection endpoint protected and disclosing only needed metadata to authorized RSs?
- Does each RS perform an **exact** `aud` check before checking scope and record permissions?
- Is the client prevented from using a token intended for service A to call service B or cross other trust boundaries?
- Do multi-audience tokens, token exchange, or refreshes have clear permission and audience boundaries?
- Do introspection caching, revocation, and AS outages follow a policy of **no access without verification proof**?
- Do negative tests cover wrong audience, wrong scope, wrong tenant, expired token, revoked token, and AS failures?

**Key takeaway:** audience is an **Authorization Server decision at access token issuance time** and a **mandatory condition enforced by the Resource Server upon receiving the token**. With opaque access tokens, the AS records audience and the RS verifies via trusted introspection; with JWT access tokens, the RS verifies the `aud` claim after signature verification. Scope, audience, token state, and object permissions are distinct conditions that must be designed and checked consistently to prevent misdirected token use.

**Standard references:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 7519 (JSON Web Token); RFC 7662 (OAuth 2.0 Token Introspection); RFC 7009 (OAuth 2.0 Token Revocation); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 8693 (OAuth 2.0 Token Exchange); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice).
