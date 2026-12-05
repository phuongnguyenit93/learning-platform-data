# Documenting Audiences

In OAuth 2.0, an **access token** should not be interpreted as a license usable on every API. A token issued to call the **Orders API** is not automatically valid at the **Payments API**, even if both APIs trust the same Authorization Server, even if the token has not expired, and even if some scope names overlap. The **audience** attribute helps specify the **Resource Server or resource group intended to receive the token**.

With **opaque access tokens**, the token string is typically a random secret containing no claims for the client or Resource Server to read directly. The Authorization Server (AS) manages metadata, while the Resource Server (RS) typically calls **token introspection** (RFC 7662) to learn whether the token has `active`, `aud`, `scope`, `exp`, and required constraints. **Audience must be defined, issued, and verified under the same contract**; if each component interprets `aud` differently, the system risks accepting tokens at the wrong target (*token redirect*, *cross-resource token reuse*).

The **“Documenting Audiences”** lesson focuses on writing and enforcing the audience contract for an OAuth 2.0 platform using opaque access tokens: what audience is, distinguishing it from resource/scope/client/subject/tenant, naming identifiers, AS configuration, client requests, RS checks, multi-audience handling, caching/revocation, API documentation templates, migration, and testing.

## 1. Which question does audience answer?

**Audience** answers: **“Which Resource Server was this token designed to be accepted by?”**. It does not directly answer:

- **Who is the token's subject?** That is `sub` or principal info per grant.
- **Which application was issued the token?** That is `client_id`.
- **Which actions is the token permitted to perform?** That is `scope` and related policies.
- **Which records/tenants may be affected?** That is the authorization decision on business data.
- **Is the token still active?** That is `active` along with TTL, revocation status, and other validity conditions.

Example token:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

This token can be considered by the **Orders API** if it requires `aud=orders-api`. The **Payments API** must not accept that token merely because both APIs know the Authorization Server or both use HTTPS.

**Audience restricts where a token may be used**; **scope restricts the types of operations**. The two restrictions complement rather than replace each other.

## 2. Audience in OAuth 2.0, RFC 7662, and RFC 8707

Not every OAuth 2.0 implementation uses the same audience format. Standardized rules and product conventions must be distinguished.

| Context | Standard/reference | Meaning |
|---|---|---|
| Core OAuth 2.0 | RFC 6749 | Defines token/grant/scope framework; does not mandate every access token have the same audience field in token responses |
| **Token introspection** | **RFC 7662** | Optional `aud` field, indicating the token's intended audience; value is a string or list of strings |
| **Resource Indicators** | **RFC 8707** | Defines the `resource` request parameter to indicate target resource; AS may use it to determine access token audience |
| JWT access token profile | RFC 9068 | For JWT-profile access tokens, specifies requirements for the `aud` claim and RS verification |
| JSON Web Token | RFC 7519 | Describes the `aud` claim for JWTs; does not mean opaque tokens contain JWT claims themselves |
| Token revocation | RFC 7009 | Enables requesting token revocation; does not replace RS checking the right audience |
| OAuth 2.0 Security BCP | RFC 9700 | Emphasizes scoping tokens by recipient, scope, and preventing cross-context misuse |

### 2.1. `aud` in introspection responses is optional per standard

A valid introspection response may include:

```json
{
  "active": true,
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "client_id": "orders-portal",
  "exp": 1796461800
}
```

Per RFC 7662, `active` is a **required** field, whereas `aud` is **optional** metadata. Therefore, **APIs must have an additional contract** with the AS if API policy mandates audience verification.

If a response returns `active:true` without `aud`, that **does not prove** the token can access every API. An API requiring audience needs to **reject safely**, unless another trusted resource-binding mechanism has been designed and verified.

### 2.2. `resource` is a request input; `aud` is a state output

In RFC 8707, a client can use the `resource` parameter to request a token for a specific Resource Server. For example:

```text
resource = https://api.example.test/orders
```

The AS can select the corresponding audience in token metadata:

```text
introspection.aud = https://api.example.test/orders
```

This is an **illustrative mapping**, not a guarantee that `resource` and `aud` always match byte-for-byte. An AS can use a public resource URI as `resource` yet return an internal audience ID like `orders-api` if the **AS–RS contract explicitly defines and controls it**. What matters is **never letting clients unilaterally decide audience merely by declaring a value**; the AS must verify that client/grant/resource are all permitted.

## 3. Distinguishing audience, resource, scope, client, and issuer

This is a mandatory section of **audience documentation** to prevent confusion when designing APIs.

| Value | Question | Example |
|---|---|---|
| **Issuer (`iss`)** | Which AS issued the token? | `https://auth.example.test` |
| **Client ID (`client_id`)** | Which client received the token? | `orders-portal` |
| **Subject (`sub`)** | Which subject is the token bound to per grant? | `employee-123` |
| **Resource indicator (`resource`)** | Which resource is the client requesting a token to call? | `https://api.example.test/orders` |
| **Audience (`aud`)** | Which Resource Server is permitted to accept the token? | `orders-api` or resource URI |
| **Scope (`scope`)** | What is the token permitted to do within the grant? | `orders:read orders:write` |
| **Tenant/context** | Within which organization/data is permission bounded? | `tenant-A` |
| **Token state** | Is the token still valid for authorization evaluation? | `active:true`, not expired/revoked |

