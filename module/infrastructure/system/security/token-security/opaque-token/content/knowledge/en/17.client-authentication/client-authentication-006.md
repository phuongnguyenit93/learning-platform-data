# Form POST Authentication

> **Chapter:** Client authentication  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Understand **Post authentication** in the context of OAuth 2.0 as the way a **Client authenticates at an endpoint by sending client_id and client_secret in the HTTP POST request body**, commonly called **client_secret_post**. Know when this approach is permitted, how it differs from client_secret_basic, why it should not be chosen as the default, and how to combine Client authentication with issuance policies for **opaque access tokens**, scope, audience, lifetime, introspection, revocation, and fault tolerance.

## 1. What is Post authentication?

In the **Client authentication** topic, the term **Post authentication** refers to the **client_secret_post** mechanism: a **confidential OAuth Client** sends its **client_id** and **client_secret** credentials inside the body of an **HTTP POST** to an Authorization Server (AS) endpoint supporting this method.

An illustrative request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&client_id=reporting-service&client_secret=REDACTED_EXAMPLE&scope=orders%3Aread
~~~

In the example, the two fields:

~~~text
client_id=reporting-service
client_secret=REDACTED_EXAMPLE
~~~

are **the proof the Client presents for the AS to authenticate its identity**. The remaining fields such as **grant_type** and **scope** describe **the token issuance request**.

**Three things must be distinguished:**

1. **HTTP POST** is only the request transport method; POST itself **does not prove** the Client is authenticated.
2. **client_secret_post** is **the way Client authentication credentials are carried** inside the POST form body.
3. **Authorization grant** is the basis for requesting an access token, distinct from proving a confidential Client's identity.

Post authentication must not be misunderstood as “logging in after token issuance”, “user authentication after calling an API”, or assuming every POST request is client_secret_post.

### 1.1. Role of Post authentication with opaque tokens

An opaque access token is typically an unpredictable reference token issued by the AS; the Resource Server (RS) does not decode the token itself to learn permissions. When a confidential Client calls the token endpoint using client_secret_post:

- The AS must **authenticate the Client** before exercising permissions allowed solely for that Client.
- The AS must **verify the grant and token issuance policy** independently of the Client password.
- If all conditions are satisfied, the AS generates an opaque access token and stores state: **issuer, client, subject if any, scope, audience, expiration, status**.
- The Client receives the access token and presents it at the RS.
- The RS verifies the access token via **introspection** or a trusted AS source before deciding access permissions.

**Valid Client authentication does not mean the token request is valid.** A valid client secret does not turn the Client into the owner of every scope or every API.

## 2. Client authentication differs from user authentication and token validation

To avoid confusion, consider the system:

~~~text
OAuth Client:          reporting-service
Authorization Server:  https://auth.example.vn
Resource Server:       orders-api
Grant:                 client_credentials
Access token:          opaque reference token
~~~

| Mechanism | Who proves what? | Timing | Must not be confused with |
|---|---|---|---|
| **Client authentication** | reporting-service proves application identity to AS | Token request or another protected endpoint | End-user login |
| **User authentication** | User proves identity to AS/Identity Provider | Usually during an interactive authorization flow | Client secret |
| **Grant validation** | AS confirms the basis for requesting a token is still valid | Before issuing a token | Checking only client_id |
| **Access token validation** | RS checks that the access token is valid and policy-compliant | When calling a Resource API | Authenticating the Client at the token endpoint |
| **Introspection caller authentication** | RS proves it has permission to call the introspection endpoint | When RS queries AS about a token | Original OAuth Client credentials |
| **Resource authorization** | RS decides whether the principal has permission for the object/operation | After verifying the access token | Treating scope alone as sufficient |

Example: **reporting-service** successfully authenticates using client_secret_post. The AS can still reject when the service requests scope **payments:execute** while only permitted **orders:read**.

A client_secret belonging to reporting-service is **not** a Bearer access token to call orders-api. **Neither is a refresh token** a credential used at the Resource API even though the Client holds it.

### 2.1. Is Client ID a secret?

**client_id** is a registration identifier and is normally not treated as a secret. An attacker may know the client_id, yet cannot thereby authenticate on behalf of the confidential Client.

With client_secret_post:

~~~text
client_id     -> xác định Client được đăng ký
client_secret -> bằng chứng bí mật mà Client phải bảo vệ
~~~

Sending client_id alone without an appropriate authentication mechanism **is insufficient to prove a confidential Client**.

### 2.2. Confidential and public Clients

- **Confidential Client:** capable of keeping secret credentials safe in a server-to-server environment or equivalent protected environment; can be required by the AS to perform Client authentication.
- **Public Client:** a browser or mobile application unable to maintain a trusted secret client_secret against device users or client-side code. A secret embedded in the application should not be treated as reliable Client authentication proof.

**client_secret_post does not turn a public Client into a confidential Client** just because a secret string was added to the form body. For authorization code flows on public Clients, **PKCE** and corresponding controls are needed, never embedding a shared Client secret in the application bundle.

## 3. Position of Post authentication in the OAuth 2.0 flow

A diagram for issuing an opaque token via client_credentials:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Confidential Client
    participant A as Authorization Server
    participant S as Token State Store
    participant R as Resource Server
    C->>A: HTTPS POST /token với client_id + client_secret trong form body
    A->>A: Xác minh Client theo client_secret_post đã đăng ký
    A->>A: Kiểm tra grant, scope, resource/audience, TTL
    alt Client hoặc policy không hợp lệ
        A-->>C: OAuth error, không phát hành token
    else Được phép phát hành
        A->>S: Lưu opaque token reference và metadata
        S-->>A: Ghi trạng thái thành công
        A-->>C: access_token, token_type, expires_in
        C->>R: GET /orders + Authorization Bearer access_token
        R->>A: Introspection bằng credential của RS
        A-->>R: active, scope, aud, exp...
        R->>R: Kiểm tra audience, scope, expiry, quyền
        R-->>C: Kết quả API
    end
~~~

**Post authentication lies on the Client → AS segment**, not the Client → RS segment. When calling orders-api, the Client presents the **access token** per the scheme issued by the AS, e.g., Bearer; it does not send client_secret_post to the Resource API.

