# What Introspection Is

**Chapter:** Token introspection  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In OAuth 2.0, when a Client sends an access token to call an API, the **Resource Server (RS)** needs to know whether the token is currently recognized as valid by the **Authorization Server (AS)**. With an **opaque access token**, the token string does not self-present claims such as subject, scope, or expiration date. The RS usually needs to ask an authoritative source rather than trying to decode the token string.

**Token introspection** is a mechanism standardized in **RFC 7662**, allowing a party authorized by the AS (typically the RS) to send a token to the **introspection endpoint** and receive a response describing its **active state** along with metadata permitted to be disclosed. The purpose is to help the RS verify the token before processing the protected resource.

Key point: **introspection provides evidence about the token; it does not by itself replace authorization decisions at the API**. Even when the response has `"active": true`, the RS still has to check audience, scope, expiration, sender constraints if any, and permissions on the business resource.

## 1. Why is token introspection needed?

Suppose `orders-web` has received an access token to read the order list. The Client sends the token to `orders-api`:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_k7M2q9T4v6R8_example
```

The string `opa_k7M2q9T4v6R8_example` is only an example. The RS cannot look at the string to answer with certainty:

- Was this token truly issued by a trusted AS?
- Has the token expired, been revoked, or been invalidated by policy?
- Is the token intended for `orders-api` or for another API?
- Does the token have the `orders:read` permission?
- Which subject is the token associated with, and is that subject allowed to view a specific order?

Introspection helps the RS ask the AS about the **current state and metadata**. The AS can manage tokens using a database, a key-value store, grant state, or another solution. The RS does not need to know internal storage details; it only needs to trust the **introspection contract** and perform the checks on its side.

### Introspection solves the state-change problem

A token can **have been valid at issuance** but later be revoked, expire, or no longer be accepted by the AS. If the RS only trusts the decision at issuance time, locking an account or revoking permissions may not take effect in time at the API.

When using introspection, the AS can return `active: false` in subsequent checks after the token is no longer valid. However, **when the RS learns this depends on lookup frequency and caching**: if the RS keeps an `active: true` result in cache, revocation at the AS may not take effect immediately at the RS.

## 2. Where does introspection sit in the OAuth 2.0 model?

| Component | Example | Responsibility |
|---|---|---|
| **Resource Owner** | An employee using the application. | Can authenticate and approve permissions when the grant requires a user. |
| **OAuth Client** | `orders-web`. | Requests an access token using an appropriate grant, keeps it secret, and sends the token when calling the API. |
| **Authorization Server (AS)** | `auth.example.test`. | Issues tokens, manages validity, and provides the introspection endpoint to parties authorized to query it. |
| **Resource Server (RS)** | `orders-api`. | Protects the API, verifies tokens, and checks permissions on resources. |
| **Token/Grant Store** | Internal state store of the AS. | Stores or provides token state, scope, lifetime, and revocation information. |

In a common design, the **RS** calls the introspection endpoint **directly to the AS over HTTPS** and uses a credential dedicated to introspection. The Client does not need and is usually not allowed to call this endpoint. The AS must authenticate and authorize the introspecting party so as not to turn the endpoint into a public service that can probe tokens.

### Diagram of a single API call

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server (orders-api)
    participant AS as Authorization Server
    participant S as Token Store
    C->>RS: GET /orders + Bearer opaque token
    RS->>RS: Trích xuất token; kiểm tra request
    RS->>AS: POST /introspect + xác thực RS
    AS->>S: Tra cứu token và trạng thái
    S-->>AS: Hiệu lực, thời hạn, scope, audience...
    AS-->>RS: JSON active + metadata được phép
    alt Token active, đúng audience/scope và quyền nghiệp vụ
        RS-->>C: 200 OK + dữ liệu
    else Token inactive hoặc không đủ quyền
        RS-->>C: 401 hoặc 403 tùy trường hợp
    else Không thể introspect do sự cố
        RS-->>C: Không cấp quyền; lỗi phụ thuộc, ví dụ 503
    end
```

**Trust boundary:** The Client is the party presenting the token; the AS is the source confirming validity; the RS is the party deciding access. Do not let the Client self-declare that its token is `active` or send unverified claims for the RS to use instead of introspection.

## 3. What does RFC 7662 specify?

**RFC 7662 — OAuth 2.0 Token Introspection** defines how an authorized party asks the AS about token state. The core parts include:

1. **Introspection endpoint:** an endpoint provided and protected by the AS. The specific URL is configured/published by the AS, and must not be chosen by the Client in a request to the RS.
2. **HTTP POST request:** the body is sent as `application/x-www-form-urlencoded`, with the required parameter `token` and optional `token_type_hint`.
3. **Authentication and authorization of the caller:** the AS checks whether the RS/introspecting party is allowed to ask and receive information about the token.
4. **JSON response:** the Boolean `active` field is required in a valid introspection response; other fields provide metadata depending on the case.
5. **Channel and information protection:** communication over TLS/HTTPS; the AS avoids disclosing unnecessary token metadata to unauthorized parties.

RFC 7662 **does not require every token to be opaque**, does not prescribe a database schema, and does not turn an introspection response into a business authorization decision. JWT tokens can also be introspected if the system needs centralized state checking.

### Request parameters

| Parameter | Required? | Role |
|---|---|---|
| **`token`** | Yes | The token value to inspect; the RS forwards the exact received string, form-encoded when building the request. |
| **`token_type_hint`** | No | A hint about the token type to help the AS optimize lookup, e.g., `access_token`. Not proof of token type or validity. |

The AS may support extension parameters under a private contract, but the RS should not rely on them without a clear specification or agreement.

## 4. Request and response examples

The RS calls the endpoint configured by the AS, with a dedicated authentication mechanism for the RS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_k7M2q9T4v6R8_example&token_type_hint=access_token
```

**Implementation note:** the value after `Authorization: Basic` in the example is only a placeholder. In practice, the client authentication header must be constructed properly according to the mechanism supported by the AS. Other mechanisms such as mTLS or private-key JWT can be used if configured. The connection must use HTTPS, verify certificates, and use a fixed endpoint; do not print tokens or RS authentication credentials to logs.

### When the token is active

The AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "iat": 1893455400
}
```

`active: true` states that the AS currently recognizes the token as active **according to the AS's evaluation and the permissions of the introspecting party**. Other fields can help the RS check token usage conditions. The AS may return fewer fields or add extension fields; the RS and AS must agree on which data is **required for each API**.

### When the token is inactive

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**HTTP 200 here does not mean the token is valid.** It only means the introspection request was processed successfully. The token may not exist, may have expired, may have been revoked, or the AS may not allow the querying party to know detailed status. For an inactive token, a minimal response helps avoid disclosing information that could be used to probe credentials or users.

### When the introspection request fails

For example, the RS misconfigures its credential for calling the AS:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="token-introspection"
Content-Type: application/json

