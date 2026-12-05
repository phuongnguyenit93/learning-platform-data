# Token Issuance Errors

**Chapter:** Token issuance  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In OAuth 2.0, **issuing an access token** is a security decision made by the **Authorization Server (AS)**. Before returning a token, the AS must verify the grant type, Client identity when needed, authorization proof, scope, target resource, and validity conditions. When any condition is unmet or the system cannot complete issuance, **the token endpoint must reject or return an appropriate error**.

With **opaque access tokens**, the AS normally creates an unpredictable secret value and manages its metadata/state. This adds a critical operational risk: if the AS returns a token before state can be consistently verified, the Client receives a token while the **Resource Server (RS)** sees `active: false` when calling **introspection**. Therefore, issuance error handling must cover **OAuth validation**, **state commit**, **network response**, and **Client retry behavior**.

This lesson explains token endpoint error codes per RFC 6749, errors specific to Authorization Code + PKCE, Client Credentials, and Refresh Token, how to distinguish grant errors from infrastructure errors, protecting sensitive information, and operating safely when incidents occur.

## 1. Where do token issuance errors occur?

An OAuth 2.0 transaction usually has multiple verification points:

| Stage | Example errors | Who handles it? |
|---|---|---|
| **Authorization endpoint** | Client sends disallowed redirect URI; user denies consent; login fails. | AS and Client handle via appropriate redirect/display protocol. |
| **Token endpoint** | Expired code, wrong PKCE, Client authentication failure, disallowed grant. | AS returns token endpoint error; Client handles per error code. |
| **Persisting/retrieving state on issuance** | Database error, lookup key collision, partial commit, slow state replication. | AS prevents publishing unverifiable tokens and logs operational errors. |
| **Response transit** | AS committed yet connection dropped before Client received the token. | Client handles uncertain outcome; AS protects single-use grant semantics. |
| **Using token at API** | Revoked token, wrong audience, insufficient scope, or introspection timeout. | RS handles authentication/authorization errors and informs Client appropriately. |

**Issuance errors at the token endpoint differ from verification errors at the Resource Server.** For example, `invalid_grant` is an error a Client can encounter when exchanging an authorization code, whereas `active: false` is the result the AS returns to the RS when introspecting a token. Do not share one handling branch simply because both cause the final request to be denied.

### Issuance sequence and potential failure points

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant S as Token/Grant Store
    participant RS as Resource Server
    C->>AS: POST /token với grant và client authentication
    AS->>AS: Kiểm tham số và xác thực Client
    alt Yêu cầu hoặc Client không hợp lệ
        AS-->>C: OAuth error (ví dụ invalid_request, invalid_client)
    else Request hợp lệ
        AS->>S: Xác minh grant/code/refresh token
        alt Grant không hợp lệ hoặc không được phép
            S-->>AS: Từ chối
            AS-->>C: OAuth error (ví dụ invalid_grant)
        else Grant được phép
            AS->>AS: Xác định scope, audience, TTL
            AS->>AS: Sinh opaque token bằng CSPRNG
            AS->>S: Commit grant state + token metadata
            alt Commit thất bại
                S-->>AS: Lỗi
                AS-->>C: Lỗi hạ tầng, không phát hành token chưa commit
            else Commit thành công
                S-->>AS: OK
                AS-->>C: access_token + token_type + expires_in
                C->>RS: Gọi API bằng Bearer token
                RS->>AS: Introspect opaque token
                AS-->>RS: active + metadata được phép
            end
        end
    end
```

The diagram illustrates the principle: **never publish an opaque token when issuance state is not yet ready for verification**. If the network drops after commit yet before the Client receives the response, the AS may have already issued the token; the Client **must not assume the transaction completely failed and replay the grant as unused**.

## 2. Error response structure of the token endpoint

Per **RFC 6749, section 5.2**, when a token request is invalid, the AS typically returns **HTTP 400 Bad Request** with a JSON body containing the **`error`** field. The `error_description` and `error_uri` fields are optional.

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_grant",
  "error_description": "The authorization grant is invalid or expired"
}
```

Field meanings:

| Field | Level | Purpose |
|---|---|---|
| **`error`** | Required in OAuth token endpoint error responses per RFC 6749. | Machine-processable code, e.g. `invalid_client` or `invalid_grant`. |
| **`error_description`** | Optional. | Short diagnostic description; not a contract for Clients to parse by exact wording. |
| **`error_uri`** | Optional. | URL to error documentation if provided by the AS. |

