# API Audience

> **Chapter:** Audience  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Understand what **API audience** is, why access tokens must be restricted to the intended receiving **Resource Server**, how the Authorization Server issues audience via OAuth 2.0 mechanisms, and how a Resource Server verifies the audience of an **opaque access token** through introspection. Apply alongside **scope, issuer, expiration, revocation, caching, and fail closed** to prevent tokens from being used at the wrong target in a multi-API system.

## 1. What is API audience?

In OAuth 2.0, **audience** describes the **Resource Server / resource intended to use the access token**. If an access token is issued to call **orders-api**, another API such as **payments-api** must not accept that token merely because the token was issued by the same Authorization Server.

Consider a system:

- **Authorization Server (AS):** https://auth.example.vn
- **OAuth Client:** order-web
- **Resource Server A:** orders-api, providing orders
- **Resource Server B:** payments-api, executing payments

An opaque access token has metadata:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300
}
~~~

This token **was issued for orders-api**, not payments-api. If a Client or an attacker sends the token to payments-api, the RS must reject it. **The token still being active** and **issued by a trusted AS** is still insufficient if the **audience does not match**.

### 1.1. Why is this a separate protection layer?

When a system has multiple APIs, the same token can easily be forwarded or reused at another API. **Audience restricts where a token is permitted to be used**; as a result, a token leaked at one API does not automatically become a valid credential at another API.

For example:

~~~mermaid
flowchart LR
    C["order-web"] -->|"Xin token cho orders-api"| AS["Authorization Server"]
    AS -->|"Opaque access token: aud=orders-api"| C
    C -->|"Bearer token"| O["orders-api"]
    C -.->|"Gửi nhầm / phát lại token"| P["payments-api"]
    O -->|"Introspection + kiểm tra aud"| AS
    P -->|"Introspection + kiểm tra aud"| AS
    O --> OK["Có thể tiếp tục xét scope và quyền"]
    P --> NO["Từ chối vì audience không khớp"]
~~~

A token with the right audience can only **proceed** to scope and resource-permission checks. Audience is not a license to access all data in that API.

### 1.2. Audience is data from a trusted source

With an **opaque access token**, the token string cannot tell the RS its audience on its own. The RS needs metadata **reliably provided by the AS**, such as via **OAuth 2.0 Token Introspection** per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662).

**Do not infer audience from a prefix, length, Base64url, or characters inside an opaque token.** Nor should you trust an **X-Audience** header self-sent by the Client claiming the token is intended for the current API.

## 2. Distinguishing audience from easily confused concepts

| Concept | Answers the question | Example | Not synonymous with |
|---|---|---|---|
| **Issuer (iss)** | Who issued the token? | https://auth.example.vn | Does not tell which API the token is for |
| **Audience (aud)** | Which API / token recipient is intended? | orders-api | Not a user identifier |
| **Client ID (client_id)** | Which OAuth Client requested or was issued the token? | order-web | Not necessarily a Resource Server |
| **Subject (sub)** | Which subject does the token represent? | user-42 | Does not prove the subject has permission on every record |
| **Scope** | Which group of actions does the token allow? | orders:read | Does not replace target API check |
| **Tenant** | Which customer space does the data/authorization belong to? | tenant-a | Does not automatically replace audience |
| **Expiration (exp)** | When does the token expire? | 1893489300 | Does not guarantee the audience matches |
| **Active** | Does the AS currently confirm the token is active? | true | Does not automatically mean usable at every API |
| **Resource indicator** | For which resource is the Client requesting a token? | https://api.example.vn/orders | Input to token issuance request, not yet proof of grant |

### 2.1. Issuer is not audience

Two APIs can share trust in **one issuer** while not accepting each other's tokens:

~~~text
Issuer: https://auth.example.vn

Token A:
  audience = orders-api
  scope    = orders:read

Token B:
  audience = payments-api
  scope    = payments:execute
~~~

Checking the issuer guards the question **“Which AS is trusted?”**. Checking the audience guards the question **“Is this token intended for me?”**. Missing either one can lead to accepting tokens from the wrong source or for the wrong target.

### 2.2. Scope does not replace audience

Suppose a token has scope **orders:read**, but its audience is **analytics-api**. orders-api must not accept that token by default merely because the scope looks appropriate. Scopes can be defined commonly across services, leading to overlapping names or different semantics.

A safe check needs to evaluate **both audience and scope**:

~~~text
expected_audience = orders-api
required_scope    = orders:read

allow_only_if:
  token.active == true
  AND audience_contains("orders-api")
  AND scope_contains("orders:read")
  AND token_not_expired
  AND caller_has_permission_on_requested_order
~~~

### 2.3. Tenant is an additional boundary

A token intended for **orders-api** may still only be permitted to operate on **tenant-a**'s data. Audience identifies the **API receiving the token**, whereas tenant identifies the **data scope / business context**.

Do not treat a token with aud=orders-api as permission to read all tenants. The RS still checks subject, tenant, object permissions, and protects against **BOLA/IDOR**.

## 3. Security issues when audience is not checked

### 3.1. Cross-resource token replay

An attacker obtains a token intended for **orders-api** and tries using it to call **payments-api**.

~~~http
POST /payments/execute HTTP/1.1
Host: payments.example.vn
Authorization: Bearer <OPAQUE_ORDERS_TOKEN>
Content-Type: application/json

{"invoice_id":"inv-123"}
~~~

If payments-api only checks introspection **active=true** without verifying audience, it could treat an order credential as authorization to pay.

**Defense:** AS issues audience-restricted tokens; payments-api requires matching audience evidence before checking scope and transaction permissions. If the audience is wrong, **reject**; do not use scope to compensate.

### 3.2. Confused deputy

A service A authorized to call B might accidentally or intentionally forward a user's access token to service C. If C does not verify audience, a token from one flow can be reused outside the intent of the user or AS.

