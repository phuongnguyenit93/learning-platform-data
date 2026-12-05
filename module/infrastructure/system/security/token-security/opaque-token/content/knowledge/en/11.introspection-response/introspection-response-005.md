# The token_type Field

In OAuth 2.0 systems using **opaque access tokens**, a Resource Server usually cannot decode the token itself to know access permissions, expiration, and revocation status. It sends the token to the Authorization Server's (AS) **introspection endpoint** per RFC 7662, receives a JSON response, and evaluates the token before processing the business request.

A notable field in this response is **`token_type`**. That field indicates the **token type/usage mechanism** per OAuth 2.0 convention, such as `Bearer`. However, **`token_type` does not prove the token is still valid, does not itself confirm scope/audience, and does not tell whether the token is opaque or JWT**. It is also **different from `token_type_hint`** that the Resource Server sends in the introspection request.

RFC 7662 specifies **`active` as a required field**, while **`token_type` is an optional field**. Therefore, a secure Resource Server needs to know how to use this field when present, when absent, when an unfamiliar value appears, or when the token has DPoP/mTLS bindings. This lesson walks through HTTP examples, verification flow diagrams, decision tables, pseudocode, caching, revocation, and a test suite.

## 1. Where does `token_type` sit in the introspection flow?

Consider the `Orders Portal` application holding an opaque access token for the `Orders API`. The client presents the token using the Bearer mechanism; Orders API checks with the Authorization Server and decides access permission.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Orders API / Resource Server
    participant A as Authorization Server
    C->>R: GET /orders + Authorization: Bearer AT1
    R->>A: POST /introspect (token=AT1, RS xác thực riêng)
    A->>A: Xác minh RS và trạng thái token
    A-->>R: active=true, token_type=Bearer, aud, scope, exp
    R->>R: Kiểm tra active, token_type, aud, scope, exp
    R->>R: Kiểm tra quyền dữ liệu và tenant
    R-->>C: Cho phép hoặc từ chối
```

The components have distinct responsibilities:

- **Client:** sends the access token to the right Resource Server using the method for which the token was issued.
- **Resource Server:** trusts introspection data only from the configured AS; checks `token_type` and request-related permissions.
- **Authorization Server:** authenticates/authorizes the introspection caller, checks token status, and discloses only necessary metadata.
- **Token/Grant Store:** may store metadata such as client, subject, scope, audience, expiration, and revocation status.

**Mistake to avoid:** the API sees `token_type="Bearer"` and immediately accepts the request. Bearer only states how the credential is presented; the token can still be expired, revoked, wrong audience, or missing scope.

## 2. Definition of the `token_type` Field in RFC 7662

Per RFC 7662, `token_type` in the introspection response is the type of the token as defined in OAuth 2.0 (RFC 6749, section 5.1). When present:

1. It is a **JSON string**.
2. It describes the **usage mechanism** of the token; a common example is `Bearer`.
3. It is an **optional field**, not required by RFC 7662 for every `active=true` token.
4. It **does not replace** `active`, `scope`, `aud`, `exp`, issuer, and business permission policies.
5. It **does not determine** whether the token has an opaque string format or self-contained JWT format.

By OAuth 2.0 convention, **token type name values are case-insensitive**. For example, `Bearer` and `bearer` denote the same type. However, the **JSON property name** `token_type` must be read accurately by the parser; arbitrary field names like `Token_Type` or `tokenType` should not be accepted unless defined by the contract.

### Example introspection response

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796400600
}
```

The Resource Server still needs to evaluate these conditions:

- `active` has exact boolean type and value `true`.
- `token_type` is compatible with how the token was presented in the request and the API's policy.
- `aud` matches `orders-api`.
- `scope` includes `orders:read`.
- Expiration `exp` and other constraints satisfy policy.
- `user-123` has permission to read the **specific order**, not just a general scope.

**Note:** `active` is the only field mandated by RFC 7662. `aud`, `scope`, `exp`, and `token_type` can be optional by standard, yet **the API is permitted and encouraged to require them by its own contract** when needed to make safe decisions.

