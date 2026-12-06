# Issuer

**Issuer** is the identifier of the token-issuing party, typically represented by the **`iss`** (*issuer*) field in token metadata. When building a Resource Server (RS) that accepts access tokens, the first question is not only "is the token still active?" but also **"which Authorization Server (AS) verified this token, and is that AS authorized to issue tokens for my API?"**.

For an **opaque access token**, the RS usually cannot read trustworthy claims from the token string itself. The issuer is therefore identified through the **configured trust context** and, when present, through the `iss` field in the **introspection** result under RFC 7662. For a **JWT access token**, `iss` resides in a structured payload, yet may be trusted **only after** the signature and all relevant verification policies have passed.

This lesson belongs to the **Token metadata** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The content focuses on how issuer is used in OAuth 2.0, distinguishing issuer from `audience`, `scope`, `client_id`, and endpoints, handling multi-AS/multi-tenant systems, protecting the introspection path, caching and revocation, and avoiding accepting tokens from the wrong trust domain.

> **Key message:** **Issuer identifies "who has authority to issue tokens"; audience identifies "which resource the token is meant for".** An `active: true` token from an AS not trusted by the RS must still be rejected. Conversely, knowing a token came from a trusted issuer is **not enough** to grant access if the audience is wrong, scope is missing, or resource permissions are lacking.

## 1. What is an Issuer?

In an OAuth 2.0 system, an **Authorization Server** performs the token issuance flow and may publish an **issuer identifier** — a standardized identifier for its token-issuing domain. Example:

```text
https://auth.example.com
```

An organization may operate multiple issuers:

```text
https://identity.example.com/tenants/enterprise-a
https://identity.example.com/tenants/enterprise-b
https://login.partner.example
```

These values are examples only. **Identical hostnames do not necessarily mean identical issuers**: if each tenant has its own issuer identifier, the path segment is also part of the identifier. Conversely, two network addresses pointing to the same infrastructure are not automatically one issuer.

In the OAuth context, an issuer identifier is usually an **HTTPS URL used as an identifier**, per configuration and applicable metadata standards. However:

- Issuer is the **issuing party's identifier**, not necessarily a URL you can call directly to request tokens.
- **Authorization endpoint**, **token endpoint**, and **introspection endpoint** are separate service URLs; they can reside on a different path/host from the issuer identifier.
- Do not blindly append `/introspect` or `/.well-known/...` to an arbitrary issuer string and send tokens there.
- Use the **exact registered and verified issuer value**, not fuzzy matching by shared hostname, prefix, or brand name.

### Sources of issuer information

An application can learn the issuer from **pre-established trusted** sources:

| Source | Role | Trust condition |
|---|---|---|
| **RS configuration** | Lists ASs permitted to issue tokens for the API | Managed by operators; never taken directly from clients |
| **OAuth Authorization Server Metadata** (RFC 8414) | AS publishes `issuer` and related endpoints | Must be fetched securely from a configured source and checked against the expected identifier |
| **OpenID Connect Discovery** (when OIDC applies) | Publishes issuer and endpoints for OIDC flows | Follow discovery policy and issuer boundaries |
| **Introspection response** (RFC 7662) | May return the token's `iss` field | Trust responses only from an AS authenticated over TLS and for an authorized caller |
| **JWT access token** (RFC 9068/RFC 7519) | Has `iss` claim in payload | Trust claim only after verifying signature, algorithm, key, issuer, audience, and time per profile |

Do not use an **issuer self-asserted by the HTTP caller** such as `X-Issuer`, `?issuer=...`, or an unverified token segment as the final basis for selecting a trust domain.

## 2. Which metadata fields differ from Issuer?

Identifiers that frequently appear together yet answer **different questions**:

| Field/concept | Question | Example | Practical check |
|---|---|---|---|
| **`iss` — issuer** | Who issued/stands behind the token? | `https://auth.example.com` | Does it belong to the **set of trusted ASs** authorized to issue tokens for the RS? |
| **`aud` — audience** | Which resource is the token meant for? | `https://api.example.com/orders` | Is the current API in the permitted audience? |
| **`client_id`** | Which OAuth client was issued the token? | `storefront-web` | Is the Client permitted to use this flow/resource per policy? |
| **`sub` — subject** | Which subject does the token relate to? | `user-123` | Does the subject have permission on the current data? |
| **`scope`** | Which operation scopes were granted? | `orders:read` | Does the endpoint require a scope the token was granted? |
| **`exp`** | When does the token expire? | Unix timestamp in seconds | Are the token and metadata cache within time limits? |
| **`jti`** (if present) | What is the token's individual identifier? | `tok-456` | Use only per contract; does not replace issuer |
| **Tenant ID** | Which customer domain does the principal/token belong to? | `tenant-a` | No cross-tenant data access |
| **Introspection URL** | Where does the RS query token status? | `https://auth.example.com/oauth2/introspect` | Is it a trusted endpoint belonging to that issuer's configuration? |

For example: tokens can have the same `sub=user-123` yet be issued by two different issuers. Relying solely on `sub` can **equate two unrelated identities**.

An internal principal in a multi-issuer system usually must bind to the **pair (`issuer`, `subject`)** or a verified identity mapping, rather than using bare `sub` as a global key.

### Example: same subject, different issuers

```json
{
  "iss": "https://login.company-a.example",
  "sub": "user-123",
  "aud": "https://api.example.com/orders",
  "scope": "orders:read"
}
```