Audience helps parties determine **where a token is allowed to go**. Yet in fan-out architectures, you still need a design to **exchange/obtain a token for the new audience** instead of forwarding arbitrarily.

### 3.3. Blast radius when a token is leaked

A leaked Bearer token can be used by whoever holds it within its validity window. Audience binding narrows where the token can be used, but **does not prevent replay at the right-audience API itself**.

You also need:

- Reasonably short TTL, revocation, and introspection.
- Least-privilege scopes.
- Token protection across TLS, logs, traces, memory, and storage.
- Sender-constrained tokens via mTLS or DPoP when required by the threat model.
- Object/tenant authorization at the API.

**Audience is one layer of access restriction, not a standalone security measure sufficient to protect the whole system.**

## 4. How should an API audience be named?

An API audience should be identified **stably, uniquely, and unambiguously** within the AS trust domain. Some systems use absolute URIs; others use registered identifiers like **orders-api**. There is no single mandatory audience string across all ASs in OAuth 2.0.

For example:

~~~yaml
registered_resources:
  orders-api:
    canonical_resource_uri: "https://api.example.vn/orders"
    accepted_audience_values:
      - "https://api.example.vn/orders"
  payments-api:
    canonical_resource_uri: "https://api.example.vn/payments"
    accepted_audience_values:
      - "https://api.example.vn/payments"
~~~

**Configuration is illustrative only.** A system may choose **aud=orders-api** instead of a URI, but the AS and RS must **agree on the exact value**.

### 4.1. Desirable properties

1. **Unique:** do not share the same audience across APIs with different security boundaries without clear justification and controls.
2. **Stable:** avoid changing audience per deployment pod, IP, or internal port if they do not reflect resource boundaries.
3. **Governed:** the catalog of audiences and Client grants permitted by the AS must be maintained centrally.
4. **Verifiable exactly:** the RS knows precisely which values are allowed, without guessing based on substrings.
5. **Independent of arbitrary input:** Clients do not unilaterally decide the audience merely by sending a resource string.
6. **Environment-separated when needed:** production, staging, and development do not accidentally share audiences/tokens when trust boundaries are separate.

### 4.2. Must the URI in resource indicator and aud be identical?

**Not in every implementation.** Per [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707), a Client can send the **resource** parameter as a URI identifying the target resource. The AS can use this value to determine the appropriate audience and other constraints when issuing the token.

For example:

~~~text
Client request resource:
  https://api.example.vn/orders

AS internal audience:
  orders-api

Introspection response:
  "aud": ["orders-api"]
~~~

This is an **AS/RS-agreed mapping**, not a mandatory standard rule that every AS converts URIs to short names. Another system might return:

~~~json
{
  "active": true,
  "aud": ["https://api.example.vn/orders"]
}
~~~

**What matters most is a consistent issuance and verification contract**, not choosing a short identifier versus a URI.

### 4.3. Do not match by prefix

A dangerous check:

~~~python
# KHÔNG NÊN: cho phép chuỗi có tiền tố trông giống audience.
if "orders-api" in token_audience_string:
    allow()
~~~

It can accidentally accept **orders-api-admin**, **not-orders-api**, or URIs containing similar path segments.

**Better:** normalize against a **catalog of valid identifiers controlled by AS/RS** and then match the **full value**, without arbitrary substrings or broad regexes.

If multiple aliases are allowed during a migration, each alias must be registered, intentional, tested, and have a deprecation plan.

### 4.4. Do not use HTTP request hostname to infer authorization

A system placing multiple APIs behind the same Gateway may receive:

~~~text
Host: api.example.vn
Path: /orders/...
Path: /payments/...
~~~

If the RS only compares audience to Host, both orders-api and payments-api might be treated as the same target. **Audience should reflect resource boundaries in policy**, not necessarily just the hostname. Host and Forwarded headers can be altered or spoofed if proxies do not protect them.

## 5. How does a Client request an audience in OAuth 2.0?

In core OAuth, access tokens are issued by the AS based on grant and policy. [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707) defines the **resource** parameter for the Client to specify the resource where the token is intended to be used.

Example of a Client requesting an access token for orders:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <REGISTERED_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.vn%2Forders
~~~

The AS must verify:

1. Is the Client allowed to use the **client_credentials** grant?
2. Has the Client authenticated properly as required?
3. Is the proposed resource in the AS's known catalog and permitted for this Client?
4. Is scope **orders:read** within the Client's and target resource's permissions?
5. What audience, lifetime, tenant, and sender constraints does the token require?
6. Are multiple-resource scenarios accepted under policy?

**The resource parameter is a Client request, not a granted permission.** The AS should not grant any resource merely because the Client sent a syntactically valid URL.

### 5.1. Authorization Code + PKCE

In the **authorization code grant**, a Client can propose a resource right in the authorization request when the AS supports Resource Indicators:

~~~http
GET /oauth2/authorize?response_type=code&
    client_id=order-web&
    redirect_uri=https%3A%2F%2Fapp.example.vn%2Fcallback&
    scope=orders%3Aread&
    resource=https%3A%2F%2Fapi.example.vn%2Forders&
    code_challenge=<PKCE_CHALLENGE>&code_challenge_method=S256
Host: auth.example.vn
~~~

The example is wrapped across lines for readability; real request URLs must be encoded properly.

The AS binds authorized resources/scopes to the grant and authorization code. When exchanging the code at the token endpoint, the Client **must not self-upgrade the audience** to payments-api if it was not within the granted scope of the authorization. PKCE protects the code; it **does not turn orders-api access into permission to call another API**.

### 5.2. Client Credentials

In **client_credentials**, the Client requests a token for the application/service's own permissions. The AS can restrict:

~~~text
client_id: reporting-service
grant_type: client_credentials
allowed_resources:
  - https://api.example.vn/orders
allowed_scopes:
  - orders:read:aggregate
~~~

The Client cannot send resource **payments-api** and receive payment permissions when the registry only allows reading reports. Do not assume the token has **sub** as a user ID in every client_credentials grant.