## 3. Do Not Confuse `token_type` with Similar Concepts

| Concept | Location | Example value | True meaning |
|---|---|---|---|
| **`token_type`** | Introspection response | `Bearer` | Token usage/presentation mechanism announced by the AS |
| **`token_type`** | Token endpoint response | `Bearer`, `DPoP` per profile | How the client should use the newly issued access token |
| **`token_type_hint`** | **Introspection request** | `access_token` or `refresh_token` | Hints to the AS which credential type to look up |
| **Credential type** | OAuth/OIDC policy | Access token, refresh token, ID token | Purpose of the token, not identical to `Bearer` |
| **Token format** | Representation | Opaque, JWT/JWS, JWE | Data structure, not identical to usage mechanism |
| **Sender constraint** | Security binding | `cnf.jkt` or `cnf["x5t#S256"]` | Proof of key/certificate possession if required |

### 3.1. `token_type_hint` in request is not `token_type` in response

An introspection request typically looks like:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

In this request, `token_type_hint=access_token` is only a **hint to the AS** about the purpose of the token being checked. Per RFC 7662, the AS can ignore the hint if needed; this is not cryptographic proof. The response may return `token_type="Bearer"`, not `"access_token"`.

**Do not require the two fields to have identical values.** `access_token` is a credential type name in `token_type_hint`; `Bearer` is a token usage type name in `token_type`.

### 3.2. `token_type` does not indicate opaque vs. JWT

```text
Opaque access token:
    "9JxUo...<chuoi-ngau-nhien>"
    token_type = "Bearer"

JWT access token:
    "<header>.<payload>.<signature>"
    token_type = "Bearer"
```

Both can be bearer tokens. Opaque tokens typically require introspection/trusted state source; self-contained JWTs can have signatures and claims verified locally. **`token_type` does not replace that verification step.**

### 3.3. Differs from `typ` in JWT

The JOSE header of a JWT may contain `typ`, such as `at+jwt` per RFC 9068 to indicate the JWT object type. This is **not** OAuth's `token_type`. Do not use `typ` from an unverified JWT to substitute for an introspection response or proof of token validity.

## 4. The `Bearer` Value and Security Meaning

A **Bearer token** per RFC 6750 is a credential that any party possessing the token can present to access resources according to granted permissions, without needing to prove possession of a cryptographic key bound specifically to the token as in pure proof-of-possession mechanisms.

Clients typically send:

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opaque-AT-orders
```

The AS may return a lowercase value:

```json
{
  "active": true,
  "token_type": "bearer",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796400600
}
```

The API can normalize `bearer` to `Bearer` in its token-type handler. However, it **must not** skip `active`, scope, audience, or object permissions merely because it sees the name Bearer.

### Protecting bearer tokens

- Transmit bearer access tokens only over **TLS** and send them only to the right API.
- Do not place tokens in URLs/query strings or logs; avoid leakage via history, proxies, tracing, or exceptions.
- Limit TTL, audience, and scope to granted permissions.
- Configure introspection caching with bounded lifetimes and appropriate revocation mechanisms.
- When stronger replay protection is needed, consider sender-constrained access tokens.

**High entropy protects against guessing tokens**, but does not protect a bearer token that has been copied. `token_type="Bearer"` also does not prove the token has not been stolen.

## 5. DPoP: When `token_type` Ties to Proof of Key Possession

OAuth 2.0 DPoP (RFC 9449) enables issuing access tokens **bound to the client's public key**. In the token response of this flow, the AS uses type `DPoP` so the client knows which mechanism to use. In an introspection system that publishes the DPoP type per contract, the Resource Server may receive `token_type="DPoP"`.

This **does not mean merely reading `token_type` verifies DPoP**. The Resource Server must:

1. Know the key to which the token is bound, e.g., metadata `cnf.jkt` containing the public key thumbprint per profile.
2. Require the client to send the token using the DPoP scheme and an appropriate proof.
3. Verify the proof signature, HTTP method `htm`, target URI `htu`, timestamp `iat`, replay-preventing `jti`, `ath` bound to the access token, and `nonce` when required.
4. Match the proof's key against the key in the token metadata.
5. Proceed to check `active`, audience, scope, expiration, and business permissions.

Example request:

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: DPoP <dpop-bound-access-token>
DPoP: <signed-proof-jwt>
```