```json
{
  "iss": "https://login.company-b.example",
  "sub": "user-123",
  "aud": "https://api.example.com/orders",
  "scope": "orders:read"
}
```

These two metadata records do not implicitly describe the same person. The RS must process issuer and tenant independently before checking business permissions. **Having the same `aud` and `scope` also does not make two issuers equivalent.**

## 3. At which stages does Issuer appear?

Issuer matters at multiple stages of the access token lifecycle:

1. **Establishing trust:** the RS knows which AS is permitted to issue access tokens for its API.
2. **Issuance:** the AS generates an opaque token and links it with a state record, client, scope, audience, lifetime, and issuing domain.
3. **Verification:** the RS sends the token to the configured introspection endpoint belonging to the **trusted AS**; the AS evaluates the token and may return `iss`.
4. **Authorization:** the RS compares issuer/context, audience, scope, and principal against API policy.
5. **Revocation and operations:** token status, revocation events, caches, and metrics must be partitioned by the right issuer.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server (issuer A)
    participant R as Orders API (Resource Server)
    participant S as Token State Store
    C->>A: Authorization flow / token request
    A->>S: Lưu opaque token + issuer + aud/scope/exp
    S-->>A: Trạng thái lưu thành công
    A-->>C: Opaque access token
    C->>R: GET /orders/42 + Bearer token
    R->>R: Xác định issuer tin cậy theo cấu hình
    R->>A: POST /introspect + token + xác thực RS
    A->>S: Đánh giá trạng thái token
    S-->>A: active + metadata
    A-->>R: JSON active, iss, aud, scope... nếu được công bố
    R->>R: Đối chiếu nguồn tin cậy, aud, scope, exp, ACL
    R-->>C: Trả dữ liệu hoặc từ chối
```

**The RS should not try to decode an opaque handle to find the issuer.** Even if a token has an AS-defined prefix, that prefix can at most serve as a *routing hint within a fixed allowlist* if the system is designed that way; **it is not verification evidence**.

## 4. `iss` in an introspection response: possible but not guaranteed

An opaque token sent to the introspection endpoint may receive a request/response:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-orders-api>
Content-Type: application/x-www-form-urlencoded

token=opq_Zf8L4uJ...&token_type_hint=access_token
```

AS returns illustrative data:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "https://api.example.com/orders",
  "scope": "orders:read",
  "client_id": "storefront-web",
  "sub": "user-123",
  "exp": 1924992000
}
```

Under **RFC 7662**, `active` is the required status field of an introspection response. **`iss` is optional metadata**; not every AS or every token type returns this field. `aud`, `scope`, `sub`, or `exp` also depend on the contract and disclosure policy.

An AS may return:

```json
{
  "active": true,
  "aud": "https://api.example.com/orders",
  "scope": "orders:read",
  "sub": "user-123"
}
```

This response can be compliant with RFC 7662 even without `iss`. To use it safely, the RS must have an **equivalent verified issuer context**: for instance, the API trusts only **one** configured AS, introspection calls that exact AS, and the AS guarantees it verifies only tokens it has authority to disclose.

### If `iss` is absent, should it be rejected?

**It depends on the contract and trust model; there is no single rigid rule for every system.**

| Circumstance | Appropriate action |
|---|---|
| RS trusts only one AS, introspection endpoint is fixed, response authenticates properly, and contract guarantees token origin | May use the **verified AS context** as issuer; not forced to read `iss` from JSON |
| RS supports multiple ASs, response contains `iss`, and contract requires it | Match `iss` **exactly** against the expected issuer for that introspection call |
| RS supports multiple ASs, needs `iss` to distinguish source, yet response omits it with no fallback | **Do not grant access** due to missing evidence identifying the issuer |
| Introspection response has `iss` differing from the issuer configured for the endpoint | **Reject**, log trust/contract violation; do not switch to a new issuer based on the response |
| HTTP 200 yet `active` is string `"true"` or `active` is missing | Do not grant access; response does not match expected structure |
| AS returns `{"active":false}` | Reject token; no need to require `iss` in a negative response |

**Note:** Do not use an `iss` field from unauthenticated JSON to decide which server to connect to. The trust context must be established **before** treating a response as evidence.

### Verifying status alone is not enough

Even when `iss` is valid and `active: true`, Orders API must still check:

- `aud` includes Orders API.
- `scope` includes `orders:read` for `GET /orders/{id}`.
- The token has not exceeded time conditions per contract.
- The subject/client has permission on the specific order; tenant/ownership is not bypassed.
- If the token uses a sender-constraining mechanism, the RS enforces the corresponding proof/binding check.

Those are defense layers **independent** of issuer.

## 5. Issuer in JWT access tokens: readable does not mean trustworthy

A JWT access token typically contains a payload with an `iss` claim. Example of an **illustrative payload**:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://api.example.com/orders",
  "scope": "orders:read",
  "iat": 1924988400,
  "exp": 1924992000,
  "jti": "jwt-768"
}
```

**A signed JWT does not mean its payload is encrypted**; anyone holding the JWT string can generally decode the payload to *read* it, even before verifying the signature. Yet any claim read before verification is **untrusted data**. An attacker can craft a JWT string that looks identical to the example and fill in the `iss` of a legitimate AS.

An RS verifying a JWT must:

1. Determine the **set of accepted issuers** from trusted configuration/route.
2. Fetch verification key configuration **belonging to that exact issuer** via trusted channels and procedures; never fetch an arbitrary JWKS URL from an unverified token.
3. Verify signature, allowed algorithms, key suitability, and profile constraints.
4. Match `iss` **exactly** against the configured issuer.
5. Check `aud`, `exp`, `nbf`, and mandatory token profile conditions.
6. Check scope, principal, tenant, and business permissions.
7. If business rules require revocation before `exp`, apply a purpose-built additional mechanism.

**RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens** mandates `iss` in JWT access tokens under that profile. This differs from **RFC 7662 not requiring introspection responses to contain `iss`**.

### Do not trust unverified `iss` to fetch arbitrary keys

A dangerous pattern:

```text
decoded = decode_jwt_without_verifying(token)
jwks_url = decoded["iss"] + "/.well-known/jwks.json"
key = http_get(jwks_url)
if verify_signature_with(key, token):
    allow()
```

An attacker can make `iss` point to a server they control, sign a token with their own key, and trick the RS into trusting an unauthorized issuer. Beyond bypassing trust, fetching arbitrary URLs can also introduce **SSRF** risk.

The right approach: allow issuers only from a **trusted allowlist** and use metadata/verification keys pre-associated with that issuer. If reading `iss` is needed to pick one configuration from multiple fixed configurations, the unverified read **may only select a trusted candidate**, and then **must verify the signature and that `iss` matches that exact candidate**.

### Do not equate ID tokens and access tokens

In OpenID Connect, an **ID token** has `iss` and is used by the client to authenticate a login session under OIDC. An **access token** is used at a Resource Server to protect APIs. Both having an `iss` field **does not make the two tokens interchangeable**. An RS must not accept an ID token as an access token merely because the issuer matches.

## 6. Issuer boundaries in systems with multiple Authorization Servers

A multi-tenant or partner-integrated system may trust multiple issuers, yet **not every issuer is necessarily allowed to issue tokens for every Resource Server**.

Example:

| Trust domain | Issuer | Permitted Resource Server |
|---|---|---|
| Internal staff | `https://identity.example.com/staff` | Internal Reports API |
| Enterprise customers | `https://identity.example.com/customers` | Customer Orders API |
| Logistics partner | `https://login.partner.example` | Shipment Tracking API, only when trust is established |

Just because all three systems use OAuth 2.0 does not mean RSs may trust them interchangeably. Each RS must have explicit configuration:

- Which **issuers** the API or route being served accepts.
- Which **introspection endpoint** each issuer corresponds to when using opaque tokens.
- For JWTs, which **JWKS/trust policy** each issuer corresponds to.
- Which **audiences** that issuer may issue tokens for.
- How principals of that issuer map to **tenants and resources**.

```mermaid
flowchart TD
    C["Client gọi API với access token"] --> R["Resource Server"]
    R --> P{"Route/ngữ cảnh tin cậy chọn issuer nào?"}
    P -- "Issuer A được phép" --> A["Introspection endpoint AS-A"]
    P -- "Issuer B được phép" --> B["Introspection endpoint AS-B"]
    P -- "Không có issuer tin cậy" --> X["Từ chối; không gửi token tùy ý"]
    A --> V["Kiểm tra trạng thái và issuer phù hợp"]
    B --> V
    V --> Q["Kiểm tra audience, scope, tenant và ACL"]
    Q --> Z["Cho phép hoặc từ chối theo chính sách"]
```

The diagram assumes a way to pick an issuer from **trusted context**. With completely opaque tokens carrying no trusted routing marker, choosing the issuer may require per-API configuration, an authenticated tenant, a trusted gateway, or an authorized centralized verification service. Do not assume you can always "look at the token to know the issuer."

### Why shouldn't you sequentially try every introspection endpoint?

An intuitive idea is to send any received opaque token to every AS and wait for whichever returns `active: true`. This approach has multiple problems:

- May **leak bearer tokens** from issuer A to issuer B or an unauthorized third party.
- Incurs network overhead and increases load when the API receives junk tokens.
- Makes it hard to enforce caller, tenant, and audience permission policies.
- May mistakenly accept a token from an AS not permitted to issue for the current endpoint.
- When an AS fails, makes it very hard to distinguish "token does not exist" from "could not verify."

If a platform has a centralized **token-routing service**, that service must be designed and protected with clear trust boundaries; do not turn probing tokens at external endpoints into the default.

### Is a routing prefix in the token enough?

Suppose ASs issue tokens `a1_fh3...` and `b2_hk8...`. The prefix `a1`/`b2` can be an internally decided **routing hint**. However, an attacker can also send strings starting with `a1`. Therefore:

1. A prefix may help select an **endpoint in an allowlist** if the contract is safe.
2. You must **actually verify the token** at the chosen AS and bind the issuer.
3. Never accept a token based solely on a prefix or string structure.
4. Never let a client-asserted prefix replace the RS's trust configuration.

## 7. Authorization-server mix-up attacks and their relation to issuer

In OAuth 2.0 with multiple ASs, **authorization-server mix-up** is a class of attacks that tricks a client into confusing which AS it chose while processing an authorization response, potentially sending an authorization code or secret to the wrong place.

**RFC 9207** defines an **Authorization Server Issuer Identification** mechanism for authorization responses; the client can use issuer info per the protocol to bind the response to the AS that initiated the transaction.

Points to distinguish:

| Context | Party checking issuer | Goal |
|---|---|---|
| **Client processing authorization response** | OAuth Client | Avoid confusing ASs when receiving code/exchanging token; protect multi-AS authorization flows |
| **RS verifying opaque access token** | Resource Server | Do not trust token status from the wrong AS; do not send bearer tokens to arbitrary endpoints |
| **RS verifying JWT access token** | Resource Server | Do not use keys/claims from an unauthorized issuer; match `iss` after verification |
| **App processing ID token (OIDC)** | OIDC Relying Party/Client | Verify the ID token's issuer and OIDC constraints |