### 3.1. Endpoint names and support scope

The same AS may have:

- **Token endpoint:** processes grants to issue access tokens.
- **Introspection endpoint:** for RS or authorized callers to query token status.
- **Revocation endpoint:** for authorized callers to request token revocation.
- **Authorization endpoint:** initiates authentication/authorization flows; must not be confused with where Client secrets are submitted in forms.

**client_secret_post is only used at endpoints where the AS genuinely supports and permits it**. Support at the token endpoint does not automatically mean the introspection or revocation endpoint accepts the same registration/permissions.

## 4. Standard requirements of client_secret_post

[RFC 6749, Section 2.3.1](https://www.rfc-editor.org/rfc/rfc6749#section-2.3.1) describes Client authentication via **Client Password**. OAuth 2.0 supports **HTTP Basic authentication** and also permits an AS to support sending **client_id, client_secret** in the request body.

Important point: **including Client credentials in the request-body is NOT RECOMMENDED** in RFC 6749, and **should be limited** to Clients unable to directly use HTTP Basic or an equivalent password-based HTTP authentication scheme.

That does not mean every client_secret_post request violates the standard. It means **it should not be chosen out of habit** when a better-protected method is available.

Practical requirements/constraints:

1. Requests containing credentials must use **TLS** and verify the exact AS endpoint.
2. Client credentials in the body must be placed in the **HTTP request-body**, never in the **request URI/query string**.
3. For standard grants, the token endpoint request body uses **application/x-www-form-urlencoded**.
4. A Client must not use **more than one Client authentication method in the same request**.
5. The AS must authenticate the Client and check permission to use the grant before issuing a token.
6. Brute-force rate limiting is required on endpoints accepting Client passwords.
7. Do not log Client secrets, authorization codes, refresh tokens, or issued access tokens.

### 4.1. POST body is not the same as a URL query

Proper client_secret_post form:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=reporting-service&client_secret=REDACTED_EXAMPLE
~~~

Insecure and wrong method:

~~~http
POST /oauth2/token?client_id=reporting-service&client_secret=REDACTED_EXAMPLE HTTP/1.1
Host: auth.example.vn
~~~

Query strings can enter proxy logs, API gateways, monitoring, browser history, or tracing tools. **HTTPS does not automatically scrub sensitive data from internal logs**.

### 4.2. Body must be properly form-encoded

With a form body, special characters in client_id, client_secret, scope, or resource must be properly encoded per **application/x-www-form-urlencoded**. Never manually concatenate strings like:

~~~python
# SAI: Không mã hóa dữ liệu; secret có '&' hoặc '=' có thể làm vỡ form.
body = "client_id=" + client_id + "&client_secret=" + client_secret
~~~

If a secret contains **&** and is unencoded, the parser can misinterpret it as a new parameter. Use an OAuth client library or a standard form encoder instead of manually constructing the HTTP body.

### 4.3. Only one authentication method per request

Do not send simultaneously:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <CLIENT_ID_AND_SECRET>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=reporting-service&client_secret=REDACTED_EXAMPLE
~~~

This request mixes **client_secret_basic** and **client_secret_post**. An OAuth Client must not use more than one Client authentication method in a single request. The AS needs policies to detect/reject duplicate or conflicting authentication rather than arbitrarily picking one credential.

## 5. Comparing client_secret_post with client_secret_basic

Both can use **Client ID + Client secret**, yet the transmission location and risk points differ.

### 5.1. client_secret_post

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=reporting-service&client_secret=REDACTED_EXAMPLE&scope=orders%3Aread
~~~

- Secret travels in the **body**.
- The AS must be configured to allow this method for the Client/endpoint.
- Middleware, tracing, APM, or error logging can record the request body if misconfigured.
- Easily mixed with business parameters if the framework does not separate the authentication layer.

### 5.2. client_secret_basic

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <BASE64_OF_FORM_ENCODED_CLIENT_ID_AND_SECRET>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread
~~~

- Secret resides in the **Authorization header**, per HTTP Basic.
- **Base64 is not security encryption**; TLS remains mandatory.
- Logging/gateway systems should automatically redact the Authorization header.
- RFC 6749 specifies Basic as the standard mechanism for Client Password; request-body credentials are not recommended as a default.

When using Basic per RFC 6749, Client ID and Client secret are **form-encoded per OAuth rules before creating the HTTP Basic value**, so use a compliant library, especially for special characters.

### 5.3. Comparison table

| Criterion | client_secret_post | client_secret_basic |
|---|---|---|
| Where is the credential located? | Form body | HTTP Authorization header |
| Secret mechanism | Shared secret | Shared secret |
| Uses TLS? | **Mandatory** | **Mandatory** |
| What does RFC 6749 recommend? | **NOT RECOMMENDED** compared to HTTP password authentication when usable | Standard supported Client Password method |
| Primary logging risk | Body/form fields captured | Authorization header captured |
| Relies on form parser? | Yes, for both credential and grant | Mainly form for grant; HTTP auth for credential |
| Supported by AS? | Only when AS enables it | Depends on AS and Client registration |
| Solves secret rotation on its own? | No | No |
| Suitable for public Clients unable to keep secrets? | **No** | **No** |
| Allows Client to request every scope? | No | No |

**Both methods use shared secrets**, so both carry risks if the secret is copied or leaked. Switching from body to header does not eliminate the need for protected secret storage, credential rotation, and Client authorization.

## 6. Comparison with private_key_jwt and mTLS

In systems requiring strong Client authentication or reduced reliance on shared secrets, other methods can be considered if supported by the AS.

| Method | Client proof | Key mechanism | Operational points |
|---|---|---|---|
| **client_secret_post** | Shared secret in POST body | Compatibility integration for some Clients/ASs | Secret manager, body redaction, limit usage |
| **client_secret_basic** | Shared secret in HTTP Basic | HTTP Authorization-based transport | Secret manager, header redaction, rotation |
| **private_key_jwt** | JWT Client assertion signed with private key | AS verifies using registered public key | Key management, aud, exp, jti, replay protection |
| **mTLS Client authentication** | Client certificate + private key at TLS | Proves key possession at TLS connection | Trust chain, Gateway termination, certificate rotation |
| **Another authentication profile** | Depends on registration and AS | Must be standardized across the system | Assess threat model and compatibility |

### 6.1. private_key_jwt is not client_secret_post

A request using a signed client assertion can still be **HTTP POST form-urlencoded**, yet the authentication method is **private_key_jwt**, not client_secret_post:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=reporting-service&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<SIGNED_JWT>
~~~

Therefore, **“sending a POST”** does not mean **“using Post authentication”**. You must identify precisely where the authentication credentials reside and which method the AS is enforcing.

The AS needs to verify the assertion per profile, such as signature, algorithm, issuer/subject, audience, timestamps, registered key, and anti-replay. Never trust JWT data simply because it Base64url-decoded.

### 6.2. mTLS can also accompany HTTP POST

With mTLS, the Client presents its certificate at the TLS layer and then sends a POST request for a token. **Client authentication lies in the TLS proof**, not the presence of client_secret in the body.

If TLS terminates at an API Gateway, the AS must only trust the identity context from an authenticated Gateway; never accept externally forged certificate headers.

### 6.3. mTLS for Client authentication vs. mTLS-bound access tokens

Two distinct purposes:

- **mTLS Client authentication at the token endpoint:** verifies the application requesting the token.
- **mTLS certificate-bound access token:** binds the issued token to the certificate the Client must present at the Resource Server.

Using mTLS to authenticate the Client **does not automatically** prove the RS checked the sender constraint for the access token. If the token is bound, the RS must verify the appropriate proof/certificate.

## 7. Configuring Client authentication methods at the AS

An AS can publish metadata about the token endpoint, e.g. per [RFC 8414](https://www.rfc-editor.org/rfc/rfc8414):

~~~json
{
  "issuer": "https://auth.example.vn",
  "token_endpoint": "https://auth.example.vn/oauth2/token",
  "introspection_endpoint": "https://auth.example.vn/oauth2/introspect",
  "token_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "client_secret_post",
    "private_key_jwt"
  ]
}
~~~

This is an **illustrative example**. Publishing support for **client_secret_post** **does not mean every registered Client is permitted** to use that method.

A Client registration policy may require:

~~~yaml
oauth_clients:
  legacy-reporting:
    client_auth_method: "client_secret_post"
    allowed_grants: ["client_credentials"]
    allowed_resources: ["orders-api"]
    allowed_scopes: ["orders:read:aggregate"]
    status: "active"

  payment-worker:
    client_auth_method: "private_key_jwt"
    allowed_grants: ["client_credentials"]
    allowed_resources: ["payments-api"]
    allowed_scopes: ["payments:execute"]
    status: "active"
~~~

**This configuration does not belong to a specific AS's standard schema**. Its goal is to show that a Client is registered with **its own authentication method** and **its own grant/resource/scope restrictions**.

### 7.1. Do not allow silent fallback

If a Client registered **private_key_jwt** yet sends client_secret in the body, the AS must not silently switch to client_secret_post just because it recognizes the Client ID. **Downgrading the authentication method** can defeat policy-based security controls.

Similarly, if client_secret_post is no longer permitted, the Client must update its configuration properly instead of trying every method until one succeeds.

### 7.2. The secret is an authentication value, not an authorization scope

Client registration typically holds **client_id, auth method, credential state, allowed grants, scopes, audiences, and policies**. A valid secret only proves the Client within the scope of that method. It does not automatically grant **admin** scopes or tokens for **every API**.

If the Client requests **payments:execute** while registered only for **orders:read**, the AS must reject or apply a narrowing permission policy **without exceeding authorized privileges**.

## 8. Comprehensive checks at the token endpoint

A pipeline should separate **request parsing**, **Client authentication**, **grant validation**, **issuance policy**, and **token persistence**.

~~~mermaid
flowchart TD
    A["HTTPS POST /oauth2/token"] --> B{"Body form-urlencoded hợp lệ?"}
    B -->|"Không"| X["OAuth error"]
    B -->|"Có"| C{"Client auth method được phép?"}
    C -->|"Không"| X
    C -->|"Có"| D["Xác thực client_id/client_secret từ body"]
    D --> E{"Credential đúng và Client active?"}
    E -->|"Không"| I["invalid_client"]
    E -->|"Có"| F{"Grant được phép, chứng cứ grant hợp lệ?"}
    F -->|"Không"| G["unauthorized_client/invalid_grant/..."]
    F -->|"Có"| H["Kiểm tra scope, audience/resource, TTL, policy"]
    H --> J{"Đủ quyền phát hành?"}
    J -->|"Không"| X
    J -->|"Có"| K["Sinh opaque token bằng CSPRNG"]
    K --> L["Lưu token state nhất quán"]
    L --> M{"Lưu thành công?"}
    M -->|"Không"| N["Không phát hành thành công"]
    M -->|"Có"| O["200 + access_token, token_type, expires_in"]
~~~

### 8.1. Request structure checks

- Accept only appropriate HTTP methods and Content-Types.
- Limit body size, parameter count, and processing time.
- Block duplicate/ambiguous fields, especially **client_id, client_secret, and grant_type**.
- Do not accept credentials from query strings.
- Do not accept multiple Client authentication methods simultaneously on one request.
- Use a standards-compliant form-encoding parser, avoiding decoding bugs, double-encoding, and inconsistent Unicode/normalization.

### 8.2. Client authentication

The AS must:

1. Identify the Client from **client_id**.
2. Verify the Client is **active**, not locked or credential-revoked.
3. Verify **client_secret_post is registered and allowed** at the endpoint.
4. Compare the secret via a secure store/verifier mechanism; protect against timing leaks where appropriate.
5. Apply quotas, rate limiting, and credential-stuffing/brute-force detection.
6. Do not leak information such as “Client ID exists but secret is wrong” to unauthorized parties.

### 8.3. Grant validation

**client_credentials:** Client must be allowed to use the grant; Client is authenticated; issue token for application permissions, never fabricate a user subject.

**authorization_code:** verify authorization code, Client binding, bound redirect URI, PKCE, and single-use. **Client secret does not replace PKCE** when PKCE is required.

**refresh_token:** verify refresh token is still valid and bound to the exact Client, scopes do not expand, rotation/reuse detection per policy. **A valid secret does not revive a revoked refresh token**.

### 8.4. Opaque access token policy checks

Before issuing the token, the AS must determine:

- Actual granted **scope** does not exceed Client/grant permissions.
- **Audience** matches the verified Resource Server or resource indicator.
- **TTL / expiration** fits risk and policy.
- **Token class** is genuinely an OAuth access token.
- **Sender constraint** if profile enabled, e.g., DPoP/mTLS.
- **Token state** is persisted so the Resource Server can introspect, revoke, and evaluate expiry.

Do not return 200 with a token not yet reliably persisted, because the RS could check and find **inactive** immediately after the Client receives the token.

## 9. Example of client_credentials via client_secret_post

Suppose:

~~~text
Client ID:            legacy-reporting
Authentication:       client_secret_post
Grant allowed:        client_credentials
Allowed audience:     orders-api
Allowed scope:        orders:read:aggregate
Token format:         opaque reference
TTL:                  5 phút (theo policy ví dụ)
~~~

### 9.1. Request

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&client_id=legacy-reporting&client_secret=REDACTED_EXAMPLE&scope=orders%3Aread%3Aaggregate&resource=https%3A%2F%2Fapi.example.vn%2Forders
~~~

**This is a placeholder**, not a secret for real use. In production, use a secret manager/OAuth library and send over TLS; never paste secrets into public config files or scripts committed to repositories.

### 9.2. AS decision

The AS verifies:

- The Client exists, is active, and is allowed to use client_secret_post.
- The secret matches the valid registered credential.
- The client_credentials grant is permitted.
- Resource maps to audience **orders-api** per registry.
- Scope **orders:read:aggregate** falls within Client permissions at orders-api.
- A 300-second TTL does not exceed policy limits.
- The opaque reference token has strong entropy; state was persisted successfully.

### 9.3. Success response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "q8M2cL5pR7vX4sN9tK1y",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders:read:aggregate"
}
~~~