**Do not rely solely on HTTP status.** `invalid_client` can accompany HTTP 401 depending on authentication method; AS dependency errors may return 5xx; when the token endpoint returns 400, the Client needs to read `error` to know whether to fix the request, re-authenticate, or stop.

A successful response has a different structure:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_EXAMPLE_RANDOM_TOKEN",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

This is an **opaque token** example; the Client cannot read claims by decoding the `access_token` value. A token may only be used once the AS has issued it successfully and the Client has received a valid response. An **HTTP 200 response missing `access_token` or `token_type`** is a contract/response error, never to be treated as success by the Client.

## 3. Six common standard error codes at the token endpoint

RFC 6749 defines the following `error` values for the token endpoint:

| Error code | Common cause | Appropriate Client behavior |
|---|---|---|
| **`invalid_request`** | Missing required parameter; duplicate parameter; malformed format; sending multiple Client auth methods in one request. | Fix request/configuration; do not retry the exact request infinitely. |
| **`invalid_client`** | AS could not authenticate Client, e.g. wrong secret or unsuitable auth method. | Check config/credentials; do not move secrets to browser or blindly try multiple secrets. |
| **`invalid_grant`** | Grant/code/refresh token invalid, expired, revoked, reused, or mismatched Client/redirect URI. | Stop using that grant; initiate a new authorization transaction when appropriate. |
| **`unauthorized_client`** | Client was identified yet **is not permitted to use the requested grant type**. | Fix Client registration/select an allowed grant. |
| **`unsupported_grant_type`** | AS does not support the grant type in the request. | Fix grant choice per AS capabilities; do not invent unsupported types. |
| **`invalid_scope`** | Requested scope invalid, unrecognized, malformed, or out of allowed range. | Request valid scopes complying with authorization policy. |

These codes are used to decide **behavior**, rather than using the `error_description` message as logic criteria. If the AS has extension error codes, the Client must handle them per the AS contract; do not guess that every `error` string outside the table above means `invalid_grant`.

### Special note on `invalid_client` and HTTP 401

RFC 6749 permits the token endpoint to return **HTTP 401 Unauthorized** with `invalid_client`. When a Client attempts to authenticate using the `Authorization` header and authentication fails, the AS must return 401 along with the corresponding **`WWW-Authenticate`** header. Example with the Basic method:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="oauth2-token"
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_client"
}
```

This HTTP 401 is the result of **the AS rejecting Client authentication at the token endpoint**, distinct from the HTTP 401 returned by the **RS** when a bearer access token is missing/expired. Handling must clearly distinguish the endpoint originating the error.

## 4. Errors when exchanging Authorization Code + PKCE

In the **Authorization Code flow**, the Client receives a short-lived authorization code via redirect and exchanges it at the token endpoint. PKCE binds the code to the original transaction via `code_verifier` and `code_challenge`.

An illustrative token request:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-client-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_EXAMPLE&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=VERIFIER_EXAMPLE
```

The `CODE_EXAMPLE` and `VERIFIER_EXAMPLE` fields are placeholders only. The AS needs to verify:

1. Whether the **authorization code exists, is unexpired, and has not been exchanged**.
2. Whether the code was issued **to the exact Client** calling the token endpoint.
3. Whether `redirect_uri` matches the value bound to the code/authorization request per protocol rules.
4. Whether `code_verifier` matches the `code_challenge` linked to the code, per `S256` and PKCE policy.
5. Whether the Client is permitted to use `authorization_code` and still meets policy conditions.

| Situation | Typical error | Handling |
|---|---|---|
| Code expired or already used. | `invalid_grant` | Abort transaction, start a new authorization flow if appropriate. |
| Code issued to another Client. | `invalid_grant` | Do not issue token; investigate configuration or anomalous activity. |
| `redirect_uri` mismatches code binding. | `invalid_grant` | Fix redirect config; never switch to an arbitrary redirect. |
| PKCE verifier wrong against challenge bound to code. | `invalid_grant` | Do not try guessing other verifiers; create a new transaction. |
| Missing `code` or required parameter. | `invalid_request` | Fix request and transaction state management. |
| Confidential Client sends wrong secret. | `invalid_client` | Fix Client credentials; never use the token endpoint to brute-force secrets. |

