# Avoiding Internal Format Coupling

## 1. What does it mean for an opaque token to be independent of internal format?

In OAuth 2.0, an **access token** is information the client presents to a **Resource Server (RS)** to request access. An **opaque access token** is a token whose **internal string structure** consuming parties **do not need to and must not rely on** to infer state or access permissions. The token string serves as a credential, while how it is generated, stored, encrypted, or looked up is the responsibility of the **Authorization Server (AS)** or a verification mechanism agreed upon by both sides.

Example of an *illustrative access token with no real value*:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.com
Authorization: Bearer f1BC26m...nK9x
~~~

The Orders API must not guess the user, scope, audience, or expiration date from length, delimiters, prefixes, or character sequences. It must **verify the token** via a trusted method; for opaque tokens in this module, the common approach is calling **OAuth 2.0 Token Introspection (RFC 7662)** on the AS.

**"Avoiding internal format coupling" does not mean tokens have no format at any layer.** OAuth 2.0 still specifies how access tokens are exchanged in responses and how bearer tokens are used in HTTP. What remains decoupled is that **clients and RSs are not forced to understand the AS's encoding rules, data schemas, handle-generation algorithms, or internal lookup keys**.

This lesson belongs to the **Opaque Token Format** chapter, module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. The goal is to design stable protocol boundaries when a system needs to change how opaque tokens are issued and stored, manage scope/audience, lifetime, revocation, and introspection availability.

## 2. Three layers to separate

When designing a token system, separate three layers:

| Layer | Owner | Contract other parties need to know | Details to hide from consumers |
| --- | --- | --- | --- |
| **Token on the wire** | AS issues; client stores and presents | `access_token` field, `token_type`, usage over HTTPS/Bearer, published lifetime | How the token string is generated, decoded, or linked to the DB |
| **Internal token state** | AS/Token Store | No direct access needed for client or RS | Lookup keys, database tables, schema versions, secret keys, revocation strategies |
| **Token verification result** | AS provides via trusted endpoint | `active`, metadata the RS is permitted to receive and must check | Token store schema/algorithm, service implementation details |

~~~mermaid
flowchart LR
    C[OAuth Client] -->|Bearer: chuỗi opaque| RS[Resource Server]
    RS -->|Introspection: token + xác thực RS| AS[Authorization Server]
    AS <--> TS[(Token Store nội bộ)]
    AS -->|active, scope, aud, exp...| RS
    RS -->|Kiểm tra quyền API và dữ liệu| B[(Tài nguyên)]
~~~

The AS can change how handles are generated, rotate HMAC keys, upgrade the database, or partition the Token Store. Clients and RSs **do not need to change string-parsing logic** as long as OAuth, token response, introspection, and validation policy contracts remain compatible.

Format independence is an **interface design constraint**, not a promise that the AS can change everything without impact. Changing endpoints, introspection response format, audience, scope, or how the RS authenticates is still a contract change and must be coordinated.

## 3. Token string assumptions that cause implicit coupling

Suppose the first version of an AS issues strings shaped like:

~~~text
ot_v1_7Lx5h0Yd8...example
~~~

A client or RS might inadvertently write logic like:

~~~text
if access_token.startsWith("ot_v1_"):
    trust_token()

user_id = access_token.split("_")[2]
expires = decode_first_8_bytes(access_token)
if access_token.length != 64:
    reject()
~~~

All of these are wrong because they turn **AS implementation details** into an **unpublished protocol**. Consequences:

1. When the AS changes how tokens are generated, the client or RS breaks even though new tokens are completely valid.
2. Forged tokens matching the shape of real tokens can bypass flawed checks.
3. Permissions and revoked status go unverified.
4. Tokens meant for another API may be accepted if relying only on prefixes.
5. Internal information can leak if tokens pack user IDs, tenants, or timestamps in predictable forms.

The right way is:

~~~text
token = read_bearer_token(request)
verified = introspect_with_trusted_as(token)

if verified.active != true:
    reject_token()
else:
    enforce_expected_issuer_audience_and_expiry(verified)
    enforce_required_scope(verified.scope)
    enforce_business_permission(verified.subject_or_client)