Fields **access_token** and **token_type** belong to an OAuth 2.0 successful token response; **expires_in** is recommended. The AS returns **scope** per standard rules when the granted scope differs from the requested scope, and may disclose scope in other cases.

### 9.4. Client calls the Resource API

~~~http
GET /reports/orders/summary HTTP/1.1
Host: api.example.vn
Authorization: Bearer q8M2cL5pR7vX4sN9tK1y
~~~

The Client does **not** send **client_secret** to the Resource API. The Resource Server verifies the opaque access token via introspection and checks:

~~~json
{
  "active": true,
  "client_id": "legacy-reporting",
  "aud": ["orders-api"],
  "scope": "orders:read:aggregate",
  "exp": 1893489300
}
~~~

Note that the timestamp is illustrative only and not tied to the “current time” of a real system. The Resource Server must also check status, audience, scope, expiration, token class, and data permissions; **Client authentication at the token endpoint does not replace validation at the API**.

## 10. Authorization Code + PKCE with client_secret_post

A **confidential Client** with an interactive user can use the authorization_code grant. If registered for client_secret_post, the code exchange request may be:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=AUTH_CODE_SINGLE_USE&redirect_uri=https%3A%2F%2Fapp.example.vn%2Fcallback&code_verifier=PKCE_VERIFIER_PLACEHOLDER&client_id=confidential-web&client_secret=REDACTED_EXAMPLE
~~~