Example introspection response **in a system supporting returning DPoP metadata**:

```json
{
  "active": true,
  "token_type": "DPoP",
  "aud": "orders-api",
  "scope": "orders:read",
  "cnf": {
    "jkt": "<jwk-thumbprint>"
  },
  "exp": 1796400600
}
```

If an API only supports Bearer, it must **reject unsupported DPoP tokens**, never ignoring the proof and treating DPoP as Bearer. If an API supports both, it must prevent clients from choosing the weaker path when a token requires proof.

### 5.1. mTLS-bound access tokens can still carry `Bearer`

Per RFC 8705, an access token can be bound to an mTLS client certificate; confirmation metadata can contain `cnf` and `x5t#S256`. Depending on the contract, `token_type` may still be `Bearer` even though the Resource Server **must verify the certificate binding on the connection/request**.

Thus, do not infer "`token_type=Bearer` means the token has no sender constraint". **Token usage type and key-binding mechanisms** must be evaluated together.

## 6. Absent `token_type`: Optional Field Is Not Default Permission

RFC 7662 allows an active introspection response **not to contain `token_type`**:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796400600
}
```

Omitting an optional field does not automatically make the response non-compliant. However, the Resource Server must have **trust rules**:

| AS/API Contract | When `token_type` is missing | Appropriate action |
|---|---|---|
| API only supports Bearer, AS guarantees every access token for this audience is only used as Bearer with no other constraints | External basis exists outside the response to identify type | Can proceed to evaluate remaining conditions if contract is explicit and trusted |
| API must distinguish Bearer from DPoP via introspection | Lacks required data to choose proof check | **Reject**, unless another designed verification source exists |
| Internal contract states AS always returns `token_type` | Integration contract violation | **Reject** and log contract error |
| `active=false` and no `token_type` | Normal: token is inactive | Reject token; do not require optional field |

An API **must not automatically default to Bearer** in a model where DPoP/mTLS may exist when it does not know what constraints the token carries. If an explicit trusted Bearer-only contract exists, the API is relying on **that contract**, not inferring facts from a nonexistent field.

### 6.1. Distinguishing absence from wrong type

The following responses have wrongly typed `token_type`:

```json
{"active": true, "token_type": null}
```

```json
{"active": true, "token_type": 123}
```

```json
{"active": true, "token_type": {"scheme": "Bearer"}}
```

Do not coerce these values to strings to accept them. `token_type="access_token"` is also not equivalent to `Bearer`: that is usually a credential name used in **`token_type_hint`**, not a presentation mechanism supported by the API.

## 7. Decision Matrix for Checking `token_type`

| `active` | `token_type` | Presentation method | Outcome |
|---|---|---|---|
| Boolean `false` | Absent | Any | **Reject**; no optional metadata needed |
| Boolean `true` | `Bearer` | `Authorization: Bearer ...` | Continue checking audience/scope/expiration/permissions |
| Boolean `true` | `bearer` | Bearer | Same meaning as `Bearer`, continue checking permissions |
| Boolean `true` | `DPoP` | DPoP with valid proof | Continue only when API implements/verifies DPoP |
| Boolean `true` | `DPoP` | Bearer without proof | **Reject**, no downgrade |
| Boolean `true` | `Bearer` | DPoP request | Reject if mismatched with presentation contract |
| Boolean `true` | `UnknownType` | Any | Reject unpermitted type |
| Boolean `true` | Missing | Bearer | Rely only on an **explicit trusted AS/API contract** if one exists |
| Boolean `true` | `null`, number, object | Any | Reject due to schema/contract error |
| String `"true"` | `Bearer` | Bearer | Reject because `active` must be boolean |

### Normalization rule

```text
if type(token_type) != JSON_STRING:
    reject
if equals_ignore_case(token_type, "Bearer"):
    usage_scheme = BEARER
else if equals_ignore_case(token_type, "DPoP") and DPoP_supported:
    usage_scheme = DPOP
