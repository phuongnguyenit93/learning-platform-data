# Audience Policies

## 1. What problem do audience policies solve?

In OAuth 2.0, an **access token** is a credential that an **OAuth client** uses to access a **Resource Server (RS)**. The **Authorization Server (AS)** decides whether to issue a token, which permissions the token holds, and where the token may be used. **Audience** is the set of recipients/resources toward which the token is issued.

An **audience policy** is the set of rules that the AS and RS enforce to answer:

1. **Which client** may request a token for **which Resource Server**?
2. For that resource, **which scopes** and **which grants** are issued?
3. Can the issued token serve **one or multiple audiences**, within which **issuer/tenant**?
4. When the RS receives the token, what conditions prove it has the **right audience**, has not expired, has not been revoked, and is authorized to execute the request?

Suppose a commerce system has three APIs:

~~~text
Orders API:    https://api.example.com/orders
Payments API:  https://api.example.com/payments
Reports API:   https://api.example.com/reports
~~~

Client `shop-web` requests an opaque access token to read orders at the Orders API. A token issued by the AS with audience **Orders** is not automatically usable at **Payments**, even when the token is `active: true` and both APIs trust the same AS.

**Principle:** *Only APIs belonging to the approved audience for which a token was issued may accept that token.* Audience restricts **where it is used**, scope restricts **operation groups**, and business authorization restricts **specific data**.

This lesson belongs to the **Audience** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. It explains how to design and enforce audience policies for **opaque access tokens**, from token issuance via OAuth 2.0, Resource Indicators, introspection, caching, revocation, and fault tolerance; while comparing with JWT access tokens.

## 2. How does audience differ from scope, issuer, and client?

An illustrative introspection response:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com/realms/commerce",
  "aud": ["https://api.example.com/orders"],
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

| Attribute | Answers the question | Can it replace audience? |
| --- | --- | --- |
| `aud` | **For which Resource Server** was this token issued? | This is the recipient constraint itself |
| `scope` | **Which actions** may the token perform? | **No**; `orders.read` does not prove the token was issued for Orders API |
| `iss` | **Which Authorization Server** issued the token? | **No**; one AS can serve multiple RSs |
| `client_id` | **Which application** was issued the token? | **No**; the same client can request tokens for multiple APIs |
| `sub` | Subject of access per grant/contract? | **No**; user/service identity is not audience |
| `active` | Is the token still active **according to the AS**? | **No** if the AS lacks an `active` policy bound to the RS caller |
| `exp` | When does the token expire? | **No**; an unexpired token can still have the wrong audience |

With the `client_credentials` grant, a token typically represents a **service** rather than an end user. Do not assume `sub` contains a user ID, and do not use the application's `client_id` to infer audience.

**The audience contract does not have to be a reachable HTTP URL.** It may be a URI or stable identifier registered by the organization. What matters is that AS and RS agree on the **canonical value, scope of meaning, and matching rules**.

## 3. Risks without an audience policy

### 3.1. Token substitution: right token sent to the wrong place

A client holds token `T-orders` for Orders API. An attacker steals the token or a misconfigured client sends it to Payments API.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client / Attacker
    participant P as Payments API
    participant AS as Authorization Server
    C->>P: Bearer T-orders (dành cho Orders)
    P->>AS: Introspection T-orders
    AS-->>P: active=true, aud=Orders, scope=orders.read
    alt Payments kiểm tra audience đúng
        P-->>C: 401 invalid_token / từ chối token
    else Payments chỉ kiểm tra active
        P-->>C: Có nguy cơ chấp nhận token sai API
    end
~~~

The insecure path creates **token substitution** or **confused deputy**: the Resource Server grants an active token authority in the wrong context.

### 3.2. Same scope string does not mean same audience

Orders API and Reports API might both use a scope named `read`. A `read` token for Orders must not be usable at Reports merely because the scope string matches. When generic scope names are reused, audience binding becomes even more critical.

### 3.3. Blast radius expansion when a token leaks

If an active Bearer token is stolen, it can be used by another party at the RSs for which the token was issued. **Restricting audience** narrows where the token has value; it does not prevent unauthorized use **at the valid RS itself**. Thus credential protection, least-privilege scopes, appropriate TTL, revocation, and sender-constrained tokens where applicable are still needed.

## 4. Designing audience identifiers in an organization

Good policy starts from a governed **catalog of Resource Servers and audience identifiers**, not from client-invented strings:

~~~yaml
# Minh họa Client Registry / Resource Registry nội bộ, không phải schema chuẩn
resources:
  orders:
    audience: https://api.example.com/orders
    scopes:
      - orders.read
      - orders.write
  payments:
    audience: https://api.example.com/payments
    scopes:
      - payments.read
      - payments.charge
  reports:
    audience: https://api.example.com/reports
    scopes:
      - reports.read
~~~

Specify:

- **One clear identifier for each RS or group of resources sharing a trust boundary.**
- **Exact issuer/tenant** where the audience is valid; never treat matching audience strings across two ASs as equivalent proof.
- **Valid scopes for the audience**, avoiding issuing `payments.charge` in a token targeting only Orders.
- **Clients/grants permitted to use that audience** and user consent rules if the grant involves them.
- **Multi-audience token policy**, default audience, lifetime, and Bearer/sender-constrained modes.
- **Migration/transition plans** when changing hosts, paths, or API structures without accidentally broadening permissions.

### 4.1. Do not use fuzzy matching

For example:

~~~text
expected = "https://api.example.com/orders"
actual   = "https://api.example.com/orders-admin"

actual.startsWith(expected)   # không phải điều kiện bảo mật
actual == expected            # false
~~~

Do not automatically treat two audiences as equivalent merely because:

1. Same domain or same IP/load balancer.
2. String has prefix `https://api.example.com`.
3. Differs by a `/` slash, uppercase/lowercase, or path without a canonical mapping.
4. Behind the same API gateway.
5. Client sends `X-Audience`, `X-Resource`, or self-declared parameters in the request.

If aliases are needed due to hostname changes, configure an **explicitly bounded, time-limited list of accepted identifiers with clear ownership**, instead of allowing broad wildcards. Audience should never be expressed as a pattern matching every API.

## 5. Audience policy upon access token issuance

The **Authorization Server** must decide audience from trusted sources:

| Source | Example | Must verify |
| --- | --- | --- |
| **Client Registry** | `shop-web` allowed Orders, forbidden Payments Charge | Are the client and grant permitted to request the audience? |
| **Resource Registry** | Orders audience ↔ `orders.read`/`orders.write` | Is the audience valid, do scopes belong to the resource? |
| **Grant / consent** | User consents to reading orders | Does consent cover permissions at this resource? |
| **Tenant / issuer** | Tenant A calls only tenant A's APIs | Does it cross tenant or trust domain boundaries? |
| **Risk policy** | Payment permissions require higher caller/assurance level | Should TTL, scope, or authentication strength be restricted? |
| **Client request** | `resource=https://api.example.com/orders` | This is only a **request**, not authorization |

A general rule:

~~~text
allowed = (
    client_active
    AND grant_allowed_for_client
    AND requested_resource_registered
    AND resource_allowed_for_client_and_tenant
    AND requested_scopes_permitted_for_resource
    AND consent_or_grant_policy_satisfied
    AND additional_security_policy_satisfied
)

if not allowed:
    reject_token_request()
else:
    issue_token_with(approved_audience, approved_scope, expiry, grant_binding)
~~~

The AS may reject or grant only a narrower set of permissions per the OAuth contract. **Never take every scope/audience stated by the client and copy them verbatim into the Token Store** without an authorization decision.

### 5.1. Resource Indicators per RFC 8707

RFC 8707 defines the `resource` parameter for a client to indicate the **desired target resource**, when supported by the AS. Example of a confidential client requesting a token:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.example.com%2Forders
~~~

The AS must check the resource URI, client registration, grant, scope, and tenant permissions. RFC 8707 defines the `invalid_target` error for invalid/unacceptable resource indicators per standard and endpoint context. An AS that does not support the extension may handle it differently per its contract; do not assume every product supports `resource`.

**Do not treat `resource` as a URL the AS will automatically fetch.** Clients can supply untrusted input; a resource registry/allowlist must prevent arbitrary URL abuse and ensure it cannot become an SSRF vector or API policy bypass.

### 5.2. What if the client does not send `resource`?

Some ASs have a **default resource/audience per client/grant**, while others require `resource` to be stated explicitly. Policy must specify:

- Which clients have a default audience, and what that audience is.
- Whether multiple default audiences are allowed; if so, the rationale and scope.
- Whether a request missing `resource` gets assigned a single audience or is **rejected**.
- Whether broad audiences like “all APIs under the same issuer” are prohibited.

**No OAuth rule states that omitting `resource` lets the token be used at every RS.** Avoid issuing overly broad default tokens merely to simplify integration.

## 6. Authorization Code + PKCE, Client Credentials, and refresh

Each grant has a different source of authority, so audience policies must evaluate the right context.

### 6.1. Authorization Code + PKCE

The client requests access **with user involvement**:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as OAuth Client
    participant AS as Authorization Server
    participant S as Token Store
    C->>AS: /authorize: scope + resource + PKCE
    AS->>U: Xác thực và consent theo chính sách
    U-->>AS: Chấp thuận quyền đã chọn
    AS->>AS: Ràng buộc code với client, redirect_uri, PKCE, grant
    C->>AS: /token: code + code_verifier (+ client auth nếu confidential)
    AS->>AS: Xác minh code, client, grant, resource, scope
    AS->>S: Lưu token gắn approved audience / scope / exp
    AS-->>C: Opaque access token
~~~