The AS must separate two checks:

1. **Client authentication:** client_id + client_secret authenticates the confidential Client.
2. **Authorization code grant:** code is unexpired, unused, bound to the exact Client/redirect, code_verifier matches the initial PKCE challenge, and scope/audience do not exceed authorization.

### 10.1. Why do both secret and PKCE appear together?

The **Client secret** is a secret registered for the application. The **PKCE verifier** is a value generated by the Client per authorization request, used to bind the **authorization code** to the flow initiation.

Do not assume:

~~~text
secret đúng -> code nào cũng đổi được
PKCE đúng   -> confidential Client không cần client authentication
~~~

Both conclusions are wrong when policy requires each respective mechanism.

### 10.2. Public Clients should not copy this pattern

A single-page app or native app must not embed a client_secret in frontend/mobile code, send it via client_secret_post, and believe the AS has authenticated the app. Embedded secrets can be extracted.

Public Clients use appropriate registration methods and security requirements, especially **PKCE** for authorization_code flows. Only use a Client authentication mechanism proven by cryptography/securely kept secrets when both the AS and Client type genuinely support it.

## 11. Refresh token requests with client_secret_post

A confidential Client can use the refresh_token grant via its registered method:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=REFRESH_TOKEN_PLACEHOLDER&client_id=confidential-web&client_secret=REDACTED_EXAMPLE
~~~

The AS needs to check:

- Valid Client authentication using the registered method.
- Refresh token was issued to **that exact Client**.
- Token is unexpired, unrevoked, and does not violate rotation/replay rules.
- Grant and subject/client still have permissions per policy.
- New access token does not carry scope/audience exceeding authorized permissions.
- Refresh token rotation, if enabled, is executed consistently.
- Sender constraint of the token or refresh token, if applicable, is checked per profile.

### 11.1. A valid secret does not replace a valid refresh token

A Client with a valid secret can still send a wrong/expired refresh token. The AS must reject with the appropriate grant error. **Never issue a new access token solely on client_id + client_secret** if the requested grant is refresh_token and the refresh token is invalid.

### 11.2. A secret can leak independently of the refresh token

An attacker possessing the client_secret without the refresh token can use grants the Client is permitted, such as **client_credentials**, if policy allows. Therefore, Client credentials need to be protected and quickly revoked when exposed.

If both the refresh token and client_secret leak, an attacker may attempt to request new access tokens within the Client's scope, subject to additional constraints. Rotation, sender-constraint, grant binding, and monitoring help reduce risk but do not replace credential protection.

## 12. Why does client_secret_post carry operational risks?

### 12.1. Request bodies are often inspected by multiple layers

~~~mermaid
flowchart LR
    C["Confidential Client"] -->|"HTTPS POST body chứa secret"| W["WAF / Reverse proxy"]
    W --> G["API Gateway"]
    G --> T["Token Endpoint"]
    T --> S["Client credential store"]
    T --> D["Opaque token store"]
    W -.-> L["HTTP access logs / traces"]
    G -.-> L
    T -.-> L