An anti-mix-up mechanism at the **client** does not replace issuer policy at the **RS**. Each component has different attack surfaces and trusted data.

## 8. Issuer and authority of the introspection endpoint

For opaque tokens, an RS is configured:

```yaml
resource_server:
  trusted_issuer: "https://auth.example.com"
  introspection_endpoint: "https://auth.example.com/oauth2/introspect"
  expected_audience: "https://api.example.com/orders"
  introspection_auth:
    method: "client_secret_basic"
    client_id: "orders-rs"
    client_secret_ref: "secret-manager://orders/rs-introspection"
  required_scope:
    read_order: "orders:read"
```

This is an **illustrative configuration**, not standard framework syntax. Paths and secret configuration must fit the deployment platform; never put real secret values into documentation or source code.

Rules:

1. **Pin issuer and endpoint from trusted configuration.** Never take `introspection_endpoint` directly from `?url=...`, the token, headers, or request body.
2. **Protect TLS** and authenticate the RS caller at introspection; the AS must authorize which RSs may query.
3. **Verify `active` is properly Boolean**, not treating HTTP 200 alone as a valid token.
4. **If `iss` is present**, match it against the issuer corresponding to the endpoint. If absent, apply the established alternative token-source verification contract without filling in an arbitrary issuer.
5. **Use dedicated audience and scope** for the resource request; one AS can issue tokens for many APIs.
6. **Separate introspection credentials across RSs** when needed to restrict what information each may read.

### Doing metadata discovery properly

OAuth Authorization Server Metadata per **RFC 8414** can publish URLs such as authorization endpoint, token endpoint, introspection endpoint, and public keys when supported. An RS should fetch metadata only from an **allowlisted configured issuer**; check that the `issuer` field in metadata **matches the expected issuer**, and apply TLS, redirect limits, and proper network policies.

Do not rely on hostnames "looking similar" or metadata returning a self-asserted `issuer` to expand the allowlist. If an issuer genuinely changes, that is a **trust configuration change requiring a deployment procedure**, not an automatic redirect.

## 9. Issuer verification algorithm at the Resource Server

Consider **Orders API**, which accepts only access tokens issued by `https://auth.example.com`.

### Pseudocode for opaque access tokens

```text
authorize_order_read(request, order_id):
    token = parse_bearer_token(request)

    if token missing or malformed:
        return HTTP_401

    context = trusted_config_for_route("/orders")
    expected_issuer = context.issuer
    introspection_url = context.introspection_url

    cache_key = safe_cache_key(
        token, expected_issuer, context.rs_identity, context.tenant
    )

    info = read_valid_cache(cache_key)

    if info missing:
        try:
            info = introspect_via_configured_endpoint(
                url=introspection_url,
                token=token,
                authenticated_rs=context.rs_credentials
            )
        except IntrospectionUnavailableOrProtocolError:
            return HTTP_503_WITHOUT_PROTECTED_DATA

    if info.active is not boolean true:
        return HTTP_401_INVALID_TOKEN

    if info.iss exists and info.iss != expected_issuer:
        return DENY_ISSUER_MISMATCH

    if context.requires_iss_in_response and info.iss missing:
        return DENY_INSUFFICIENT_VERIFICATION_DATA

    if not issuer_is_bound_to_introspection_result(
        expected_issuer, introspection_url, context, info
    ):
        return DENY_UNVERIFIED_ISSUER

    if not audience_contains(info.aud, context.expected_audience):
        return DENY_WRONG_AUDIENCE

    if "orders:read" not in parse_exact_scopes(info.scope):
        return HTTP_403_INSUFFICIENT_SCOPE

    if not token_time_policy_passes(info):
        return HTTP_401_INVALID_TOKEN

    principal = resolve_issuer_scoped_principal(
        expected_issuer, info.sub, info.client_id
    )
    order = get_order(order_id)

    if not principal_can_read_order(principal, order):
        return HTTP_403_OR_404_BY_POLICY

    maybe_cache_validated_info(cache_key, info, context.cache_policy)
    return HTTP_200_WITH_ORDER
```

**This is architectural pseudocode**, not a directly runnable implementation. Audience matching, time policy, principal mapping, and caching functions must follow the system's contract. The pattern especially emphasizes: **you cannot decide a trusted issuer by pulling `iss` from a result not yet bound to a trusted AS endpoint**.

### Why verify issuer before scope?

Suppose an unknown AS returns a token with scope `orders:read`. If the RS checks scope first and skips issuer, an unauthorized AS could mint "permissions" for the RS's resources. The issuer boundary must be established **before trusting metadata used for authorization**.

If a token comes from a trusted issuer yet has scope `orders:read` and audience **Billing API**, the RS must still reject it. The conditions are **AND**, not OR:

```text
allow_candidate =
    trusted_issuer
    AND active
    AND expected_audience
    AND required_scope
    AND valid_time
    AND business_authorization
```

## 10. Exact issuer matching and avoiding wrong normalization

In metadata standards using issuer identifiers, **exact matching** is an important boundary. Do not assume the following values are equivalent:

```text
https://auth.example.com
https://auth.example.com/
https://auth.example.com/tenant-a
https://auth.example.com/tenant-b
https://AUTH.example.com
http://auth.example.com
```

