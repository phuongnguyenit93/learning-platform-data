# Issuance Policies

> **Chapter:** Authorization Server  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Understand how the **Authorization Server (AS)** decides **when to issue an opaque access token, to whom, where it can be used, what it can do, and how long it remains valid**. From issuance policies, learners know how to design information for the **Resource Server (RS)** to verify via introspection, controlling scope/audience, lifetime, revocation, caching, and incident handling consistently.

## 1. What is an issuance policy?

In OAuth 2.0, the **Authorization Server** is the component that issues an access token after verifying that an authorization or token request meets permitted conditions. The **Resource Server** uses that issuance outcome to decide whether to allow a request to access a resource.

**Token issuance policy** is the set of rules the AS uses to answer these questions:

1. **Who is requesting the token?** Which OAuth Client, is it authenticated when required, and is it permitted to use this grant?
2. **Who or what does the token represent?** An authorizing user, a Client app acting on its own, or another delegated subject?
3. **Where can the token be used?** Which Resource Server or audience is permitted to accept the token?
4. **What can the token do?** Which scopes are actually granted, and do they match policy and subject permissions?
5. **How long is the token valid?** Lifetime depends on risk level, Client type, grant, and resource type.
6. **How is the token protected?** Unpredictability, storage and transmission methods, and whether the token is sender-constrained?
7. **When does the token lose validity early?** Revocation, session termination, policy changes, or blocking a Client lead to which states?
8. **What does the RS check against?** Which metadata and state can the AS provide via introspection or an equivalent trusted source?

For **opaque access tokens**, the token string is merely a value that the RS must not interpret on its own. Therefore, token issuance policies at the AS and how the AS answers introspection must align: **whatever boundaries a token was issued with, the RS must verify and accept it only within those boundaries**.

**Example:** The **order-web** app is allowed to call **orders-api** to read orders. The AS should not issue a token with scope **payments:execute** or audience **payments-api** merely because the Client also sent those two values in the request. Issuance policy must restrict granted permissions based on verified evidence.

## 2. Distinguishing token issuance from token acceptance

There are two boundaries to protect:

| Step | Primarily responsible component | Decision |
|---|---|---|
| **Issuance** | Authorization Server | Is client/grant valid, which audience and scopes are granted, what lifetime, what security bindings? |
| **Usage** | Resource Server | Is token still active, meant for this RS, sufficient in scope, and authorized for the requested resource? |

The AS cannot know in advance every order a user will access in the future. Conversely, the RS must not self-escalate permissions from token metadata. **Scope and audience restrict the authorization boundary**, while business permissions on individual resources are typically checked by the RS at request time.

Example:

~~~text
AS cấp:
  client_id = order-web
  audience  = orders-api
  scope     = orders:read
  subject   = user-42
  expires   = sau 15 phút

RS nhận GET /orders/ord_123:
  - Xác minh token qua introspection/cache tin cậy
  - Kiểm tra audience = orders-api
  - Kiểm tra scope chứa orders:read
  - Kiểm tra user-42 có quyền đọc ord_123
~~~

Even when a token was issued by the AS following proper procedure, the **Resource API may still have to reject** if the order does not fall within user-42's scope of access. Issuing a token does not replace object-level authorization at the RS.

## 3. Input data for issuance decisions

The AS should build policies from trusted information sources rather than trusting Client-asserted values alone.

| Data | Verification source | Purpose |
|---|---|---|
| **client_id** and Client status | AS Client registry | Determines whether Client is registered, active, and allowed to use the grant |
| **Client authentication method** | AS configuration and auth evidence | Ensures Client authenticates per registered type and policy |
| **grant_type** | Token request, matched against Client config | Determines permitted flow and related subject |
| **Authorization grant/code/refresh token** | AS state and binding checks | Proves right to issue or renew tokens |
| **Subject** | Auth session, authorization grant, or verified identity | Identifies who/what is represented in the token |
| **Consent/authorization** | AS-managed permission state | Identifies which permissions were genuinely approved when needed |
| **Requested scope** | Parameter proposed by Client | Input to constrain, not default granted permissions |
| **Requested resource/audience** | Parameter proposed by Client, RS registry, and policy | Selects target API permitted to accept the token |
| **Risk and policy** | Configuration and trusted security data | Selects TTL, extra conditions, maximum scopes/audiences |
| **Token binding** | mTLS/DPoP evidence when used | Binds access token to sender's key or certificate |

A syntactically valid request is not enough to be accepted. For instance, Client proposes **orders:write** yet is permitted only **orders:read**: the AS can reject or issue only a smaller scope set per policy and protocol. If the granted scope differs from the proposed scope, the response must accurately reflect the actual granted scope.

## 4. Policies by OAuth Client type and grant

A single issuance rule should not apply to every Client. Security context changes depending on a Client's ability to protect secrets and how the grant was obtained.

### 4.1. Authorization Code with PKCE

A web/mobile app using an **authorization code** typically requires the AS to authenticate the user, process authorization, and then issue a token based on a valid authorization code.

Typical checks:

- **Valid client:** `client_id` exists, is active, and is registered to use authorization code.
- **Redirect URI:** request and code exchange comply with registered and verified redirect URI bindings.
- **PKCE:** AS verifies **code_verifier** matches the authorization request's **code_challenge**; enforces code-theft protection policies per current security recommendations.
- **Authorization code:** unexpired, unused, bound to the right Client and required binding info.
- **Subject and consent:** valid authentication state and granted permissions; if consent is needed, permissions must be allowed by the user or organization.
- **Audience and scope:** do not expand outside the authorized boundary.
- **Lifetime:** suited to Client, resource, and sensitivity.

An **authorization code** is a voucher to exchange for tokens; it is not an access token to call Resource APIs. When issuing an access token from a code, the AS must not accept arbitrary scopes or audiences at exchange time if they exceed approved permissions.

### 4.2. Client Credentials

In **client_credentials**, the Client uses its own identity to request an access token, usually for machine-to-machine communication.

~~~text
service-reporting → AS → opaque access token → orders-api
~~~

Here, the token represents **Client/service permissions**, without necessarily having a logged-in user. The AS must:

- Allow only registered Clients to use `client_credentials`, with appropriate Client authentication.
- Limit scopes to **service permissions**, e.g., **orders:read:aggregate**, without fabricating roles of a non-existent user.
- Limit audience, tenant, or datasets the service is permitted to process.
- Set an appropriate TTL; do not issue refresh tokens by default. Clients can usually request new tokens with their own credentials when needed.

Specifically, **do not assume every opaque access token has `sub` as a user ID**. Metadata may carry `client_id` as the appropriate identity; how subject is represented depends on the AS and RS contract.

### 4.3. Refresh Token Grant

When a Client uses a valid **refresh token** to request a new access token, the AS must verify:

1. Refresh token belongs to the right Client, is valid, and is permitted for use.
2. Original grant bindings (scope, resource/audience, subject, and applicable conditions) are preserved.
3. Current Client, authorization, user, or policy status does not forbid re-issuance.
4. Newly issued scope **does not exceed initial permissions**, while obeying grant bindings and current policy.
5. If refresh token rotation or sender-constrained tokens apply, the corresponding mechanism is enforced.

**The new access token is a new token**, with independent value, lifetime, and state. The AS does not "edit the remaining seconds" of an old access token at the Client.

### 4.4. Extended grants and token exchange

Some ASs also support device authorization grants, token exchange, or other extended grants. **Enable only grants explicitly designed and permitted** for each Client.

With token exchange per [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693), the AS must control **who may exchange whose tokens**, target recipients, delegable permissions, and privilege-escalation risks across service call chains. Do not treat a valid input token as an automatic right to issue tokens for any audience.

### 4.5. Illustrative policy table

| Client | Allowed grants | Maximum audience | Maximum scopes | Illustrative access token TTL |
|---|---|---|---|---|
| **order-web** | `authorization_code`, `refresh_token` when issued | **orders-api** | `orders:read`, `orders:write` | 15 minutes |
| **order-mobile** | `authorization_code` with PKCE, `refresh_token` when issued | **orders-api** | `orders:read`, `orders:write` | 10 minutes |
| **reporting-service** | `client_credentials` | **reporting-api**, **orders-api** per policy | `orders:read:aggregate` | 5 minutes |
| **payment-worker** | `client_credentials` | **payments-api** | `payments:execute` | 2 minutes |

These TTLs are **design examples** only, not mandatory OAuth values. Sensitivity, token-binding method, system load, and renewal capability determine actual numbers.

## 5. Audience policy: where is the token allowed to be used?

**Audience** identifies the Resource Server or resource intended to receive the token. An opaque token issued by the AS for **orders-api** should not be accepted by **payments-api** without corresponding permission and audience.

Example of a Client sending a token request via Client Credentials, using the **resource** parameter per Resource Indicators in [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707):

~~~http
POST /oauth/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <registered-client-credentials>

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.vn%2Forders
~~~

The AS must determine whether this resource URI belongs to the permitted set, which RS it maps to, and whether the Client has permission to request tokens for use at that RS. Specifically:

- **Do not trust arbitrary resource parameters:** verify against the registered RS/audience catalog and policy.
- **Do not grant audiences beyond authorized requests:** if a Client is allowed only `orders-api`, reject requests for `payments-api`.
- **Do not multiply audiences for "convenient reuse across places":** multi-audience tokens widen exposure scope and leak risk.
- **If the Client omits `resource`:** choose a **safe, registered** default audience or require the Client to specify; do not implicitly issue system-wide tokens.
- **In inter-service calls:** consider separate-audience tokens, client credentials, or token exchange by design, rather than reusing wrong-target tokens.

An illustrative diagram:

~~~mermaid
flowchart LR
    C["Client xin token cho orders-api"] --> A["Authorization Server"]
    A --> P{"Audience được phép?"}
    P -->|"Có"| T["Opaque token: aud = orders-api"]
    P -->|"Không"| X["Từ chối yêu cầu"]
    T --> O["orders-api: có thể xác minh"]
    T -.-> Y["payments-api: phải từ chối vì sai audience"]