**Unsafe example:** Payment API sees `scope=read` and `client_id=orders-portal` and allows `GET /payments` without checking audience. When a token is issued for Orders API, it could be reused outside its intended purpose. **No scope name automatically replaces identifying the target Resource Server.**

### 3.1. Audience is not synonymous with request hostname

`aud` may be a URI, service identifier, or an agreed namespaced value. For example, a system uses:

```text
audience_id = orders-api
public_base_url = https://api.example.test/orders
internal_service = orders-service.cluster.local
```

These values are **not automatically equivalent**. If an API is called through multiple hostnames, **documentation must specify which audiences are accepted**. Avoid creating automatic rules like “audience matches if string starts with hostname” or “same domain suffix suffices”.

## 4. How should audience identifiers be named?

A good audience must be **stable, unambiguous, specific enough for one trust boundary**, and verifiable via defined matching. Two common approaches:

**Approach A — Resource URI:**

```text
https://api.example.test/orders
https://api.example.test/payments
```

**Approach B — Clearly namespaced service identifier:**

```text
orders-api
payments-api
```

Using URIs fits well when clients use RFC 8707, though URIs also must be registered/configured reliably. Short service identifiers can be more convenient internally if AS and RS share a unified registry. **There is no single mandatory name across all ASs.**

### 4.1. Naming principles

1. **One clear meaning:** `orders-api` must identify the exact set of endpoints/Resource Server agreed upon by owners.
2. **No cross-environment collision when risky:** production and staging can use separate audiences or completely different issuers, depending on architecture; never let staging tokens be accepted in production.
3. **No default wildcards:** `api-*` or `https://api.example.test/*` should never implicitly mean “every API”.
4. **Do not rely on substrings:** `orders-api` differs from `orders-api-admin`, even though one string contains the other.
5. **Do not bind to temporary URLs if the API needs stability:** changing domains/CDNs/gateways can affect contracts when the URI itself is the audience.
6. **Defined ownership and controlled change:** who can create new audiences, who approves resource/audience mappings, who tests the corresponding APIs?

### 4.2. Choosing “one audience per API” vs. API groups?

An audience may identify **one Resource Server** or **a group of resources sharing a trust boundary**. If `Orders API` and `Payments API` have differing data permissions and impacts, designing **separate audiences** usually reduces token misuse risk.

Conversely, if a system runs multiple instances of the **same API** (`orders-api` running on three nodes), those instances can share the **same audience** to accept tokens meant for that logical service.

Do not create a generic “`all-apis`” audience merely to avoid configuration; it weakens token-layer privilege separation. If there is reason to use a group audience, documentation must precisely describe members, scopes, and verification mechanisms.

## 5. How to write an audience contract for an API

Useful audience documentation needs enough detail for three groups — **client developers**, **Authorization Server engineers**, and **Resource Server engineers** — to implement consistently.

### 5.1. Audience documentation template

| Item to publish | Example content for Orders API |
|---|---|
| **Resource Server name** | `Orders API` |
| **Owner** | Team responsible for the orders service |
| **Trusted Issuer** | `https://auth.example.test` |
| **Canonical audience identifier** | `orders-api` |
| **Client resource indicator (if RFC 8707 supported)** | `https://api.example.test/orders` |
| **Resource → aud mapping** | The URI above is mapped by AS to `orders-api` |
| **Environment** | prod; staging uses separate issuer/audience per config |
| **Token type** | Opaque access token, Bearer or sender-constrained per profile |
| **Verification source** | Trusted AS introspection endpoint |
| **Mandatory metadata per API contract** | `active`, `aud`, `scope`, and token expiry per contract |
| **Required scopes per endpoint** | `GET /orders` needs `orders:read`; `POST /orders` needs `orders:write` |
| **Audience policy** | Exact match on element `orders-api`; no arbitrary aliases |
| **Tenant policy** | Tenant data access permissions checked separately |
| **TTL/cache/revocation** | Max positive cache 15 seconds or shorter if `exp` nears |
| **API errors** | 401 wrong-audience token, 403 insufficient scope/permission, 503 unverifiable |
| **Changes/versioning** | Registry update process and time-bounded transition window |

**The values above are documentation examples**, not mandatory OAuth settings. In real products, specify exact URIs, issuers, audience identifiers, and policies confirmed by the service owner.

### 5.2. The “must not be inferred” section in documentation

Documentation should state directly:

- Clients must not use `client_id` as `aud` unless the AS defines such a rule.
- Services must not arbitrarily map a URL into a trusted audience.
- `scope=orders:read` **does not** allow calling Orders API when `aud=payments-api`.
- APIs do not accept tokens missing `aud` merely because `active:true`, unless another approved binding mechanism exists.
- `aud` does not replace checking token expiry, scopes, and business-object permissions.

Publishing these explicit prohibitions helps eliminate “implicit assumptions” when different teams develop at different times.

## 6. Configuring audience on the Authorization Server

When a client requests a token, the AS must check:

1. Is the **client registered** and still active?
2. Is the **grant valid** for the client and subject?
3. Is the **resource permitted** for the client/grant/tenant?
4. Are the **issued scopes** appropriate for the requested resource?
5. **Which audience is actually placed into metadata** of the access token?
6. Are **TTL and sender constraints** commensurate with the resource's risk?

An internal configuration model:

```yaml
resource_registry:
  - resource_uri: https://api.example.test/orders
    audience_id: orders-api
    allowed_scopes:
      - orders:read
      - orders:write
  - resource_uri: https://api.example.test/payments
    audience_id: payments-api
    allowed_scopes:
      - payments:read
      - payments:create
```

This is **illustrative internal configuration YAML**, not a standard OAuth config file or specific Authorization Server product. Values in the registry must be governed and protected; clients have no right to add resources to the registry merely by sending requests.

### 6.1. Opaque access token record with audience

```json
{
  "token_fingerprint": "<server-side-hmac>",
  "issuer": "https://auth.example.test",
  "client_id": "orders-portal",
  "grant_id": "grant-456",
  "subject_id": "employee-123",
  "audiences": ["orders-api"],
  "scope": ["orders:read"],
  "issued_at": 1796461200,
  "expires_at": 1796461800,
  "status": "ACTIVE"
}
```

The metadata above enables the AS to introspect and revoke tokens. **Opaque access tokens are not required to embed `aud` inside the token string**; the data can exist solely at the AS/token store.

The AS should generate tokens using a high-entropy CSPRNG, store an appropriate fingerprint/HMAC instead of the raw token when design permits, and **commit metadata before returning a successful token**. A token with the right audience whose state has not yet been persisted can be unexpectedly rejected by APIs immediately after issuance.

## 7. Client requests audience via resource indicator

RFC 8707 supports the `resource` parameter for a client to specify the **Resource Server intended to use the access token**. The syntax is typically an **absolute URI** accepted by the AS per standard rules and configuration.

### 7.1. Authorization Code + PKCE

Client wants to call Orders API with scope `orders:read`:

```http
GET /authorize?response_type=code&client_id=orders-portal&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders&state=<opaque-state>&code_challenge=<pkce-challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

The AS verifies redirect URI, client, PKCE, grant, consent, and resource. After obtaining the authorization code, the client exchanges the code at the token endpoint with matching parameters. If the AS/contract requires re-declaring resource at the token endpoint, the client must comply, **never silently switching the token's target to a resource outside the grant**.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=orders-portal&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<original-pkce-verifier>&resource=https%3A%2F%2Fapi.example.test%2Forders
```

This is an example of a **public client using PKCE**. Confidential clients must additionally authenticate per their registered method. How the AS processes `resource` at each endpoint must be clearly published in implementation documentation.

### 7.2. Client Credentials

A backend service can request a token for the Orders API using the `client_credentials` grant:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders
```

The AS issues a token only when the client is allowed to use this grant and has permissions for the corresponding resource/scope. **The Client Credentials grant does not inherently represent a human user**; if the API enforces user policies, it must understand the grant's subject semantics.

### 7.3. Token endpoint response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT-opaque-orders-only",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Under OAuth 2.0, a token endpoint response like the above **is not required to include an `aud` field**. The AS can store the audience server-side and disclose it to Resource Servers via introspection.

**Do not infer that a token is for the Orders API merely because the client sent the `resource` parameter.** The token must be the output of AS verification, and the RS must check metadata confirmed by the AS. If the client needs to know which resource a token targets, an appropriate AS contract/metadata mechanism is needed instead of reading the opaque string.

## 8. Resource Server verifies audience via introspection

A Resource Server needs to know **which audience it accepts itself** before processing requests. This is trusted configuration data, never read from client-declared headers/queries.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant O as Orders API
    participant A as Authorization Server
    participant P as Payments API
    C->>O: Authorization: Bearer AT-ORDERS
    O->>A: POST /introspect, token=AT-ORDERS
    A-->>O: active=true, aud=orders-api, scope=orders:read
    O->>O: Kiểm tra aud=orders-api và scope
    O-->>C: Cho phép khi đủ quyền nghiệp vụ
    C->>P: Authorization: Bearer AT-ORDERS
    P->>A: POST /introspect, token=AT-ORDERS
    A-->>P: active=true hoặc active=false theo chính sách công bố
    P->>P: Không có bằng chứng aud=payments-api
    P-->>C: Từ chối token sai audience
```