~~~

**Checking HTTP syntax alone does not authenticate a token.** Systems may bound size and reject malformed headers to prevent abuse, yet must never infer trust or permissions from the length or delimiters of an opaque token.

## 4. The AS can choose among multiple internal format implementations

OAuth 2.0 **does not force opaque tokens into a single structure**. Some implementation approaches:

| Approach | Externally presented token | How does the AS verify? | Trade-offs |
| --- | --- | --- | --- |
| **Random reference token** | Unpredictable random string | Queries Token Store using a secure index, checks state | Convenient centralized revocation; requires Token Store availability |
| **Versioned/prefixed handle** | Unpredictable string with an internal marker | AS selects the right version parser/namespace then looks up | Supports migration; never let prefixes become proof of permission |
| **AS-controlled encrypted token** | Ciphertext/encoded string in a private format | AS decrypts/cryptographically authenticates then checks policy, state | Requires key management, replay protection, and revocation mechanism if any |
| **Internally structured token where RS only introspects** | String the RS does not interpret | AS understands the format itself, returns metadata via introspection | Keeps RS decoupled; AS must still manage internal compatibility |

The concept of **opaque** is viewed from the recipient's side: **the RS does not need to understand the token's content**. A string resembling a JWT can still be **treated as an opaque credential** if the AS–RS contract states the RS does not parse it itself and trusts only verification results. Conversely, a signed JWT access token with an explicit profile is usually verified locally by the RS for signature and claims.

Do not confuse *opaque* with *encrypted*. A random string has no payload to decrypt; an encrypted token has a payload readable only by key holders. Both can still require revocation tracking and audience/scope enforcement.

### Example: reference token with an HMAC index

The AS can execute pseudocode:

~~~text
token_bytes = CSPRNG(32 bytes)
token_text = BASE64URL_NO_PADDING(token_bytes)
token_index = HMAC_SHA256(as_lookup_key, token_text)

TokenStore[token_index] = {
    token_format_version: 2,
    client_id: "orders-web",
    subject_id: "user-42",
    granted_scopes: ["orders.read"],
    audiences: ["https://api.example.com/orders"],
    issued_at: current_time,
    expires_at: current_time + 900 seconds,
    revoked_at: null
}

return token_text
~~~

This is **pseudocode**, not a standardized OAuth 2.0 structure. A CSPRNG generating 32 bytes has roughly **256 bits of entropy** when properly created; Base64url is only an **encoding for transporting bytes**, not secrecy-preserving encryption. An HMAC of the token can reduce the need to store plaintext bearer tokens in the database. The HMAC key must be protected, have a rotation policy, and stay out of logs.

If the AS migrates from a relational DB to a key-value store or changes the record schema, external usage remains:

~~~http
Authorization: Bearer <access-token>
~~~

and introspection still provides metadata per contract. Records may have an internal `token_format_version`; **clients and RSs do not need to care about that field**.

## 5. Internal format does not determine token validity

The shape of a string cannot confirm:

- Whether the token is still within its lifetime or expired.
- Whether the token has been revoked.
- Which client or subject the token was issued to.
- Which audience the token belongs to, or which scopes it holds.
- Whether the token was disabled because the client/grant was locked.
- Whether the token is Bearer or sender-bound under mTLS/DPoP.

These facts are **state or metadata confirmed by the AS**, and parts of them can change after issuance. For a reference token, the lifecycle can be modeled as:

~~~mermaid
stateDiagram-v2
    [*] --> Active: Phát hành token
    Active --> Expired: Đạt expires_at
    Active --> Revoked: AS thu hồi
    Active --> Disabled: Grant/client bị vô hiệu
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

Changing format from `v1` to `v2` does not automatically invalidate `v1` tokens if they are neither expired nor revoked. Conversely, a new `v2`-formatted token can still be invalid if forged, nonexistent, or meant for the wrong audience.

Therefore, **checking a token is not a string-parsing operation**. It is a decision grounded in trusted sources and AS/RS policy.