~~~

Not every introspection response returns the **aud** field. Under RFC 7662, this is optional metadata. If an RS needs audience to protect APIs, the AS and RS must **agree on a trusted mechanism**: e.g., AS consistently returns `aud` or marks `active` only for an authenticated RS when the token targets that RS. Lacking both `aud` and equivalent binding, the RS must not allow the token on its own.

## 6. Scope policy: what is the token allowed to do?

**Scope** is how OAuth permissions are bounded by action type or access domain. The AS must grant scopes based on set intersection or an equivalent restriction among:

- **Client-proposed scopes.**
- **Client's registered scopes and permitted grant usage.**
- **Scopes authorized or grantable by the subject**, when applicable.
- **Scopes accepted by the target RS/audience.**
- **Organizational policy scopes and current risk constraints.**

A conceptual model:

~~~text
granted_scopes ⊆ requested_scopes
granted_scopes ⊆ client_allowed_scopes
granted_scopes ⊆ resource_allowed_scopes
granted_scopes ⊆ authorized_subject_scopes  (nếu grant dựa trên người dùng)
~~~

In some flows, a system may have agreed default scopes when a request omits `scope`. Those default scopes **must still remain within permitted bounds and be disclosed properly per protocol**; never use defaults to over-grant permissions.

### 6.1. Example of avoiding privilege escalation

Suppose:

~~~text
Client order-web được phép tối đa:
  orders:read
  orders:write

Người dùng đã phê duyệt:
  orders:read

Client yêu cầu:
  orders:read orders:write payments:execute
~~~

The AS must not grant **orders:write** beyond user authorization or **payments:execute** beyond Client/RS permissions. Depending on policy, the AS may reject the entire request or grant only a valid subset such as **orders:read**. If the actually granted scope differs from what the Client proposed, the response must inform the Client of the granted scope per applicable OAuth rules.

### 6.2. Scope is not permission on every record

If the AS grants **orders:read**, the RS still must check whether **user-42** or a service Client is allowed to view **order-123**. The AS should not copy millions of order IDs into tokens. Dynamic permissions tied to specific resources should be checked at the RS or by a trusted policy service when handling requests.

In multi-tenant systems, issuance policy can record **permitted tenants** in token state. Even so, the RS must still bind data queries and permissions to the current tenant, avoiding trusting only a tenant ID sent by the Client in the URL/body.

### 6.3. Avoid overly broad and unrelated scopes

Do not issue tokens with **admin**, **all**, or **\*** permissions merely because the system is moving fast. Scopes should have clear names applying least privilege; the AS must not grant undeclared scopes; the RS must not check scopes with error-prone substring matching.

For example, **orders:read:any** does not automatically equal **orders:read** unless the system defines an explicit inheritance policy. The AS and RS must share the same interpretation of scopes.

## 7. Lifetime policy: how long does a token live?

### 7.1. Expiration timestamps must be managed at the AS

An opaque access token typically has server-side state containing issuance and expiration timestamps:

~~~json
{
  "issued_at": "2030-01-01T09:00:00Z",
  "expires_at": "2030-01-01T09:15:00Z",
  "status": "active"
}
~~~

This is an illustrative internal record, **not** a mandatory OAuth schema. The AS must use a trusted clock source, apply consistent expiration determination, and never let the Client extend TTL itself.

The token endpoint response may include:

~~~json
{
  "access_token": "Tr8p4GqV2nY6mX0sH9k3",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

**expires_in = 900** means the AS informs the Client that the token has roughly a 900-second lifetime upon issuance, unless invalidated early. The Client can use this to request a new token before expiry; the Resource Server must still trust AS state via introspection, not Client-asserted values.

### 7.2. Setting TTL by risk level and operability

Influencing factors:

| Factor | Design question |
|---|---|
| **API sensitivity** | What consequences could a leaked token cause? |
| **Consumer type** | Public Client, backend confidential Client, or hard-to-protect device? |
| **Grant and identity** | User-delegated or machine-to-machine? |
| **Token protection** | Plain Bearer or sender-constrained token? |
| **Audience/scope** | Narrow or very broad token permissions? |
| **Revocation and caching** | How quickly must the RS learn a token was invalidated? |
| **Re-issuance capability** | Can the Client obtain new tokens safely and reliably? |
| **SLOs and network** | Will short tokens overload the AS with frequent re-issuances? |

**Short-lived tokens** reduce the abuse window if compromised, yet can increase re-issuance frequency. **Long-lived tokens** save Clients from frequent re-requests, yet extend exposure when tokens leak or permissions change. No single TTL suits all systems.

For example, a system might choose **5-minute** tokens for sensitive payment operations and **15 minutes** for reading orders, provided Clients and AS infrastructure can handle the load. These are illustrative choices to measure, not standard-mandated values.

### 7.3. Clocks and timestamps

**exp** in an introspection response, if present, is usually a **NumericDate** in Unix epoch seconds. Example:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

An expiration-checking system can apply the policy **now >= exp → token expired**. Clock synchronization and controlled skew tolerance must be factored in; do not use huge margins that extend tokens beyond issuance intent.

If introspection does not return **exp**, the RS must have an equivalent trust policy for **active** and cache duration. Never assume a token lives forever because `exp` is absent.

## 8. Issuing opaque token values securely

### 8.1. Token values must be unpredictable

For opaque reference tokens, the value representing access permissions must be hard enough to guess that attackers cannot deduce it from time, user IDs, or sequence numbers.

**Use a cryptographically secure random number generator (CSPRNG)** and entropy suited to risk, typically considering at least ~**128 bits** for random reference tokens; many systems pick **256 bits** for higher safety margin. Unpredictability comes from actual entropy, not because a string "looks long".

For example, a 256-bit random token represented in unpadded Base64url typically has **43 characters**. However, there is no requirement that **every opaque token be 43 characters long**; format and representation are decided by the AS.

**Do not** use:

- Incrementing IDs like **token-1001**, **token-1002**.
- Concatenated user IDs or timestamps.
- Strings generated by non-cryptographic RNGs.
- Values easily derived from prior access tokens.
- Repeated identical token values across multiple records without intentional control.

### 8.2. A token is a bearer credential, not a harmless identifier

An opaque token may lack readable claims, yet under the **Bearer** model anyone holding a valid token can try calling APIs within its scope. Therefore:

- Do not put access tokens in URLs or write them verbatim into logs.
- Transmit tokens over TLS between Client and RS, as well as when RS calls introspection at AS.
- Avoid putting tokens into telemetry, error reports, or unprotected traces.
- Protect token endpoint outputs from unintended caching; set appropriate cache headers when returning tokens.
- Rate-limit and monitor token endpoints, introspection, token-probing behaviors, and signs of abuse.

### 8.3. Where to store token state

An AS using reference tokens may store a record:

~~~yaml
token_record:
  token_lookup_key: "<protected-lookup-value>"
  client_id: "order-web"
  subject: "user-42"
  issuer: "https://auth.example.vn"
  audiences: ["orders-api"]
  scopes: ["orders:read"]
  issued_at: "2030-01-01T09:00:00Z"
  expires_at: "2030-01-01T09:15:00Z"
  status: "active"
  grant_id: "<authorization-grant-reference>"
  policy_version: "orders-2027-01"
~~~

This is an illustrative schema, not an RFC-prescribed storage format. In practice, one can **store a hashed or HMAC lookup key of the token** instead of keeping raw bearer tokens in the database; the choice depends on threat model, lookup method, and datastore design. With high-entropy reference tokens, hashing or HMAC reduces exposure of actual bearer values if the datastore is read unauthorizedly.

With multiple AS nodes, recording tokens, state, and lookup indexes must be sufficiently consistent so **a token returned to the Client can be introspected** immediately per contract. Avoid returning a successful access token before its state record is durably persisted or ready at the introspection endpoint.

## 9. Issuance policy and the introspection contract

The **introspection endpoint** per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) helps the RS obtain information needed to decide whether to accept a token. For opaque tokens, this is a central component of the architecture.

An illustrative request from **orders-api**:

~~~http
POST /introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=Tr8p4GqV2nY6mX0sH9k3&token_type_hint=access_token
~~~

The AS may respond:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "iss": "https://auth.example.vn",
  "iat": 1893455100,
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

Under RFC 7662, **active** is the required field in an introspection response; **scope, client_id, sub, aud, iss, iat, exp**, and other fields depend on context and are not always present.

**A good issuance policy must answer what the RS will verify against.** If the RS needs scope and audience to protect endpoints, the AS must ensure the introspection contract or equivalent binding is sufficiently trustworthy.

### 9.1. Do not return metadata to anyone with the introspection URL

The AS must verify **whether the Resource Server is permitted to introspect the token and receive which details**. Introspection must not be a public API letting strangers submit tokens to read subjects, permissions, or status.

Controls:

1. **Authenticate RS** via client authentication, mTLS, or AS-supported method.
2. **Authorize RS** by audience, tenant, and metadata scope needed by the RS.
3. **Return minimal data** sufficient for access control decisions.
4. **Rate-limit, audit safely**, and detect bulk token probing.
5. **Do not disclose specific reasons when a token is inactive** if that creates a sensitive oracle.

Example when a token is no longer valid or not confirmed active in the query context:

~~~json
{
  "active": false
}
~~~

**active = false** can appear because the token expired, was revoked, is invalid, unrecognized, or other reasons. The RS should not infer specific causes if the AS does not publish them under contract.

### 9.2. Consistency between issuance and introspection

When the AS issues a token with audience **orders-api**, introspection must help **orders-api** verify that exact boundary. If **payments-api** is not authorized to introspect that token, the AS can withhold metadata or return an inactive status per policy. If the AS returns full metadata to multiple RSs, every RS must independently verify audience.

**Never treat `active = true` as "usable at any API".** Active status is only one condition; audience, scope, lifetime, and business permissions must still be enforced.