{
  "error": "invalid_client"
}
```

This is only an **illustration of how an AS might report an introspecting party authentication error**, not a mandatory JSON structure for every AS in this situation. The AS may return HTTP/protocol errors appropriate to the authentication method used. **An HTTP 401 returned by the AS to the RS is different from `active: false`**; the RS must not attribute all communication errors to the Client's token being invalid.

## 5. Properly understanding the `active` field and metadata

An introspection response commonly involves the following fields:

| Field | Interpretation | Notes |
|---|---|---|
| **`active`** | Boolean indicating whether the token is currently active according to the AS. | **Required** in a valid introspection response; must be a Boolean, do not accept the string `"true"`. |
| **`scope`** | Space-separated string of scopes, e.g., `orders:read orders:write`. | Check each scope according to explicit rules; do not match by substring. |
| **`client_id`** | The Client to which the token was issued. | Do not assume it equals the user identity. |
| **`sub`** | The subject of the token, if present. | A `client_credentials` token does not necessarily have a user subject. |
| **`username`** | Human-readable user name according to the AS, if provided. | Do not use as an authorization key if the system needs a stable identifier. |
| **`aud`** | Intended target/resource receiving the token. | String or list format depending on the representation accepted by the contract. |
| **`iss`** | Issuer of the token. | Can be used to verify AS/tenant binding when required by the system. |
| **`exp`** | Expiration timestamp, in seconds since the Unix epoch. | Different from `expires_in` of the token endpoint; the RS must handle the type/time unit properly. |
| **`iat`, `nbf`** | Issued-at timestamp, not-before timestamp. | Check according to policy and bounded clock skew. |
| **`token_type`** | Token usage type, e.g., `Bearer`. | Not independent proof that the token has permission for the API. |
| **`jti`** | Token identifier when provided by the AS. | Does not replace `active` or permission checks; limit data exposure when unnecessary. |

Most metadata is **optional under RFC 7662**. If the RS must verify audience but the AS response does not have `aud` and there is no equivalent trustworthy resource binding, the RS **must not assume the token is intended for it**. Similarly, when an endpoint requires `orders:read`, the absence of `scope` cannot be interpreted as the token having all scopes.

**Distinguish** `exp` in introspection (a Unix timestamp, e.g., the number `1893456000`) from `expires_in` in a token response (the number of seconds the token remains valid at issuance time). Example values do not reflect real deployment times.

### Distinguishing an active token from permitted access

A token can be `active: true` yet:

- Have `aud = payments-api` while the request goes to `orders-api`.
- Have `scope = orders:read` while the Client is calling `POST /orders` which needs `orders:write`.
- Have sufficient scope and audience, but the user does not belong to the organization owning the specific order.
- Be bound to an mTLS certificate/DPoP key while the request does not prove the right sender.

In those situations, the RS **must deny** according to policy even though the AS recognizes the token as still active.

## 6. How the Resource Server decides after introspection

A safe verification flow can proceed in this order:

1. Read **one** access token from the `Authorization: Bearer` header; reject requests that are missing, malformed, or have ambiguous credential supply.
2. Look up an introspection result that is **still valid under the cache policy** if caching is allowed; if none exists, call the configured AS endpoint.
3. If calling introspection fails, there is no trusted JSON, or `active` is missing or not a Boolean, **do not grant access**.
4. If `active === false`, reject the access token.
5. If `active === true`, check the required fields: issuer/tenant when a policy applies, audience, lifetime, scope, and sender constraint if applicable.
6. Finally, apply **business authorization** for the specific resource before deciding to return data.

### Illustrative pseudocode

```text
function authorize_get_order(request, order_id):
    token = extract_one_bearer_token(request)
    if token is missing_or_malformed:
        return 401

    introspection = read_valid_cache_if_permitted(token)
    if introspection is absent:
        response = call_configured_introspection_endpoint(token)
        if response.network_error or response.http_error:
            return 503       # Chưa xác minh được; không suy đoán token active
        if not trusted_json_with_boolean_active(response):
            return 503       # Phản hồi lỗi giao thức hoặc không tin cậy
        introspection = response.json
        cache_only_if_AS_and_local_policy_permit(response)

    if introspection.active is not true:
        return 401
    if not matches_required_audience(introspection.aud, "orders-api"):
        return 401
    if token_expired_or_not_yet_valid(introspection):
        return 401
    if not has_scope(introspection.scope, "orders:read"):
        return 403
    if not sender_constraint_valid_if_required(request, introspection):
        return 401
    if not can_read_order(introspection.sub, order_id):
        return 403

    return 200
```

The pseudocode illustrates **security decisions**, not a production library. Real implementations must precisely define the claims contract, token types, clock skew policy, cache keys, tenant boundaries, and HTTP error mappings. Do not use defaults like `aud = any` or `scope = *` when the AS does not provide the required field.

### Differences between 401, 403, and 503

| Situation at the RS | Usually appropriate response |
|---|---|
| No access token or token is not accepted, `active: false`. | **401 Unauthorized**, with `WWW-Authenticate: Bearer` per RFC 6750 when appropriate. |
| Token is authenticated but lacks scope or insufficient permissions to access the resource. | **403 Forbidden**, can use `insufficient_scope` per RFC 6750. |
| AS timeout, RS fails to authenticate to the introspection endpoint, malformed JSON schema, or AS error. | **503 Service Unavailable** or a dependency error per the API contract; do not conclude the Client sent an invalid token. |

An example `401` with an invalid bearer token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

For insufficient scope, the RS can return:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
```

Do not disclose overly detailed internal reasons such as which account the token belongs to, why it was revoked, or AS database table names.

## 7. How do introspection and JWT differ?

**Opaque tokens and JWTs are ways of representing access tokens**, whereas **introspection is a state-checking protocol**. They do not sit on the same axis of choice.

| Aspect | Opaque access token | Self-contained JWT access token |
|---|---|---|
| Token string | The recipient cannot infer meaningful claims from the string itself. | A signed JWT's payload is usually readable; the signature helps verify integrity/origin. |
| Typical verification | The RS looks up state from the AS, typically using introspection. | The RS can verify the signature and claims `iss`, `aud`, `exp` locally. |
| Early revocation | The AS can change the state; the RS sees it on a new lookup or when cache expires. | An RS verifying signatures locally does not automatically know about revocation; another state mechanism is needed for fast revocation. |
| Latency impact | Calling introspection can increase network cost/AS dependency. | Local verification reduces calls to the AS but requires key/JWKS management and validation policies. |
| Metadata exposure | The Client does not read claims directly from an opaque string. | A signed JWT payload is not considered secret; signing does not mean encryption. |