When a client is allowed to request Orders yet **not** allowed to request Payments, having the user log in or approve a scope does not authorize crossing registered resource boundaries. The AS must bind the grant to the audience/resource per policy; never accept a code exchange request that changes audience beyond the approved scope.

PKCE protects the authorization code; **PKCE does not replace audience validation**. For confidential clients, the AS also requires client authentication when configured.

### 6.2. Client Credentials

In service-to-service flows, the AS authenticates the confidential client and verifies the **resources/scopes registered for that client**:

~~~text
client_id = nightly-report-worker
grant_type = client_credentials
requested resource = https://api.example.com/reports
requested scope = reports.read
~~~

The AS may issue a Reports token to this service while denying `payments.charge`. **An authenticated client identity does not imply eligibility for any arbitrary audience.**

### 6.3. Refresh Token

A refresh token is bound to a previously authorized grant/client. When the client refreshes:

- The AS verifies refresh token state, client binding, rotation/replay, and current policy.
- Scopes requested during refresh **must not expand beyond what was originally granted** per RFC 6749.
- New audience/resource **must not automatically expand beyond grant limits**; calling a new API requires following the corresponding authorization policy.
- The new access token may get a specific TTL and audience per AS decision; never blindly copy the old audience if the grant/policy has been narrowed.

If calling a different API is needed, prefer **requesting a new token with the right audience** via an appropriate grant/consent rather than “patching the audience” of an already-issued token.

## 7. Single-audience or multi-audience policy?

OAuth does not forbid a token having multiple audiences when the system truly needs it and AS/RS support it. However, **every extra audience increases the number of places where the token has value**.

| Design | Advantages | Risks / conditions |
| --- | --- | --- |
| **One audience per access token** | Small scope, reduces token substitution, clear caching and scope control | Client may need multiple tokens for multiple RSs |
| **Token with multiple audiences** | Reduces token requests in certain workflows | Leaked token impacts multiple RSs; scopes can overlap; harder to revoke per API |
| **Audience for a group of APIs sharing a trust boundary** | Convenient when a group of services genuinely shares policies | Must prove identical permission model; never group merely for sharing gateway/domain |
| **Controlled token exchange/delegation** | Exchanges token targeting downstream RS per policy | Needs explicit grant/delegation, avoid overly broad downstream tokens |

Example multi-audience token:

~~~json
{
  "active": true,
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/reports"
  ],
  "scope": "orders.read reports.read"
}
~~~

Orders API and Reports API must **independently verify audience, scope, and business permissions**. Having Reports in `aud` does not mean the token has all Reports permissions. Scopes are not per-record ACLs.

**Design recommendation:** choose **separate tokens per audience** as the default for APIs with distinct trust boundaries and data. Issue multiple audiences only with a clear use case, security review, documented policy, and cross-access testing.

## 8. Where do opaque tokens store audience?

With an **opaque reference token**, the token string is typically an unpredictable random handle. The AS manages token state internally:

~~~text
token = BASE64URL(CSPRNG(32 bytes))
token_lookup_key = HMAC_SHA256(as_lookup_secret, token)

TokenStore[token_lookup_key] = {
    issuer: "https://auth.example.com/realms/commerce",
    client_id: "shop-web",
    subject_id: "user-42",
    grant_id: "grant-104",
    audiences: ["https://api.example.com/orders"],
    granted_scopes: ["orders.read"],
    issued_at: now,
    expires_at: now + 900 seconds,
    revoked_at: null
}
~~~

This is **data model pseudocode**, not a schema or format mandated by RFC 6749. CSPRNG provides high token entropy; HMAC indexing can avoid storing raw Bearer tokens. The AS must protect lookup keys, Token Store read access, metadata, and rotation processes.

**Important invariants:**

1. Audience in the Token Store is the **AS-approved audience**, not an unconditional copy of the request.
2. Granted scopes stay strictly within the scope of the resource the token was issued for.
3. When the AS looks up a token, audience must remain tied to the **exact issuer, client/grant, and token state**.
4. Expired/revoked tokens must not become valid simply because `aud` still matches.
5. Clients/RSs have no ability to edit audience in the record by modifying token text.

If the AS migrates to another database or changes handle format, **the RS still verifies audience via the trusted verification contract**. Internal opaque format is not policy evidence.

## 9. Introspection per RFC 7662 and audience metadata

The RS receives an opaque access token and queries the AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-orders-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

**The credentials in the example belong to an RS permitted by the AS to introspect**, not the secret of the browser/client that originated the request. `token_type_hint` is an optional hint, not proof of audience or token validity.

The AS may return:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com/realms/commerce",
  "aud": ["https://api.example.com/orders"],
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "token_type": "Bearer",
  "exp": 1893456000
}
~~~

In **RFC 7662**:

- `active` is a **required** Boolean when introspection succeeds.
- `aud` is a **string or list of strings**, and is an **optional** field per the RFC.
- `iss`, `scope`, `client_id`, `sub`, `exp` are also optional metadata.
- If the RS needs `aud`, the AS–RS contract must require returning this field **or** guarantee audience via a well-defined caller-bound mechanism.
- `scope`, when present, is a space-delimited string of scopes, not a JSON array by default.

The AS can return `{"active": false}` for nonexistent, expired, or revoked tokens, or when disclosure of status is unauthorized. **HTTP 200 with `active: false` is still a rejected token**.

A timeout, TLS error, HTTP 5xx, or RS introspection credential error is a **verification/infrastructure failure**, not an `active:true` token.

### 9.1. AS authorizes introspection callers

The AS must authenticate and authorize the **querying Resource Server**; introspection should not be a service allowing any caller to inspect a token and learn subject, scope, and audience.

Two designed models exist:

1. **Metadata-aware:** AS returns `active:true` and the `aud` list to authorized RS callers; the RS must compare expected audience itself.
2. **Caller-bound audience-aware:** AS infers audience from the authenticated RS identity; for tokens not belonging to this audience, the AS **may** return `active:false` or withhold metadata per policy.

**Exact standard nuance:** RFC 7662 **does not require** an AS to always return `active:false` if a token is not intended for the caller. Audience-aware filtering is an **implementation policy**, not something to assume by default when integrating an arbitrary AS.

Defense-in-depth designs can use **both**: AS partitions metadata by RS caller, and the RS still verifies audience from the trusted result.

## 10. RS verifies audience before accepting a token

In the Orders API, expected audience must come from **trusted configuration**:

~~~text
trusted_issuer    = "https://auth.example.com/realms/commerce"
expected_audience = "https://api.example.com/orders"
required_scope    = "orders.read"
~~~

Flow:

~~~mermaid
flowchart TD
    R[HTTP Request với opaque Bearer token] --> I{Introspection tin cậy hoặc cache còn hạn?}
    I -->|Không xác minh được| UNAVAILABLE[Lỗi hạ tầng; fail closed]
    I -->|Có| A{active là Boolean true?}
    A -->|Không| E401[401 invalid_token]
    A -->|Có| X{Issuer và audience đúng policy?}
    X -->|Không| E401
    X -->|Có| T{Thời hạn / sender constraint hợp lệ?}
    T -->|Không| E401
    T -->|Có| S{Có scope endpoint yêu cầu?}
    S -->|Không| E403[403 insufficient_scope]
    S -->|Có| B{Quyền nghiệp vụ trên dữ liệu?}
    B -->|Không| E403
    B -->|Có| OK[Xử lý request]
~~~

### 10.1. Proper type normalization of `aud`

Pseudocode:

~~~text
function normalize_audience(aud):
    if aud is nonempty string:
        return set_of(aud)
    if aud is nonempty array and every element is nonempty string:
        return set_of(aud)
    return INVALID

audiences = normalize_audience(introspection.aud)
if audiences == INVALID:
    reject_invalid_token()
if expected_audience not in audiences:
    reject_invalid_token()
~~~

**Exact identifier matching**, never substrings, unconditional wildcards, or hostname prefixes. If the API supports multiple expected audiences, that list must be governed and scoped by endpoint/tenant; never take any string self-sent by the client.

### 10.2. Complete token acceptance policy pseudocode

~~~text
function authenticate_at_orders_api(bearer, request):
    if bearer is absent_or_malformed:
        return 401

    result = introspect_trusted_as_or_use_valid_context_cache(bearer)
    if result is network_or_protocol_failure:
        return 503  # fail closed, không tạo Authentication

    if result.active is not Boolean true:
        return 401
    if not trusted_issuer_or_equivalent_endpoint_binding(result):
        return 401
    if not expected_audience_or_verified_caller_binding(result):
        return 401
    if expired_or_not_yet_valid_or_sender_constraint_failed(result, request):
        return 401

    caller = map_verified_user_or_client_identity(result)
    granted = parse_exact_scope_tokens(result.scope)
    if "orders.read" not in granted:
        return 403
    if not business_acl_allows(caller, request.order_id):
        return 403

    return allow_request()
~~~

**Do not conflate insufficient scope errors with wrong audience.** A valid token lacking scope is typically **403**; a token not intended for the RS is unacceptable at that RS, typically **401** per Bearer token handling.

## 11. What if introspection does not return `aud`?

This is normal regarding **RFC 7662 formatting**, because `aud` is an optional field:

~~~json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "shop-web",
  "exp": 1893456000
}
~~~

The RS **must not** infer `aud=Orders` merely because `orders.read` is present. Options include:

- **Preferred:** agree for the AS to return `aud`, and the RS performs an exact match.
- **Caller-bound audience-aware contract:** AS authenticates `orders-rs` and **returns `active:true` solely for tokens belonging to Orders**. The RS may rely on this constraint **if the AS commits to it, config is controlled, and cross-audience tests exist**.
- **No guarantee:** RS **rejects the token** and reports an integration error, rather than parsing the opaque string or reading `resource` from an untrusted request.