## 10. How do revocation and permission changes affect issued tokens?

Issuance policy does not end when returning a token to the Client. The AS must define **how tokens lose validity** and how changes reach the RS.

Events that may require invalidating tokens early:

- Owner withdraws consent or user logs out in cases defined by policy.
- Client is suspended, secret compromised, or Client permissions narrowed.
- User permissions removed or account disabled.
- Session or grant tied to the token is terminated.
- Token leak or anomalous usage detected.
- Security action, e.g., invalidating all access tokens belonging to an affected grant.

**Do not claim every logout event automatically revokes every access token in every deployment.** That depends on session/grant management design and AS revocation mechanisms. Policy must specify which events change which token states.

### 10.1. Revocation differs from expiration

- **Expiration:** AS determines the token is no longer valid after **expires_at**.
- **Revocation:** AS transitions the token to inactive **before** `expires_at` per permitted rules.
- **Reducing scope or changing policy:** AS may revoke and require new token issuance, or apply dynamic permission sources; never silently keep permitting old rights if policy changed.

[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009) specifies the OAuth 2.0 token revocation endpoint, yet each AS must still design how invalidation propagates into introspection and caches.

### 10.2. Caching can delay revocation effectiveness

Suppose:

~~~text
10:00:00  RS introspect token, nhận active = true.
10:00:00  RS cache kết quả 30 giây.
10:00:05  AS thu hồi token do phát hiện lộ token.
10:00:10  RS vẫn có cache active = true còn hạn.
10:00:30  Cache hết hạn; introspection tiếp theo trả active = false.
~~~

The RS can accept the token for the remainder of the cache TTL if policy allows. Therefore, the AS and RS must agree on a **revocation latency budget**, maximum cache duration, and active cache-eviction mechanisms if needed.

A rule for **active = true** results when introspection returns `exp`:

~~~text
effective_cache_ttl = min(
    resource_server_policy_ttl,
    remaining_time_until_exp
)
~~~

Subtract an appropriate clock-skew safety margin; **never cache valid status past the token's expiration**. If `exp` is absent, AS/RS must agree on a TTL and validity-assurance model per policy.

## 11. Sender-constrained token policies

**Opaque tokens do not prevent replay by themselves.** A bearer access token can be used by anyone who obtains it within its validity window. For high-risk systems, the AS can issue **sender-constrained access tokens**.

Two representative mechanisms:

- **mTLS certificate-bound access tokens** per [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705): access token is bound to the Client's certificate. The RS must verify matching certificate evidence when the token is used.
- **DPoP** per [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449): token is bound to a public key and requests include proof of key possession per protocol requirements. The RS checks the DPoP proof, method/URI, freshness, and token binding.

The AS can publish binding metadata, e.g., **cnf**, via an appropriate introspection contract. **Simply putting `cnf` in data without requiring the RS to check sender proof is insufficient to prevent replay.**

Policy must define which Clients are permitted or required to use mTLS/DPoP, which RSs are capable of verifying, and what happens when proof is invalid.

## 12. Issuance policies and fault tolerance

### 12.1. When issuance conditions cannot be verified

If the Client cannot be authenticated, the authorization code is invalid, the refresh token is unverified, the policy store is unavailable, or consent state is untrustworthy, the AS should **not issue a token** until sufficient evidence exists. This is the **fail-closed** principle of the token issuance path.

Never fall back to "maximum default permissions" when the policy system fails. Fallbacks are acceptable only if those permissions are **proven safe** and documented in policy; verification errors must never become issuance grants.

### 12.2. Preventing duplicate token issuance and distributed failures

A distributed AS must handle:

- **Single-use grants/codes:** nodes must coordinate so the same code cannot be exchanged for multiple tokens against policy.
- **Refresh token rotation:** write old/new states consistently, detect reuse per policy, and avoid race conditions.
- **Token record:** persist successfully before returning the token, or have transactional guarantees so RS verification works right after a successful response.
- **Policy decisions:** apply consistent policy versions so two nodes do not yield conflicting permissions.
- **Replicas and caches:** define required consistency so introspection does not return `active = false` right after the AS just issued a valid token.
- **Mid-flight failures:** if the Client times out after the AS processed a token request, the Client may not know the outcome; single-use grants need controlled recovery/response mechanisms per protocol, without accepting unconditional replays.

### 12.3. Rate limiting and monitoring

The token endpoint must defend against Client credential guessing, authorization code/refresh token probing, and mass issuance. Quotas can be enforced by Client, tenant, IP/risk, and appropriate operational policies.

Monitor:

- **Successful/failed token issuances** by grant and Client.
- **Rates of `invalid_client`, `invalid_grant`, `invalid_scope`**, and unauthorized resource requests.
- **p95/p99 token endpoint latency**, infrastructure errors, and policy store bottlenecks.
- **Active token counts**, TTL/scope/audience distributions, and unusual spikes.
- **Time from token issuance until introspection can verify it**.
- **Time from revocation until all RSs reject**, accounting for caching.
- **Security events** related to refresh token rotation and binding proofs.