**Critical security requirement:** the AS must guarantee a code **can be exchanged only once**, even when two requests arrive concurrently. If the AS merely checks `used=false` and updates after returning the token, two requests can both succeed under a race condition.

### Redirects and authorization endpoint errors are a separate issue

When a user denies authorization, the authorization endpoint may redirect to the Client with `error=access_denied` if the callback has been verified as safe. If the initial `redirect_uri` is invalid, the AS **must not redirect errors to that address**.

The codes **`server_error`** and **`temporarily_unavailable`** are defined by RFC 6749 in the context of **authorization endpoint** responses (when errors must be returned via redirect). They **are not among the six standard token endpoint error codes in section 5.2**. For infrastructure failures at the token endpoint, the Client must examine HTTP status and AS contract; do not assume the endpoint must return those two codes.

## 5. Errors when issuing tokens with Client Credentials

With `grant_type=client_credentials`, the Client uses its own identity and credentials to request a token; there is no authorization code or browser user login step in this transaction.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-service-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports%3Aread
```

Typical errors:

- **`invalid_client`:** Client could not be authenticated, wrong key/secret, or authentication method is unacceptable.
- **`unauthorized_client`:** Client is not permitted to use Client Credentials even though it may be recognized.
- **`invalid_scope`:** Client requested a scope unapproved by the AS or malformed scope.
- **`unsupported_grant_type`:** AS does not support `client_credentials` at the called endpoint.
- **5xx/timeout errors:** token issuance system is temporarily unavailable; does not mean the Client lost permissions.

Tokens issued under Client Credentials typically represent the **service or Client**, and should not arbitrarily receive a user `sub`. If the AS returns an opaque token, the RS must still verify `active`, audience, scope, and application permissions via introspection.

### Audience requests and resource indicators

The AS may restrict tokens by target resource, e.g. `reports-api`. If supporting **RFC 8707 Resource Indicators**, the Client can pass the `resource` parameter in authorization/token requests per the matching contract. RFC 8707 defines the extension error code **`invalid_target`** when the requested resource is invalid, unrecognized, or unacceptable.

Do not assume `invalid_target` is one of the six basic codes of RFC 6749, or that every AS supports `resource`. With an AS that lacks support, the Client must use published target API configurations and contracts; never try guessing `audience` parameters.

## 6. Errors when refreshing with a Refresh Token

If the AS issued a refresh token and the Client is permitted to use it, the Client sends that token to the **AS's token endpoint**, never to the Resource Server:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-client-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=REFRESH_TOKEN_EXAMPLE
```

Common reasons refresh fails:

| Situation | Common signal | Action |
|---|---|---|
| Refresh token expired or revoked. | `invalid_grant` | Delete unusable credential and request re-authorization if needed. |
| Refresh token bound to another Client. | `invalid_grant` | Do not issue token; inspect Client identity/registration. |
| Old refresh token reused after **rotation**. | `invalid_grant` or error per AS policy. | Block replay, revoke token family per policy, log incident. |
| Client authentication wrong. | `invalid_client` | Inspect Client credentials; do not confuse with refresh token errors. |
| Refresh requests scope broader than initial range. | Typically `invalid_scope` or rejected per policy. | Request valid scopes, never self-escalate permissions. |
| Token endpoint times out after possibly rotating refresh token. | Unknown whether transaction committed. | Do not automatically repeat the old token infinitely. |

**Refresh token rotation** requires special care: a successful refresh may invalidate the old refresh token and return a new one. If the Client sends two parallel requests with the same old token, the second request may be flagged as anomalous reuse, causing the entire token family to be revoked.

To reduce errors, the Client should **have at most one in-flight refresh operation per session/grant** (single-flight), update new tokens and session state consistently, and handle timeouts and failure responses per AS policy. Never pass refresh tokens into logs, URLs, or resource APIs.

## 7. Infrastructure errors and uncertain issuance cases

Not every failed request is `invalid_grant` or `invalid_client`. Infrastructure errors can happen **before, during, or after the AS commits a token**.

### 7.1. Errors before creating a token

For example, the AS cannot query Client info or the grant store. Without being able to verify authorization conditions, **never issue a token based on guesswork**. Return a temporary service error per contract, monitor latency, and avoid leaking database/credential details in error bodies.