else:
    reject_unsupported_type
```

Do not use `startsWith("Bearer")` or `contains("bearer")` to accept `BearerLegacy`/`FakeBearer`. Only accept **values defined and supported by the API**; if there is a custom token type, a dedicated integration contract and tests are required.

## 8. Complete HTTP Example

### 8.1. Client sends token to Orders API

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opaque-AT-orders-123
```

### 8.2. Resource Server sends introspection request

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-AT-orders-123&token_type_hint=access_token
```

In this request, `Authorization: Basic ...` is **the Resource Server's credentials**; `token=...` is **the client's token to be checked**. Communication must go over TLS, verify the right AS, and form-encode the token properly. Never send bearer tokens to untrusted endpoints or let the client choose the introspection URL.

### 8.3. AS returns result

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796400600
}
```

The API must check in order: trusted AS → `active === true` → matching `token_type` and presentation → sender constraints if any → `aud` and `scope` → `exp`/state → permissions on **order 123**. HTTP 200 from introspection is **not** a command allowing the API to return HTTP 200.

### 8.4. When token is no longer valid

```json
{"active": false}
```

Omitting `token_type` is normal. The Resource Server rejects the access token; for Bearer APIs, it usually returns `401 Unauthorized` and `invalid_token` per RFC 6750 when appropriate.

## 9. Distinguishing Introspection Errors from Token Status

| AS Result | Meaning | What should the API do? |
|---|---|---|
| HTTP 200, `active=true`, `token_type=Bearer` | AS indicates token is active and usage type | Continue permission checks |
| HTTP 200, `active=false` | Token inactive or status not disclosed | Reject credential |
| HTTP 200, `active=true`, unsupported type | Cannot enforce proper security mechanism | Fail safely / reject |
| HTTP 401/403 from introspection | Resource Server may have wrong AS auth/authz | Integration error, **do not** conclude user token was revoked |
| HTTP 429, 5xx, timeout | No reliable fresh verification data | Unexpired cache per policy or **fail closed** |
| HTTP 200, JSON has `active="true"` | Wrong type for required field | Do not allow token |

On the Resource Server side, error codes typically distinguish:

- **401:** missing token, inactive/expired token, unaccepted type or audience per contract.
- **403:** verified token lacking scope or business permission.
- **503:** introspection unavailable and no valid trusted cache, depending on API contract.

Do not turn a timeout into `active:false` as if confirmed by the AS; and certainly do not turn a timeout into `active:true` to preserve availability.

## 10. Pseudocode: Verifying `token_type` at the API

The following pseudocode only describes the logic, not replacing TLS implementation, JSON parser, Resource Server credentials, sender proof, and business policy:

```text
authorize(request, required_aud, required_scope):
    incoming_scheme, token = extract_one_authorization_credential(request)
    if token missing or malformed:
        return HTTP_401

    response = introspect_or_reuse_valid_cache(
        token, configured_AS, resource_server_credentials
    )
    if response.unavailable:
        return HTTP_503  # Không cho phép token chưa xác minh.
    if response.http_status != 200 or invalid_json(response.body):
        return HTTP_503

    metadata = response.body
    if type(metadata.active) != BOOLEAN:
        return REJECT_CONTRACT_ERROR
    if metadata.active == false:
        return HTTP_401

    if token_type_present(metadata):
        if type(metadata.token_type) != STRING:
            return REJECT_CONTRACT_ERROR
        usage = map_supported_type(metadata.token_type)
        if usage == UNKNOWN:
            return HTTP_401
    else:
        usage = determine_type_from_explicit_trusted_AS_contract()
        if usage == UNKNOWN:
            return REJECT_CONTRACT_ERROR

    if usage does_not_match incoming_scheme:
        return HTTP_401

    if sender_binding_required(metadata, trusted_contract):
        if not verify_proof_or_certificate(request, metadata):
            return HTTP_401

    if expired_or_not_yet_valid(metadata, trusted_contract):
        return HTTP_401
    if not audience_contains(metadata.aud, required_aud):
        return HTTP_401
    if not scope_contains(metadata.scope, required_scope):
        return HTTP_403
    if not authorized_for_business_object(metadata.sub, request):
        return HTTP_403_OR_404_PER_POLICY
    return ALLOW
```