Likewise, `iss` is optional per RFC 7662. If the AS is already selected via a trusted endpoint **and** guaranteed to introspect only tokens from the corresponding issuer, policy may use endpoint-based source binding; if the contract requires `iss`, the RS must match it against the configured issuer. **Never infer issuer from an opaque token**.

In a production system, the AS–RS contract should explicitly state:

| Condition | AS guarantee | RS obligation |
| --- | --- | --- |
| Token state | Returns Boolean `active` with clearly defined semantics | Accept only `true` |
| Audience | Returns `aud` or binds caller to registered audience | Match or verify caller-bound guarantee |
| Issuer | Issuing source/endpoint matches tenant | Trust only permitted endpoints/issuers |
| Scope | Returns granted scopes needed for authorization | Never derive permissions from client's requested scopes |
| Expiry | AS enforces expiry; returns `exp` if policy requires | Never cache past expiry and verify time metadata |
| Revocation | Updates status per policy | Enforce TTL and revocation lag targets |
| Failure | Distinguishes inactive tokens from infrastructure failures | Never fail open |

## 12. Resource Server in Spring Security

Spring Security can handle opaque tokens via `OpaqueTokenIntrospector`. Example Spring Boot introspection config:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

RS credentials must be stored on the backend, pulled from a secret manager/secure runtime config. The example assumes the AS supports Basic; if the AS uses mTLS or JWT client authentication, configure the appropriate introspector/HTTP client.

### 12.1. Protecting endpoints with scopes

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Spring Security normally maps scopes from introspection into authorities prefixed with `SCOPE_`. **However, configuring scope checks does not automatically enforce application audience/issuer policies**; mandatory validation must be added during introspection.

### 12.2. Checking audience before Authentication

A logical wrapper around `OpaqueTokenIntrospector` can do:

~~~text
function validating_introspector(raw_token):
    principal = trusted_delegate_introspector.introspect(raw_token)
    attrs = principal.attributes

    require trusted_issuer_binding(attrs["iss"], trusted_endpoint)
    require exact_audience_match(attrs["aud"], EXPECTED_ORDERS_AUDIENCE)
    require time_and_sender_policy_pass(attrs)

    return principal  # Chỉ map scope đã được AS xác minh thành authorities
~~~

This is **pseudocode**, not ready-to-compile Java code. If the AS contract uses audience-aware caller binding instead of returning `aud`, the wrapper must verify that exact guarantee. These validations must run **before Authentication is accepted** on any protected route.

The RS must still verify permissions on individual orders/tenants at the business layer, preventing Broken Object Level Authorization (BOLA/IDOR).

## 13. Audience policies with multiple tenants and issuers

A company may use multiple issuers:

~~~text
Commerce tenant:
  trusted issuer: https://auth.example.com/realms/commerce
  Orders aud:     https://api.example.com/commerce/orders

Partner tenant:
  trusted issuer: https://partners.example.com/oauth
  Orders aud:     https://api.example.com/partners/orders
~~~

**Do not** receive an opaque token string and broadcast it to **every AS** asking “who accepts this token?”. Sequential probing leaks Bearer tokens to unrelated ASs, increases load, and can cause trust boundary confusion.

Policy must:

1. Determine **tenant/route/trust context** from a trusted source (governed host/route with mapping policy).
2. Select the corresponding **issuer/introspection endpoint** via trusted configuration.
3. Call introspection using the RS credentials appropriate for that issuer/tenant.
4. Check audience for the current route/tenant, scope, and business permissions.
5. Keep caches and audits **separated by issuer + audience + RS caller**.

Do not let `X-Issuer` or `X-Tenant` headers from the Internet arbitrarily select the introspection endpoint without source authentication and corresponding route binding.

### 13.1. Scope and audience in multi-tenant systems

Two tenants can both use `orders.read` while having different resources. **Identical scopes do not make audience or data ownership identical**. The RS must still restrict DB queries by verified tenant/subject.

## 14. Gateway, service mesh, and forwarding tokens downstream

In a microservice architecture:

~~~text
Browser --> API Gateway --> Orders Service --> Payments Service
~~~

A common mistake is forwarding the browser's token as-is from Orders to Payments merely because both trust the same AS.

### 14.1. Token forwarding does not create a new audience

A token issued with `aud=Orders` **should not be accepted by Payments**. If Orders needs to call Payments on behalf of the user or the service itself:

- Request a **separate token with the Payments audience**, using appropriate grants/permissions.
- Or use controlled **token exchange/delegation** if supported by the AS (e.g., RFC 8693).
- Attach minimal scopes and subject/actor per the delegation contract if used.
- Payments checks that the token **is intended for itself**, never trusting merely that the request came through Orders.