### 7.2. Errors when persisting an opaque token

Suppose the AS generates `opa_XYZ...` and writes metadata to the Token Store, yet the commit fails. If the AS still returns HTTP 200, the Client will send the token to `orders-api`; the RS introspects and finds the token is not active.

Implementation principles:

1. Verify grant/Client/scope/audience and generate an unpredictable token value using a CSPRNG.
2. Prepare authoritative metadata: Client, subject if any, scope, audience, expiration, status.
3. Write the token and update related grant state using a consistent mechanism.
4. **Return the token only after required commits complete** per system guarantees.
5. If commit fails, do not issue an unpersisted token and do not return the raw token in errors.

With Authorization Code, **marking the code used and creating the token must be race-safe**. With refresh rotation, **invalidating the old refresh token and issuing the new token** needs a consistent mechanism avoiding half-finished states. If multiple data stores participate without a shared atomic transaction, explicit state orchestration/error recovery must be designed.

### 7.3. AS committed yet Client did not receive response

This is a tricky situation: the AS committed successfully, possibly having consumed the authorization code or rotated the refresh token; immediately afterward the network drops. The Client sees only a timeout, **not knowing whether the token was issued**.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token/Grant Store
    C->>AS: POST /token với authorization code
    AS->>DB: Consume code + commit opaque token
    DB-->>AS: Commit thành công
    AS--xC: Mất kết nối trước khi nhận token response
    Note over C,AS: Client thấy timeout; AS đã dùng code
    C->>AS: Retry code cũ (nếu Client tự thử)
    AS-->>C: invalid_grant vì code đã dùng
```

Do not conclude the AS issued “by mistake” because a retry received `invalid_grant`: the code already being used is the correct behavior of a single-use grant. The Client needs to **initiate a new Authorization Code transaction** when no safe result-recovery mechanism is supported by the AS.

With refresh token rotation, retrying the old refresh token after a timeout can trigger replay detection policies. Some ASs design specialized idempotency/recovery mechanisms; **OAuth 2.0 does not guarantee POST /token is idempotent by default**. Only use idempotency keys or recovery mechanisms when the AS publishes an explicit contract and protects against replay.

### 7.4. Token just issued yet RS does not see state yet

The AS may write to one data region while introspection in another region reads from a slow-syncing replica. When the Client calls an API immediately after receiving the token, the RS gets `active: false` even though the AS just issued successfully.

Architectural solutions can include ensuring **read-after-write consistency**, routing introspection to authoritative data, or returning the token only after required state is queryable. Do not “fix” this by having the RS accept all “newly created” tokens without introspecting.

## 8. Distinguishing HTTP errors and retry strategies

The Client should not retry all errors identically. **Invalid grants** usually require a new transaction; **transient dependency errors** may allow bounded retries, yet retrying a single-use grant carries risks.

| Response or situation | Automatically retry the same request? | Usually appropriate action |
|---|---|---|
| HTTP 400 + `invalid_request` | **No**, until request is fixed. | Fix form encoding, parameters, and Client state. |
| HTTP 401/400 + `invalid_client` | **No** with the same wrong credentials. | Fix backend Client authentication; verify secret rotation. |
| HTTP 400 + `invalid_grant` | **No** with that code/refresh token. | Start a new grant; if refresh rotation, consider replay handling. |
| HTTP 400 + `unauthorized_client` or `unsupported_grant_type` | **No**. | Fix Client permissions or grant type. |
| HTTP 400 + `invalid_scope` | **No** until scope is fixed. | Request permitted scopes; avoid arbitrary scope strings. |
| HTTP 429 + `Retry-After` if provided | Possibly, **within limits and grant semantics**. | Respect backoff; do not flood endpoint, consider whether grant may have been consumed. |
| HTTP 5xx clearly before commit | Possibly with limits, per AS contract. | Backoff, jitter, circuit breaker; avoid overloading retries. |
| Timeout or disconnect, uncertain whether committed | **Do not blindly retry** with single-use code/refresh token. | Keep state “unknown”, recover via AS-supported mechanism or run a new grant. |
| HTTP 200 yet invalid JSON/missing token | Do not treat as success. | Handle protocol error, never fabricate tokens or log sensitive response. |

**HTTP 5xx does not prove the transaction did not commit**: the request may have been processed while the response failed. Analyze retry safety based on grant type, issuance phase, and AS contract, not just the leading digit of the HTTP code.

### Client token endpoint handling pseudocode

```text
function request_access_token(grant, client_context):
    response = send_token_request_over_https(grant, client_context)

    if response.timeout_or_connection_lost:
        record_uncertain_outcome_without_secrets()
        if grant.is_one_time_or_rotating:
            return REQUIRE_SAFE_RECOVERY_OR_NEW_GRANT
        return RETRY_ONLY_IF_AS_POLICY_PERMITS

    if response.http_status == 200:
        if not valid_token_response(response.json):
            return PROTOCOL_ERROR
        securely_store_token_response(response.json)
        return SUCCESS

    if is_oauth_error_response(response):
        switch response.json.error:
            case "invalid_grant":
                invalidate_local_grant_state()
                return START_NEW_AUTHORIZATION_IF_APPROPRIATE
            case "invalid_client":
            case "unauthorized_client":
            case "unsupported_grant_type":
            case "invalid_request":
            case "invalid_scope":
                return CONFIGURATION_OR_REQUEST_ERROR
            default:
                return HANDLE_DOCUMENTED_AS_EXTENSION_OR_ERROR

    if response.http_status in [429, 500, 502, 503, 504]:
        return LIMITED_RETRY_ONLY_IF_GRANT_SEMANTICS_ALLOW

    return FAILURE_WITHOUT_TOKEN