## 6. Stable contract at the token endpoint

Under OAuth 2.0, clients typically receive access tokens through the token endpoint after a valid grant (Authorization Code + PKCE, Client Credentials, or refresh token, depending on context).

Example response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "0tb8...illustrative-random-handle",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
~~~

The values above are illustrative only. In responses per RFC 6749:

- `access_token` and `token_type` are the primary components; clients use the token according to the corresponding token type.
- `expires_in` indicates lifetime in seconds when provided.
- `scope` indicates granted permissions when differing from requested scope; interpretation when absent follows OAuth rules and the grant contract.
- Token-bearing responses require appropriate anti-caching measures, such as `Cache-Control: no-store`.

Clients should treat `access_token` as an **uninterpretable string**: preserve exact bytes/characters as issued, never change case, truncate, decode to read claims, or strip prefixes, and never assume a fixed length. When using JSON and HTTP, let OAuth/Bearer libraries handle encoding and standard token transmission.

A **stable contract** lets the AS move from 32-byte random tokens to another design without clients having to rewrite parsing code. The AS must still ensure the new token retains sufficient unpredictability, lifetime, and security properties as before, and fits the published transport/token type.

## 7. Stable contract at the introspection endpoint

An RS using opaque tokens typically queries the AS for validity via **RFC 7662 Token Introspection**. The RS connects to a **trusted preconfigured endpoint** over TLS, using the RS's credentials or a caller authentication method accepted by the AS.

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

`token_type_hint` is an optional hint. It **does not verify format, state, or permissions**. The AS must distinguish tokens it manages on its own, authenticate/authorize the RS querying that token, and check state.

Illustrative response when a token is valid:

~~~json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

In RFC 7662, `active` is the **mandatory Boolean** of a successful introspection response; remaining fields are **optional per the standard**, returned when applicable and permitted by the AS for disclosure. If the RS needs `aud`, `scope`, or `iss` to enforce policy, the AS–RS must agree on them as **required metadata in the integration contract**. `scope` is a space-separated string of scopes; `aud` can be a string or an array; timestamps such as `exp` are Unix timestamps in seconds.

For inactive, expired, revoked, nonexistent tokens, or tokens whose state cannot be disclosed to the caller, the AS may return:

~~~json
{"active": false}
~~~

**HTTP 200 does not mean the token is valid:** `active:false` is still normally returned with HTTP 200 for a successfully processed introspection request. Timeouts, TLS errors, RS auth failures, 5xx, or malformed JSON are **verification failures**, never to be turned into `active:true`.

If the AS changes internal formats, the RS still executes:

~~~text
call introspection(token)
require active == true
require expected_issuer_and_audience
require required_scope
require not_expired
require caller_has_business_permission
~~~

The RS **does not need to know** which table the AS uses, which digest it computes, what prefix the token has, or how decryption keys rotate. That is the primary benefit of format independence.

## 8. The Resource Server must never infer permissions from format

The RS needs to establish a **token acceptance policy** before constructing authentication:

| Check | Trusted data used | If invalid |
| --- | --- | --- |
| **Verification source** | Configured AS/introspection endpoint, TLS, and RS credentials | Do not accept |
| **Validity** | `active === true` in a valid response | Reject token |
| **Audience** | `aud` or agreed audience-binding mechanism | Tokens for other APIs must not be accepted |
| **Issuer/tenant** | Trusted AS and issuer per contract | Reject tokens from other contexts |
| **Timing** | `exp`, `nbf` if provided, clock policy | Reject when violated |
| **Scope** | Actual `scope` confirmed by AS | Do not grant permissions absent from scope |
| **Caller** | `sub`/`client_id` and trusted metadata matching grant | Never fabricate a user principal |
| **Data permissions** | RS business rules / ACL | Deny access to unauthorized records |

For example: token `A` has `active:true`, `scope=orders.read`, yet `aud=https://api.example.com/payments`. The Orders API **must reject** even if the token was issued by the same AS and has a matching scope name. If a token is valid with the right audience yet lacks the scope required for the endpoint, the RS typically returns **403 Forbidden**; an invalid token typically returns **401 Unauthorized**.