**RFC 8693 token exchange does not automatically permit privilege escalation or audience expansion:** the AS must authenticate the caller, check subject token/actor token, consent, grant, and target resource policy.

### 14.2. If the Gateway already authenticated the token, must the backend check?

If the gateway performs introspection and downstream services rely on the gateway's outcome, a protected **trust boundary and identity propagation contract** is required:

- Ensure downstream receives authentication assertions/context only from a trusted gateway, not from client-spoofed headers.
- Bind audience/routes to the right backends; never let the gateway check Orders and automatically pass the token to Payments.
- Enforce mutual authentication between gateway and services, anti-header-injection, and hop-to-hop authorization.
- Agree on who owns revocation, caching, scopes, and business permissions.

Never assume `X-Authenticated-User` or `X-Scopes` headers are trustworthy merely because a gateway appears in the diagram. If backend services accept direct requests from another network, that path must enforce policy as well.

## 15. Audience does not replace Bearer token protection

A right-audience token can still be used by an attacker at that API if it is a leaked **Bearer token**.

| Protection | What does it solve? | What does it not solve? |
| --- | --- | --- |
| **Audience binding** | Blocks using token at RSs outside issued target | Does not stop a thief from using the token at the valid RS |
| **Least-privilege scope** | Limits action groups | Does not replace per-record ACLs |
| **Short TTL** | Limits how long token has value | Does not undo access that happened before expiry |
| **Revocation + introspection** | Lets AS stop accepting token before expiry | Still subject to cache/replication lag |
| **mTLS-bound access token** | Binds token to certificate per RFC 8705 when applied | Does not skip audience/scope |
| **DPoP-bound access token** | Proves key possession per RFC 9449 when applied | Does not itself define authorized target API |

If sender-constrained tokens are used, the RS must verify proof/certificate and binding with the token per standard. Client authentication at the token endpoint and sender-constraining when **using the token** are two separate concerns.

## 16. Introspection caching must be tied to audience

RSs can cache introspection results to reduce latency. However, **results can depend on the RS caller identity** if the AS enforces audience-aware filtering.

### 16.1. Do not use a global cache keyed solely by token

Wrong example:

~~~text
global_cache[token] = {
    "active": true,
    "scope": "orders.read"
}

# Payments API đọc cache được tạo cho Orders API:
use_global_cache(token)  # nguy cơ dùng sai audience nếu không có kiểm tra
~~~

A more appropriate design:

~~~text
cache_key = (
    trusted_issuer_id,
    introspection_caller_id,
    expected_audience_id,
    HMAC_SHA256(local_cache_key, bearer_token)
)
cache_value = validated_introspection_response
~~~

HMAC for the key is a **cache protection choice**, not a mandatory RFC requirement. The goal is avoiding leaking raw Bearer tokens in logs/cache keys and avoiding mixing decisions from different issuers, RSs, or audiences.

### 16.2. TTL and revocation window

Suppose:

~~~text
max_positive_cache_ttl = 20 seconds
clock_margin = 2 seconds

if exp provided:
    ttl = max(0, min(20, exp - now - 2))
else:
    ttl = policy_defined_short_ttl_or_zero
~~~

If the token only has **9 seconds** left until expiry, the max TTL in the example is **7 seconds**. These numbers are **not** values mandated by OAuth.

Principles:

1. Never positively cache past `exp` or past the TTL allowed by RS/AS policy.
2. Never use caches from another audience/issuer/RS.
3. Tokens revoked at the AS may still be accepted during the remaining cache window; define and measure a **revocation SLO**.
4. `active:false` caching, if applied, needs a short TTL to avoid false rejections from replication lag.
5. **Never cache timeouts/5xx as inactive tokens.** Infrastructure failures differ from trusted `active:false` outcomes.
6. When the AS fails, never extend expired caches or infer token validity from prefix/format.

A token with the right audience still does not hold unlimited access: caching token state does not replace ACLs and business state at operation time.

## 17. Errors, availability, and fail closed

| Situation | Classification | Typically appropriate RS behavior |
| --- | --- | --- |
| No bearer token | Missing credential | HTTP 401, Bearer challenge |
| Introspection `active:false` | Token rejected | HTTP 401, `invalid_token` if appropriate |
| `active:true` yet wrong audience | Token not for RS | HTTP 401, `invalid_token` |
| `active:true` yet wrong issuer | Wrong trust domain | Reject token |
| Audience missing while policy requires; no caller-bound guarantee | Fails verification policy | Deny access; log integration error |
| Token accepted yet missing required scope | Missing endpoint permission | HTTP 403, `insufficient_scope` |
| Has scope yet lacks record access permission | Missing business permission | HTTP 403 or 404 per policy |
| AS returns 401 due to wrong RS introspection credential | RS caller config error | Do not assume token invalid; handle infrastructure error |
| AS timeout/5xx and cache no longer valid | Cannot verify | **Fail closed**; possibly HTTP 503 |
| AS timeout, matching issuer/audience cache still within TTL | Has verified state within lifetime | May use per policy, still check ACL |