**Conditions:** `introspect_or_reuse_valid_cache` must return data **from a trusted AS or cache within valid TTL**. If the API has its own policy requiring `exp`, missing `exp` must be handled per that policy. Each DPoP/mTLS request still requires fresh/matching proof on the current request.

## 11. Introspection Caching Containing `token_type`

The Resource Server can cache `active=true` responses to reduce latency and load on the AS. However, **`token_type` must not be cached as an independent access license**.

Wrong:

```text
Request đầu: AS trả active=true, token_type=Bearer.
Request sau: tìm thấy cache token_type=Bearer -> cho phép ngay.
```

Right: the cache only reuses **the verification result** within TTL and still requires checking `active`, `aud`, `scope`, expiration, and business permissions.

### 11.1. TTL cap

When the introspection response has `exp`, positive TTL should be capped:

```text
cache_ttl = min(policy_ttl, max(0, token_exp - now))
```

If the token only has 4 seconds left while policy TTL is 15 seconds, the cache must not outlive token expiration. If `exp` is absent, the API needs a tight separate TTL limit or must reject when policy mandates `exp`.

Cache keys should account for the token and trusted AS/Resource Server context; do not log raw bearer tokens or use verbatim tokens in dashboards/metric labels. A fingerprint/HMAC can be used as a cache key in a suitable design.

### 11.2. Revocation and sender constraints when caching

If the AS revokes a token while the API still caches `active=true`, the API may continue accepting the token for the remaining TTL. That is **revocation latency**, which must be measured and minimized via TTL, invalidation, or fresh status checks on sensitive operations.

Cached metadata `token_type=DPoP` and `cnf.jkt` **does not replace** verifying **each request's DPoP proof**. Similarly, caching an mTLS-bound token does not replace checking the certificate bound to the current request/connection.

## 12. Real-World Scenario: Orders API Supporting Bearer and DPoP

An e-commerce platform has two clients calling `Orders API`:

- `Orders Portal` uses opaque Bearer access tokens.
- `Orders Mobile` uses DPoP-bound access tokens.
- The Authorization Server provides introspection and metadata according to the token mechanism issued to each client.

| Situation | `token_type` from AS | Client presentation | Right decision |
|---|---|---|---|
| Portal has valid token | Bearer | Bearer, valid scope/audience | Allow when data permissions pass |
| Mobile has valid token | DPoP | DPoP with valid proof | Allow when data permissions pass |
| Mobile token copied | DPoP | Bearer without proof | Reject |
| Mobile sends wrong-key proof | DPoP | Invalid DPoP proof | Reject |
| Token revoked | Usually absent when `active=false` | Any | Reject |
| Token active but wrong audience | Bearer | Bearer | Reject at Orders API |
| AS temporarily disconnected | No new verification response | Any | Unexpired cache if policy allows; otherwise fail closed |

The success of this mechanism depends on the API **not downgrading DPoP to Bearer**, while **not treating Bearer as sufficient permission**. For opaque tokens, introspection helps the API obtain state and policies from the AS, while the API always retains responsibility for protecting specific data.

## 13. Recommended Test Cases

| Test case | Input/response data | Expectation |
|---|---|---|
| Normal Bearer | `active=true`, `token_type="Bearer"` | Proceed to check aud/scope/permissions |
| Lowercase Bearer | `token_type="bearer"` | Normalize properly per OAuth |
| Inactive token | `active=false`, missing `token_type` | Reject without requiring optional field |
| Missing token type | `active=true`, no `token_type` | Enforce AS/API policy properly |
| Wrong field type | `token_type=null` or 123 | Reject contract error |
| Unknown type | `token_type="UnknownType"` | Do not accept |
| Confused hint | `token_type="access_token"` | Do not treat as Bearer |
| DPoP used as Bearer | `token_type="DPoP"`, Bearer request | Reject to prevent downgrade |
| Fake DPoP proof | `ath`/`htu`/`jti` or key mismatch | Reject |
| mTLS-bound token | `cnf.x5t#S256` mismatches certificate | Reject even if `token_type=Bearer` |
| Active token but wrong aud | `aud=payments-api` | Orders API rejects |
| Token missing scope | Lacks `orders:write` for write endpoint | 403 or equivalent contract |
| Cache near expiration | `exp` 3 seconds left, configured TTL 15 seconds | Do not cache past `exp` |
| AS network error | Timeout, no valid cache | Fail closed, service error |
| Wrong introspection credentials | HTTP 401 from AS | Does not mean access token is inactive |