Systems may **canonicalize values at config registration** under an intentional, consistent rule, yet at verification time they should apply the **exact agreed issuer identifier**. Do not strip paths, switch HTTP to HTTPS, strip slashes, or use `startsWith(...)` to widen the trust domain.

A serious bug:

```text
if token_issuer.starts_with("https://auth.example.com"):
    issuer_is_trusted = true
```

It can match `https://auth.example.com.evil.test`, or issuer paths outside the permitted scope.

Another bug:

```text
if hostname(token_issuer) == "auth.example.com":
    issuer_is_trusted = true
```

It can mistakenly merge tenants that have different issuer paths. **Do not use hostname as a substitute identifier for issuer** if the system's issuer model distinguishes paths.

### Keying user identity by issuer

Suppose a database stores users under key `user-123` while accepting two issuers. If the same `sub` appears at both sources, the system can associate the wrong orders/tenant.

A safer identity key in the model:

```text
principal_key = (trusted_issuer_identifier, verified_subject_identifier)
```

If the system uses a global user ID, an authoritative **identity linking process** is needed to map two issuer–subject pairs to the same account. Do not merge automatically merely because email, username, or `sub` matches.

## 11. Issuer in introspection cache and upon token revocation

Issuer is a vital part of the **cache context**. Suppose two ASs issue tokens whose handle strings happen to collide or a system tries sharing a cache. If the cache is keyed only by token, a result from AS-A could be misused when handling a request belonging to AS-B.

### Cache keys must have trust boundaries

A sample design:

```text
cache_context = {
  issuer: trusted_issuer,
  introspection_caller: resource_server_identity,
  tenant: trusted_tenant,
  resource: expected_audience,
  policy_version: authorization_policy_version
}

cache_key = HMAC(cache_secret, encode_unambiguously(token, cache_context))
```

This is an illustrative approach: in practice protect the secret, encode fields with unambiguous boundaries, and avoid storing raw tokens in metrics/logs. If the AS returns different metadata depending on the **introspection caller**, RS-A's cache must not be shared with RS-B as evidence carrying the same permissions.

### TTL and token expiration

An `active: true` result can be cached per allowed policy, yet **must not extend past the verified expiration time**. For example:

```text
ttl = max(0, min(max_policy_ttl, exp - now - safety_margin))
```

When `exp` is missing, a conservative TTL policy or no caching is needed. Respect HTTP cache directives and the AS–RS contract; do not silently ignore `Cache-Control: no-store`. **Do not cache 5xx/timeout errors as `active: false`** and do not fall back to TTL-expired cache when the AS loses connectivity.

### Revocation bound to issuer

An AS only has authority to confirm/revoke tokens it manages per contract. When a token from issuer A is revoked, the RS must check status from **A's source**; do not substitute a result or revocation command from B.

```text
10:00:00  RS introspect token của issuer A -> active: true
10:00:00  RS cache trong 30 giây
10:00:08  AS-A thu hồi token
10:00:20  RS có thể vẫn dùng cache còn hạn
10:00:30  Cache hết TTL
10:00:31  RS introspect đúng AS-A -> active: false
```

In the example, the RS can keep accepting the token for about **23 seconds** after revocation if there is no early invalidation. That delay also depends on AS state and replication. Having the right issuer **does not automatically guarantee instant revocation**.

### Changing issuer differs from key rotation

| Change | What changes? | Consequence |
|---|---|---|
| **JWT signing key rotation** | The key the issuer uses to sign; `iss` usually stays the same | RS updates trusted key set, supporting live tokens per policy |
| **Introspection credential rotation** | Credentials RS uses to query AS | Requires AS–RS coordination; issuer does not necessarily change |
| **Changing AS endpoint URL** | Location of introspection/token service | Update endpoint configuration; issuer can stay unchanged if still the same issuing entity |
| **Changing issuer identifier** | Trust domain / issuing identifier may change | Requires migrating allowlists, identity links, caches, old tokens, policies, and end-to-end tests |

**Do not equate a new issuer and an old issuer merely because they belong to the same company.** A migration procedure may allow both issuers concurrently for a limited window, while evaluating old tokens, audiences, keys, revocation flows, and permitted resource scopes for each issuer.

## 12. When issuer cannot be verified: fail closed and error classification

An RS may **fail to determine a trusted issuer** for an opaque token, or the AS selected by the RS may not respond. Both cases **deny access**, yet they do not carry the same meaning.

| Situation | Conclusion | Action |
|---|---|---|
| Token lacks bearer credential | No token to check | Reject before introspection |
| Issuer is clearly identified yet **not in allowlist** | Issuing domain not trusted by RS | Reject; do not attempt to call unknown issuer |
| Opaque token cannot be routed to a valid AS per contract | No trusted verification path | Do not grant access; report config/request error per design |
| Introspection to trusted AS returns `active: false` | AS does not confirm token is active | Reject token |
| AS returns `active: true` yet `iss` differs from configured issuer | Trust boundary/contract mismatch | Reject; alert |
| AS returns `active: true` yet lacks `iss` required by RS contract | Insufficient verification data | Do not grant access |
| AS endpoint timeout/HTTP 5xx, cache miss | No fresh trusted token status | Fail closed; return appropriate service error |
| HTTP 401/403 from introspection | RS lacks credentials/permission to query AS | Do not grant access; fix configuration |
| JWT has trusted `iss` after signature and required claims verified, aud/scope valid | May proceed to policy checks | Do not skip business permissions |
| JWT contains syntactically valid `iss` yet invalid signature | Claims untrusted | Reject token |