### 5.3. Refresh Token Grant

When using a refresh token, the Client can request a new access token with previously authorized permissions and corresponding restrictions. The AS must not issue an audience or scope exceeding the original grant and current policy.

Some designs allow **narrowing** audience upon re-issuance, but never **expanding** to an unauthorized resource. Every new access token must still have an explicit audience.

### 5.4. When there is no resource parameter

Not every AS or Client uses RFC 8707. The AS may pick a **registered default resource** for the Client or determine the audience based on grant and policy.

However, the default choice must be **safe and specific**:

- A Client only allowed to use orders-api → AS may issue a token solely for orders-api per contract.
- A Client authorized for multiple APIs whose request omits a target → may require the Client to state the resource explicitly.
- Do not automatically issue system-wide audience tokens merely for “compatibility convenience”.

### 5.5. When an unauthorized audience is requested

An RFC 8707 request to an invalid or unacceptable resource may be rejected by the AS with the **invalid_target** error under the extension's conditions. Scope/grant/Client authentication errors must also be returned according to protocol.

Do not silently issue a token for a different audience and let the Client believe the request was accepted intact, unless that mapping/restriction behavior is clearly described in the profile and contract.

## 6. Authorization Server decides audience upon issuance

**The AS is the authority issuing permissions**, while the Client only proposes. An illustrative configuration:

~~~yaml
authorization_server:
  issuer: "https://auth.example.vn"
  access_token_format: "opaque"

  clients:
    order-web:
      grants: ["authorization_code", "refresh_token"]
      allowed_resources: ["orders-api"]
      allowed_scopes: ["orders:read", "orders:write"]
    reporting-service:
      grants: ["client_credentials"]
      allowed_resources: ["orders-api"]
      allowed_scopes: ["orders:read:aggregate"]
    payment-worker:
      grants: ["client_credentials"]
      allowed_resources: ["payments-api"]
      allowed_scopes: ["payments:execute"]

  resources:
    orders-api:
      audience: "orders-api"
      scopes: ["orders:read", "orders:write", "orders:read:aggregate"]
    payments-api:
      audience: "payments-api"
      scopes: ["payments:execute"]
~~~

This is not standard syntax for a specific AS. It illustrates the **Client–grant–resource–scope catalog** that the AS must enforce.

### 6.1. Issuance decisions involve multiple constraints

A conceptual intersection:

~~~text
grantable_resources =
    requested_resources
    ∩ client_registered_resources
    ∩ grant_authorized_resources
    ∩ current_policy_allowed_resources
~~~

For scope permissions:

~~~text
granted_scopes ⊆ client_allowed_scopes
granted_scopes ⊆ resource_allowed_scopes
granted_scopes ⊆ grant_or_subject_authorized_scopes (khi có)
~~~

The sets above only express the **no-privilege-escalation** principle. Implementations must evaluate grant, Client authentication, consent when required, risk policy, tenant, and multi-resource request policies. Not every case is allowed to issue the “intersection” if the request contains a forbidden target; the AS may have to reject the entire request.

### 6.2. Binding audience to token state

An opaque reference token can be stored by the AS as follows:

~~~yaml
token_record:
  lookup_key: "<protected-reference-lookup>"
  issuer: "https://auth.example.vn"
  client_id: "order-web"
  subject: "user-42"
  audiences: ["orders-api"]
  scopes: ["orders:read"]
  issued_at: "2030-01-01T09:00:00Z"
  expires_at: "2030-01-01T09:15:00Z"
  status: "active"
  grant_reference: "<authorized-grant>"
~~~

This is an illustrative schema. When writing a token, the AS must save the **actual granted audience** rather than blindly copying a raw unverified resource string from the request.

**Do not infer audience solely from Client ID**, because a registered Client may be authorized to request tokens for different Resource Servers at different times.

## 7. Audience in the introspection response

With opaque tokens, the RS typically calls the introspection endpoint:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <ORDERS_API_INTROSPECTION_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