~~~

Layers can read request bodies for analysis/monitoring. If full forms are logged for debugging, **client_secret** risks entering:

- Access logs at proxies/gateways.
- Tracing/observability/analytics.
- Error reporting and crash dumps.
- Payload stores for replay/debugging.
- Support ticket systems or snapshots.
- Queues receiving request copies due to misconfiguration.

**TLS protects data in transit; it does not prevent an endpoint or proxy that terminated TLS from logging the request body.**

### 12.2. Credentials can be misrouted to another endpoint

If the Client constructs the token endpoint URL from untrusted data, it can send the secret to an attacker:

~~~text
Cấu hình tin cậy:
https://auth.example.vn/oauth2/token

URL bị thay thế:
https://attacker.example/collect
~~~

Verify issuer/AS metadata from a trusted source, verify TLS server identity, restrict redirects and SSRF appropriately; never take endpoint URLs from API responses/headers of untrusted sources.

### 12.3. Do not store secrets in source code

Dangerous ways of storing secrets:

~~~text
client_secret=MY_REAL_SECRET   # Không lưu trong repository.
{"client_secret":"MY_REAL_SECRET"}  # Không đưa vào tài liệu vận hành công khai.
docker build --build-arg CLIENT_SECRET=...  # Tránh đóng gói secret vào image/layer.
~~~

Use a **secret manager** or runtime credential issuance mechanism with least privilege, encryption at rest, access control, auditing, and rotation. Never write real secrets into unit test fixtures or CI artifacts.

### 12.4. Rate limiting and brute-force

client_secret_post uses a shared secret, so the AS needs to:

- Block credential guessing by **Client ID, IP/source, tenant, and risk analysis**.
- Alert on rising **invalid_client** rates.
- Limit body/request rate and attempt counts.
- Avoid returning overly detailed errors to attackers, such as “Client ID exists, secret wrong”.
- Avoid mass-locking a Client solely because an attacker knows client_id without reasonable anti-DoS policy.

Generating opaque access tokens with full 256-bit entropy **does not prevent Client secret guessing attacks**. These are two different security assets requiring separate controls.

## 13. Distinguishing Client authentication errors from token issuance errors

Per [RFC 6749, Section 5.2](https://www.rfc-editor.org/rfc/rfc6749#section-5.2), the token endpoint has OAuth error codes with distinct semantics.

| Error | Common cause | Resolution direction |
|---|---|---|
| **invalid_client** | Client authentication failed, Client unrecognized, or invalid auth method | Check credentials/registration/rotation; do not retry infinitely |
| **unauthorized_client** | Client authenticated yet **not permitted to use the grant** | Fix Client registration/policy |
| **invalid_grant** | Invalid, expired, or misbound authorization code/refresh token | Do not reuse grant; run valid fresh flow |
| **invalid_request** | Missing field, duplicate field, or malformed request | Fix request structure |
| **unsupported_grant_type** | AS does not support grant_type | Choose a supported grant |
| **invalid_scope** | Invalid or out-of-bounds scope | Request valid scope/register permissions |
| **invalid_target** | Proposed resource/audience invalid per related extension | Choose allowed resource, handle RFC 8707 |

**invalid_target** is an extension-related error, such as RFC 8707, not a default error of every RFC 6749 token endpoint.

### 13.1. invalid_client error

Example:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_client"}
~~~

RFC 6749 permits **401 Unauthorized** where appropriate; if the Client attempted authentication via the **HTTP Authorization header**, the AS must use 401 with the corresponding **WWW-Authenticate** per standard requirements. For credentials in the **POST body**, do not automatically assume every invalid_client error must be 401.

### 13.2. Valid Client yet invalid grant

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_grant"}
~~~

For example, valid Client secret yet the authorization code was already used or the refresh token was revoked. Do not return an access token successfully just because Client authentication passed.

### 13.3. Distinguishing from Resource API returning 401

A Resource API may return:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

This is typically an **access token** error when the Client calls the Resource API, not necessarily a Client secret error at the token endpoint.

Conversely, an RS calling **introspection** can receive 401 because **the RS's own credential** is wrong; that **does not prove the user's access token expired**. Clearly distinguish error sources to avoid infinite refresh loops and enforce fail closed.

## 14. Client authentication using Post at the introspection endpoint

The introspection endpoint per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) must be protected to prevent unauthorized token status queries. Some ASs may support credentials in the **POST body** for the introspection caller.

Illustrative example **if** the AS supports and registers client_secret_post for the RS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

token=OPAQUE_ACCESS_TOKEN_TO_CHECK&token_type_hint=access_token&client_id=orders-api-introspection-client&client_secret=REDACTED_EXAMPLE
~~~

**Two types of credentials must be kept separate:**

| Value | Owning entity | Purpose |
|---|---|---|
| **client_secret in introspection request** | Resource Server or AS-registered component | Authenticate **the querying party** |
| **token in introspection request** | Access token value presented by OAuth Client to API | Inspect **the token being queried** |

A Client secret used at the token endpoint to request tokens **does not implicitly have permission** to call introspection. The AS should issue separate introspection identities/permissions per RS/tenant/audience.

### 14.1. Why shouldn't an RS introspect all tokens?

If orders-api has valid credentials, the AS can still restrict orders-api to viewing tokens intended only for **orders-api**. A token intended for payments-api should not leak subjects, scopes, or payment metadata to orders-api.

Protecting introspection requires **both authentication and authorization**: client_secret_post only addresses identifying the caller, not the policy restricting metadata access.

### 14.2. Introspection can return active=false

~~~json
{"active": false}
~~~

This result differs from an RS **client_secret_post** authentication failure. Do not confuse **caller 401** with **200 + active=false** when the queried token is inactive.

If the AS has not verified the caller, it should not return metadata allowing unauthorized parties to probe token status.

## 15. Storing and rotating Client secrets

### 15.1. Management principles

