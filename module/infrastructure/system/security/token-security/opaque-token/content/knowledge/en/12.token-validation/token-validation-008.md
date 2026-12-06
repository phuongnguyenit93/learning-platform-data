# Checking Token Type

> **Chapter:** Token validation  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Goal:** Distinguish **credential class**, **OAuth token type**, **token presentation scheme**, and **token format**; understand how a Resource Server (RS) rejects tokens of the wrong purpose or wrong protection mechanism when using **opaque access tokens** and **introspection**. Combine token type checks with **active** status, scope, audience, expiration, revocation, caching, and fault tolerance.

## 1. Why must token type be checked?

A Resource API receives a request:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer U6xQ2aV8pL4mN9rT3yD7
~~~

Just by looking at the string **U6xQ2aV8pL4mN9rT3yD7**, the API cannot tell whether it is:

- An **access token** issued by the AS to call Resource APIs.
- A **refresh token** meant only for the token endpoint to obtain a new access token.
- An **ID token** intended to convey authentication information to an OAuth/OIDC Client.
- A single-use **authorization code** exchanged for tokens.
- A random string fabricated by an attacker.

Many credentials in these categories **can all be opaque strings**, so "looking valid", having the same length, or appearing after the word **Bearer** does not prove it is an access token.

If a Resource Server checks only metadata like **active=true** and allows the API call, it risks **token substitution / token confusion**: a credential valid for another purpose gets used in an unauthorized context.

**Principle:** A Resource API must accept only the **right access token class**, using a **permitted presentation mechanism**, confirmed by a trusted AS and satisfying audience, scope, timing, and resource permission policies. A token from one step must never substitute for a token of another step.

## 2. Three different meanings of "token type"

The phrase **token type** is easily confused because it appears at multiple layers. When validating, identify which layer is being discussed.

| Concept | Question | Examples | Authoritative info source |
|---|---|---|---|
| **Credential class / purpose** | What is this value used for? | access token, refresh token, ID token, authorization code | AS, token state, security contract |
| **OAuth token type / presentation scheme** | With which mechanism does the Client present the token? | Bearer, DPoP | Token endpoint response, RS profile and policy |
| **Format / representation** | Does the token string contain self-describing claims or not? | opaque reference token, JWT access token | Contract between AS and RS |
| **Sender binding** | Who is permitted to present the token? | unbound Bearer, mTLS-bound, DPoP-bound | AS and cryptographic proof at RS |
| **Role in flow** | At which endpoint does the token belong? | access token at Resource API; refresh token at token endpoint | Grant and endpoint definitions |

For example, a value may be an **opaque access token** with **token_type = Bearer**, yet **bound to an mTLS certificate**. Thus, the word **Bearer** alone does not guarantee the token has no sender constraint in every system.

Another example is a **DPoP-bound opaque access token**: the access token string can still be opaque; the usage mechanism has token type **DPoP** and requires proof of key possession when calling the Resource API. **DPoP does not mean JWT access token**: the DPoP proof is a signed JWT, whereas the access token itself can remain an opaque string.

### 2.1. Classification by purpose

| Credential | Where used? | Does the Resource API accept it as an access token? |
|---|---|---|
| **Access token** | Resource Server with matching audience/scope | **Possibly**, after verifying all conditions |
| **Refresh token** | Token endpoint to obtain new tokens | **No** |
| **ID token** | OIDC Client to receive authentication info | **No**, unless the system has an explicitly defined independent mechanism; never equate ID tokens with OAuth access tokens |
| **Authorization code** | Token endpoint in authorization_code grant | **No** |
| **Client assertion** | Endpoints requiring Client authentication | **No** |
| **DPoP proof JWT** | Accompanies request to prove key possession | **No** replacing access token |
| **Introspection caller credential** | Protects RS permission to call introspection endpoint | **No** replacing Client's access token |

**Critical bug:** a refresh token may still be "active" in the AS store, yet it **must never** become a credential to call APIs. Checking active status and checking the **right purpose** are two different things.

### 2.2. Classification by format

**Opaque** refers to the property of **not being self-interpretable on the RS side**, while **JWT** refers to a claim-based format verifiable by the RS when trusted configuration and keys exist.

A JWT can serve as an **access token** or an **ID token**. Hence, "this is a JWT" **does not** prove it is an OAuth access token for the Resource API.

Likewise, an opaque token can be used for access or refresh. Hence, "this is an opaque token" **does not** prove it is permitted at the Resource API.

### 2.3. Classification by presentation mechanism

In OAuth 2.0, a successful token endpoint response contains **token_type**, for example:

~~~json
{
  "access_token": "e8Q5mR2uT7cY4zL0pK9s",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

**token_type** instructs how to use the access token. In the example, the Client presents the token via the **Authorization: Bearer** header when calling the Resource API.

The OAuth **token_type** value is compared **case-insensitively** per RFC 6749, section 7.1. This does not alter the requirement to check the right type and usage mechanism; for example, **Bearer** and **bearer** represent the same token type, whereas **DPoP** is a different token type.

The **token_type** value is not a standard field for distinguishing **access_token** from **refresh_token**. To distinguish purpose, the RS needs another guarantee from the AS or dedicated trusted metadata.

## 3. Fields and locations that must not be confused

| Location | Field or header | Actual meaning |
|---|---|---|
| Token endpoint response | **access_token** | Token value issued for calling RS |
| Token endpoint response | **token_type** | How to present the access token, e.g., Bearer or DPoP |
| Token endpoint response | **refresh_token** | Credential to obtain new tokens, not an access token |
| Resource API request | **Authorization: Bearer ...** | Client is using the Bearer HTTP authentication scheme |
| Resource API request | **Authorization: DPoP ...** | Client is using the DPoP authorization scheme per profile |
| Introspection request body | **token** | Value whose validity needs checking |
| Introspection request body | **token_type_hint** | **Hint** of token type for AS lookup |
| Introspection response | **token_type** | **Optional** metadata, OAuth 2.0 token type |
| Introspection response | **active** | Conclusion that token is active in context, **required** per RFC 7662 |
| JWT header | **typ** | JWT object type per profile; trustworthy only after full JWT verification |
| AS extension metadata | **token_use** / **token_class** | May represent access/refresh yet **not a required field in RFC 7662** |

This table explains why an RS cannot merely look at similar field names and swap them interchangeably.

**Example:** **token_type_hint=access_token** in an introspection request **has no value as a signed assertion** that the queried token is an access token. It is only a lookup optimization, not a security check.

## 4. token_type_hint: a hint, not proof

[RFC 7662, section 2.1](https://www.rfc-editor.org/rfc/rfc7662#section-2.1) defines the optional **token_type_hint** parameter. A typical request looks like:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RESOURCE_SERVER_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=opaque-value-here&token_type_hint=access_token
~~~

Here:

- **token** is the actual value being looked up.
- **token_type_hint** is a hint helping the AS choose which store or token type to check first.
- The AS **must not treat the hint as proof permitting token use at the RS**.
- The introspection caller must still be authenticated/authorized by the AS per policy.
- Hint values are typically registered like **access_token** or **refresh_token**, not equivalent to **Bearer** in token responses.

Under RFC 7662 rules, if the AS cannot locate the token under the given hint, the AS **must extend the search** to all token types it supports. Thus, a token of another type can still be found even if the initial hint was **access_token**.

### 4.1. Token substitution scenario

Suppose a Client accidentally or intentionally sends a **refresh token** in the header:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <REFRESH_TOKEN>
~~~

The RS introspects with:

~~~text
token=<REFRESH_TOKEN>
token_type_hint=access_token
~~~

If the AS extends its search, it may find the **refresh token** and determine it is still active for refresh purposes. **An active=true result if returned does not automatically turn a refresh token into an access token.**

If the RS merely does:

~~~text
if response.active == true:
    allow_api_request()
~~~

it creates an opportunity to use a **wrong-purpose credential** to call the API. This is a token-type control failure.

### 4.2. Protective measures

A secure design must have a **credential class guarantee** from the AS or verification contract:

1. The AS stores **token purpose/class** in the token record.
2. The AS can **confirm active for an RS only when it is an access token** within the registered context, or provide trusted metadata about the token class.
3. The RS enforces a policy **accepting only access tokens**, never trusting token_type_hint.
4. If the AS supports an extension like **token_use = access_token**, the RS checks the field per configured contract and verifies response origin.
5. If the RS lacks a reliable way to distinguish, **never blindly allow** a token solely because active=true.

**Not every AS has to use a token_use field.** That is only one example of extension metadata. One can use an AS introspection policy guaranteeing classification by caller/resource, separate endpoints, partitioned token stores, or another mechanism **that genuinely prevents wrong-purpose tokens from being accepted**.

## 5. What does token_type in an introspection response mean?

According to [RFC 7662, section 2.2](https://www.rfc-editor.org/rfc/rfc7662#section-2.2), an introspection response may contain the **token_type** field. This is an **optional** field describing the token type per the OAuth 2.0 token type concept.

Example:

~~~json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "order-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

Here **token_type=Bearer** indicates the token type/usage per contract, yet is insufficient alone to prove:

- That this is definitely an **access token** rather than another credential.
- That the token is unrevoked without checking **active**.
- That the token was issued for **orders-api**; audience must still be checked.
- That the token has sufficient **orders:read**; scope must still be checked.
- That the token belongs to the right user/tenant for the requested order.
- That the token has no sender constraint; check profile and binding metadata if applicable.

### 5.1. When token_type is absent

Example:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

This response **does not violate RFC 7662 merely by omitting token_type**. Accepting the token depends on the RS–AS contract:

- **If the API requires token_type to be present:** reject or treat the response as violating policy.
- **If the AS guarantees all access tokens for this API use Bearer and only access tokens are deemed active for the caller:** rely on that trusted guarantee, without inferring type from the string.
- **If the RS supports multiple presentation mechanisms:** require a rule identifying the right type and sender binding; never default to Bearer when metadata is ambiguous.
- **If lacking a way to verify token purpose:** do not authorize based on active=true alone.

Because the field is optional per standard, **never write code treating token_type as always present** without an explicit error policy.

### 5.2. When token_type contradicts the request

Suppose the Client presents:

~~~http
Authorization: Bearer <opaque-token>
~~~

Yet introspection returns:

~~~json
{
  "active": true,
  "token_type": "DPoP",
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

If the AS uses token_type to represent a DPoP-bound access token per profile, the **RS must not downgrade to Bearer**. It must verify the DPoP mechanism, proof of key possession, and binding metadata per policy. For a Bearer-only request, rejecting is the safe behavior under this profile.

Similarly, if the RS only supports Bearer while the response requires another unsupported token type, **never accept an unknown type** and skip specialized checks.

### 5.3. Never turn arbitrary values into policy

Clients must not be able to add metadata like:

~~~http
X-Token-Type: access_token
X-Trusted-Token: true
~~~

and cause the RS to skip verification. Client-supplied headers are untrusted data. Checking token type must rely on **AS/RS configuration and origin-verified responses**, never on Client declarations.

## 6. Bearer: the right scheme is not enough to authenticate a token

In common OAuth 2.0 usage, the token endpoint may return:

~~~json
{
  "access_token": "c8K1wM5sP9yX2eF7rQ3n",
  "token_type": "Bearer",
  "expires_in": 600
}
~~~

Client sends:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer c8K1wM5sP9yX2eF7rQ3n
~~~

According to [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750), a Bearer token lets the bearer use it within its granted scope. However, the **Bearer scheme does not authenticate the content following it**.

The RS must keep separate:

1. **Parsing:** accept only one Authorization credential under the configured scheme; enforce length/character limits.
2. **Validation:** verify the token comes from the right AS source, is the access token class, active, unexpired, right audience, and right scope.
3. **Domain authorization:** whether the user/service has permission to access the specific resource.

### 6.1. If the Client sends Basic instead of Bearer

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Basic <SOME_CREDENTIAL>
~~~

A Resource API requiring Bearer must not treat Basic credentials as an access token. It can return **401 Unauthorized** with an appropriate Bearer challenge. Allow only schemes the Resource API actually implements and configures.

### 6.2. If the Client sends the token in the URL

~~~http
GET /orders/123?access_token=c8K1wM5sP9yX2eF7rQ3n HTTP/1.1
~~~

Even though URI query usage is described in RFC 6750 for special cases, **avoid using it** because tokens can leak via browser history, proxy access logs, referrers, and telemetry. Prefer a proper **Authorization header** and reject delivery methods disallowed by the API.

### 6.3. Do not accept multiple conflicting token sources

If a request simultaneously contains **Authorization: Bearer A** and token B in body/query, the RS must not choose arbitrarily. Secure frameworks need an explicit policy (usually rejecting the invalid request) to prevent token confusion across proxies, middleware, and backends.

## 7. DPoP: different scheme, different proof, access token can still be opaque

[**RFC 9449 — Demonstrating Proof of Possession**](https://www.rfc-editor.org/rfc/rfc9449) describes using asymmetric keys to bind tokens to the sender. The token endpoint can return a **DPoP-bound access token** with **token_type = DPoP**.

~~~json
{
  "access_token": "r5F0mK8xT3vC1zN9wQ6p",
  "token_type": "DPoP",
  "expires_in": 300,
  "scope": "orders:read"
}
~~~

**The access token here can still be opaque.** The Client usually calls the API with the DPoP scheme and a header containing the **DPoP proof JWT**:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP r5F0mK8xT3vC1zN9wQ6p
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

**These are two distinct values:**

- **Access token** in the Authorization header: used to verify OAuth authorization.
- **DPoP proof JWT** in the DPoP header: proves the caller possesses the key bound to the token and request.

### 7.1. Verifying DPoP at the Resource Server

When supporting DPoP-bound tokens, the RS needs profile checks including:

- Proof JWT has a valid signature, allowed public key, and allowed algorithm.
- **htm** matches HTTP method; **htu** matches URI per DPoP canonicalization rules.
- **iat**/nonce and time window are controlled; **jti** is handled for replay protection per RS design.
- **ath** in the proof binds the hash of the access token being used.
- The proof's key matches the key the AS bound to the access token, e.g., **cnf.jkt** metadata in the introspection contract.
- Token is active, right audience/scope/expiration, and caller has resource permissions.

If proof is missing, invalid, or binding mismatches, **do not authorize**. There is no safe "if DPoP fails, fall back to Bearer" for a bound token.

### 7.2. Why relying on token_type=DPoP alone is still insufficient?

Like Bearer, **token_type only describes the presentation mechanism**. To prevent replay, the RS must verify the cryptographic proof and key binding. If the AS returns token_type DPoP without trusted key-binding metadata, the RS must clarify the contract before accepting tokens.

**Do not** infer that opaque tokens cannot use DPoP just because they lack a JWT header. The JWT in DPoP is the **proof**, not necessarily the access token.

## 8. mTLS-bound access tokens: the word Bearer does not prove unbound

Under [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705), OAuth 2.0 can use **certificate-bound access tokens**. In this model, the token is tied to the Client's certificate, and the RS must verify the certificate when the Client presents the token.

An introspection response may include extended metadata matching the profile:

~~~json
{
  "active": true,
  "token_type": "Bearer",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "cnf": {
    "x5t#S256": "BASE64URL_CERT_THUMBPRINT"
  }
}
~~~

**token_type=Bearer** does not mean the RS may skip **cnf**. If the token is certificate-bound, the RS needs to:

1. Obtain the Client certificate actually verified on the connection protecting the request.
2. Compute or extract the thumbprint matching the profile.
3. Compare against the binding thumbprint reliably published by the AS.
4. Reject when the Client cannot prove possession of the matching certificate.
5. Still verify active, exp, audience, scope, and data permissions.

**Distinguish two directions of mTLS:**

- **RS ↔ AS:** mTLS can be used for the **Resource Server to authenticate when calling introspection**.
- **Client ↔ RS:** mTLS can be used for the **Client to prove the sender constraint of the access token**.

The certificate the RS sends to the AS **is not proof** that the Client calling the Resource API is authorized to use the token.

### 8.1. TLS-terminating gateways

If mTLS terminates at an API Gateway, the backend must not trust an arbitrary Client-sent **X-Client-Cert** header. The gateway must strip untrusted incoming headers, verify the certificate, and pass identity/binding context over an authenticated internal channel or equivalently protected assertion.

Without maintaining this trust boundary, the backend could accept forged certificates and **bypass sender-constraint checks**, even though the AS properly issued a bound token.

## 9. Checking the right token class when the AS supports multiple token types

An Authorization Server may issue:

- Opaque access tokens.
- Opaque refresh tokens.
- JWT access tokens for certain Resource Servers.
- JWT ID tokens for OIDC Clients.
- Tokens or assertions from extended grants.

All may coexist and share introspection infrastructure. **The RS must have an explicit policy on which credential classes are permitted at each endpoint.**

### 9.1. Designing a contract between AS and RS

A sample contract might state:

~~~yaml
resource_server_policy:
  issuer: "https://auth.example.vn"
  resource_id: "orders-api"
  accepted_credential_class: "access_token"
  accepted_access_token_format: "opaque"
  accepted_presentation_schemes: ["Bearer"]

  introspection_contract:
    caller_authentication_required: true
    active_true_only_for_authorized_access_tokens: true
    audience_required: true
    scope_required: true
    expiry_required: true
    allow_refresh_tokens_as_api_tokens: false
~~~

**This is an illustrative configuration, not a schema mandated by OAuth RFCs.** The key point is that the AS must ensure when the RS authenticates and queries in the **orders-api** context, an active=true response genuinely corresponds to an **access token permitted at that Resource Server**, or provide sufficient trusted metadata for the RS to verify.

### 9.2. Using extension metadata if needed to distinguish class

An AS may support a custom field:

~~~json
{
  "active": true,
  "token_type": "Bearer",
  "token_use": "access_token",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

**token_use is not a required standard field in RFC 7662.** If used, document:

- Which values are allowed: access_token, refresh_token, or another specific set.
- Whether the field is mandatory for all tokens received by the RS.
- How the AS guarantees the accuracy, source, and type of the metadata.
- What the RS must do if the field is missing, has an unexpected value, or metadata conflicts.
- That RSs and AS share the exact meaning of each token type label.

An extension field is **useful only when supplied by a trusted AS**. A Client-sent header like **X-Token-Use: access_token** is no substitute.

### 9.3. Partitioning token stores or namespaces

An AS may use reference tokens with prefixes/namespaces for administrative convenience:

~~~text
at_<random-reference>    (access token)
rt_<random-reference>    (refresh token)
~~~

Yet **a prefix is not proof**; an attacker can prepend **at_** themselves. The AS must still verify the token record, issuing origin, status, and purpose in its trusted store. Prefixes can aid lookup routing if carefully designed, yet must never replace validation.

Similarly, a **43-character length**, dot count, or Base64url characters do not prove it is an access token.

## 10. If a Resource Server supports both opaque tokens and JWTs

Some systems migrate from opaque to JWT or have multiple ASs/token profiles. This is where **format confusion** and **cross-JWT confusion** easily appear.

### 10.1. Opaque tokens and JWTs do not share the same verification process

~~~mermaid
flowchart TD
    A["API request chứa access token"] --> B["Chọn profile đã cấu hình cho issuer/API"]
    B --> C{"Profile được phép?"}
    C -->|"Opaque access token"| D["Introspection với AS tin cậy"]
    C -->|"JWT access token"| E["Xác minh chữ ký, khóa, issuer, typ, aud, exp..."]
    C -->|"Không nhận biết hoặc không được phép"| X["Từ chối"]
    D --> F["Kiểm tra class, active, audience, scope, exp, binding"]
    E --> G["Kiểm tra JWT access-token profile, claims, binding"]
    F --> H["Phân quyền trên tài nguyên"]
    G --> H
    H --> I["Cho phép hoặc từ chối"]
~~~

**Never** choose "JWT or opaque" by trusting attacker-supplied data. For instance, a three-part dot-separated string is not necessarily an access token JWT signed by a trusted AS, and a validly signed JWT may still be an **ID token** meant for another Client.

If multiple profiles are supported, **configure separate issuer, keys, token format, and audience**, along with a trusted routing mechanism. If format detection must inspect the string, that is only a non-authoritative technical step and **every branch must still strictly verify its profile**, without falling back arbitrarily when one verification branch fails.

### 10.2. JWT header typ and the OAuth JWT access-token profile

[**RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens**](https://www.rfc-editor.org/rfc/rfc9068) defines a profile for JWT access tokens, including token-type requirements in the JWT header such as **at+jwt**. An RS using the JWT profile must verify the **typ** header, signature, issuer, audience, and claims per profile, after identifying a trusted source.

However:

- JWT's **typ** **is not** the **token_type** field of a token endpoint response.
- **typ** must not be considered trustworthy before full JWT verification.
- An ID token can also be JWT-formatted with a valid signature from the same issuer, yet **is not an access token for the API**.
- If an RS is configured to accept only opaque tokens via introspection, automatically accepting and decoding JWTs **expands the token acceptance surface** and requires separate approval.

### 10.3. Avoiding misuse of ID tokens

ID tokens exist to help **OIDC Clients** verify user authentication details. A Resource API requiring an **OAuth access token** must not accept an ID token merely because:

- The ID token has **sub** identifying the user.
- The ID token has an unexpired **exp**.
- The ID token was signed by the same organization's AS/OP.
- The Client sent it in **Authorization: Bearer**.

**A valid signature only proves the token was signed by the right key, not that it was issued for the right purpose and audience.**

## 11. Ordering type checks and other conditions

A practical pipeline should treat **presentation type**, **credential class**, and **status** as distinct conditions.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant A as Authorization Server
    participant D as Data service

    C->>R: Authorization: Bearer <opaque access token>
    R->>R: Kiểm tra scheme và input limits
    R->>A: Introspect token, caller credentials của RS
    A->>A: Xác thực/phân quyền caller
    A->>A: Xác định token class, trạng thái và policy
    A-->>R: active, token_type, aud, scope, exp, metadata khác
    R->>R: Xác nhận access token đúng purpose và scheme/binding
    R->>R: Kiểm tra active, hạn, aud, scope
    alt Bất kỳ điều kiện nào không đạt
        R-->>C: 401 hoặc 403 theo trường hợp
    else Điều kiện token đều đạt
        R->>D: Kiểm tra user/service, ownership, tenant
        D-->>R: Quyết định domain authorization
        R-->>C: 2xx hoặc 403/404 theo policy
    end
~~~

In many frameworks, check ordering can be optimized; e.g., checking cache before introspection or checking scope after building security context. Yet **no check that is a prerequisite for access may be skipped**.

### 11.1. Decision table

| Condition | Question to answer | If failed |
|---|---|---|
| **Presentation scheme** | Does Authorization header use an API-accepted mechanism? | Appropriate 401/challenge |
| **Credential class** | Is the value actually an OAuth access token? | Reject |
| **Format/profile** | Is opaque or JWT allowed per AS/RS? | Reject |
| **Sender binding** | Is valid proof/certificate present if token is bound? | Reject |
| **active** | Does the AS confirm the token is active? | 401 invalid_token |
| **Expiration** | Is the token unexpired? | 401 invalid_token |
| **Issuer and audience** | Issued by trusted source, intended for this API? | Reject |
| **Scope** | Does token have OAuth permission for operation? | 403 insufficient_scope when appropriate |
| **Domain authorization** | Does subject have permission on record/tenant? | 403 or 404 per policy |
| **AS unavailable** | Is there valid, unexpired verified cache? | Fail closed; temporary infrastructure error |

The goal of checking token type is to **close the door to credentials not meant for the Resource API**, not to replace the remaining verification layers.

## 12. HTTP error handling when token type is unsuitable

Under [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750), a Resource Server using Bearer authentication can emit standard challenges and errors.

### 12.1. Missing token

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

When no credential is sent, the challenge usually omits an error code explaining a bad token.

### 12.2. Wrong or unacceptable token

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Applicable when an opaque token is invalid, expired, revoked, or unacceptable per Resource API policy. **Do not reveal** that "this token is actually user-42's refresh token", as that message may leak sensitive information.

### 12.3. Token eligible for authentication but lacking scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
~~~

**403 insufficient_scope** is for when an access token is accepted as an API token yet lacks a specific OAuth permission. Never use 403 as a way of saying a refresh token was accepted but lacked scope: **a refresh token is fundamentally the wrong credential class**.

### 12.4. Introspection error is not a bad token

If the AS returns **401** because the **RS's credentials used to call introspection** are broken, or the AS times out/5xx, the RS **has no evidence** that the Client's access token is bad. Fail closed and optionally return:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/json

{"error":"token_validation_unavailable"}
~~~

Do not mechanically return 401 invalid_token for every infrastructure failure, as Clients might endlessly refresh tokens without resolving the introspection outage.

With DPoP, responses/challenges must follow the DPoP profile and corresponding proof errors; never turn every token type into a Bearer challenge if the API requires DPoP.

## 13. Resource Server pseudocode verifying token type

The illustrative snippet uses an **opaque Bearer access token** and requires the AS to guarantee token class via an extension metadata field **token_use**. This is **not production code**, and token_use **is not a required field in RFC 7662**. If the AS does not provide this field, the system must have an equivalent trusted access-token-class verification contract.

~~~python
def validate_orders_request(request, now):
    # 1. Chỉ chấp nhận Bearer ở API này; DPoP dùng luồng khác.
    parsed = read_one_authorization_credential(request)
    if parsed is None:
        return reject(401, "missing_token")
    if parsed.scheme.lower() != "bearer":
        return reject(401, "unsupported_authentication_scheme")

    raw_token = parsed.token
    if not bearer_input_is_bounded_and_well_formed(raw_token):
        return reject(401, "invalid_token")

    # 2. Cache key phải phân biệt token đầy đủ và ngữ cảnh RS/AS.
    context = {
        "issuer": "https://auth.example.vn",
        "audience": "orders-api",
        "credential_class": "access_token",
        "presentation": "Bearer",
        "policy_version": "orders-v4",
    }
    key = protected_cache_key(raw_token, context)
    result = verified_cache.get_valid(key, now)
    cache_miss = result is None

    if cache_miss:
        try:
            # token_type_hint chỉ giúp AS tìm token, không phải kiểm tra class.
            result = trusted_as.introspect(
                token=raw_token,
                token_type_hint="access_token",
                authenticate_resource_server=True,
                timeout_ms=300,
            )
        except (NetworkError, TimeoutError, IntrospectionCallerError):
            return reject(503, "token_validation_unavailable")

        if not trusted_introspection_schema(result):
            return reject(503, "invalid_introspection_response")

    # 3. AS không xác nhận hoạt động: từ chối.
    if result.get("active") is not True:
        return reject(401, "invalid_token")

    # 4. Loại credential phải là access token do AS xác nhận.
    # token_use là extension của hợp đồng, KHÔNG phải trường RFC bắt buộc.
    if result.get("token_use") != "access_token":
        return reject(401, "invalid_token")

    # 5. Kiểu trình token phải khớp profile RS được phép.
    # Nếu AS cam kết always-Bearer, một hợp đồng khác có thể thay thế field.
    oauth_token_type = result.get("token_type")
    if not isinstance(oauth_token_type, str) or oauth_token_type.lower() != "bearer":
        return reject(401, "invalid_token")

    # 6. Opaque Bearer API không nhận sender-bound token yêu cầu proof
    # nếu middleware này không biết cách xác minh sender constraint.
    if requires_sender_proof(result) and not sender_proof_valid(request, result):
        return reject(401, "invalid_token")

    exp = result.get("exp")
    if type(exp) is not int or now >= exp:
        return reject(401, "invalid_token")

    if "orders-api" not in normalized_audience(result.get("aud")):
        return reject(401, "invalid_token")

    scopes = set(result.get("scope", "").split())
    if "orders:read" not in scopes:
        return reject(403, "insufficient_scope")

    # Cache metadata chỉ sau khi type, class, exp, audience và scope hợp lệ.
    # Không cache bằng chứng sender proof như quyền lâu dài cho request khác.
    if cache_miss:
        verified_cache.put_if_safe(key, result, now)

    # 7. Chỉ khi đạt mọi kiểm tra token mới xét quyền trên đối tượng.
    return authorize_order_access(
        principal_from_verified_metadata(result),
        request.path_parameters["order_id"],
    )
~~~

### 13.1. Points to note in the pseudocode

- **token_use** is a custom field per the stated contract. If the AS does not provide it, do not copy the code and simply omit the credential class check.
- **token_type = Bearer** may also be absent in a valid RFC 7662 response; the example uses a **mandatory token_type** policy and rejects when missing. Another contract may provide a trusted Bearer guarantee outside the field.
- **requires_sender_proof** must be determined from verified binding info and policy; never from the string Bearer alone.
- If the system needs to accept DPoP, an actual proof JWT and key-binding verification pipeline is required, not just adding DPoP to the scheme list.
- **exp** is optional under RFC 7662, yet the example illustrates an RS policy requiring exp.
- **put_if_safe** must cache only data from a trusted AS in the right context; token class, type, and sender-constraint checks are still performed per request. Preferably verify all metadata before positive caching.
- Never use cached results from another issuer/API/policy or a newly refreshed token in place of the incoming token.

### 13.2. Verification pattern relying on AS contract instead of extension fields

If the AS does not return **token_use**, an alternative verification contract may specify:

~~~text
AS đảm bảo với caller introspection "orders-api":
  active=true CHỈ KHI token:
    - là access token được phát hành hợp lệ;
    - được phép dùng ở audience orders-api;
    - chưa hết hạn và chưa bị thu hồi;
    - không vi phạm trạng thái grant/client.
  Refresh token, ID token và authorization code:
    - không bao giờ được coi active cho caller này.
~~~

Then the RS still checks **active, audience, scope, exp**, and necessary constraints. This approach can suffice if the commitment is genuinely enforced by the AS and tested. Not merely documented while left unconfigured in the AS.

## 14. Caching and token type checking

Caching introspection speeds up verification yet can hide **type confusion** bugs if keys omit context or cached values lack crucial metadata.

### 14.1. Cache key must distinguish issuer, audience, and policy

A conceptual pattern:

~~~text
cache_key = HMAC(server_secret, raw_token)
          + trusted_issuer
          + resource_server_id
          + accepted_credential_class
          + validation_profile
          + policy_version
~~~

Do not put raw bearer tokens into keys easily exposed in logs or metrics. Avoid using only token prefix or length as cache keys.

If one cache serves both **orders-api** and **payments-api**, never use an **active=true** result from orders-api to grant access at payments-api when the APIs have differing audiences and policies.

### 14.2. Do not cache "type verified" while dropping binding conditions

A cache entry confirming a token is an **access_token** does not mean the token remains active forever. Limit TTL based on:

- **exp** (if present) and remaining lifetime.
- **Maximum TTL per RS policy**.
- **Revocation detection budget**.
- **Policy or AS configuration version**.
- **Sender constraint context**, if binding affects decisions.

Even on a cache hit, verify exp, scope, audience, type, and **sender constraint proof on the current request**. A valid DPoP proof from a previous request **must never** be cached as evidence for a new request.

### 14.3. AS errors and fail closed

If the AS times out, returns 5xx, or the RS cannot authenticate to the introspection endpoint, **do not authorize merely because the token has the right length or starts with prefix at_**.

Verified, unexpired, context-matching cached metadata may be used when policy permits. Otherwise, fail closed and return an appropriate temporary error. Never switch to another token type or open an "unverified Bearer-only" mode to work around AS failures.

### 14.4. Revocation and token type/profile changes

If the AS changes its accepted token-class policy, retires a profile, or revokes tokens, RS caches must refresh within the defined risk budget. **policy_version** in cache keys or proactive invalidation can be used. Do not let wrong-profile tokens continue being accepted because stale entries have overly long TTLs.

## 15. Common implementation mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| **Treating token_type_hint as proof** | Refresh tokens may be processed as access tokens | Verify class via trusted AS state/policy |
| **Checking only active=true** | Wrong-audience, wrong-scope, or wrong-purpose tokens may be accepted | Check entire policy |
| **Relying solely on Authorization: Bearer** | Any string after Bearer gets treated as a valid token | Introspect and verify class, status |
| **Treating token_type=Bearer as access token class** | Confuses presentation scheme with purpose | Independent token class contract |
| **Treating opaque as a token type name** | Accepts opaque refresh tokens instead of access tokens | Separate type/purpose from format |
| **Decoding JWT without signature check** | Trusts attacker-forged claims | Verify full JWT profile |
| **Accepting ID tokens because they have sub/exp** | Cross-token substitution flaw | Accept only OAuth access tokens |
| **Allowing DPoP tokens to fall back to Bearer** | Bypasses sender binding, creating replay risk | Reject downgrade; verify proof |
| **Ignoring cnf when token_type=Bearer** | mTLS-bound tokens used without certificate | Check sender constraint per profile |
| **Caching tokens without distinguishing issuer/API** | Cross-resource token confusion | Context-scoped cache keys |
| **Treating introspection timeout as invalid_token** | Client refreshes infinitely, spiking AS load | Classify infrastructure errors, fail closed |
| **Trusting Client's X-Token-Type** | Spoofing, policy bypass | Trust only AS/config |
| **Dot-counting heuristic to pick JWT verifier** | Tokens routed to unintended verification branch | Configure issuer/profile and verify strictly |
| **Authorizing only at Gateway while backend can be bypassed** | Internal services accept wrong-purpose tokens | Protect backend boundaries and identity context |

These bugs can happen even when tokens have high entropy, short lifetimes, and the AS implements introspection properly. **The right purpose** must be checked where the token is consumed.

## 16. Real-world scenarios

### 16.1. Incident: refresh token can call the API

**Context:** An AS manages both access tokens and refresh tokens as opaque references. The RS sends an introspection request with **token_type_hint=access_token**. The AS uses a shared status table and returns **active=true** for any unrevoked credential.

**Vulnerability:** orders-api has no credential-class verification step, so it accepts a refresh token in the Authorization header as an access token.

**Fix:** The AS must provide a **trusted binding** that active=true introspection for orders-api applies only to **valid access tokens**, or return token class metadata verified by the RS. The RS continues checking audience, scope, exp, and domain authorization. Add integration tests sending refresh tokens to orders-api and asserting rejection.

### 16.2. Incident: DPoP token accepted as Bearer

**Context:** A Client is issued token_type DPoP by the AS. A Gateway only checks the token string via introspection and forwards the request, requiring no proof.

**Vulnerability:** Anyone stealing the access token can use it without the Client's key, nullifying sender-constraining benefits.

**Fix:** Gateway/RS must verify **DPoP authorization scheme, proof JWT, ath, and key binding** per RFC 9449; eliminate downgrade paths. If the backend relies on the Gateway, identity and proof conclusions must travel over a trusted channel preventing header spoofing/bypass.

### 16.3. Incident: system accepts JWT ID token instead of access token

**Context:** A Resource API verifies JWT signature and exp using the same AS/OP keyset, without checking token profile or API audience.

**Vulnerability:** Clients can submit an ID token with valid sub/exp to access the API, even though the ID token was issued for the Client rather than the RS.

**Fix:** Mandate tokens issued for the exact **access purpose**, right issuer/audience, and profile, e.g., RFC 9068 for JWT access tokens. For APIs designed for opaque tokens, use introspection and never accept JWTs just because they parse.

## 17. Token type test matrix

| Scenario | Expected |
|---|---|
| Opaque access token, right class, right Bearer, active=true | Continue checking exp, audience, scope, permissions |
| Opaque refresh token placed in Bearer header | Reject |
| JWT ID token sent to API requiring opaque access token | Reject |
| Authorization code sent as access token | Reject |
| Token_type_hint=access_token yet actual token is refresh_token | Do not authorize based on hint |
| Hint omitted | AS can still look up; RS must still verify class |
| Introspection returns token_type=Bearer, lacking access-class proof | Do not treat Bearer as sufficient class proof |
| Introspection omits token_type | Apply AS policy/contract, do not assume type |
| token_type unsupported by API | Reject, do not downgrade |
| Client sends Basic to Bearer API | Reject/challenge appropriate scheme |
| Client sends Authorization: DPoP without DPoP proof | Reject per profile |
| DPoP proof has valid signature yet wrong ath | Reject |
| DPoP proof replays jti | Reject per replay-protection mechanism |
| DPoP proof key differs from cnf.jkt | Reject |
| mTLS-bound opaque token missing valid Client cert | Reject |
| mTLS-bound token_type=Bearer yet cnf mismatches | Reject |
| JWT access token matching profile, valid signature/audience/exp | Accept only if RS supports that exact JWT profile |
| JWT ID token from same issuer with valid signature | Do not use as access token |
| Active token yet wrong audience | Reject |
| Active token, right type/audience yet missing scope | 403 insufficient_scope when appropriate |
| Token with all metadata right yet user lacks record permission | Reject per domain policy |
| Token expired or revoked | 401 invalid_token |
| AS returns HTTP 200 yet active=false | Reject |
| AS timeout or caller auth error with no valid cache | Fail closed; appropriate infrastructure error |
| Cache from orders-api used at payments-api | Never use out of context |
| Client sends X-Token-Use: access_token | Never trust self-declared header |
| Token refreshed to a new token | New token has distinct key and metadata, must be verified independently |

**Do not unit test only the Authorization header parser.** Test the AS–RS contract, send wrong-class credentials to Resource APIs, test caches, sender constraints, gateways, and AS unavailability cases.

## 18. Token type checking design checklist

- [ ] Distinguish **credential class**, **OAuth presentation type**, and **token format**.
- [ ] Resource API accepts only purpose-built OAuth **access tokens**; never substitute refresh/ID tokens/codes.
- [ ] Never use **token_type_hint** to prove token type.
- [ ] Have an AS–RS contract ensuring trusted token class, or verified extension metadata.
- [ ] If using the **token_use** extension, document schema, accepted values, and missing-field policy.
- [ ] Check Authorization scheme per config: Bearer, DPoP, or other supported mechanism.
- [ ] Never treat **token_type=Bearer** as proof of access token class or absence of sender binding.
- [ ] When using DPoP, verify proof JWT, htm/htu, ath, timestamp/jti, and cnf.jkt when applicable.
- [ ] When using mTLS-bound tokens, verify Client certificate and cnf.x5t#S256 binding.
- [ ] Never downgrade sender-constrained tokens to unbound Bearer.
- [ ] If supporting JWTs, verify exact token profile, typ/signature/issuer/audience/exp, and prevent token confusion.
- [ ] When API accepts only opaque, never allow JWTs merely because the string has three parts.
- [ ] Verify **active, exp, audience, scope, and resource permissions** after class/type verification.
- [ ] Introspection cache keys include issuer, audience, credential class, and policy; TTL never exceeds exp.
- [ ] Cache never replaces proof on new requests and never masks revocation indefinitely.
- [ ] Distinguish 401 invalid_token, 403 insufficient_scope, and AS/introspection-credential errors.
- [ ] Fail closed when valid token evidence is missing, never relying on length/prefixes/fake headers.
- [ ] Add tests sending refresh tokens, ID tokens, bad-proof DPoP tokens, and wrong-audience tokens to the API.

## 19. Review questions

1. Do **Access token** and **Bearer** mean the same thing? Why?
2. Is **Opaque token** a credential class or a representation type? Can it be a refresh token?
3. Does **token_type_hint=access_token** prove the queried token is an access token?
4. When the AS returns active=true for a refresh token, why must the RS still reject it at the Resource API?
5. Is **token_type=Bearer** in an introspection response mandatory under RFC 7662?
6. If token_type is absent, what should the RS rely on to decide token acceptance?
7. Why is token_type=Bearer insufficient to say a token is not mTLS-bound?
8. How is a DPoP-bound opaque access token presented differently from Bearer? What role does the proof JWT play?
9. Are **DPoP access token** and **DPoP proof JWT** interchangeable?
10. When a JWT has a valid signature and exp, what prevents it from being a valid access token at the API?
11. Why can counting dots in a token to detect JWTs lead to risks?
12. What contexts must an introspection cache distinguish to prevent token confusion?
13. If the AS times out, should the RS assume an opaque-looking token is a valid access token?
14. Why must audience and scope still be checked after confirming the right token class?
15. Which test detects that a Resource API is accepting refresh tokens as access tokens?

**Key takeaway:** Checking token type is **not** simply comparing the **token_type** field to **Bearer**. The Resource Server must confirm **the right credential class issued to call the API**, **the right presentation mechanism**, and **the right permitted format/profile**. With opaque tokens, token type info must come from a **trusted Authorization Server or introspection contract**; **token_type_hint is only a hint**, not proof. Only by combining class/type checks with **active, exp, audience, scope, sender constraints, and resource permissions** can a system avoid token substitution and token confusion.

## Standard references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token, refresh token, token_type in token endpoint responses.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting Bearer tokens and authentication/authorization errors at Resource Servers.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token_type_hint, active, and optional token_type field.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens and cnf metadata.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token format/verification and typ.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP token_type, proof JWT, sender constraint.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): preventing confusion across JWT types.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens before expiration.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security guidance on tokens and Resource Servers.