The AS returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Per [RFC 7662, section 2.2](https://www.rfc-editor.org/rfc/rfc7662#section-2.2):

- **active** is a required property.
- **aud** is **optional** metadata, describing the intended recipients of the token.
- **aud** can be **a string or an array of strings**, depending on the AS/profile.
- **scope, exp, iss, client_id, sub** may also be provided per contract.
- **token_type_hint** in the request is only a lookup hint, **not** proof that the actual credential is an access token intended for this RS.

### 7.1. Checking audience by exact match

The **orders-api** RS configures:

~~~text
trusted_issuer = https://auth.example.vn
expected_audience = orders-api
~~~

When introspection returns:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

If all other conditions are met, the RS may proceed.

When it returns:

~~~json
{
  "active": true,
  "aud": ["payments-api"],
  "scope": "orders:read"
}
~~~

**orders-api must reject**, even though the scope contains the word orders.

### 7.2. What if aud is absent?

Structurally valid per RFC 7662:

~~~json
{
  "active": true,
  "scope": "orders:read"
}
~~~

The RS must not infer that omitting aud means the token is valid for **all audiences**. There are two clear design options:

**Option A — require aud:** The RS sets policy **audience_required=true**. If introspection lacks a valid aud, reject the token or treat the response as insufficient metadata under the contract.

**Option B — audience guaranteed by AS via caller context:** The AS authenticates **orders-api**, and by policy **only returns active=true if the token is a valid access token for orders-api**. When this guarantee is implemented, tested, and documented, the RS may rely on it if the contract permits, even if the aud field is not disclosed.

**Crucial condition:** The AS must genuinely verify caller identity and restrict context. Simply writing “active=true means right audience” in documentation without enforcing it at the AS is not enough.

### 7.3. AS may avoid disclosing metadata of tokens for other APIs

Suppose payments-api uses its own introspection Client credentials. When it queries a token meant only for orders-api, the AS may **withhold metadata** and handle it per security policy, for example returning:

~~~json
{"active": false}
~~~

Or the endpoint may enforce authorization denial according to the designed access control. The goal is not to turn introspection into an open API for probing status/reading token info of another API or tenant.

**HTTP 200 + active=true** is input for further verification, not automatically an allow decision for the entire request.

### 7.4. Do not treat token_type_hint as audience

~~~text
token_type_hint = access_token
~~~

is not synonymous with:

~~~text
aud = orders-api
~~~

Likewise, **token_type = Bearer** describes how the token is used rather than which API it was issued for. Each field solves a different problem.

## 8. Which flow should the Resource Server follow to check audience?

The checking path at the API should be explicit and testable:

~~~mermaid
flowchart TD
    A["Nhận API request có opaque access token"] --> B{"Token đúng scheme, format, giới hạn đầu vào?"}
    B -->|"Không"| X["401 / từ chối"]
    B -->|"Có"| C["Lấy introspection metadata từ AS tin cậy/cache hợp lệ"]
    C --> D{"Có kết quả tin cậy?"}
    D -->|"Không - lỗi AS/cache"| U["Fail closed; lỗi hạ tầng phù hợp"]
    D -->|"Có"| E{"active = true?"}
    E -->|"Không"| X
    E -->|"Có"| F{"Credential class là access token?"}
    F -->|"Không"| X
    F -->|"Có"| G{"Audience khớp API hiện tại?"}
    G -->|"Không"| X
    G -->|"Có"| H{"Chưa hết hạn và binding hợp lệ?"}
    H -->|"Không"| X
    H -->|"Có"| I{"Scope đủ cho thao tác?"}
    I -->|"Không"| Y["403 insufficient_scope"]
    I -->|"Có"| J{"Quyền trên tenant/bản ghi phù hợp?"}
    J -->|"Không"| Z["403 hoặc 404 theo policy"]
    J -->|"Có"| OK["Cho phép request"]
~~~

Even if a framework reorders certain checks for optimization, **all required security conditions must still be satisfied before granting access**.

### 8.1. Audience matching algorithm

A conceptual algorithm:

~~~python
def parse_audience(metadata):
    aud = metadata.get("aud")
    if isinstance(aud, str):
        return [aud]
    if isinstance(aud, list) and all(isinstance(x, str) for x in aud):
        return aud
    return None

def matches_expected_audience(metadata, expected_audiences):
    audiences = parse_audience(metadata)
    if audiences is None or not audiences:
        return False

    # Exact match với danh mục định danh AS/RS đã thỏa thuận.
    return any(aud in expected_audiences for aud in audiences)
~~~

Notes:

- **expected_audiences** must come from trusted configuration, not from the Client.
- Alias lists, if any, must be controlled; never accept every URL on the same host by default.
- If metadata has the wrong type or an audience array contains an unexpected data type, handle per schema policy; do not coerce every value to a string.
- Never compare against a **Host** value that has not been verified by proxy/RS.
- Never treat an audience from one trusted issuer as proof the token can be used with another issuer.

### 8.2. Complete verification pseudocode at the RS

~~~python
def validate_orders_token(raw_token, now_epoch_seconds):
    if not valid_bearer_input(raw_token):
        return reject(401, "invalid_token")

    context = {
        "issuer": "https://auth.example.vn",
        "expected_audience": "orders-api",
        "policy_version": "orders-v3",
    }

    key = protected_cache_key(raw_token, context)
    metadata = verified_introspection_cache.get_valid(key, now_epoch_seconds)
    cache_miss = metadata is None

    if cache_miss:
        try:
            metadata = trusted_as.introspect(
                token=raw_token,
                authenticate_resource_server=True,
                timeout_ms=300,
            )
        except (TimeoutError, NetworkError, CallerAuthenticationError):
            # AS/caller lỗi, không chứng minh token của Client sai.
            return reject(503, "token_validation_unavailable")

        if not trusted_introspection_schema(metadata):
            return reject(503, "invalid_introspection_response")

    if metadata.get("active") is not True:
        return reject(401, "invalid_token")

    # Bảo đảm token thực sự là OAuth access token theo hợp đồng AS.
    if not verified_access_token_class(metadata):
        return reject(401, "invalid_token")

    if not matches_expected_audience(metadata, {"orders-api"}):
        return reject(401, "invalid_token")

    exp = metadata.get("exp")
    if type(exp) is not int or now_epoch_seconds >= exp:
        return reject(401, "invalid_token")

    if not sender_constraint_satisfied_if_required(metadata):
        return reject(401, "invalid_token")

    scopes = set(metadata.get("scope", "").split())
    if "orders:read" not in scopes:
        return reject(403, "insufficient_scope")

    if cache_miss:
        # Không cache active=true vượt thời hạn hay revocation budget.
        ttl = max(0, min(20, exp - now_epoch_seconds - 2))
        if ttl > 0:
            verified_introspection_cache.put(key, metadata, ttl)

    return authorize_order_record(
        subject=metadata.get("sub"),
        order_id=current_request_order_id(),
    )
~~~

**This is policy pseudocode, not a production OAuth library.** Functions must be implemented using trusted authentication components; issuer context, client authentication for introspection, token class, rate limits, and cache protection must be concretely implemented.

The numbers **300 ms, 20 seconds, 2-second margin** are examples, not mandatory standards. The example chooses a policy where **audience and exp must appear**; RFC 7662 permits these fields to be absent, but an API is entitled to require them or a trusted equivalent guarantee.

### 8.3. Audience checking must be present at the token-receiving boundary

An API Gateway may perform general audience checking and pass principal information down to the backend. If the backend can be called **bypassing the Gateway**, it must verify on its own or only trust context from an authenticated service-to-service connection.

Do not let a Client self-send **X-Verified-Audience: orders-api** to make the backend skip checks; the Gateway must strip/overwrite untrusted headers and protect its connection to the backend.

## 9. Can an audience contain multiple APIs?

A token can be issued with **multiple audiences** when the system and policy allow. However, this **expands the set of APIs that can accept the token**, so risk must be evaluated.

For example:

~~~json
{
  "active": true,
  "aud": ["orders-api", "shipping-api"],
  "scope": "orders:read shipping:status",
  "exp": 1893489300
}
~~~

**At orders-api:** may pass the audience step because orders-api is present.  
**At shipping-api:** may pass the audience step because shipping-api is present.  
**At payments-api:** must reject because payments-api is absent.

### 9.1. When does multi-audience introduce risk?

- A token is leaked at one API and can be replayed at another API also in aud.
- Shared scopes or inconsistent scope semantics across APIs.
- One API has weaker logging, caching, trust, or security policies than another.
- A Client only needs to perform one operation yet receives access to multiple services.
- Token is revoked or permissions change, while APIs cache active=true with inconsistent TTLs.

The **principle of least privilege** generally favors tokens scoped to **one specific resource** when practical, especially when APIs have different security boundaries or sensitivity levels.

### 9.2. Example of two architectural options

**Option A — one multi-audience token:**

~~~text
Client
  └─ token T: aud=[orders-api, shipping-api]
       ├─ gọi orders-api
       └─ gọi shipping-api
~~~

The advantage is reducing the need to request separate tokens. The trade-off is a larger **blast radius** if T is leaked.

**Option B — separate token per API:**

~~~text
Client
  ├─ token T1: aud=[orders-api]    -> orders-api
  └─ token T2: aud=[shipping-api]  -> shipping-api
~~~

The advantage is more tightly bounded audience and easier separation of TTL, scope, and sender-constraint policies. The trade-off is managing multiple tokens and extra token issuance requests.

No single option fits every system; when tokens are multi-audience, every RS must be **designed to accept token sharing** rather than accidentally accepting because they trust the same AS.

## 10. API Gateway, microservices, and audience

### 10.1. Gateway sitting in front of multiple APIs

~~~text
                 +----------------+
Client --------> | API Gateway    |
                 +----------------+
                    |          |
                    v          v
                orders-api  payments-api
~~~

One design is for the Gateway to verify the opaque token and route to services. However, you must answer:

- Is the audience in the token the **public API** or the **Gateway**?
- Is a token with aud=orders-api forwarded by the Gateway to orders-api?
- Is the Gateway treated as an intermediate Resource Server, or does it merely enforce policy for the target Resource Server?
- Can backends be called directly?
- When the Gateway routes /orders to a service, is audience binding determined from **route policy** or merely Client-supplied Host/Path?

**Do not automatically treat an aud=gateway token as valid for every backend.** If the Gateway is designed to accept a shared-audience token, there must be a trusted mechanism ensuring **downstream services receive only permitted permissions and scopes**, without arbitrary privilege expansion.

### 10.2. Service A calling Service B on behalf of a user

For example:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as orders-api
    participant A as Authorization Server
    participant P as payments-api

    C->>O: T_orders (aud=orders-api)
    O->>A: Introspection T_orders
    A-->>O: active=true, aud=orders-api
    O->>O: Xác minh scope và quyền đơn hàng
    O->>A: Xin token phù hợp cho payments-api theo grant/policy
    A-->>O: T_payments (aud=payments-api)
    O->>P: T_payments + yêu cầu được ủy quyền
    P->>A: Introspection T_payments
    A-->>P: active=true, aud=payments-api
    P->>P: Kiểm tra audience, scope và quyền thanh toán
~~~

If orders-api needs to call payments-api, **do not forward T_orders as-is** if the token is only for orders-api. Options depending on architecture:

1. **Client Credentials:** orders-api calls using appropriate service identity/permissions when the action does not need OAuth-delegated user representation.
2. **OAuth Token Exchange** per [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693): in supporting implementations, a service can exchange a token within AS-permitted bounds to obtain a token for another Resource Server.
3. **Separate grant/authorization:** the Client can obtain tokens directly for each authorized resource.
4. **Multi-audience token:** only when AS and APIs explicitly allow it and risks have been assessed.

**Do not treat token exchange as automatically authorized.** The AS must verify the identity of the exchanging party, the incoming token, subject/actor, target resource/audience, and authorized scopes, never granting higher privileges than the grant or policy.

### 10.3. Service-to-service does not mean allowing all audiences

Even traffic inside a microservice network requires authentication, authorization, and audience restriction. If one service is compromised, broad-audience tokens and backends blindly trusting headers make lateral movement attacks easier.

Using internal mTLS can authenticate services, but **a service certificate does not by itself authorize using a user's wrong-audience token**. The two mechanisms protect different boundaries.

## 11. Audience and multi-tenant architectures

One API can serve multiple organizations:

~~~text
orders-api
  ├─ tenant-a
  └─ tenant-b
~~~

An opaque token may have:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "user-42",
  "tenant_id": "tenant-a",
  "exp": 1893489300
}
~~~