- Issue separate secrets per **Client identity / security boundary**; do not share a system-wide secret.
- Use hard-to-guess secrets from a CSPRNG managed in a secret manager.
- Restrict which components/hosts can read the secret.
- Never log secrets, even when debugging request bodies.
- Manage expiration, rotation, and revocation of Client credentials per policy.
- Enforce authorization so the Client can only use registered grants, scopes, and audiences.
- Monitor invalid_client errors, credential changes, and abnormal token issuance volumes.

### 15.2. Zero-downtime rotation

An illustrative rotation workflow:

1. Generate a new secret and store it in the secret manager.
2. If the AS supports it, allow a bounded transition period with two secret versions.
3. Update the Client deployment and confirm all instances use the new secret.
4. Test token requests using the registered method.
5. Revoke the old secret and review access logs and metrics.
6. Upon suspected exposure, prioritize timely revocation and incident response per risk policy, even with temporary disruption.

Do not hardcode secrets into images requiring a full system rebuild to rotate. Nor should you rotate a new secret at the AS while leaving multiple Client nodes permanently on the old secret.

### 15.3. Client secrets and access tokens have different lifecycles

The **Client secret** is a credential used **to authenticate the application at the AS**; the **opaque access token** is a credential issued by the AS **to access the RS**.

Revoking a Client secret prevents the Client from requesting new tokens using that secret method. However, **previously issued access tokens are not necessarily revoked immediately** unless the AS/policy takes additional required action. If a secret leaks, evaluate and potentially revoke related tokens/grants, rather than assuming all old tokens automatically became invalid.

## 16. Client-side pseudocode using form body safely

Code snippet illustrating syntax to build a POST request with a Python HTTP library. **Do not run this code with real secrets in a repository**; TLS, HTTP client, proxy, and secret manager protections must be configured properly.

~~~python
import requests

def request_client_credentials_token(secret_store):
    client_id = "legacy-reporting"
    client_secret = secret_store.read("oauth/legacy-reporting/client-secret")

    # Luôn sử dụng endpoint AS đã được cấu hình tin cậy.
    token_url = "https://auth.example.vn/oauth2/token"

    response = requests.post(
        token_url,
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "orders:read:aggregate",
            "resource": "https://api.example.vn/orders",
        },
        headers={"Accept": "application/json"},
        timeout=5,
        allow_redirects=False,
    )

    # Thư viện form-encode data, không tự nối client_secret vào URL.
    # TLS verification mặc định bật trong requests nếu không bị tắt.
    if response.status_code != 200:
        # Ghi mã lỗi an toàn; không log body/request chứa secret.
        raise RuntimeError("token request failed")

    payload = response.json()
    access_token = payload.get("access_token")
    token_type = payload.get("token_type")

    if not access_token or not isinstance(access_token, str):
        raise RuntimeError("invalid token response")
    if not isinstance(token_type, str) or token_type.lower() != "bearer":
        raise RuntimeError("unsupported token type")

    return access_token, payload.get("expires_in")
~~~

**Limitations of the example:**

- This is HTTP API illustrative code; it lacks a refresh retry policy, HTTP-hook log prevention, and comprehensive JSON schema validation.
- Do not use **verify=False** and do not follow redirects to attacker-controlled endpoints.
- Secrets in runtime variables remain sensitive assets; protect against memory dumps/traces where possible.
- Do not put client_secret into queries or error messages sent to untrusted Clients.
- If an OAuth library supports the registered Client authentication, prefer that library over manually implementing protocol details.

### 16.1. Client-side checklist

~~~text
[ ] URL token endpoint lấy từ issuer/metadata tin cậy
[ ] TLS và server certificate được xác minh
[ ] client_secret lấy từ secret manager
[ ] Chỉ dùng client_secret_post nếu được AS đăng ký/cho phép
[ ] Form encoding đúng cho mọi giá trị
[ ] Không có Authorization Basic đồng thời
[ ] Không log secret, code, refresh/access token
[ ] Timeout và retry có giới hạn
[ ] Xử lý invalid_client khác invalid_grant
[ ] Token_type được hiểu đúng trước khi gọi RS
~~~

## 17. Authorization Server pseudocode authenticating client_secret_post

This pseudocode only clarifies the order of checks, **not replacing a production OAuth library**.

~~~python
def handle_token_request(request, now):
    if request.method != "POST":
        return http_error(405)

    if not request_is_https_on_trusted_entrypoint(request):
        return oauth_error("invalid_request")

    form = parse_form_with_size_and_duplicate_limits(request)
    if not form.valid or not form.has("grant_type"):
        return oauth_error("invalid_request")

    # Một request không được pha hai phương thức Client authentication.
    if form.has("client_secret") and has_http_basic_client_auth(request):
        return oauth_error("invalid_request")

    # Client ID đơn độc không phải bằng chứng xác thực.
    if not form.has("client_id") or not form.has("client_secret"):
        return oauth_error("invalid_client")

    client_id = form.get("client_id")
    candidate_secret = form.get("client_secret")

    registered = client_registry.find(client_id)
    if registered is None or not registered.active:
        return oauth_error("invalid_client")

    if registered.auth_method != "client_secret_post":
        return oauth_error("invalid_client")

    # Sử dụng verifier an toàn và chống timing leakage khi phù hợp.
    if not verify_registered_secret(registered, candidate_secret):
        return oauth_error("invalid_client")

    if form.get("grant_type") not in registered.allowed_grants:
        return oauth_error("unauthorized_client")

    grant = validate_oauth_grant(form, registered, now)
    if grant is None:
        return oauth_error("invalid_grant")

    scopes, audience = authorize_requested_permissions(
        client=registered, grant=grant,
        requested_scope=form.get("scope"),
        requested_resource=form.get("resource"),
    )
    if not scopes or not audience:
        return oauth_error("invalid_scope")

    ttl = choose_ttl(registered, grant, scopes, audience)
    opaque_token = secure_random_reference_token(entropy_bits=256)
    token_record = build_token_state(
        token=opaque_token,
        client=registered,
        grant=grant,
        scopes=scopes,
        audience=audience,
        expires_at=now + ttl,
    )

    persist_atomically(token_record, grant)
    return oauth_success(
        access_token=opaque_token,
        token_type="Bearer",
        expires_in=ttl,
        scope=scopes,
        no_store=True,
    )
~~~

**Important notes:**