### 8.1. Introspection request

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-api-introspection-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=AT-opaque-orders-only&token_type_hint=access_token
```

**The credentials in the Basic header belong to the Resource Server** permitted to call introspection. The token in the `token` parameter is the client's bearer access token being checked. The endpoint must be authenticated, protected by TLS, and selected from **trusted AS configuration**, never from a client-supplied URL.

### 8.2. Introspection response

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "token_type": "Bearer",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Authorization flow at the Orders API:

1. Verify the response comes from a **trusted AS** and the JSON parser handles the exact schema.
2. `active` must be boolean `true`.
3. `aud` must contain the **exact configured audience for Orders API**, e.g., `orders-api`.
4. `scope` must contain the endpoint-required permission, e.g., `orders:read`.
5. `exp` and time/subject constraints per contract must be valid.
6. If the token is sender-constrained (DPoP/mTLS), the API verifies the corresponding proof/certificate.
7. Check whether the subject/client is permitted to read the **specific order of the corresponding tenant**.

**Audience should be checked before using token metadata for business authorization.** This lets the API reject tokens not meant for it early and reduces the risk of misusing another Resource Server's identity/scopes.

## 9. Data types and matching rules for `aud`

Per RFC 7662, `aud` can be a **string** or **list of strings**. Thus both shapes must be handled when permitted by the AS contract:

```json
{
  "active": true,
  "aud": "orders-api"
}
```

```json
{
  "active": true,
  "aud": ["orders-api", "reporting-api"]
}
```

This is **not** CSV, nor a space-delimited scope string. `aud` uses **element-by-element matching** against the audience registered by the API.

### 9.1. Exact match, never substring checks

**Wrong:**

```javascript
const aud = "orders-api-admin";
const allowed = aud.includes("orders-api"); // true, nhưng không đúng audience!
```

**Right:**

```javascript
function audienceMatches(aud, expectedAudience) {
  if (typeof expectedAudience !== "string" || !expectedAudience) {
    return false;
  }
  if (typeof aud === "string") {
    return aud === expectedAudience;
  }
  if (Array.isArray(aud) &&
      aud.every(x => typeof x === "string" && x.length > 0)) {
    return aud.includes(expectedAudience);
  }
  return false;
}

audienceMatches("orders-api", "orders-api");                   // true
audienceMatches("orders-api-admin", "orders-api");             // false
audienceMatches(["orders-api", "reporting-api"], "orders-api"); // true
audienceMatches(["payments-api"], "orders-api");               // false
audienceMatches(null, "orders-api");                           // false
```

The example performs only the **audience check** after the token/response is verified from a trusted source. For URI audiences, **canonicalization/comparison methods** should be clearly specified in the contract. Without trusted normalization rules between AS and RS, prefer exact matching against registered strings.

### 9.2. Cases that must not automatically be treated as equivalent

```text
orders-api                  != orders-api-admin
https://api.example.test    != https://api.example.test/orders
https://api.example.test/a  != https://api.example.test/b
orders-api                  != ORDERS-API  (nếu không có contract khác)
```

Do not use `startsWith`, overly broad regexes, uncontrolled wildcards, or simple hostname comparisons in place of audience checks. Never let clients register audience aliases via query parameters.

### 9.3. When `aud` is missing or wrong type

```json
{"active": true, "scope": "orders:read"}
```

An absent `aud` field can still conform to RFC 7662. Yet if the **Orders API has a mandatory audience policy**, it lacks evidence that the token is intended for it, so it **safely rejects** or uses a separately designed and approved binding mechanism.

Values such as `aud:null`, `aud:42`, `aud:["orders-api", 42]`, or a schema-noncompliant object must be rejected if the contract requires `aud` to be a string or list of strings. Do not arbitrarily coerce types into an approximate string.

## 10. Multi-audience tokens: when reasonable and what are the risks?

A token can be issued by the AS for **multiple Resource Servers** under a verified policy. In introspection, `aud` may be a list:

```json
{
  "active": true,
  "aud": ["orders-api", "reporting-api"],
  "scope": "orders:read reports:read",
  "exp": 1796461800
}
```

This does not mean every API in the list is granted **every scope** in the token. Each Resource Server must still check its own audience and relevant scopes, along with data permissions.

### 10.1. Multi-audience risks

- **Reduced isolation:** the same bearer token can be presented across multiple APIs; if one API leaks the token, other APIs in the audience may be impacted.
- **Permission confusion:** an API sees `reports:read` and accidentally applies it to Orders resources without explicit scope mapping.
- **Harder selective revocation:** stopping token acceptance at one audience without breaking state at another requires dedicated design.
- **Different cache contexts:** introspection responses may be restricted by the AS per caller; caches must bind to the exact Resource Server.
- **Token exchange/gateway:** an intermediary forwarding tokens to another API needs explicit delegation/token-exchange rules, never expanding audience on its own.

### 10.2. Prefer narrow audience per least privilege

In many microservice architectures, **each token should target one specific Resource Server**. If a client needs to call two APIs, it can request a token per resource as supported by AS capabilities and policies. Multi-audience should only be used when the AS and RSs **deliberately share a trust boundary** and risks have been assessed.

**RFC 8707 does not guarantee every AS accepts multiple `resource` parameters.** Multi-resource issuance capability, audience limits, and `invalid_target` errors depend on the applied spec and AS policy. Implementation documentation must specify how many resources are supported and how unauthorized requests are handled.

## 11. Audience across grants and token lifecycle changes

### 11.1. Authorization Code + PKCE

The client selects `resource` when initiating the authorization request, and the AS binds the target selection to the grant. When exchanging the authorization code, the client must not use an Orders API code to request a Payments API access token if the grant/AS policy forbids it.

### 11.2. Client Credentials

For a service client `warehouse-sync`, audience binds to the authorized service API. A token with `aud=inventory-api` does not carry permission to call `payments-api`; strong client authentication **does not make audience checks redundant**.

### 11.3. Refresh token

When a client requests a new access token from a refresh token, the AS must check **client, grant, resource, and scope** against policy. A refresh token originally issued to read Orders API **does not become a license to request a token for Payments API** merely because the refresh request includes `resource=.../payments`.

```text
Grant gốc:  orders:read đối với orders-api
Refresh:    xin orders-api + orders:read  -> có thể được phép
Refresh:    xin payments-api + payments:create -> phải kiểm tra/từ chối
```

If the original grant was validly issued for **multiple resources** and the AS supports selecting a resource at refresh time, the AS may issue a narrowed token for a corresponding resource. This rule must appear in the **AS contract and client configuration**, never inferred from an opaque token.

### 11.4. Token exchange / on-behalf-of

A backend receives a token from the frontend for `frontend-api`, and then needs to call `reporting-api`. **Do not automatically forward the bearer token** if `reporting-api` is not in the audience. The system can use **token exchange** (RFC 8693) or an AS-supported delegation mechanism to obtain a new token with the right audience/permissions.

Token exchange must be controlled by the AS across client, subject, actor, scope, and resource; **token exchange does not automatically allow privilege escalation**.

## 12. Audience and Resource Server authorization decisions

An appropriate authorization model:

```text
ALLOW =
    introspection_response_from_trusted_AS
    AND token.active == true
    AND audience_contains(token.aud, this_API.expected_audience)
    AND token_has_required_scope(token.scope, endpoint)
    AND token_within_time_limits(token.exp, policy)
    AND token_meets_sender_binding_if_required
    AND subject_or_client_can_access_business_object