The rule **trust only verified scopes** lets the AS change formats without altering permissions. A `user-42` identifier inside a token string (if visible) is insufficient to construct `UserPrincipal("user-42")`; principals must be constructed solely from verified trusted sources.

## 9. Avoiding format coupling does not mean avoiding AS dependency

Opaque reference tokens typically create a dependency on the **Token Store and verification path**:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders API
    participant AS as Authorization Server
    participant DB as Token Store
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: POST /introspect + credential RS
    AS->>DB: Tra cứu token và trạng thái
    DB-->>AS: Metadata + revoked/expires
    AS-->>RS: active, scope, aud, exp
    RS->>RS: Xác minh chính sách và quyền dữ liệu
    RS-->>C: 200 / 401 / 403
~~~

When the AS changes databases or token formats, latency, consistency, `active:false` rates, and availability can still be affected even though API responses stay unchanged. Hence, format independence at client/RS **does not eliminate operational and monitoring responsibilities**.

Special cases to consider:

- **Token just issued** in region A, while introspection hits a replica in region B that has not yet seen the record: may temporarily receive `active:false`.
- **Token just revoked**, while the RS holds a cached `active:true`: the RS may continue accepting within the valid cache window.
- **AS fails**: without an unexpired trusted cache entry, the RS cannot infer token validity from format.
- **Lookup/encryption key changes**: the AS must remain able to read still-valid tokens per policy, or intentionally revoke/shorten lifetimes and communicate impact if changing contracts.

A secure design must simultaneously address **security decision correctness** and **fault tolerance** of the verification service.

## 10. Changing internal format without changing clients or Resource Servers

Suppose an AS originally generates `v1` tokens as random strings stored in a relational database. The operations team wants to move to a `v2` structure with different indexing and a new Token Store.

**Goal:** users are not unexpectedly logged out, clients keep sending Bearer tokens, RSs keep introspecting, and scope/audience and revocation behavior do not degrade.

### Controlled migration workflow

1. **Freeze the external contract:** endpoint URLs, token responses, auth methods, `active`, scope, audience, timing, and error rules remain clearly specified.
2. **Teach the AS existing tokens:** deploy `v1` and `v2` verification/lookup paths in the AS before issuing `v2`, if supporting `v1` tokens until expiry.
3. **Issue new tokens in the new format:** begin issuing `v2` to a subset of clients or small traffic percentage; only the AS knows how to recognize/look up formats.
4. **Monitor introspection and permissions:** verify `active`, `scope`, `aud`, `exp`, error rates, latency, and revocation delay are equivalent across formats.
5. **Expire/retire old tokens:** remove `v1` support only after all `v1` tokens needing to remain valid have expired or been revoked as planned.
6. **Remove legacy paths safely:** after the compatibility window closes and zero remaining dependencies are verified, clean up old keys/schemas per security procedures.

~~~mermaid
flowchart TD
    T[Token đến AS qua introspection] --> V{AS nhận biết format?}
    V -->|v1 được hỗ trợ| L1[Tra cứu v1]
    V -->|v2 được hỗ trợ| L2[Tra cứu v2]
    V -->|Không được hỗ trợ| N[active: false theo chính sách]
    L1 --> C[Kiểm tra tồn tại / hạn dùng / thu hồi / quyền caller]
    L2 --> C
    C --> R[Trả metadata introspection theo cùng hợp đồng]
~~~

The diagram above depicts routing **solely inside the AS**. If the AS uses a prefix to route versions, that prefix **is not proof of a valid token**: both `v1` and `v2` must still pass existence, cryptographic, lifetime, revocation, and policy checks. Never allow a client-controlled prefix to trigger lookups outside trust boundaries or pick a weaker verifier.

### Demonstrating client and RS format independence

Before and after migration:

~~~text
# Client:
access_token = token_response.access_token
call_api("Authorization: Bearer " + access_token)

# Resource Server:
introspection = trusted_as.introspect(access_token)
check_active_audience_scope_exp_and_business_policy(introspection)
~~~