**tenant_id** in the example is **extension metadata agreed upon by AS/RS**, not a required field under RFC 7662.

Audience **orders-api** proves the token is for that API; **tenant_id=tenant-a** constrains the data context. If the Client calls:

~~~http
GET /tenants/tenant-b/orders HTTP/1.1
Authorization: Bearer <TENANT_A_TOKEN>
~~~

The API must reject if user-42 is not permitted to access tenant-b. Do not just check aud=orders-api and ignore tenant.

### 11.1. Choosing between shared audience and per-tenant audience

Some systems may define specific audiences:

~~~text
orders-api/tenant-a
orders-api/tenant-b
~~~

Other systems use a shared **orders-api** audience and dynamic tenant/authorization metadata. Both can make sense if AS, RS, and policies are consistent.

- **Per-tenant audience** increases the number of identifiers and configurations.
- **Shared audience** requires the RS to enforce strict independent tenant checks.
- **Do not turn a tenant ID in a URL or self-declared Client header into proof of authorization**.

Do not use audience as the sole mechanism for record, organization, or user role authorization.

### 11.2. Separating issuers and caches

In a multi-issuer or multi-tenant model, the same **orders-api** audience string can appear in different trust domains. The Resource Server must combine **issuer, tenant/context, and audience**.

An introspection cache must never reuse metadata of a token issued by issuer A for issuer B, or of tenant A for tenant B, merely because token or audience strings collide.