**Do not equate "could not verify" with "token was revoked".** When the AS times out, the RS should not definitively claim the token is invalid. For protected APIs, **503 Service Unavailable** may be returned when no valid cache exists; confirmed invalid tokens typically return **401 Unauthorized**, whereas valid tokens lacking scope typically return **403 Forbidden** under RFC 6750.

### Decision diagram

```mermaid
flowchart TD
    A["Nhận access token"] --> B{"Có issuer/ngữ cảnh AS tin cậy cho route?"}
    B -- Không --> X["Từ chối; không gọi endpoint tùy ý"]
    B -- Có --> C["Xác minh token tại đúng AS hoặc bằng khóa đúng issuer"]
    C --> D{"Bằng chứng xác minh hợp lệ?"}
    D -- Lỗi/không đủ --> U["UNKNOWN: fail closed"]
    D -- Không hoạt động --> V["Từ chối token"]
    D -- Hoạt động --> E{"Issuer có khớp ranh giới tin cậy?"}
    E -- Không --> W["Từ chối issuer mismatch"]
    E -- Có --> F{"Audience + scope + thời gian hợp lệ?"}
    F -- Không --> Y["Từ chối điều kiện API"]
    F -- Có --> G{"Quyền trên tài nguyên cụ thể?"}
    G -- Không --> Z["Từ chối theo ACL/tenant"]
    G -- Có --> H["Cho phép thao tác"]
```

For JWTs, verifying signature and claims is performed as a unified process. The diagram does not mean you should **trust `iss` before checking the signature**; candidate issuers are chosen solely from the trusted configuration set.

## 13. Practical scenario: SaaS integrating corporate and partner issuers

An order management platform has three domains:

- **Internal AS:** `https://identity.example.com/staff` issues tokens for customer support staff.
- **Customer AS:** `https://identity.example.com/customers` issues tokens for buyers.
- **Partner AS:** `https://login.logistics.example` issues tokens for shipping services.

The APIs:

| API | Permitted issuer | Audience | Typical permission |
|---|---|---|---|
| Customer Orders API | Customer AS | `https://api.example.com/customer-orders` | `orders:read` for the customer's own orders |
| Staff Support API | Internal AS | `https://api.example.com/support` | `support:read` per role |
| Shipment API | Partner AS or contracted special source | `https://api.example.com/shipments` | `shipments:update` per partner |

### Case 1: right issuer, right audience

Customer Orders API receives an opaque token. The route is configured solely for the Customer AS. The RS introspects with its credentials, receives `active: true` and trusted metadata, matching audience and customer scope. The RS continues checking that `sub` belongs to the tenant and has permissions on the order. This is the valid path.

### Case 2: right issuer, wrong audience

A token issued by the Customer AS for `Profile API` is sent to Customer Orders API. The AS may still return `active: true`, yet `aud` does not include Customer Orders API. The RS must reject. **Right issuer does not replace audience.**

### Case 3: partner issuer, scope "looks like" internal scope

A token from Partner AS has `scope=orders:read`. Yet Customer Orders API accepts only the Customer issuer. The RS must reject **before** treating the scope as an actual API permission. Identical scope names between two issuers **do not carry identical meaning or authority**.

### Case 4: duplicate subject across two issuers

`sub=user-123` from Customer AS must not be automatically mapped to `sub=user-123` from Staff AS. Two different issuer–subject pairs; authoritative identity linking is required if the business wants to merge identities.

### Case 5: introspection returns wrong `iss`

The RS calls the configured Customer AS endpoint, yet JSON returns `iss=https://identity.example.com/staff`. This is a mismatch that must be rejected and alerted, even when `active: true`, `aud`, and `scope` look valid. Check AS configuration, token store, tenant routing, or deployment mistakes.

### Case 6: Customer AS temporarily unavailable

The RS receives a non-empty token, yet introspection times out; token cache TTL has expired. Whether the token is still active cannot be known. The RS **does not fall back to Staff AS to try**, does not blindly accept the token, and does not assume the token was revoked; it reports an appropriate dependency error and fails closed.

## 14. Testing issuer and trust errors

When implementing, test **issuer combined with token state and resource permissions**, not merely a single JSON field. A typical test suite:

| # | Scenario | Expected result |
|---:|---|---|
| 1 | Opaque token, introspection from trusted AS, `active: true`, matching `iss` | Continue checking aud/scope/ACL |
| 2 | Opaque token, `active: false` | Reject; do not require `iss` in negative response |
| 3 | Introspection `active: true`, `iss` differs from configured issuer | Reject issuer mismatch |
| 4 | Introspection without `iss`, RS trusts one AS and contract permits | May use issuer from trusted context; still check aud/scope/ACL |
| 5 | Introspection without `iss`, RS contract requires this field | Do not grant access due to missing data |
| 6 | Introspection returns `"active": "true"` | Do not grant access; invalid schema |
| 7 | Internal AS token sent to route trusting only Customer AS | Reject, do not switch AS to retry |
| 8 | Token with a prefix spoofing a valid issuer | Do not trust prefix without AS verification |
| 9 | `iss` is a URL outside allowlist | Do not send token to that URL; reject |
| 10 | `iss` differs only by trailing slash | Do not equate automatically if contract requires exact match |
| 11 | `iss` shares hostname yet has different tenant path | Do not confuse the two issuers |
| 12 | `iss` has hostname prefix resembling trusted issuer | Do not use `startsWith` to accept |
| 13 | AS metadata returns `issuer` not matching configured issuer | Do not trust metadata and do not switch endpoint |
| 14 | JWT contains valid `iss` yet invalid signature | Reject, do not trust claims |
| 15 | JWT asserts external JWKS URL in header/claim | Do not fetch arbitrary keys |
| 16 | JWT valid signature yet wrong `iss` | Reject |
| 17 | JWT valid issuer, wrong `aud` | Reject |
| 18 | Token valid issuer/audience yet missing scope | Reject per scope policy |
| 19 | Token valid issuer/audience/scope yet different tenant/owner | Reject per ACL |
| 20 | Two issuers return same `sub=user-123` | Do not merge two identities into one automatically |
| 21 | AS timeout, RS cache miss | Fail closed, appropriate service error |
| 22 | Unexpired positive cache belonging to issuer A, request at issuer B | Do not reuse cache across wrong context |
| 23 | Token revoked at AS-A while RS still has cache | Check stale window and TTL |
| 24 | AS-A and AS-B happen to have identical token handles | Cache and policy remain isolated by issuer |
| 25 | Rotate introspection credentials while issuer stays unchanged | RS continues verifying after safe transition |
| 26 | Migrating old issuer to new issuer | Live tokens handled per explicit migration/allowlist |
| 27 | HTTP 401 from introspection due to wrong RS secret | Do not mistake for revoked token |
| 28 | Response `active:true` yet missing metadata needed to know audience | Do not allow automatically |
| 29 | Matching `iss` yet colliding scope names between two systems have different semantics | Apply scope policy of the right issuer/RS |
| 30 | Gateway forwards client-supplied spoofed issuer header | Backend does not trust spoofed header |

An integration test should verify **no outbound access to unauthorized endpoints** occurs when a client sends spoofed tokens, issuer strings, or metadata. This test helps detect SSRF and bearer token leaks.

### Sample test scenario

```text
Given:
  Orders API trusts issuer https://identity.example.com/customers
  Orders API expects audience https://api.example.com/customer-orders

When:
  API receives an opaque token that claims or resembles a staff token
  and no trusted route authorizes staff issuer for this API

Then:
  API does not forward bearer token to arbitrary introspection endpoints
  API does not grant access
  API records a safe issuer/routing policy event
  API response contains no raw bearer token
```

## 15. Operating issuers safely

Issuer bugs commonly happen during **multi-environment configuration**, adding partners, changing domains, migrating tenants, or rotating keys. Operations teams must clearly know who owns the RS trust configuration.

### Environment-based configuration

| Environment | Example issuer | Risk if misconfigured |
|---|---|---|
| Development | `https://auth.dev.example.com` | Test tokens accepted in production if allowlist is too broad |
| Staging | `https://auth.staging.example.com` | Staging data is not isolated from real systems |
| Production | `https://auth.example.com` | Production API accepts an unauthorized issuer |

Do not use whitelists like "all subdomains of example.com" in place of registering specific issuers. A domain is a **DNS zone**, whereas an issuer is a system-recognized **security boundary**.

### Useful metrics and events

- **`token_issuer_mismatch_total`**: introspection/JWT returns an issuer differing from configuration.
- **`untrusted_issuer_rejected_total`**: requests blocked because the issuer domain is unauthorized.
- **`introspection_error_by_trusted_issuer`**: timeouts, 401/403, 429, 5xx per configured AS.
- **`introspection_latency_by_issuer`**: p50/p95/p99 to spot slow ASs.
- **`cache_hit_ratio_by_issuer`**: evaluate cache partitioning and AS dependency.
- **`revocation_detection_delay_by_issuer`**: time until RS stops accepting revoked tokens.
- **`jwt_verification_error_by_issuer`**: signature errors, `kid` mismatches, issuer/audience failures.
- **`principal_mapping_errors`**: identity mapping failures between issuer and tenant.

**Do not log raw bearer tokens**, introspection secrets, JWT payloads containing PII, or other sensitive info into metric labels/logs. You may log the **trusted configured issuer**, error type code, and correlation ID; if a token fingerprint is needed, create and protect it securely.

### Issuer change procedure

1. Approve the new issuer and permitted resource boundaries.
2. Verify TLS, issuer metadata, endpoints, and verification methods.
3. Determine handling for old tokens, expiration times, and revocation policies.
4. Update the allowlist per RS/route, without opening global access to all APIs.
5. Verify cache partitioning, principal mapping, and tenants.
6. Roll out gradually, monitoring mismatches, 401/403/503, and latency.
7. Narrow or remove the old issuer on schedule; avoid keeping old allowlists indefinitely.

## 16. Common misconceptions about issuer

| Misconception | Correct understanding |
|---|---|
| "Issuer is the `/token` endpoint." | Issuer is the **issuing party identifier**; token endpoint is a service URL |
| "Same hostname means same issuer." | Issuers can differ by path/tenant; exact match per configuration is required |
| "Opaque tokens lack `iss` so issuer cannot be verified." | Issuer can be bound via **trusted AS/introspection context**; response `iss` is optional |
| "AS returned HTTP 200 so the issuer is definitely valid." | HTTP 200 can contain `active:false`; the RS must still verify the trusted source |
| "`active:true` means the token works at every RS issued by that AS." | Right issuer is not enough: audience, scope, time, and ACL also apply |
| "Reading `iss` in a JWT before verification is enough to trust the token." | Unverified claims are untrusted input; must check signature and policy |
| "An issuer in a JWT can supply its own JWKS URL to the RS." | Use only keys/metadata bound to a trusted allowlisted issuer |
| "You can introspect an opaque token at every AS and take whichever returns true." | Leaks tokens and crosses trust boundaries; choose endpoint from trusted context |
| "`sub=user-123` is a global identity regardless of issuer." | Need issuer–subject pair or authoritative identity linking |
| "Changing the issuer domain is the same as rotating keys." | Changing issuer can change trust boundaries and affect tokens/principals/caches |
| "Caching by token string is enough in a multi-issuer system." | Must partition by issuer/tenant/RS context and policy |
| "Right issuer means the token is definitely not revoked." | Token status also depends on `active`, `exp`, revocation, and cache freshness |
| "If issuer fails, try another AS to preserve uptime." | Never send bearer tokens to another AS outside trusted route/contract |