```

**Right audience alone is still insufficient to access an API.** For instance, a token issued for Orders API with `orders:read` does not let a subject view another tenant's orders. The API must reject at the object-level authorization step.

### 12.1. Distinguishing HTTP 401, 403, and 503

| Situation | Classification | Typical API response |
|---|---|---|
| Missing access token | Unauthenticated to the API | HTTP `401` |
| Introspection `active:false` | Invalid/unaccepted token | HTTP `401`; possibly `invalid_token` |
| Active token yet wrong audience | Token not intended for this Resource Server | Reject, typically HTTP `401` |
| Right audience token lacking scope | Authenticated basis, lacking permission | HTTP `403`; possibly `insufficient_scope` |
| Right audience/scope yet lacks object permission | Insufficient business permission | HTTP `403` or `404` per policy |
| Introspection timeout/`5xx`, no valid cache | Unverifiable | Fail closed; typically service error like HTTP `503` |
| Introspection HTTP `401` from AS | RS's introspection credentials failed | RS integration/auth error, **not** proof user token was revoked |

Wrong audience example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Insufficient scope example:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

Error responses must not expose raw tokens or internal details about tenants or allowed client/audience lists. Reporting the `scope` parameter on `insufficient_scope` should weigh information disclosure per the API contract.

## 13. Pseudocode for checking audience at the Resource Server

The following illustrates safe policy, not complete production code. Real code needs TLS verification, timeouts, caller authentication, strict JSON parsing, caching, proof binding, and business permissions.

```text
authorize_order_read(request, order_id):
    token = extract_single_bearer_access_token(request)
    if token is missing_or_malformed:
        return HTTP_401

    verification = introspect_or_reuse_valid_cache(
        token,
        trusted_authorization_server,
        orders_api_introspection_credentials
    )
    if verification.service_or_network_error:
        return HTTP_503
    if verification.introspection_caller_auth_failed:
        audit_internal_configuration_error()
        return HTTP_503
    if verification.http_status != 200 or invalid_json(verification.body):
        return HTTP_503

    metadata = verification.body
    if type(metadata.active) != BOOLEAN:
        return HTTP_503
    if metadata.active == false:
        return HTTP_401

    audience = parse_string_or_string_array(metadata.aud)
    if audience invalid_or_missing:
        return HTTP_401
    if not audience.contains_exact("orders-api"):
        return HTTP_401

    if not valid_expiry_and_token_usage(metadata, trusted_policy):
        return HTTP_401
    if sender_constraint_required(metadata, trusted_policy):
        if not proof_or_certificate_matches_current_request(request, metadata):
            return HTTP_401

    if not scope_set(metadata.scope).contains_exact("orders:read"):
        return HTTP_403_INSUFFICIENT_SCOPE
    if not subject_can_read_order(metadata.sub, order_id):
        return HTTP_403_OR_404_PER_POLICY
    return ALLOW
```

**Do not call `audience.contains_exact` before verifying status/token response from a trusted AS.** Nor should there be a branch like “missing audience so authorize by scope” or “AS timed out so trust token because it looks valid”.

### 13.1. Java example checking audience

The following example performs only the **audience matching step** after JSON has been parsed and data has arrived from a trusted AS:

```java
import java.util.List;
import java.util.Objects;

public final class AudiencePolicy {
    private AudiencePolicy() {}