Do not log access tokens, refresh tokens, or Client secrets. When correlating events, use internal token IDs or secure derived identifiers along with protected request IDs.

## 13. Example issuance policy configuration

An illustrative configuration for an orders and payments system:

~~~yaml
authorization_server:
  issuer: "https://auth.example.vn"
  access_token_format: "opaque"
  opaque_token_entropy_bits: 256

  clients:
    order-web:
      type: "public"
      allowed_grants: ["authorization_code", "refresh_token"]
      pkce_required: true
      allowed_resources: ["orders-api"]
      allowed_scopes: ["orders:read", "orders:write"]
      access_token_ttl_seconds: 900

    reporting-service:
      type: "confidential"
      allowed_grants: ["client_credentials"]
      client_authentication: "private_key_jwt"
      allowed_resources: ["orders-api"]
      allowed_scopes: ["orders:read:aggregate"]
      access_token_ttl_seconds: 300

    payment-worker:
      type: "confidential"
      allowed_grants: ["client_credentials"]
      client_authentication: "mtls"
      allowed_resources: ["payments-api"]
      allowed_scopes: ["payments:execute"]
      access_token_ttl_seconds: 120

  resource_servers:
    orders-api:
      audiences: ["orders-api"]
      scopes: ["orders:read", "orders:write", "orders:read:aggregate"]
    payments-api:
      audiences: ["payments-api"]
      scopes: ["payments:execute"]

  introspection:
    require_resource_server_authentication: true
    minimize_response_metadata: true
    enforce_resource_server_authorization: true

  revocation:
    active_state_store_required: true
    rs_cache_revocation_slo_seconds: 30
~~~

**This is not a standard framework configuration**. Values for Client type, grant, authentication, and scope merely describe a hypothetical policy and must be validated against real ASs and flows.

Several notes:

1. **Public Clients** cannot keep Client secrets as securely as backend confidential Clients; use appropriate bindings such as PKCE in authorization code and safe refresh policies.
2. **Confidential Clients** must authenticate via an AS-supported and registered method.
3. **allowed_resources/allowed_scopes** are **maximum limits**, not a promise the AS will grant all those permissions on every request.
4. **rs_cache_revocation_slo_seconds** is an operational target requiring coordinated RS cache configuration and actual latency measurement; the AS cannot guarantee it with a single config line.
5. **access_token_ttl_seconds** per Client is an example. Real deployments may apply policies by **grant + resource + scope + risk + binding**, not solely per Client.

## 14. Issuance decision flow in pseudocode

The code below illustrates verification principles when issuing opaque tokens; function names are chosen for clarity, **not a runnable OAuth library**.

~~~python
def issue_opaque_access_token(token_request, security_context, now):
    # 1. Nhận diện Client từ cấu hình và phương thức bảo vệ hợp lệ.
    client = validate_registered_client(token_request, security_context)
    if client is None or not client.active:
        return oauth_error("invalid_client")

    # 2. Grant bắt buộc thuộc danh sách cho phép của Client.
    grant_type = token_request.grant_type
    if grant_type not in client.allowed_grants:
        return oauth_error("unauthorized_client")

    # 3. Xác minh grant theo loại tương ứng.
    # Ví dụ authorization code + PKCE, client_credentials, refresh token.
    grant = validate_grant_and_subject(
        grant_type, token_request, client, security_context, now
    )
    if grant is None:
        return oauth_error("invalid_grant")

    # 4. Kiểm tra resource/audience trong registry và policy Client/grant.
    requested_resource = token_request.resource
    audience = select_authorized_audience(
        requested_resource=requested_resource,
        client=client,
        grant=grant,
        policy=current_issuance_policy(),
    )
    if audience is None:
        return oauth_error("invalid_target")  # Nếu hỗ trợ RFC 8707.

    # 5. Scope thực cấp phải nằm trong các ràng buộc đã được chứng minh.
    requested_scopes = parse_scope_request(token_request.scope)
    granted_scopes = compute_granted_scopes(
        requested_scopes=requested_scopes,
        client=client,
        grant=grant,
        audience=audience,
        policy=current_issuance_policy(),
    )
    if not scope_decision_is_allowed(granted_scopes):
        return oauth_error("invalid_scope")

    # 6. Thời hạn và token binding dựa theo policy đã xác minh.
    ttl = calculate_ttl_seconds(
        client=client,
        grant=grant,
        audience=audience,
        scopes=granted_scopes,
        risk_context=security_context,
    )
    if ttl <= 0:
        return oauth_error("invalid_grant")

    binding = verified_sender_constraint_if_required(
        client, grant, security_context
    )
    if sender_constraint_required(client) and binding is None:
        return oauth_error("invalid_grant")

    # 7. Sinh opaque token khó đoán bằng CSPRNG.
    raw_token = cryptographically_secure_random_token(entropy_bits=256)
    lookup_key = protect_token_for_lookup(raw_token)

    # 8. Lưu trạng thái atomically trước khi trả token ra ngoài.
    record = {
        "lookup_key": lookup_key,
        "client_id": client.id,
        "subject": grant.subject_if_any,
        "issuer": trusted_issuer(),
        "audience": audience,
        "scopes": granted_scopes,
        "issued_at": now,
        "expires_at": now + ttl,
        "status": "active",
        "grant_reference": grant.reference,
        "sender_constraint": binding,
        "policy_version": current_policy_version(),
    }
    persist_token_record_atomically(record)

    # 9. Trả đúng metadata được cấp; không log raw_token.
    return oauth_success(
        access_token=raw_token,
        token_type="Bearer",  # Giả định token không yêu cầu loại khác.
        expires_in=ttl,
        scope=format_scopes(granted_scopes),
        cache_control="no-store",
        pragma="no-cache",
    )