Also monitor the rate of unsupported `token_type`, sender proof failures, cache hit/miss, and latency from AS revocation to API rejection. **Never put raw access tokens, DPoP proofs, or introspection credentials in logs**.

## 14. Common Misconceptions

**"`token_type` must have the value `access_token`."** False. `access_token` is typically used in `token_type_hint`; `token_type` is a mechanism name like `Bearer`.

**"`token_type="Bearer"` means the token is in opaque format."** False. A JWT access token can also be Bearer.

**"Having `token_type="Bearer"` means the token is currently valid."** False. Must check `active`, expiration, and other metadata.

**"RFC 7662 requires every active response to have `token_type`."** False. It is an optional field.

**"Missing `token_type` always allows Bearer."** False. You can only rely on an explicit trusted AS/API contract; if facts are insufficient, reject.

**"HTTP 200 from introspection means the API must return 200."** False. HTTP 200 can contain `active:false`; even an active token may lack permissions.

**"Bearer means no need to check `cnf`."** False. Some tokens still carry mTLS bindings or sender constraints per profile.

**"A DPoP token can be sent as Bearer if the AS reports active."** False. That bypasses proof of key possession.

**"`token_type` set by the client itself in a header is also trustworthy."** False. The API only trusts the configured AS or grounded verification contracts, not arbitrary claims from the client.

## 15. Implementation Checklist and Conclusion

### Checklist

1. Define **supported `token_type` values** for each Resource Server.
2. Distinguish `token_type`, `token_type_hint`, access/refresh/ID tokens, and opaque/JWT.
3. Send introspection over TLS to a trusted AS, authenticate the Resource Server separately, and do not log raw tokens.
4. Check `active` as exact boolean; handle `active=false` before evaluating optional metadata.
5. For active tokens, validate `token_type` as a JSON string if present; normalize type names per OAuth convention.
6. If the field is absent, enforce an explicit **AS/API contract** or reject when facts are insufficient.
7. Never accept unknown types or allow clients to downgrade DPoP to Bearer.
8. Verify DPoP proof/mTLS binding when required by the token and policy.
9. Always check audience, scope, expiration, issuer, and permissions on the specific resource.
10. Cache introspection with bounded TTL and revocation policy; every request still verifies sender proof when needed.
11. Distinguish inactive tokens from introspection HTTP 401, timeouts, or 5xx; fail closed when unable to verify.
12. Test missing/wrongly typed fields, case-insensitivity, downgrade, sender constraints, revocation, and service errors thoroughly.

### Conclusion

**`token_type` in an introspection response** describes the **token type/usage mechanism** announced by the Authorization Server, typically `Bearer` and potentially another supported profile type like `DPoP`. It is an **optional** field in RFC 7662, not synonymous with `token_type_hint`, not the `active` status, and does not determine whether the token is opaque or JWT.

With **opaque access tokens**, security is ensured when the Resource Server combines **`active`, token type or trust contract, scope, audience, expiration, sender constraints, and business permissions**, while properly managing caching, revocation, and outage handling. This prevents **token confusion**, **downgrade attacks**, and accepting tokens merely because they bear a familiar type name.

**Standards References:** RFC 6749 (OAuth 2.0, sections 5.1 and 7.1), RFC 6750 (Bearer Token Usage), **RFC 7662 (OAuth 2.0 Token Introspection, section 2.2)**, RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), RFC 9449 (DPoP), and RFC 9700 (OAuth 2.0 Security Best Current Practice).