    public static boolean matches(Object aud, String expected) {
        if (expected == null || expected.isEmpty()) return false;
        if (aud instanceof String) {
            return expected.equals(aud);
        }
        if (aud instanceof List<?>) {
            List<?> values = (List<?>) aud;
            if (values.isEmpty()) return false;
            for (Object value : values) {
                if (!(value instanceof String) || ((String) value).isEmpty()) {
                    return false;
                }
            }
            return values.contains(expected);
        }
        return false;
    }

    public static void main(String[] args) {
        System.out.println(matches("orders-api", "orders-api")); // true
        System.out.println(matches("orders-api-admin", "orders-api")); // false
        System.out.println(matches(
                List.of("orders-api", "reporting-api"), "orders-api")); // true
        System.out.println(matches(List.of("payments-api"), "orders-api")); // false
    }
}
```

`List.of` requires Java 9 or later. In Java 8, lists created with `Arrays.asList` can be used. Audience checking must accompany `active`, issuer, scope, expiry, sender constraint, and object-level authorization checks.

## 14. Introspection caching, revocation, and audience

For opaque access tokens, a Resource Server can cache a positive introspection response to reduce network round trips. **Audience is part of the verification result**, never cached permanently as standalone permission.

### 14.1. Cache TTL and token lifetime

```text
positive_cache_ttl =
    min(configured_policy_ttl, max(0, token_exp - current_time))