~~~

**What the pseudocode simplifies:**

- Handling each grant involves different protocol requirements. Do not implement OAuth using this snippet alone.
- **invalid_target** belongs to the resource indicators mechanism when supported; other OAuth errors must follow standards and the corresponding AS contract.
- Some grants may lack a user subject; do not fabricate user IDs.
- Issuing sender-constrained access tokens requires concrete coordination with mTLS or DPoP and verification at the RS; it cannot be completed merely by attaching metadata.
- Refresh token rotation, consent management, transaction storage, and anti-replay are not fully shown in the example.
- **token_type = Bearer** illustrates common usage. Sender-constraining a token does not remove the duty to verify the corresponding proof; some profiles prescribe specific token presentation methods that must be followed.

## 15. End-to-end flow of issuing and using an opaque token

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant P as Issuance Policy
    participant S as Token State Store
    participant R as Resource Server

    C->>A: Token request + grant + scope/resource
    A->>P: Xác thực Client, grant, subject, policy
    alt Không đáp ứng chính sách
        P-->>A: Từ chối và mã lỗi OAuth
        A-->>C: OAuth error
    else Hợp lệ
        P-->>A: Audience, scope, TTL, binding
        A->>A: Sinh token ngẫu nhiên bằng CSPRNG
        A->>S: Lưu trạng thái và lookup key
        S-->>A: Đã lưu thành công
        A-->>C: access_token + token_type + expires_in
        C->>R: API request + opaque access token
        R->>A: Introspection nếu cache miss
        A->>S: Đọc trạng thái token
        S-->>A: Active/expired/revoked + metadata
        A-->>R: active và metadata tối thiểu
        R->>R: Kiểm tra audience, scope, hạn, quyền dữ liệu
        R-->>C: Cho phép hoặc từ chối
    end
~~~

This flow highlights two **separate** decisions: the AS decides **issuance** with bounded permissions; the RS decides **acceptance within the specific request context**.

The introspection path may be cached or placed behind a Gateway. Even when a cache returns verified metadata, the RS still must check expiration and policies on each request. For sensitive operations, fresh state verification may be required rather than keeping long caches.

## 16. Practical scenarios: three issuance requests to the same AS

The system comprises **order-web**, **reporting-service**, **orders-api**, and **payments-api**. The AS configures policies as follows:

- **order-web**: authorization code + PKCE, `orders-api` only, max scopes `orders:read`/`orders:write`, requires user permissions.
- **reporting-service**: `client_credentials`, `orders-api` only, `orders:read:aggregate` scope only.
- **payment-worker**: `client_credentials`, `payments-api` only, `payments:execute` scope only.

### Scenario A — `order-web` requests extra payment permission

The Client sends scope **orders:read payments:execute**, with resource targeting **payments-api**.

**Correct outcome:** the AS rejects or grants only the portion matching policy and authorized context; in this configuration, because audience `payments-api` is disallowed, the request to issue a token for `payments-api` must be rejected. Never "issue anyway" just because the Client holds a valid authorization code.

### Scenario B — `reporting-service` requests an aggregate-read token

The Client validly authenticates with the AS, requesting audience `orders-api` and scope `orders:read:aggregate`.

**Correct outcome:** the AS can issue an opaque access token with `client_id` `reporting-service`, corresponding scope/audience, and TTL per policy. No need to fabricate a fake user subject. At the RS, the API returns only aggregated data within permitted boundaries.

### Scenario C — token compromised before expiration

The AS issued an `orders-api` token; later the system detects token compromise and marks it **revoked**.

**Correct outcome:** introspection after state has been updated must reflect the token is no longer active per policy. However, an RS caching `active: true` may not notice immediately. The architecture must measure and limit post-revocation acceptance windows with suitable TTLs/invalidation.

### Scenario D — policy store experiences an outage

A Client requests a new access token, yet the AS cannot determine permitted scopes or audiences because the policy store is unavailable.

**Correct outcome:** do not issue tokens with guessed permissions or broad default permissions. The AS returns errors per protocol and appropriate infrastructure status; the operations team handles the policy store outage. Never loosen permissions to bypass errors.

## 17. Issuance policy test matrix