Example challenge for an invalid token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

Example valid token lacking permission:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.read"
~~~

When the AS is unavailable, the RS must not **fail open** to boost HTTP 200 rates. Bounded timeouts, limited retries, connection pooling, circuit breakers, controlled HA/replication, and monitoring for p95/p99 latency, `active:false` rate, wrong-audience rate, cache hits, and revocation lag are required.

**Never put Bearer tokens, secrets, or sensitive full introspection metadata into logs.** Use request IDs, error codes, and credential-free statistics for investigation.

## 18. Changing audience policies and safe migration

Audience policy is an **inter-service security contract**. Changing an identifier without coordination can cause mass authentication failures or, worse, cause an API to mistakenly accept tokens for another service. When splitting Orders API into two services or renaming an audience identifier:

1. Define the **new audience** in the Resource Registry and corresponding permissions.
2. Update AS/Client Registry so only necessary clients/grants can request the new audience.
3. Deploy RS checking the new audience; if temporary aliases are needed, bound allowed **time/endpoints/tenants**.
4. Issue new tokens with the right audience; never broaden audience on all old tokens just for compatibility.
5. Monitor token lifetimes, introspection, caching, wrong audiences, and revocation lag.
6. Remove old aliases/compatibility paths after the verified transition window.

**Avoid:** changing the RS from `expected_audience=Orders` to accepting `Orders OR Payments OR *` without reviewing permissions. A small config change can allow cross-service tokens across many endpoints.

In architectures with multiple API versions, verify whether **the audience genuinely represents a shared trust boundary**. Two HTTP versions of the same API may share an audience if policies match; two services with different permissions should not share an audience merely due to similar names.

## 19. Case study: Orders, Payments, and Reports

### Context

- AS: `https://auth.example.com/realms/commerce`.
- Orders audience: `https://api.example.com/orders`.
- Payments audience: `https://api.example.com/payments`.
- Reports audience: `https://api.example.com/reports`.
- `shop-web`: Authorization Code + PKCE, requests Orders `orders.read`/`orders.write`.
- `settlement-worker`: Client Credentials, requests Payments `payments.charge`.
- `nightly-report-worker`: Client Credentials, requests Reports `reports.read`.

### Scenario A — Right-audience token

`shop-web` receives opaque token `T1` with `aud=Orders` and `scope=orders.read`. Orders API introspects, gets `active:true`, matching issuer/audience, unexpired. The API also checks user permissions on order 123 before returning data.

### Scenario B — Sending Orders token to Payments

`T1` is sent to Payments API. The AS may return `active:false` to `payments-rs` under an audience-aware policy, **or** return `active:true` with `aud=Orders`. In both cases, Payments API **must reject** the token not intended for it.

### Scenario C — Requesting an unregistered resource

`nightly-report-worker` sends `resource=Payments` and `scope=payments.charge`. The AS authenticates the service successfully, yet policy allows only Reports; the AS **rejects** the request (per RFC 8707 context it may use `invalid_target` for an unauthorized resource, and corresponding scope errors when scope is wrong). **Client authentication does not create permission to access any audience.**

### Scenario D — Orders needs to call Payments

Orders does not forward `T1` intact to Payments and ask Payments to skip audience validation. Instead, Orders uses an AS-permitted grant/token exchange/delegation to obtain a **separate token for Payments**, with only the needed scopes. Payments checks the right-audience token and payment business permissions.

### Scenario E — Token revoked

AS revokes `T1`. Fresh introspection returns `active:false`; Orders API caching the old `active:true` result may temporarily remain valid until TTL. Operations must measure this window and ensure it stays within the approved revocation SLO.

### Scenario F — AS unavailable

Payments API cannot introspect a new token and lacks a valid cache. The API **fails closed**; never use audience prefixes or self-declared `client_id` to bypass verification. Infrastructure error responses must be clear enough for operations without leaking token details.

## 20. Audience policy test matrix