```

For example, cache policy is 15 seconds yet `exp` has only 4 seconds left: a positive result should not be used beyond 4 seconds. If the AS does not provide `exp`, a bounded independent TTL is needed or reject under an API contract requiring lifetime.

### 14.2. Preventing cache confusion across Resource Servers

An Authorization Server can limit returned metadata **by introspection caller**. For example, Orders API may see full metadata for its token; Payments API may receive only `{"active":false}` or limited info for the same token.

A Resource Server's cache should bind **token, AS/issuer, audience or RS, and related verification policy**. Do not use a global cache keyed solely by token string and share an Orders API response with Payments API as if permissions were identical.

Consider using an HMAC/fingerprint as the cache key instead of the raw token to reduce credential leakage in logs/monitoring. Protect TTL, eviction, and cache access as security data.

### 14.3. Changing audience after a token is issued

Suppose the AS changes a client configuration from `aud=orders-api` to `aud=payments-api`. **Never assume old tokens automatically changed audience.** Already-issued tokens carry their own metadata; eliminating old tokens requires revocation/grant-state gating, changing trusted versions/epochs, or letting tokens expire per policy.

Upon revocation, fresh introspection may return `active:false`. However, an API caching `active:true` can still accept the old token **during its remaining cache TTL**. A security requirement to “stop accepting Orders tokens within 5 seconds” needs TTLs or invalidation meeting that target.

### 14.4. Fault tolerance

When the AS/introspection is unavailable:

- Never infer audience solely from client ID or opaque token structure.
- Never accept a token never previously checked merely because it has the right character length.
- Only reuse a positive cache entry that is **unexpired and context-matched** if policy permits.
- Without valid verification evidence, **fail closed** and return an appropriate service error.

**Timeout does not equal `active:false`**, and HTTP 200 introspection **does not equal `active:true`**. These two mistakes commonly cause infrastructure outages to be misdiagnosed or systems to grant access without basis.

## 15. Protecting audience against token confusion and SSRF

### 15.1. Token redirect / cross-resource use

If API A and API B check only `active:true` while ignoring audience, A's token can be sent to B and accepted when scope names overlap. Required measures:

- AS binds access tokens to target Resource Servers.
- RS verifies audience matches its configured value.
- Scopes are evaluated **in resource context**.
- Gateways/sidecars do not drop audience checks downstream.

### 15.2. Issuer mix-up and wrong-target introspection endpoints

In multi-Authorization-Server systems, never infer the introspection endpoint from a string inside an opaque token or a client-supplied URL. Doing so risks **sending bearer tokens to untrusted servers**, causing credential leaks or SSRF.

Select the AS and introspection endpoint from **trusted issuer/tenant/route configuration**. If multiple ASs issue tokens with the same short audience ID, the RS must also check the **trusted issuing source**; matching audience does not make two issuers equivalent.

### 15.3. Sender-constrained tokens

Tokens may be bound to keys/certificates via DPoP or mTLS. In that case the Resource Server must check the proof/certificate **on the current request**, not just `aud` and `active`.

An `aud=orders-api` token with an invalid DPoP proof must still be rejected. Audience and sender constraint answer **two distinct questions**: “who is the token for?” and “who proves possession of the key bound to the token?”.

## 16. Changing audiences and documentation versioning

Audience is an **inter-service contract**. Changing identifiers without coordination can cause widespread authentication failures or, worse, cause an API to accept tokens meant for another service by mistake.

### 16.1. Controlled change process

1. **Register the new audience** in the AS registry; identify owner and rationale for change.
2. **Define the resource → audience mapping** for clients and the AS.
3. **Define Resource Server policy**: new audience, cutover timing, and which old values remain accepted and for how long.
4. **Sync clients**: `resource` config, SDKs, documentation, and ability to request new tokens.
5. **Phased rollout**: bounded parallel support if needed, with logs tracking traffic still using the old audience.
6. **Retire old tokens**: use TTL, revocation, or version/epoch if early elimination is needed.
7. **End the transition window**: remove old aliases and broad matching rules after the agreed deadline.
8. **Retest** all APIs/gateways/sidecars and error docs, specifically testing old/new audience tokens across services.

### 16.2. Example migration from service ID to URI

```text
Trước: aud = "orders-api"
Sau:   aud = "https://api.example.test/orders"
```

During the transition period, Orders API can be **explicitly configured** to accept **both values** from the **trusted issuer** for a bounded duration. Do not implement `aud.startsWith("orders")` or accept any URI under a domain, because those rules widen audience beyond intended bounds.

If multi-audience tokens are unnecessary, keep issuing **one audience per token version** and configure the RS to accept both forms briefly. Intentionally issuing tokens containing both old and new audiences also requires risk assessment and must not be enabled automatically.

## 17. Real-world scenario: Orders API, Payments API, and Report API

A system has three Resource Servers:

| API | Published audience | Typical scopes |
|---|---|---|
| Orders API | `orders-api` | `orders:read`, `orders:write` |
| Payments API | `payments-api` | `payments:read`, `payments:create` |
| Reporting API | `reporting-api` | `reports:read` |

Client `operations-portal` has a grant allowing reading Orders but **not** creating payments. AS issues opaque token `AT1` with:

```json
{
  "active": true,
  "client_id": "operations-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

### 17.1. Decision matrix

| Request | Audience step | Scope/permission step | Outcome |
|---|---|---|---|
| `GET /orders/123` with AT1 | Right `orders-api` | Has `orders:read`; subject in right tenant | Allow |
| `POST /orders` with AT1 | Right `orders-api` | Missing `orders:write` | `403 insufficient_scope` when suitable |
| `GET /payments` with AT1 | **Wrong `payments-api`** | Do not treat scope as substitute | Reject token |
| `GET /reports` with AT1 | **Wrong `reporting-api`** | Do not infer permission from `orders:read` | Reject token |
| `GET /orders/999` of another tenant | Right audience | Has scope yet wrong tenant | Reject per object-level policy |
| `GET /orders/123` after revocation | Old metadata had right audience | `active:false` after fresh introspection | Reject token |
| Request during AS timeout, cache TTL expired | No trusted fresh audience/status result | Cannot authorize | Fail closed, service error |

If the client needs to access the Payments API, it must hold a **valid authorization grant and scope for `payments-api`**. Possessing an Orders token or already logging into the same system does not grant payment permissions.

### 17.2. Why does an audience contract produce consistent implementation?

When documentation agrees that `orders-api` is the canonical audience and the mapping `resource=https://api.example.test/orders` is managed by the AS:

- Clients know how to request tokens for the right target.
- AS never issues tokens for ungranted resources.
- Orders API knows the exact value to check.
- Payments API knows to reject Orders tokens.
- Operations teams know what to test when changing domains, scopes, or issuer configs.

**Audience documentation draws responsibility boundaries between systems**, yet is only safe when code and tests faithfully enforce that contract.

## 18. Audience test matrix

| Test case | Input / state | Expectation |
|---|---|---|
| Right audience | `aud="orders-api"` at Orders API | Passes audience step; proceeds to scope/permissions |
| Different audience | `aud="payments-api"` at Orders API | Reject |
| Substring | `aud="orders-api-admin"` at Orders API | Reject, do not use substring |
| Case mismatch | `aud="ORDERS-API"` under contract `orders-api` | Reject unless an alias is specified |
| Fake URI prefix | `aud="https://api.example.test/orders-admin"` | Do not accept as `.../orders` |
| List form | `aud=["orders-api","reporting-api"]` | Accept only at APIs whose audience is in the list, still check scope |
| Empty list | `aud=[]` | Does not prove audience, reject |
| List with wrong types | `aud=["orders-api",123]` | Violates schema/contract, reject |
| Missing `aud` | `active=true`, no audience | Reject per audience-requiring policy, barring trusted substitute binding |
| `active:false` | Response lacks `aud` | Reject immediately |
| Right scope yet wrong aud | `scope=orders:read`, `aud=payments-api` | Reject |
| Right aud yet missing scope | `aud=orders-api`, `scope=orders:read` when endpoint needs write | `403 insufficient_scope` |
| Right audience, wrong tenant | Token of another tenant | Reject per object-level policy |
| Client requests unregistered resource | `resource=https://attacker.test/api` | AS does not issue token for unauthorized resource |
| Refresh switches resource beyond grant | Orders RT requests Payments token | AS rejects per grant/resource policy |
| Multi-issuer colliding audience | Token issued by untrusted issuer | RS rejects |
| Cache from another API | Reusing Orders metadata from shared cache at Payments | Must be blocked by cache isolation/RS check |
| Revoked token | AS `active:false` after revocation | RS rejects after cache TTL/invalidation |
| AS unavailable | Timeout, expired cache | Fail closed, never default audience |
| Old/new migration aliases | Both temporarily allowlisted | Accept during transition window, reject old alias once ended |
| DPoP/mTLS binding | Right aud yet wrong proof/cert | Reject |

Tests must run across **all real access paths**, including API Gateways, sidecars, service meshes, and direct Resource Servers. Never run a test against a single AS instance and conclude the whole system has a consistent audience registry.

## 19. Common misconceptions

**“Having a valid access token lets you call every API protected by the same AS.”** False. Resource Servers must verify the token was issued for the **right audience**.

**“Audience is the same as scope.”** False. Audience restricts the **recipient**; scope restricts **types of operations**. A token with the right scope yet wrong audience is still rejected.

**“Audience is client ID.”** False. Client ID identifies the application; audience identifies the target resource. The two values might happen to match as strings, yet have no default equivalence.

**“Opaque tokens contain no claims so they need no audience.”** False. The AS can still store `aud` in metadata and disclose it via introspection; the RS must enforce the target boundary.

**“Introspection `active:true` suffices to prove the token is for the API.”** False. The AS may confirm the token is active yet the Resource Server needs the right audience; the AS may scope disclosure per caller.

**“RFC 7662 requires every active response to contain `aud`.”** False. `aud` is an optional field in the standard; an API can require it in its own contract.

**“Sending any `resource` to the token endpoint forces the AS to issue a token for that target.”** False. The AS must evaluate client/grant/resource; it can reject `invalid_target` per RFC 8707 context.

**“Using `startsWith` on audience URIs is safe enough.”** False. Two APIs sharing a prefix still have different trust boundaries; match against registered identifiers/contracts.

**“Multi-audience is always better since a client gets multiple APIs in one call.”** Not necessarily. It can broaden bearer token reuse surface and the impact if a token leaks.

**“Changing hostnames or registering an audience alias does not affect old tokens.”** Not automatically. Changing identifiers can cause APIs to reject already-issued tokens; time-bounded migration and testing are required.

**“A cached `active:true` with the right audience eliminates checking revocation.”** False. Tokens can be revoked while cache remains valid; TTL must be bounded or invalidated.

**“Once the Gateway checks audience, all backends are automatically safe.”** Not automatically. You must block gateway bypasses, protect propagated identity context, and preserve trust boundaries per deployment structure.

## 20. Audience documentation and implementation checklist

1. **Identify Resource Servers:** describe precisely each API or group of APIs sharing a trust boundary.
2. **Issuer:** publish which ASs are trusted per audience and environment.
3. **Audience identifier:** canonical value, sensible namespace, owner, and create/change process.
4. **Resource mapping:** if RFC 8707 is supported, document `resource` URIs and mappings to audience metadata.
5. **Client registration:** which clients/grants may request tokens for each resource/audience.
6. **Scope catalog:** which scopes have meaning at which audiences; never use scope in place of audience.
7. **Token issuance:** AS verifies resource, grant, scope, and commits metadata before returning the token.
8. **Introspection:** Resource Server calls AS over TLS with its own credentials; checks `active` and schema-valid metadata.
9. **Audience enforcement:** exact match on string/list elements; reject missing/wrong audience per contract.
10. **Business authorization:** verify scope, tenant, subject, resource ownership, and sender constraints if applicable.
11. **Multi-audience:** support only with active policy and security impact analysis.
12. **Refresh/exchange:** never expand resources or audiences beyond AS-permitted grant rights.
13. **HTTP errors:** distinguish 401 wrong-audience token from 403 missing scope/permission, 503 unverifiable.
14. **Caching:** TTL bounded by `exp` and revocation targets; cache partitioned by Resource Server/issuer.
15. **Revocation:** specify revocation events, cache lag, and how stale tokens are blocked.
16. **Migration:** planned identifier changes, time-bounded temporary aliases, rollback, and cross-service testing.
17. **Negative tests:** wrong-audience tokens, lookalike names, multi-issuer, wrong tenant, cross-API cache, revoked tokens.
18. **Monitoring:** measure audience mismatches, introspection failures, cache hit/miss, and revoke-to-denial lag without logging raw tokens.

## 21. Conclusion

**Audience documentation** is the **contract specifying which Resource Servers are allowed to accept an access token**. With opaque access tokens, the Authorization Server typically keeps audience in metadata, may use `resource` per RFC 8707 upon issuance, and discloses `aud` to Resource Servers via introspection per RFC 7662. **Audience is not scope, client ID, or an inferred hostname.**

A secure design requires **clear audience identifiers, governed mappings, an AS that issues tokens only for valid resources/grants, Resource Servers that match audience accurately, followed by checking `active`, scope, expiry, sender constraints, and data permissions**. Across multiple APIs, issuers, caching, and revocation, these requirements must be recorded in **versioned implementation documentation** and tested on real request paths. That is how you prevent tokens from being reused outside their granted targets and uphold the **least privilege** principle in OAuth 2.0 systems.

**Standards references:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), RFC 7519 (JWT claim `aud`), **RFC 7662 (OAuth 2.0 Token Introspection)**, RFC 8414 (Authorization Server Metadata), **RFC 8707 (Resource Indicators for OAuth 2.0)**, RFC 8693 (OAuth 2.0 Token Exchange), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), RFC 9449 (DPoP), and RFC 9700 (OAuth 2.0 Security Best Current Practice).