## 12. Audience with opaque tokens and JWT access tokens

Audience shares the same security goal across both token representations, but **where the RS obtains evidence differs**.

| Property | Opaque reference token | JWT access token |
|---|---|---|
| **Where aud is stored** | AS state / introspection metadata or equivalent binding | **aud** claim in JWT per profile |
| **RS reads claims itself?** | No | Can read, but only trust after JWT verification |
| **Verification** | Introspection or trusted AS source | Signature, issuer, audience, profile, exp, and other conditions |
| **Early revocation** | AS changes state; RS learns via introspection/cache | Needs suitable revocation strategy, possibly extra status lookup |
| **Anti-wrong-audience mechanism** | RS checks aud or AS guarantees per caller | RS checks verified aud |
| **Common risk** | Active but wrong audience | JWT with valid signature but wrong audience |

Per [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068), JWT Profile for OAuth 2.0 Access Tokens specifies audience requirements and profile-appropriate claims. **A properly signed JWT does not mean it can be used at every Resource Server**.

At the same time, an **ID token JWT** typically has an audience for the **OIDC Client**, not an API. Do not use an ID token in place of an access token simply because it shares the issuer and has an unexpired exp.

### 12.1. Do not infer opaque/JWT from the string alone

An opaque token may contain dots; a JWT may be in a format not accepted by the API. The RS must know the **token validation profile** from trusted configuration. If the API only accepts opaque tokens, do not try decoding a JWT as a fallback branch when introspection fails.

### 12.2. Audience does not replace sender constraints

A Bearer token with the right audience can still be replayed at that same API if leaked. **mTLS-bound access tokens** [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705) and **DPoP** [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449) can bind tokens to the presenter.

When tokens are sender-constrained, the RS checks **both audience and proof of key/certificate possession**, not choosing one over the other.

## 13. Audience and introspection caching

The RS can cache introspection results to reduce network latency to the AS. However, **caching in the wrong context is a dangerous path for tokens to cross audiences**.

### 13.1. Cache key should include verification boundaries

A conceptual key:

~~~text
cache_key =
  HMAC(cache_secret, raw_token)
  + trusted_issuer_id
  + resource_server_audience
  + tenant_context_if_applicable
  + validation_policy_version
~~~

In real implementations, components must be encoded/joined **unambiguously**, not loosely concatenated. Avoid raw bearer tokens in easily logged keys and do not use truncated prefixes.

**Specifically:** if the AS applies introspection policies per RS identity, an **active=true result for orders-api** must not be reused as valid evidence at payments-api. Cache context must correspond to the introspection caller and policy.

### 13.2. Cache TTL must not exceed expiration

When the AS returns exp:

~~~text
remaining = exp - now_epoch_seconds

positive_cache_ttl = max(
    0,
    min(max_ttl_by_resource_policy, remaining - safety_margin)
)
~~~

A token may have the right audience yet just expired. Caching **does not extend a token's life**.

### 13.3. Cache still active after token revocation

If a token is revoked before exp while the RS holds an active=true cache entry, there will be a detection lag. Choose TTL according to **revocation detection targets** and API sensitivity, or add cache invalidation mechanisms.

Audience only limits **where a token can be used**, not **when a token is revoked**. TTL, revocation, and monitoring must work together.

### 13.4. If AS or introspection is unavailable

When the AS times out or returns 5xx:

- Have **still-valid** verified metadata with matching issuer/audience and lifetime, permitted by policy → cache may be used.
- No valid metadata or cache TTL/exp expired → **fail closed**.
- Do not infer audience based on request path, token format, or Client self-assertions to ride out an outage.

**401 from the introspection endpoint** can result from wrong RS credentials; it does not mean the Client's access token has the wrong audience. Categorize the error and alert operations, avoiding endless Client refreshes.

## 14. HTTP errors when audience does not match

For Resource APIs using Bearer tokens, [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750) specifies the error handling framework.

### 14.1. Wrong-audience token

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

A wrong-audience token can be treated by the RS as **unacceptable at this Resource API**. There is no need to reveal the actual audience or Client identity in the response, as doing so could help probe tokens.

### 14.2. Right-audience token lacking scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
~~~

**Insufficient scope** differs from **wrong audience**. A token must be verified as usable at the API before evaluating specific operation permissions.

### 14.3. Infrastructure introspection failure

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/json

{"error":"token_validation_unavailable"}
~~~

If the RS cannot verify due to an AS timeout, it must not conclude the token has the wrong audience or expired; an appropriate temporary error can be returned. **Fail closed** means denying access when evidence is lacking, not necessarily returning 401 in every case.

## 15. Example configuration and policy for orders-api

A Resource Server can be configured as:

~~~yaml
resource_server:
  name: "orders-api"

  token_validation:
    format: "opaque"
    trusted_issuer: "https://auth.example.vn"
    expected_audiences:
      - "orders-api"
    audience_required: true
    require_exp: true

  introspection:
    endpoint: "https://auth.example.vn/oauth2/introspect"
    caller_client_id: "orders-api-introspection-client"
    authentication_method: "client_secret_basic"
    secret_ref: "secret-manager://orders-api/introspection"
    verify_tls_server_identity: true
    timeout_ms: 300

  authorization:
    route_policies:
      "GET /orders/{id}":
        required_scopes: ["orders:read"]
      "POST /orders":
        required_scopes: ["orders:write"]

  cache:
    max_positive_ttl_seconds: 20
    max_negative_ttl_seconds: 3
    include_issuer_audience_policy_in_key: true
~~~

This is an **illustrative schema**, not a direct configuration for a specific framework. Fields **audience_required**, **require_exp**, TTL, and scopes are **internal choices** that need agreement with the AS.