| Test | Input / condition | Expected outcome |
| --- | --- | --- |
| Issue right audience | Permitted client/grant/resource/scope | AS issues token with approved audience |
| Request unregistered audience | Invalid/unauthorized `resource` | AS rejects per contract, possibly `invalid_target` |
| Client Credentials requests unauthorized Payments | Valid credentials, wrong resource | Does not issue Payments token |
| Authorization Code uses different resource from grant | Attempt to switch audience during code exchange | AS denies permissions outside grant/code binding |
| Refresh token requests new API outside grant | Resource/scope exceeds original grant | AS rejects or requires new grant per policy |
| Orders token sent to Orders | `active:true`, Orders aud | Passes audience layer, proceeds to scope/ACL |
| Orders token sent to Payments | `active:true`, Orders aud | Payments rejects |
| Audience-aware AS returns `active:false` for wrong RS | Negative response | RS rejects, never treats HTTP 200 as valid |
| Token active yet missing `aud` | RS requires `aud`, no caller-bound guarantee | RS rejects |
| Token active without `aud` yet AS guarantees caller-bound | Documented and tested policy | Accept only under verified binding |
| `aud` is string | Exact identifier | RS verifies accurately |
| `aud` is array | Contains expected audience | RS exact membership, still checks scope |
| `aud` is object/number/null | Wrong-type metadata | RS does not coerce into valid audience |
| `aud` is URL with matching prefix yet different path | Orders Admin instead of Orders | RS rejects |
| Multi-audience token | Valid Orders + Reports | Each RS checks audience/scope/ACL separately |
| Right aud token yet wrong issuer | Different tenant/trust domain | RS rejects |
| Right aud/iss token yet missing scope | Lacks required scope | RS rejects operation, typically 403 |
| Right aud/scope token yet wrong owner | Lacks ACL | RS rejects at business layer |
| Expired token | `exp` in the past | RS rejects |
| Revoked token | Introspection `active:false` | RS rejects |
| Unauthorized RS introspection caller | Wrong/missing credentials | AS withholds metadata; RS denies access |
| Orders cache read by Payments | Different audience/caller | Prevent sharing decision |
| Expired cache during AS timeout | No fresh verification | Fail closed |
| Context-matched cache within TTL | AS timeout, token before `exp` | May use per policy, continue ACL |
| Gateway receives Orders token and sends to Payments | Wrong downstream audience | Payments rejects forwarded token |
| New token after migration | New audience registered, client permitted | New token works at new RS per policy |
| Expired audience alias | Request uses old audience outside window | Rejects |
| Leaked Bearer token | Attacker uses at valid RS | Audience does not replace token protection; test revocation/monitoring |

The highest-priority tests are **`active:true` with wrong audience**, **missing `aud`**, **cross-audience cache**, **unauthorized resources**, **wrong-RS token forwarding**, and **AS outages**. These are bugs easily missed if testing only whether tokens are active.

## 21. Production audience policy checklist

1. **Identifiers:** Does every Resource Server have a canonical identifier, owner, and clear trust boundary?
2. **Matching:** Is there exact matching or governed aliases, with no unconditional prefix/wildcard rules?
3. **Client Registry:** Is there a list of permitted audiences and scopes per client/grant/tenant?
4. **Issuance:** Does the AS bind audience at issuance rather than copying unchecked `resource` requests?
5. **Default resource:** When `resource` is missing, is a narrow default or rejection policy explicitly defined?
6. **Multi-audience:** Is there review and justification for multi-audience tokens, preferring separate tokens per resource when risk differs?
7. **Consent/refresh:** Are clients prevented from escalating audience/scope beyond the approved grant?
8. **Introspection:** Does the AS authenticate/authorize RS callers and return `aud` or tested audience-aware guarantees?
9. **RS acceptance:** Does the RS verify `active`, issuer, audience, lifetime/sender constraint, and scope before Authentication?
10. **Business authorization:** Does the RS check permissions on specific resources after token checks?
11. **Multi-tenant:** Is issuer/AS selected via trusted context, avoiding fanning tokens out to other ASs?
12. **Downstream:** Are separate tokens / token exchange used instead of forwarding wrong-audience tokens?
13. **Caching:** Do cache keys separate issuer/RS/audience, keep TTL within `exp`, and avoid expired caches?
14. **Revocation:** Is the time measured from AS revocation until all RSs stop accepting the token?
15. **Fail closed:** When AS times out/5xx or metadata fails contract, does the RS avoid granting access?
16. **Credential protection:** Are HTTPS, secret manager, and avoidance of logging raw tokens or sensitive introspection metadata enforced?
17. **Migration:** When changing audience identifiers, are bounded compatibility plans and old/new token tests in place?
18. **Testing:** Are wrong-audience, wrong-issuer, missing-aud, multi-aud, wrong-resource, cross-RS cache, and outage cases covered?

**Conclusion:** *Audience policy* begins at the **Authorization Server** when issuing an opaque access token for an approved resource, continues at **token introspection** when status and metadata are verified, and ends at the **Resource Server** when the token is accepted **solely for the right target API**. A token with `active:true` or matching-looking scopes is **insufficient** if its audience is wrong. Together with minimal scopes, lifetimes, revocation, caching, and failing closed, audience policy preserves access boundaries between APIs and reduces damage from leaked or miscontextualized tokens.

## Standards references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, clients, token issuance, grants, and scopes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token presentation, `invalid_token`, and `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`/`aud` metadata, introspection protection, and caching.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): the `resource` parameter and `invalid_target` error.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange/delegation for downstream resources per policy.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): definitions of `aud` and `iss` claims for comparison with introspection.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): restricting JWT access tokens by issuer/audience.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP sender-constrained tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security best practices.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): how RS integrates introspection and authorities.