A **JWT can still be introspected** so the RS knows its revocation status; an **opaque token can also be checked via an internal state store** without using HTTP introspection. The deciding point is **where the RS obtains state evidence, and how fresh that evidence is**, along with operational needs.

## 8. Token revocation and limits of "current" state

If the AS revokes a token per RFC 7009 or an administrative process, subsequent introspection calls can return `active: false`. This is an advantage of a centralized stateful design, but it does not mean every RS learns of the change at the exact same moment.

Suppose:

- 09:00:00 — `orders-api` introspects the token, receives `active: true`, and caches it for 30 seconds.
- 09:00:01 — The AS revokes the token.
- 09:00:02 — The Client continues sending the token to `orders-api`.
- 09:00:30 — The RS's cache expires, the RS introspects again, and receives `active: false`.

Without a cache invalidation mechanism, **the RS may continue accepting the token until nearly 09:00:30** if other conditions still pass. Therefore, a requirement such as "locking an account must block the API immediately" needs to be translated into a measurable **maximum revocation lag**, accompanied by cache policy and testing.

**Token revocation is different from SSO logout.** Clearing cookies at the AS or Client does not automatically render issued access tokens inactive. The system must decide whether to revoke tokens per session, per grant, or per account and ensure the AS updates state accordingly.

## 9. Caching introspection: performance vs. revocation lag

Calling the AS on every request gives the RS fresh data but can increase latency, load, and dependence on AS availability. Caching reduces call volume, yet introduces a **stale-result window**.

### Caching rules to follow

1. **Respect AS directives**: if the response contains `Cache-Control: no-store` or the AS contract does not permit storage, the RS does not cache the result.
2. **Use a lookup key that does not expose the bearer token**: an HMAC/digest can be used, binding the key to the AS/tenant, RS, and appropriate verification context. Do not put raw tokens into logs or key names in telemetry systems.
3. **Bound cache lifetime**: if the response has `exp`, positive cache TTL must not exceed the token's remaining lifetime; if `exp` is missing, use a short TTL and an authoritative contract.
4. **Do not cache infrastructure errors as valid conclusions**: timeouts, HTTP 5xx, unparseable responses, or the RS being denied introspection permission are not standard `active: true` or `active: false` results.
5. **Consider negative caching**: cache `active: false` briefly or do not cache depending on requirements to avoid keeping stale conclusions when a distributed system has synchronization lag.
6. **Do not cache business permissions indefinitely**: a token being active does not prove the user is always allowed to view the same record.

When the AS allows caching, a conceptual TTL can be calculated:

```text
effective_ttl = min(
    local_policy_ttl,
    response_cache_max_age_if_any,
    token_expiry - now
)

# Chỉ dùng giới hạn nào được biết rõ; nếu AS cấm cache thì bỏ qua hoàn toàn.
# Không bao giờ cho TTL dương vượt thời hạn token đã xác minh.
```

In the example, `response_cache_max_age_if_any` is not a mandatory OAuth value; it is a limit from policy/cache directives if present. If near-instant revocation is needed, an RS can introspect every request, use a very short cache, or receive reliable invalidation events. Each option has different costs.

## 10. When introspection is unavailable

The introspection endpoint may time out, return 5xx errors, be overloaded, or lose connectivity to the token store. **Being unable to verify a token does not mean the token is active.**

| Situation | Classification | RS decision |
|---|---|---|
| HTTP 200 + `active: false`. | Token is not recognized as active by the AS. | Reject the token. |
| HTTP 200 + `active: true` and matching metadata. | Token is active per AS conclusion. | Continue checking audience, scope, and business permissions. |
| HTTP 401/403 from the introspection endpoint. | The RS is not properly authenticated/authorized by the AS. | Do not grant access; resolve configuration error between RS–AS. |
| HTTP 429, 5xx, or timeout. | Token state cannot be determined. | Fail closed; return an appropriate service error, retry with bounds if appropriate. |
| Body is not valid JSON or `active` has wrong type. | Contract/protocol error. | Do not grant access. |
| Valid, unexpired active cache exists and AS allows using it. | Previously verified evidence within an accepted window. | Can be used per risk policy, still checking other permissions. |
| Only expired-TTL cache exists. | No sufficiently fresh evidence remains. | Do not extend cache indefinitely just to keep the API running. |

### Fail closed does not mean always returning 401

**Fail closed** is the principle of **not granting access when valid evidence is missing**. When the AS fails, the RS can return **503 Service Unavailable** instead of **401**, because the Client did not necessarily send an invalid token. This helps prevent the Client from entering futile re-login loops whenever the AS is temporarily unavailable.