## 17. Self-check questions

**Question 1.** Orders API accepts only `https://auth.example.com`. A token has matching `aud` and `scope`, yet its issuer is from `https://login.partner.example`. Should it be allowed?

**Answer:** No. The token must be verified by an authoritative issuing domain trusted by Orders API. Audience/scope does not compensate for the wrong issuer.

**Question 2.** An RS introspects an opaque token at the configured AS endpoint, receives `active:true`, yet the response omits `iss`. Must it reject?

**Answer:** Not mandatory in every architecture: `iss` is optional metadata under RFC 7662. If the issuer source is already verified by endpoint/credential/context and guaranteed by contract, that context may be used. If the RS **requires `iss` or equivalent evidence** and it is absent, it must reject.

**Question 3.** A JWT has payload `"iss":"https://auth.example.com"` without a valid signature. May the RS trust the issuer?

**Answer:** No. An unverified payload can be arbitrarily modified by the sender; the issuer is trustworthy only after verifying the signature and relevant policies.

**Question 4.** Two different ASs both issue `sub=user-123`. Can the RS use the same internal user ID?

**Answer:** Not automatically. Key by issuer–subject pair or an authenticated and approved identity-linking mechanism.

**Question 5.** A token has a trusted issuer and `active:true`, yet its audience is meant for Billing API. What does Orders API do?

**Answer:** Reject due to wrong audience. Issuer answers "who issued"; audience answers "issued for use where".

**Question 6.** A client sends query `issuer=https://evil.example` with an opaque token. Should the RS introspect the token at that URL?

**Answer:** No. The RS uses only issuers/endpoints from configuration or trusted routing, never sending bearer tokens to client-supplied URLs.

**Question 7.** The AS rotates its JWT signing key while keeping the same issuer. Must every token be treated as coming from a new issuer?

**Answer:** No. Key rotation and issuer change are two different changes. The RS manages keys per trusted issuer and checks tokens under transition policies.

**Question 8.** An issuer A token is revoked, yet the RS uses an `active:true` cache still valid for 20 seconds. Does having the right issuer ensure the RS learns of revocation immediately?

**Answer:** No. Cache windows and AS state sync can delay when the RS sees revocation; configure TTL/invalidation matching the SLO.

## 18. Issuer implementation checklist

- [ ] Each RS/route defines the **set of permitted issuers** via trusted configuration.
- [ ] Distinguish issuer identifier from authorization/token/introspection endpoints and from audience.
- [ ] Never trust `iss`, token prefixes, URLs, or headers supplied by clients without verification.
- [ ] For opaque tokens, call introspection at the **configured AS endpoint**, over TLS with RS authentication.
- [ ] If introspection includes `iss`, match it **exactly** against the expected issuer; if absent, enforce an explicit trust policy/contract.
- [ ] For JWTs, verify signature, algorithm, key, `iss`, `aud`, `exp`, and profile constraints before trusting claims.
- [ ] Never load JWKS or metadata from an arbitrary issuer specified by the token/request.
- [ ] Support multiple issuers only with trusted routing and per-issuer/RS policies.
- [ ] Never merge `sub` from two issuers into the same principal without secure identity linking.
- [ ] Scope, audience, tenant, and resource permissions are still checked separately.
- [ ] Introspection caches are partitioned by issuer/tenant/RS and TTL does not exceed validity limits.
- [ ] Revocation is handled at the authoritative AS, with detection latency measured at RSs.
- [ ] When the AS is unavailable, cache misses never auto-allow; fail closed and classify errors accurately.
- [ ] Metadata discovery checks exact issuer and uses only trusted configurations/URLs.
- [ ] Test issuer mismatch, wrong tenant path, token substitution, SSRF, JWT key confusion, and cross-issuer caching.
- [ ] During issuer migration/change, update allowlists in phases and verify old tokens, caches, and principal mappings.
- [ ] Audit/metrics are broken down by issuer without logging raw bearer tokens or credentials.

## Takeaways

**Issuer is the boundary of trust in the access token's issuing party.** For **opaque tokens**, the RS identifies the issuer primarily via the **trusted configured** Authorization Server and introspection endpoint context, then compares `iss` if disclosed by the AS and required by contract. For **JWT access tokens**, `iss` resides in the payload yet must not be trusted before verifying the signature and full token policy.

**The right issuer is only a necessary condition among many security decisions**: you must still verify `active`, audience, scope, lifetime, principal/tenant, and business permissions. Multi-AS systems must avoid arbitrary token routing, fuzzy issuer matching, merging colliding `sub` identities, and cross-issuer cache reuse. Revocation and fault tolerance still require reasonable TTLs, trusted introspection, and the principle of **never granting access without valid evidence**.

**References:** [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414); [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068); [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009).