### 15.1. Why configure expected audience at the RS?

The RS knows precisely which resource it protects; it does not need the Client to declare:

~~~text
GET /orders
X-Expected-Audience: orders-api
~~~

Such headers can be forged. **Expected audience must come from trusted configuration and route/service policy**, protected against unauthorized changes.

### 15.2. Managing aliases when renaming an API

If an API is renamed from **orders-v1** to **orders-api**, having the RS accept two audiences may require a transition period:

~~~yaml
expected_audiences:
  - "orders-v1"
  - "orders-api"
~~~

You must bound the transition window, confirm both values genuinely represent the same security boundary, update the AS to issue new tokens, and remove the old alias once old tokens have expired/been revoked.

Do not enable aliases via a prefix rule **orders*** because it will accidentally accept non-equivalent APIs.

## 16. Case study: three APIs and one Client

Suppose:

~~~text
AS:              auth.example.vn

Client:          order-portal
API A:           orders-api
API B:           shipping-api
API C:           payments-api

Quyền Client:
  orders-api    -> orders:read
  shipping-api  -> shipping:status
  payments-api  -> không được phép
~~~

### 16.1. Scenario 1 — Token intended for orders-api

The AS issues:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300
}
~~~

- Calling **GET /orders** on orders-api: passes audience and scope checks, proceeds to data authorization.
- Calling **GET /shipping/status** on shipping-api: rejected due to wrong audience, even with the same issuer.
- Calling **POST /payments/execute** on payments-api: rejected, lacking both audience and payment authorization.

### 16.2. Scenario 2 — Client additionally requests payments-api

The Client sends the payments-api resource even though the registry forbids it.

**Safe outcome:** The AS rejects the request or handles it per policy without expanding audience beyond Client permissions. Do not treat a syntactically valid resource URL as granted authorization.

### 16.3. Scenario 3 — orders-api needs to call shipping-api

orders-api must not forward the opaque token aud=orders-api directly to shipping-api.

**Approach:** request a token intended for shipping-api through an authorized grant/delegation or token exchange when supported by the AS; shipping-api still introspects and checks aud=shipping-api. Never auto-authorize merely because the request arrives over the internal network.

### 16.4. Scenario 4 — Shared cache between two APIs

orders-api cached active=true for an orders-api token. shipping-api reads the same entry without distinguishing audience.

**Design flaw:** cache leaks verification decisions from API A to API B. You must namespace cache by issuer, RS audience, token, and policy, and have the RS verify aud on metadata itself.

### 16.5. Scenario 5 — Right audience but wrong tenant

The token has aud=orders-api and tenant=tenant-a. The Client tries accessing an order belonging to tenant-b.

**Safe outcome:** The Resource API rejects because data/tenant authorization fails, even though token audience and lifetime are valid.

## 17. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| **Checking only active=true** | Tokens from other APIs are accepted | Verify audience or equivalent AS guarantee |
| **Checking only issuer** | Tokens from the same AS work across APIs | Verify exact audience |
| **Treating scope as audience** | Same scope names open access at wrong API | Separate scope/aud checks |
| **Trusting Client-sent resource** | Client chooses unauthorized target API | AS checks resource registry and Client permissions |
| **Matching aud by substring** | orders-api-admin mistakenly accepted | Exact match against normalized identifiers |
| **Using Host as default audience** | Gateway hosts multiple APIs on one hostname | Determine audience via Resource Server/route policy |
| **Accepting absent aud as wildcard** | Any API can accept the token | Require aud or AS caller-bound contract |
| **Keying cache solely by token** | Check result at API A reused at B | Key includes issuer/audience/policy |
| **Using raw token as log key** | Bearer token leakage | Token HMAC, redaction |
| **Passing user tokens downstream arbitrarily** | Wrong-audience tokens at other services | Dedicated token, token exchange, or suitable grant |
| **Overly broad single shared audience** | Increases blast radius when token leaks | Narrow audience by security boundary |
| **Equating tenant with audience** | Cross-tenant access | Enforce tenant and data permissions separately |
| **Trusting Client-created Gateway headers** | Backend protection bypass | Strip/overwrite headers, authenticate Gateway–backend channel |
| **Skipping aud check during AS outage** | Fail open, allowing wrong APIs | Valid cache or temporary denial |
| **Valid JWT signature treated as sufficient** | JWT with wrong aud/typ accepted | Verify profile, issuer, aud, exp |
| **URI-to-alias mapping mismatch** | AS and RS interpret audience differently | Unified registry/mapping and integration tests |

These errors can occur even when opaque tokens are generated with CSPRNG, have short TTLs, and introspection works. **Audience must be enforced properly at the Resource Server boundary**.

## 18. API audience test matrix

| Scenario | Expected outcome |
|---|---|
| Active token, aud=orders-api, calls orders-api | Passes audience check |
| Active token, aud=orders-api, calls payments-api | Rejects |
| Active token, aud is array containing orders-api | Passes audience check per policy |
| Active token, aud is string orders-api | Passes audience check per policy |
| aud absent, RS requires aud | Rejects |
| aud absent, AS guarantees active per caller | Accept only if equivalent contract is enforced |
| aud null, number, or mixed-type array | Rejects malformed metadata |
| aud=orders-api-admin | Does not match orders-api |
| aud=not-orders-api | Does not match orders-api |
| Client requests unregistered resource | AS does not grant that resource |
| Client requests payments-api outside policy | AS rejects or denies unauthorized token |
| Client requests multiple resources forbidden by policy | AS rejects |
| Multi-audience orders-api + shipping-api | Only listed RSs with sufficient permissions may use |
| AS issues token for orders-api, introspected at payments-api | Does not return allow result at payments-api |
| Right audience token lacking scope | Rejects operation |
| Right audience/scope token past exp | Rejects |
| Right audience/scope token with active=false | Rejects |
| Right audience/scope token with wrong tenant | Rejects per tenant policy |
| Right audience/scope token with wrong ownership | Rejects per data authorization |
| Token only has gateway audience, backend called directly | Accept only if architecture/contract truly permits |
| Gateway bypassed | Backend still enforces trust boundary |
| Client spoofs X-Verified-Audience | Not trusted |
| Resource URI differs from registered canonical ID | AS maps per policy; RS checks agreed value |
| Legacy alias during migration | Allowed only during intentional window/identifier set |
| orders-api cache reused at shipping-api | Cache isolates context; RS rejects wrong audience |
| AS timeout, unexpired cache absent | Fail closed, never infer audience from string |
| Token revoked, active cache still within TTL | Detected within revocation lag budget |
| Client Credentials without user subject | Audience still checks right resource |
| Refresh token sent as access token | Rejects due to wrong credential class |
| DPoP-bound token with right audience but wrong proof | Rejects due to sender binding |
| Validly signed JWT with different API aud | Rejects |
| Post-exchange token with aud=payments-api | payments-api verifies scope, exp, class, sender, and permissions |