Operational measures typically include short timeouts, concurrency limits, retries with backoff/jitter, circuit breakers, caches with clear TTLs if permitted, and response time monitoring. Do not retry infinitely to avoid overloading the AS further.

## 11. Protecting the introspection endpoint and token data

Introspection carries **bearer tokens** and can return sensitive metadata. Therefore, the introspection endpoint itself is a security component:

| Risk | Design measure |
|---|---|
| Unauthorized parties using the endpoint to probe tokens or accounts. | The AS authenticates and authorizes the introspecting party; restricts returned metadata. |
| Token exposure in logs, URLs, traces, or monitoring. | Use form POST over HTTPS; redact tokens/credentials from logs and error responses. |
| The RS sends the token to an externally specified endpoint. | Use only trusted configured endpoints; verify HTTPS and certificates; prevent SSRF. |
| An attacker has a stolen bearer token and tries calling the API. | Least-privilege scope/audience, short lifetime, revocation; consider mTLS/DPoP when replay protection is needed. |
| Metadata from the AS is misused. | Return only necessary claims to authorized RSs; restrict read access and protect cache. |
| Multi-AS/multi-tenant systems mis-trust tokens. | Bind introspection to the right issuer/tenant and check API constraints. |

**Opaque tokens are not a bearer-token encryption mechanism.** Even though claims cannot be read from the string, a party holding a valid bearer token can try to use it. Introspection checks status but does not by itself prove the request sender to the RS is the original token recipient. When using sender-constrained tokens, the RS must fully verify mTLS/DPoP proof according to the corresponding design.

## 12. Testing a Resource Server that uses introspection

For `GET /orders/42` requiring audience `orders-api` and scope `orders:read`, some valuable test cases include:

| Data/state | Expected outcome |
|---|---|
| `active: true`, correct audience and scope, user has permission on order 42. | Allow reading data. |
| `active: false`, no metadata. | Reject token, typically 401. |
| `active: true`, `aud=["payments-api"]`. | Reject token due to wrong audience. |
| `active: true`, `scope="orders:write"`. | Reject operation requiring `orders:read`, typically 403. |
| `active: true` and right scope, but subject has no permission on order 42. | Reject per business authorization. |
| HTTP 200, `"active": "true"` (string instead of Boolean). | Do not treat token as valid; record AS contract error. |
| AS timeout; no valid cache. | Do not grant access, report dependency error. |
| AS revokes token right after an active cache entry. | Measure latency until RS stops accepting the token per designed TTL/invalidation. |
| Newly issued token, but an AS cluster has not synchronized state yet. | Detect read-after-write consistency errors; do not pass just because the token looks new. |
| RS has misconfigured introspection credentials. | Do not grant access; alert operations per AS HTTP status. |

Tests must verify **HTTP behavior**, **security invariants**, and **resilience**. Do not just test "a good token gets HTTP 200" and consider the introspection integration complete.

## 13. Key takeaways and self-check questions

**Key takeaways:**

- **Token introspection (RFC 7662)** is the mechanism by which an RS/authorized party asks the AS about a token's status and metadata.
- **`active` is the required Boolean** of a valid introspection response. `active: false` differs from timeouts, HTTP errors, or malformed JSON schemas.
- **`active: true` is not enough to grant access.** The RS still checks audience, scope, lifetime, sender-constraining if any, and business permissions.
- **Opaque tokens are commonly checked via introspection**, though introspection can also apply to JWTs; it is a verification protocol, not a token format.
- **Caching is only used when permitted**, with TTL not exceeding authoritative limits; cache duration can delay revocation effect.
- **Fail closed and protecting the introspection endpoint** help the system maintain trust boundaries when the AS or network fails.

**Question 1:** The RS calls introspection and receives HTTP 200 with `{"active": false}`. Is the token valid?  
**Answer:** No. HTTP 200 only says the introspection request was processed; `active: false` requires the RS to reject the token.

**Question 2:** The RS receives `active: true` but the audience is `payments-api`. Can `orders-api` return data?  
**Answer:** No. The token is not intended for this RS.

**Question 3:** The AS loses connectivity. Can the RS assume an opaque token is still valid if the string looks like a real token?  
**Answer:** No. It can only use valid evidence from an unexpired cache if AS/RS policy permits; otherwise fail closed.

**Question 4:** Does a JWT whose signature has been verified need introspection?  
**Answer:** It depends on the architecture. A self-contained JWT can be verified locally, but introspection or additional state checking is useful when awareness of revocation/new policies is needed.

### Standards references

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