This is **pseudocode**. Neither component uses `startsWith("v1")`, `split(".")`, or reads metadata from token content. If new scopes or audiences are needed, those changes must be managed as **policy/contract changes**, never disguised as format changes.

## 11. Format migration and the refresh token lifecycle

Access tokens and refresh tokens serve different purposes. When the AS changes access token format:

- Clients can continue using **refresh tokens** under existing grants/policies if still valid and supported by the AS.
- The AS can issue **new access tokens** in `v2` format during refresh, while `v1` access tokens remain valid until expiration.
- If the AS also changes **refresh token** format, a dedicated compatibility and replay-protection plan is needed: client binding, rotation, token families, and handling older refresh tokens.
- Revoking credentials or changing formats does not automatically erase tokens stored on clients; state/TTL/revocation must be managed explicitly.

Example:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    Note over C,AS: Trước migration: AS cấp access token v1
    C->>RS: Bearer v1
    RS->>AS: Introspect v1
    AS-->>RS: active true + metadata
    Note over C,AS: Sau bật issuance v2
    C->>AS: Refresh token grant hợp lệ
    AS-->>C: Access token v2
    C->>RS: Bearer v2
    RS->>AS: Introspect v2
    AS-->>RS: active true + cùng hợp đồng metadata
~~~

The RS does not need to know whether a token is `v1` or `v2` to validate it. Test valid old tokens, new tokens, expired tokens, and revoked tokens.

## 12. Format independence and privacy security

Opaque tokens reduce client/RS coupling to directly readable claims, yet **do not guarantee tokens are secure or anonymous on their own**.

| Factor | Risk | Measure |
| --- | --- | --- |
| **Predictable tokens** | Attackers guess handles to access APIs | CSPRNG, strong entropy, avoid sequential IDs or standalone timestamps |
| **Exposed tokens** | Still-valid bearer tokens can be used despite being undecodable | HTTPS, suitable lifetime, limited scope/audience, revocation, sender-constraining if supported |
| **Raw token logging** | Anyone with log access can reuse credentials | Strip/mask `Authorization`, never log full tokens |
| **Introspection returning excess metadata** | RS or logs receive unnecessary private info | AS authenticates and authorizes RS; return only required fields |
| **Stable tokens across APIs** | Parties holding tokens or fingerprints can correlate activity | Distinct audiences, limit shared tokens, manage storage/logs |
| **Unauthorized Token Store access** | Exposes subject, scope, client, and state | RBAC, data encryption, backup controls, HMAC/digest for indexes |

Do not put emails, phone numbers, secret tenants, or sensitive permissions into token strings just for the RS to read directly. When the RS needs metadata, provide it **through a trusted interface with minimal disclosure**.

Note: signed JWTs (JWS) typically have readable payloads because Base64url is not encryption; encrypted JWTs (JWE) behave differently. Using JWT instead of opaque tokens can reduce introspection needs when RSs verify offline, yet also changes format/claim contracts and revocation handling. **Never switch automatically from opaque to JWT verification by "seeing dots and decoding"**; that must be an intentional security architecture change.

## 13. Caching must still rely on state, not format

Introspection on every request adds load and latency. The RS can cache `active:true` results for a short agreed TTL, yet caching caches **verification results**, not guesses about the string.

Illustrative TTL policy example:

~~~text
max_positive_ttl = 20 seconds
clock_margin = 2 seconds

if exp exists:
    ttl = max(0, min(max_positive_ttl, exp - now - clock_margin))
else:
    ttl = explicitly_configured_short_ttl_or_zero

cache_key = HMAC_SHA256(local_cache_key, bearer_token)
cache_context = trusted_issuer + resource_server_identity
~~~

If a token has **11 seconds** left before `exp`, the maximum TTL by this formula is **9 seconds**. The values 20 and 2 seconds are illustrative only, not fixed RFC requirements.

Principles:

- Never cache past token expiration; never silently extend TTL when the AS fails.
- Cached data must be bound to issuer/RS/audience context when introspection responses depend on the caller.
- Never use Orders API's `active:true` cache as an acceptance decision for Payments API.
- A token revoked at the AS can still be accepted within the **valid cache window**; publish and measure **maximum revocation latency**.
- Negative caching of `active:false`, if used, must be short and policy-driven; **never cache timeouts/5xx as inactive tokens**.
- Never use raw tokens as visible keys in logs/metrics. Caches holding sensitive metadata also need access controls.

Specifically during migration: `v1` and `v2` tokens may differ in length or prefix, yet the RS's TTL/validity policy **must not vary by format** unless the AS publishes a separate explicit and safe policy.

## 14. AS unavailability: preserving verification boundaries

Format independence avoids binding clients/RSs to the AS schema, yet **does not solve network errors, replication lag, or Token Store outages on its own**.

| Event | Does RS have a trusted result? | Appropriate behavior |
| --- | --- | --- |
| Introspection HTTP 200 and `active:true`, policy met | Yes | Proceed to check scope and business permissions |
| Introspection HTTP 200 with `active:false` | Yes, negative result | Reject token, typically HTTP 401 |
| Introspection timeout/5xx, no valid cache | No | **Fail closed**, deny access; may return infrastructure error such as 503 |
| AS fails yet `active:true` cache still within TTL | Yes, per policy | May use cache after checking `exp` and relevant conditions |
| AS fails and cache expired | No | Never rely on prefix/format to let through |
| New AS cannot read still-valid `v1` tokens | Cannot verify properly | Treat as migration bug to fix at AS; never add fallback string parsing at RS |

Operationally, the AS needs HA, timeouts, bounded retries, connection pooling, circuit breakers to prevent cascading failures, and monitoring of introspection failure rates. When changing formats, measure **the rate of valid tokens returning `active:false`** due to missing cross-region data and investigate causes to avoid dropping sessions mistakenly.

## 15. Application example: Spring Security Resource Server

In Spring Boot/Spring Security, an RS can use **Opaque Token Introspection** instead of decoding opaque tokens itself.