### 18.1. Exact match test

~~~python
expected = {"orders-api"}

assert matches_expected_audience({"aud": "orders-api"}, expected)
assert matches_expected_audience({"aud": ["orders-api"]}, expected)
assert not matches_expected_audience({"aud": "orders-api-admin"}, expected)
assert not matches_expected_audience({"aud": "not-orders-api"}, expected)
assert not matches_expected_audience({"aud": ["payments-api"]}, expected)
assert not matches_expected_audience({"active": True}, expected)
~~~

This tests only the audience function, **not full token validation**. Integration tests spanning issuance → introspection → Resource API are needed to catch AS and RS interpreting audience differently.

### 18.2. TTL/cache boundary test

When a token has the right audience but exp has passed, a cache hit must not make it valid. When a token is revoked early, the RS must have a TTL/invalidation within the risk target. Right audience is only one condition in the verification chain.

## 19. Design checklist for opaque access token audience

- [ ] Clearly identify **which API/Resource Server** and security boundary an audience represents.
- [ ] Manage the resource/audience catalog at the AS and configure expected audience at the RS.
- [ ] Do not confuse **issuer, Client ID, subject, scope, tenant, and audience**.
- [ ] When using RFC 8707, AS verifies **resource** requested by the Client before issuing.
- [ ] AS never issues audiences outside Client, grant, or organizational policies.
- [ ] Audience is recorded in token state and accurately reflected in introspection or equivalent contract.
- [ ] RS trusts audience metadata only from AS/trusted sources, never from Client-declared headers/bodies.
- [ ] Verify **exact audience**; avoid substrings or untrusted Host headers.
- [ ] If aud is absent, enforce **require aud** policy or verified caller-bound AS guarantee.
- [ ] Do not treat **active=true** as permission to use the token at every API.
- [ ] Do not treat **scope** as enough to replace audience; both must be checked.
- [ ] API still verifies tenant, ownership, and specific data permissions.
- [ ] Prefer per-resource tokens over multi-audience when trust boundaries differ.
- [ ] In microservices fan-out, never forward wrong-audience tokens; use valid grants or token exchange.
- [ ] If Gateway verifies on behalf of services, backends cannot be bypassed or trust forged Client headers.
- [ ] If tokens are sender-constrained, verify mTLS/DPoP proof alongside audience.
- [ ] Cache key includes token digest, issuer, audience, tenant, and policy; TTL never exceeds exp.
- [ ] Early revocation is reflected via introspection/cache invalidation within risk budget.
- [ ] When AS fails and valid verified metadata is missing, **fail closed**.
- [ ] Test wrong-API tokens, missing/wrong-type aud, aliases, multi-audience, cross-tenant, and shared cache.

## 20. Review questions

1. What question does **API audience** answer, and how does it differ from issuer?
2. Why must two APIs trusting the same Authorization Server still check audience?
3. How does **resource** in RFC 8707 differ from **aud** received from introspection?
4. Can a Client unilaterally select payments-api by sending a resource URL in a token request?
5. Does an opaque token let a Resource Server read the audience directly from the token string?
6. Per RFC 7662, is **aud** mandatory in an introspection response?
7. If aud is absent, what conditions must exist for the RS to still verify safely?
8. Why is checking whether **aud contains the substring "orders-api"** dangerous?
9. Are a token with aud=orders-api and scope=orders:read sufficient to view another tenant's orders?
10. Why does multi-audience increase the scope in which a token can be abused?
11. When orders-api needs to call payments-api, why shouldn't it forward an access token intended only for orders-api?
12. How must a Gateway that checks tokens before forwarding to backends protect the trust boundary?
13. Why can an introspection cache shared across APIs cause cross-audience confusion?
14. Does a right audience eliminate the need to check exp, active, scope, and revocation?
15. If AS introspection times out, may the RS infer audience from HTTP Host or token prefix?
16. How do opaque tokens and JWTs differ regarding **aud verification source**?
17. Can audience replace DPoP/mTLS sender constraints?
18. Which tests help detect an API accepting tokens intended for another API?

**Remember:** **Audience restricts which Resource Server is intended to use an access token**. In an opaque token system, the AS must **issue audience according to Client/grant permissions**, while the RS must **verify audience via introspection or an equivalent trusted AS guarantee**. **active=true does not mean the token is valid at every API**; a request is accepted only when **issuer, token class, audience, scope, lifetime, revocation status, sender constraint when present, and data permissions** all match. Across microservices, caching, and multi-tenancy, the audience boundary must be maintained end-to-end.

## Standards references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization Server, Resource Server, grants, scopes, and token issuance rights.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): Client requesting intended resource and AS restricting tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, aud, and opaque token verification metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting Bearer tokens and error responses at the Resource Server.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): controlled token exchange when a different audience is required.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): verifying aud with JWT access tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding tokens with proof of key possession.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens before expiry.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security best practices.