- Authentication and grant validation have many cases: public Clients, authorization_code/PKCE, refresh rotation, token exchange, sender binding; the example only illustrates **a confidential Client registered for client_secret_post**.
- **form.has("client_secret")** is insufficient to classify every Client authentication type; the AS must enforce the registered method and block multiple methods accordingly.
- **verify_registered_secret** must protect credential storage; do not perform naive string comparisons incompatible with security requirements.
- The **invalid_scope** error in the example is simplified; if a resource is invalid per RFC 8707, an appropriate **invalid_target** error may be needed.
- Invalid grants do not always return the exact same error code; real validators must distinguish errors per standard.
- **persist_atomically** must protect single-use codes, rotation, and uniqueness for relevant grants; do not return success if persisting token state fails.
- An opaque token does not need to contain client_secret, scope, or aud in its string; metadata is stored and checked by the RS via introspection.

## 18. Using opaque tokens at the Resource Server

A Client that received an access token calls the API:

~~~http
GET /orders HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

There is no need and no reason to carry the Client secret to the API. The RS can call:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <ORDERS_API_INTROSPECTION_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

The AS authenticates **the introspection caller** independently. A response:

~~~json
{
  "active": true,
  "client_id": "legacy-reporting",
  "aud": ["orders-api"],
  "scope": "orders:read:aggregate",
  "exp": 1893489300
}
~~~

The RS needs to check:

1. The response comes from a trusted AS and right context.
2. **active=true**.
3. Correct **access token** type per contract.
4. **audience** matches the current API.
5. **scope** is sufficient for the operation.
6. **exp** is not reached per policy.
7. Sender constraint if the token is bound.
8. Resource/record-level permissions.

**A valid Client secret at the token endpoint cannot replace any of these checks.**

### 18.1. Introspection caching does not make tokens live longer

If the RS caches metadata:

~~~text
positive_cache_ttl <= min(
    resource_server_cache_policy,
    exp - now - safety_margin
)
~~~

On a cache hit, expiration and permissions must still be checked. If a token is revoked before exp, an active=true cache entry may remain stale until TTL expires or invalidation occurs. Client authentication at the token endpoint **does not solve revocation lag**; separate TTL bounds are needed.

### 18.2. AS introspection unavailable

If the RS lacks valid cache and introspection times out/returns 5xx, the RS must **fail closed**, never allowing the token simply because the Client previously used client_secret_post successfully when requesting the token.

Introspection infrastructure failures may return **503** appropriately, rather than converting to 401 invalid_token by default and causing the Client to refresh continuously.

## 19. Common Post authentication implementation mistakes

| Mistake | Consequence | Defense |
|---|---|---|
| **Treating HTTP POST as authentication** | Client fails to prove identity yet receives token | Verify auth method and credentials |
| **Only client_id provided** | Impersonation of confidential Client | Require registered authentication method |
| **Embedding secret in SPA/mobile** | Secret easily extracted | Use public Client + PKCE or appropriate backend model |
| **Sending secret in query** | Credentials logged/leaked | Transmit only in body/header per allowed method, TLS |
| **Logging raw request body** | Secret enters APM/logs | Redact and do not capture credentials |
| **Storing secret in source files** | Exposed via Git, build artifacts | Secret manager, rotation |
| **Sending Basic and POST secret together** | Auth method ambiguity | Only one method; reject conflicting requests |
| **Auto-falling back from private_key_jwt** | Authentication downgrade | Strictly lock registered method |
| **Skipping grant/scope/audience checks after auth** | Client issued over-privileged tokens | Independent post-authentication policy |
| **Treating PKCE as secret or vice versa** | Broken authorization code protection | Verify both per flow |
| **Using Client secret to call Resource API** | Credential leak, flawed model | Send only properly typed access token |
| **Using token-endpoint credential for arbitrary introspection** | Metadata leak and privilege escalation | Separate introspection caller authorization |
| **AS returning token before persisting state** | RS fails to introspect new token | Commit state before response |
| **Unsynchronized secret rotation** | Widespread invalid_client | Transition period, rollout, and monitoring |
| **Treating AS timeout as invalid_grant** | Wrong retries, instability | Distinguish infra failure from grant rejection |
| **Disabling TLS verification** | Sending secrets to spoofed endpoint | Verify issuer, TLS, and endpoint |
| **Caching scope/audience in wrong context** | Token accepted by wrong API | Context-appropriate cache keys (token, issuer, RS, policy) |
| **Assuming revoked secret auto-revokes old tokens** | Access tokens can still be used | Check token state and execute revocation if needed |

## 20. client_secret_post test suite

| Scenario | Expected outcome |
|---|---|
| Client registered client_secret_post, valid secret, allowed grant | Passes authentication; proceed to grant/policy checks |
| Wrong secret | **invalid_client**, no token issued |
| Non-existent Client ID | Discloses no Client info, issues no token |
| Locked Client | Reject |
| Client registered client_secret_basic yet sends body secret | Do not downgrade; reject per policy |
| Client uses private_key_jwt yet auto-falls back to POST secret | Reject |
| Request has both Basic and POST secret | Reject for mixing multiple auth methods |
| Missing client_secret for confidential Client requiring auth | Reject |
| Only client_id passed | Not considered authenticated |
| Secret contains & or = | Proper form encoding; authenticates against original value |
| Duplicate client_secret or client_id | Reject ambiguous input |
| Secret put in query string | Reject improper method |
| HTTP without TLS | Block requests containing credentials |
| Invalid AS TLS certificate | Client does not send credentials |
| Redirect to unknown host | Do not send secret to target |
| Body exceeds size limit | Reject safely, avoid excessive load |
| High secret brute-force rate | Quota, audit, alert |
| Valid Client yet disallowed grant | **unauthorized_client** |
| Already-used authorization code | **invalid_grant** |
| Wrong PKCE verifier | Do not exchange code |
| Refresh token belongs to another Client | Reject |
| Revoked/reused refresh token | Reject per grant/rotation policy |
| Client requests out-of-policy scope | Do not issue over-privileged scope |
| Client requests out-of-policy audience/resource | Do not issue out-of-policy token |
| Client Credentials without user | Do not fabricate fake subject |
| Token store fails to write | Do not return 200 with unpersisted opaque token |
| Newly issued access token immediately introspected by RS | AS returns appropriate trusted state |
| Access token revoked before exp | Fresh introspection returns inactive |
| Resource API receives Client secret instead of access token | Reject |
| RS receives wrong-audience token | Reject |
| RS receives token missing scope | Reject operation |
| RS introspection caller auth wrong | Do not equate with expired access token |
| RS introspection timeout, no valid cache | Fail closed |
| Secret rotation rolled out across multiple nodes | No out-of-policy disruption, old secret revoked on time |
| APM/gateway request logging | No raw client_secret/access token appears |
| New token after refresh | Has separate and accurate metadata, scope, audience, exp |