Example `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
~~~

Credentials must be managed securely on the server; never expose them to browsers or commit secrets to repositories. This example assumes the AS supports RS authentication via Basic; if the AS requires mTLS or another method, configure the introspector/HTTP client accordingly.

Spring Security can map scopes returned by introspection into `SCOPE_<scope>` authorities. Example:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

This is an example of **scope enforcement**, not complete validation. Audience, issuer, and contract-required metadata checks must be configured, for instance via a custom `OpaqueTokenIntrospector` validation layer; order-level permission checks must be added in the service layer.

A wrapper logic might look like:

~~~text
function validating_introspector(opaque_token):
    principal = trusted_introspector.introspect(opaque_token)
    require principal contains expected audience
    require principal belongs to configured issuer / AS context
    require principal satisfies required time and caller constraints
    return principal with granted scopes mapped to authorities
~~~

This is **pseudocode**, not compilable Java. If the AS changes handle format, the RS **changes neither validation code nor controllers**; it only verifies that introspection continues returning the committed metadata.

## 16. Test matrix for format independence

Good tests check **behavior** rather than token shape. Test data can be prepared by a real AS or a trusted test server.

| Scenario | What to verify | Expected outcome |
| --- | --- | --- |
| Valid `v1` token, matching audience/scope | Backward compatibility | RS accepts per policy |
| Valid `v2` token, matching audience/scope | No coupling to new format | RS accepts per policy without parsing string |
| Valid token with unfamiliar length or missing expected prefix | No length/prefix assumptions | RS still relies on introspection |
| Forged string with `v1` or `v2` prefix | Anti-forgery against shape spoofing | AS returns `active:false`, RS rejects |
| Expired or revoked `v1` token | Legacy token lifecycle not skipped | Introspection returns `active:false`, RS rejects |
| `v2` token with right scope, Payments API audience | Scope not substituted for audience | Orders API rejects |
| Valid `v2` token lacking `orders.read` | No privilege escalation | Read endpoint rejects, typically 403 |
| Introspection response missing policy-required field | No claim inference from token | Reject token |
| Introspection HTTP 200 with `active:false` | Real Boolean check | RS rejects |
| Introspection timeout, no valid cache | No fallback parsing | Fail closed, returns suitable infrastructure error |
| New AS fails to read old format while old token is valid | Verify migration plan | Detect bug and restore old read path in AS |
| `v1`/`v2` token revoked while RS has positive cache | Revocation latency bounds | RS stops accepting within TTL/policy bounds |
| Refactor Token Store while keeping introspection contract | Decoupled from storage | Client and RS behave equivalently |
| Intentional scope/audience change | Recognize policy change | Test policy and communicate contract changes separately |

### Which metrics measure migration?

- Issuance success rate for `v1`/`v2` tokens and conversion rate.
- `active:true`/`active:false` introspection ratio broken down by internal version, without logging raw tokens.
- p95/p99 latency and 5xx/timeout errors of Token Store and introspection.
- Expected vs. actual remaining valid `v1` tokens; when `v1` support can be retired.
- Rejection rate by audience/scope, validation errors reading legacy formats, revocation delay.

Version-tagged metrics/logs can be recorded at the AS without exposing token values to log viewers. If the RS does not need to know the version, **do not extend introspection to return version just for internal debugging**.

## 17. Common design mistakes

1. **RS parses tokens to extract `sub`/`scope`.** Opaque tokens have no claim contract for the RS to read; verified data must be used.
2. **Client ties logic to prefix or length.** A valid new format will break the application or introduce security bugs.
3. **AS treats prefix as proof of validity.** Attackers can mimic prefixes; the AS must verify true content/state.
4. **Changing format without supporting still-valid old tokens.** Compatibility breaks and users are unexpectedly logged out.
5. **New format accidentally changes scope, audience, or `exp`.** A technical change widens permissions or extends lifetimes without controls.
6. **Relying on introspection HTTP 200.** An `{"active": false}` response can still return HTTP 200.
7. **Failing open when AS errors.** When unable to verify, never trust a token merely because it looks real.
8. **Logging raw bearer tokens to debug migration.** Credentials leak; use request IDs, event IDs, or safe fingerprints.
9. **Sharing cache across multiple RSs without context.** A token for one API can be mistakenly accepted at another API.
10. **Assuming opaque always hides all metadata.** The AS/Token Store and introspection responses still contain information needing protection.

## 18. Production deployment checklist

1. Do clients treat `access_token` as an opaque string and forward it intact per the published `token_type`?
2. Does the Resource Server verify via a trusted endpoint/mechanism without decoding tokens or relying on prefix/length?
3. Does the AS have an explicit introspection contract for `active`, issuer, audience, scope, exp, and caller authorization?
4. Does the RS continue checking permissions on business resources after the token is verified?
5. Do token handles have sufficient entropy, secure storage/lookup, and unpredictability?
6. Are internal format changes separated from policy, authorization, and introspection schema changes?
7. Does the upgrade plan support still-valid old tokens or intentional revocation, backed by migration tests?
8. Do refresh tokens, token families, rotation, and revocation remain correct when access token format changes?
9. Is caching bounded, never exceeding `exp`, isolated by issuer/RS context, with revocation delay measured?
10. When the AS/Token Store fails, does the RS fail closed and distinguish timeouts/infrastructure errors from bad tokens?
11. Do logs, metrics, traces, and dashboards mask bearer tokens and sensitive metadata?
12. Is there a test suite covering forged tokens, matching/mismatched audience/scope, expiration, revocation, and old/new formats?

**Architectural principle:** Clients hold and present tokens; Authorization Servers determine token validity alongside authorization metadata; Resource Servers verify via trusted contracts and enforce API permissions. When components respect those boundaries, **the AS's internal token format can evolve independently** without forcing clients or Resource Servers to understand token representation and storage.

## Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token issuance and token response structure.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sending Bearer tokens, `invalid_token`, and `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying token state/metadata via AS, endpoint protection, and caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens before expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding target resources of tokens.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT format for comparison with opaque tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security best practices.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection mechanism for Resource Servers in Spring Security.