| Test scenario | Expected result |
|---|---|
| Unregistered Client | Reject, do not issue token |
| Confidential Client has wrong credentials | Reject with appropriate Client authentication error |
| Grant not permitted for Client | Reject |
| Authorization code wrong, expired, or already used | Reject; do not issue new token |
| PKCE verifier mismatch | Reject |
| Refresh token revoked or belongs to another Client | Reject |
| Refresh request asks for scope exceeding initial grant | Do not grant excess permissions; reject or apply appropriate policy |
| Resource/audience non-existent or disallowed for Client | Reject |
| Client permitted `orders:read`, requests `orders:write` | Do not grant beyond Client permissions |
| User consented only to `orders:read`, requests `orders:write` too | Do not exceed authorized scope |
| Client Credentials with no user login | Issue per service identity/permissions when valid, do not fabricate user subject |
| Issue token with 900s TTL | Record expiration and `expires_in` match |
| Random token lookup-key collision (extremely rare) | Regenerate or handle conflict safely; do not overwrite another record |
| Token returned to Client, introspected immediately | RS can verify per consistency contract |
| Token expired | Introspection does not recognize token as active per policy |
| Token revoked early | New introspection does not recognize token as active |
| RS not authorized to introspect token | Do not return sensitive metadata to that RS |
| Policy store or token store fails | Do not issue tokens when lacking evidence/unable to persist durably |
| Multiple concurrent refresh requests | Do not break refresh token rotation or reuse tokens outside policy |
| Sender-constrained token, wrong proof/binding | Do not issue token per binding requirement or reject upon use |
| Token issued for `orders-api` used at `payments-api` | RS rejects by audience |
| Valid token yet missing record-level permission | RS rejects per data policy |

Tests involving state, caches, replicas, and multiple AS nodes must be tested under realistic latency and load models, not just unit tests of a single validation function.

## 18. Checklist for putting issuance policies into production

- [ ] Clear Client registry: Client type, authentication method, grants, redirect URIs, and status.
- [ ] Grants and permissions verified from trusted sources, including PKCE and code/refresh token bindings as applicable.
- [ ] Allowed audiences/resources managed; do not issue tokens usable across all APIs by default.
- [ ] Scopes restricted by Client, grant, resource, and subject permissions; do not expand permissions from Client input.
- [ ] Access token TTL chosen by risk, Client type, and re-issuance capability; explicit bounds defined.
- [ ] Opaque reference tokens generated with CSPRNG, strong entropy, and collision handling.
- [ ] Token state record persisted safely and consistently before returning successful issuance response.
- [ ] Never log raw access tokens, refresh tokens, or Client secrets; transport channels protected by TLS.
- [ ] Token binding policy (mTLS/DPoP) defined if required, synchronized with verification at RS.
- [ ] Introspection allowed only for authenticated and authorized RSs; returns minimal metadata aligned with issuance policy.
- [ ] Expiration, revocation, and permission-change mechanisms defined; RS has appropriate cache TTL.
- [ ] Fail closed if Client/grant/policy evidence is missing or issuance state cannot be persisted.
- [ ] Token endpoint has rate limiting and monitors issuance errors, latency, replay, and refresh token rotation.
- [ ] Tests cover excessive scope/audience, different grants, concurrency, and multi-node failures.
- [ ] Each Resource API checks active, audience, scope, lifetime, and data permissions; never authorizes from token shape alone.

## 19. Review questions

1. Why is a valid authorization code **not** enough to issue arbitrary scopes or audiences?
2. When issuing an opaque access token, what minimum information must the AS know about the Client, grant, scope, and RS?
3. Explain the difference between **requested scope** and **granted scope**.
4. Why should **client_credentials** not implicitly have a user subject?
5. What risk does audience reduce when multiple Resource APIs trust the same AS?
6. Why can a token with **expires_in = 900** still be rejected before 900 seconds?
7. For opaque reference tokens, why is a CSPRNG needed and why is using a timestamp alone unsafe?
8. What is the role of introspection in turning an issuance decision into a verification decision at the RS?
9. The AS revoked a token yet the RS still caches `active: true`: who must coordinate to reduce detection delay?
10. When the policy store is unavailable, why must the AS not issue a broad-permission token to maintain availability?
11. Using mTLS/DPoP at token issuance must be paired with what check at the Resource Server?
12. Why do AS-granted scopes still not replace permission checks on individual resources?

**Takeaway:** The **Authorization Server's** issuance policy determines the **subject, Client, audience, scope, lifetime, state, and protection mechanism** of each opaque access token. The opaque string itself does not express those permissions to the Resource Server; the state store and introspection must supply trustworthy evidence. Secure architecture requires the AS to **issue only proven permissions** and the RS to **accept only permissions appropriate to the API, operation, and resource at usage time**.

## Standard references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Clients, Authorization Server, grants, access tokens, scope, and `expires_in`.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): binding authorization codes with PKCE.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying token status via introspection and metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): invalidating tokens before expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): selecting resources/audiences in token requests.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): issuing tokens based on existing tokens with corresponding authorization bindings.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): Client authentication and certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding tokens with proof of key possession.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): using Bearer-type access tokens at the RS.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security recommendations regarding Clients, grants, and tokens.