### 20.1. What steps should integration testing cover?

~~~text
Client đăng ký auth method
    -> lưu Client secret an toàn
    -> POST token endpoint với form body
    -> AS kiểm tra credential + grant
    -> AS lưu opaque token state
    -> Client dùng access token gọi Resource API
    -> RS introspection
    -> AS xác nhận active/exp/scope/audience
    -> RS cấp hoặc từ chối quyền theo tài nguyên
~~~

If you only test a secret-comparison function, it is easy to miss bugs like **Clients allowed to request tokens with the wrong audience**, credentials logged, or the RS allowing tokens with the wrong scope.

## 21. Post authentication implementation checklist

- [ ] Clearly identify **Post authentication = client_secret_post** in the context of Client authentication.
- [ ] Do not treat HTTP POST as proof of Client authentication.
- [ ] Only enable client_secret_post when AS/Client registration allows it and risk has been assessed.
- [ ] Know that RFC 6749 **does not recommend** request-body credentials when a suitable HTTP auth method is available.
- [ ] Client is a confidential Client truly capable of keeping secrets; never embedded in browser/mobile.
- [ ] Always use TLS and verify the exact issuer/token endpoint.
- [ ] Send client_id/client_secret in the **form body**, never query string.
- [ ] Use standard form-urlencoded encoding; never manually concatenate strings containing secrets.
- [ ] Only one Client authentication method per request.
- [ ] AS enforces the registered method; no silent fallback/downgrade.
- [ ] AS verifies credentials, Client state, quotas, and brute-force defenses.
- [ ] AS checks grant, authorization code/PKCE, or refresh token independently.
- [ ] AS issues scope and audience within permissions, choosing risk-appropriate TTL.
- [ ] AS generates opaque tokens via CSPRNG and persists state before returning success.
- [ ] Client secret resides in a secret manager with rotation, revocation, and least-privilege access.
- [ ] Proxy/WAF/APM/traces/logs do not record client_secret, code, or access/refresh tokens.
- [ ] Distinguish **invalid_client**, **unauthorized_client**, **invalid_grant**, **invalid_scope**, and infrastructure errors.
- [ ] RS does not accept Client secrets in place of access tokens; still introspects and validates tokens.
- [ ] If using client_secret_post for introspection, RS credentials/permissions must be separate from token-requesting Clients.
- [ ] Introspection cache is bounded by exp and revocation budget, with appropriate context keys.
- [ ] AS outages do not cause RS to accept unverified tokens.
- [ ] Tests cover secrets with special characters, duplicate form fields, downgrade, rotation, and token state consistency.

## 22. Review questions

1. In OAuth 2.0, which method does **Post authentication** refer to?
2. Why does a POST request to the token endpoint not prove the Client is authenticated?
3. Which parameters make up the client_secret_post mechanism, and where are they placed?
4. How does RFC 6749 evaluate sending Client credentials in the request body?
5. How does client_secret_post differ from client_secret_basic in credential placement and logging risk?
6. Does Base64 in Basic replace TLS? Why?
7. Why should a Client not use Basic and a body secret simultaneously?
8. Why does a public Client with embedded client_id/secret in an SPA still not become confidential?
9. What does PKCE protect that a Client secret cannot replace in the Authorization Code flow?
10. Does successful Client authentication mean scope **payments:execute** is granted?
11. Why must the AS verify audience and persist opaque token metadata before returning success?
12. When a Client exchanges a refresh token, does a valid secret make a revoked refresh token valid again?
13. Why can mTLS/private_key_jwt still go over HTTP POST yet not be client_secret_post?
14. Which layers risk logging Client secrets in the request body?
15. If a secret is revoked, do previously issued access tokens necessarily become inactive immediately?
16. When the RS calls introspection, why do the RS's credentials differ from the OAuth Client's credentials?
17. Does a 401 from introspection prove the Client's access token has expired?
18. When the token store fails yet Client authentication succeeded, should the AS return a token successfully?
19. Why must introspection cache TTL not exceed the remaining lifetime of the opaque token?
20. Which tests help detect an AS accepting client_secret_post contrary to the registered method?

**Key takeaway:** **client_secret_post** is a **Client authentication** method using **client_id and client_secret in the HTTP POST form body**. Per RFC 6749, sending credentials this way is **not recommended as a default** when the Client can use HTTP Basic or another appropriate method. It only proves Client identity within registration limits; the AS must still verify **grant, scope, audience, TTL**, and persist opaque token state. When the Client uses the access token at the Resource API, the RS **does not trust the Client secret**, instead verifying via introspection and checking **active, audience, scope, expiration, revocation, and resource permissions**.

## Standards references

- [RFC 6749 — OAuth 2.0 Authorization Framework, Section 2.3.1](https://www.rfc-editor.org/rfc/rfc6749#section-2.3.1): HTTP Basic and Client Password in the request body.
- [RFC 6749 — OAuth 2.0, Section 3.2.1](https://www.rfc-editor.org/rfc/rfc6749#section-3.2.1): Client authentication at the token endpoint.
- [RFC 6749 — OAuth 2.0, Section 5.2](https://www.rfc-editor.org/rfc/rfc6749#section-5.2): OAuth token endpoint error responses.
- [RFC 8414 — Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): token_endpoint_auth_methods_supported and AS discovery.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE and authorization code protection.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): caller authentication and opaque access token metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience binding.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication](https://www.rfc-editor.org/rfc/rfc7523): JWT client assertions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS Client authentication.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-key-bound access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security practices.