```

This pseudocode illustrates only **decision classification**. In reality, timeouts can occur post-commit even with Client Credentials; retry strategies and duplicate token prevention also depend on AS policy, token lifetime, rate limits, and supported idempotency mechanisms.

## 9. Error handling flow at the Authorization Server

A secure token endpoint should apply an **explicit verification order**:

1. **Protect connections and read requests with bounds:** HTTPS, body/time limits, proper `Content-Type`, and safe form decoding.
2. **Validate request structure:** grant type, required parameters, duplicate parameters, formats, and Client auth method.
3. **Authenticate/authorize Client:** valid Client, permitted grant, resource/scope access within policy bounds.
4. **Check grant specifics:** authorization code/PKCE/redirect; refresh token/rotation; or Client Credentials conditions.
5. **Determine granted permissions:** actual scope, audience, lifetime, Client/subject bindings.
6. **Consistent issuance:** generate unpredictable token, save metadata/state, consume grant when required, and commit before publishing.
7. **Return contract-compliant response:** success with valid token; OAuth errors or infrastructure errors with proper status, without exposing credentials.
8. **Monitor and curb abuse:** track error rates/latency, enforce rate limits, correlation IDs, and alert on real incidents.

Never use a Client error or failure as an excuse to issue tokens while **skipping a check**. For instance, if the AS cannot query the policy store, it cannot treat every scope as valid, nor issue an infinite-lifetime token because the TTL config system temporarily failed.

### Issuance errors and OAuth policy must not be conflated

A Client may request `orders:read orders:write`, yet the AS may issue only `orders:read` if policy and grant type allow scope reduction. **Issuing a narrower scope** can be a valid successful response; returning `invalid_scope` is not mandatory in every broad-request case.

Conversely, an AS rejecting the entire request because the Client is disallowed from requesting that scope may return `invalid_scope`. The Client must rely on the **actual returned scope and AS policy**, never treating the submitted scope as granted permission.

## 10. Keeping secrets and preventing info leaks through errors

Issuance errors are a common leak point because developers often want to add diagnostic data. Distinguish **machine-processable information** from **secrets that must never be disclosed**.

### Never log or return credentials

Avoid writing into responses, logs, tracing, analytics, or support messages:

- Passwords, client secrets, private keys, Client authentication assertions.
- Authorization codes, `code_verifier`, access tokens, and refresh tokens.
- Session cookies, OTP codes, and secondary authentication data.
- Personal data/token metadata unnecessary for diagnostics.

For example, when the token endpoint returns `invalid_grant`, `error_description` should carry general info; do not expose that the code belonged to `employee-123`, exact expiration time, or whether reuse was detected due to suspected hijacking.

### Protecting Client authentication credentials

Confidential Clients submit credentials via their registered method and the AS must protect against credential guessing. Public Clients cannot hold `client_secret` inside JavaScript/mobile packages. Even when a Client does not authenticate via secret, the AS must still check grant constraints such as PKCE, redirect URI, and client ID where applicable.

### Structured logging and correlation IDs

The AS may record:

```json
{
  "event": "oauth.token_issue_failed",
  "grant_type": "authorization_code",
  "error_code": "invalid_grant",
  "client_reference": "orders-web",
  "request_id": "req_demo_7a2d",
  "latency_ms": 34,
  "outcome": "rejected"
}
```

This is an **abbreviated log schema example**, not a recommendation to log `client_id` or `sub` indiscriminately if unneeded. Restrict log access, bound retention duration, and avoid `token` or `Authorization` fields. For deep security investigations, use low-sensitivity internal IDs or controlled HMACs rather than raw tokens.

## 11. Testing critical error scenarios

A meaningful test suite must verify both **HTTP/OAuth behavior** and **AS state**, especially when tokens are opaque:

| Test scenario | Required outcome |
|---|---|
| Missing `grant_type`. | Return `invalid_request`; do not generate token. |
| Confidential Client sends wrong secret. | Return `invalid_client` and appropriate HTTP/`WWW-Authenticate`; do not issue token. |
| Client disallowed from using `client_credentials`. | `unauthorized_client`; do not downgrade Client checks. |
| Expired code, used code, wrong PKCE, or redirect mismatch. | `invalid_grant`; do not issue token; cannot redeem same code twice. |
| Two requests exchange the **same code concurrently**. | At most one transaction succeeds per policy; do not issue two valid tokens from one code. |
| Disallowed scope. | Reject `invalid_scope` or issue narrower scope per explicit policy, never over-privileging. |
| Old refresh token reused after rotation. | Detect and handle per replay policy; do not issue tokens from invalidated refresh token. |
| Token Store fails right at commit. | Never return token lacking verifiable state; operational error monitored. |
| Connection lost **post-commit**. | Never let single-use grant be reused; Client safely handles uncertain outcome. |
| Client calls API immediately after receiving opaque token. | Consistent introspection; RS sees `active: true` if token satisfies policy. |
| API uses token with wrong audience or insufficient scope. | RS rejects even though token may be `active: true`. |
| AS unavailable when RS introspects. | RS does not grant access on timeout; handles per fail closed/unexpired cache policy. |

### Incident analysis example

**Scenario:** Client receives HTTP 200 and an opaque token, yet `orders-api` always returns 401 because introspection receives `active: false`.

Investigate in order:

1. Verify the Client is sending the **exact newly issued token** to the right audience API; no truncation, encoding, or altering of the token string.
2. Check whether the AS **committed token metadata** before returning HTTP 200.
3. Check whether the RS is calling the right introspection endpoint/tenant/issuer and authenticating properly.
4. Check replication lag between the token write region and introspection read region; measure issuance timestamp vs. query timestamp.
5. Check whether the token was immediately revoked, had an incorrect TTL, or AS policy evaluates `active=false`.
6. Check whether an RS negative cache stored `active: false` before data became ready.

Do not solve this by **skipping the `active` check at the RS**. The proper fix is repairing consistency at token issuance, introspection configuration, or token bindings.

## 12. Key takeaways

- **Token issuance errors happen at the Authorization Server**; they are not synonymous with errors when the Resource Server verifies a token.
- The token endpoint has **six foundational RFC 6749 error codes**: `invalid_request`, `invalid_client`, `invalid_grant`, `unauthorized_client`, `unsupported_grant_type`, and `invalid_scope`.
- **Authorization Code + PKCE** must protect single-use codes; **refresh rotation** must protect old refresh tokens from reuse. Never retry blindly when uncertain whether a token was issued.
- With **opaque tokens**, **state and metadata must be committed before returning the token** and the RS must be able to introspect newly issued tokens.
- **Timeouts/5xx do not prove a grant was not consumed**; recovery depends on grant semantics and the AS contract.
- **Scope, audience, lifetime, revocation, and caching** are end-to-end constraints from issuance to the RS access decision. `active: true` remains insufficient if permissions do not match.
- Never let error responses or logs leak codes, tokens, verifiers, passwords, or Client secrets. Testing network failures and race conditions is a mandatory part of a secure token design.

### Standard reference documents

- [RFC 6749 — OAuth 2.0 Authorization Framework (section 5.2, token endpoint error)](https://www.rfc-editor.org/rfc/rfc6749#section-5.2)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
